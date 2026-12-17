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
      const wardTxt = only.role === 'CORPORATOR' && (only.wardNumber || assignedWard)
        ? ` (Ward ${only.wardNumber || assignedWard})`
        : (only.role === 'MAYOR' ? ' (KMC)' : '');
      wrap.innerHTML = `<span class="rep-role-static-pill">${meta.icon} <strong>${esc(meta.label + wardTxt)}</strong></span>`;
      return;
    }

    wrap.innerHTML = roles.map(r => {
      const meta = ROLE_META[r.role] || { label: r.role, icon: '🛡️' };
      const isAct = r.role === activeRole;
      const suffix = (r.role === 'CORPORATOR' && r.wardNumber) ? ` W${r.wardNumber}` : '';
      return `
        <button type="button"
          class="rep-role-switch-btn ${isAct ? 'active' : ''}"
          data-role="${esc(r.role)}"
          onclick="window.switchMunicipalRole('${esc(r.role)}')"
          title="Switch authorized perspective to ${esc(meta.label)}">
          <span>${meta.icon}</span>
          <span>${esc(meta.label + suffix)}</span>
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
          window.showToast(data.error || 'Role switch rejected by server.', 'error', '🔒');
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
        window.showToast(`Switched active perspective to ${meta.label}`, 'reward', meta.icon);
      }
      await window.syncMunicipalPerspectiveFromAuth(true);
      return true;
    } catch (err) {
      if (typeof window.showToast === 'function') {
        window.showToast('Failed to switch role.', 'error', '⚠️');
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
      if (topTitle) topTitle.textContent = `Ward ${assignedWard || ''} Corporator`;
      if (topSub) topSub.textContent = `${repUser.corporatorName || repUser.name || 'Corporator'} • Kakinada MC`;
      await window.loadCorporatorDashboard();
    } else if (activeRole === 'MAYOR') {
      if (deptWrap) deptWrap.style.display = 'none';
      if (deptPills) deptPills.style.display = 'none';
      if (corpView) corpView.style.display = 'none';
      if (mayorView) mayorView.style.display = 'block';
      if (topTitle) topTitle.textContent = 'Mayor City Command';
      if (topSub) topSub.textContent = `${repUser.mayorName || 'Akula Bhavani'} • All 66 KMC Wards`;
      populateMayorWardFilter();
      await window.loadMayorDashboard();
    } else {
      if (corpView) corpView.style.display = 'none';
      if (mayorView) mayorView.style.display = 'none';
      if (deptWrap) deptWrap.style.display = 'block';
      if (deptPills) deptPills.style.display = '';
      if (topTitle) topTitle.textContent = 'Municipal Command';
      if (topSub) topSub.textContent = `Control Room • ${repUser.name || 'Municipal Officer'}`;
    }

    await window.refreshRepNotificationsBadge();
  };

  function populateMayorWardFilter() {
    const sel = document.getElementById('mayorFilterWard');
    if (!sel || sel.options.length > 5) return;
    const prev = sel.value || 'all';
    let html = '<option value="all">All 66 Wards</option>';
    for (let i = 1; i <= 66; i++) {
      html += `<option value="${i}">Ward ${i}</option>`;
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
    const cards = [
      { label: 'Total Complaints', val: metrics.totalComplaints, tone: 'primary' },
      { label: 'Received Today', val: metrics.receivedToday, tone: 'info' },
      { label: 'Pending', val: metrics.pendingComplaints, tone: 'warning' },
      { label: 'In Progress', val: metrics.inProgressComplaints, tone: 'info' },
      { label: 'Resolved', val: metrics.resolvedComplaints, tone: 'success' },
      { label: 'Overdue (>48h)', val: metrics.overdueComplaints, tone: 'danger' },
      { label: 'Approaching 48h', val: metrics.approachingSlaComplaints, tone: 'warning' },
      { label: '48h Escalations', val: metrics.escalatedComplaints, tone: 'danger' },
      { label: 'Avg Resolution', val: `${metrics.averageResolutionHours}h`, tone: 'primary' },
      { label: 'Resolution Rate', val: `${metrics.resolutionRatePercent}%`, tone: 'success' }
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
      el.innerHTML = '<div class="rep-empty-box">No 48-hour SLA escalations recorded in this scope.</div>';
      return;
    }
    el.innerHTML = list.map(e => `
      <div class="rep-item-card is-escalation">
        <div class="rep-item-top">
          <div>
            <span class="rep-esc-pill">🚨 ${esc(e.escalationLevel || 'SLA_48H_BREACH')}</span>
            <strong class="rep-item-id">#${esc(e.issueId)}</strong>
            ${e.wardNumber ? `<span class="rep-ward-tag">Ward ${esc(e.wardNumber)} • ${esc(e.corporatorName || '')}</span>` : ''}
          </div>
          <span class="rep-time-meta">Escalated: ${fmtDate(e.escalationTimestamp)}</span>
        </div>
        <div class="rep-item-desc">${esc(e.complaintCategory || 'Civic Issue')}: ${esc(e.complaintDescription)}</div>
        <div class="rep-item-foot">
          <span><strong>Responsible Authority:</strong> ${esc(e.responsibleAuthority || e.responsibleDepartment)}</span>
          <span><strong>Status at Breach:</strong> ${esc(e.complaintStatusAtEscalation)} • <strong>Elapsed:</strong> ${esc(e.hoursElapsed)}h</span>
          <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(e.issueId)}')">🔍 Inspect History</button>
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
      if (hEl) hEl.textContent = `Ward ${data.wardNumber} — ${data.corporatorName}`;
      if (sEl) sEl.textContent = `Mayor: ${data.mayorName} • Assigned Ward Monitoring (Department Routing Remains Authoritative)`;

      const dailyPerfHtml = `
        <div class="rep-kpi-card tone-info">
          <div class="rep-kpi-label">Daily Res. Perf.</div>
          <div class="rep-kpi-val">${esc(data.metrics.dailyResolutionPerformancePercent)}%</div>
        </div>`;
      renderMetricTiles('corpMetricsGrid', data.metrics, dailyPerfHtml);

      const cntBadge = document.getElementById('corpQueueCountBadge');
      if (cntBadge) cntBadge.textContent = `${data.complaints.length} complaint(s)`;

      const tbody = document.getElementById('corpComplaintsTableBody');
      if (tbody) {
        if (!data.complaints.length) {
          tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:1.75rem; color:var(--text-secondary);">No complaints recorded for Ward ${esc(data.wardNumber)} matching active filters.</td></tr>`;
        } else {
          tbody.innerHTML = data.complaints.map(c => `
            <tr>
              <td>
                <div class="cmd-mono-id">${esc(c.id)}</div>
                <div style="font-size:0.71rem; color:var(--text-secondary);">${esc(c.registeredAtIst)}</div>
              </td>
              <td>
                <div style="font-weight:700; color:var(--text-bright);">${esc(c.title)}</div>
                <div style="font-size:0.74rem; color:var(--text-secondary);">📍 ${esc(c.location)}</div>
              </td>
              <td>
                <div style="font-weight:600;">${esc(c.deptName || c.department)}</div>
                <div style="font-size:0.72rem; color:var(--text-secondary);">Officer: ${esc(c.verifiedByOfficer || c.assignedWorker || 'Pending Assignment')}</div>
              </td>
              <td>
                <span class="badge">${esc(String(c.severity || 'medium').toUpperCase())}</span>
                <span class="badge">${esc(String(c.status || 'pending').toUpperCase())}</span>
              </td>
              <td>
                <span class="rep-sla-pill sla-${esc(c.slaState || 'WITHIN_SLA')}">${esc(c.slaState || 'WITHIN_SLA')}</span>
              </td>
              <td>
                <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(c.id)}')">🔍 Full History</button>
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
      if (hEl) hEl.textContent = `Hon'ble Mayor City Dashboard — ${data.mayorName}`;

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
              <span>${esc(d.department)} (${d.totalComplaints} total, ${d.overdueComplaints} overdue)</span>
              <strong>${d.resolutionRatePercent}% resolved</strong>
            </div>
            <div class="mun-bar-track"><div class="mun-bar-fill" style="width:${d.resolutionRatePercent}%;"></div></div>
          </div>
        `).join('') : '<div class="rep-empty-box">No Kakinada complaints recorded across departments yet.</div>';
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
              <div class="rep-trend-bar is-rec" style="width:${Math.round((t.received / maxVal) * 100)}%;" title="Received: ${t.received}"></div>
              <div class="rep-trend-bar is-res" style="width:${Math.round((t.resolved / maxVal) * 100)}%;" title="Resolved: ${t.resolved}"></div>
            </div>
            <span class="rep-trend-nums">In: <strong>${t.received}</strong> / Out: <strong>${t.resolved}</strong></span>
          </div>
        `).join('') + `</div>`;
      }

      // Highest Pending Wards
      const hpBox = document.getElementById('mayorHighPendingBox');
      if (hpBox) {
        const hp = data.highPendingWards || [];
        hpBox.innerHTML = hp.length ? hp.map(w => `
          <div class="rep-mini-row">
            <span><strong>Ward ${w.wardNumber}</strong> (${esc(w.corporatorName)})</span>
            <span>Pending: <strong>${w.pendingComplaints}</strong> • Overdue: <strong style="color:var(--accent-danger);">${w.overdueComplaints}</strong></span>
          </div>
        `).join('') : '<div class="rep-empty-box">Zero pending ward backlog across all 66 Kakinada wards.</div>';
      }

      // Recurring Civic Issues
      const recBox = document.getElementById('mayorRecurringBox');
      if (recBox) {
        const rec = data.recurringIssues || [];
        recBox.innerHTML = rec.length ? rec.map(r => `
          <div class="rep-mini-row">
            <span><strong>#${esc(r.id)}</strong> [W${esc(r.kmcWardNumber || '-')}] ${esc(r.title)}</span>
            <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(r.id)}')">Inspect</button>
          </div>
        `).join('') : '<div class="rep-empty-box">No recurring or follow-up complaints flagged in Kakinada yet.</div>';
      }

      const cntBadge = document.getElementById('mayorQueueCountBadge');
      if (cntBadge) cntBadge.textContent = `${data.complaints.length} complaint(s)`;

      const tbody = document.getElementById('mayorComplaintsTableBody');
      if (tbody) {
        if (!data.complaints.length) {
          tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:1.75rem; color:var(--text-secondary);">No Kakinada complaints match active city filters.</td></tr>`;
        } else {
          tbody.innerHTML = data.complaints.map(c => `
            <tr>
              <td>
                <div class="cmd-mono-id">${esc(c.id)}</div>
                <div style="font-size:0.71rem; color:var(--text-secondary);">${esc(c.registeredAtIst)}</div>
              </td>
              <td>
                <strong>Ward ${esc(c.kmcWardNumber || '—')}</strong>
                <div style="font-size:0.72rem; color:var(--text-secondary);">${esc(c.corporatorName || 'Unassigned')}</div>
              </td>
              <td>
                <div style="font-weight:700;">${esc(c.title)}</div>
                <div style="font-size:0.74rem; color:var(--text-secondary);">📍 ${esc(c.location)}</div>
              </td>
              <td>
                <div>${esc(c.deptName || c.department)}</div>
                <div style="font-size:0.72rem; color:var(--text-secondary);">${esc(c.verifiedByOfficer || c.assignedWorker || 'Pending Officer')}</div>
              </td>
              <td>
                <span class="badge">${esc(String(c.status || 'pending').toUpperCase())}</span>
                <span class="rep-sla-pill sla-${esc(c.slaState || 'WITHIN_SLA')}">${esc(c.slaState || 'WITHIN_SLA')}</span>
              </td>
              <td>
                <button type="button" class="btn btn-sm btn-outline" onclick="window.openRepComplaintDetail('${esc(c.id)}')">🔍 Full History</button>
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
    const term = (document.getElementById('mayorWardSearchInput')?.value || '').trim().toLowerCase();
    const list = mayorWardComparisonCache.filter(w => {
      if (!term) return true;
      return `ward ${w.wardNumber}`.includes(term) || String(w.wardNumber) === term || (w.corporatorName || '').toLowerCase().includes(term);
    });
    tbody.innerHTML = list.map(w => `
      <tr>
        <td><strong>Ward ${w.wardNumber}</strong></td>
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
      if (tEl) tEl.textContent = `Complaint #${c.id} — ${c.title}`;
      if (sEl) sEl.textContent = `Kakinada Ward ${c.kmcWardNumber || '—'} • Corporator: ${c.corporatorName || 'N/A'} • Status: ${c.status}`;

      const escsHtml = (c.escalations || []).length
        ? c.escalations.map(e => `<div class="rep-mini-row"><span>🚨 ${esc(e.escalationLevel)} (${esc(e.hoursElapsed)}h)</span><span>${fmtDate(e.escalationTimestamp)}</span></div>`).join('')
        : '<div style="font-size:0.78rem; color:var(--text-secondary);">No 48-hour SLA escalations triggered.</div>';

      const auditsHtml = (c.auditTrail || []).length
        ? c.auditTrail.map(a => `<div class="rep-mini-row"><span><strong>${esc(a.actionType)}</strong> (${esc(a.officer)}): ${esc(a.supervisorNotes || '')}</span><span>${fmtDate(a.timestamp)}</span></div>`).join('')
        : '<div style="font-size:0.78rem; color:var(--text-secondary);">No audit events logged yet.</div>';

      const commentsHtml = (c.comments || []).length
        ? c.comments.map(cm => `<div class="rep-mini-row"><span><strong>${esc(cm.author)}:</strong> ${esc(cm.text)}</span><span>${esc(cm.time || '')}</span></div>`).join('')
        : '<div style="font-size:0.78rem; color:var(--text-secondary);">No timeline notes recorded.</div>';

      if (bEl) {
        bEl.innerHTML = `
          <div class="rep-detail-grid">
            <div><span>Ward &amp; Corporator</span><strong>Ward ${esc(c.kmcWardNumber || '—')} • ${esc(c.corporatorName || 'N/A')}</strong></div>
            <div><span>Department</span><strong>${esc(c.deptName || c.department)}</strong></div>
            <div><span>Assigned Officer / Squad</span><strong>${esc(c.verifiedByOfficer || c.assignedWorker || 'Pending Assignment')}</strong></div>
            <div><span>Registered (IST)</span><strong>${esc(c.registeredAtIst)}</strong></div>
            <div><span>48h SLA Deadline (IST)</span><strong>${esc(c.slaDeadlineIst)}</strong></div>
            <div><span>SLA State</span><strong>${esc(c.slaState)}</strong></div>
          </div>
          <div class="rep-detail-block">
            <h4>Complaint Description &amp; Location</h4>
            <p>${esc(c.description)}</p>
            <div style="font-size:0.78rem; color:var(--text-secondary);">📍 ${esc(c.location)}</div>
          </div>
          <div class="rep-detail-block"><h4>48-Hour SLA Escalation Records</h4>${escsHtml}</div>
          <div class="rep-detail-block"><h4>Progress Timeline Notes</h4>${commentsHtml}</div>
          <div class="rep-detail-block"><h4>Accountability Audit Trail</h4>${auditsHtml}</div>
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
          window.showToast(`48h SLA audit checked ${data.checked} active tickets — ${data.newEscalations} new escalation(s).`, 'reward', '🚨');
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
        el.innerHTML = '<div class="rep-empty-box">No daily reports archived yet for this perspective. Use Generate above or wait for the 08:00 AM IST scheduler.</div>';
        return;
      }
      el.innerHTML = reports.map(r => {
        const m = (r.summary && r.summary.metrics) || {};
        const mailDel = (r.deliveries || []).find(d => d.channel === 'EMAIL');
        const mailTxt = mailDel
          ? (mailDel.deliveryStatus === 'SENT'
              ? '✅ Email Sent'
              : (mailDel.deliveryStatus === 'SKIPPED_NOT_CONFIGURED'
                  ? '⚙️ Email Requires SMTP Config'
                  : (mailDel.deliveryStatus === 'RETRY_PENDING'
                      ? '⏳ Queued / Retry Pending'
                      : `⚠️ Email ${mailDel.deliveryStatus}: ${mailDel.failureReason || ''}`)))
          : 'In-App Archived';
        return `
          <div class="rep-item-card">
            <div class="rep-item-top">
              <div>
                <span class="rep-role-static-pill">${r.reportType === 'MAYOR_CITY' ? '👑 City Consolidated' : `🏛️ Ward ${r.wardNumber}`}</span>
                <strong class="rep-item-id">${esc(r.reportDate)}</strong>
                <span style="font-size:0.74rem; color:var(--text-secondary);">(${esc(r.periodStartIst)} → ${esc(r.periodEndIst)})</span>
              </div>
              <button type="button" class="btn btn-sm btn-primary" onclick="window.downloadDailyReportPdf('${esc(r.id)}')">📥 Download PDF</button>
            </div>
            <div class="rep-report-kpis">
              <span>Day Received: <strong>${m.receivedToday || 0}</strong></span>
              <span>Day Resolved: <strong>${m.resolvedOnReportDay || 0}</strong></span>
              <span>Pending Now: <strong>${m.pendingComplaints || 0}</strong></span>
              <span>In Progress: <strong>${m.inProgressComplaints || 0}</strong></span>
              <span>Overdue: <strong>${m.overdueComplaints || 0}</strong></span>
              <span>48h Escalations: <strong>${m.escalatedComplaints || 0}</strong></span>
              <span>Res. Rate: <strong>${m.resolutionRatePercent || 0}%</strong></span>
            </div>
            <div class="rep-item-foot">
              <span>Generated: ${fmtDate(r.generatedAt)} (${esc(r.generatedTrigger || 'SCHEDULER')})</span>
              <span>Delivery: <strong>${esc(mailTxt)}</strong></span>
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
      const resp = await fetch(`/api/reports/daily/${encodeURIComponent(reportId)}/pdf`, { headers });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        if (typeof window.showToast === 'function') window.showToast(err.error || 'PDF download failed.', 'error', '⚠️');
        return;
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${reportId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch (e) {}
  };

  window.refreshRepNotificationsBadge = async function() {
    const badge = document.getElementById('munNotifUnreadBadge');
    if (!badge) return;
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
      if (scopeEl) scopeEl.textContent = `Role Perspective: ${data.activeRole || 'MUNICIPAL'} • Unread: ${data.unreadCount || 0}`;
      const items = data.notifications || [];
      if (!items.length) {
        if (listEl) listEl.innerHTML = '<div class="rep-empty-box">No notifications recorded for this role yet.</div>';
        return;
      }
      if (listEl) {
        listEl.innerHTML = items.map(n => `
          <div class="rep-item-card ${n.isRead ? 'is-read' : 'is-unread'}">
            <div class="rep-item-top">
              <div>
                <span class="rep-sev-chip sev-${esc(n.severity)}">${esc(String(n.severity || 'medium').toUpperCase())}</span>
                <strong>${esc(n.title)}</strong>
              </div>
              <span class="rep-time-meta">${fmtDate(n.createdAt)}</span>
            </div>
            <div class="rep-item-desc">${esc(n.message)}</div>
            <div class="rep-item-foot">
              <div>
                ${n.relatedIssueId ? `<button type="button" class="btn btn-sm btn-outline" onclick="window.closeModal('repNotificationModal'); window.openRepComplaintDetail('${esc(n.relatedIssueId)}')">Inspect #${esc(n.relatedIssueId)}</button>` : ''}
                ${n.relatedReportId ? `<button type="button" class="btn btn-sm btn-outline" onclick="window.downloadDailyReportPdf('${esc(n.relatedReportId)}')">📥 Report PDF</button>` : ''}
              </div>
              ${!n.isRead ? `<button type="button" class="btn btn-sm btn-primary" onclick="window.markRepNotificationRead('${esc(n.id)}')">Mark Read</button>` : '<span style="font-size:0.72rem; color:var(--text-muted);">✓ Read</span>'}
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
