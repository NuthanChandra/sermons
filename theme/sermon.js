// Sermon page: Prepare, Cards and Glance modes over the same cards.
// Everything the page remembers lives in localStorage under "sermon:<id>" on this device.
(function () {
  'use strict';

  var root = document.documentElement;
  var DATA = JSON.parse(document.getElementById('data').textContent);
  var KEY = 'sermon:' + DATA.id;
  var CARDS = DATA.cards;
  var N = CARDS.length;
  var SCALES = [0.85, 1, 1.15, 1.3, 1.5, 1.75];
  var $ = function (sel, el) { return (el || document).querySelector(sel); };
  var $$ = function (sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); };

  var state = {};
  try { state = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) {}
  state.ratings = state.ratings || {};
  state.seen = state.seen || [];
  state.timer = state.timer || { acc: 0, start: null };
  var cur = Math.min(Math.max(state.cur | 0, 0), N - 1);

  function save() {
    state.cur = cur;
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {}
  }

  // ---- bar height, for the fixed deck and sticky headings
  var bar = $('#bar');
  function measureBar() { root.style.setProperty('--bar-h', bar.getBoundingClientRect().height + 'px'); }
  if (window.ResizeObserver) new ResizeObserver(measureBar).observe(bar);
  measureBar();

  // ---- full text, cloned from its template the first time it opens
  function fillText(box, id) {
    if (!box.dataset.filled) {
      var tpl = document.getElementById('ft-' + id);
      if (tpl) box.appendChild(tpl.content.cloneNode(true));
      box.dataset.filled = '1';
    }
  }
  function toggleText(box, id, button, open) {
    fillText(box, id);
    var show = open === undefined ? box.hidden : open;
    box.hidden = !show;
    if (button) {
      button.setAttribute('aria-expanded', String(show));
      button.textContent = show ? 'Hide text' : 'Full text';
    }
    return show;
  }
  window.addEventListener('beforeprint', function () {
    $$('.m-prepare .ft').forEach(function (box) {
      var holder = box.closest('[data-id]');
      if (holder) fillText(box, holder.dataset.id);
    });
  });

  // ---- modes
  var wakeLock = null;
  function wantWake() { return root.dataset.mode !== 'prepare' && document.visibilityState === 'visible'; }
  function syncWake() {
    if (!('wakeLock' in navigator)) return;
    if (wantWake() && !wakeLock) {
      navigator.wakeLock.request('screen').then(function (lock) {
        wakeLock = lock;
        lock.addEventListener('release', function () { wakeLock = null; });
      }).catch(function () {});
    } else if (!wantWake() && wakeLock) {
      wakeLock.release();
      wakeLock = null;
    }
  }
  document.addEventListener('visibilitychange', syncWake);

  var MODES = $$('.modes button').map(function (b) { return b.dataset.mode; });
  function setMode(mode, keepScroll) {
    root.dataset.mode = mode;
    state.mode = mode;
    $$('.modes button').forEach(function (b) { b.setAttribute('aria-selected', String(b.dataset.mode === mode)); });
    save();
    syncWake();
    if (mode === 'cards') show(cur);
    if (!keepScroll) scrollToCurrent();
  }
  $$('.modes button').forEach(function (b) {
    b.addEventListener('click', function () { setMode(b.dataset.mode); });
  });

  function scrollToCurrent() {
    var mode = root.dataset.mode;
    if (mode === 'cards') return;
    var scope = mode === 'prepare' ? $('#m-prepare') : $('#m-glance');
    var target = null;
    for (var i = cur; i >= 0 && !target; i--) target = $('[data-i="' + i + '"]', scope);
    markCurrent();
    if (!target || cur === 0) { window.scrollTo(0, 0); return; }
    // A Glance point lands below its section heading, which stays pinned under the bar.
    var head = target.closest('li') && $('.g-head', target.closest('.g-sec'));
    target.style.scrollMarginTop = head ? head.getBoundingClientRect().height + 10 + 'px' : '';
    target.scrollIntoView({ block: 'start' }); // reading its position lays out the newly shown mode first
  }

  function markCurrent() {
    $$('.p-cur').forEach(function (el) { el.classList.remove('p-cur'); });
    $$('#m-glance .cur').forEach(function (el) { el.classList.remove('cur'); });
    var p = $('#m-prepare [data-i="' + cur + '"]');
    if (p) p.classList.add('p-cur');
    // A point lights up its whole line; a section heading lights up itself.
    var g = $('#m-glance .g-row[data-i="' + cur + '"]');
    if (g) (g.closest('li') || g).classList.add('cur');
  }

  // ---- swipe left or right anywhere to move to the next or previous mode,
  // in the order of the tabs. Content follows the finger, so swiping left brings in the tab on the right.
  var swiped = false;
  var swipe = null;
  function scrollsSideways(el) {
    for (; el && el !== document.body; el = el.parentElement) {
      if (el.scrollWidth > el.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(el).overflowX)) return true;
    }
    return false;
  }
  document.addEventListener('touchstart', function (e) {
    swipe = null;
    if (e.touches.length !== 1) return;
    var t = e.touches[0];
    var edge = 24; // leave the screen edges to the browser's own back and forward swipes
    if (t.clientX < edge || t.clientX > window.innerWidth - edge) return;
    if (window.visualViewport && window.visualViewport.scale > 1.01) return; // zoomed in: the finger pans the page
    if (e.target.closest('#aa, input, textarea, select') || scrollsSideways(e.target)) return;
    swipe = { x: t.clientX, y: t.clientY };
  }, { passive: true });
  document.addEventListener('touchmove', function (e) {
    if (swipe && e.touches.length !== 1) swipe = null;
  }, { passive: true });
  document.addEventListener('touchcancel', function () { swipe = null; }, { passive: true });
  document.addEventListener('touchend', function (e) {
    if (!swipe) return;
    var t = e.changedTouches[0];
    var dx = t.clientX - swipe.x, dy = t.clientY - swipe.y;
    swipe = null;
    if (Math.abs(dx) < Math.max(60, window.innerWidth * 0.18) || Math.abs(dx) < 2 * Math.abs(dy)) return;
    if (String(window.getSelection && window.getSelection()) !== '') return; // dragging a text selection
    var to = MODES[MODES.indexOf(root.dataset.mode) + (dx < 0 ? 1 : -1)];
    if (!to) return;
    swiped = true;
    setTimeout(function () { swiped = false; }, 400);
    setMode(to);
    var view = $('.m-' + to);
    view.classList.remove('slide-next', 'slide-prev');
    void view.offsetWidth; // restart the animation when swiping quickly
    view.classList.add(dx < 0 ? 'slide-next' : 'slide-prev');
  }, { passive: true });
  $$('.mode').forEach(function (view) {
    view.addEventListener('animationend', function (e) {
      if (e.target === view) view.classList.remove('slide-next', 'slide-prev');
    });
  });
  // The tap that ends a swipe must not also open a line or turn a card.
  document.addEventListener('click', function (e) {
    if (swiped) { swiped = false; e.stopPropagation(); e.preventDefault(); }
  }, true);

  // ---- Prepare: question, think, reveal, rate
  function counts() {
    var c = { all: 0, new: 0, got: 0, shaky: 0 };
    $$('.p-q').forEach(function (q) {
      var r = state.ratings[q.dataset.id];
      c.all++;
      c[r === 'got' || r === 'shaky' ? r : 'new']++;
    });
    $$('[data-count]').forEach(function (b) { b.textContent = c[b.dataset.count]; });
  }
  function paintRating(q) {
    var r = state.ratings[q.dataset.id] || '';
    if (r) q.dataset.rate = r; else delete q.dataset.rate;
    $$('.rate', q).forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.r === r)); });
  }
  $$('.p-q').forEach(paintRating);
  counts();

  $('#m-prepare').addEventListener('click', function (e) {
    var holder = e.target.closest('[data-i]');
    if (holder) { cur = +holder.dataset.i; save(); markCurrent(); }
    var reveal = e.target.closest('.reveal');
    if (reveal) {
      reveal.hidden = true;
      $('.p-ans', reveal.parentNode).hidden = false;
      return;
    }
    var ft = e.target.closest('.ft-btn');
    if (ft) {
      var box = $('.ft', ft.closest('.p-q, .p-say'));
      toggleText(box, ft.dataset.ft, ft);
      return;
    }
    var rate = e.target.closest('.rate');
    if (rate) {
      var q = rate.closest('.p-q');
      var id = q.dataset.id;
      state.ratings[id] = state.ratings[id] === rate.dataset.r ? undefined : rate.dataset.r;
      paintRating(q);
      counts();
      save();
      return;
    }
    var filter = e.target.closest('[data-filter]');
    if (filter && filter.tagName === 'BUTTON') {
      state.filter = filter.dataset.filter;
      root.dataset.filter = state.filter;
      $$('.p-stats button').forEach(function (b) { b.setAttribute('aria-pressed', String(b === filter)); });
      save();
    }
  });
  $$('.p-stats button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.filter === (state.filter || 'all'))); });

  // ---- Cards: one column of cards. The card at the top of the screen is the current one.
  // Next brings the following card to the top; scrolling past cards moves the place just the same.
  var deck = $('#deck');
  var cardEls = $$('.cd', deck);
  var secs = $('#secs');
  DATA.sections.forEach(function (s, n) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'sec';
    b.dataset.s = n;
    b.appendChild(document.createElement('span')).textContent = s.kind === 'cover' ? 'Start' : s.tag;
    b.appendChild(document.createElement('i')).appendChild(document.createElement('b'));
    secs.appendChild(b);
  });
  var secEls = $$('.sec', secs);
  var calm = matchMedia('(prefers-reduced-motion: reduce)');

  // Points count as seen, and passed-over points as skipped, only once the timer has started:
  // browsing the deck before preaching marks nothing.
  function preaching() { return !!(state.timer.start || state.timer.acc); }
  function seen(i) { return state.seen.indexOf(i) !== -1; }
  function furthest() { return preaching() && state.seen.length ? Math.max.apply(null, state.seen) : -1; }

  // A card counts as seen once its start has stayed on screen for a moment: the card at the top
  // and the ones in view under it. Cards that only fly past, on a jump or a fast scroll, do not.
  var inView = {};
  function watch() {
    if (root.dataset.mode !== 'cards' || !preaching()) { inView = {}; return; }
    var from = deck.scrollTop - 4, to = deck.scrollTop + deck.clientHeight * 0.75;
    var now = {}, changed = false;
    for (var k = 1; k < N; k++) {
      var top = cardEls[k].offsetTop;
      if (top > to) break;
      if (k !== cur && top < from) continue;
      now[k] = (inView[k] || 0) + 1;
      if (now[k] >= 2 && !seen(k)) { state.seen.push(k); changed = true; }
    }
    inView = now;
    if (changed) { save(); paintSections(); }
  }
  setInterval(watch, 700);

  function paintSections() {
    var far = furthest();
    var on = CARDS[cur].s;
    DATA.sections.forEach(function (s, n) {
      var done = 0, skipped = false;
      for (var k = s.first; k < s.first + s.count; k++) {
        if (seen(k) || k === cur || (k === 0 && far > 0)) done++;
        else if (k < far && k > 0 && CARDS[k].min > 0) skipped = true; // a bare heading has nothing to skip
      }
      secEls[n].style.setProperty('--fill', (100 * done / s.count) + '%');
      secEls[n].classList.toggle('on', n === on);
      secEls[n].classList.toggle('skip', skipped);
      if (n === on) secEls[n].setAttribute('aria-current', 'true'); else secEls[n].removeAttribute('aria-current');
    });
    // Keep the current section at the start of the strip, so the ones that follow are in reach.
    var left = Math.max(0, secEls[on].offsetLeft - secEls[0].offsetLeft);
    if (Math.abs(secs.scrollLeft - left) > 1) secs.scrollTo({ left: left, behavior: calm.matches ? 'auto' : 'smooth' });
  }

  function paint() {
    cardEls.forEach(function (el, k) { el.classList.toggle('on', k === cur); });
    paintSections();
    var nextEl = $('.cd-next', cardEls[cur]);
    $('#next').innerHTML = nextEl ? nextEl.innerHTML : '';
    $('#b-prev').disabled = cur === 0;
    $('#b-next').disabled = cur === N - 1;
    tick();
  }

  function setCur(i) {
    cur = Math.min(Math.max(i, 0), N - 1);
    paint();
    save();
  }

  // The card whose top has reached the top of the deck.
  var TOP_GAP = 6;
  function atTop() {
    var line = deck.scrollTop + TOP_GAP + 24;
    var at = 0;
    for (var k = 1; k < N && cardEls[k].offsetTop <= line; k++) at = k;
    return at;
  }

  // While the deck is moving to a card on its own, the cards it passes do not become the current one.
  var moving = 0;
  function show(i, smooth) {
    setCur(i);
    clearTimeout(moving);
    moving = setTimeout(function () { moving = 0; }, smooth ? 900 : 120);
    deck.scrollTo({ top: cur === 0 ? 0 : cardEls[cur].offsetTop - TOP_GAP, behavior: smooth && !calm.matches ? 'smooth' : 'auto' });
  }
  function go(step) {
    if (cur + step < 0 || cur + step >= N) return;
    show(cur + step, true);
  }
  var framed = false;
  deck.addEventListener('scroll', function () {
    if (framed) return;
    framed = true;
    requestAnimationFrame(function () {
      framed = false;
      if (root.dataset.mode !== 'cards') return;
      var at = atTop();
      if (moving) {
        if (at === cur) { clearTimeout(moving); moving = 0; }
        return;
      }
      if (at !== cur) setCur(at);
    });
  }, { passive: true });

  $('#b-prev').addEventListener('click', function () { go(-1); });
  $('#b-next').addEventListener('click', function () { go(1); });
  secs.addEventListener('click', function (e) {
    var b = e.target.closest('.sec');
    if (b) show(DATA.sections[+b.dataset.s].first);
  });
  deck.addEventListener('click', function (e) {
    if (e.target.closest('[data-act="start"]')) { startTimer(true); go(1); }
  });
  document.addEventListener('keydown', function (e) {
    if (root.dataset.mode !== 'cards' || e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.target.closest && e.target.closest('input, textarea')) return;
    if (e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' ') { e.preventDefault(); go(1); }
    if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); go(-1); }
  });

  // ---- timer and pace against the plan
  function elapsed() {
    var t = state.timer;
    return t.acc + (t.start ? Date.now() - t.start : 0);
  }
  function fmt(ms) {
    var s = Math.floor(ms / 1000), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    s = s % 60;
    return (h ? h + ':' + (m < 10 ? '0' : '') : '') + m + ':' + (s < 10 ? '0' : '') + s;
  }
  function tick() {
    var ms = elapsed();
    var running = !!state.timer.start;
    $('#t-el').textContent = fmt(ms);
    $('#timer').classList.toggle('run', running);
    var pace = $('#t-pace');
    if (!ms) { pace.textContent = ''; pace.className = 'pace'; return; }
    var diff = ms / 60000 - CARDS[cur].start;
    var whole = Math.round(Math.abs(diff));
    if (whole < 1) { pace.textContent = 'on time'; pace.className = 'pace ontime'; }
    else if (diff > 0) { pace.textContent = whole + ' late'; pace.className = 'pace ' + (whole >= 4 ? 'very-late' : 'late'); }
    else { pace.textContent = whole + ' early'; pace.className = 'pace early'; }
  }
  function startTimer(fresh) {
    if (fresh) { state.timer = { acc: 0, start: Date.now() }; state.seen = []; }
    else if (!state.timer.start) state.timer.start = Date.now();
    save();
    if (root.dataset.mode === 'cards') paint(); else tick();
  }
  function pauseTimer() {
    if (state.timer.start) { state.timer.acc = elapsed(); state.timer.start = null; }
    save();
    tick();
  }
  $('#timer').addEventListener('click', function () {
    if (state.timer.start) pauseTimer(); else startTimer(false);
  });
  $('#b-reset').addEventListener('click', function () {
    state.timer = { acc: 0, start: null };
    state.seen = [];
    save();
    if (root.dataset.mode === 'cards') paint(); else tick();
  });
  setInterval(function () { if (state.timer.start && root.dataset.mode === 'cards') tick(); }, 1000);

  // ---- Glance: tap a line to open its text and make it the current point
  $('#m-glance').addEventListener('click', function (e) {
    var row = e.target.closest('.g-row');
    if (!row) return;
    cur = +row.dataset.i;
    save();
    markCurrent();
    var holder = row.closest('li') || row.closest('.g-sec');
    var box = row.closest('li') ? $('.ft', holder) : $(':scope > .ft', holder);
    if (box) toggleText(box, box.dataset.ftFor);
  });

  // ---- display settings
  var aaBtn = $('#b-aa'), aa = $('#aa');
  aaBtn.addEventListener('click', function () {
    aa.hidden = !aa.hidden;
    aaBtn.setAttribute('aria-expanded', String(!aa.hidden));
    measureBar();
  });
  function paintScale() {
    var s = state.scale || 1;
    root.style.setProperty('--scale', s);
    $('#o-scale').textContent = Math.round(s * 100) + '%';
    $('#b-smaller').disabled = s <= SCALES[0];
    $('#b-larger').disabled = s >= SCALES[SCALES.length - 1];
  }
  function stepScale(dir) {
    var s = state.scale || 1, i = 0;
    while (i < SCALES.length - 1 && SCALES[i] < s - 0.001) i++;
    state.scale = SCALES[Math.min(Math.max(i + dir, 0), SCALES.length - 1)];
    paintScale();
    save();
    if (root.dataset.mode === 'cards') show(cur);
  }
  $('#b-smaller').addEventListener('click', function () { stepScale(-1); });
  $('#b-larger').addEventListener('click', function () { stepScale(1); });
  paintScale();

  function paintSwitches() {
    $('#b-kn').setAttribute('aria-checked', String(root.dataset.kn !== 'off'));
    $('#b-theme').setAttribute('aria-checked', String(root.dataset.theme === 'dark'));
  }
  $('#b-kn').addEventListener('click', function () {
    root.dataset.kn = root.dataset.kn === 'off' ? 'on' : 'off';
    state.kn = root.dataset.kn === 'on';
    paintSwitches();
    save();
    if (root.dataset.mode === 'cards') show(cur);
  });
  $('#b-theme').addEventListener('click', function () {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    state.theme = root.dataset.theme;
    paintSwitches();
    save();
  });
  paintSwitches();

  setMode(root.dataset.mode || 'prepare');
})();
