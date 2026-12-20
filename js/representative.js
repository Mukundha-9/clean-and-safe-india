/* =========================================================================
   Smart Civic Connect — Corporator & Mayor Management Module Frontend
   Integrates:
   - Single Municipal Login Role Switcher (Server-Validated RBAC)
   - Ward-Level Corporator Dashboard & History Modal
   - City-Wide Mayor 66-Ward Dashboard & Comparison Matrix
   - Unified Notification Centre (48h Escalations + Daily Reports)
   - Automated Daily Report Archive, Delivery Status & PDF Download
   ========================================================================= */

(function() {
  'use strict';

  const ROLE_META = {
    MUNICIPAL_OFFICER: { label: 'Municipal Dept', icon: '🛡️' },
    CORPORATOR: { label: 'Corporator', icon: '🏛️' },
    MAYOR: { label: 'Mayor', icon: '👑' }
  };

  let mayorWardComparisonCache = [];
  let repReportsCache = {};

  function _lang() {
    return (window.CivicI18n && window.CivicI18n.getLanguage) ? window.CivicI18n.getLanguage() : 'en';
  }
  function _isTe() { return _lang() === 'te'; }
  function _t(key, vars) {
    return (window.CivicI18n && typeof window.CivicI18n.t === 'function') ? window.CivicI18n.t(key, vars) : key;
  }
  function _tStatus(s) {
    return (window.CivicI18n && typeof window.CivicI18n.tStatus === 'function') ? window.CivicI18n.tStatus(s) : String(s || '');
  }
  function _tDept(d, fallback) {
    return (window.CivicI18n && typeof window.CivicI18n.tDept === 'function') ? window.CivicI18n.tDept(d, fallback) : (fallback || String(d || ''));
  }
  function _tSev(s) {
    return (window.CivicI18n && typeof window.CivicI18n.tSeverity === 'function') ? window.CivicI18n.tSeverity(s) : String(s || '');
  }
  function getRoleLabel(role) {
    if (role === 'MUNICIPAL_OFFICER') return _isTe() ? 'మున్సిపల్ విభాగం' : 'Municipal Dept';
    if (role === 'CORPORATOR') return _t('common.corporator', 'Corporator');
    if (role === 'MAYOR') return _t('common.mayor', 'Mayor');
    return (ROLE_META[role] && ROLE_META[role].label) || role;
  }

  function getAuthHeaders() {
    const headers = { 'Content-Type': 'application/json' };
    const token = (typeof window.auth !== 'undefined' && window.auth.getToken) ? window.auth.getToken() : null;
    if (token) headers['Authorization'] = `Bearer ${token}`;
    return headers;
  }

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function fmtDate(ms) {
    if (!ms) return '—';
    try {
      return new Date(Number(ms)).toLocaleString('en-IN', {
        timeZone: 'Asia/Kolkata',
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
      }) + ' IST';
    } catch (e) {
      return String(ms);
    }
  }

  window.togglePasswordSetupPanel = function() {
    const panel = document.getElementById('passwordSetupPanel');
    if (panel) panel.style.display = panel.style.display === 'none' ? 'block' : 'none';
  };

  window.fillMunicipalRoleCreds = function(email) {
    const emailInput = document.getElementById('authEmailInput');
    const passInput = document.getElementById('authPasswordInput');
    if (emailInput) emailInput.value = email;
    if (passInput) passInput.value = 'KmcDemo@2026';
    if (typeof window.showToast === 'function') {
      window.showToast(`Loaded Municipal credentials for ${email}`, 'info', '🔑');
    }
  };

  window.requestPasswordSetupOtp = async function() {
    const email = (document.getElementById('pwSetupEmail')?.value || '').trim();
    if (!email) {
      if (typeof window.showToast === 'function') window.showToast('Enter your registered email first.', 'warning', '✉️');
      return;
    }
    try {
      const resp = await fetch('/api/auth/request-password-setup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email })
      });
      const data = await resp.json();
      if (typeof window.showToast === 'function') {
        window.showToast(data.message || data.error || 'Setup request processed.', data.success ? 'info' : 'error', '🔐');
      }
    } catch (e) {}
  };

  window.submitPasswordSetup = async function() {
    const email = (document.getElementById('pwSetupEmail')?.value || '').trim();
    const setupToken = (document.getElementById('pwSetupToken')?.value || '').trim();
    const newPassword = (document.getElementById('pwSetupNewPass')?.value || '').trim();
    try {
      const resp = await fetch('/api/auth/complete-password-setup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, setupToken, newPassword })
      });
      const data = await resp.json();
      if (typeof window.showToast === 'function') {
        window.showToast(data.message || data.error || 'Unable to set password.', data.success ? 'reward' : 'error', data.success ? '✅' : '⚠️');
      }
      if (data.success) {
        const panel = document.getElementById('passwordSetupPanel');
        if (panel) panel.style.display = 'none';
      }
    } catch (e) {}
  };

  function renderRoleSwitcher(activeRole, authorizedRoles, assignedWard) {
    const wrap = document.getElementById('munRoleSwitcherWrap');
    if (!wrap) return;

    const roles = Array.isArray(authorizedRoles) && authorizedRoles.length
      ? authorizedRoles
      : [{ role: activeRole || 'MUNICIPAL_OFFICER', wardNumber: assignedWard || null }];

    if (roles.length <= 1) {
      const only = roles[0];
      const meta = ROLE_META[only.role] || { label: only.role, icon: '🛡️' };
      const rLabel = getRoleLabel(only.role);
      const wardTxt = only.role === 'CORPORATOR' && (only.wardNumber || assignedWard)
        ? ` (${_isTe() ? 'వార్డు' : 'Ward'} ${only.wardNumber || assignedWard})`
        : (only.role === 'MAYOR' ? ' (KMC)' : '');
      wrap.innerHTML = `<span class="rep-role-static-pill">${meta.icon} <strong>${esc(rLabel + wardTxt)}</strong></span>`;
      return;
    }

    wrap.innerHTML = roles.map(r => {
      const meta = ROLE_META[r.role] || { label: r.role, icon: '🛡️' };
      const rLabel = getRoleLabel(r.role);
      const isAct = r.role === activeRole;
      const suffix = (r.role === 'CORPORATOR' && r.wardNumber) ? ` ${_isTe() ? 'వా' : 'W'}${r.wardNumber}` : '';
      return `
        <button type="button"
          class="rep-role-switch-btn ${isAct ? 'active' : ''}"
          data-role="${esc(r.role)}"
          onclick="window.switchMunicipalRole('${esc(r.role)}')"
          title="${esc(rLabel)}">
          <span>${meta.icon}</span>
          <span>${esc(rLabel + suffix)}</span>
        </button>`;
    }).join('');
  }

  window.switchMunicipalRole = async function(targetRole) {
    try {
      const resp = await fetch('/api/auth/switch-role', {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ role: targetRole })
      });
      const data = await resp.json();
      if (!resp.ok || !data.success) {
        if (typeof window.showToast === 'function') {
          window.showToast(data.error || _t('modal.roleSwitchRejected', 'Role switch rejected by server.'), 'error', '🔒');
        }
        return false;
      }

      if (window.auth && window.auth.session) {
        const nextSession = {
          ...window.auth.session,
          user: {
            ...(window.auth.session.user || {}),
            ...(data.user || {}),
            activeRole: data.activeRole,
            authorizedRoles: data.authorizedRoles,
            assignedWardNumber: data.assignedWardNumber,
            corporatorName: data.corporatorName,
            mayorName: data.mayorName
          }
        };
        window.auth.saveSession(nextSession);
      }

      if (typeof window.showToast === 'function') {
        const meta = ROLE_META[data.activeRole] || { label: data.activeRole, icon: '🏛️' };
        const roleTxt = getRoleLabel(data.activeRole);
        const msg = _isTe()
          ? `చురుకైన పాత్ర ${roleTxt} కు మార్చబడింది`
          : `Switched active perspective to ${roleTxt || meta.label}`;
        window.showToast(msg, 'reward', meta.icon);
      }
      await window.syncMunicipalPerspectiveFromAuth(true);
      return true;
    } catch (err) {
      if (typeof window.showToast === 'function') {
        window.showToast(_isTe() ? 'పాత్రను మార్చడం విఫలమైంది.' : 'Failed to switch role.', 'error', '⚠️');
      }
      return false;
    }
  };

  window.syncMunicipalPerspectiveFromAuth = async function(skipFetchMe = false) {
    const user = (window.auth && window.auth.getUser) ? window.auth.getUser() : null;
    if (!user) return;

    let activeRole = user.activeRole || 'MUNICIPAL_OFFICER';
    let authorizedRoles = user.authorizedRoles || [];
    let assignedWard = user.assignedWardNumber || null;
    let repUser = user;

    if (!skipFetchMe) {
      try {
        const resp = await fetch('/api/auth/me', { headers: getAuthHeaders() });
        if (resp.ok) {
          const me = await resp.json();
          if (me && me.success) {
            activeRole = me.activeRole || activeRole;
            authorizedRoles = me.authorizedRoles || authorizedRoles;
            assignedWard = me.assignedWardNumber || assignedWard;
            repUser = { ...(user || {}), ...(me.user || {}), activeRole, authorizedRoles, assignedWardNumber: assignedWard };
            if (window.auth && window.auth.session) {
              window.auth.session.user = repUser;
              try {
                sessionStorage.setItem('smart_civic_auth_session_v9', JSON.stringify(window.auth.session));
              } catch (e) {}
            }
          }
        }
      } catch (e) {}
    }

    renderRoleSwitcher(activeRole, authorizedRoles, assignedWard);
    if (typeof window.renderOfficialBrandingHeaders === 'function') {
      window.renderOfficialBrandingHeaders();
    }

    const deptWrap = document.getElementById('munDeptPerspectiveWrap');
    const deptPills = document.getElementById('munDeptNavPills');
    const corpView = document.getElementById('corporatorPerspectiveView');
    const mayorView = document.getElementById('mayorPerspectiveView');
    const topTitle = document.getElementById('munTopbarBrandTitle');
    const topSub = document.getElementById('munTopbarBrandSub');

    if (activeRole === 'CORPORATOR') {
      if (deptWrap) deptWrap.style.display = 'none';
      if (deptPills) deptPills.style.display = 'none';
      if (mayorView) mayorView.style.display = 'none';
      if (corpView) corpView.style.display = 'block';
      if (topTitle) topTitle.textContent = _isTe() ? `వార్డు ${assignedWard || ''} కార్పొరేటర్` : `Ward ${assignedWard || ''} Corporator`;
      if (topSub) topSub.textContent = `${repUser.corporatorName || repUser.name || _t('common.corporator')} • ${_t('common.kmc')}`;
      await window.loadCorporatorDashboard();
    } else if (activeRole === 'MAYOR') {
      if (deptWrap) deptWrap.style.display = 'none';
      if (deptPills) deptPills.style.display = 'none';
      if (corpView) corpView.style.display = 'none';
      if (mayorView) mayorView.style.display = 'block';
      if (topTitle) topTitle.textContent = _isTe() ? 'మేయర్ నగర కమాండ్' : 'Mayor City Command';
      if (topSub) topSub.textContent = `${repUser.mayorName || 'Akula Bhavani'} • ${_t('mayor.allWardsOpt')}`;
      populateMayorWardFilter();
      await window.loadMayorDashboard();
    } else {
      if (corpView) corpView.style.display = 'none';
      if (mayorView) mayorView.style.display = 'none';
      if (deptWrap) deptWrap.style.display = 'block';
      if (deptPills) deptPills.style.display = '';
      if (topTitle) topTitle.textContent = _t('municipal.brandTitle');
      if (topSub) topSub.textContent = _t('municipal.brandSub', _isTe() ? 'కంట్రోల్ రూమ్ • శ్రీ ఎం. హరి నారాయణన్ (మున్సిపల్ కమిషనర్)' : 'Control Room • Shri M. Hari Narayanan (Municipal Commissioner)');
    }

    await window.refreshRepNotificationsBadge();
  };

  function populateMayorWardFilter() {
    const sel = document.getElementById('mayorFilterWard');
    if (!sel) return;
    const prev = sel.value || 'all';
    const wWord = _isTe() ? 'వార్డు' : 'Ward';
    let html = `<option value="all">${esc(_t('mayor.allWardsOpt', 'All 66 Wards'))}</option>`;
    for (let i = 1; i <= 66; i++) {
      html += `<option value="${i}">${wWord} ${i}</option>`;
    }
    sel.innerHTML = html;
    sel.value = prev;
  }

  window.switchCorporatorTab = function(tabName) {
    document.querySelectorAll('.corp-subtab-pane').forEach(p => { p.style.display = 'none'; });
    document.querySelectorAll('[data-corp-tab]').forEach(b => b.classList.remove('active'));
    const pane = document.getElementById(`corpTab_${tabName}`);
    const btn = document.querySelector(`[data-corp-tab="${tabName}"]`);
    if (pane) pane.style.display = 'block';
    if (btn) btn.classList.add('active');
    if (tabName === 'reports') window.loadRepDailyReports('corp');
  };

  window.switchMayorTab = function(tabName) {
    document.querySelectorAll('.mayor-subtab-pane').forEach(p => { p.style.display = 'none'; });
    document.querySelectorAll('[data-mayor-tab]').forEach(b => b.classList.remove('active'));
    const pane = document.getElementById(`mayorTab_${tabName}`);
    const btn = document.querySelector(`[data-mayor-tab="${tabName}"]`);
    if (pane) pane.style.display = 'block';
    if (btn) btn.classList.add('active');
    if (tabName === 'reports') window.loadRepDailyReports('mayor');
    if (tabName === 'wards') window.renderMayorWardComparisonTable();
  };

  window.resetCorporatorFilters = function() {
    ['corpFilterSearch', 'corpFilterDateFrom', 'corpFilterDateTo'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = '';
    });
    ['corpFilterCategory', 'corpFilterSeverity', 'corpFilterStatus'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = 'all';
    });
    window.loadCorporatorDashboard();
  };

  window.resetMayorFilters = function() {
    ['mayorFilterDateFrom', 'mayorFilterDateTo'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = '';
    });
    ['mayorFilterWard', 'mayorFilterDept', 'mayorFilterCategory', 'mayorFilterSeverity', 'mayorFilterStatus', 'mayorFilterSla'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = 'all';
    });
    window.loadMayorDashboard();
  };

  function renderMetricTiles(containerId, metrics, extraCardsHtml = '') {
    const el = document.getElementById(containerId);
    if (!el || !metrics) return;
    const hrUnit = _isTe() ? 'గం' : 'h';
    const cards = [
      { label: _t('kpi.totalComplaints', 'Total Complaints'), val: metrics.totalComplaints, tone: 'primary' },
      { label: _t('kpi.receivedToday', 'Received Today'), val: metrics.receivedToday, tone: 'info' },
      { label: _t('kpi.pending', 'Pending'), val: metrics.pendingComplaints, tone: 'warning' },
      { label: _t('kpi.inProgress', 'In Progress'), val: metrics.inProgressComplaints, tone: 'info' },
      { label: _t('kpi.resolved', 'Resolved'), val: metrics.resolvedComplaints, tone: 'success' },
      { label: _t('kpi.overdue', 'Overdue (>48h)'), val: metrics.overdueComplaints, tone: 'danger' },
      { label: _t('kpi.approaching48h', 'Approaching 48h'), val: metrics.approachingSlaComplaints, tone: 'warning' },
      { label: _t('kpi.escalations48h', '48h Escalations'), val: metrics.escalatedComplaints, tone: 'danger' },
      { label: _t('kpi.avgResolution', 'Avg Resolution'), val: `${metrics.averageResolutionHours}${hrUnit}`, tone: 'primary' },
      { label: _t('kpi.resolutionRate', 'Resolution Rate'), val: `${metrics.resolutionRatePercent}%`, tone: 'success' }
    ];
    el.innerHTML = cards.map(c => `
      <div class="rep-kpi-card tone-${c.tone}">
        <div class="rep-kpi-label">${esc(c.label)}</div>
        <div class="rep-kpi-val">${esc(c.val)}</div>
      </div>
    `).join('') + extraCardsHtml;
  }

  function renderEscalationsCards(containerId, list) {
    const el = document.getElementById(containerId);
    if (!el) return;
    if (!list || !list.length) {
      el.innerHTML = `<div class="rep-empty-box">${esc(_t('corporator.noEscalations', 'No 48-hour SLA escalations recorded in this scope.'))}</div>`;
      return;
    }
    const te = _isTe();
    el.innerHTML = list.map(e => `
      <div class="rep-item-card is-escalation">
        <div class="rep-item-top">
          <div>
            <span class="rep-esc-pill">🚨 ${esc(e.escalationLevel || 'SLA_48H_BREACH')}</span>
            <strong class="rep-item-id">#${esc(e.issueId)}</strong>
            ${e.wardNumber ? `<span class="rep-ward-tag">${te ? 'వార్డు' : 'Ward'} ${esc(e.wardNumber)} • ${esc(e.corporatorName || '')}</span>` : ''}
          </div>
          <span class="rep-time-meta">${te ? 'ఎస్కలేట్ సమయం:' : 'Escalated:'} ${fmtDate(e.escalationTimestamp)}</span>
        </div>
        <div class="rep-item-desc" data-no-translate="true">${esc(e.complaintCategory || 'Civic Issue')}: ${esc(e.complaintDescription)}</div>
        <div class="rep-item-foot">
          <span><strong>${te ? 'బాధ్యత గల అధికారి/విభాగం:' : 'Responsible Authority:'}</strong> ${esc(_tDept(e.responsibleDepartment, e.responsibleAuthority || e.responsibleDepartment))}</span>
          <span><strong>${te ? 'ఉల్లంఘన సమయ స్థితి:' : 'Status at Breach:'}</strong> ${esc(_tStatus(e.complaintStatusAtEscalation))} • <strong>${te ? 'గడిచిన సమయం:' : 'Elapsed:'}</strong> ${esc(e.hoursElapsed)}${te ? 'గం' : 'h'}</span>
          <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(e.issueId)}')">🔍 ${esc(_t('corporator.inspectHistory', 'Inspect History'))}</button>
        </div>
      </div>
    `).join('');
  }

  window.loadCorporatorDashboard = async function() {
    const q = new URLSearchParams({
      search: document.getElementById('corpFilterSearch')?.value || '',
      category: document.getElementById('corpFilterCategory')?.value || 'all',
      severity: document.getElementById('corpFilterSeverity')?.value || 'all',
      status: document.getElementById('corpFilterStatus')?.value || 'all',
      dateFrom: document.getElementById('corpFilterDateFrom')?.value || '',
      dateTo: document.getElementById('corpFilterDateTo')?.value || ''
    });
    try {
      const resp = await fetch(`/api/corporator/dashboard?${q.toString()}`, { headers: getAuthHeaders() });
      const data = await resp.json();
      if (!resp.ok || !data.success) {
        if (typeof window.showToast === 'function' && data.error) window.showToast(data.error, 'error', '⚠️');
        return;
      }

      const hEl = document.getElementById('corpWardHeading');
      const sEl = document.getElementById('corpWardSub');
      const te = _isTe();
      if (hEl) hEl.textContent = te ? `వార్డు ${data.wardNumber} — ${data.corporatorName}` : `Ward ${data.wardNumber} — ${data.corporatorName}`;
      if (sEl) sEl.textContent = te ? `మేయర్: ${data.mayorName} • కేటాయించిన వార్డు పర్యవేక్షణ (విభాగ రూటింగ్ యథాతథంగా ఉంటుంది)` : `Mayor: ${data.mayorName} • Assigned Ward Monitoring (Department Routing Remains Authoritative)`;

      const dailyPerfHtml = `
        <div class="rep-kpi-card tone-info">
          <div class="rep-kpi-label">${esc(_t('kpi.dailyPerf', 'Daily Res. Perf.'))}</div>
          <div class="rep-kpi-val">${esc(data.metrics.dailyResolutionPerformancePercent)}%</div>
        </div>`;
      renderMetricTiles('corpMetricsGrid', data.metrics, dailyPerfHtml);

      const cntBadge = document.getElementById('corpQueueCountBadge');
      if (cntBadge) cntBadge.textContent = te ? `${data.complaints.length} ఫిర్యాదులు` : `${data.complaints.length} complaint(s)`;

      const tbody = document.getElementById('corpComplaintsTableBody');
      if (tbody) {
        if (!data.complaints.length) {
          tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:1.75rem; color:var(--text-secondary);">${esc(_t('corporator.noComplaints', 'No complaints found in this ward for the selected filters.'))}</td></tr>`;
        } else {
          tbody.innerHTML = data.complaints.map(c => `
            <tr>
              <td>
                <div class="cmd-mono-id">${esc(c.id)}</div>
                <div style="font-size:0.71rem; color:var(--text-secondary);">${esc(c.registeredAtIst)}</div>
              </td>
              <td data-no-translate="true">
                <div style="font-weight:700; color:var(--text-bright);">${esc(c.title)}</div>
                <div style="font-size:0.74rem; color:var(--text-secondary);">📍 ${esc(c.location)}</div>
              </td>
              <td>
                <div style="font-weight:600;">${esc(_tDept(c.department, c.deptName || c.department))}</div>
                <div style="font-size:0.72rem; color:var(--text-secondary);">${te ? 'అధికారి:' : 'Officer:'} ${esc(c.verifiedByOfficer || c.assignedWorker || (te ? 'కేటాయింపు పెండింగ్' : 'Pending Assignment'))}</div>
              </td>
              <td>
                <span class="badge">${esc(_tSev(c.severity || 'medium'))}</span>
                <span class="badge">${esc(_tStatus(c.status || 'pending'))}</span>
              </td>
              <td>
                <span class="rep-sla-pill sla-${esc(c.slaState || 'WITHIN_SLA')}">${esc(_tStatus(String(c.slaState || 'within_sla').toLowerCase()))}</span>
              </td>
              <td>
                <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(c.id)}')">🔍 ${esc(_t('corporator.inspectHistory', 'Inspect History'))}</button>
              </td>
            </tr>
          `).join('');
        }
      }

      renderEscalationsCards('corpEscalationsList', data.escalations || []);
      window.loadRepDailyReports('corp');
    } catch (err) {
      console.warn('Corporator dashboard load failed:', err);
    }
  };

  window.loadMayorDashboard = async function() {
    const q = new URLSearchParams({
      ward: document.getElementById('mayorFilterWard')?.value || 'all',
      department: document.getElementById('mayorFilterDept')?.value || 'all',
      category: document.getElementById('mayorFilterCategory')?.value || 'all',
      severity: document.getElementById('mayorFilterSeverity')?.value || 'all',
      status: document.getElementById('mayorFilterStatus')?.value || 'all',
      slaStatus: document.getElementById('mayorFilterSla')?.value || 'all',
      dateFrom: document.getElementById('mayorFilterDateFrom')?.value || '',
      dateTo: document.getElementById('mayorFilterDateTo')?.value || ''
    });
    try {
      const resp = await fetch(`/api/mayor/dashboard?${q.toString()}`, { headers: getAuthHeaders() });
      const data = await resp.json();
      if (!resp.ok || !data.success) {
        if (typeof window.showToast === 'function' && data.error) window.showToast(data.error, 'error', '⚠️');
        return;
      }

      const hEl = document.getElementById('mayorHeadingTitle');
      const te = _isTe();
      if (hEl) hEl.textContent = `${_t('mayor.headingPrefix', "Hon'ble Mayor City Dashboard")} — ${data.mayorName}`;

      renderMetricTiles('mayorMetricsGrid', data.metrics);
      mayorWardComparisonCache = data.wardComparison || [];
      window.renderMayorWardComparisonTable();

      // Department Performance Comparison
      const deptBox = document.getElementById('mayorDeptComparisonBox');
      if (deptBox) {
        const depts = data.departmentComparison || [];
        deptBox.innerHTML = depts.length ? depts.map(d => `
          <div class="mun-bar-row" style="margin-bottom:0.6rem;">
            <div class="mun-bar-meta">
              <span>${esc(_tDept(d.department, d.department))} (${d.totalComplaints} ${te ? 'మొత్తం' : 'total'}, ${d.overdueComplaints} ${te ? 'గడువు దాటినవి' : 'overdue'})</span>
              <strong>${d.resolutionRatePercent}% ${te ? 'పరిష్కారం' : 'resolved'}</strong>
            </div>
            <div class="mun-bar-track"><div class="mun-bar-fill" style="width:${d.resolutionRatePercent}%;"></div></div>
          </div>
        `).join('') : `<div class="rep-empty-box">${esc(_t('common.emptyState'))}</div>`;
      }

      // 7-Day Daily Trend
      const trendBox = document.getElementById('mayorDailyTrendBox');
      if (trendBox) {
        const trends = data.dailyTrends || [];
        const maxVal = Math.max(1, ...trends.map(t => Math.max(t.received, t.resolved)));
        trendBox.innerHTML = `<div class="rep-trend-grid">` + trends.map(t => `
          <div class="rep-trend-row">
            <span class="rep-trend-date">${esc(t.date.slice(5))}</span>
            <div class="rep-trend-bars">
              <div class="rep-trend-bar is-rec" style="width:${Math.round((t.received / maxVal) * 100)}%;" title="${te ? 'వచ్చినవి' : 'Received'}: ${t.received}"></div>
              <div class="rep-trend-bar is-res" style="width:${Math.round((t.resolved / maxVal) * 100)}%;" title="${te ? 'పరిష్కారం' : 'Resolved'}: ${t.resolved}"></div>
            </div>
            <span class="rep-trend-nums">${te ? 'రాక:' : 'In:'} <strong>${t.received}</strong> / ${te ? 'పరిష్కారం:' : 'Out:'} <strong>${t.resolved}</strong></span>
          </div>
        `).join('') + `</div>`;
      }

      // Highest Pending Wards
      const hpBox = document.getElementById('mayorHighPendingBox');
      if (hpBox) {
        const hp = data.highPendingWards || [];
        hpBox.innerHTML = hp.length ? hp.map(w => `
          <div class="rep-mini-row">
            <span><strong>${te ? 'వార్డు' : 'Ward'} ${w.wardNumber}</strong> (${esc(w.corporatorName)})</span>
            <span>${te ? 'పెండింగ్:' : 'Pending:'} <strong>${w.pendingComplaints}</strong> • ${te ? 'గడువు దాటినవి:' : 'Overdue:'} <strong style="color:var(--accent-danger);">${w.overdueComplaints}</strong></span>
          </div>
        `).join('') : `<div class="rep-empty-box">${te ? 'మొత్తం 66 మున్సిపల్ వార్డులలో పెండింగ్ బాకీ లేదు.' : 'Zero pending ward backlog across all 66 municipal wards.'}</div>`;
      }

      // Recurring Civic Issues
      const recBox = document.getElementById('mayorRecurringBox');
      if (recBox) {
        const rec = data.recurringIssues || [];
        recBox.innerHTML = rec.length ? rec.map(r => `
          <div class="rep-mini-row">
            <span data-no-translate="true"><strong>#${esc(r.id)}</strong> [${te ? 'వా' : 'W'}${esc(r.kmcWardNumber || '-')}] ${esc(r.title)}</span>
            <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(r.id)}')">${te ? 'పరిశీలించండి' : 'Inspect'}</button>
          </div>
        `).join('') : `<div class="rep-empty-box">${te ? 'మున్సిపల్ పరిధిలో పునరావృత సమస్యలు గుర్తించబడలేదు.' : 'No recurring or follow-up municipal complaints flagged yet.'}</div>`;
      }

      const cntBadge = document.getElementById('mayorQueueCountBadge');
      if (cntBadge) cntBadge.textContent = te ? `${data.complaints.length} ఫిర్యాదులు` : `${data.complaints.length} complaint(s)`;

      const tbody = document.getElementById('mayorComplaintsTableBody');
      if (tbody) {
        if (!data.complaints.length) {
          tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:1.75rem; color:var(--text-secondary);">${esc(_t('common.emptyState'))}</td></tr>`;
        } else {
          tbody.innerHTML = data.complaints.map(c => `
            <tr>
              <td>
                <div class="cmd-mono-id">${esc(c.id)}</div>
                <div style="font-size:0.71rem; color:var(--text-secondary);">${esc(c.registeredAtIst)}</div>
              </td>
              <td>
                <strong>${te ? 'వార్డు' : 'Ward'} ${esc(c.kmcWardNumber || '—')}</strong>
                <div style="font-size:0.72rem; color:var(--text-secondary);">${esc(c.corporatorName || (te ? 'కేటాయించబడలేదు' : 'Unassigned'))}</div>
              </td>
              <td data-no-translate="true">
                <div style="font-weight:700;">${esc(c.title)}</div>
                <div style="font-size:0.74rem; color:var(--text-secondary);">📍 ${esc(c.location)}</div>
              </td>
              <td>
                <div>${esc(_tDept(c.department, c.deptName || c.department))}</div>
                <div style="font-size:0.72rem; color:var(--text-secondary);">${esc(c.verifiedByOfficer || c.assignedWorker || (te ? 'అధికారి పెండింగ్' : 'Pending Officer'))}</div>
              </td>
              <td>
                <span class="badge">${esc(_tStatus(c.status || 'pending'))}</span>
                <span class="rep-sla-pill sla-${esc(c.slaState || 'WITHIN_SLA')}">${esc(_tStatus(String(c.slaState || 'within_sla').toLowerCase()))}</span>
              </td>
              <td>
                <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(c.id)}')">🔍 ${esc(_t('corporator.inspectHistory', 'Inspect History'))}</button>
              </td>
            </tr>
          `).join('');
        }
      }

      renderEscalationsCards('mayorEscalationsList', data.escalations || []);
      window.loadRepDailyReports('mayor');
    } catch (err) {
      console.warn('Mayor dashboard load failed:', err);
    }
  };

  window.renderMayorWardComparisonTable = function() {
    const tbody = document.getElementById('mayorWardComparisonBody');
    if (!tbody) return;
    const te = _isTe();
    const term = (document.getElementById('mayorWardSearchInput')?.value || '').trim().toLowerCase();
    const list = mayorWardComparisonCache.filter(w => {
      if (!term) return true;
      return `ward ${w.wardNumber}`.includes(term) || String(w.wardNumber) === term || (w.corporatorName || '').toLowerCase().includes(term);
    });
    tbody.innerHTML = list.map(w => `
      <tr>
        <td><strong>${te ? 'వార్డు' : 'Ward'} ${w.wardNumber}</strong></td>
        <td>${esc(w.corporatorName)}</td>
        <td>${w.totalComplaints}</td>
        <td>${w.pendingComplaints}</td>
        <td>${w.inProgressComplaints}</td>
        <td style="color:${w.overdueComplaints > 0 ? 'var(--accent-danger)' : 'inherit'}; font-weight:${w.overdueComplaints > 0 ? '800' : '500'};">${w.overdueComplaints}</td>
        <td>${w.escalatedComplaints}</td>
        <td>${w.resolvedComplaints}</td>
        <td><strong>${w.resolutionRatePercent}%</strong></td>
      </tr>
    `).join('');
  };

  window.openRepComplaintDetail = async function(issueId) {
    try {
      const resp = await fetch(`/api/corporator/complaints/${encodeURIComponent(issueId)}`, { headers: getAuthHeaders() });
      const data = await resp.json();
      if (!resp.ok || !data.success) {
        if (typeof window.showToast === 'function') window.showToast(data.error || 'Access denied.', 'error', '🔒');
        return;
      }
      const c = data.complaint;
      const tEl = document.getElementById('repCompDetailTitle');
      const sEl = document.getElementById('repCompDetailSub');
      const bEl = document.getElementById('repCompDetailBody');
      const te = _isTe();
      if (tEl) {
        tEl.setAttribute('data-no-translate', 'true');
        tEl.textContent = `${te ? 'ఫిర్యాదు' : 'Complaint'} #${c.id} — ${c.title}`;
      }
      if (sEl) {
        sEl.setAttribute('data-no-translate', 'true');
        const wardLbl = te ? `మున్సిపల్ వార్డు ${c.kmcWardNumber || '—'}` : `Municipal Ward ${c.kmcWardNumber || '—'}`;
        const corpLbl = _t('common.corporator', 'Corporator');
        const stLbl = _tStatus(c.status);
        sEl.textContent = `${wardLbl} • ${corpLbl}: ${c.corporatorName || 'N/A'} • ${te ? 'స్థితి' : 'Status'}: ${stLbl}`;
      }

      const escsHtml = (c.escalations || []).length
        ? c.escalations.map(e => `<div class="rep-mini-row"><span>🚨 ${esc(e.escalationLevel)} (${esc(e.hoursElapsed)}${te ? 'గం' : 'h'})</span><span>${fmtDate(e.escalationTimestamp)}</span></div>`).join('')
        : `<div style="font-size:0.78rem; color:var(--text-secondary);">${esc(te ? '48 గంటల SLA ఎస్కలేషన్లు ఇంకా నమోదు కాలేదు.' : 'No 48-hour SLA escalations triggered.')}</div>`;

      const auditsHtml = (c.auditTrail || []).length
        ? c.auditTrail.map(a => `<div class="rep-mini-row"><span><strong>${esc(a.actionType)}</strong> (${esc(a.officer)}): ${esc(a.supervisorNotes || '')}</span><span>${fmtDate(a.timestamp)}</span></div>`).join('')
        : `<div style="font-size:0.78rem; color:var(--text-secondary);">${esc(te ? 'ఇంకా ఆడిట్ అంశాలు నమోదు కాలేదు.' : 'No audit events logged yet.')}</div>`;

      const commentsHtml = (c.comments || []).length
        ? c.comments.map(cm => `<div class="rep-mini-row"><span><strong>${esc(cm.author)}:</strong> <span data-no-translate="true">${esc(cm.text)}</span></span><span>${esc(cm.time || '')}</span></div>`).join('')
        : `<div style="font-size:0.78rem; color:var(--text-secondary);">${esc(te ? 'ప్రగతి గమనికలు ఇంకా నమోదు కాలేదు.' : 'No timeline notes recorded.')}</div>`;

      if (bEl) {
        const origBadge = _t('common.originalSubmissionTag', 'Original Citizen Submission');
        bEl.innerHTML = `
          <div class="rep-detail-grid">
            <div><span>${esc(te ? 'వార్డు & కార్పొరేటర్' : 'Ward & Corporator')}</span><strong>${esc(_t('common.ward', 'Ward'))} ${esc(c.kmcWardNumber || '—')} • ${esc(c.corporatorName || 'N/A')}</strong></div>
            <div><span>${esc(te ? 'విభాగం' : 'Department')}</span><strong>${esc(_tDept(c.department, c.deptName || c.department))}</strong></div>
            <div><span>${esc(te ? 'నియమించబడిన అధికారి / బృందం' : 'Assigned Officer / Squad')}</span><strong>${esc(c.verifiedByOfficer || c.assignedWorker || _t('common.pendingAssignment', 'Pending Assignment'))}</strong></div>
            <div><span>${esc(te ? 'నమోదు సమయం (IST)' : 'Registered (IST)')}</span><strong>${esc(c.registeredAtIst)}</strong></div>
            <div><span>${esc(te ? '48 గం SLA గడువు (IST)' : '48h SLA Deadline (IST)')}</span><strong>${esc(c.slaDeadlineIst)}</strong></div>
            <div><span>${esc(te ? 'SLA స్థితి' : 'SLA State')}</span><strong>${esc(c.slaState)}</strong></div>
          </div>
          <div class="rep-detail-block">
            <h4>${esc(te ? 'ఫిర్యాదు వివరణ & ప్రదేశం' : 'Complaint Description & Location')} <span style="font-size:0.7rem; font-weight:600; color:var(--text-secondary);">(${esc(origBadge)})</span></h4>
            <p data-no-translate="true">${esc(c.description)}</p>
            <div data-no-translate="true" style="font-size:0.78rem; color:var(--text-secondary);">📍 ${esc(c.location)}</div>
          </div>
          <div class="rep-detail-block"><h4>${esc(te ? '48 గంటల SLA ఎస్కలేషన్ రికార్డులు' : '48-Hour SLA Escalation Records')}</h4>${escsHtml}</div>
          <div class="rep-detail-block"><h4>${esc(te ? 'ప్రగతి కాలక్రమ గమనికలు' : 'Progress Timeline Notes')}</h4>${commentsHtml}</div>
          <div class="rep-detail-block"><h4>${esc(te ? 'జవాబుదారీతనం ఆడిట్ ట్రైల్' : 'Accountability Audit Trail')}</h4>${auditsHtml}</div>
        `;
      }
      window.openModal('repComplaintDetailModal');
    } catch (err) {
      console.warn('Detail fetch error:', err);
    }
  };

  window.runBackendSlaCheck = async function() {
    try {
      const resp = await fetch('/api/escalations/run-check', { method: 'POST', headers: getAuthHeaders(), body: '{}' });
      const data = await resp.json();
      if (resp.ok && data.success) {
        if (typeof window.showToast === 'function') {
          const msg = _isTe()
            ? `48 గం SLA తనిఖీ: ${data.checked} చురుకైన ఫిర్యాదులు — ${data.newEscalations} కొత్త ఎస్కలేషన్(లు).`
            : `48h SLA audit checked ${data.checked} active tickets — ${data.newEscalations} new escalation(s).`;
          window.showToast(msg, 'reward', '🚨');
        }
        await window.syncMunicipalPerspectiveFromAuth(true);
      }
    } catch (e) {}
  };

  window.loadRepDailyReports = async function(perspectivePrefix) {
    const listId = perspectivePrefix === 'mayor' ? 'mayorReportsList' : 'corpReportsList';
    const el = document.getElementById(listId);
    if (!el) return;
    try {
      const resp = await fetch('/api/reports/daily', { headers: getAuthHeaders() });
      const data = await resp.json();
      if (!resp.ok || !data.success) {
        el.innerHTML = `<div class="rep-empty-box">${esc(data.error || 'Unable to load daily reports.')}</div>`;
        return;
      }
      const reports = data.reports || [];
      if (!reports.length) {
        el.innerHTML = `<div class="rep-empty-box">${esc(_t('report.noReports', 'No daily reports archived yet for this perspective.'))}</div>`;
        return;
      }
      const te = _isTe();
      reports.forEach(r => { repReportsCache[r.id] = r; });
      el.innerHTML = reports.map(r => {
        const m = (r.summary && r.summary.metrics) || {};
        const mailDel = (r.deliveries || []).find(d => d.channel === 'EMAIL');
        const mailTxt = mailDel
          ? (mailDel.deliveryStatus === 'SENT'
              ? (te ? '✅ ఈమెయిల్ పంపబడింది' : '✅ Email Sent')
              : (mailDel.deliveryStatus === 'SKIPPED_NOT_CONFIGURED'
                  ? (te ? '⚙️ SMTP కాన్ఫిగరేషన్ అవసరం' : '⚙️ Email Requires SMTP Config')
                  : (mailDel.deliveryStatus === 'RETRY_PENDING'
                      ? (te ? '⏳ క్యూలో ఉంది / మళ్లీ ప్రయత్నం' : '⏳ Queued / Retry Pending')
                      : `⚠️ Email ${mailDel.deliveryStatus}: ${mailDel.failureReason || ''}`)))
          : (te ? 'యాప్‌లో భద్రపరచబడింది' : 'In-App Archived');
        const repBadge = r.reportType === 'MAYOR_CITY'
          ? (te ? `👑 ${_t('report.consolidatedCityReport')}` : '👑 City Consolidated')
          : (te ? `🏛️ వార్డు ${r.wardNumber} నివేదిక` : `🏛️ Ward ${r.wardNumber}`);
        return `
          <div class="rep-item-card">
            <div class="rep-item-top">
              <div>
                <span class="rep-role-static-pill">${esc(repBadge)}</span>
                <strong class="rep-item-id">${esc(r.reportDate)}</strong>
                <span style="font-size:0.74rem; color:var(--text-secondary);">(${esc(r.periodStartIst)} → ${esc(r.periodEndIst)})</span>
              </div>
              <div style="display:flex; gap:0.4rem; flex-wrap:wrap;">
                <button type="button" class="btn btn-sm btn-primary" onclick="window.downloadDailyReportPdf('${esc(r.id)}')">📥 ${esc(_t('report.downloadPdf', 'Download Official PDF'))}</button>
                <button type="button" class="btn btn-sm btn-outline" onclick="window.openBilingualReportPrintView('${esc(r.id)}')">🖨️ ${esc(_t('report.printTeluguPdf', 'Print / Save Telugu Report PDF'))}</button>
              </div>
            </div>
            <div class="rep-report-kpis">
              <span>${esc(_t('report.receivedOnDay', 'Received on Reporting Day'))}: <strong>${m.receivedToday || 0}</strong></span>
              <span>${esc(_t('report.resolvedOnDay', 'Resolved on Reporting Day'))}: <strong>${m.resolvedOnReportDay || 0}</strong></span>
              <span>${esc(_t('report.pendingNow', 'Currently Pending'))}: <strong>${m.pendingComplaints || 0}</strong></span>
              <span>${esc(_t('kpi.inProgress', 'In Progress'))}: <strong>${m.inProgressComplaints || 0}</strong></span>
              <span>${esc(_t('kpi.overdue', 'Overdue (>48h)'))}: <strong>${m.overdueComplaints || 0}</strong></span>
              <span>${esc(_t('report.slaBreached', '48h Escalated'))}: <strong>${m.escalatedComplaints || 0}</strong></span>
              <span>${esc(_t('kpi.resolutionRate', 'Resolution Rate'))}: <strong>${m.resolutionRatePercent || 0}%</strong></span>
            </div>
            <div class="rep-item-foot">
              <span>${esc(_t('report.generatedAt', 'Generated'))}: ${fmtDate(r.generatedAt)} (${esc(r.generatedTrigger || 'SCHEDULER')})</span>
              <span>${esc(_t('report.deliveryStatus', 'Delivery'))}: <strong>${esc(mailTxt)}</strong></span>
            </div>
          </div>
        `;
      }).join('');
    } catch (err) {
      el.innerHTML = '<div class="rep-empty-box">Error fetching report archive.</div>';
    }
  };

  window.triggerRepDailyReport = async function(perspectivePrefix) {
    const inputId = perspectivePrefix === 'mayor' ? 'mayorGenReportDate' : 'corpGenReportDate';
    const dateVal = document.getElementById(inputId)?.value || null;
    try {
      const resp = await fetch('/api/reports/daily/generate', {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify(dateVal ? { date: dateVal } : {})
      });
      const data = await resp.json();
      if (resp.ok && data.success) {
        if (typeof window.showToast === 'function') {
          window.showToast(`Daily report run (${data.reportDate}): ${data.createdCount} created, ${data.skippedDuplicateCount} already archived.`, 'reward', '📄');
        }
        await window.loadRepDailyReports(perspectivePrefix);
        await window.refreshRepNotificationsBadge();
      } else if (typeof window.showToast === 'function') {
        window.showToast(data.error || 'Failed to generate daily report.', 'error', '⚠️');
      }
    } catch (e) {}
  };

  window.downloadDailyReportPdf = async function(reportId) {
    try {
      const headers = {};
      const token = (typeof window.auth !== 'undefined' && window.auth.getToken) ? window.auth.getToken() : null;
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const langParam = encodeURIComponent(_lang());
      const resp = await fetch(`/api/reports/daily/${encodeURIComponent(reportId)}/pdf?lang=${langParam}`, { headers });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        if (typeof window.showToast === 'function') window.showToast(err.error || 'PDF download failed.', 'error', '⚠️');
        return;
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${reportId}_${_lang()}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch (e) {}
  };

  window.openBilingualReportPrintView = function(reportId) {
    const r = repReportsCache[reportId];
    if (!r) {
      window.downloadDailyReportPdf(reportId);
      return;
    }
    const te = _isTe();
    const m = (r.summary && r.summary.metrics) || {};
    const title = r.reportType === 'MAYOR_CITY'
      ? (te ? 'మున్సిపల్ కార్పొరేషన్ — సమగ్ర మేయర్ రోజువారీ నివేదిక' : 'Municipal Corporation — Mayor Consolidated Daily Report')
      : (te ? `మున్సిపల్ కార్పొరేషన్ — వార్డు ${r.wardNumber} రోజువారీ నివేదిక` : `Municipal Corporation — Ward ${r.wardNumber} Daily Report`);
    const subTitle = r.reportType === 'MAYOR_CITY'
      ? `${te ? 'గౌరవ మేయర్' : 'Mayor'}: ${(r.summary && r.summary.mayorName) || 'Akula Bhavani'} | ${te ? 'మొత్తం 66 వార్డులు' : 'All 66 Wards'}`
      : `${te ? 'కార్పొరేటర్' : 'Corporator'}: ${(r.summary && r.summary.corporatorName) || ''} | ${te ? 'మేయర్' : 'Mayor'}: Akula Bhavani`;
    const w = window.open('', '_blank', 'width=860,height=920');
    if (!w) return;
    w.document.write(`<!DOCTYPE html><html lang="${esc(_lang())}"><head><meta charset="UTF-8"><title>${esc(title)}</title>
      <style>body{font-family:'Plus Jakarta Sans','Noto Sans Telugu',sans-serif;padding:28px;color:#0f172a;line-height:1.55;}
      .hdr{background:#0b3b75;color:#fff;padding:18px 22px;border-radius:10px;border-bottom:4px solid #f59e0b;}
      .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:18px 0;}
      .kpi{border:1px solid #cbd5e1;border-radius:8px;padding:10px 12px;background:#f8fafc;}
      .kpi small{display:block;color:#475569;font-size:12px;} .kpi strong{font-size:20px;color:#0b3b75;}
      table{width:100%;border-collapse:collapse;margin-top:12px;} th,td{border:1px solid #cbd5e1;padding:7px 9px;font-size:12px;text-align:left;} th{background:#eff6ff;}</style></head>
      <body>
        <div class="hdr"><h2 style="margin:0 0 4px;">${esc(title)}</h2><div>${esc(subTitle)}</div><small>${esc(_t('report.reportingDay'))}: ${esc(r.reportDate)} (${esc(r.periodStartIst)} → ${esc(r.periodEndIst)})</small></div>
        <div class="grid">
          <div class="kpi"><small>${esc(_t('report.receivedOnDay'))}</small><strong>${m.receivedToday || 0}</strong></div>
          <div class="kpi"><small>${esc(_t('report.resolvedOnDay'))}</small><strong>${m.resolvedOnReportDay || 0}</strong></div>
          <div class="kpi"><small>${esc(_t('report.pendingNow'))}</small><strong>${m.pendingComplaints || 0}</strong></div>
          <div class="kpi"><small>${esc(_t('kpi.overdue'))}</small><strong>${m.overdueComplaints || 0}</strong></div>
          <div class="kpi"><small>${esc(_t('report.slaBreached'))}</small><strong>${m.escalatedComplaints || 0}</strong></div>
          <div class="kpi"><small>${esc(_t('kpi.resolutionRate'))}</small><strong>${m.resolutionRatePercent || 0}%</strong></div>
        </div>
        <h3>${te ? 'విభాగాల వారీ సారాంశం' : 'Department Breakdown'}</h3>
        <table><thead><tr><th>${esc(_t('common.department'))}</th><th>${esc(_t('kpi.totalComplaints'))}</th></tr></thead><tbody>
          ${((r.summary && r.summary.departmentBreakdown) || []).map(d => `<tr><td>${esc(_tDept(d.department, d.department))}</td><td>${d.count}</td></tr>`).join('') || `<tr><td colspan="2">${esc(_t('common.emptyState'))}</td></tr>`}
        </tbody></table>
        <p style="margin-top:18px;font-size:12px;color:#475569;">Report ID: ${esc(r.id)} • ${esc(_t('report.generatedAt'))}: ${esc(fmtDate(r.generatedAt))}</p>
        <script>window.onload=function(){setTimeout(function(){window.print();},250);};<\/script>
      </body></html>`);
    w.document.close();
  };

  window.refreshRepNotificationsBadge = async function() {
    const badge = document.getElementById('munNotifUnreadBadge');
    if (!badge) return;
    if (!window.auth || !window.auth.isAuthenticated() || window.auth.getDepartment() !== 'municipal') return;
    try {
      const resp = await fetch('/api/notifications', { headers: getAuthHeaders() });
      if (!resp.ok) return;
      const data = await resp.json();
      const unread = Number(data.unreadCount || 0);
      badge.textContent = String(unread);
      badge.style.display = unread > 0 ? 'inline-flex' : 'none';
    } catch (e) {}
  };

  window.openRepNotificationModal = async function() {
    const listEl = document.getElementById('repNotificationList');
    const scopeEl = document.getElementById('repNotifModalScope');
    if (listEl) listEl.innerHTML = '<div class="rep-empty-box">Loading notifications...</div>';
    window.openModal('repNotificationModal');
    try {
      const resp = await fetch('/api/notifications', { headers: getAuthHeaders() });
      const data = await resp.json();
      const te = _isTe();
      if (scopeEl) scopeEl.textContent = te ? `పాత్ర: ${getRoleLabel(data.activeRole || 'MUNICIPAL')} • చదవనివి: ${data.unreadCount || 0}` : `Role Perspective: ${data.activeRole || 'MUNICIPAL'} • Unread: ${data.unreadCount || 0}`;
      const items = data.notifications || [];
      if (!items.length) {
        if (listEl) listEl.innerHTML = `<div class="rep-empty-box">${esc(_t('notifications.empty', 'No notifications recorded for this role yet.'))}</div>`;
        return;
      }
      if (listEl) {
        listEl.innerHTML = items.map(n => `
          <div class="rep-item-card ${n.isRead ? 'is-read' : 'is-unread'}">
            <div class="rep-item-top">
              <div>
                <span class="rep-sev-chip sev-${esc(n.severity)}">${esc(_tSev(n.severity || 'medium'))}</span>
                <strong>${esc(n.title)}</strong>
              </div>
              <span class="rep-time-meta">${fmtDate(n.createdAt)}</span>
            </div>
            <div class="rep-item-desc">${esc(n.message)}</div>
            <div class="rep-item-foot">
              <div>
                ${n.relatedIssueId ? `<button type="button" class="btn btn-sm btn-outline" onclick="window.closeModal('repNotificationModal'); window.openRepComplaintDetail('${esc(n.relatedIssueId)}')">${esc(_t('notifications.viewComplaint', 'Inspect'))} #${esc(n.relatedIssueId)}</button>` : ''}
                ${n.relatedReportId ? `<button type="button" class="btn btn-sm btn-outline" onclick="window.downloadDailyReportPdf('${esc(n.relatedReportId)}')">📥 ${esc(_t('notifications.downloadReport', 'Report PDF'))}</button>` : ''}
              </div>
              ${!n.isRead ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.markRepNotificationRead('${esc(n.id)}')">${esc(_t('notifications.markRead', 'Mark Read'))}</button>` : `<span style="font-size:0.72rem; color:var(--text-muted);">✓ ${esc(_t('notifications.read', 'Read'))}</span>`}
            </div>
          </div>
        `).join('');
      }
      await window.refreshRepNotificationsBadge();
    } catch (e) {}
  };

  window.markRepNotificationRead = async function(notifId) {
    await fetch('/api/notifications/read', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ notificationId: notifId })
    });
    await window.openRepNotificationModal();
  };

  window.markAllRepNotificationsRead = async function() {
    await fetch('/api/notifications/read', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ markAll: true })
    });
    await window.openRepNotificationModal();
  };
})();
