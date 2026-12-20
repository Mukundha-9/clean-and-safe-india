/* ==========================================================================
   Smart Civic Connect — Login-Free Floating Civic Grievance Chatbot Widget
   Supports English & Telugu (తెలుగు), Web Speech API Voice Input (te-IN / en-IN),
   File/Photo Upload, 66 Kakinada Wards, Status Tracking & Feedback
   ========================================================================== */
(function () {
  'use strict';

  const LOCAL_TICKETS_KEY = 'scc_chatbot_local_tickets_v1';

  const CATEGORIES = [
    { id: 'Garbage', en: 'Garbage', te: 'చెత్త / పారిశుద్ధ్యం', icon: '🗑️' },
    { id: 'Potholes', en: 'Potholes', te: 'రోడ్డు గుంతలు', icon: '🕳️' },
    { id: 'Street Lights', en: 'Street Lights', te: 'వీధి దీపాలు', icon: '💡' },
    { id: 'Water Leakage', en: 'Water Leakage', te: 'నీటి లీకేజీ', icon: '💧' },
    { id: 'Drainage', en: 'Drainage', te: 'డ్రైనేజీ / కాలువ', icon: '🌊' },
    { id: 'Power/Electric Pole', en: 'Power/Electric Pole', te: 'విద్యుత్ స్తంభం / కరెంట్', icon: '⚡' },
    { id: 'Traffic', en: 'Traffic', te: 'ట్రాఫిక్ అడ్డంకి', icon: '🚦' },
    { id: 'Unhygienic Food Stall', en: 'Unhygienic Food Stall', te: 'అపరిశుభ్ర ఆహార బండి', icon: '🍲' },
    { id: 'Illegal Dumping', en: 'Illegal Dumping', te: 'అక్రమ చెత్త పడవేయడం', icon: '🚛' }
  ];

  const I18N = {
    en: {
      changeLang: 'భాష / Language',
      noLoginTag: 'No Login Needed',
      menuPrompt: 'How can I help you today? Please choose the service you need:',
      btnRegister: 'Register New Grievance',
      btnStatus: 'Check Status',
      btnFeedback: 'Feedback',
      regInstructionsTitle: 'Register New Grievance (No Login Required)',
      regInstructionsBody:
        'Share your grievance in one of these ways:\n1. Upload photo/document of the issue (jpeg, png, pdf)\n2. Type your grievance in the chat below\n3. Tap the mic button to speak in Telugu or English',
      selectCatLabel: 'Issue Category *',
      wardLabel: 'Kakinada Ward (1–66)',
      wardAny: 'Select Ward (Optional / Use GPS)',
      gpsBtn: '📍 Auto GPS',
      gpsFetching: 'Detecting...',
      gpsSuccess: (w, c) => (w ? `Ward ${w} detected (${c || 'KMC'})` : 'Inside Kakinada Municipal Limits'),
      gpsOutside: 'Coordinates outside Kakinada limits — please pick Ward 1–66 manually.',
      gpsDenied: 'Location permission denied — select Ward 1–66 or enter landmark.',
      landmarkPh: 'Landmark / Street in Kakinada *',
      namePh: 'Your Name (Optional)',
      mobilePh: '10-digit Mobile (for status SMS)',
      descPh: 'Describe the civic issue briefly...',
      submitGrievanceBtn: 'Submit Grievance & Get Ticket ID',
      submitting: 'Submitting grievance...',
      needDescErr: 'Please enter a brief description or select a category & landmark first.',
      needMobileErr: 'Please enter a valid 10-digit mobile number (or leave it blank).',
      ticketSuccessTitle: 'Grievance Registered Successfully!',
      ticketLabel: 'Grievance Ticket ID:',
      wardInfoLabel: 'Ward & Corporator:',
      slaInfoLabel: 'Department & SLA:',
      statusNowBtn: '🔍 Check This Ticket Status',
      backMenuBtn: '🏠 Back to Service Menu',
      statusPrompt: 'Please enter your Grievance ID (e.g. SCC-KKD-2026-1234) or 10-digit Mobile Number in the box below to check live status:',
      recentTicketsLabel: 'Your recent tickets on this device:',
      statusNotFound: 'No grievance found for that Ticket ID or mobile number. Please check and try again.',
      stageLabel: 'Current Status Stage:',
      feedbackPrompt: 'We value your feedback! Please choose a rating (1–5 stars) and share a quick comment below:',
      feedbackPh: 'Write or speak your feedback (optional)...',
      feedbackSubmitBtn: 'Submit Feedback',
      feedbackThanks: 'Thank you! Your feedback has been recorded for Kakinada Municipal Governance.',
      feedbackPickStar: 'Please tap 1 to 5 stars first.',
      inputPh: 'Type your message... / మీ సందేశాన్ని టైప్ చేయండి...',
      micHint: 'Press the mic to speak clearly in Telugu or English',
      micListening: 'Listening in English (en-IN)...',
      micListeningTe: 'తెలుగులో వింటోంది (te-IN)...',
      micStopDone: 'Stop / Done',
      voiceLabel: 'Voice:',
      micUnsupported: 'Voice input is not supported in this browser. Please type your grievance or upload a photo instead.',
      micDenied: 'Microphone permission was blocked. Please allow mic access in browser settings or type/upload your photo below.',
      micNoSpeech: 'No clear voice detected. Tap the mic and speak closer to your microphone, or type below.',
      micNoHardware: 'No active microphone was found on this device. Please type or upload a photo instead.',
      micErr: 'Voice recognition was interrupted. Review text or tap the mic again.',
      autoDetectedSummary: (catLabel, wardNum) =>
        `✨ Auto-detected from input: ${catLabel}${wardNum ? ' • Ward ' + wardNum : ''}`,
      fileUploaded: (name) => `Attached file: ${name}`,
      invalidFileType: 'Only JPEG, PNG, or PDF files (under 4 MB) are supported.',
      stageNames: {
        'Submitted': 'Submitted',
        'Assigned to Ward Sachivalayam': 'Assigned to Ward Sachivalayam',
        'In Progress': 'In Progress',
        'Resolved': 'Resolved'
      }
    },
    te: {
      changeLang: 'Change / భాష మార్చండి',
      noLoginTag: 'లాగిన్ అవసరం లేదు',
      menuPrompt: 'నేను మీకు ఏ విధంగా సహాయపడగలను? దయచేసి మీకు కావలసిన సేవను ఎంచుకోండి:',
      btnRegister: 'కొత్త ఫిర్యాదు నమోదు చేయండి',
      btnStatus: 'ఫిర్యాదు స్థితిని తనిఖీ చేయండి',
      btnFeedback: 'అభిప్రాయం తెలియజేయండి',
      regInstructionsTitle: 'కొత్త ఫిర్యాదు నమోదు (లాగిన్ అవసరం లేదు)',
      regInstructionsBody:
        'మీ ఫిర్యాదును ఈ విధంగా పంచుకోండి:\n1. సమస్య ఫోటో / పత్రాన్ని అప్‌లోడ్ చేయండి (jpeg, png, pdf)\n2. క్రింది చాట్‌లో మీ ఫిర్యాదును టైప్ చేయండి\n3. తెలుగు లేదా ఇంగ్లీష్‌లో మాట్లాడటానికి మైక్ బటన్‌ను నొక్కండి',
      selectCatLabel: 'సమస్య వర్గం *',
      wardLabel: 'కాకినాడ వార్డు సంఖ్య (1–66)',
      wardAny: 'వార్డును ఎంచుకోండి (లేదా GPS వాడండి)',
      gpsBtn: '📍 GPS గుర్తింపు',
      gpsFetching: 'గుర్తిస్తోంది...',
      gpsSuccess: (w, c) => (w ? `వార్డు ${w} గుర్తించబడింది (${c || 'KMC'})` : 'కాకినాడ మున్సిపల్ పరిధిలో ఉంది'),
      gpsOutside: 'మీ లొకేషన్ కాకినాడ పరిధి వెలుపల ఉంది — దయచేసి వార్డు 1–66 ఎంచుకోండి.',
      gpsDenied: 'GPS అనుమతి నిరాకరించబడింది — వార్డు 1–66 లేదా ల్యాండ్‌మార్క్ నమోదు చేయండి.',
      landmarkPh: 'కాకినాడలోని ల్యాండ్‌మార్క్ / వీధి *',
      namePh: 'మీ పేరు (ఐచ్ఛికం)',
      mobilePh: '10 అంకెల మొబైల్ నంబర్ (ఐచ్ఛికం)',
      descPh: 'మీ ఫిర్యాదును క్లుప్తంగా వ్రాయండి...',
      submitGrievanceBtn: 'ఫిర్యాదు సమర్పించండి & టికెట్ పొందండి',
      submitting: 'ఫిర్యాదు నమోదు అవుతోంది...',
      needDescErr: 'దయచేసి సమస్య వివరాలను వ్రాయండి లేదా వర్గం & ప్రాంతాన్ని నమోదు చేయండి.',
      needMobileErr: 'దయచేసి సరైన 10 అంకెల మొబైల్ నంబర్ నమోదు చేయండి (లేదా ఖాళీగా ఉంచండి).',
      ticketSuccessTitle: 'మీ ఫిర్యాదు విజయవంతంగా నమోదైంది!',
      ticketLabel: 'ఫిర్యాదు టికెట్ ఐడి:',
      wardInfoLabel: 'వార్డు & కార్పొరేటర్:',
      slaInfoLabel: 'విభాగం & గడువు:',
      statusNowBtn: '🔍 ఈ టికెట్ స్థితిని చూడండి',
      backMenuBtn: '🏠 ప్రధాన మెనూకు వెళ్ళండి',
      statusPrompt: 'స్థితిని తనిఖీ చేయడానికి మీ ఫిర్యాదు ఐడి (ఉదా. SCC-KKD-2026-1234) లేదా 10 అంకెల మొబైల్ నంబర్‌ను క్రింద టైప్ చేయండి:',
      recentTicketsLabel: 'ఈ ఫోన్/బ్రౌజర్‌లో నమోదైన ఇటీవలి ఫిర్యాదులు:',
      statusNotFound: 'ఆ ఫిర్యాదు ఐడి లేదా మొబైల్ నంబర్‌తో వివరాలు కనుగొనబడలేదు.',
      stageLabel: 'ప్రస్తుత స్థితి:',
      feedbackPrompt: 'మీ అభిప్రాయం మాకు ఎంతో విలువైనది! దయచేసి 1–5 నక్షత్రాల రేటింగ్ ఇచ్చి మీ సూచనలను వ్రాయండి:',
      feedbackPh: 'మీ అభిప్రాయాన్ని టైప్ చేయండి లేదా మైక్ ద్వారా చెప్పండి...',
      feedbackSubmitBtn: 'అభిప్రాయాన్ని పంపండి',
      feedbackThanks: 'ధన్యవాదాలు! కాకినాడ మున్సిపల్ పాలన కోసం మీ అభిప్రాయం నమోదు చేయబడింది.',
      feedbackPickStar: 'దయచేసి ముందుగా 1 నుండి 5 నక్షత్రాలను ఎంచుకోండి.',
      inputPh: 'మీ సందేశాన్ని టైప్ చేయండి... / Type your message...',
      micHint: 'తెలుగు లేదా ఇంగ్లీష్‌లో స్పష్టంగా మాట్లాడటానికి మైక్ నొక్కండి',
      micListening: 'Listening in English (en-IN)...',
      micListeningTe: 'తెలుగులో వింటోంది (te-IN)...',
      micStopDone: 'ఆపండి / Done',
      voiceLabel: 'వాయిస్:',
      micUnsupported: 'ఈ బ్రౌజర్‌లో వాయిస్ ఇన్‌పుట్ సపోర్ట్ లేదు. దయచేసి టైప్ చేయండి లేదా ఫోటో అప్‌లోడ్ చేయండి.',
      micDenied: 'మైక్రోఫోన్ అనుమతి నిరాకరించబడింది. దయచేసి బ్రౌజర్ సెట్టింగ్స్‌లో మైక్ అనుమతి ఇవ్వండి లేదా క్రింద టైప్ చేయండి.',
      micNoSpeech: 'వాయిస్ స్పష్టంగా వినిపించలేదు. మైక్ నొక్కి స్పష్టంగా మాట్లాడండి లేదా క్రింద టైప్ చేయండి.',
      micNoHardware: 'పరికరంలో మైక్రోఫోన్ కనుగొనబడలేదు. దయచేసి టైప్ చేయండి లేదా ఫోటో అప్‌లోడ్ చేయండి.',
      micErr: 'వాయిస్ రికార్డింగ్ మధ్యలో ఆగిపోయింది. టెక్స్ట్ చూసి మళ్ళీ మైక్ నొక్కండి లేదా పంపండి.',
      autoDetectedSummary: (catLabel, wardNum) =>
        `✨ స్వయంచాలకంగా గుర్తించబడింది: ${catLabel}${wardNum ? ' • వార్డు ' + wardNum : ''}`,
      fileUploaded: (name) => `జతచేసిన ఫైల్: ${name}`,
      invalidFileType: 'JPEG, PNG లేదా PDF ఫైల్స్ (4 MB లోపు) మాత్రమే అనుమతించబడతాయి.',
      stageNames: {
        'Submitted': 'నమోదు చేయబడింది (Submitted)',
        'Assigned to Ward Sachivalayam': 'వార్డు సచివాలయానికి కేటాయించబడింది',
        'In Progress': 'పురోగతిలో ఉంది (In Progress)',
        'Resolved': 'పరిష్కరించబడింది (Resolved)'
      }
    }
  };

  function esc(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function nowTimeLabel() {
    try {
      return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch (_) {
      return '';
    }
  }

  function loadLocalTickets() {
    try {
      const raw = localStorage.getItem(LOCAL_TICKETS_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_) {
      return [];
    }
  }

  function saveLocalTicket(t) {
    try {
      const list = loadLocalTickets().filter((x) => x.ticketId !== t.ticketId);
      list.unshift(t);
      localStorage.setItem(LOCAL_TICKETS_KEY, JSON.stringify(list.slice(0, 15)));
    } catch (_) {}
  }

  const state = {
    isOpen: false,
    lang: null, // 'en' | 'te' | null (welcome screen)
    voiceLang: 'en', // 'en' | 'te' (independent toggle above mic)
    mode: 'welcome', // 'welcome' | 'menu' | 'register' | 'status' | 'feedback'
    form: {
      category: 'Garbage',
      wardNumber: '',
      landmark: '',
      citizenName: '',
      mobile: '',
      description: '',
      lat: null,
      lng: null,
      gpsAccuracy: null,
      gpsStatusNote: '',
      imageDataUrl: null,
      attachmentName: ''
    },
    feedbackRating: 0,
    feedbackComment: '',
    lastTicketId: '',
    isListening: false,
    recognition: null,
    mediaStream: null,
    voiceBaseText: '',
    autoDetectedBadge: ''
  };

  let rootEl, launcherBtn, winEl, bodyEl, textInputEl, micBtn, fileInputEl, helperEl, langToggleBtn, noLoginTagEl, recBarEl, recTextEl, voiceToggleBtns;

  function autoDetectCivicFromText(rawText) {
    const txt = String(rawText || '').trim();
    if (!txt) return { category: null, wardNumber: null };
    const lower = txt.toLowerCase();

    // Ordered keyword matching supporting mixed Telugu + English + Tanglish civic terms
    const keywordRules = [
      { id: 'Drainage', patterns: ['డ్రైనేజీ', 'డ్రెయినేజీ', 'కాలువ', 'మురుగు', 'మ్యాన్ హోల్', 'drainage', 'drain', 'sewage', 'gutter', 'manhole', 'waterlog'] },
      { id: 'Water Leakage', patterns: ['నీటి లీక', 'పైప్ లీక్', 'పైపు లీక్', 'నీరు', 'నీళ్లు', 'నీటి', 'తాగునీరు', 'పైప్', 'పైపు', 'లీక్', 'లీకేజీ', 'water leak', 'water pipe', 'pipeline', 'water', 'pipe', 'leakage', 'leak'] },
      { id: 'Street Lights', patterns: ['వీధి దీప', 'దీపాలు', 'దీపం', 'లైట్', 'లైట్లు', 'బల్బు', 'చీకటి', 'street light', 'streetlight', 'lamp', 'light'] },
      { id: 'Power/Electric Pole', patterns: ['కరెంట్', 'విద్యుత్', 'స్తంభం', 'తీగ', 'షాక్', 'ట్రాన్స్ఫార్మర్', 'electric pole', 'transformer', 'spark', 'wire', 'power'] },
      { id: 'Potholes', patterns: ['గుంత', 'గుంతలు', 'రోడ్డు', 'రహదారి', 'తారు', 'pothole', 'potholes', 'broken road', 'road damage', 'crater', 'road'] },
      { id: 'Unhygienic Food Stall', patterns: ['ఆహారం', 'హోటల్', 'టిఫిన్', 'ఫుడ్', 'అపరిశుభ్ర', 'కుళ్ళిన', 'పాచి', 'food stall', 'unhygienic', 'food', 'hotel', 'eatery'] },
      { id: 'Traffic', patterns: ['ట్రాఫిక్', 'సిగ్నల్', 'జామ్', 'traffic', 'signal', 'jam'] },
      { id: 'Illegal Dumping', patterns: ['అక్రమ చెత్త', 'డంప్', 'చెత్త పడ', 'illegal dump', 'dumping'] },
      { id: 'Garbage', patterns: ['చెత్త', 'కుప్ప', 'దుర్వాసన', 'పారిశుద్ధ్యం', 'garbage', 'waste', 'trash', 'rubbish', 'dustbin', 'bin', 'litter'] }
    ];

    let detectedCategory = null;
    for (const rule of keywordRules) {
      if (rule.patterns.some((kw) => lower.includes(kw))) {
        detectedCategory = rule.id;
        break;
      }
    }

    // Ward 1-66 detection in English ("ward 15", "w15", "division 15") and Telugu ("15వ వార్డు", "వార్డు 15")
    let detectedWard = null;
    const wardPatterns = [
      /(?:ward|ward\s*no\.?|ward\s*number|division|వార్డు|వార్డ్)\s*[:#-]?\s*(\d{1,2})\b/i,
      /\b(\d{1,2})\s*(?:వ|th|st|nd|rd)?\s*(?:వార్డు|వార్డ్|ward)/i,
      /\bw(\d{1,2})\b/i
    ];
    for (const rgx of wardPatterns) {
      const m = txt.match(rgx);
      if (m && m[1]) {
        const n = parseInt(m[1], 10);
        if (n >= 1 && n <= 66) {
          detectedWard = n;
          break;
        }
      }
    }

    return { category: detectedCategory, wardNumber: detectedWard };
  }

  function applyAutoDetectedToForm(text) {
    const det = autoDetectCivicFromText(text);
    const L = t();
    if (det.category) {
      state.form.category = det.category;
      const chipGrid = bodyEl && bodyEl.querySelector('#sccBotCatChips');
      if (chipGrid) {
        chipGrid.querySelectorAll('[data-scc-cat]').forEach((c) => {
          c.classList.toggle('selected', c.getAttribute('data-scc-cat') === det.category);
        });
      }
    }
    if (det.wardNumber) {
      state.form.wardNumber = String(det.wardNumber);
      const wardSel = bodyEl && bodyEl.querySelector('#sccBotWardSel');
      if (wardSel) wardSel.value = state.form.wardNumber;
    }
    if (det.category || det.wardNumber) {
      const catMeta = CATEGORIES.find((c) => c.id === (det.category || state.form.category));
      const catLabel = catMeta ? (state.lang === 'te' ? catMeta.te : catMeta.en) : (det.category || state.form.category);
      state.autoDetectedBadge = L.autoDetectedSummary(catLabel, det.wardNumber);
      const pill = bodyEl && bodyEl.querySelector('#sccBotAutoDetectPill');
      if (pill) {
        pill.textContent = state.autoDetectedBadge;
        pill.classList.add('show');
      }
    }
    return det;
  }

  window.__sccAutoDetectVoiceCivic = autoDetectCivicFromText;

  function t() {
    return I18N[state.lang || 'en'];
  }

  function buildWardOptionsHtml() {
    const L = t();
    let opts = `<option value="">${esc(L.wardAny)}</option>`;
    for (let w = 1; w <= 66; w++) {
      const sel = String(state.form.wardNumber) === String(w) ? 'selected' : '';
      const label = state.lang === 'te' ? `వార్డు ${w} — కాకినాడ` : `Ward ${w} — Kakinada`;
      opts += `<option value="${w}" ${sel}>${esc(label)}</option>`;
    }
    return opts;
  }

  function scrollToBottom() {
    if (!bodyEl) return;
    requestAnimationFrame(() => {
      bodyEl.scrollTop = bodyEl.scrollHeight;
    });
  }

  function appendBotHtml(html) {
    const row = document.createElement('div');
    row.className = 'scc-bot-msg-row bot';
    row.innerHTML = `<div class="scc-bot-bubble">${html}</div><div class="scc-bot-time">${esc(nowTimeLabel())}</div>`;
    bodyEl.appendChild(row);
    scrollToBottom();
    return row;
  }

  function appendUserText(text) {
    const row = document.createElement('div');
    row.className = 'scc-bot-msg-row user';
    row.innerHTML = `<div class="scc-bot-bubble">${esc(text)}</div><div class="scc-bot-time">${esc(nowTimeLabel())}</div>`;
    bodyEl.appendChild(row);
    scrollToBottom();
  }

  function appendRawNode(node) {
    bodyEl.appendChild(node);
    scrollToBottom();
  }

  function updateChromeLabels() {
    const L = t();
    if (langToggleBtn) {
      langToggleBtn.textContent = state.lang ? L.changeLang : 'తెలుగు / English';
    }
    if (noLoginTagEl) {
      noLoginTagEl.textContent = L.noLoginTag;
    }
    if (textInputEl) {
      textInputEl.placeholder = L.inputPh;
    }
    if (helperEl) {
      helperEl.textContent = L.micHint;
    }
    if (rootEl) {
      const vp = rootEl.querySelector('#sccBotVoicePrefix');
      if (vp) vp.textContent = L.voiceLabel;
      const stopBtn = rootEl.querySelector('#sccBotRecStopBtn');
      if (stopBtn) stopBtn.textContent = L.micStopDone;
      if (voiceToggleBtns) {
        voiceToggleBtns.forEach((b) => {
          b.classList.toggle('active', b.getAttribute('data-scc-vlang') === state.voiceLang);
        });
      }
      if (recTextEl && state.isListening) {
        recTextEl.textContent = state.voiceLang === 'te' ? L.micListeningTe : L.micListening;
      }
    }
  }

  function showWelcomeScreen() {
    state.mode = 'welcome';
    state.lang = null;
    bodyEl.innerHTML = '';
    updateChromeLabels();

    const wrap = document.createElement('div');
    wrap.className = 'scc-bot-welcome-box';
    wrap.innerHTML = `
      <div class="scc-bot-namaste">~ నమస్కారం! ~</div>
      <div class="scc-bot-welcome-te">స్మార్ట్ సివిక్ కనెక్ట్ ఫిర్యాదుల పరిష్కార వ్యవస్థకు స్వాగతం.</div>
      <div class="scc-bot-welcome-en">Welcome to Smart Civic Connect</div>
      <div class="scc-bot-welcome-prompt">
        ఫిర్యాదు నమోదు చేయడానికి లేదా స్థితిని తనిఖీ చేయడానికి భాషను ఎంచుకోండి.<br>
        Select language to file a grievance, check status, or submit feedback:
      </div>
      <div class="scc-bot-lang-stack">
        <button type="button" class="scc-bot-full-btn" data-scc-lang="te">🇮🇳 తెలుగు</button>
        <button type="button" class="scc-bot-full-btn primary" data-scc-lang="en">🌐 English</button>
      </div>
    `;
    wrap.querySelectorAll('[data-scc-lang]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const chosen = btn.getAttribute('data-scc-lang');
        selectLanguage(chosen);
      });
    });
    appendRawNode(wrap);
  }

  function selectLanguage(lang) {
    state.lang = lang === 'te' ? 'te' : 'en';
    state.voiceLang = state.lang;
    updateChromeLabels();
    bodyEl.innerHTML = '';
    appendUserText(state.lang === 'te' ? 'తెలుగు ఎంచుకోబడింది' : 'English Selected');
    showServiceMenu();
  }

  function showServiceMenu() {
    state.mode = 'menu';
    const L = t();
    const row = appendBotHtml(`
      <div>${esc(L.menuPrompt)}</div>
      <div class="scc-bot-menu-stack">
        <button type="button" class="scc-bot-action-btn" data-scc-service="register">
          <span>📝 ${esc(L.btnRegister)}</span><span>→</span>
        </button>
        <button type="button" class="scc-bot-action-btn" data-scc-service="status">
          <span>🔍 ${esc(L.btnStatus)}</span><span>→</span>
        </button>
        <button type="button" class="scc-bot-action-btn" data-scc-service="feedback">
          <span>⭐ ${esc(L.btnFeedback)}</span><span>→</span>
        </button>
      </div>
    `);
    row.querySelector('[data-scc-service="register"]').addEventListener('click', () => {
      appendUserText(L.btnRegister);
      showRegisterFlow();
    });
    row.querySelector('[data-scc-service="status"]').addEventListener('click', () => {
      appendUserText(L.btnStatus);
      showStatusFlow();
    });
    row.querySelector('[data-scc-service="feedback"]').addEventListener('click', () => {
      appendUserText(L.btnFeedback);
      showFeedbackFlow();
    });
  }

  function showRegisterFlow() {
    state.mode = 'register';
    const L = t();
    const instrHtml = L.regInstructionsBody.split('\n').map((line) => esc(line)).join('<br>');
    appendBotHtml(`<strong>${esc(L.regInstructionsTitle)}</strong><br><div style="margin-top:4px; color:#334155; font-size:0.77rem;">${instrHtml}</div>`);

    const card = document.createElement('div');
    card.className = 'scc-bot-form-card';
    card.innerHTML = `
      <div>
        <span class="scc-bot-section-label">${esc(L.selectCatLabel)}</span>
        <div class="scc-bot-chip-grid" id="sccBotCatChips">
          ${CATEGORIES.map((c) => {
            const label = state.lang === 'te' ? c.te : c.en;
            const cls = state.form.category === c.id ? 'scc-bot-chip selected' : 'scc-bot-chip';
            return `<button type="button" class="${cls}" data-scc-cat="${esc(c.id)}">${c.icon} ${esc(label)}</button>`;
          }).join('')}
        </div>
      </div>

      <div>
        <span class="scc-bot-section-label">${esc(L.wardLabel)}</span>
        <div class="scc-bot-gps-row">
          <select class="scc-bot-select" id="sccBotWardSel" style="flex:1;">${buildWardOptionsHtml()}</select>
          <button type="button" class="scc-bot-gps-btn" id="sccBotGpsBtn">${esc(L.gpsBtn)}</button>
        </div>
        <div id="sccBotGpsNote" style="font-size:0.68rem; color:#0369a1; margin-top:3px; display:${state.form.gpsStatusNote ? 'block' : 'none'};">${esc(state.form.gpsStatusNote)}</div>
      </div>

      <div>
        <input type="text" class="scc-bot-input" id="sccBotLandmark" placeholder="${esc(L.landmarkPh)}" value="${esc(state.form.landmark)}">
      </div>

      <div class="scc-bot-field-row">
        <input type="text" class="scc-bot-input" id="sccBotName" placeholder="${esc(L.namePh)}" value="${esc(state.form.citizenName)}">
        <input type="tel" class="scc-bot-input" id="sccBotMobile" maxlength="10" placeholder="${esc(L.mobilePh)}" value="${esc(state.form.mobile)}">
      </div>

      <div>
        <input type="text" class="scc-bot-input" id="sccBotDesc" placeholder="${esc(L.descPh)}" value="${esc(state.form.description)}">
      </div>

      <div class="scc-bot-autodetect-pill${state.autoDetectedBadge ? ' show' : ''}" id="sccBotAutoDetectPill">${esc(state.autoDetectedBadge)}</div>

      <div id="sccBotAttachBox"></div>

      <button type="button" class="scc-bot-full-btn primary" id="sccBotSubmitGrievance">${esc(L.submitGrievanceBtn)}</button>
    `;

    card.querySelectorAll('[data-scc-cat]').forEach((chip) => {
      chip.addEventListener('click', () => {
        state.form.category = chip.getAttribute('data-scc-cat');
        card.querySelectorAll('[data-scc-cat]').forEach((c) => c.classList.toggle('selected', c === chip));
      });
    });

    const wardSel = card.querySelector('#sccBotWardSel');
    wardSel.addEventListener('change', () => {
      state.form.wardNumber = wardSel.value;
    });

    const landmarkIn = card.querySelector('#sccBotLandmark');
    landmarkIn.addEventListener('input', () => { state.form.landmark = landmarkIn.value; });
    const nameIn = card.querySelector('#sccBotName');
    nameIn.addEventListener('input', () => { state.form.citizenName = nameIn.value; });
    const mobileIn = card.querySelector('#sccBotMobile');
    mobileIn.addEventListener('input', () => { state.form.mobile = mobileIn.value; });
    const descIn = card.querySelector('#sccBotDesc');
    descIn.addEventListener('input', () => {
      state.form.description = descIn.value;
      applyAutoDetectedToForm(descIn.value);
    });

    const gpsBtn = card.querySelector('#sccBotGpsBtn');
    const gpsNote = card.querySelector('#sccBotGpsNote');
    gpsBtn.addEventListener('click', () => {
      if (!navigator.geolocation) {
        state.form.gpsStatusNote = L.gpsDenied;
        gpsNote.textContent = state.form.gpsStatusNote;
        gpsNote.style.display = 'block';
        return;
      }
      gpsBtn.disabled = true;
      gpsBtn.textContent = L.gpsFetching;
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          state.form.lat = pos.coords.latitude;
          state.form.lng = pos.coords.longitude;
          state.form.gpsAccuracy = pos.coords.accuracy;
          try {
            const resp = await fetch('/api/kakinada/identify-ward', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                lat: state.form.lat,
                lng: state.form.lng,
                accuracy: state.form.gpsAccuracy
              })
            });
            const data = await resp.json();
            if (data.inKakinadaLimits) {
              if (data.wardNumber) {
                state.form.wardNumber = String(data.wardNumber);
                wardSel.value = state.form.wardNumber;
              }
              state.form.gpsStatusNote = L.gpsSuccess(data.wardNumber, data.corporatorName);
            } else {
              state.form.gpsStatusNote = L.gpsOutside;
            }
          } catch (_) {
            state.form.gpsStatusNote = `GPS: ${state.form.lat.toFixed(4)}, ${state.form.lng.toFixed(4)}`;
          }
          gpsNote.textContent = state.form.gpsStatusNote;
          gpsNote.style.display = 'block';
          gpsBtn.disabled = false;
          gpsBtn.textContent = L.gpsBtn;
        },
        () => {
          state.form.gpsStatusNote = L.gpsDenied;
          gpsNote.textContent = state.form.gpsStatusNote;
          gpsNote.style.display = 'block';
          gpsBtn.disabled = false;
          gpsBtn.textContent = L.gpsBtn;
        },
        { enableHighAccuracy: true, timeout: 8000 }
      );
    });

    card.querySelector('#sccBotSubmitGrievance').addEventListener('click', () => submitChatbotGrievance());
    appendRawNode(card);
    renderAttachmentPreview();
  }

  function renderAttachmentPreview() {
    const box = bodyEl.querySelector('#sccBotAttachBox');
    if (!box) return;
    if (!state.form.attachmentName) {
      box.innerHTML = '';
      return;
    }
    const thumb = state.form.imageDataUrl
      ? `<img src="${esc(state.form.imageDataUrl)}" alt="Attachment preview">`
      : `<span style="font-size:1.25rem;">📄</span>`;
    box.innerHTML = `
      <div class="scc-bot-attach-preview">
        <div style="display:flex;align-items:center;gap:8px;min-width:0;">
          ${thumb}
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(state.form.attachmentName)}</span>
        </div>
        <button type="button" id="sccBotClearAttach" style="border:none;background:none;color:#dc2626;font-weight:800;cursor:pointer;">✕</button>
      </div>
    `;
    box.querySelector('#sccBotClearAttach').addEventListener('click', () => {
      state.form.imageDataUrl = null;
      state.form.attachmentName = '';
      renderAttachmentPreview();
    });
  }

  async function submitChatbotGrievance(inlineTextOverride) {
    const L = t();
    if (inlineTextOverride && !state.form.description) {
      state.form.description = inlineTextOverride;
      const descIn = bodyEl.querySelector('#sccBotDesc');
      if (descIn) descIn.value = inlineTextOverride;
    }
    if (state.form.description) {
      applyAutoDetectedToForm(state.form.description);
    }
    const desc = (state.form.description || '').trim();
    const landmark = (state.form.landmark || '').trim();
    const mobileClean = (state.form.mobile || '').replace(/\D/g, '');

    if (!desc && !landmark) {
      appendBotHtml(`<span style="color:#b91c1c;">${esc(L.needDescErr)}</span>`);
      return;
    }
    if (mobileClean && mobileClean.length !== 10) {
      appendBotHtml(`<span style="color:#b91c1c;">${esc(L.needMobileErr)}</span>`);
      return;
    }

    const submitBtn = bodyEl.querySelector('#sccBotSubmitGrievance');
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = L.submitting;
    }

    const payload = {
      category: state.form.category || 'Garbage',
      wardNumber: state.form.wardNumber ? Number(state.form.wardNumber) : null,
      landmark: landmark || 'Kakinada Municipal Area',
      citizenName: (state.form.citizenName || '').trim() || 'Citizen',
      mobile: mobileClean,
      description: desc || `${state.form.category} reported near ${landmark}`,
      lat: state.form.lat,
      lng: state.form.lng,
      gpsAccuracy: state.form.gpsAccuracy,
      imageDataUrl: state.form.imageDataUrl,
      attachmentName: state.form.attachmentName,
      language: state.lang || 'en'
    };

    let result = null;
    try {
      const resp = await fetch('/api/chatbot/grievance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await resp.json();
      if (resp.ok && data && data.success) {
        result = data;
      }
    } catch (_) {
      result = null;
    }

    if (!result) {
      // Offline / static fallback ticket generation
      const rand4 = Math.floor(1000 + Math.random() * 9000);
      result = {
        success: true,
        offlineFallback: true,
        ticketId: `SCC-KKD-2026-${rand4}`,
        ward: payload.wardNumber ? `Ward ${payload.wardNumber}` : 'Kakinada Municipal Limits',
        wardNumber: payload.wardNumber,
        corporatorName: payload.wardNumber ? `Ward ${payload.wardNumber} Corporator` : 'Kakinada Municipal Corporation',
        deptName: payload.category,
        categoryName: payload.category,
        statusStage: 'Submitted',
        slaHoursLeft: 48
      };
    }

    state.lastTicketId = result.ticketId;
    saveLocalTicket({
      ticketId: result.ticketId,
      mobile: mobileClean,
      categoryName: result.categoryName || payload.category,
      deptName: result.deptName || 'KMC Civic Department',
      ward: result.ward || 'Kakinada',
      wardNumber: result.wardNumber,
      corporatorName: result.corporatorName,
      status: 'pending',
      statusStage: result.statusStage || 'Submitted',
      slaHoursLeft: result.slaHoursLeft || 48,
      createdAt: Date.now()
    });

    const wardDisplay = result.corporatorName
      ? `${result.ward || 'Kakinada'} (${result.corporatorName})`
      : (result.ward || 'Kakinada Municipal Limits');

    const confRow = appendBotHtml(`
      <div class="scc-bot-ticket-card">
        <div style="font-weight:800;color:#166534;">✅ ${esc(L.ticketSuccessTitle)}</div>
        <div style="margin-top:5px;font-size:0.74rem;color:#334155;">${esc(L.ticketLabel)}</div>
        <div class="scc-bot-ticket-id">${esc(result.ticketId)}</div>
        <div style="margin-top:4px;"><strong>${esc(L.wardInfoLabel)}</strong> ${esc(wardDisplay)}</div>
        <div><strong>${esc(L.slaInfoLabel)}</strong> ${esc(result.deptName || result.categoryName)} • 48h SLA</div>
        <div class="scc-bot-menu-stack" style="margin-top:8px;">
          <button type="button" class="scc-bot-action-btn" data-scc-check-this="${esc(result.ticketId)}">${esc(L.statusNowBtn)}</button>
          <button type="button" class="scc-bot-action-btn" data-scc-back-menu="1">${esc(L.backMenuBtn)}</button>
        </div>
      </div>
    `);

    confRow.querySelector('[data-scc-check-this]').addEventListener('click', () => {
      showStatusFlow(result.ticketId);
    });
    confRow.querySelector('[data-scc-back-menu]').addEventListener('click', () => showServiceMenu());

    // Reset transient complaint inputs cleanly for next report
    state.form.description = '';
    state.form.landmark = '';
    state.form.imageDataUrl = null;
    state.form.attachmentName = '';
    state.mode = 'menu';
  }

  function showStatusFlow(autoQuery) {
    state.mode = 'status';
    const L = t();
    const recent = loadLocalTickets();
    let chipsHtml = '';
    if (recent.length > 0 && !autoQuery) {
      chipsHtml = `<div style="margin-top:7px;"><div style="font-size:0.7rem;color:#475569;margin-bottom:4px;">${esc(L.recentTicketsLabel)}</div><div class="scc-bot-chip-grid">${recent
        .slice(0, 4)
        .map((r) => `<button type="button" class="scc-bot-chip" data-scc-quick-id="${esc(r.ticketId)}">${esc(r.ticketId)}</button>`)
        .join('')}</div></div>`;
    }

    const row = appendBotHtml(`<div>${esc(L.statusPrompt)}</div>${chipsHtml}`);
    row.querySelectorAll('[data-scc-quick-id]').forEach((b) => {
      b.addEventListener('click', () => {
        const q = b.getAttribute('data-scc-quick-id');
        appendUserText(q);
        lookupStatus(q);
      });
    });

    if (autoQuery) {
      appendUserText(autoQuery);
      lookupStatus(autoQuery);
    }
  }

  async function lookupStatus(queryStr) {
    const L = t();
    const q = String(queryStr || '').trim();
    if (!q) return;

    let tickets = [];
    try {
      const resp = await fetch(`/api/chatbot/status?query=${encodeURIComponent(q)}`);
      if (resp.ok) {
        const data = await resp.json();
        if (data && data.success && Array.isArray(data.tickets)) {
          tickets = data.tickets;
        }
      }
    } catch (_) {
      tickets = [];
    }

    if (tickets.length === 0) {
      const qDigits = q.replace(/\D/g, '');
      const localList = loadLocalTickets();
      tickets = localList.filter((item) => {
        if (item.ticketId && item.ticketId.toUpperCase() === q.toUpperCase()) return true;
        if (qDigits.length === 10 && item.mobile === qDigits) return true;
        return false;
      });
    }

    if (tickets.length === 0) {
      const nfRow = appendBotHtml(`
        <div style="color:#b91c1c;">${esc(L.statusNotFound)}</div>
        <div class="scc-bot-menu-stack"><button type="button" class="scc-bot-action-btn" data-scc-back-menu="1">${esc(L.backMenuBtn)}</button></div>
      `);
      nfRow.querySelector('[data-scc-back-menu]').addEventListener('click', () => showServiceMenu());
      return;
    }

    const tk = tickets[0];
    const stageRaw = tk.statusStage || 'Submitted';
    const stageLocalized = (L.stageNames && L.stageNames[stageRaw]) || stageRaw;
    const pillCls = stageRaw === 'Resolved' ? 'resolved' : (stageRaw === 'In Progress' ? 'in_progress' : '');

    const resRow = appendBotHtml(`
      <div class="scc-bot-status-card">
        <div class="scc-bot-stage-pill ${pillCls}">${esc(stageLocalized)}</div>
        <div><strong>${esc(L.ticketLabel)}</strong> <code>${esc(tk.ticketId || tk.issueId)}</code></div>
        <div><strong>${esc(tk.categoryName || 'Civic Grievance')}</strong> • ${esc(tk.deptName || 'KMC')}</div>
        <div><strong>${esc(L.wardInfoLabel)}</strong> ${esc(tk.ward || 'Kakinada')}${tk.corporatorName ? ' (' + esc(tk.corporatorName) + ')' : ''}</div>
        <div style="margin-top:3px;color:#475569;font-size:0.72rem;">SLA Remaining: ${esc(tk.slaHoursLeft !== undefined && tk.slaHoursLeft !== null ? tk.slaHoursLeft : 48)}h</div>
        <div class="scc-bot-menu-stack" style="margin-top:8px;">
          <button type="button" class="scc-bot-action-btn" data-scc-back-menu="1">${esc(L.backMenuBtn)}</button>
        </div>
      </div>
    `);
    resRow.querySelector('[data-scc-back-menu]').addEventListener('click', () => showServiceMenu());
  }

  function showFeedbackFlow() {
    state.mode = 'feedback';
    state.feedbackRating = 0;
    state.feedbackComment = '';
    const L = t();

    appendBotHtml(`<div>${esc(L.feedbackPrompt)}</div>`);
    const card = document.createElement('div');
    card.className = 'scc-bot-form-card';
    card.innerHTML = `
      <div class="scc-bot-stars" id="sccBotStars">
        ${[1, 2, 3, 4, 5].map((n) => `<button type="button" class="scc-bot-star-btn" data-scc-star="${n}" aria-label="${n} stars">★</button>`).join('')}
      </div>
      <input type="text" class="scc-bot-input" id="sccBotFbComment" placeholder="${esc(L.feedbackPh)}">
      <button type="button" class="scc-bot-full-btn primary" id="sccBotFbSubmit">${esc(L.feedbackSubmitBtn)}</button>
    `;
    const stars = card.querySelectorAll('[data-scc-star]');
    stars.forEach((btn) => {
      btn.addEventListener('click', () => {
        state.feedbackRating = Number(btn.getAttribute('data-scc-star'));
        stars.forEach((s) => s.classList.toggle('active', Number(s.getAttribute('data-scc-star')) <= state.feedbackRating));
      });
    });
    const fbInput = card.querySelector('#sccBotFbComment');
    fbInput.addEventListener('input', () => { state.feedbackComment = fbInput.value; });
    card.querySelector('#sccBotFbSubmit').addEventListener('click', () => submitFeedback());
    appendRawNode(card);
  }

  async function submitFeedback(inlineComment) {
    const L = t();
    if (!state.feedbackRating || state.feedbackRating < 1) {
      appendBotHtml(`<span style="color:#b91c1c;">${esc(L.feedbackPickStar)}</span>`);
      return;
    }
    const comment = (inlineComment || state.feedbackComment || '').trim();
    try {
      await fetch('/api/chatbot/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          rating: state.feedbackRating,
          comment,
          ticketId: state.lastTicketId || null,
          language: state.lang || 'en'
        })
      });
    } catch (_) {}

    const starsStr = '★'.repeat(state.feedbackRating) + '☆'.repeat(5 - state.feedbackRating);
    const thanksRow = appendBotHtml(`
      <div class="scc-bot-ticket-card">
        <div style="font-size:1rem;color:#d97706;">${starsStr}</div>
        <div style="margin-top:3px;font-weight:700;">${esc(L.feedbackThanks)}</div>
        <div class="scc-bot-menu-stack" style="margin-top:8px;">
          <button type="button" class="scc-bot-action-btn" data-scc-back-menu="1">${esc(L.backMenuBtn)}</button>
        </div>
      </div>
    `);
    thanksRow.querySelector('[data-scc-back-menu]').addEventListener('click', () => showServiceMenu());
    state.mode = 'menu';
  }

  function handleBottomSend() {
    if (state.isListening) {
      stopVoiceInput();
    }
    const raw = (textInputEl.value || '').trim();
    if (!raw) return;
    textInputEl.value = '';
    appendUserText(raw);

    if (!state.lang || state.mode === 'welcome') {
      const lower = raw.toLowerCase();
      selectLanguage(lower.includes('te') || /[\u0C00-\u0C7F]/.test(raw) ? 'te' : 'en');
      return;
    }
    if (state.mode === 'status') {
      lookupStatus(raw);
      return;
    }
    if (state.mode === 'register') {
      applyAutoDetectedToForm(raw);
      submitChatbotGrievance(raw);
      return;
    }
    if (state.mode === 'feedback') {
      if (state.feedbackRating >= 1) {
        submitFeedback(raw);
      } else {
        state.feedbackComment = raw;
        const fbInput = bodyEl.querySelector('#sccBotFbComment');
        if (fbInput) fbInput.value = raw;
        appendBotHtml(`<span>${esc(t().feedbackPickStar)}</span>`);
      }
      return;
    }

    // Menu mode quick keyword routing + smart civic pre-fill
    const l = raw.toLowerCase();
    if (l.includes('status') || l.includes('scc-kkd') || l.includes('iss-2026') || /^\d{10}$/.test(raw.replace(/\D/g, ''))) {
      state.mode = 'status';
      lookupStatus(raw);
    } else if (l.includes('feedback') || l.includes('rate')) {
      showFeedbackFlow();
    } else {
      state.form.description = raw;
      applyAutoDetectedToForm(raw);
      showRegisterFlow();
    }
  }

  function releaseMediaStream() {
    if (state.mediaStream) {
      try {
        state.mediaStream.getTracks().forEach((tr) => tr.stop());
      } catch (_) {}
      state.mediaStream = null;
    }
  }

  function stopVoiceInput() {
    if (state.recognition) {
      try { state.recognition.stop(); } catch (_) {}
    }
    state.isListening = false;
    if (micBtn) micBtn.classList.remove('listening');
    if (recBarEl) recBarEl.classList.remove('active');
    if (helperEl) helperEl.textContent = t().micHint;
    releaseMediaStream();
  }

  async function toggleVoiceInput() {
    const L = t();
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      appendBotHtml(`<span style="color:#b45309;">${esc(L.micUnsupported)}</span>`);
      return;
    }
    if (state.isListening) {
      stopVoiceInput();
      return;
    }

    // Apply clean browser DSP audio constraints before speech recognition when available
    if (navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === 'function') {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
            channelCount: 1
          }
        });
        state.mediaStream = stream;
      } catch (err) {
        const errName = (err && err.name) || '';
        if (errName === 'NotAllowedError' || errName === 'PermissionDeniedError' || errName === 'SecurityError') {
          appendBotHtml(`<span style="color:#b91c1c;">${esc(L.micDenied)}</span>`);
          return;
        }
        if (errName === 'NotFoundError' || errName === 'DevicesNotFoundError') {
          appendBotHtml(`<span style="color:#b91c1c;">${esc(L.micNoHardware)}</span>`);
          return;
        }
      }
    }

    const activeVoice = state.voiceLang || state.lang || 'en';
    const rec = new SpeechRec();
    state.recognition = rec;
    rec.lang = activeVoice === 'te' ? 'te-IN' : 'en-IN';
    rec.continuous = true;
    rec.interimResults = true;
    rec.maxAlternatives = 3;

    state.voiceBaseText = (textInputEl.value || '').trim();
    let finalSegments = '';

    rec.onstart = () => {
      state.isListening = true;
      micBtn.classList.add('listening');
      if (recBarEl) recBarEl.classList.add('active');
      if (recTextEl) recTextEl.textContent = activeVoice === 'te' ? L.micListeningTe : L.micListening;
      if (helperEl) helperEl.textContent = activeVoice === 'te' ? L.micListeningTe : L.micListening;
    };

    rec.onresult = (event) => {
      let latestFinal = '';
      let latestInterim = '';
      for (let i = 0; i < event.results.length; i++) {
        const resItem = event.results[i];
        const bestAlt = resItem && resItem[0] ? resItem[0].transcript : '';
        if (resItem.isFinal) {
          latestFinal += (latestFinal ? ' ' : '') + bestAlt.trim();
        } else {
          latestInterim += (latestInterim ? ' ' : '') + bestAlt.trim();
        }
      }
      finalSegments = latestFinal;
      const prefix = state.voiceBaseText ? `${state.voiceBaseText} ` : '';
      const combined = `${prefix}${[finalSegments, latestInterim].filter(Boolean).join(' ')}`.trim();
      textInputEl.value = combined;
      if (state.mode === 'register') {
        const descIn = bodyEl.querySelector('#sccBotDesc');
        if (descIn) {
          descIn.value = combined;
          state.form.description = combined;
        }
        applyAutoDetectedToForm(combined);
      } else if (state.mode === 'feedback') {
        const fbInput = bodyEl.querySelector('#sccBotFbComment');
        if (fbInput) {
          fbInput.value = combined;
          state.feedbackComment = combined;
        }
      }
      textInputEl.focus();
    };

    rec.onerror = (ev) => {
      const code = (ev && ev.error) || '';
      const curL = t();
      if (code === 'not-allowed' || code === 'service-not-allowed') {
        appendBotHtml(`<span style="color:#b91c1c;">${esc(curL.micDenied)}</span>`);
      } else if (code === 'no-speech') {
        appendBotHtml(`<span style="color:#b45309;">${esc(curL.micNoSpeech)}</span>`);
      } else if (code === 'audio-capture') {
        appendBotHtml(`<span style="color:#b91c1c;">${esc(curL.micNoHardware)}</span>`);
      } else if (code !== 'aborted') {
        appendBotHtml(`<span style="color:#b45309;">${esc(curL.micErr)}</span>`);
      }
      stopVoiceInput();
    };

    rec.onend = () => {
      if (state.isListening) {
        state.isListening = false;
        if (micBtn) micBtn.classList.remove('listening');
        if (recBarEl) recBarEl.classList.remove('active');
        if (helperEl) helperEl.textContent = t().micHint;
        releaseMediaStream();
      }
    };

    try {
      rec.start();
    } catch (_) {
      stopVoiceInput();
      appendBotHtml(`<span style="color:#b45309;">${esc(L.micErr)}</span>`);
    }
  }

  function handleFileSelected(file) {
    if (!file) return;
    const L = t();
    const validTypes = ['image/jpeg', 'image/png', 'application/pdf'];
    const lowerName = (file.name || '').toLowerCase();
    const extOk = /\.(jpe?g|png|pdf)$/.test(lowerName);
    if ((!validTypes.includes(file.type) && !extOk) || file.size > 4 * 1024 * 1024) {
      appendBotHtml(`<span style="color:#b91c1c;">${esc(L.invalidFileType)}</span>`);
      return;
    }

    state.form.attachmentName = file.name;
    if (file.type === 'application/pdf' || lowerName.endsWith('.pdf')) {
      state.form.imageDataUrl = null;
      if (state.mode !== 'register') showRegisterFlow();
      else renderAttachmentPreview();
      appendUserText(L.fileUploaded(file.name));
      return;
    }

    const reader = new FileReader();
    reader.onload = () => {
      state.form.imageDataUrl = typeof reader.result === 'string' ? reader.result : null;
      if (state.mode !== 'register') showRegisterFlow();
      else renderAttachmentPreview();
      appendUserText(L.fileUploaded(file.name));
    };
    reader.readAsDataURL(file);
  }

  function openWidget() {
    state.isOpen = true;
    winEl.classList.add('open');
    rootEl.classList.add('scc-bot-open-root');
    launcherBtn.style.display = 'none';
    if (!bodyEl.hasChildNodes()) {
      showWelcomeScreen();
    }
    scrollToBottom();
  }

  function closeWidget(resetToWelcome) {
    state.isOpen = false;
    winEl.classList.remove('open');
    rootEl.classList.remove('scc-bot-open-root');
    launcherBtn.style.display = 'inline-flex';
    if (resetToWelcome) {
      bodyEl.innerHTML = '';
      showWelcomeScreen();
    }
  }

  function initWidget() {
    if (document.getElementById('sccCivicChatbotRoot')) return;

    rootEl = document.createElement('div');
    rootEl.id = 'sccCivicChatbotRoot';
    rootEl.setAttribute('role', 'complementary');
    rootEl.setAttribute('aria-label', 'Smart Civic Connect Citizen Grievance Chatbot');

    rootEl.innerHTML = `
      <button type="button" class="scc-bot-launcher" id="sccBotLauncherBtn" aria-label="Open Civic Grievance Chatbot">
        <span class="scc-bot-launcher-avatar" aria-hidden="true">🏛️</span>
        <span class="scc-bot-launcher-text">
          <span class="scc-bot-launcher-badge">Civic Bot | సహాయకుడు</span>
          <span class="scc-bot-launcher-sub">No Login Required • 24x7 Help</span>
        </span>
      </button>

      <section class="scc-bot-window" id="sccBotWindow" role="dialog" aria-modal="false" aria-labelledby="sccBotTitleHeading">
        <header class="scc-bot-header">
          <div class="scc-bot-header-top">
            <div class="scc-bot-brand">
              <div class="scc-bot-crest" aria-hidden="true">🏛️</div>
              <div class="scc-bot-title-wrap">
                <h2 class="scc-bot-title" id="sccBotTitleHeading">Smart Civic Connect Bot</h2>
                <p class="scc-bot-subtitle">Kakinada Municipal Governance • కాకినాడ మున్సిపల్ కార్పొరేషన్</p>
              </div>
            </div>
            <div class="scc-bot-win-controls">
              <button type="button" class="scc-bot-icon-btn" id="sccBotMinBtn" title="Minimize" aria-label="Minimize chatbot">−</button>
              <button type="button" class="scc-bot-icon-btn" id="sccBotCloseBtn" title="Close" aria-label="Close chatbot">×</button>
            </div>
          </div>
          <div class="scc-bot-header-bar">
            <span class="scc-bot-no-login-pill" id="sccBotNoLoginTag">No Login Needed</span>
            <button type="button" class="scc-bot-lang-btn" id="sccBotLangSwitchBtn">Change Language / భాష మార్చండి</button>
          </div>
        </header>

        <div class="scc-bot-body" id="sccBotBody" aria-live="polite"></div>

        <footer class="scc-bot-footer">
          <div class="scc-bot-rec-bar" id="sccBotRecBar" role="status" aria-live="polite">
            <div class="scc-bot-rec-left">
              <span class="scc-bot-rec-dot" aria-hidden="true"></span>
              <span id="sccBotRecStatusText">Listening in English (en-IN)...</span>
            </div>
            <button type="button" class="scc-bot-rec-stop" id="sccBotRecStopBtn">Stop / Done</button>
          </div>

          <div class="scc-bot-voice-toolbar">
            <div class="scc-bot-voice-switch" role="group" aria-label="Voice input language">
              <span class="scc-bot-voice-prefix" id="sccBotVoicePrefix">Voice:</span>
              <button type="button" class="scc-bot-vlang-btn" data-scc-vlang="te">తెలుగు</button>
              <button type="button" class="scc-bot-vlang-btn active" data-scc-vlang="en">English</button>
            </div>
          </div>

          <input type="file" id="sccBotFileInput" accept="image/jpeg,image/png,application/pdf,.jpg,.jpeg,.png,.pdf" style="display:none;">
          <div class="scc-bot-composer">
            <button type="button" class="scc-bot-tool-btn" id="sccBotUploadBtn" title="Upload photo/document" aria-label="Upload photo or PDF">📎</button>
            <input type="text" class="scc-bot-text-input" id="sccBotTextInput" placeholder="Type your message... / మీ సందేశాన్ని టైప్ చేయండి...">
            <button type="button" class="scc-bot-tool-btn" id="sccBotMicBtn" title="Speak in Telugu or English" aria-label="Voice input">🎙️</button>
            <button type="button" class="scc-bot-send-btn" id="sccBotSendBtn" title="Send" aria-label="Send message">➤</button>
          </div>
          <div class="scc-bot-helper-caption" id="sccBotHelperCaption">Press the mic to speak clearly in Telugu or English</div>
        </footer>
      </section>
    `;

    document.body.appendChild(rootEl);

    launcherBtn = rootEl.querySelector('#sccBotLauncherBtn');
    winEl = rootEl.querySelector('#sccBotWindow');
    bodyEl = rootEl.querySelector('#sccBotBody');
    textInputEl = rootEl.querySelector('#sccBotTextInput');
    micBtn = rootEl.querySelector('#sccBotMicBtn');
    fileInputEl = rootEl.querySelector('#sccBotFileInput');
    helperEl = rootEl.querySelector('#sccBotHelperCaption');
    langToggleBtn = rootEl.querySelector('#sccBotLangSwitchBtn');
    noLoginTagEl = rootEl.querySelector('#sccBotNoLoginTag');
    recBarEl = rootEl.querySelector('#sccBotRecBar');
    recTextEl = rootEl.querySelector('#sccBotRecStatusText');
    voiceToggleBtns = rootEl.querySelectorAll('.scc-bot-vlang-btn');

    voiceToggleBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextV = btn.getAttribute('data-scc-vlang') === 'te' ? 'te' : 'en';
        state.voiceLang = nextV;
        updateChromeLabels();
        if (state.isListening) {
          stopVoiceInput();
          setTimeout(() => toggleVoiceInput(), 120);
        }
      });
    });

    rootEl.querySelector('#sccBotRecStopBtn').addEventListener('click', stopVoiceInput);

    launcherBtn.addEventListener('click', openWidget);
    rootEl.querySelector('#sccBotMinBtn').addEventListener('click', () => closeWidget(false));
    rootEl.querySelector('#sccBotCloseBtn').addEventListener('click', () => closeWidget(false));
    langToggleBtn.addEventListener('click', () => {
      if (!state.lang) {
        showWelcomeScreen();
      } else {
        selectLanguage(state.lang === 'te' ? 'en' : 'te');
      }
    });

    rootEl.querySelector('#sccBotSendBtn').addEventListener('click', handleBottomSend);
    textInputEl.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        handleBottomSend();
      }
    });

    micBtn.addEventListener('click', toggleVoiceInput);
    rootEl.querySelector('#sccBotUploadBtn').addEventListener('click', () => fileInputEl.click());
    fileInputEl.addEventListener('change', () => {
      if (fileInputEl.files && fileInputEl.files[0]) {
        handleFileSelected(fileInputEl.files[0]);
      }
      fileInputEl.value = '';
    });

    window.CivicChatbot = {
      syncAppLanguage: function (lang) {
        const target = lang === 'te' ? 'te' : 'en';
        if (state.lang !== target) {
          state.lang = target;
          state.voiceLang = target;
          updateChromeLabels();
          if (bodyEl && state.mode === 'menu') {
            bodyEl.innerHTML = '';
            showServiceMenu();
          }
        }
      }
    };
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initWidget);
  } else {
    initWidget();
  }
})();
