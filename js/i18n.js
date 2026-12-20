/* ==========================================================================
   Smart Civic Connect — Centralized Internationalization (i18n) Engine
   Supports English ('en') and తెలుగు ('te') across all modules & dynamic UI
   ========================================================================== */
(function () {
  'use strict';

  const STORAGE_KEY = 'scc_lang';
  const SUPPORTED = ['en', 'te'];

  function readInitialLang() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === 'te' || saved === 'en') return saved;
    } catch (_) {}
    return 'en';
  }

  let currentLang = readInitialLang();
  let isApplyingDom = false;
  let observerTimer = null;

  // Embedded fallback dictionary guarantees zero missing keys even before async JSON resolves
  const dicts = {
    en: {
      common: {
        home: 'Home', dashboard: 'Dashboard', submit: 'Submit', cancel: 'Cancel', close: 'Close',
        reset: 'Reset', refresh: 'Refresh', search: 'Search', filter: 'Filter', all: 'All',
        loading: 'Loading...', emptyState: 'No records found matching the current filters.',
        logout: 'Logout', notifications: 'Notifications', alerts: 'Alerts',
        dailyReport: 'Daily Report', selectWard: 'Select Ward', corporator: 'Corporator',
        mayor: 'Mayor', municipalOfficer: 'Municipal Officer', darkMode: 'Dark', lightMode: 'Light',
        installApp: 'Install App', kmc66Wards: 'KMC 66 Wards', originalSubmissionTag: 'Original Citizen Submission'
      },
      status: {
        pending: 'Pending', in_progress: 'In Progress', work_completed: 'Awaiting Sign-off',
        resolved: 'Resolved', rejected: 'Rejected', overdue: 'Overdue (>48h)',
        breached: '48h SLA Breached', approaching: 'Approaching 48h', within_sla: 'Within SLA'
      },
      departments: {
        sanitation: 'Sanitation & Waste Management',
        roads: 'Infrastructure & Roads',
        electricity: 'Smart Electricity Department',
        water_supply: 'Water Supply & Drainage',
        food_safety: 'Food Safety Department'
      },
      categories: {
        garbage: 'Garbage / Solid Waste',
        pothole: 'Pothole / Road Damage',
        water: 'Water / Drainage',
        electricity: 'Electricity / Streetlight',
        food: 'Food Safety / Hygiene'
      }
    },
    te: {
      common: {
        home: 'హోమ్', dashboard: 'డ్యాష్‌బోర్డ్', submit: 'సమర్పించండి', cancel: 'రద్దు చేయండి', close: 'మూసివేయండి',
        reset: 'రీసెట్ చేయండి', refresh: 'రిఫ్రెష్ చేయండి', search: 'వెతకండి', filter: 'ఫిల్టర్ చేయండి', all: 'అన్నీ',
        loading: 'లోడ్ అవుతోంది...', emptyState: 'ప్రస్తుత ఫిల్టర్లకు సంబంధించిన రికార్డులు కనుగొనబడలేదు.',
        logout: 'లాగ్ అవుట్', notifications: 'నోటిఫికేషన్లు', alerts: 'హెచ్చరికలు',
        dailyReport: 'రోజువారీ నివేదిక', selectWard: 'వార్డును ఎంచుకోండి', corporator: 'కార్పొరేటర్',
        mayor: 'మేయర్', municipalOfficer: 'మున్సిపల్ అధికారి', darkMode: 'డార్క్', lightMode: 'లైట్',
        installApp: 'యాప్ ఇన్‌స్టాల్', kmc66Wards: '66 మున్సిపల్ వార్డులు', originalSubmissionTag: 'పౌరుని మూల ఫిర్యాదు'
      },
      status: {
        pending: 'పెండింగ్‌లో ఉంది', in_progress: 'ప్రగతిలో ఉంది', work_completed: 'ఆమోదం కోసం వేచి ఉంది',
        resolved: 'పరిష్కరించబడింది', rejected: 'తిరస్కరించబడింది', overdue: 'గడువు దాటింది (>48గం)',
        breached: '48గం SLA ఉల్లంఘించబడింది', approaching: '48గం సమీపిస్తోంది', within_sla: 'SLA లోపల ఉంది'
      },
      departments: {
        sanitation: 'పారిశుద్ధ్యం & వ్యర్థాల నిర్వహణ',
        roads: 'మౌలిక సదుపాయాలు & రహదారులు',
        electricity: 'స్మార్ట్ విద్యుత్ విభాగం',
        water_supply: 'తాగునీటి సరఫరా & డ్రైనేజీ',
        food_safety: 'ఆహార భద్రత విభాగం'
      },
      categories: {
        garbage: 'చెత్త / ఘన వ్యర్థాలు',
        pothole: 'గుంతలు / రోడ్డు దెబ్బతినడం',
        water: 'నీరు / డ్రైనేజీ',
        electricity: 'విద్యుత్ / వీధి దీపాలు',
        food: 'ఆహార భద్రత / పరిశుభ్రత'
      }
    }
  };

  // Idiomatic phrase map for dynamic buttons, modal headings, table headers & toast notifications
  const PHRASE_TE = {
    'Overview': 'సారాంశం',
    'Issues Queue': 'ఫిర్యాదుల జాబితా',
    'High Priority Zones': 'అత్యధిక ప్రాధాన్యత ప్రాంతాలు',
    'GIS Map': 'GIS మ్యాప్',
    'Audit & Grid': 'ఆడిట్ & గ్రిడ్',
    'KMC 66 Wards': '66 మున్సిపల్ వార్డులు',
    'Home': 'హోమ్',
    'My Reports': 'నా ఫిర్యాదులు',
    'WhatsApp Bot': 'వాట్సాప్ బాట్',
    'Credits': 'క్రెడిట్స్',
    'Report Issue': 'ఫిర్యాదు నమోదు చేయండి',
    'Logout': 'లాగ్ అవుట్',
    'Alerts': 'హెచ్చరికలు',
    'Dark': 'డార్క్',
    'Light': 'లైట్',
    'Install App': 'యాప్ ఇన్‌స్టాల్',
    'Citizen Portal': 'పౌర సేవల పోర్టల్',
    'Register Complaint': 'ఫిర్యాదు నమోదు చేయండి',
    'Track Complaint': 'ఫిర్యాదు స్థితిని తెలుసుకోండి',
    'Submit': 'సమర్పించండి',
    'Cancel': 'రద్దు చేయండి',
    'Close': 'మూసివేయండి',
    'Dashboard': 'డ్యాష్‌బోర్డ్',
    'Pending': 'పెండింగ్‌లో ఉంది',
    'In Progress': 'ప్రగతిలో ఉంది',
    'Resolved': 'పరిష్కరించబడింది',
    'Rejected': 'తిరస్కరించబడింది',
    'Notifications': 'నోటిఫికేషన్లు',
    'Daily Report': 'రోజువారీ నివేదిక',
    'Select Ward': 'వార్డును ఎంచుకోండి',
    'Corporator': 'కార్పొరేటర్',
    'Mayor': 'మేయర్',
    'Ticket': 'టికెట్',
    'Actions': 'చర్యలు',
    'Reset': 'రీసెట్ చేయండి',
    'Refresh': 'రిఫ్రెష్ చేయండి',
    'All Wards': 'అన్ని వార్డులు',
    'All Departments': 'అన్ని విభాగాలు',
    'All Categories': 'అన్ని వర్గాలు',
    'All Severities': 'అన్ని తీవ్రతలు',
    'All Statuses': 'అన్ని స్థితులు',
    'Critical': 'అత్యవసరం',
    'High': 'అధికం',
    'Medium': 'మధ్యస్థం',
    'Low': 'తక్కువ',
    'Inspect History': 'చరిత్ర పరిశీలించండి',
    'View Details': 'వివరాలు చూడండి',
    'Assign Squad': 'బృందాన్ని కేటాయించండి',
    'Verify & Resolve': 'ధృవీకరించి పరిష్కరించండి',
    'Reject Work': 'పనిని తిరస్కరించండి',
    'Mark Complete': 'పూర్తయినట్లు గుర్తించండి',
    'Start En Route': 'ప్రయాణం ప్రారంభించండి',
    'Mark Arrived': 'ప్రదేశానికి చేరుకున్నాను',
    'My Tasks': 'నా పనులు',
    'Completed History': 'పూర్తయిన పనులు',
    'Squad Profile': 'బృందం ప్రొఫైల్',
    'Hygiene Violations': 'పరిశుభ్రత ఉల్లంఘనలు',
    'Certified Vendors & QR': 'ధృవీకృత విక్రేతలు & QR',
    'Penalties & Guidelines': 'జరిమానాలు & మార్గదర్శకాలు',
    'Log Inspection Notice': 'తనిఖీ నోటీసు నమోదు',
    'All Food Reports': 'అన్ని ఆహార నివేదికలు',
    'Pending / On Notice': 'పెండింగ్ / నోటీసులో ఉన్నవి',
    'Rectified & Restored': 'సరిదిద్దబడినవి',
    'All Establishments': 'అన్ని సంస్థలు',
    'Certified Grade A+ (Passed)': 'గ్రేడ్ A+ ధృవీకరించబడినవి',
    'Statutory Violation Notices': 'చట్టబద్ధ ఉల్లంఘన నోటీసులు',
    'Municipal Operations & Infrastructure': 'మున్సిపల్ కార్యకలాపాలు & మౌలిక సదుపాయాలు',
    'Total City Reports': 'మొత్తం నగర ఫిర్యాదులు',
    'Resolution Rate': 'పరిష్కార రేటు',
    'Active Pending Issues': 'పెండింగ్ ఫిర్యాదులు',
    'Breached SLA Alerts': 'SLA దాటిన హెచ్చరికలు',
    'Executive Action & Field Squad Roster': 'అధికారి చర్యలు & క్షేత్ర బృందాల వివరాలు',
    'System Operational Audit Ledger': 'సిస్టమ్ కార్యాచరణ ఆడిట్ రిజిస్టర్',
    '33/11 KV Electrical Feeder Telemetry': '33/11 KV విద్యుత్ ఫీడర్ టెలిమెట్రీ',
    'Preventive Risk & High Priority Zones': 'నివారణ ప్రమాదం & అత్యధిక ప్రాధాన్యత ప్రాంతాలు',
    'Citizen Rewards & Civic Credits': 'పౌర బహుమతులు & సిటిజన్ క్రెడిట్స్',
    'Redeem Points': 'పాయింట్లు రిడీమ్ చేయండి',
    'Ward Overview': 'వార్డు సారాంశం',
    '48h Escalations': '48గం ఎస్కలేషన్లు',
    'Ward Daily Reports': 'వార్డు రోజువారీ నివేదికలు',
    'City Overview': 'నగర సారాంశం',
    '66-Ward Comparison': '66-వార్డుల పోలిక',
    'City Escalations': 'నగర ఎస్కలేషన్లు',
    'Consolidated Daily Reports': 'సమగ్ర రోజువారీ నివేదికలు',
    'Download Official PDF': 'అధికారిక PDF డౌన్‌లోడ్',
    'Mark All Read': 'అన్నీ చదివినట్లు గుర్తించు',
    'View Complaint': 'ఫిర్యాదు చూడండి',
    'Approve Action': 'చర్యను ఆమోదించండి',
    'Reject Plan': 'ప్రణాళికను తిరస్కరించండి',
    'Assign Preventive Plan': 'నివారణ ప్రణాళిక కేటాయించండి',
    'Modify Plan': 'ప్రణాళికను సవరించండి',
    'Marked all notifications read.': 'అన్ని నోటిఫికేషన్లు చదివినట్లు గుర్తించబడ్డాయి.',
    'Report generated successfully.': 'నివేదిక విజయవంతంగా రూపొందించబడింది.',
    'Role switched cleanly.': 'పాత్ర విజయవంతంగా మార్చబడింది.',
    'Enter your registered email first.': 'ముందుగా మీ నమోదిత ఈమెయిల్ ఐడిని నమోదు చేయండి.',
    'Access granted! Welcome,': 'లాగిన్ విజయవంతమైంది! స్వాగతం,',
    'Role switched to Municipal Officer': 'పాత్ర మున్సిపల్ అధికారిగా మార్చబడింది',
    'Role switched to Corporator': 'పాత్ర కార్పొరేటర్‌గా మార్చబడింది',
    'Role switched to Mayor': 'పాత్ర మేయర్‌గా మార్చబడింది',
    'Logged out safely.': 'సురక్షితంగా లాగ్ అవుట్ అయ్యారు.',
    'Municipal Command': 'మున్సిపల్ కమాండ్',
    'Field Squad Portal': 'ఫీల్డ్ స్క్వాడ్ పోర్టల్',
    'Priority Action Queue': 'ప్రాధాన్యత చర్యల జాబితా',
    'View All in Queue': 'అన్ని ఫిర్యాదులు చూడండి',
    'Inspect High Priority Zones': 'అత్యధిక ప్రాధాన్యత ప్రాంతాలను పరిశీలించండి',
    'Civic Intelligence & Recurrence Radar': 'సివిక్ ఇంటెలిజెన్స్ & పునరావృత అంచనా',
    'Citizen Credits Awarded': 'పౌరులకు అందించిన క్రెడిట్స్',
    'High Priority Zones Monitored': 'పర్యవేక్షణలోని ప్రాధాన్యత ప్రాంతాలు',
    'Within 48h SLA': '48 గంటల SLA లోపల',
    'Under Preventive Oversight': 'నివారణ పర్యవేక్షణలో',
    'Recognition & Streak Pool': 'గుర్తింపు & ప్రోత్సాహక నిధి',
    'Assigned Field Work Orders': 'కేటాయించబడిన క్షేత్ర పని ఆదేశాలు',
    'Completed & Cleared Work Orders': 'పూర్తయిన క్షేత్ర పనులు',
    'Squad Information & Equipment Assignment': 'బృందం సమాచారం & పరికరాల కేటాయింపు',
    'Civic AI Understanding': 'AI ఫిర్యాదు విశ్లేషణ',
    'Understand My Complaint with AI': 'AI ద్వారా ఫిర్యాదును విశ్లేషించండి',
    'Capture Photo': 'ఫోటో తీయండి',
    'Upload from Device': 'పరికరం నుండి అప్‌లోడ్ చేయండి',
    'Department:': 'విభాగం:',
    'Urgency / Severity:': 'తీవ్రత / అత్యవసరం:',
    'Complaint Summary / Short Title:': 'ఫిర్యాదు సారాంశం / క్లుప్త శీర్షిక:',
    'State:': 'రాష్ట్రం:',
    'City / District:': 'నగరం / జిల్లా:',
    'Ward / Zone:': 'వార్డు / ప్రాంతం:',
    'Locate': 'గుర్తించండి',
    'Map': 'మ్యాప్',
    'View 66-Ward Corporator Directory': '66-వార్డుల కార్పొరేటర్ల జాబితా చూడండి',
    'Filter Follow-ups Only': 'ఫాలో-అప్‌లు మాత్రమే ఫిల్టర్ చేయండి',
    'Grievance & Details': 'ఫిర్యాదు & వివరాలు',
    'Status & Stage': 'స్థితి & దశ',
    '48h SLA': '48గం SLA',
    'Action': 'చర్య'
  };

  function deepMerge(target, source) {
    if (!source || typeof source !== 'object') return target;
    Object.keys(source).forEach((k) => {
      if (source[k] && typeof source[k] === 'object' && !Array.isArray(source[k])) {
        if (!target[k] || typeof target[k] !== 'object') target[k] = {};
        deepMerge(target[k], source[k]);
      } else {
        target[k] = source[k];
      }
    });
    return target;
  }

  function lookupKey(dict, keyPath) {
    if (!dict || !keyPath) return undefined;
    const parts = String(keyPath).split('.');
    let cur = dict;
    for (let i = 0; i < parts.length; i++) {
      if (cur && typeof cur === 'object' && parts[i] in cur) {
        cur = cur[parts[i]];
      } else {
        return undefined;
      }
    }
    return typeof cur === 'string' ? cur : undefined;
  }

  function interpolate(str, vars) {
    if (!vars || typeof str !== 'string') return str;
    return str.replace(/\{([a-zA-Z0-9_]+)\}/g, (_, k) => (k in vars && vars[k] !== undefined ? String(vars[k]) : `{${k}}`));
  }

  function t(keyPath, vars) {
    let val = lookupKey(dicts[currentLang], keyPath);
    if (val === undefined) {
      val = lookupKey(dicts.en, keyPath);
    }
    if (val === undefined) {
      return typeof vars === 'string' ? vars : String(keyPath || '');
    }
    return typeof vars === 'object' && vars !== null ? interpolate(val, vars) : val;
  }

  function tStatus(rawStatus) {
    const k = String(rawStatus || 'pending').trim().toLowerCase();
    const mapped = {
      pending: 'status.pending',
      submitted: 'status.pending',
      in_progress: 'status.in_progress',
      'in progress': 'status.in_progress',
      work_completed: 'status.work_completed',
      'awaiting sign-off': 'status.work_completed',
      resolved: 'status.resolved',
      rejected: 'status.rejected',
      overdue: 'status.overdue',
      breached: 'status.breached',
      approaching: 'status.approaching',
      within_sla: 'status.within_sla'
    }[k];
    return mapped ? t(mapped) : String(rawStatus || '');
  }

  function tDept(deptKey, fallback) {
    const k = String(deptKey || '').trim().toLowerCase();
    const keyMap = {
      sanitation: 'departments.sanitation',
      roads: 'departments.roads',
      electricity: 'departments.electricity',
      water_supply: 'departments.water_supply',
      food_safety: 'departments.food_safety'
    };
    if (keyMap[k]) return t(keyMap[k]);
    return fallback || String(deptKey || '');
  }

  function tCat(catKey, fallback) {
    const k = String(catKey || '').trim().toLowerCase();
    if (k.includes('garbage') || k.includes('waste') || k.includes('sanitation')) return t('categories.garbage');
    if (k.includes('pothole') || k.includes('road')) return t('categories.pothole');
    if (k.includes('water') || k.includes('drain')) return t('categories.water');
    if (k.includes('electric') || k.includes('spark') || k.includes('light')) return t('categories.electricity');
    if (k.includes('food')) return t('categories.food');
    return fallback || String(catKey || '');
  }

  function tSeverity(sev) {
    const k = String(sev || 'medium').trim().toLowerCase();
    return lookupKey(dicts[currentLang], `severity.${k}`) || lookupKey(dicts.en, `severity.${k}`) || String(sev || '');
  }

  function trPhrase(rawText) {
    if (currentLang === 'en' || !rawText) return rawText;
    const raw = String(rawText);
    const trimmed = raw.trim();
    if (PHRASE_TE[trimmed]) {
      return raw.replace(trimmed, PHRASE_TE[trimmed]);
    }
    // Partial prefix matching for dynamic notifications & greetings
    let out = raw;
    if (out.startsWith('Access granted! Welcome,')) {
      return out.replace('Access granted! Welcome,', 'లాగిన్ విజయవంతమైంది! స్వాగతం,');
    }
    if (out.startsWith('Language switched')) {
      return 'భాష తెలుగులోకి మార్చబడింది';
    }
    if (out.includes('complaint(s)')) {
      out = out.replace(/complaint\(s\)/g, 'ఫిర్యాదులు');
    }
    if (out.includes('Loaded demo credentials for')) {
      out = out.replace('Loaded demo credentials for', 'డెమో వివరాలు లోడ్ చేయబడ్డాయి:');
    }
    return out;
  }

  function updateSwitcherPills() {
    document.querySelectorAll('[data-lang-switcher]').forEach((wrap) => {
      wrap.querySelectorAll('[data-set-lang]').forEach((btn) => {
        const btnLang = btn.getAttribute('data-set-lang');
        const active = btnLang === currentLang;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
    });
  }

  function applyTranslations(root) {
    const scope = root && root.querySelectorAll ? root : document;
    isApplyingDom = true;
    try {
      document.documentElement.setAttribute('lang', currentLang);
      document.documentElement.setAttribute('data-lang', currentLang);

      // 1. Explicit data-i18n attributes
      scope.querySelectorAll('[data-i18n]').forEach((el) => {
        const key = el.getAttribute('data-i18n');
        if (!key) return;
        const val = t(key);
        if (val && el.textContent !== val) el.textContent = val;
      });
      scope.querySelectorAll('[data-i18n-html]').forEach((el) => {
        const key = el.getAttribute('data-i18n-html');
        if (!key) return;
        const val = t(key);
        if (val && el.innerHTML !== val) el.innerHTML = val;
      });
      scope.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
        const key = el.getAttribute('data-i18n-placeholder');
        if (!key) return;
        const val = t(key);
        if (val) el.setAttribute('placeholder', val);
      });
      scope.querySelectorAll('[data-i18n-title]').forEach((el) => {
        const key = el.getAttribute('data-i18n-title');
        if (!key) return;
        const val = t(key);
        if (val) el.setAttribute('title', val);
      });

      // 2. Non-destructive phrase mapping for static UI labels without data-i18n,
      // skipping user-submitted complaint text ([data-no-translate], .original-complaint-text)
      const uiSelector = [
        '.section-title', '.section-desc', '.stat-label', 'th', 'option',
        '.dash-nav-pill', '.mobile-nav-label', '.rep-subtab-btn', '.btn-switch-portal',
        '.filter-chip', '.food-filter-chip', '.vendor-filter-chip', '.theme-label',
        '.modal-header h3', '.modal-header p', '.auth-label', '.gov-hc-title', '.gov-hc-desc',
        '.topbar-brand-title', '.cmd-metric-sub', '.form-label'
      ].join(',');

      scope.querySelectorAll(uiSelector).forEach((el) => {
        if (el.hasAttribute('data-i18n') || el.closest('[data-no-translate="true"]') || el.closest('#sccCivicChatbotRoot')) return;
        if (el.children.length > 0 && el.tagName !== 'OPTION' && el.tagName !== 'TH' && el.tagName !== 'BUTTON') {
          // Translate only direct non-empty text node if safe
          for (let i = 0; i < el.childNodes.length; i++) {
            const node = el.childNodes[i];
            if (node.nodeType === 3) {
              const txt = node.nodeValue.trim();
              if (!txt) continue;
              if (!el.dataset.i18nTextOrig) el.dataset.i18nTextOrig = node.nodeValue;
              if (currentLang === 'en') {
                node.nodeValue = el.dataset.i18nTextOrig;
              } else {
                const origTrim = el.dataset.i18nTextOrig.trim();
                if (PHRASE_TE[origTrim]) {
                  node.nodeValue = el.dataset.i18nTextOrig.replace(origTrim, PHRASE_TE[origTrim]);
                }
              }
            }
          }
          return;
        }
        const orig = el.dataset.i18nOrig !== undefined ? el.dataset.i18nOrig : el.textContent;
        if (!el.dataset.i18nOrig) el.dataset.i18nOrig = orig;
        if (currentLang === 'en') {
          if (el.textContent !== el.dataset.i18nOrig) el.textContent = el.dataset.i18nOrig;
        } else {
          const translated = trPhrase(el.dataset.i18nOrig);
          if (translated && translated !== el.textContent) el.textContent = translated;
        }
      });

      updateSwitcherPills();
    } finally {
      isApplyingDom = false;
    }
  }

  function refreshDynamicViews() {
    try {
      if (window.auth && typeof window.auth.getUser === 'function' && window.auth.isAuthenticated && window.auth.isAuthenticated()) {
        if (window.db && typeof window.db._notify === 'function') {
          window.db._notify();
        }
        if (typeof window.syncMunicipalPerspectiveFromAuth === 'function') {
          window.syncMunicipalPerspectiveFromAuth(true);
        }
        if (typeof window.refreshAuditLedger === 'function') {
          window.refreshAuditLedger();
        }
        if (typeof window.renderPredictiveHotspotsUI === 'function') {
          window.renderPredictiveHotspotsUI();
        }
        if (typeof window.renderCivicRewardsUI === 'function') {
          window.renderCivicRewardsUI();
        }
        if (typeof window.renderCitizenNotifDrawer === 'function') {
          window.renderCitizenNotifDrawer();
        }
        if (typeof window.refreshDedicatedAuditDashboard === 'function') {
          const auditView = document.getElementById('auditMasterView');
          if (auditView && auditView.classList.contains('active')) {
            window.refreshDedicatedAuditDashboard();
          }
        }
        if (typeof window.refreshElectricityDashboard === 'function') {
          const elecView = document.getElementById('electricityMasterView');
          if (elecView && elecView.classList.contains('active')) {
            window.refreshElectricityDashboard();
          }
        }
        if (typeof window.loadCitizenPublicOutageStrip === 'function') {
          const citView = document.getElementById('citizenMasterView');
          if (citView && citView.classList.contains('active')) {
            window.loadCitizenPublicOutageStrip();
          }
        }
      }
      // Update auth screen dynamic header text if visible
      const authView = document.getElementById('authGatewayView');
      if (authView && authView.classList.contains('active') && typeof window.switchAuthDeptTab === 'function') {
        const activeTabBtn = authView.querySelector('.auth-tab-btn.active');
        const dept = activeTabBtn ? activeTabBtn.getAttribute('data-dept') : 'citizen';
        if (dept) window.switchAuthDeptTab(dept);
      }
      // Sync floating Civic Chatbot widget language cleanly
      if (window.CivicChatbot && typeof window.CivicChatbot.syncAppLanguage === 'function') {
        window.CivicChatbot.syncAppLanguage(currentLang);
      }
      // Refresh official bilingual branding headers across all portals
      if (typeof window.renderOfficialBrandingHeaders === 'function') {
        window.renderOfficialBrandingHeaders();
      }
      // Refresh public Gallery captions and Feedback rating label in active language
      if (typeof window.refreshPublicPortalLanguage === 'function') {
        window.refreshPublicPortalLanguage();
      }
      if (typeof window.renderOfficialReferencePanels === 'function') {
        window.renderOfficialReferencePanels();
      }
    } catch (e) {
      console.warn('[CivicI18n] Dynamic refresh notice:', e);
    }
    applyTranslations(document);
  }

  function setLanguage(lang, opts = {}) {
    const target = SUPPORTED.includes(lang) ? lang : 'en';
    currentLang = target;
    try {
      localStorage.setItem(STORAGE_KEY, target);
    } catch (_) {}

    if (opts.silent) {
      applyTranslations(document);
      return currentLang;
    }
    refreshDynamicViews();
    if (opts.notify !== false && typeof window.showToast === 'function') {
      const msg = currentLang === 'te' ? 'భాష తెలుగులోకి మార్చబడింది' : 'Language switched to English';
      window.showToast(msg, 'info', '🌐');
    }
    return currentLang;
  }

  async function loadTranslationFiles() {
    try {
      const [enResp, teResp] = await Promise.all([
        fetch('/translations/en.json', { cache: 'no-cache' }),
        fetch('/translations/te.json', { cache: 'no-cache' })
      ]);
      if (enResp.ok) deepMerge(dicts.en, await enResp.json());
      if (teResp.ok) deepMerge(dicts.te, await teResp.json());
      applyTranslations(document);
    } catch (err) {
      console.warn('[CivicI18n] Fallback inline dictionaries active:', err);
    }
  }

  function wrapToastAndObserver() {
    // Wrap window.showToast dynamically once bundle.js defines it
    let toastWrapped = false;
    const ensureToastWrapped = () => {
      if (toastWrapped || typeof window.showToast !== 'function') return;
      const origToast = window.showToast;
      window.showToast = function (message, type, icon) {
        const finalMsg = currentLang === 'te' ? trPhrase(message) : message;
        return origToast.call(this, finalMsg, type, icon);
      };
      toastWrapped = true;
    };
    ensureToastWrapped();
    setTimeout(ensureToastWrapped, 300);

    // Observe newly rendered modals / tables / cards to translate seamlessly
    const observer = new MutationObserver(() => {
      if (isApplyingDom || currentLang === 'en') return;
      if (observerTimer) cancelAnimationFrame(observerTimer);
      observerTimer = requestAnimationFrame(() => applyTranslations(document));
    });
    if (document.body) {
      observer.observe(document.body, { childList: true, subtree: true });
    }
  }

  const api = {
    getLanguage: () => currentLang,
    setLanguage,
    t,
    tStatus,
    tDept,
    tCat,
    tSeverity,
    trPhrase,
    applyTranslations,
    refreshDynamicViews,
    reloadDictionaries: loadTranslationFiles,
    supportedLanguages: SUPPORTED
  };

  window.CivicI18n = api;
  window.t = t;
  window.switchAppLanguage = (lang) => setLanguage(lang);

  document.documentElement.setAttribute('lang', currentLang);
  document.documentElement.setAttribute('data-lang', currentLang);

  loadTranslationFiles();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      applyTranslations(document);
      wrapToastAndObserver();
    });
  } else {
    applyTranslations(document);
    wrapToastAndObserver();
  }
})();
