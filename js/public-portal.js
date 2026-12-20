(function (global) {
  'use strict';

  var GALLERY_ITEMS = [
    {
      src: 'assets/gallery/gallery_01.jpg',
      capEn: 'Project review meeting with faculty mentor and Smart Civic Connect team',
      capTe: 'ఫ్యాకల్టీ మెంటర్ మరియు స్మార్ట్ సివిక్ కనెక్ట్ బృందంతో ప్రాజెక్ట్ సమీక్ష సమావేశం'
    },
    {
      src: 'assets/gallery/gallery_02.jpg',
      capEn: 'Smart Civic Connect team presenting project architecture and ward documentation',
      capTe: 'ప్రాజెక్ట్ నిర్మాణం మరియు వార్డు పత్రాలను సమర్పిస్తున్న స్మార్ట్ సివిక్ కనెక్ట్ బృందం'
    },
    {
      src: 'assets/gallery/gallery_03.jpg',
      capEn: 'Live platform demonstration and workflow review session with mentor',
      capTe: 'మెంటర్‌తో లైవ్ ప్లాట్‌ఫారమ్ ప్రదర్శన మరియు వర్క్‌ఫ్లో సమీక్ష'
    },
    {
      src: 'assets/gallery/gallery_04.jpg',
      capEn: 'Detailed discussion on AI triage, GPS ward mapping, and SLA workflow',
      capTe: 'AI విశ్లేషణ, GPS వార్డు మ్యాపింగ్ మరియు SLA విధానంపై సమగ్ర చర్చ'
    },
    {
      src: 'assets/gallery/gallery_05.jpg',
      capEn: 'Field visit to Ward Sachivalayam office for administrative requirement gathering',
      capTe: 'పరిపాలన అవసరాల సేకరణ కోసం వార్డు సచివాలయ కార్యాలయ క్షేత్ర సందర్శన'
    },
    {
      src: 'assets/gallery/gallery_06.jpg',
      capEn: 'Consultation with Ward Sachivalayam officials on grievance handling procedures',
      capTe: 'ఫిర్యాదుల పరిష్కార విధానాలపై వార్డు సచివాలయ అధికారులతో సంప్రదింపు'
    },
    {
      src: 'assets/gallery/gallery_07.jpg',
      capEn: 'On-ground visit to Ward 27 Sachivalayam office during civic survey',
      capTe: 'పౌర సర్వే సందర్భంగా వార్డు 27 సచివాలయ కార్యాలయ క్షేత్ర సందర్శన'
    },
    {
      src: 'assets/gallery/gallery_08.jpg',
      capEn: 'Field verification of civic waste accumulation and sanitation needs',
      capTe: 'వ్యర్థాల సేకరణ మరియు పారిశుద్ధ్య అవసరాల క్షేత్ర స్థాయి పరిశీలన'
    },
    {
      src: 'assets/gallery/gallery_09.jpg',
      capEn: 'Inspection of municipal waste bin site during sanitation field study',
      capTe: 'పారిశుద్ధ్య క్షేత్ర అధ్యయనంలో మున్సిపల్ చెత్త డబ్బా ప్రాంత తనిఖీ'
    },
    {
      src: 'assets/gallery/gallery_10.jpg',
      capEn: 'Documentation of roadside dumping near railway corridor during survey',
      capTe: 'సర్వే సందర్భంగా రైల్వే మార్గం వద్ద రోడ్డు ప్రక్కన చెత్త నిల్వల నమోదు'
    },
    {
      src: 'assets/gallery/gallery_11.jpg',
      capEn: 'Interaction with sanitation worker on daily collection challenges',
      capTe: 'రోజువారీ చెత్త సేకరణ సవాళ్లపై పారిశుద్ధ్య కార్మికురాలితో సంభాషణ'
    },
    {
      src: 'assets/gallery/gallery_12.jpg',
      capEn: 'Field interview with sanitation staff regarding ward waste routes',
      capTe: 'వార్డు వ్యర్థాల మార్గాలపై పారిశుద్ధ్య సిబ్బందితో క్షేత్ర స్థాయి చర్చ'
    },
    {
      src: 'assets/gallery/gallery_13.jpg',
      capEn: 'On-site discussion with waste collection pushcart operator',
      capTe: 'చెత్త సేకరణ సిబ్బందితో క్షేత్ర స్థాయి సమస్యలపై ప్రత్యక్ష చర్చ'
    },
    {
      src: 'assets/gallery/gallery_14.jpg',
      capEn: 'Gathering real-world feedback from frontline municipal sanitation staff',
      capTe: 'క్షేత్రస్థాయి మున్సిపల్ పారిశుద్ధ్య సిబ్బంది నుండి ప్రత్యక్ష అభిప్రాయ సేకరణ'
    },
    {
      src: 'assets/gallery/gallery_15.jpg',
      capEn: 'Smart Civic Connect team presenting project demo to faculty review panel',
      capTe: 'ఫ్యాకల్టీ సమీక్ష బృందం ముందు ప్రాజెక్ట్ ప్రదర్శన ఇస్తున్న స్మార్ట్ సివిక్ కనెక్ట్ బృందం'
    },
    {
      src: 'assets/gallery/gallery_16.jpg',
      capEn: 'Smart Civic Connect team showcasing prototype at Aditya University Idea Spark exhibition',
      capTe: 'ఆదిత్య యూనివర్సిటీ ఐడియా స్పార్క్ ప్రదర్శనలో ప్రోటోటైప్‌ను ప్రదర్శిస్తున్న స్మార్ట్ సివిక్ కనెక్ట్ బృందం'
    },
    {
      src: 'assets/gallery/gallery_17.jpg',
      capEn: 'Smart Civic Connect team with faculty mentor at Aditya University Idea Spark exhibition',
      capTe: 'ఆదిత్య యూనివర్సిటీ ఐడియా స్పార్క్ ప్రదర్శనలో ఫ్యాకల్టీ మెంటార్‌తో స్మార్ట్ సివిక్ కనెక్ట్ బృందం'
    }
  ];

  var activePublicSection = 'home';
  var selectedFeedbackRating = 5;
  var lightboxIndex = 0;

  function isTe() {
    try {
      if (global.CivicI18n && typeof global.CivicI18n.getLanguage === 'function') {
        return global.CivicI18n.getLanguage() === 'te';
      }
      return localStorage.getItem('smartCivicLang') === 'te';
    } catch (e) {
      return false;
    }
  }

  function tr(key, fallback) {
    try {
      if (global.CivicI18n && typeof global.CivicI18n.t === 'function') {
        var val = global.CivicI18n.t(key);
        if (val && val !== key) return val;
      }
    } catch (e) {}
    return fallback;
  }

  function escHtml(s) {
    return String(s || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function renderPublicGalleryGrid() {
    var grid = document.getElementById('sccPublicGalleryGrid');
    if (!grid) return;
    var te = isTe();
    grid.innerHTML = GALLERY_ITEMS.map(function (item, idx) {
      var cap = te ? item.capTe : item.capEn;
      return (
        '<figure class="scc-gallery-card" tabindex="0" role="button" aria-label="' + escHtml(cap) + '" data-gallery-idx="' + idx + '">' +
          '<div class="scc-gallery-img-wrap">' +
            '<img src="' + item.src + '" alt="' + escHtml(cap) + '" class="scc-gallery-img" loading="lazy" decoding="async" />' +
          '</div>' +
          '<figcaption class="scc-gallery-caption">' +
            '<span class="scc-gallery-idx">' + String(idx + 1).padStart(2, '0') + '</span>' +
            '<span>' + escHtml(cap) + '</span>' +
          '</figcaption>' +
        '</figure>'
      );
    }).join('');

    var cards = grid.querySelectorAll('.scc-gallery-card[data-gallery-idx]');
    for (var i = 0; i < cards.length; i++) {
      (function (card) {
        var idx = parseInt(card.getAttribute('data-gallery-idx'), 10);
        card.addEventListener('click', function () {
          openGalleryLightbox(idx);
        });
        card.addEventListener('keydown', function (ev) {
          if (ev.key === 'Enter' || ev.key === ' ') {
            ev.preventDefault();
            openGalleryLightbox(idx);
          }
        });
      })(cards[i]);
    }

    var lb = document.getElementById('sccGalleryLightbox');
    if (lb && lb.classList.contains('active')) {
      updateLightboxContent();
    }
  }

  function updateLightboxContent() {
    var item = GALLERY_ITEMS[lightboxIndex];
    if (!item) return;
    var img = document.getElementById('sccLightboxImg');
    var cap = document.getElementById('sccLightboxCaption');
    var counter = document.getElementById('sccLightboxCounter');
    var text = isTe() ? item.capTe : item.capEn;
    if (img) {
      img.src = item.src;
      img.alt = text;
    }
    if (cap) cap.textContent = text;
    if (counter) counter.textContent = (lightboxIndex + 1) + ' / ' + GALLERY_ITEMS.length;
  }

  function openGalleryLightbox(idx) {
    lightboxIndex = (idx + GALLERY_ITEMS.length) % GALLERY_ITEMS.length;
    var lb = document.getElementById('sccGalleryLightbox');
    if (!lb) return;
    updateLightboxContent();
    lb.classList.add('active');
    lb.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
  }

  function closeGalleryLightbox() {
    var lb = document.getElementById('sccGalleryLightbox');
    if (!lb) return;
    lb.classList.remove('active');
    lb.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }

  function stepGalleryLightbox(delta) {
    lightboxIndex = (lightboxIndex + delta + GALLERY_ITEMS.length) % GALLERY_ITEMS.length;
    updateLightboxContent();
  }

  function switchPublicNavSection(section) {
    var target = (section || 'home').toLowerCase();
    if (['home', 'gallery', 'feedback', 'contact'].indexOf(target) === -1) {
      target = 'home';
    }
    activePublicSection = target;

    var homeWrap = document.getElementById('publicHomeSection');
    var galleryWrap = document.getElementById('publicGallerySection');
    var feedbackWrap = document.getElementById('publicFeedbackSection');
    var contactWrap = document.getElementById('publicContactSection');

    if (homeWrap) homeWrap.style.display = target === 'home' ? '' : 'none';
    if (galleryWrap) galleryWrap.style.display = target === 'gallery' ? 'block' : 'none';
    if (feedbackWrap) feedbackWrap.style.display = target === 'feedback' ? 'block' : 'none';
    if (contactWrap) contactWrap.style.display = target === 'contact' ? 'block' : 'none';

    var links = document.querySelectorAll('.scc-public-nav-link[data-public-nav]');
    for (var i = 0; i < links.length; i++) {
      var isActive = links[i].getAttribute('data-public-nav') === target;
      links[i].classList.toggle('active', isActive);
      links[i].setAttribute('aria-current', isActive ? 'page' : 'false');
    }

    if (target === 'gallery') {
      renderPublicGalleryGrid();
    }
    var navEl = document.getElementById('sccPublicNavbar');
    if (navEl && target !== 'home') {
      navEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  function setPublicFeedbackRating(val) {
    var num = parseInt(val, 10);
    if (!num || num < 1 || num > 5) return;
    selectedFeedbackRating = num;
    var input = document.getElementById('pubFbRatingValue');
    if (input) input.value = String(num);
    var btns = document.querySelectorAll('.scc-fb-star-btn[data-star]');
    for (var i = 0; i < btns.length; i++) {
      var s = parseInt(btns[i].getAttribute('data-star'), 10);
      btns[i].classList.toggle('is-active', s <= num);
      btns[i].setAttribute('aria-pressed', s <= num ? 'true' : 'false');
    }
    var lbl = document.getElementById('pubFbRatingLabel');
    if (lbl) {
      lbl.textContent = isTe() ? (num + ' / 5 నక్షత్రాలు') : (num + ' / 5 Stars');
    }
  }

  async function submitPublicFeedback(event) {
    if (event && typeof event.preventDefault === 'function') event.preventDefault();
    var statusEl = document.getElementById('pubFbStatusMsg');
    var submitBtn = document.getElementById('pubFbSubmitBtn');
    var nameEl = document.getElementById('pubFbName');
    var emailEl = document.getElementById('pubFbEmail');
    var catEl = document.getElementById('pubFbCategory');
    var msgEl = document.getElementById('pubFbMessage');

    var name = nameEl ? nameEl.value.trim() : '';
    var email = emailEl ? emailEl.value.trim() : '';
    var category = catEl ? catEl.value : 'General';
    var message = msgEl ? msgEl.value.trim() : '';
    var te = isTe();

    function showStatus(text, isErr) {
      if (!statusEl) return;
      statusEl.style.display = 'block';
      statusEl.className = 'scc-fb-status ' + (isErr ? 'is-error' : 'is-success');
      statusEl.textContent = text;
    }

    if (!name) {
      showStatus(tr('publicPortal.fbErrName', te ? 'దయచేసి మీ పేరు నమోదు చేయండి.' : 'Please enter your name.'), true);
      if (nameEl) nameEl.focus();
      return;
    }
    if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      showStatus(tr('publicPortal.fbErrEmail', te ? 'దయచేసి సరైన ఇమెయిల్ నమోదు చేయండి లేదా ఖాళీగా ఉంచండి.' : 'Please enter a valid email address or leave it blank.'), true);
      if (emailEl) emailEl.focus();
      return;
    }
    if (!message || message.length < 5) {
      showStatus(tr('publicPortal.fbErrMessage', te ? 'దయచేసి కనీసం 5 అక్షరాల అభిప్రాయ సందేశాన్ని నమోదు చేయండి.' : 'Please enter a feedback message (at least 5 characters).'), true);
      if (msgEl) msgEl.focus();
      return;
    }

    if (submitBtn) submitBtn.disabled = true;
    try {
      var resp = await fetch('/api/public/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: name,
          email: email,
          category: category,
          message: message,
          rating: selectedFeedbackRating,
          language: te ? 'te' : 'en'
        })
      });
      var data = await resp.json();
      if (!resp.ok || !data || !data.success) {
        showStatus((data && data.error) || (te ? 'అభిప్రాయం పంపడంలో లోపం జరిగింది.' : 'Could not submit feedback. Please try again.'), true);
        return;
      }
      var refTxt = data.feedbackId ? (' (' + data.feedbackId + ')') : '';
      showStatus(
        tr('publicPortal.fbSuccess', te ? 'ధన్యవాదాలు! మీ అభిప్రాయం విజయవంతంగా నమోదు చేయబడింది.' : 'Thank you! Your feedback has been submitted successfully.') + refTxt,
        false
      );
      if (nameEl) nameEl.value = '';
      if (emailEl) emailEl.value = '';
      if (msgEl) msgEl.value = '';
      setPublicFeedbackRating(5);
    } catch (e) {
      showStatus(te ? 'సర్వర్‌ను సంప్రదించలేకపోయాము. దయచేసి మళ్లీ ప్రయత్నించండి.' : 'Network error submitting feedback. Please try again.', true);
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  }

  function refreshPublicPortalLanguage() {
    renderPublicGalleryGrid();
    setPublicFeedbackRating(selectedFeedbackRating);
  }

  function bindEvents() {
    var lb = document.getElementById('sccGalleryLightbox');
    if (lb) {
      lb.addEventListener('click', function (ev) {
        if (ev.target === lb) closeGalleryLightbox();
      });
    }
    document.addEventListener('keydown', function (ev) {
      var box = document.getElementById('sccGalleryLightbox');
      if (!box || !box.classList.contains('active')) return;
      if (ev.key === 'Escape') closeGalleryLightbox();
      if (ev.key === 'ArrowRight') stepGalleryLightbox(1);
      if (ev.key === 'ArrowLeft') stepGalleryLightbox(-1);
    });
    setPublicFeedbackRating(5);
    renderPublicGalleryGrid();
  }

  global.switchPublicNavSection = switchPublicNavSection;
  global.renderPublicGalleryGrid = renderPublicGalleryGrid;
  global.openGalleryLightbox = openGalleryLightbox;
  global.closeGalleryLightbox = closeGalleryLightbox;
  global.stepGalleryLightbox = stepGalleryLightbox;
  global.setPublicFeedbackRating = setPublicFeedbackRating;
  global.submitPublicFeedback = submitPublicFeedback;
  global.refreshPublicPortalLanguage = refreshPublicPortalLanguage;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})(window);
