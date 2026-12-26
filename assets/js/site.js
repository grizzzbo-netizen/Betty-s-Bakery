/* ==========================================================================
   Betty's Bakery — site behaviour
   Search, category filtering, ingredient checkboxes, lightbox, print.
   Progressive enhancement: every page is fully readable without JS.
   ========================================================================== */
(function () {
  'use strict';

  /* ------------------------------------------------------------------ */
  /* Helpers                                                             */
  /* ------------------------------------------------------------------ */
  var $  = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };

  function debounce(fn, wait) {
    var t;
    return function () {
      var args = arguments, ctx = this;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(ctx, args); }, wait);
    };
  }

  /* ------------------------------------------------------------------ */
  /* Recipe index: search + category filter                              */
  /* ------------------------------------------------------------------ */
  function initIndex() {
    var grid = $('#recipe-grid');
    if (!grid) return;

    var cards      = $$('.card', grid);
    var search     = $('#search');
    var chips      = $$('.chip');
    var counter    = $('#result-count');
    var empty      = $('#empty-state');
    var total      = cards.length;

    var state = { q: '', cat: 'all' };

    // Pre-compute a lowercase haystack per card for fast matching.
    cards.forEach(function (card) {
      card._hay = (card.getAttribute('data-search') || '').toLowerCase();
      card._cat = card.getAttribute('data-category') || 'other';
    });

    function apply() {
      var q = state.q.trim().toLowerCase();
      var shown = 0;

      cards.forEach(function (card) {
        var okCat = state.cat === 'all' || card._cat === state.cat;
        var okQ   = !q || card._hay.indexOf(q) !== -1;
        var show  = okCat && okQ;
        card.hidden = !show;
        if (show) shown++;
      });

      if (counter) {
        counter.textContent = shown === total
          ? total + ' recipes'
          : shown + ' of ' + total + ' recipes';
      }
      if (empty) empty.hidden = shown !== 0;
      grid.hidden = shown === 0;
    }

    if (search) {
      search.addEventListener('input', debounce(function () {
        state.q = search.value;
        apply();
        syncHash();
      }, 120));
    }

    chips.forEach(function (chip) {
      chip.addEventListener('click', function () {
        state.cat = chip.getAttribute('data-cat');
        chips.forEach(function (c) {
          c.setAttribute('aria-pressed', String(c === chip));
        });
        apply();
        syncHash();
      });
    });

    function syncHash() {
      var parts = [];
      if (state.cat !== 'all') parts.push('cat=' + encodeURIComponent(state.cat));
      if (state.q) parts.push('q=' + encodeURIComponent(state.q));
      var h = parts.length ? '#' + parts.join('&') : ' ';
      if (history.replaceState) history.replaceState(null, '', h);
    }

    function readHash() {
      var h = (location.hash || '').replace(/^#/, '');
      if (!h) return;
      h.split('&').forEach(function (pair) {
        var kv = pair.split('=');
        if (kv[0] === 'cat') {
          state.cat = decodeURIComponent(kv[1] || 'all');
          chips.forEach(function (c) {
            c.setAttribute('aria-pressed', String(c.getAttribute('data-cat') === state.cat));
          });
        }
        if (kv[0] === 'q' && search) {
          state.q = decodeURIComponent(kv[1] || '');
          search.value = state.q;
        }
      });
    }

    readHash();
    apply();
  }

  /* ------------------------------------------------------------------ */
  /* Ingredient checkboxes (remembered per recipe)                       */
  /* ------------------------------------------------------------------ */
  function initIngredients() {
    var list = $('#ingredient-list');
    if (!list) return;

    var key = 'bb-checked:' + (location.pathname.split('/').pop() || 'index');
    var boxes = $$('input[type="checkbox"]', list);
    var saved = {};

    try { saved = JSON.parse(localStorage.getItem(key) || '{}'); } catch (e) { saved = {}; }

    boxes.forEach(function (box, i) {
      if (saved[i]) box.checked = true;
      box.addEventListener('change', function () {
        saved[i] = box.checked;
        try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) {}
      });
    });

    var reset = $('#reset-checks');
    if (reset) {
      reset.addEventListener('click', function () {
        boxes.forEach(function (b) { b.checked = false; });
        saved = {};
        try { localStorage.removeItem(key); } catch (e) {}
      });
    }
  }

  /* ------------------------------------------------------------------ */
  /* Lightbox for the original recipe cards                              */
  /* ------------------------------------------------------------------ */
  function initLightbox() {
    var box = $('#lightbox');
    if (!box) return;

    var img     = $('#lightbox-img');
    var caption = $('#lightbox-caption');
    var close   = $('#lightbox-close');
    var lastFocus = null;

    function open(src, cap) {
      lastFocus = document.activeElement;
      img.src = src;
      img.alt = cap || 'Original recipe card';
      caption.textContent = cap || '';
      box.classList.add('active');
      box.setAttribute('aria-hidden', 'false');
      document.body.style.overflow = 'hidden';
      close.focus();
    }

    function shut() {
      box.classList.remove('active');
      box.setAttribute('aria-hidden', 'true');
      img.src = '';
      document.body.style.overflow = '';
      if (lastFocus) lastFocus.focus();
    }

    $$('[data-lightbox]').forEach(function (el) {
      el.addEventListener('click', function (e) {
        e.preventDefault();
        open(el.getAttribute('data-lightbox'), el.getAttribute('data-caption') || '');
      });
    });

    close.addEventListener('click', shut);
    box.addEventListener('click', function (e) { if (e.target === box) shut(); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && box.classList.contains('active')) shut();
    });
  }

  /* ------------------------------------------------------------------ */
  /* Service worker — offline use and home-screen install                */
  /* ------------------------------------------------------------------ */
  function initServiceWorker() {
    if (!('serviceWorker' in navigator)) return;

    var local = location.hostname === 'localhost' || location.hostname === '127.0.0.1';
    if (location.protocol !== 'https:' && !local) return;

    // Resolve against this script's own URL so the worker always lands at the
    // site root, however deep the current page sits in /recipes/.
    var script = document.querySelector('script[src$="site.js"]');
    if (!script) return;
    var swUrl = new URL('../../sw.js', script.src).href;

    window.addEventListener('load', function () {
      navigator.serviceWorker.register(swUrl).then(function (reg) {
        // A worker is already waiting from a previous visit: let it take over.
        if (reg.waiting && navigator.serviceWorker.controller) {
          reg.waiting.postMessage('skip-waiting');
        }
        reg.addEventListener('updatefound', function () {
          var next = reg.installing;
          if (!next) return;
          next.addEventListener('statechange', function () {
            if (next.state === 'installed' && navigator.serviceWorker.controller) {
              next.postMessage('skip-waiting');
            }
          });
        });
      }).catch(function () {
        // Offline support is a bonus; the site must work without it.
      });
    });
  }

  /* ------------------------------------------------------------------ */
  /* "Add to Home Screen" prompt                                         */
  /* Chromium offers a real install button. iOS Safari offers nothing at  */
  /* all, so there we explain the Share sheet in words.                  */
  /* ------------------------------------------------------------------ */
  function initInstallPrompt() {
    var KEY = 'bb-install-dismissed';
    var deferred = null;
    var standalone = window.matchMedia('(display-mode: standalone)').matches ||
                     window.navigator.standalone === true;

    if (standalone) return;                       // already running as an app
    try { if (localStorage.getItem(KEY)) return; } catch (e) {}

    function dismiss() {
      try { localStorage.setItem(KEY, '1'); } catch (e) {}
      var el = $('#install-banner');
      if (el) el.remove();
    }

    function build(html) {
      var box = document.createElement('div');
      box.id = 'install-banner';
      box.className = 'install-banner';
      box.setAttribute('role', 'status');
      box.innerHTML = html;
      document.body.appendChild(box);

      var close = $('#install-close', box);
      if (close) close.addEventListener('click', dismiss);

      var btn = $('#install-go', box);
      if (btn) {
        btn.addEventListener('click', function () {
          if (!deferred) return;
          deferred.prompt();
          deferred.userChoice.then(function () {
            deferred = null;
            dismiss();
          });
        });
      }
    }

    window.addEventListener('beforeinstallprompt', function (e) {
      e.preventDefault();
      deferred = e;
      build(
        '<div class="install-copy">' +
          '<strong>Keep the cookbook on your home screen</strong>' +
          '<span>One tap to the recipes, and they still work with no signal.</span>' +
        '</div>' +
        '<div class="install-actions">' +
          '<button id="install-go" class="btn btn-sm" type="button">Install</button>' +
          '<button id="install-close" class="install-x" type="button" aria-label="Dismiss">&times;</button>' +
        '</div>'
      );
    });

    // iOS Safari: no install event, so show the manual route once.
    var isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent) &&
                !window.MSStream;
    if (isIOS) {
      setTimeout(function () {
        if (standalone) return;
        build(
          '<div class="install-copy">' +
            '<strong>Add Betty\u2019s Bakery to your home screen</strong>' +
            '<span>Tap the <b>Share</b> button, then <b>Add to Home Screen</b>.</span>' +
          '</div>' +
          '<div class="install-actions">' +
            '<button id="install-close" class="install-x" type="button" aria-label="Dismiss">Got it</button>' +
          '</div>'
        );
      }, 2500);
    }
  }

  /* ------------------------------------------------------------------ */
  /* Print                                                               */
  /* ------------------------------------------------------------------ */
  function initPrint() {
    $$('[data-print]').forEach(function (btn) {
      btn.addEventListener('click', function () { window.print(); });
    });
  }

  /* ------------------------------------------------------------------ */
  /* Mobile nav                                                          */
  /* ------------------------------------------------------------------ */
  function initNav() {
    var toggle = $('#nav-toggle');
    var nav = $('#site-nav');
    if (!toggle || !nav) return;
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', String(open));
    });
  }

  /* ------------------------------------------------------------------ */
  /* Boot                                                                */
  /* ------------------------------------------------------------------ */
  function boot() {
    initIndex();
    initIngredients();
    initLightbox();
    initPrint();
    initNav();
    initServiceWorker();
    initInstallPrompt();
    document.documentElement.classList.add('js');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
