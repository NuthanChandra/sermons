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
    requestAnimationFrame(function () { target.scrollIntoView({ block: 'start' }); });
  }

  function markCurrent() {
    $$('.p-cur').forEach(function (el) { el.classList.remove('p-cur'); });
    $$('.m-glance li.cur').forEach(function (el) { el.classList.remove('cur'); });
    var p = $('#m-prepare [data-i="' + cur + '"]');
    if (p) p.classList.add('p-cur');
    var g = $('#m-glance li .g-row[data-i="' + cur + '"]');
    if (g) g.parentNode.classList.add('cur');
  }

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

  // ---- Cards
  var deck = $('#deck');
  var cardEls = $$('.cd', deck);
  var prog = $('#prog');
  DATA.sections.forEach(function (s) {
    var seg = document.createElement('i');
    seg.style.flexGrow = String(Math.max(s.count, 1));
    seg.appendChild(document.createElement('b'));
    prog.appendChild(seg);
  });
  var segs = $$('i', prog);

  // Points count as seen, and passed-over points as skipped, only once the timer has started:
  // browsing the deck before preaching marks nothing.
  function preaching() { return !!(state.timer.start || state.timer.acc); }
  function seen(i) { return state.seen.indexOf(i) !== -1; }
  function furthest() { return preaching() && state.seen.length ? Math.max.apply(null, state.seen) : -1; }

  function show(i, back) {
    cur = Math.min(Math.max(i, 0), N - 1);
    if (cur > 0 && preaching() && !seen(cur)) state.seen.push(cur);
    cardEls.forEach(function (el, k) {
      var on = k === cur;
      el.classList.toggle('on', on);
      el.classList.toggle('back', on && !!back);
    });
    deck.scrollTop = 0;
    var card = CARDS[cur];
    var sec = DATA.sections[card.s];
    var far = furthest();
    $('#sec-lbl').textContent = sec.kind === 'cover' ? 'Start' : sec.tag;
    var dots = $('#dots');
    dots.textContent = '';
    for (var k = sec.first; k < sec.first + sec.count; k++) {
      var d = document.createElement('i');
      if (k === cur) d.className = 'cur';
      else if (seen(k)) d.className = 'seen';
      else if (k < far && k > 0) d.className = 'skip';
      dots.appendChild(d);
    }
    DATA.sections.forEach(function (s, n) {
      var done = 0, skipped = false;
      for (var k = s.first; k < s.first + s.count; k++) {
        if (seen(k) || k === cur) done++;
        else if (k < far && k > 0) skipped = true;
      }
      segs[n].style.setProperty('--fill', (100 * done / s.count) + '%');
      segs[n].classList.toggle('on', n === card.s);
      segs[n].classList.toggle('skip', skipped);
    });
    var nextEl = $('.cd-next', cardEls[cur]);
    $('#next').innerHTML = nextEl ? nextEl.innerHTML : '';
    $('#b-prev').disabled = cur === 0;
    $('#b-next').disabled = cur === N - 1;
    tick();
    save();
  }
  function go(step) {
    if (cur + step < 0 || cur + step >= N) return;
    show(cur + step, step < 0);
  }
  $('#b-prev').addEventListener('click', function () { go(-1); });
  $('#b-next').addEventListener('click', function () { go(1); });

  // Tap the card: left third goes back, the rest goes forward.
  // Not while its full text is open, so reading and scrolling never turns the page.
  var swiped = false;
  deck.addEventListener('click', function (e) {
    if (swiped) { swiped = false; return; }
    var ft = e.target.closest('.ft-btn');
    if (ft) { toggleText($('.ft', ft.closest('.cd-body')), ft.dataset.ft, ft); return; }
    if (e.target.closest('[data-act="start"]')) { startTimer(true); go(1); return; }
    if (e.target.closest('a, button, .ft')) return;
    var open = $('.ft:not([hidden])', cardEls[cur]);
    if (open) return;
    var rect = deck.getBoundingClientRect();
    go(e.clientX - rect.left < rect.width / 3 ? -1 : 1);
  });
  var touch = null;
  deck.addEventListener('touchstart', function (e) {
    var t = e.changedTouches[0];
    touch = { x: t.clientX, y: t.clientY };
  }, { passive: true });
  deck.addEventListener('touchend', function (e) {
    if (!touch) return;
    var t = e.changedTouches[0];
    var dx = t.clientX - touch.x, dy = t.clientY - touch.y;
    touch = null;
    if (Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(dy)) {
      swiped = true;
      setTimeout(function () { swiped = false; }, 400);
      go(dx < 0 ? 1 : -1);
    }
  }, { passive: true });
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
    if (cur > 0 && !seen(cur)) state.seen.push(cur);
    save();
    if (root.dataset.mode === 'cards') show(cur); else tick();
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
    if (root.dataset.mode === 'cards') show(cur); else tick();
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
