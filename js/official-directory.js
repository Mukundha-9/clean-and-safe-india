/* ==========================================================================
   Smart Civic Connect — Centralized Department Official Reference Directory
   Fetches from GET /api/public/official-directory (backed by
   data/official_directory.json). Strictly displays each officer ONLY within
   their own department portal as a reference listing — never as a signatory,
   approving authority, or automated email recipient.
   ========================================================================== */
(function (global) {
  'use strict';

  var DEFAULT_OFFICERS = {
    electricity: {
      key: 'electricity',
      name: 'Shri Gottipati Ravi Kumar',
      department: 'Electricity Department',
      departmentTe: 'విద్యుత్ శాఖ',
      designation: '',
      designationTe: '',
      designationNote: 'Designation pending confirmation',
      designationNoteTe: 'హోదా నిర్ధారణ పెండింగ్‌లో ఉంది',
      referenceOnly: true
    },
    food: {
      key: 'food',
      name: 'Shri Chiranjiv Choudhary, I.F.S. (Retd.)',
      department: 'Food Commission',
      departmentTe: 'ఆహార కమిషన్',
      designation: '',
      designationTe: '',
      designationNote: 'Designation pending confirmation',
      designationNoteTe: 'హోదా నిర్ధారణ పెండింగ్‌లో ఉంది',
      referenceOnly: true
    },
    municipal: {
      key: 'municipal',
      name: 'Shri M. Hari Narayanan',
      department: 'Municipal Administration',
      departmentTe: 'మున్సిపల్ పరిపాలన',
      designation: 'Municipal Commissioner',
      designationTe: 'మున్సిపల్ కమిషనర్',
      designationNote: '',
      designationNoteTe: '',
      referenceOnly: true
    }
  };

  var _officersCache = DEFAULT_OFFICERS;
  var _fetchedOnce = false;

  function getLang() {
    try {
      if (global.CivicI18n && typeof global.CivicI18n.getLanguage === 'function') {
        return global.CivicI18n.getLanguage() === 'te' ? 'te' : 'en';
      }
      if (localStorage.getItem('smartCivicLang') === 'te') return 'te';
    } catch (e) {}
    return 'en';
  }

  function t(key, fallback) {
    if (global.CivicI18n && typeof global.CivicI18n.t === 'function') {
      var val = global.CivicI18n.t(key);
      if (val && val !== key) return val;
    }
    return fallback;
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getDepartmentOfficer(deptKey) {
    var key = String(deptKey || '').trim().toLowerCase();
    return _officersCache[key] || DEFAULT_OFFICERS[key] || null;
  }

  function renderPanelNode(el) {
    var deptKey = String(el.getAttribute('data-official-dept') || '').trim().toLowerCase();
    var entry = getDepartmentOfficer(deptKey);
    if (!entry || !entry.name) {
      el.style.display = 'none';
      el.innerHTML = '';
      return;
    }

    var isTe = getLang() === 'te';
    var deptLabel = isTe ? (entry.departmentTe || entry.department) : entry.department;
    var designation = isTe ? (entry.designationTe || entry.designation) : entry.designation;
    var designationNote = isTe ? (entry.designationNoteTe || entry.designationNote) : entry.designationNote;
    var refBadge = t('officialDirectory.referenceBadge', isTe ? 'సూచన జాబితా మాత్రమే' : 'Reference Listing Only');
    var heading = t('officialDirectory.sectionLabel', isTe ? 'శాఖాపరమైన అధికారిక సూచన' : 'Official Department Reference');
    var noteText = t(
      'officialDirectory.referenceDisclaimer',
      isTe
        ? 'సూచన ప్రయోజనాల కోసం మాత్రమే. సంతకందారుగా, ఆమోదించే అధికారిగా లేదా ఇమెయిల్ గ్రహీతగా స్వయంచాలకంగా చేర్చబడదు.'
        : 'Listed for department reference only. Not automatically added as a signatory, approving authority, or email recipient.'
    );

    var roleHtml = designation
      ? '<span class="scc-official-ref-role">' + escapeHtml(designation) + '</span>'
      : (designationNote
          ? '<span class="scc-official-ref-pending">' + escapeHtml(designationNote) + '</span>'
          : '');

    el.style.display = '';
    el.setAttribute('role', 'region');
    el.setAttribute('aria-label', heading + ' - ' + deptLabel);
    el.innerHTML =
      '<div class="scc-official-ref-card">' +
        '<div class="scc-official-ref-main">' +
          '<div class="scc-official-ref-eyebrow">' +
            '<span>' + escapeHtml(heading) + '</span>' +
            '<span class="scc-official-ref-sep" aria-hidden="true">•</span>' +
            '<span>' + escapeHtml(deptLabel) + '</span>' +
          '</div>' +
          '<div class="scc-official-ref-name-row">' +
            '<strong class="scc-official-ref-name">' + escapeHtml(entry.name) + '</strong>' +
            roleHtml +
          '</div>' +
        '</div>' +
        '<div class="scc-official-ref-meta">' +
          '<span class="scc-official-ref-badge">' + escapeHtml(refBadge) + '</span>' +
        '</div>' +
        '<div class="scc-official-ref-note">' + escapeHtml(noteText) + '</div>' +
      '</div>';
  }

  function renderOfficialReferencePanels() {
    var nodes = document.querySelectorAll('.scc-official-ref-slot[data-official-dept]');
    for (var i = 0; i < nodes.length; i++) {
      renderPanelNode(nodes[i]);
    }
  }

  function loadOfficialDirectoryFromApi() {
    if (_fetchedOnce || typeof fetch !== 'function') return;
    _fetchedOnce = true;
    var base = (global.CONFIG && global.CONFIG.API_BASE_URL) ? String(global.CONFIG.API_BASE_URL).replace(/\/$/, '') : '';
    fetch(base + '/api/public/official-directory', { method: 'GET' })
      .then(function (res) { return res.ok ? res.json() : null; })
      .then(function (data) {
        if (data && data.success && data.officers && typeof data.officers === 'object') {
          _officersCache = data.officers;
          renderOfficialReferencePanels();
        }
      })
      .catch(function () {});
  }

  global.getDepartmentOfficer = getDepartmentOfficer;
  global.renderOfficialReferencePanels = renderOfficialReferencePanels;

  function init() {
    renderOfficialReferencePanels();
    loadOfficialDirectoryFromApi();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window);
