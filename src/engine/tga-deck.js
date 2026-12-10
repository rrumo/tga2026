/* ============================================================
   TGA 2026 Broadcast Slide Engine (Zero-Dependency Bespoke JS)
   Firefox file:// + http:// compatible (DOM-clone Presenter S)
   ============================================================ */
(function () {
  'use strict';

  var STAGE_W = 1920;
  var STAGE_H = 1080;

  var stage = document.querySelector('.tga-stage');
  var slides = Array.prototype.slice.call(document.querySelectorAll('.tga-slide'));
  var overviewEl = document.getElementById('tga-overview');
  var overviewGrid = document.getElementById('tga-overview-grid');
  var overviewCloseBtn = document.getElementById('tga-overview-close');
  var notesDrawer = document.getElementById('tga-notes-drawer');
  var notesDrawerMeta = document.getElementById('tga-notes-meta');
  var notesDrawerBody = document.getElementById('tga-notes-body');

  var total = slides.length;
  var current = 0;
  var overviewBuilt = false;
  var presenterWin = null;

  function clampIndex(idx) {
    if (total === 0) return 0;
    if (idx < 0) return 0;
    if (idx >= total) return total - 1;
    return idx;
  }

  function scaleStage() {
    if (!stage) return;
    var vw = window.innerWidth || STAGE_W;
    var vh = window.innerHeight || STAGE_H;
    var scale = Math.min(vw / STAGE_W, vh / STAGE_H);
    stage.style.transform = 'scale(' + scale.toFixed(6) + ')';
  }

  function getSlideNotes(idx) {
    var s = slides[idx];
    if (!s) return '';
    var aside = s.querySelector('aside.notes');
    return aside ? (aside.textContent || '').trim() : '';
  }

  function getSlideTitle(idx) {
    var s = slides[idx];
    if (!s) return 'Slide ' + (idx + 1);
    var h = s.querySelector('h1, h2, .opening-kicker');
    if (h) return (h.textContent || '').trim();
    return s.getAttribute('data-title') || ('Slide ' + (idx + 1));
  }

  function updateNotesDrawer() {
    if (!notesDrawer || !notesDrawerBody) return;
    var num = String(current + 1);
    if (num.length < 2) num = '0' + num;
    if (notesDrawerMeta) {
      notesDrawerMeta.textContent = 'SLIDE #' + num + ' / ' + total + ' · ' + getSlideTitle(current);
    }
    notesDrawerBody.textContent = getSlideNotes(current) || '발표자 노트가 없습니다.';
  }

  function updateOverviewCurrent() {
    if (!overviewGrid) return;
    var items = overviewGrid.querySelectorAll('.tga-overview-item');
    for (var i = 0; i < items.length; i++) {
      items[i].classList.toggle('current', i === current);
    }
  }

  function buildOverview() {
    if (overviewBuilt || !overviewGrid) return;
    overviewBuilt = true;
    var frag = document.createDocumentFragment();
    for (var i = 0; i < total; i++) {
      (function (idx) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'tga-overview-item' + (idx === current ? ' current' : '');
        btn.setAttribute('data-slide-idx', String(idx));

        var thumb = document.createElement('div');
        thumb.className = 'tga-overview-thumb';

        var inner = document.createElement('div');
        inner.className = 'tga-overview-thumb-inner';
        var clone = slides[idx].cloneNode(true);
        clone.classList.add('active');
        var aside = clone.querySelector('aside.notes');
        if (aside && aside.parentNode) aside.parentNode.removeChild(aside);
        inner.appendChild(clone);
        thumb.appendChild(inner);

        var label = document.createElement('div');
        label.className = 'tga-overview-label';
        var nStr = (idx + 1 < 10 ? '0' : '') + (idx + 1);
        label.textContent = '#' + nStr + ' · ' + getSlideTitle(idx);

        btn.appendChild(thumb);
        btn.appendChild(label);
        btn.addEventListener('click', function () {
          goTo(idx);
          toggleOverview(false);
        });
        frag.appendChild(btn);
      })(i);
    }
    overviewGrid.appendChild(frag);
    scaleOverviewThumbs();
  }

  function scaleOverviewThumbs() {
    if (!overviewGrid) return;
    var thumbs = overviewGrid.querySelectorAll('.tga-overview-thumb');
    for (var i = 0; i < thumbs.length; i++) {
      var w = thumbs[i].clientWidth;
      if (w > 0) {
        var inner = thumbs[i].firstElementChild;
        if (inner) {
          inner.style.transform = 'scale(' + (w / STAGE_W).toFixed(5) + ')';
        }
      }
    }
  }

  function toggleOverview(forceState) {
    if (!overviewEl) return;
    var open = typeof forceState === 'boolean' ? forceState : !overviewEl.classList.contains('open');
    if (open) {
      buildOverview();
      overviewEl.classList.add('open');
      updateOverviewCurrent();
      requestAnimationFrame(scaleOverviewThumbs);
    } else {
      overviewEl.classList.remove('open');
    }
  }

  function toggleNotes(forceState) {
    if (!notesDrawer) return;
    var open = typeof forceState === 'boolean' ? forceState : !notesDrawer.classList.contains('open');
    if (open) {
      updateNotesDrawer();
      notesDrawer.classList.add('open');
    } else {
      notesDrawer.classList.remove('open');
    }
  }

  function toggleFullscreen() {
    try {
      if (!document.fullscreenElement) {
        if (document.documentElement.requestFullscreen) {
          document.documentElement.requestFullscreen();
        }
      } else if (document.exitFullscreen) {
        document.exitFullscreen();
      }
    } catch (_) {
      // Ignore fullscreen denial in automated headless runs
    }
  }

  function syncHash(idx) {
    var targetHash = '#' + (idx + 1);
    if (window.location.hash !== targetHash) {
      try {
        history.replaceState(null, '', targetHash);
      } catch (_) {
        window.location.hash = targetHash;
      }
    }
  }

  function syncPresenter() {
    if (presenterWin && !presenterWin.closed && typeof presenterWin.__tgaPresenterSync === 'function') {
      try {
        presenterWin.__tgaPresenterSync(current);
      } catch (_) {
        // Ignore if popup is still initializing
      }
    }
  }

  function goTo(idx) {
    var target = clampIndex(Number(idx) || 0);
    for (var i = 0; i < total; i++) {
      slides[i].classList.toggle('active', i === target);
    }
    current = target;
    syncHash(target);
    updateNotesDrawer();
    updateOverviewCurrent();
    syncPresenter();
  }

  function next() {
    if (current < total - 1) goTo(current + 1);
  }

  function prev() {
    if (current > 0) goTo(current - 1);
  }

  function collectHeadStylesHtml() {
    var parts = [];
    if (window.location.protocol !== 'file:') {
      parts.push('<base href="' + window.location.href.replace(/"/g, '&quot;') + '"/>');
    }
    var headNodes = document.head.querySelectorAll('style, link[rel="stylesheet"]');
    for (var i = 0; i < headNodes.length; i++) {
      var node = headNodes[i];
      if (node.tagName.toLowerCase() === 'style') {
        parts.push('<style>' + node.textContent + '</style>');
      } else if (node.tagName.toLowerCase() === 'link') {
        parts.push('<link rel="stylesheet" href="' + node.href.replace(/"/g, '&quot;') + '"/>');
      }
    }
    return parts.join('\n');
  }

  function openPresenter() {
    if (presenterWin && !presenterWin.closed) {
      presenterWin.focus();
      syncPresenter();
      return;
    }

    var w = window.open('', 'tgaPresenter', 'width=1920,height=1080,resizable=yes,scrollbars=yes');
    if (!w) return;
    presenterWin = w;

    var headStyles = collectHeadStylesHtml();
    var html = [
      '<!DOCTYPE html>',
      '<html lang="ko">',
      '<head>',
      '<meta charset="utf-8"/>',
      '<title>TGA 2026 · Presenter View</title>',
      headStyles,
      '<style>',
      'html,body{margin:0!important;padding:0!important;width:100vw!important;height:100vh!important;overflow:hidden!important;background:#060b0f!important;color:#f4efe6;font-family:"SUIT",sans-serif;}',
      '.p-root{display:grid;grid-template-rows:auto minmax(0,1fr) minmax(200px,28vh);width:100vw;height:100vh;padding:16px 24px;gap:14px;box-sizing:border-box;background:#060b0f;}',
      '.p-bar{display:flex;align-items:center;justify-content:space-between;padding-bottom:10px;border-bottom:1px solid rgba(244,239,230,0.14);min-height:0;}',
      '.p-title{font-family:"Paperlogy","SUIT",sans-serif;font-size:22px;font-weight:800;color:#f0d79c;}',
      '.p-controls{display:flex;align-items:center;gap:12px;}',
      '.p-btn{background:#111b22;color:#f4efe6;border:1px solid rgba(214,177,104,0.45);border-radius:10px;padding:8px 18px;font-size:18px;font-weight:700;cursor:pointer;font-family:"SUIT",sans-serif;}',
      '.p-btn:hover{background:#1b2c36;}',
      '.p-timer{font-family:"Paperlogy","SUIT",sans-serif;font-size:22px;font-weight:800;color:#4ecae6;min-width:105px;text-align:center;}',
      '.p-previews{display:grid;grid-template-columns:1.45fr 0.85fr;gap:18px;min-height:0;min-width:0;}',
      '.p-panel{display:flex;flex-direction:column;gap:8px;min-height:0;min-width:0;}',
      '.p-panel-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-shrink:0;}',
      '.p-label{font-size:18px;font-weight:800;color:#d6b168;letter-spacing:0.04em;white-space:nowrap;flex-shrink:0;}',
      '.p-next-title{font-size:18px;font-weight:700;color:#c9d1d9;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
      '.p-preview-wrap{position:relative;flex:1;min-height:0;width:100%;background:#030608;border:1px solid rgba(214,177,104,0.45);border-radius:14px;overflow:hidden;}',
      '.p-preview-inner{position:absolute;left:50%;top:50%;width:1920px;height:1080px;transform-origin:center center;pointer-events:none;}',
      '.p-notes-box{background:#0b1217;border:1px solid rgba(214,177,104,0.35);border-radius:14px;padding:14px 20px;display:flex;flex-direction:column;gap:8px;min-height:0;overflow:hidden;}',
      '.p-notes-text{flex:1;min-height:0;overflow-y:auto;font-size:21px;line-height:1.55;color:#f4efe6;padding-right:8px;word-break:keep-all;}',
      '</style>',
      '</head>',
      '<body>',
      '<div class="p-root">',
      '  <div class="p-bar">',
      '    <div class="p-title" id="p-counter">SLIDE #01 / ' + total + '</div>',
      '    <div class="p-controls">',
      '      <span class="p-timer" id="p-timer">00:00:00</span>',
      '      <button type="button" class="p-btn" id="p-timer-reset">타이머 초기화</button>',
      '      <button type="button" class="p-btn" data-action="prev">← 이전</button>',
      '      <button type="button" class="p-btn" data-action="next">다음 →</button>',
      '    </div>',
      '  </div>',
      '  <div class="p-previews">',
      '    <div class="p-panel">',
      '      <div class="p-panel-head"><div class="p-label">CURRENT SLIDE</div></div>',
      '      <div class="p-preview-wrap" id="p-cur-wrap"><div class="p-preview-inner" id="p-cur-inner"></div></div>',
      '    </div>',
      '    <div class="p-panel">',
      '      <div class="p-panel-head"><div class="p-label">NEXT SLIDE</div><div class="p-next-title" id="p-next-meta"></div></div>',
      '      <div class="p-preview-wrap" id="p-next-wrap"><div class="p-preview-inner" id="p-next-inner"></div></div>',
      '    </div>',
      '  </div>',
      '  <div class="p-notes-box">',
      '    <div class="p-label">SPEAKER NOTES</div>',
      '    <div class="p-notes-text" id="p-notes"></div>',
      '  </div>',
      '</div>',
      '</body>',
      '</html>'
    ].join('\n');

    w.document.open();
    w.document.write(html);
    w.document.close();

    var startMs = Date.now();

    function formatElapsed(ms) {
      var sec = Math.floor(ms / 1000);
      var h = Math.floor(sec / 3600);
      var m = Math.floor((sec % 3600) / 60);
      var s = sec % 60;
      return (h < 10 ? '0' : '') + h + ':' + (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
    }

    function scalePopupBox(wrapId, innerId) {
      var wrap = w.document.getElementById(wrapId);
      var inner = w.document.getElementById(innerId);
      if (!wrap || !inner) return;
      var cw = wrap.clientWidth;
      var ch = wrap.clientHeight;
      if (cw > 0 && ch > 0) {
        var s = Math.min(cw / STAGE_W, ch / STAGE_H);
        inner.style.transform = 'translate(-50%, -50%) scale(' + s.toFixed(5) + ')';
      }
    }

    function rescaleAllPopupBoxes() {
      scalePopupBox('p-cur-wrap', 'p-cur-inner');
      scalePopupBox('p-next-wrap', 'p-next-inner');
    }

    function cloneSlideInto(targetId, idx) {
      var container = w.document.getElementById(targetId);
      if (!container) return;
      container.innerHTML = '';
      if (idx < 0 || idx >= total) {
        var endBox = w.document.createElement('div');
        endBox.style.cssText = 'width:1920px;height:1080px;display:flex;align-items:center;justify-content:center;background:#060b0f;color:#99a6b2;font-size:48px;font-weight:800;';
        endBox.textContent = 'END OF PRESENTATION';
        container.appendChild(endBox);
        return;
      }
      var cloned = w.document.importNode(slides[idx], true);
      cloned.classList.add('active');
      var aside = cloned.querySelector('aside.notes');
      if (aside && aside.parentNode) aside.parentNode.removeChild(aside);
      container.appendChild(cloned);
    }

    w.__tgaPresenterSync = function (idx) {
      var safeIdx = clampIndex(idx);
      var counterEl = w.document.getElementById('p-counter');
      var notesEl = w.document.getElementById('p-notes');
      var nextMetaEl = w.document.getElementById('p-next-meta');

      var nStr = (safeIdx + 1 < 10 ? '0' : '') + (safeIdx + 1);
      if (counterEl) counterEl.textContent = 'SLIDE #' + nStr + ' / ' + total;
      if (notesEl) notesEl.textContent = getSlideNotes(safeIdx) || '발표자 노트가 없습니다.';

      cloneSlideInto('p-cur-inner', safeIdx);
      cloneSlideInto('p-next-inner', safeIdx + 1);

      if (nextMetaEl) {
        if (safeIdx + 1 < total) {
          var nextNum = (safeIdx + 2 < 10 ? '0' : '') + (safeIdx + 2);
          nextMetaEl.textContent = '다음 #' + nextNum + ' · ' + getSlideTitle(safeIdx + 1);
        } else {
          nextMetaEl.textContent = '마지막 슬라이드입니다.';
        }
      }

      rescaleAllPopupBoxes();
    };

    if (typeof w.ResizeObserver === 'function') {
      var ro = new w.ResizeObserver(function () {
        rescaleAllPopupBoxes();
      });
      var cwEl = w.document.getElementById('p-cur-wrap');
      var nwEl = w.document.getElementById('p-next-wrap');
      if (cwEl) ro.observe(cwEl);
      if (nwEl) ro.observe(nwEl);
    }

    var prevBtn = w.document.querySelector('[data-action="prev"]');
    var nextBtn = w.document.querySelector('[data-action="next"]');
    var resetBtn = w.document.getElementById('p-timer-reset');

    if (prevBtn) {
      prevBtn.addEventListener('click', function () {
        if (w.opener && w.opener.__TGA_DECK__) w.opener.__TGA_DECK__.prev();
      });
    }
    if (nextBtn) {
      nextBtn.addEventListener('click', function () {
        if (w.opener && w.opener.__TGA_DECK__) w.opener.__TGA_DECK__.next();
      });
    }
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        startMs = Date.now();
        var tEl = w.document.getElementById('p-timer');
        if (tEl) tEl.textContent = '00:00:00';
      });
    }

    w.addEventListener('keydown', function (ev) {
      if (!w.opener || !w.opener.__TGA_DECK__) return;
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown' || ev.key === ' ' || ev.key === 'PageDown') {
        ev.preventDefault();
        w.opener.__TGA_DECK__.next();
      } else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp' || ev.key === 'PageUp') {
        ev.preventDefault();
        w.opener.__TGA_DECK__.prev();
      }
    });

    w.addEventListener('resize', rescaleAllPopupBoxes);

    var timerInterval = w.setInterval(function () {
      if (w.closed) {
        w.clearInterval(timerInterval);
        return;
      }
      var tEl = w.document.getElementById('p-timer');
      if (tEl) tEl.textContent = formatElapsed(Date.now() - startMs);
    }, 500);

    w.__tgaPresenterSync(current);
    w.requestAnimationFrame(rescaleAllPopupBoxes);
    w.setTimeout(function () {
      if (!w.closed) rescaleAllPopupBoxes();
    }, 80);
  }

  function handleKeyDown(ev) {
    if (ev.altKey || ev.ctrlKey || ev.metaKey) return;
    var tag = ev.target && ev.target.tagName ? ev.target.tagName.toLowerCase() : '';
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

    var key = ev.key;
    if (key === 'ArrowRight' || key === 'ArrowDown' || key === ' ' || key === 'PageDown') {
      ev.preventDefault();
      next();
    } else if (key === 'ArrowLeft' || key === 'ArrowUp' || key === 'PageUp') {
      ev.preventDefault();
      prev();
    } else if (key === 'Home') {
      ev.preventDefault();
      goTo(0);
    } else if (key === 'End') {
      ev.preventDefault();
      goTo(total - 1);
    } else if (key === 'o' || key === 'O') {
      ev.preventDefault();
      toggleOverview();
    } else if (key === 'n' || key === 'N') {
      ev.preventDefault();
      toggleNotes();
    } else if (key === 'f' || key === 'F') {
      ev.preventDefault();
      toggleFullscreen();
    } else if (key === 's' || key === 'S') {
      ev.preventDefault();
      openPresenter();
    } else if (key === 'Escape') {
      if (overviewEl && overviewEl.classList.contains('open')) {
        ev.preventDefault();
        toggleOverview(false);
      } else if (notesDrawer && notesDrawer.classList.contains('open')) {
        ev.preventDefault();
        toggleNotes(false);
      }
    }
  }

  function parseInitialSlide() {
    var m = /^#(\d+)$/.exec(window.location.hash || '');
    if (m) {
      var n = parseInt(m[1], 10);
      if (n >= 1 && n <= total) return n - 1;
    }
    return 0;
  }

  if (overviewCloseBtn) {
    overviewCloseBtn.addEventListener('click', function () {
      toggleOverview(false);
    });
  }

  window.addEventListener('resize', function () {
    scaleStage();
    if (overviewEl && overviewEl.classList.contains('open')) {
      scaleOverviewThumbs();
    }
  });

  window.addEventListener('hashchange', function () {
    var idx = parseInitialSlide();
    if (idx !== current) goTo(idx);
  });

  document.addEventListener('keydown', handleKeyDown);

  window.__TGA_DECK__ = {
    goTo: goTo,
    next: next,
    prev: prev,
    openPresenter: openPresenter,
    toggleOverview: toggleOverview,
    toggleNotes: toggleNotes,
    get current() { return current; },
    get total() { return total; }
  };

  scaleStage();
  goTo(parseInitialSlide());
})();
