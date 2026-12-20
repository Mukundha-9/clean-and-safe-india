/**
 * Independent Electricity Department Portal Controller (js/electricity.js)
 * Strictly handles Electricity Distribution, City-to-Pole Hierarchy, Unique Poles,
 * Lineman Assignments & Verification, Outage Management, Household Notifications,
 * Outage Analytics, and Citizen Public Outage & Fallen Wire Advisory without
 * altering Municipal/Audit/Food Safety/Citizen core workflows.
 */
(function () {
  'use strict';

  var cachedElecData = null;
  var ELEC_TAB_ALIASES = {
    overview: 'overview',
    poles: 'poles',
    lineman: 'linemen',
    linemen: 'linemen',
    transformers: 'transformers',
    outages: 'outages',
    analytics: 'analytics',
    audit: 'audit'
  };
  var activeElecTab = 'overview';
  var hasAppliedInitialRoleTab = false;

  function normalizeElecTab(tabName) {
    var key = String(tabName || '').trim().toLowerCase();
    return ELEC_TAB_ALIASES[key] || 'overview';
  }

  function renderElecTabContent(tabKey, data) {
    if (!data) return;
    if (tabKey === 'overview') {
      renderKpis(data);
      renderOverview(data);
    } else if (tabKey === 'poles') {
      renderPoles(data);
    } else if (tabKey === 'linemen') {
      renderLinemanTasks(data);
    } else if (tabKey === 'transformers') {
      renderTransformers(data);
    } else if (tabKey === 'outages') {
      renderOutagesAndNotifications(data);
    } else if (tabKey === 'analytics') {
      renderAnalytics(data);
    } else if (tabKey === 'audit') {
      renderAuditTab(data);
    }
  }

  function applyElecTabVisibility(tabKey) {
    var key = normalizeElecTab(tabKey);
    activeElecTab = key;
    var view = document.getElementById('electricityMasterView');
    if (view) view.setAttribute('data-active-elec-tab', key);

    document.querySelectorAll('#electricityMasterView .elec-subtab-pane').forEach(function (p) {
      var isMatch = (p.id === 'elecTab_' + key);
      p.style.display = isMatch ? 'block' : 'none';
      p.hidden = !isMatch;
      p.setAttribute('aria-hidden', isMatch ? 'false' : 'true');
    });

    document.querySelectorAll('#electricityMasterView .elec-nav-btn').forEach(function (b) {
      var btnKey = normalizeElecTab(b.getAttribute('data-elec-tab'));
      var isMatch = (btnKey === key);
      b.classList.toggle('active', isMatch);
      b.setAttribute('aria-selected', isMatch ? 'true' : 'false');
      if (isMatch) {
        b.setAttribute('aria-current', 'page');
      } else {
        b.removeAttribute('aria-current');
      }
    });
  }

  function escHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function safeImgUrl(url) {
    var u = String(url || '').trim();
    if (!u) return '';
    if (u.startsWith('data:image/') || u.startsWith('http://') || u.startsWith('https://') || u.startsWith('/') || u.startsWith('assets/')) {
      return u;
    }
    return '';
  }

  function isTe() {
    return window.CivicI18n && typeof window.CivicI18n.getLanguage === 'function' && window.CivicI18n.getLanguage() === 'te';
  }

  function t(key, fallback) {
    if (window.CivicI18n && typeof window.CivicI18n.t === 'function') {
      var res = window.CivicI18n.t(key);
      if (res && res !== key) return res;
    }
    return fallback || key;
  }

  function getAuthToken() {
    try {
      if (window.CivicAuth && typeof window.CivicAuth.getToken === 'function') {
        var ct = window.CivicAuth.getToken();
        if (ct) return ct;
      }
      var keys = ['smart_civic_auth_session_v9', 'civic_auth_session_v1'];
      for (var i = 0; i < keys.length; i++) {
        var s = sessionStorage.getItem(keys[i]);
        if (s) {
          var parsed = JSON.parse(s);
          if (parsed && (parsed.token || parsed.authToken)) {
            return parsed.token || parsed.authToken;
          }
        }
      }
    } catch (e) {}
    return null;
  }

  function fmtDate(ms) {
    if (!ms) return '—';
    try {
      return new Date(Number(ms)).toLocaleString('en-IN', {
        timeZone: 'Asia/Kolkata',
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
      }) + ' IST';
    } catch (e) {
      return '—';
    }
  }

  function notify(msg, type, icon) {
    if (typeof window.showToast === 'function') {
      window.showToast(msg, type || 'info', icon || '⚡');
    }
  }

  function roleDisplay(role) {
    var te = isTe();
    var map = {
      ELEC_ADMIN: te ? 'విద్యుత్ నిర్వాహకుడు' : 'Electricity Administrator',
      ELEC_DIVISION_OFFICER: te ? 'డివిజన్ అధికారి' : 'Division Officer',
      ELEC_SECTION_OFFICER: te ? 'సెక్షన్ అధికారి' : 'Section Officer',
      ELEC_LINEMAN: te ? 'లైన్‌మన్ / ఫీల్డ్ టెక్నీషియన్' : 'Lineman / Field Technician',
      ELEC_CONTROL_OP: te ? 'కంట్రోల్ రూమ్ ఆపరేటర్' : 'Control Room Operator'
    };
    return map[role] || role || 'ELECTRICITY';
  }

  function condLabel(cond) {
    var te = isTe();
    if (!te) return cond || 'Healthy';
    var map = {
      'Healthy': 'ఆరోగ్యకరంగా ఉంది',
      'Inspection Required': 'తనిఖీ అవసరం',
      'Maintenance Required': 'నిర్వహణ అవసరం',
      'Critical': 'అత్యవసర పరిస్థితి',
      'Under Repair': 'మరమ్మతు జరుగుతోంది'
    };
    return map[cond] || cond;
  }

  function condBadgeClass(cond) {
    if (cond === 'Healthy') return 'badge-resolved';
    if (cond === 'Critical') return 'badge-escalated';
    if (cond === 'Under Repair' || cond === 'Maintenance Required') return 'badge-pending';
    return 'badge-assigned';
  }

  function taskStatusBadge(status) {
    if (status === 'VERIFIED' || status === 'RESOLVED') return 'badge-resolved';
    if (status === 'WORK_COMPLETED' || status === 'SUPPORT_REQUESTED') return 'badge-escalated';
    if (status === 'IN_PROGRESS' || status === 'ACCEPTED') return 'badge-progress';
    return 'badge-pending';
  }

  function taskStatusLabel(status) {
    var te = isTe();
    var m = {
      ASSIGNED: te ? 'కేటాయించబడింది' : 'Assigned',
      ACCEPTED: te ? 'అంగీకరించబడింది' : 'Accepted',
      IN_PROGRESS: te ? 'పని జరుగుతోంది' : 'In Progress',
      SUPPORT_REQUESTED: te ? 'సహాయం కోరబడింది' : 'Support Requested',
      WORK_COMPLETED: te ? 'పని పూర్తయింది (ధృవీకరణ పెండింగ్)' : 'Work Completed (Verify Pending)',
      VERIFIED: te ? 'ధృవీకరించబడింది' : 'Officer Verified'
    };
    return m[status] || status;
  }

  function outageStatusLabel(status) {
    var te = isTe();
    var m = {
      SCHEDULED: te ? 'షెడ్యూల్ చేయబడింది' : 'Scheduled',
      ACTIVE: te ? 'ప్రస్తుత అంతరాయం' : 'Active Outage',
      RESTORATION_IN_PROGRESS: te ? 'పునరుద్ధరణ జరుగుతోంది' : 'Restoration In Progress',
      RESOLVED: te ? 'పునరుద్ధరించబడింది' : 'Restored'
    };
    return m[status] || status;
  }

  function populateSelectOptions(data) {
    var divSel = document.getElementById('elecFilterDivision');
    var secSel = document.getElementById('elecFilterSection');
    var wardSel = document.getElementById('elecFilterWard');

    if (divSel) {
      var curD = divSel.value;
      divSel.innerHTML = '<option value="">' + escHtml(isTe() ? 'అన్ని డివిజన్లు (నగరవ్యాప్త)' : 'All Divisions (City-Wide)') + '</option>' +
        (data.divisions || []).map(function (d) {
          var label = d.wardRangeLabel || d.id;
          return '<option value="' + escHtml(d.id) + '">' + escHtml(d.name) + ' (' + escHtml(label) + ')</option>';
        }).join('');
      if (curD) divSel.value = curD;
    }

    if (secSel) {
      var curS = secSel.value;
      secSel.innerHTML = '<option value="">' + escHtml(isTe() ? 'అన్ని సెక్షన్లు' : 'All Sections') + '</option>' +
        (data.sections || []).map(function (s) {
          var wn = Array.isArray(s.wardNumbers) && s.wardNumbers.length ? ('Wards ' + s.wardNumbers[0] + '–' + s.wardNumbers[s.wardNumbers.length - 1]) : s.id;
          return '<option value="' + escHtml(s.id) + '">' + escHtml(s.name) + ' (' + escHtml(wn) + ')</option>';
        }).join('');
      if (curS) secSel.value = curS;
    }

    if (wardSel) {
      var curW = wardSel.value;
      var wardSet = {};
      (data.poles || []).forEach(function (p) { if (p.wardNumber) wardSet[p.wardNumber] = true; });
      (data.outages || []).forEach(function (o) { if (o.wardNumber) wardSet[o.wardNumber] = true; });
      for (var w = 1; w <= 66; w++) {
        if (w <= 36 || wardSet[w]) wardSet[w] = true;
      }
      var wards = Object.keys(wardSet).map(Number).sort(function (a, b) { return a - b; });
      wardSel.innerHTML = '<option value="">' + escHtml(isTe() ? 'అన్ని వార్డులు' : 'All Wards (1–66)') + '</option>' +
        wards.map(function (wn) {
          return '<option value="' + wn + '">' + escHtml(t('common.ward', 'Ward')) + ' ' + wn + '</option>';
        }).join('');
      if (curW) wardSel.value = curW;
    }

    // Populate modal dropdowns cleanly
    var secOptions = (data.sections || []).map(function (s) {
      return '<option value="' + escHtml(s.id) + '">' + escHtml(s.name) + '</option>';
    }).join('');
    ['elecNewPoleSection', 'elecOutSection'].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.innerHTML = secOptions;
    });

    var trfEl = document.getElementById('elecNewPoleTransformer');
    if (trfEl) {
      trfEl.innerHTML = (data.transformers || []).map(function (tr) {
        return '<option value="' + escHtml(tr.id) + '">' + escHtml(tr.transformerCode) + ' — W' + escHtml(tr.wardNumber) + ' (' + escHtml(tr.capacityKva) + ' kVA)</option>';
      }).join('');
    }

    var lmOpts = (data.linemen || []).map(function (lm) {
      return '<option value="' + escHtml(lm.email) + '">' + escHtml(lm.name) + ' (' + escHtml(lm.linemanCode || lm.email) + ')</option>';
    }).join('');
    var npLm = document.getElementById('elecNewPoleLineman');
    if (npLm) {
      npLm.innerHTML = '<option value="">' + escHtml(isTe() ? '-- కేటాయించాల్సి ఉంది --' : '-- Assign Later --') + '</option>' + lmOpts;
    }
    var asLm = document.getElementById('elecAssignLinemanSelect');
    if (asLm) asLm.innerHTML = lmOpts;

    var asPole = document.getElementById('elecAssignPoleSelect');
    if (asPole) {
      asPole.innerHTML = (data.poles || []).map(function (p) {
        return '<option value="' + escHtml(p.poleCode) + '">' + escHtml(p.poleCode) + ' — W' + escHtml(p.wardNumber) + ' (' + escHtml(p.locationLabel) + ')</option>';
      }).join('');
    }
  }

  function applyRolePermissionsUI(prof) {
    var role = (prof && prof.elecRole) || 'ELEC_ADMIN';
    var allowedRoles = (prof && Array.isArray(prof.authorizedRoles) && prof.authorizedRoles.length) ? prof.authorizedRoles : [role];
    var badge = document.getElementById('elecRoleBadge');
    var switcher = document.getElementById('elecRoleSwitcherSelect');
    if (switcher && allowedRoles.length > 1) {
      switcher.innerHTML = allowedRoles.map(function (r) {
        return '<option value="' + escHtml(r) + '">' + escHtml(roleDisplay(r)) + '</option>';
      }).join('');
      switcher.value = role;
      switcher.style.display = 'inline-block';
      if (badge) badge.style.display = 'none';
    } else {
      if (switcher) switcher.style.display = 'none';
      if (badge) {
        badge.textContent = roleDisplay(role);
        badge.style.display = '';
      }
    }

    var isOfficer = (role === 'ELEC_ADMIN' || role === 'ELEC_DIVISION_OFFICER' || role === 'ELEC_SECTION_OFFICER');
    var isOutageWriter = isOfficer || role === 'ELEC_CONTROL_OP';

    document.querySelectorAll('.elec-officer-only').forEach(function (el) {
      el.style.display = isOfficer ? '' : 'none';
    });
    document.querySelectorAll('.elec-outage-writer-only').forEach(function (el) {
      el.style.display = isOutageWriter ? '' : 'none';
    });

    if (!hasAppliedInitialRoleTab) {
      hasAppliedInitialRoleTab = true;
      if (role === 'ELEC_LINEMAN' && activeElecTab === 'overview') {
        // Focus lineman immediately on assigned jobs while keeping overview/poles accessible
        activeElecTab = 'linemen';
      } else if (role === 'ELEC_CONTROL_OP' && activeElecTab === 'overview') {
        activeElecTab = 'outages';
      }
    }
  }

  function renderKpis(data) {
    var k = data.kpis || {};
    var te = isTe();
    var el = document.getElementById('elecKpiGrid');
    if (!el) return;
    var cards = [
      { lbl: te ? 'నమోదైన స్తంభాలు' : 'Registered Poles', val: k.totalPoles || 0, tone: '' },
      { lbl: te ? 'ఆరోగ్యకర స్తంభాలు' : 'Healthy Poles', val: k.healthyPoles || 0, tone: 'ok' },
      { lbl: te ? 'నిర్వహణ / లోపం స్తంభాలు' : 'Maintenance / Fault Poles', val: k.criticalOrFaultPoles || 0, tone: (k.criticalOrFaultPoles || 0) > 0 ? 'warn' : 'ok' },
      { lbl: te ? 'ప్రస్తుత అంతరాయాలు' : 'Active Outages', val: k.activeOutages || 0, tone: (k.activeOutages || 0) > 0 ? 'danger' : 'ok' },
      { lbl: te ? 'షెడ్యూల్ నిర్వహణ' : 'Scheduled Maint.', val: k.scheduledOutages || 0, tone: '' },
      { lbl: te ? 'తెరిచి ఉన్న లైన్‌మన్ పనులు' : 'Open Lineman Jobs', val: k.openTasks || 0, tone: '' },
      { lbl: te ? 'ధృవీకరణ పెండింగ్' : 'Awaiting Verification', val: k.awaitingVerification || 0, tone: (k.awaitingVerification || 0) > 0 ? 'warn' : '' },
      { lbl: te ? 'అనుసంధాన గృహాలు (DEMO)' : 'Households Covered (DEMO)', val: k.householdsCoveredDemo || 0, tone: '' },
      { lbl: te ? 'పౌర హెచ్చరికలు' : 'Citizen Outage Alerts', val: k.citizenIntimationsCount || 0, tone: '' },
      { lbl: te ? 'ఆడిట్ రికార్డులు' : 'Audit Events Logged', val: k.auditEventsCount || 0, tone: '' }
    ];
    el.innerHTML = cards.map(function (c) {
      var cls = c.tone === 'danger' ? 'is-danger' : c.tone === 'warn' ? 'is-warn' : c.tone === 'ok' ? 'is-ok' : '';
      return '<div class="rep-kpi-card ' + cls + '">' +
        '<div class="rep-kpi-val">' + escHtml(c.val) + '</div>' +
        '<div class="rep-kpi-lbl">' + escHtml(c.lbl) + '</div>' +
        '</div>';
    }).join('');
  }

  function renderOverview(data) {
    var te = isTe();
    var divList = document.getElementById('elecHierarchySummaryList');
    if (divList) {
      var sections = data.sections || [];
      var divCards = (data.divisions || []).map(function (d) {
        var secs = sections.filter(function (s) { return s.divisionId === d.id; });
        var poleCnt = (data.poles || []).filter(function (p) { return p.divisionId === d.id; }).length;
        return '<div class="rep-item-card" data-elec-action="filter-div" data-ref="' + escHtml(d.id) + '" style="cursor:pointer;">' +
          '<div class="rep-item-top"><strong>🏢 ' + escHtml(d.name) + ' <span class="badge badge-assigned">' + escHtml(d.wardRangeLabel || d.id) + '</span></strong>' +
          '<span class="badge badge-progress">' + escHtml(poleCnt) + ' ' + escHtml(te ? 'స్తంభాలు' : 'Poles') + '</span></div>' +
          '<div style="font-size:0.78rem; color:var(--text-secondary);">' + escHtml(te ? 'విభాగ అధికారి' : 'Division Officer') + ': ' + escHtml(d.headOfficer || '—') + ' • ' + escHtml(te ? 'సెక్షన్లు' : 'Sections') + ': ' +
          secs.map(function (s) {
            var sr = Array.isArray(s.wardNumbers) && s.wardNumbers.length ? ('W' + s.wardNumbers[0] + '–W' + s.wardNumbers[s.wardNumbers.length - 1]) : s.id;
            return escHtml(s.name) + ' (' + escHtml(sr) + ')';
          }).join(', ') +
          '</div></div>';
      });
      divList.innerHTML = divCards.length ? divCards.join('') : '<div class="rep-empty-box">' + escHtml(te ? 'డివిజన్లు లేవు.' : 'No division records in current scope.') + '</div>';
    }

    var hazEl = document.getElementById('elecCitizenHazardsList');
    if (hazEl) {
      var issues = data.citizenElectricalComplaints || [];
      hazEl.innerHTML = issues.length ? issues.map(function (i) {
        return '<div class="rep-item-card">' +
          '<div class="rep-item-top"><strong>⚡ ' + escHtml(i.id) + ' — ' + escHtml(i.title) + '</strong>' +
          '<span class="badge badge-' + escHtml(i.status || 'pending') + '">' + escHtml(i.status || 'pending') + '</span></div>' +
          '<div style="font-size:0.78rem; color:var(--text-secondary);">' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(i.wardNumber || '—') + ' • ' + escHtml(i.location || '') + ' • ' + fmtDate(i.timestamp) + '</div>' +
          '</div>';
      }).join('') : '<div class="rep-empty-box">' + escHtml(te ? 'విద్యుత్ ప్రమాద ఫిర్యాదులు లేవు.' : 'No electrical safety complaints reported yet.') + '</div>';
    }
  }

  function renderPoles(data) {
    var te = isTe();
    var role = (data.profile && data.profile.elecRole) || 'ELEC_ADMIN';
    var isOfficer = (role === 'ELEC_ADMIN' || role === 'ELEC_DIVISION_OFFICER' || role === 'ELEC_SECTION_OFFICER');
    var q = (document.getElementById('elecPoleSearchInput') && document.getElementById('elecPoleSearchInput').value || '').trim().toLowerCase();
    var poles = (data.poles || []).filter(function (p) {
      if (!q) return true;
      return String(p.poleCode).toLowerCase().indexOf(q) >= 0 ||
        String(p.wardNumber).indexOf(q) >= 0 ||
        String(p.locationLabel).toLowerCase().indexOf(q) >= 0 ||
        String(p.assignedLinemanName || '').toLowerCase().indexOf(q) >= 0;
    });

    var tbody = document.getElementById('elecPolesTableBody');
    if (tbody) {
      tbody.innerHTML = poles.length ? poles.map(function (p) {
        return '<tr>' +
          '<td><strong style="font-family:var(--font-mono); color:#0b3b75;">' + escHtml(p.poleCode) + '</strong><div><span style="font-size:0.65rem; background:#fef3c7; color:#92400e; padding:1px 5px; border-radius:4px;">DEMO</span></div></td>' +
          '<td><strong>' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(p.wardNumber) + '</strong><div style="font-size:0.74rem; color:var(--text-secondary);">' + escHtml(p.locationLabel) + '</div></td>' +
          '<td style="font-size:0.76rem;"><div>' + escHtml(p.transformerId) + '</div><div style="color:var(--text-secondary);">' + escHtml(p.feederId) + '</div></td>' +
          '<td><span class="badge ' + condBadgeClass(p.conditionStatus) + '">' + escHtml(condLabel(p.conditionStatus)) + '</span><div style="font-size:0.7rem; color:var(--text-secondary);">' + escHtml(p.faultStatus || '') + '</div></td>' +
          '<td style="font-size:0.78rem;">' + escHtml(p.assignedLinemanName || (te ? 'కేటాయించాల్సి ఉంది' : 'Unassigned')) + '</td>' +
          '<td style="white-space:nowrap;">' +
            '<button type="button" class="btn btn-outline btn-xs" data-elec-action="pole-detail" data-pole="' + escHtml(p.poleCode) + '">' + escHtml(te ? 'వివరాలు' : 'Inspect') + '</button> ' +
            (isOfficer ? '<button type="button" class="btn btn-primary btn-xs" data-elec-action="open-assign" data-pole="' + escHtml(p.poleCode) + '">' + escHtml(te ? 'కేటాయించు' : 'Assign') + '</button>' : '') +
          '</td>' +
          '</tr>';
      }).join('') : '<tr><td colspan="6" style="text-align:center; padding:1.25rem;">' + escHtml(te ? 'స్తంభాలు కనుగొనబడలేదు.' : 'No electricity poles matching filter.') + '</td></tr>';
    }

    var prevEl = document.getElementById('elecPreventiveList');
    if (prevEl) {
      var cands = data.preventiveCandidates || [];
      prevEl.innerHTML = cands.length ? cands.map(function (p) {
        return '<div class="rep-item-card">' +
          '<div class="rep-item-top"><strong>⚠️ ' + escHtml(p.poleCode) + ' — ' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(p.wardNumber) + '</strong>' +
          '<span class="badge ' + condBadgeClass(p.conditionStatus) + '">' + escHtml(condLabel(p.conditionStatus)) + '</span></div>' +
          '<div style="font-size:0.78rem; color:var(--text-secondary); margin-bottom:0.4rem;">' + escHtml(p.locationLabel) + ' • ' + escHtml(p.faultStatus) + '</div>' +
          (isOfficer ? '<button type="button" class="btn btn-primary btn-xs" data-elec-action="open-assign" data-pole="' + escHtml(p.poleCode) + '">' + escHtml(te ? 'నివారణ మరమ్మతు షెడ్యూల్ చేయండి' : 'Schedule Preventive Maintenance') + '</button>' : '') +
          '</div>';
      }).join('') : '<div class="rep-empty-box">' + escHtml(te ? 'నివారణ నిర్వహణ అవసరమైన స్తంభాలు లేవు.' : 'No poles currently flagged for preventive maintenance.') + '</div>';
    }
  }

  function renderLinemanTasks(data) {
    var te = isTe();
    var role = (data.profile && data.profile.elecRole) || 'ELEC_ADMIN';
    var myEmail = ((data.profile && (data.profile.effectiveLinemanEmail || data.profile.userEmail)) || '').toLowerCase();
    var isOfficer = (role === 'ELEC_ADMIN' || role === 'ELEC_DIVISION_OFFICER' || role === 'ELEC_SECTION_OFFICER');

    var tasksEl = document.getElementById('elecTasksCardsGrid');
    if (tasksEl) {
      var tasks = data.tasks || [];
      tasksEl.innerHTML = tasks.length ? tasks.map(function (tk) {
        var isOwner = (tk.assignedToEmail || '').toLowerCase() === myEmail;
        var canAct = (role === 'ELEC_LINEMAN' && isOwner && tk.status !== 'VERIFIED');
        var beforeImg = safeImgUrl(tk.beforePhoto);
        var afterImg = safeImgUrl(tk.afterPhoto);
        var btns = [];
        if (canAct && tk.status === 'ASSIGNED') {
          btns.push('<button type="button" class="btn btn-primary btn-xs" data-elec-action="accept-task" data-task="' + escHtml(tk.id) + '">' + escHtml(te ? 'పని అంగీకరించండి' : 'Accept Job') + '</button>');
        }
        if (canAct && tk.status !== 'WORK_COMPLETED' && tk.status !== 'VERIFIED') {
          btns.push('<button type="button" class="btn btn-outline btn-xs" data-elec-action="open-lm-modal" data-task="' + escHtml(tk.id) + '" data-mode="PROGRESS">' + escHtml(te ? 'ప్రగతి / పూర్తి చేయండి' : 'Update / Complete Job') + '</button>');
          btns.push('<button type="button" class="btn btn-outline btn-xs" data-elec-action="open-lm-modal" data-task="' + escHtml(tk.id) + '" data-mode="REPORT_FAULT">' + escHtml(te ? 'లోపం నివేదించండి' : 'Report Fault') + '</button>');
        }
        if (isOfficer && tk.status === 'WORK_COMPLETED') {
          btns.push('<button type="button" class="btn btn-primary btn-xs" data-elec-action="verify-task" data-task="' + escHtml(tk.id) + '">' + escHtml(te ? 'పూర్తయిన పనిని ధృవీకరించండి' : 'Verify Completed Work') + '</button>');
        }

        return '<div class="rep-item-card">' +
          '<div class="rep-item-top">' +
            '<strong>🔧 ' + escHtml(tk.id) + ' • ' + escHtml(tk.poleCode) + ' (' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(tk.wardNumber) + ')</strong>' +
            '<span class="badge ' + taskStatusBadge(tk.status) + '">' + escHtml(taskStatusLabel(tk.status)) + '</span>' +
          '</div>' +
          '<div style="font-weight:700; font-size:0.88rem; margin:0.2rem 0;">' + escHtml(tk.title) + '</div>' +
          '<div style="font-size:0.78rem; color:var(--text-secondary);">' + escHtml(tk.description) + '</div>' +
          '<div style="font-size:0.75rem; color:var(--text-secondary); margin-top:0.35rem;">' +
            escHtml(te ? 'లైన్‌మన్' : 'Lineman') + ': <strong>' + escHtml(tk.assignedToName) + '</strong> • ' +
            escHtml(te ? 'లోప రకం' : 'Type') + ': ' + escHtml(tk.faultType) + ' • ' +
            escHtml(te ? 'కేటాయించినది' : 'Assigned') + ': ' + fmtDate(tk.assignedAt) +
          '</div>' +
          (tk.completionNotes ? '<div style="font-size:0.76rem; color:#0f766e; margin-top:0.3rem;">📝 ' + escHtml(tk.completionNotes) + '</div>' : '') +
          (tk.supportRequestNotes ? '<div style="font-size:0.76rem; color:#b45309; margin-top:0.25rem;">🆘 ' + escHtml(tk.supportRequestNotes) + '</div>' : '') +
          ((beforeImg || afterImg) ? '<div style="display:flex; gap:0.5rem; margin-top:0.45rem;">' +
            (beforeImg ? '<img src="' + escHtml(beforeImg) + '" alt="Before" style="height:48px; border-radius:6px; border:1px solid var(--border);">' : '') +
            (afterImg ? '<img src="' + escHtml(afterImg) + '" alt="After" style="height:48px; border-radius:6px; border:1px solid var(--border);">' : '') +
          '</div>' : '') +
          (btns.length ? '<div style="display:flex; flex-wrap:wrap; gap:0.45rem; margin-top:0.55rem;">' + btns.join('') + '</div>' : '') +
          '</div>';
      }).join('') : '<div class="rep-empty-box">' + escHtml(te ? 'ప్రస్తుతం లైన్‌మన్ పనులు లేవు.' : 'No lineman assignments in your current view.') + '</div>';
    }

    var wlPanel = document.getElementById('elecWorkloadPanel');
    if (wlPanel) {
      wlPanel.style.display = role === 'ELEC_LINEMAN' ? 'none' : '';
    }
    var wlBody = document.getElementById('elecWorkloadBody');
    if (wlBody) {
      var wl = data.linemanWorkload || [];
      wlBody.innerHTML = wl.length ? wl.map(function (w) {
        return '<tr>' +
          '<td><strong>👷 ' + escHtml(w.name) + '</strong><div style="font-size:0.72rem; color:var(--text-secondary);">' + escHtml(w.linemanCode || w.email) + '</div></td>' +
          '<td>' + escHtml(w.totalAssigned || 0) + '</td>' +
          '<td><span class="badge badge-pending">' + escHtml(w.pendingTasks || 0) + '</span></td>' +
          '<td><span class="badge badge-resolved">' + escHtml(w.completedTasks || 0) + '</span></td>' +
          '<td><span class="badge ' + ((w.overdueTasks || 0) > 0 ? 'badge-escalated' : 'badge-resolved') + '">' + escHtml(w.overdueTasks || 0) + '</span></td>' +
          '<td>' + (w.avgCompletionHours !== null && w.avgCompletionHours !== undefined ? escHtml(w.avgCompletionHours + 'h') : '—') + '</td>' +
          '</tr>';
      }).join('') : '<tr><td colspan="6" style="text-align:center;">—</td></tr>';
    }
  }

  function renderTransformers(data) {
    var te = isTe();
    var tbody = document.getElementById('elecTransformersBody');
    if (!tbody) return;
    var trfs = data.transformers || [];
    tbody.innerHTML = trfs.length ? trfs.map(function (tr) {
      var isFault = tr.operationalStatus !== 'Operational';
      return '<tr>' +
        '<td><strong style="font-family:var(--font-mono); color:#0b3b75;">' + escHtml(tr.transformerCode) + '</strong> <span style="font-size:0.65rem; background:#fef3c7; color:#92400e; padding:1px 5px; border-radius:4px;">DEMO</span></td>' +
        '<td>' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(tr.wardNumber) + ' • ' + escHtml(tr.location) + '</td>' +
        '<td>' + escHtml(tr.feederId) + '</td>' +
        '<td>' + escHtml(tr.capacityKva) + ' kVA</td>' +
        '<td><strong>' + escHtml(tr.reportedFaultsCount || 0) + '</strong></td>' +
        '<td><span class="badge ' + (isFault ? 'badge-escalated' : 'badge-resolved') + '">' + escHtml(tr.operationalStatus) + '</span></td>' +
        '</tr>';
    }).join('') : '<tr><td colspan="6" style="text-align:center;">' + escHtml(te ? 'ట్రాన్స్‌ఫార్మర్లు లేవు.' : 'No transformers in scope.') + '</td></tr>';
  }

  function renderOutagesAndNotifications(data) {
    var te = isTe();
    var role = (data.profile && data.profile.elecRole) || 'ELEC_ADMIN';
    var canWriteOutage = (role === 'ELEC_ADMIN' || role === 'ELEC_DIVISION_OFFICER' || role === 'ELEC_SECTION_OFFICER' || role === 'ELEC_CONTROL_OP');

    var oList = document.getElementById('elecOutagesList');
    if (oList) {
      var outages = data.outages || [];
      oList.innerHTML = outages.length ? outages.map(function (o) {
        var planned = Number(o.isPlanned || 0) === 1;
        var active = o.status === 'ACTIVE' || o.status === 'RESTORATION_IN_PROGRESS';
        var btns = [];
        if (canWriteOutage && o.status !== 'RESOLVED') {
          btns.push('<button type="button" class="btn btn-outline btn-xs" data-elec-action="open-pub-notif" data-outage="' + escHtml(o.id) + '" data-ref="' + escHtml(o.outageRef + ' — Ward ' + o.wardNumber + ' (' + o.affectedArea + ')') + '">' + escHtml(te ? 'గృహాలకు తెలియజేయండి' : 'Notify Households') + '</button>');
          if (o.status === 'SCHEDULED' || o.status === 'ACTIVE') {
            btns.push('<button type="button" class="btn btn-outline btn-xs" data-elec-action="outage-status" data-outage="' + escHtml(o.id) + '" data-status="RESTORATION_IN_PROGRESS">' + escHtml(te ? 'పునరుద్ధరణ ప్రారంభం' : 'Start Restoration') + '</button>');
          }
          btns.push('<button type="button" class="btn btn-primary btn-xs" data-elec-action="outage-status" data-outage="' + escHtml(o.id) + '" data-status="RESOLVED">' + escHtml(te ? 'పునరుద్ధరించబడిందిగా గుర్తించు' : 'Mark Restored') + '</button>');
        }

        return '<div class="rep-item-card" style="border-left:4px solid ' + (planned ? '#0284c7' : (active ? '#dc2626' : '#16a34a')) + ';">' +
          '<div class="rep-item-top">' +
            '<strong>' + (planned ? '🗓️' : '⚡') + ' ' + escHtml(o.outageRef) + ' • ' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(o.wardNumber) + ' (' + escHtml(o.affectedArea) + ')</strong>' +
            '<div style="display:flex; gap:0.35rem; flex-wrap:wrap;">' +
              '<span class="badge ' + (planned ? 'badge-assigned' : 'badge-escalated') + '">' + escHtml(planned ? (te ? 'ముందస్తు నిర్వహణ' : 'Planned Maintenance') : o.category) + '</span>' +
              '<span class="badge ' + (o.status === 'RESOLVED' ? 'badge-resolved' : 'badge-pending') + '">' + escHtml(outageStatusLabel(o.status)) + '</span>' +
            '</div>' +
          '</div>' +
          '<div style="font-size:0.8rem; margin:0.25rem 0;">' + escHtml(o.reason) + '</div>' +
          '<div style="font-size:0.75rem; color:var(--text-secondary);">' +
            escHtml(te ? 'ప్రారంభం' : 'Start') + ': ' + fmtDate(o.startTime) + ' • ' +
            escHtml(te ? 'పునరుద్ధరణ అంచనా' : 'Est. Restoration') + ': ' + fmtDate(o.estimatedRestoration) + ' • ' +
            escHtml(te ? 'స్తంభాలు' : 'Poles') + ': ' + escHtml(o.relatedPoleCodes || '—') +
          '</div>' +
          (btns.length ? '<div style="display:flex; flex-wrap:wrap; gap:0.45rem; margin-top:0.55rem;">' + btns.join('') + '</div>' : '') +
          '</div>';
      }).join('') : '<div class="rep-empty-box">' + escHtml(te ? 'అంతరాయాలు నమోదు కాలేదు.' : 'No power outages or scheduled maintenance in scope.') + '</div>';
    }

    var nList = document.getElementById('elecNotificationsLogList');
    if (nList) {
      var notifs = data.outageNotifications || [];
      nList.innerHTML = notifs.length ? notifs.map(function (n) {
        var ds = n.deliverySummary || {};
        return '<div class="rep-item-card">' +
          '<div class="rep-item-top"><strong>📣 ' + escHtml(n.outageRef) + ' — ' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(n.wardNumber) + ' (' + escHtml(n.affectedArea) + ')</strong>' +
          '<span class="badge badge-assigned">' + escHtml(ds.affectedHouseholdsDemoCount || 0) + ' ' + escHtml(te ? 'గృహాలు (DEMO)' : 'Households (DEMO)') + '</span></div>' +
          '<div style="font-size:0.8rem; margin:0.2rem 0;">' + escHtml(n.latestUpdate) + '</div>' +
          '<div style="font-size:0.72rem; color:var(--text-secondary);">' +
            'In-App: <strong>' + escHtml(ds.inApp || 'LIVE') + '</strong> • ' +
            'Email: <strong>' + escHtml(ds.email || 'READY') + '</strong> • ' +
            'SMS: <strong>' + escHtml(ds.sms || 'DEMO') + '</strong> • ' +
            'WhatsApp: <strong>' + escHtml(ds.whatsapp || 'DEMO') + '</strong>' +
          '</div></div>';
      }).join('') : '<div class="rep-empty-box">' + escHtml(te ? 'ఇంకా నోటిఫికేషన్లు ప్రచురించబడలేదు.' : 'No household notifications published yet.') + '</div>';
    }
  }

  function renderAnalytics(data) {
    var te = isTe();
    var el = document.getElementById('elecAnalyticsContainer');
    if (!el) return;
    var a = data.analytics || {};
    var wardFreq = a.wardOutageFrequency || {};
    var wardRows = Object.keys(wardFreq).map(function (wk) {
      return '<div style="display:flex; justify-content:space-between; padding:0.4rem 0; border-bottom:1px solid var(--border); font-size:0.82rem;">' +
        '<span>' + escHtml(wk) + '</span><strong>' + escHtml(wardFreq[wk]) + ' ' + escHtml(te ? 'అంతరాయాలు' : 'outages') + '</strong></div>';
    }).join('');
    var repPoles = (a.repeatedFaultPoles || []).map(function (rp) {
      return '<div style="display:flex; justify-content:space-between; padding:0.4rem 0; border-bottom:1px solid var(--border); font-size:0.82rem;">' +
        '<span style="font-family:var(--font-mono);">' + escHtml(rp.poleCode) + '</span><strong>' + escHtml(rp.faultCount) + ' ' + escHtml(te ? 'పనులు/లోపాలు' : 'tasks/faults') + '</strong></div>';
    }).join('');

    el.innerHTML =
      '<div class="grid-2" style="gap:1rem;">' +
        '<div class="rep-item-card">' +
          '<h4 style="margin:0 0 0.6rem;">' + escHtml(te ? 'ముందస్తు vs ఆకస్మిక అంతరాయాలు' : 'Planned Maintenance vs Emergency Failures') + '</h4>' +
          '<div style="font-size:0.84rem; display:flex; flex-direction:column; gap:0.4rem;">' +
            '<div>🗓️ ' + escHtml(te ? 'ముందస్తు నిర్వహణ' : 'Planned Maintenance') + ': <strong>' + escHtml(a.plannedOutagesCount || 0) + '</strong></div>' +
            '<div>⚡ ' + escHtml(te ? 'ఆకస్మిక అంతరాయాలు' : 'Unexpected / Emergency Failures') + ': <strong>' + escHtml(a.unexpectedOutagesCount || 0) + '</strong></div>' +
            '<div>⏱️ ' + escHtml(te ? 'సగటు పునరుద్ధరణ సమయం' : 'Avg Restoration Time') + ': <strong>' + (a.avgOutageDurationHours !== null && a.avgOutageDurationHours !== undefined ? escHtml(a.avgOutageDurationHours + ' hrs') : escHtml(te ? 'ఇంకా పునరుద్ధరించినవి లేవు' : 'Pending resolved data')) + '</strong></div>' +
          '</div>' +
        '</div>' +
        '<div class="rep-item-card">' +
          '<h4 style="margin:0 0 0.6rem;">' + escHtml(te ? 'వార్డుల వారీ అంతరాయ ఫ్రీక్వెన్సీ' : 'Ward-Wise Outage Frequency') + '</h4>' +
          (wardRows || '<div style="font-size:0.8rem; color:var(--text-secondary);">—</div>') +
        '</div>' +
      '</div>' +
      '<div class="rep-item-card" style="margin-top:0.85rem;">' +
        '<h4 style="margin:0 0 0.6rem;">' + escHtml(te ? 'తరచూ లోపాలు వచ్చే స్తంభాలు' : 'Repeated Fault & Maintenance Poles') + '</h4>' +
        (repPoles || '<div style="font-size:0.8rem; color:var(--text-secondary);">—</div>') +
      '</div>';
  }

  function renderAuditTab(data) {
    var te = isTe();
    var kpiEl = document.getElementById('elecAuditKpiRow');
    var sum = data.auditSummary || {};
    if (kpiEl) {
      var tiles = [
        { lbl: te ? 'మొత్తం ఆడిట్ అంశాలు' : 'Total Audited Events', val: sum.totalAuditEvents || 0, tone: '' },
        { lbl: te ? 'SLA ప్రమాణాల రేటు' : 'Task SLA Compliance', val: (sum.taskSlaCompliancePct != null ? sum.taskSlaCompliancePct : 100) + '%', tone: 'ok' },
        { lbl: te ? 'ధృవీకరించబడిన మరమ్మతులు' : 'Verified Repairs', val: sum.verifiedRepairs || 0, tone: 'ok' },
        { lbl: te ? 'పౌరులకు పంపిన హెచ్చరికలు' : 'Citizen Intimations Sent', val: sum.citizenIntimationsSent || 0, tone: '' }
      ];
      kpiEl.innerHTML = tiles.map(function (c) {
        return '<div class="rep-kpi-card ' + (c.tone === 'ok' ? 'is-ok' : '') + '">' +
          '<div class="rep-kpi-val">' + escHtml(c.val) + '</div>' +
          '<div class="rep-kpi-lbl">' + escHtml(c.lbl) + '</div></div>';
      }).join('');
    }
    var tbody = document.getElementById('elecAuditTableBody');
    if (!tbody) return;
    var q = (document.getElementById('elecAuditSearchInput') && document.getElementById('elecAuditSearchInput').value || '').trim().toLowerCase();
    var af = (document.getElementById('elecAuditActionFilter') && document.getElementById('elecAuditActionFilter').value || '').trim().toUpperCase();
    var rows = (data.auditLogs || []).filter(function (r) {
      if (af && String(r.actionType || '').toUpperCase().indexOf(af) < 0 && String(r.entityType || '').toUpperCase().indexOf(af) < 0) return false;
      if (!q) return true;
      return String(r.actorEmail || '').toLowerCase().indexOf(q) >= 0 ||
        String(r.entityId || '').toLowerCase().indexOf(q) >= 0 ||
        String(r.details || '').toLowerCase().indexOf(q) >= 0 ||
        String(r.wardNumber || '').indexOf(q) >= 0;
    });
    tbody.innerHTML = rows.length ? rows.map(function (r) {
      return '<tr>' +
        '<td><strong style="font-family:var(--font-mono); font-size:0.76rem;">' + escHtml(r.id) + '</strong><div style="font-size:0.72rem; color:var(--text-secondary);">' + fmtDate(r.createdAt) + '</div></td>' +
        '<td><strong>' + escHtml(r.entityType) + '</strong><div style="font-size:0.72rem; color:var(--text-secondary);">' + escHtml(r.entityId) + (r.wardNumber ? (' • ' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(r.wardNumber)) : '') + '</div></td>' +
        '<td><span class="badge badge-assigned">' + escHtml(r.actionType) + '</span></td>' +
        '<td style="font-size:0.76rem;"><div>' + escHtml(r.actorEmail || '—') + '</div><div style="color:var(--text-secondary);">' + escHtml(r.actorRole || '') + '</div></td>' +
        '<td style="font-size:0.78rem;">' + escHtml(r.details || '') + '</td>' +
        '</tr>';
    }).join('') : '<tr><td colspan="5" style="text-align:center; padding:1.2rem;">' + escHtml(te ? 'ఆడిట్ రికార్డులు కనుగొనబడలేదు.' : 'No electricity audit events match filter.') + '</td></tr>';
  }

  window.filterElectricityAudit = function () {
    if (cachedElecData) renderAuditTab(cachedElecData);
  };

  window.exportElectricityAuditCsv = async function () {
    var token = getAuthToken();
    if (!token) return;
    try {
      var resp = await fetch('/api/electricity/audit-export', {
        headers: { 'Authorization': 'Bearer ' + token }
      });
      if (!resp.ok) {
        notify('Audit export failed', 'error', '⚠️');
        return;
      }
      var csv = await resp.text();
      var blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = 'municipal_electricity_audit_log.csv';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      notify('Exported Electricity Audit CSV', 'success', '📋');
    } catch (e) {
      notify('Export failed', 'error', '⚠️');
    }
  };

  window.switchElectricityRole = async function (requestedRole) {
    var token = getAuthToken();
    if (!token || !requestedRole) return;
    try {
      var resp = await fetch('/api/electricity/switch-role', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({ role: requestedRole })
      });
      var data = await resp.json();
      if (!resp.ok || !data.success) {
        notify(data.error || 'Role switch not permitted', 'error', '🔒');
        return;
      }
      try {
        var keys = ['smart_civic_auth_session_v9', 'civic_auth_session_v1'];
        for (var i = 0; i < keys.length; i++) {
          var raw = sessionStorage.getItem(keys[i]);
          if (raw) {
            var parsed = JSON.parse(raw);
            parsed.role = data.activeRole;
            if (parsed.user) {
              parsed.user.activeRole = data.activeRole;
              if (data.authorizedRoles) parsed.user.authorizedRoles = data.authorizedRoles;
              if (data.electricityProfile) parsed.user.electricityProfile = data.electricityProfile;
            }
            sessionStorage.setItem(keys[i], JSON.stringify(parsed));
            if (keys[i] === 'smart_civic_auth_session_v9' && window.CivicAuth && typeof window.CivicAuth.saveSession === 'function') {
              window.CivicAuth.session = parsed;
            }
          }
        }
      } catch (e) {}
      hasAppliedInitialRoleTab = true;
      if (requestedRole === 'ELEC_LINEMAN') {
        window.switchElectricityTab('linemen');
      } else if (requestedRole === 'ELEC_CONTROL_OP') {
        window.switchElectricityTab('outages');
      } else {
        window.switchElectricityTab('overview');
      }
      notify((isTe() ? 'పాత్ర మారింది: ' : 'Role switched: ') + roleDisplay(data.activeRole), 'success', '🔄');
      window.refreshElectricityDashboard();
    } catch (e) {
      notify('Role switch failed', 'error', '⚠️');
    }
  };

  window.switchElectricityTab = function (tabName) {
    var key = normalizeElecTab(tabName);
    hasAppliedInitialRoleTab = true;
    applyElecTabVisibility(key);
    if (cachedElecData) {
      renderElecTabContent(key, cachedElecData);
    }
  };

  window.resetElectricityFilters = function () {
    ['elecFilterDivision', 'elecFilterSection', 'elecFilterWard'].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.value = '';
    });
    window.refreshElectricityDashboard();
  };

  window.filterElectricityPoles = function () {
    if (cachedElecData) renderPoles(cachedElecData);
  };

  window.refreshElectricityDashboard = async function () {
    var token = getAuthToken();
    if (!token) return;
    var divId = (document.getElementById('elecFilterDivision') && document.getElementById('elecFilterDivision').value) || '';
    var secId = (document.getElementById('elecFilterSection') && document.getElementById('elecFilterSection').value) || '';
    var wardNum = (document.getElementById('elecFilterWard') && document.getElementById('elecFilterWard').value) || '';
    var qs = new URLSearchParams();
    if (divId) qs.set('divisionId', divId);
    if (secId) qs.set('sectionId', secId);
    if (wardNum) qs.set('wardNumber', wardNum);

    try {
      var resp = await fetch('/api/electricity/dashboard?' + qs.toString(), {
        headers: { 'Authorization': 'Bearer ' + token }
      });
      if (!resp.ok) return;
      var data = await resp.json();
      if (!data.success) return;
      cachedElecData = data;
      populateSelectOptions(data);
      applyRolePermissionsUI(data.profile);
      renderKpis(data);
      renderOverview(data);
      renderPoles(data);
      renderLinemanTasks(data);
      renderTransformers(data);
      renderOutagesAndNotifications(data);
      renderAnalytics(data);
      renderAuditTab(data);
      applyElecTabVisibility(activeElecTab);
    } catch (e) {
      console.warn('Electricity dashboard error:', e);
    }
  };

  window.openElecPoleDetail = async function (poleCode) {
    var token = getAuthToken();
    if (!token || !poleCode) return;
    try {
      var resp = await fetch('/api/electricity/poles/' + encodeURIComponent(poleCode), {
        headers: { 'Authorization': 'Bearer ' + token }
      });
      var data = await resp.json();
      if (!resp.ok || !data.success) {
        notify(data.error || 'Failed to load pole record', 'error', '⚠️');
        return;
      }
      var p = data.pole || {};
      var te = isTe();
      var title = document.getElementById('elecPoleDetailTitle');
      var sub = document.getElementById('elecPoleDetailSub');
      var body = document.getElementById('elecPoleDetailBody');
      if (title) title.textContent = '🪜 ' + p.poleCode + ' — ' + t('common.ward', 'Ward') + ' ' + p.wardNumber;
      if (sub) sub.textContent = p.locationLabel + ' • DEMO Infrastructure Record';
      if (body) {
        var histHtml = (data.maintenanceHistory || []).map(function (h) {
          return '<div style="padding:0.45rem 0; border-bottom:1px solid var(--border); font-size:0.78rem;">' +
            '<strong>' + escHtml(h.actionType) + '</strong> (' + escHtml(h.conditionBefore || '—') + ' → ' + escHtml(h.conditionAfter || '—') + ')' +
            '<div>' + escHtml(h.notes || '') + '</div>' +
            '<div style="color:var(--text-secondary);">' + escHtml(h.performedBy) + ' • ' + fmtDate(h.createdAt) + '</div>' +
            '</div>';
        }).join('') || '<div style="font-size:0.78rem; color:var(--text-secondary);">—</div>';

        body.innerHTML =
          '<div style="display:grid; grid-template-columns:1fr 1fr; gap:0.6rem; font-size:0.82rem; margin-bottom:0.9rem;">' +
            '<div><strong>' + escHtml(te ? 'స్థితి' : 'Condition') + ':</strong> <span class="badge ' + condBadgeClass(p.conditionStatus) + '">' + escHtml(condLabel(p.conditionStatus)) + '</span></div>' +
            '<div><strong>' + escHtml(te ? 'లోప స్థితి' : 'Fault Status') + ':</strong> ' + escHtml(p.faultStatus) + '</div>' +
            '<div><strong>' + escHtml(te ? 'ట్రాన్స్‌ఫార్మర్' : 'Transformer') + ':</strong> ' + escHtml(p.transformerCode || p.transformerId) + ' (' + escHtml(p.capacityKva || 250) + ' kVA)</div>' +
            '<div><strong>' + escHtml(te ? 'ఫీడర్' : 'Feeder') + ':</strong> ' + escHtml(p.feederName || p.feederId) + '</div>' +
            '<div><strong>' + escHtml(te ? 'లైన్‌మన్' : 'Assigned Lineman') + ':</strong> ' + escHtml(p.assignedLinemanName || '—') + '</div>' +
            '<div><strong>' + escHtml(te ? 'సేవా ప్రాంతం' : 'Service Area Ref') + ':</strong> ' + escHtml(p.serviceAreaRef || '—') + '</div>' +
          '</div>' +
          '<h4 style="margin:0.5rem 0;">' + escHtml(te ? 'నిర్వహణ చరిత్ర' : 'Maintenance & Inspection History') + '</h4>' +
          histHtml;
      }
      if (typeof window.openModal === 'function') window.openModal('elecPoleDetailModal');
    } catch (e) {
      notify('Error loading pole record', 'error', '⚠️');
    }
  };

  window.openElecAssignModal = function (poleCode) {
    if (cachedElecData) populateSelectOptions(cachedElecData);
    var sel = document.getElementById('elecAssignPoleSelect');
    if (sel && poleCode) sel.value = poleCode;
    if (typeof window.openModal === 'function') window.openModal('elecAssignLinemanModal');
  };

  window.submitElecRegisterPole = async function (e) {
    if (e) e.preventDefault();
    var token = getAuthToken();
    if (!token) return;
    var payload = {
      poleCode: (document.getElementById('elecNewPoleCode') && document.getElementById('elecNewPoleCode').value || '').trim().toUpperCase(),
      wardNumber: Number(document.getElementById('elecNewPoleWard') && document.getElementById('elecNewPoleWard').value || 0),
      sectionId: document.getElementById('elecNewPoleSection') && document.getElementById('elecNewPoleSection').value,
      transformerId: document.getElementById('elecNewPoleTransformer') && document.getElementById('elecNewPoleTransformer').value,
      locationLabel: document.getElementById('elecNewPoleLoc') && document.getElementById('elecNewPoleLoc').value,
      conditionStatus: document.getElementById('elecNewPoleCond') && document.getElementById('elecNewPoleCond').value,
      assignedLinemanEmail: document.getElementById('elecNewPoleLineman') && document.getElementById('elecNewPoleLineman').value
    };
    var resp = await fetch('/api/electricity/poles', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
      body: JSON.stringify(payload)
    });
    var data = await resp.json();
    if (!resp.ok || !data.success) {
      notify(data.error || 'Failed to register pole', 'error', '⚠️');
      return;
    }
    notify('Registered Pole ' + data.poleCode, 'success', '🪜');
    if (typeof window.closeModal === 'function') window.closeModal('elecRegisterPoleModal');
    window.refreshElectricityDashboard();
  };

  window.submitElecAssignLineman = async function (e) {
    if (e) e.preventDefault();
    var token = getAuthToken();
    if (!token) return;
    var payload = {
      poleCode: document.getElementById('elecAssignPoleSelect') && document.getElementById('elecAssignPoleSelect').value,
      linemanEmail: document.getElementById('elecAssignLinemanSelect') && document.getElementById('elecAssignLinemanSelect').value,
      faultType: document.getElementById('elecAssignFaultType') && document.getElementById('elecAssignFaultType').value,
      priority: document.getElementById('elecAssignPriority') && document.getElementById('elecAssignPriority').value,
      title: document.getElementById('elecAssignTitle') && document.getElementById('elecAssignTitle').value
    };
    var resp = await fetch('/api/electricity/tasks/assign', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
      body: JSON.stringify(payload)
    });
    var data = await resp.json();
    if (!resp.ok || !data.success) {
      notify(data.error || 'Assignment failed', 'error', '⚠️');
      return;
    }
    notify('Assigned Lineman Task ' + data.taskId, 'success', '👷');
    if (typeof window.closeModal === 'function') window.closeModal('elecAssignLinemanModal');
    window.refreshElectricityDashboard();
  };

  async function postTaskAction(taskId, payload) {
    var token = getAuthToken();
    if (!token || !taskId) return;
    var resp = await fetch('/api/electricity/tasks/' + encodeURIComponent(taskId) + '/action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
      body: JSON.stringify(payload)
    });
    var data = await resp.json();
    if (!resp.ok || !data.success) {
      notify(data.error || 'Task action failed', 'error', '⚠️');
      return false;
    }
    notify('Updated task ' + taskId + ' → ' + data.status, 'success', '⚡');
    window.refreshElectricityDashboard();
    return true;
  }

  window.openElecLinemanActionModal = function (taskId, defaultMode) {
    var idEl = document.getElementById('elecLmTaskId');
    var selEl = document.getElementById('elecLmActionSelect');
    var notesEl = document.getElementById('elecLmNotes');
    if (idEl) idEl.value = taskId;
    if (selEl && defaultMode) selEl.value = defaultMode;
    if (notesEl) notesEl.value = '';
    if (typeof window.openModal === 'function') window.openModal('elecLinemanActionModal');
  };

  window.submitElecLinemanModalAction = async function (e) {
    if (e) e.preventDefault();
    var taskId = document.getElementById('elecLmTaskId') && document.getElementById('elecLmTaskId').value;
    var action = document.getElementById('elecLmActionSelect') && document.getElementById('elecLmActionSelect').value;
    var beforePhoto = document.getElementById('elecLmBeforePhoto') && document.getElementById('elecLmBeforePhoto').value;
    var afterPhoto = document.getElementById('elecLmAfterPhoto') && document.getElementById('elecLmAfterPhoto').value;
    var notes = document.getElementById('elecLmNotes') && document.getElementById('elecLmNotes').value;
    var ok = await postTaskAction(taskId, {
      action: action,
      beforePhoto: beforePhoto,
      afterPhoto: afterPhoto,
      notes: notes,
      faultType: action === 'REPORT_FAULT' ? 'Reported Field Fault' : ''
    });
    if (ok && typeof window.closeModal === 'function') window.closeModal('elecLinemanActionModal');
  };

  window.submitElecRegisterOutage = async function (e) {
    if (e) e.preventDefault();
    var token = getAuthToken();
    if (!token) return;
    var cat = document.getElementById('elecOutCategory') && document.getElementById('elecOutCategory').value;
    var payload = {
      wardNumber: Number(document.getElementById('elecOutWard') && document.getElementById('elecOutWard').value || 0),
      category: cat,
      isPlanned: cat === 'Planned maintenance',
      sectionId: document.getElementById('elecOutSection') && document.getElementById('elecOutSection').value,
      estimatedHours: Number(document.getElementById('elecOutHours') && document.getElementById('elecOutHours').value || 2),
      affectedArea: document.getElementById('elecOutArea') && document.getElementById('elecOutArea').value,
      relatedPoleCodes: document.getElementById('elecOutPoles') && document.getElementById('elecOutPoles').value,
      reason: document.getElementById('elecOutReason') && document.getElementById('elecOutReason').value
    };
    var resp = await fetch('/api/electricity/outages', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
      body: JSON.stringify(payload)
    });
    var data = await resp.json();
    if (!resp.ok || !data.success) {
      notify(data.error || 'Failed to register outage', 'error', '⚠️');
      return;
    }
    notify('Registered Outage ' + data.outageRef, 'success', '🚨');
    if (typeof window.closeModal === 'function') window.closeModal('elecRegisterOutageModal');
    window.refreshElectricityDashboard();
  };

  function populatePubOutagePicker(selectedOutageId) {
    var sel = document.getElementById('elecPubOutageSelect');
    if (!sel) return;
    var outages = (cachedElecData && cachedElecData.outages) ? cachedElecData.outages : [];
    sel.innerHTML = '<option value="__QUICK_BROADCAST__">📢 Quick Broadcast: New Citizen Power Outage Notice</option>' +
      outages.filter(function (o) { return o.status !== 'RESOLVED'; }).map(function (o) {
        return '<option value="' + escHtml(o.id) + '">' + escHtml(o.outageRef + ' — Ward ' + o.wardNumber + ' (' + o.affectedArea + ') [' + o.status + ']') + '</option>';
      }).join('');
    if (selectedOutageId) sel.value = selectedOutageId;
    window.handleElecPubOutageSelectChange();
  }

  window.handleElecPubOutageSelectChange = function () {
    var sel = document.getElementById('elecPubOutageSelect');
    var oid = document.getElementById('elecPubOutageId');
    var info = document.getElementById('elecPubOutageInfo');
    var adhoc = document.getElementById('elecPubAdHocFields');
    var val = sel ? sel.value : '__QUICK_BROADCAST__';
    if (oid) oid.value = val;
    if (val === '__QUICK_BROADCAST__') {
      if (adhoc) adhoc.style.display = 'block';
      if (info) info.textContent = isTe() ? 'వార్డు పౌరులకు తక్షణ విద్యుత్ అంతరాయ సమాచారం పంపండి' : 'Creates outage advisory & intimates Ward Citizens immediately';
    } else {
      if (adhoc) adhoc.style.display = 'none';
      if (info && sel) info.textContent = sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].text : val;
    }
  };

  window.applyElecPubTemplate = function (tplKey) {
    var msgEn = document.getElementById('elecPubMessage');
    var msgTe = document.getElementById('elecPubMessageTe');
    if (!msgEn) return;
    if (tplKey === 'emergency') {
      msgEn.value = 'Emergency feeder isolation active for repair. Electricity Lineman crew dispatched on site; restoration expected within 2 hours.';
      if (msgTe) msgTe.value = 'అత్యవసర మరమ్మతుల కారణంగా ఫీడర్ నిలిపివేయబడింది. లైన్‌మన్ బృందం క్షేత్రంలో ఉంది; 2 గంటల్లో విద్యుత్ పునరుద్ధరించబడుతుంది.';
    } else if (tplKey === 'planned') {
      msgEn.value = 'Planned preventive maintenance shutdown scheduled. Please complete pumping & device charging ahead of window.';
      if (msgTe) msgTe.value = 'ముందస్తు నిర్వహణ కారణంగా విద్యుత్ అంతరాయం ఉంటుంది. దయచేసి ముందే అవసరమైన ఏర్పాట్లు చేసుకోండి.';
    } else if (tplKey === 'restored') {
      msgEn.value = 'Power supply has been safely restored to all affected transformers and households in the ward.';
      if (msgTe) msgTe.value = 'వార్డులోని అన్ని ట్రాన్స్‌ఫార్మర్లు మరియు గృహాలకు విద్యుత్ సరఫరా సురక్షితంగా పునరుద్ధరించబడింది.';
    }
  };

  window.openElecQuickIntimationModal = function () {
    populatePubOutagePicker('__QUICK_BROADCAST__');
    var msg = document.getElementById('elecPubMessage');
    var msgTe = document.getElementById('elecPubMessageTe');
    if (msg) msg.value = '';
    if (msgTe) msgTe.value = '';
    if (typeof window.openModal === 'function') window.openModal('elecPublishNotifModal');
  };

  window.openElecPublishNotifModal = function (outageId, infoText) {
    populatePubOutagePicker(outageId || '__QUICK_BROADCAST__');
    var info = document.getElementById('elecPubOutageInfo');
    var msg = document.getElementById('elecPubMessage');
    var msgTe = document.getElementById('elecPubMessageTe');
    if (info && infoText) info.textContent = infoText;
    if (msg) msg.value = '';
    if (msgTe) msgTe.value = '';
    if (typeof window.openModal === 'function') window.openModal('elecPublishNotifModal');
  };

  window.submitElecPublishNotif = async function (e) {
    if (e) e.preventDefault();
    var token = getAuthToken();
    if (!token) return;
    var sel = document.getElementById('elecPubOutageSelect');
    var outageId = (sel && sel.value) || (document.getElementById('elecPubOutageId') && document.getElementById('elecPubOutageId').value) || '__QUICK_BROADCAST__';
    var latestUpdate = document.getElementById('elecPubMessage') && document.getElementById('elecPubMessage').value;
    var messageTe = document.getElementById('elecPubMessageTe') && document.getElementById('elecPubMessageTe').value;
    var channels = [];
    document.querySelectorAll('.elec-chan-chk:checked').forEach(function (cb) { channels.push(cb.value); });
    if (!channels.length) channels = ['IN_APP'];
    var cat = document.getElementById('elecPubCategory') && document.getElementById('elecPubCategory').value;
    var bodyPayload = {
      outageId: outageId,
      latestUpdate: latestUpdate,
      messageTe: messageTe,
      channels: channels
    };
    if (outageId === '__QUICK_BROADCAST__') {
      bodyPayload.wardNumber = Number(document.getElementById('elecPubWard') && document.getElementById('elecPubWard').value || 12);
      bodyPayload.category = cat || 'Emergency power failure';
      bodyPayload.isPlanned = cat === 'Planned maintenance';
      bodyPayload.affectedArea = (document.getElementById('elecPubArea') && document.getElementById('elecPubArea').value || '').trim() || ('Ward ' + bodyPayload.wardNumber + ' Distribution Feeder Area');
      bodyPayload.estimatedHours = Number(document.getElementById('elecPubHours') && document.getElementById('elecPubHours').value || 2);
    }
    var resp = await fetch('/api/electricity/notifications/publish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
      body: JSON.stringify(bodyPayload)
    });
    var data = await resp.json();
    if (!resp.ok || !data.success) {
      notify(data.error || 'Failed to publish household notification', 'error', '⚠️');
      return;
    }
    notify('Citizen outage intimation sent (In-App Live + SMS/WhatsApp DEMO Preview)', 'success', '📣');
    if (typeof window.closeModal === 'function') window.closeModal('elecPublishNotifModal');
    window.refreshElectricityDashboard();
  };

  // Public / Citizen Outage Strip & Modal (Zero PII exposed)
  window.loadCitizenPublicOutageStrip = async function () {
    var sumEl = document.getElementById('citizenElecOutageSummaryText');
    if (!sumEl) return;
    try {
      var resp = await fetch('/api/electricity/public/outages');
      if (!resp.ok) return;
      var data = await resp.json();
      if (!data.success) return;
      var actCnt = (data.activeOutages || []).length;
      var planCnt = (data.plannedMaintenance || []).length;
      var latestNotif = (data.notifications || [])[0];
      var te = isTe();
      var extra = latestNotif ? (' • 📣 W' + latestNotif.wardNumber + ': ' + String(latestNotif.latestUpdate || '').slice(0, 72)) : '';
      sumEl.textContent = te
        ? (actCnt + ' ప్రస్తుత విద్యుత్ అంతరాయాలు • ' + planCnt + ' షెడ్యూల్ నిర్వహణలు' + extra)
        : (actCnt + ' active outage(s) • ' + planCnt + ' scheduled maintenance notice(s)' + extra);
    } catch (e) {}
  };

  window.openCitizenPublicOutageModal = async function () {
    var body = document.getElementById('citizenPublicOutageBody');
    if (body) body.innerHTML = '<div style="padding:1rem;">Loading public power advisories...</div>';
    if (typeof window.openModal === 'function') window.openModal('citizenPublicOutageModal');
    try {
      var resp = await fetch('/api/electricity/public/outages');
      var data = await resp.json();
      if (!body || !data.success) return;
      var te = isTe();
      var safety = te ? data.safetyNoticeTe : data.safetyNoticeEn;
      var notifHtml = (data.notifications || []).map(function (n) {
        return '<div class="rep-item-card" style="border-left:4px solid #b45309;">' +
          '<strong>📣 ' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(n.wardNumber) + ' (' + escHtml(n.affectedArea) + ') • ' + escHtml(n.outageRef) + '</strong>' +
          '<div style="font-size:0.82rem; margin:0.25rem 0; font-weight:600;">' + escHtml(n.latestUpdate) + '</div>' +
          '<div style="font-size:0.74rem; color:var(--text-secondary);">' + escHtml(n.outageType) + ' • ' + escHtml(te ? 'పునరుద్ధరణ అంచనా' : 'Est. Restoration') + ': ' + fmtDate(n.expectedRestoration) + '</div>' +
          '</div>';
      }).join('') || '<div class="rep-empty-box">' + escHtml(te ? 'పౌర హెచ్చరికలు లేవు.' : 'No recent outage advisories.') + '</div>';

      var activeHtml = (data.activeOutages || []).map(function (o) {
        return '<div class="rep-item-card" style="border-left:4px solid #dc2626;">' +
          '<strong>⚡ ' + escHtml(o.outageRef) + ' — ' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(o.wardNumber) + ' (' + escHtml(o.affectedArea) + ')</strong>' +
          '<div style="font-size:0.8rem; margin:0.2rem 0;">' + escHtml(o.reason) + '</div>' +
          '<div style="font-size:0.74rem; color:var(--text-secondary);">' + escHtml(te ? 'పునరుద్ధరణ అంచనా' : 'Est. Restoration') + ': ' + fmtDate(o.estimatedRestoration) + '</div>' +
          '</div>';
      }).join('') || '<div class="rep-empty-box">' + escHtml(te ? 'ప్రస్తుతం ఆకస్మిక అంతరాయాలు లేవు.' : 'No active emergency outages reported.') + '</div>';

      var planHtml = (data.plannedMaintenance || []).map(function (o) {
        return '<div class="rep-item-card" style="border-left:4px solid #0284c7;">' +
          '<strong>🗓️ ' + escHtml(o.outageRef) + ' — ' + escHtml(t('common.ward', 'Ward')) + ' ' + escHtml(o.wardNumber) + ' (' + escHtml(o.affectedArea) + ')</strong>' +
          '<div style="font-size:0.8rem; margin:0.2rem 0;">' + escHtml(o.reason) + '</div>' +
          '<div style="font-size:0.74rem; color:var(--text-secondary);">' + fmtDate(o.startTime) + ' → ' + fmtDate(o.estimatedRestoration) + '</div>' +
          '</div>';
      }).join('') || '<div class="rep-empty-box">' + escHtml(te ? 'షెడ్యూల్ చేసిన నిర్వహణ లేదు.' : 'No upcoming scheduled maintenance.') + '</div>';

      body.innerHTML =
        '<div style="background:#fef2f2; border:1px solid #fecaca; color:#991b1b; padding:0.75rem; border-radius:8px; font-size:0.8rem; font-weight:700; margin-bottom:0.9rem;">⚠️ ' + escHtml(safety) + '</div>' +
        '<h4 style="margin:0 0 0.5rem;">' + escHtml(te ? 'తాజా పౌర విద్యుత్ హెచ్చరికలు' : 'Latest Citizen Power Intimations') + '</h4>' +
        '<div class="rep-card-list" style="margin-bottom:0.9rem;">' + notifHtml + '</div>' +
        '<h4 style="margin:0 0 0.5rem;">' + escHtml(te ? 'ప్రస్తుత విద్యుత్ అంతరాయాలు' : 'Active Power Outages') + '</h4>' +
        '<div class="rep-card-list">' + activeHtml + '</div>' +
        '<h4 style="margin:1rem 0 0.5rem;">' + escHtml(te ? 'షెడ్యూల్ చేసిన నిర్వహణ' : 'Scheduled Maintenance') + '</h4>' +
        '<div class="rep-card-list">' + planHtml + '</div>';
    } catch (e) {}
  };

  window.openEmergencyElectricalReportModal = function () {
    if (typeof window.openReportModal === 'function') {
      window.openReportModal();
    }
    var desc = document.getElementById('reportDescInput');
    if (desc && !desc.value.trim()) {
      desc.value = isTe()
        ? 'తెగిపడిన విద్యుత్ తీగ / దెబ్బతిన్న విద్యుత్ స్తంభం — వెంటనే విద్యుత్ లైన్‌మన్ సహాయం అవసరం'
        : 'Fallen electrical wire / damaged electricity pole sparking hazard — urgent Electricity Department inspection required';
      if (typeof window.triggerRealtimeTriage === 'function') {
        window.triggerRealtimeTriage(desc.value);
      }
    }
    notify(
      isTe()
        ? 'భద్రతా హెచ్చరిక: తెగిపడిన విద్యుత్ తీగలకు కనీసం 10 మీటర్ల దూరంలో ఉండండి.'
        : 'SAFETY WARNING: Keep away from fallen wires or damaged poles — do not touch.',
      'warning',
      '⚠️'
    );
  };

  // Delegated click handler inside Electricity Master View (strict XSS hygiene: zero inline ID interpolation)
  document.addEventListener('click', function (ev) {
    var btn = ev.target && ev.target.closest ? ev.target.closest('[data-elec-action]') : null;
    if (!btn) return;
    var act = btn.getAttribute('data-elec-action');
    if (act === 'filter-div') {
      var divSel = document.getElementById('elecFilterDivision');
      if (divSel) {
        divSel.value = btn.getAttribute('data-ref') || '';
        window.refreshElectricityDashboard();
      }
    } else if (act === 'pole-detail') {
      window.openElecPoleDetail(btn.getAttribute('data-pole'));
    } else if (act === 'open-assign') {
      window.openElecAssignModal(btn.getAttribute('data-pole'));
    } else if (act === 'accept-task') {
      postTaskAction(btn.getAttribute('data-task'), { action: 'ACCEPT', notes: 'Accepted by Lineman' });
    } else if (act === 'open-lm-modal') {
      window.openElecLinemanActionModal(btn.getAttribute('data-task'), btn.getAttribute('data-mode'));
    } else if (act === 'verify-task') {
      postTaskAction(btn.getAttribute('data-task'), { action: 'VERIFY', notes: 'Verified safe and operational by Electricity Officer' });
    } else if (act === 'open-pub-notif') {
      window.openElecPublishNotifModal(btn.getAttribute('data-outage'), btn.getAttribute('data-ref'));
    } else if (act === 'outage-status') {
      var token = getAuthToken();
      if (!token) return;
      fetch('/api/electricity/outages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify({
          outageId: btn.getAttribute('data-outage'),
          status: btn.getAttribute('data-status')
        })
      }).then(function (r) { return r.json(); }).then(function (d) {
        if (d.success) {
          notify('Outage status → ' + d.status, 'success', '⚡');
          window.refreshElectricityDashboard();
        } else {
          notify(d.error || 'Failed to update outage', 'error', '⚠️');
        }
      });
    }
  });
})();
