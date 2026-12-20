(function (global) {
  'use strict';

  var GOV_LOGO_PATH = 'assets/branding/ap_govt_logo.jpg';
  var COLLEGE_LOGO_PATH = 'assets/branding/aditya_university_logo.jpg';

  var PORTAL_LABELS = {
    gateway: {
      en: 'Unified Civic Governance & Login Portal',
      te: 'సమీకృత పౌర పరిపాలన మరియు లాగిన్ పోర్టల్',
      subEn: 'Kakinada Municipal Corporation • Public Grievance & Departmental Access',
      subTe: 'కాకినాడ మున్సిపల్ కార్పొరేషన్ • ప్రజా ఫిర్యాదుల మరియు విభాగాల పోర్టల్'
    },
    citizen: {
      en: 'Citizen Services Portal',
      te: 'పౌర సేవల పోర్టల్',
      subEn: 'Kakinada Municipal Corporation • Grievance Registration & Tracking',
      subTe: 'కాకినాడ మున్సిపల్ కార్పొరేషన్ • ఫిర్యాదు నమోదు మరియు ట్రాకింగ్'
    },
    municipal: {
      en: 'Municipal Administration Portal',
      te: 'మున్సిపల్ పరిపాలన పోర్టల్',
      subEn: 'Kakinada Municipal Corporation • Command, SLA & Departmental Operations',
      subTe: 'కాకినాడ మున్సిపల్ కార్పొరేషన్ • కమాండ్, SLA మరియు విభాగాల నిర్వహణ'
    },
    municipal_corporator: {
      en: 'Ward Corporator Management Portal',
      te: 'వార్డు కార్పొరేటర్ నిర్వహణ పోర్టల్',
      subEn: 'Kakinada Municipal Corporation • Ward-Level Grievance & SLA Oversight',
      subTe: 'కాకినాడ మున్సిపల్ కార్పొరేషన్ • వార్డు స్థాయి ఫిర్యాదులు మరియు SLA పర్యవేక్షణ'
    },
    municipal_mayor: {
      en: 'Mayor City-Wide Governance Portal',
      te: 'మేయర్ నగర స్థాయి పరిపాలన పోర్టల్',
      subEn: 'Kakinada Municipal Corporation • All 66 Wards Executive Command',
      subTe: 'కాకినాడ మున్సిపల్ కార్పొరేషన్ • 66 వార్డుల నగర స్థాయి పర్యవేక్షణ'
    },
    electricity: {
      en: 'Electricity Department Portal',
      te: 'విద్యుత్ శాఖ పోర్టల్',
      subEn: 'Grid Operations, Power Outages, Pole Maintenance & Integrated Audit Portal',
      subTe: 'గ్రిడ్ నిర్వహణ, విద్యుత్ అంతరాయాలు, స్తంభాల మరమ్మతు & ఆడిట్ పోర్టల్'
    },
    food: {
      en: 'Food Safety Inspection Portal',
      te: 'ఆహార భద్రత తనిఖీ పోర్టల్',
      subEn: 'Kakinada Municipal Corporation • Hygiene Compliance & Enforcement',
      subTe: 'కాకినాడ మున్సిపల్ కార్పొరేషన్ • ఆహార పరిశుభ్రత మరియు తనిఖీ విభాగం'
    },
    worker: {
      en: 'Field Worker & Crew Portal',
      te: 'క్షేత్ర స్థాయి సిబ్బంది పోర్టల్',
      subEn: 'Kakinada Municipal Corporation • Ground Resolution & Evidence Dispatch',
      subTe: 'కాకినాడ మున్సిపల్ కార్పొరేషన్ • క్షేత్రస్థాయి పరిష్కారం మరియు సాక్ష్య నమోదు'
    }
  };

  var GATEWAY_TAB_PORTAL_MAP = {
    citizen: 'citizen',
    municipal: 'municipal',
    worker: 'worker',
    electricity: 'electricity',
    food: 'food',
    default: 'gateway'
  };

  var activeGatewayDept = 'citizen';

  function getLang() {
    try {
      if (global.CivicI18n && typeof global.CivicI18n.getLanguage === 'function') {
        return global.CivicI18n.getLanguage() === 'te' ? 'te' : 'en';
      }
      var stored = localStorage.getItem('smartCivicLang');
      if (stored === 'te') return 'te';
    } catch (e) {}
    return 'en';
  }

  function resolvePortalKey(rawKey) {
    var key = String(rawKey || 'gateway').toLowerCase();
    if (key === 'gateway') {
      return GATEWAY_TAB_PORTAL_MAP[activeGatewayDept] || 'gateway';
    }
    if (key === 'municipal') {
      try {
        var authSvc = global.auth || global.CivicAuth;
        var user = authSvc && typeof authSvc.getUser === 'function'
          ? authSvc.getUser()
          : null;
        var activeRole = user && (user.activeRole || user.role) ? String(user.activeRole || user.role).toUpperCase() : '';
        if (activeRole === 'MAYOR') return 'municipal_mayor';
        if (activeRole === 'CORPORATOR') return 'municipal_corporator';
      } catch (e) {}
      return 'municipal';
    }
    return PORTAL_LABELS[key] ? key : 'gateway';
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function applyBannerContent(el, portalKey, lang) {
    var info = PORTAL_LABELS[portalKey] || PORTAL_LABELS.gateway;
    var isTe = lang === 'te';
    var projectTitle = isTe ? 'స్మార్ట్ సివిక్ కనెక్ట్ (Smart Civic Connect)' : 'Smart Civic Connect';
    var portalHeading = isTe ? info.te : info.en;
    var subHeading = isTe ? info.subTe : info.subEn;
    var leftAlt = isTe ? 'ఆంధ్రప్రదేశ్ ప్రభుత్వ అధికారిక చిహ్నం' : 'Government of Andhra Pradesh Official Emblem';
    var rightAlt = isTe ? 'ఆదిత్య విశ్వవిద్యాలయం అధికారిక లోగో' : 'Aditya University Official Logo';

    el.setAttribute('data-resolved-portal', portalKey);
    el.setAttribute('role', 'region');
    el.setAttribute('aria-label', 'Smart Civic Connect Official Branding Header');

    var existingInner = el.querySelector('.scc-banner-inner');
    if (existingInner) {
      var titleEl = existingInner.querySelector('.scc-project-title');
      var headEl = existingInner.querySelector('.scc-portal-heading');
      var subEl = existingInner.querySelector('.scc-portal-subheading');
      var govImg = existingInner.querySelector('.scc-gov-logo');
      var colImg = existingInner.querySelector('.scc-college-logo');
      if (titleEl) titleEl.textContent = projectTitle;
      if (headEl) headEl.textContent = portalHeading;
      if (subEl) subEl.textContent = subHeading;
      if (govImg) govImg.alt = leftAlt;
      if (colImg) colImg.alt = rightAlt;
      return;
    }

    el.innerHTML =
      '<div class="scc-banner-inner">' +
        '<div class="scc-logo-slot scc-logo-slot-left">' +
          '<div class="scc-logo-frame">' +
            '<img src="' + GOV_LOGO_PATH + '" alt="' + escapeHtml(leftAlt) + '" class="scc-official-logo scc-gov-logo" loading="eager" decoding="async" />' +
          '</div>' +
        '</div>' +
        '<div class="scc-banner-center">' +
          '<div class="scc-project-title">' + escapeHtml(projectTitle) + '</div>' +
          '<div class="scc-portal-heading">' + escapeHtml(portalHeading) + '</div>' +
          '<div class="scc-portal-subheading">' + escapeHtml(subHeading) + '</div>' +
        '</div>' +
        '<div class="scc-logo-slot scc-logo-slot-right">' +
          '<div class="scc-logo-frame">' +
            '<img src="' + COLLEGE_LOGO_PATH + '" alt="' + escapeHtml(rightAlt) + '" class="scc-official-logo scc-college-logo" loading="eager" decoding="async" />' +
          '</div>' +
        '</div>' +
      '</div>';
  }

  function renderOfficialBrandingHeaders() {
    var lang = getLang();
    var nodes = document.querySelectorAll('.scc-official-banner[data-portal-key]');
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      var rawKey = el.getAttribute('data-portal-key') || 'gateway';
      applyBannerContent(el, resolvePortalKey(rawKey), lang);
    }
  }

  function updateGatewayBrandingPortal(deptKey) {
    var normalized = String(deptKey || 'gateway').toLowerCase();
    activeGatewayDept = PORTAL_LABELS[normalized] || GATEWAY_TAB_PORTAL_MAP[normalized] ? normalized : 'gateway';
    var gatewayNode = document.querySelector('#authGatewayView .scc-official-banner[data-portal-key="gateway"]');
    if (!gatewayNode) {
      renderOfficialBrandingHeaders();
      return;
    }
    applyBannerContent(gatewayNode, resolvePortalKey('gateway'), getLang());
  }

  global.renderOfficialBrandingHeaders = renderOfficialBrandingHeaders;
  global.updateGatewayBrandingPortal = updateGatewayBrandingPortal;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', renderOfficialBrandingHeaders);
  } else {
    renderOfficialBrandingHeaders();
  }
})(window);
