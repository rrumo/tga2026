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
  var currentStageScale = 1;

  /* ---- Inline Editor State (Toggle with 'E') ---- */
  var STORAGE_KEY = 'tga2026_v2_edits_v1';
  var editMode = false;
  var selectedEl = null;
  var hoveredEl = null;
  var editingTextEl = null;
  var editBar = null;
  var editToast = null;
  var editToastTimer = null;
  var undoStacks = {};
  var originalSlidesHtml = [];
  var dragState = null;

  for (var initIdx = 0; initIdx < total; initIdx++) {
    originalSlidesHtml.push(slides[initIdx].innerHTML);
  }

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
    currentStageScale = scale > 0 ? scale : 1;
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
    overviewGrid.innerHTML = '';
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

  /* ============================================================
     INLINE ELEMENT & TEXT EDITOR (Press 'E' to toggle)
     - Single click: select element (drag to move, +/- scale, A-/A+ font, Del)
     - Double click: inline text edit (contenteditable)
     - Auto-saves edits per slide to localStorage
     - Export standalone HTML with all edits baked in
     ============================================================ */
  function showToast(msg) {
    if (!editToast) {
      editToast = document.createElement('div');
      editToast.className = 'tga-edit-toast';
      document.body.appendChild(editToast);
    }
    editToast.textContent = msg;
    editToast.classList.add('show');
    if (editToastTimer) clearTimeout(editToastTimer);
    editToastTimer = setTimeout(function () {
      if (editToast) editToast.classList.remove('show');
    }, 1800);
  }

  function loadSavedEdits() {
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      var map = JSON.parse(raw);
      if (!map || typeof map !== 'object') return;
      for (var k in map) {
        if (!Object.prototype.hasOwnProperty.call(map, k)) continue;
        var idx = parseInt(k, 10);
        if (!isNaN(idx) && idx >= 0 && idx < total && typeof map[k] === 'string') {
          slides[idx].innerHTML = map[k];
        }
      }
    } catch (_) {
      // Ignore storage errors (e.g. strict file:// privacy settings)
    }
  }

  function getCleanSlideInnerHtml(idx) {
    var clone = slides[idx].cloneNode(true);
    var marked = clone.querySelectorAll('.tga-edit-selected, .tga-edit-hover, [contenteditable]');
    for (var i = 0; i < marked.length; i++) {
      marked[i].classList.remove('tga-edit-selected', 'tga-edit-hover');
      marked[i].removeAttribute('contenteditable');
    }
    return clone.innerHTML;
  }

  function saveSlideEdit(idx) {
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      var map = raw ? JSON.parse(raw) : {};
      if (!map || typeof map !== 'object') map = {};
      var html = getCleanSlideInnerHtml(idx);
      if (html === originalSlidesHtml[idx]) {
        delete map[String(idx)];
      } else {
        map[String(idx)] = html;
      }
      if (Object.keys(map).length === 0) {
        window.localStorage.removeItem(STORAGE_KEY);
      } else {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(map));
      }
    } catch (_) {
      // Ignore storage quota / restriction
    }
    overviewBuilt = false;
    syncPresenter();
  }

  function pushUndo(idx) {
    if (!undoStacks[idx]) undoStacks[idx] = [];
    var snap = getCleanSlideInnerHtml(idx);
    var st = undoStacks[idx];
    if (st.length === 0 || st[st.length - 1] !== snap) {
      st.push(snap);
      if (st.length > 30) st.shift();
    }
  }

  function clearSelection() {
    stopTextEditing();
    if (selectedEl) {
      selectedEl.classList.remove('tga-edit-selected');
      selectedEl = null;
    }
    if (hoveredEl) {
      hoveredEl.classList.remove('tga-edit-hover');
      hoveredEl = null;
    }
  }

  function stopTextEditing() {
    if (editingTextEl) {
      editingTextEl.removeAttribute('contenteditable');
      editingTextEl = null;
      saveSlideEdit(current);
    }
  }

  function selectElement(el) {
    if (selectedEl === el) return;
    stopTextEditing();
    if (selectedEl) selectedEl.classList.remove('tga-edit-selected');
    selectedEl = el;
    if (selectedEl) {
      selectedEl.classList.remove('tga-edit-hover');
      selectedEl.classList.add('tga-edit-selected');
    }
  }

  function getEditableTarget(rawTarget) {
    var activeSlide = slides[current];
    if (!activeSlide || !rawTarget || !activeSlide.contains(rawTarget)) return null;
    if (rawTarget === activeSlide) return null;
    if (rawTarget.classList && rawTarget.classList.contains('tga-backdrop')) return null;
    if (rawTarget.closest && rawTarget.closest('aside.notes')) return null;
    return rawTarget;
  }

  function applyElementTransform(el, dx, dy, sc) {
    el.setAttribute('data-tga-dx', String(Math.round(dx)));
    el.setAttribute('data-tga-dy', String(Math.round(dy)));
    el.setAttribute('data-tga-sc', sc.toFixed(3));
    el.style.transform = 'translate(' + Math.round(dx) + 'px, ' + Math.round(dy) + 'px) scale(' + sc.toFixed(3) + ')';
  }

  function readElementTransform(el) {
    return {
      dx: parseFloat(el.getAttribute('data-tga-dx') || '0') || 0,
      dy: parseFloat(el.getAttribute('data-tga-dy') || '0') || 0,
      sc: parseFloat(el.getAttribute('data-tga-sc') || '1') || 1
    };
  }

  function adjustFontSize(delta) {
    if (!selectedEl) {
      showToast('먼저 요소를 클릭해 선택해줘');
      return;
    }
    pushUndo(current);
    var cs = window.getComputedStyle(selectedEl);
    var cur = parseFloat(cs.fontSize) || 24;
    var nextSize = Math.max(12, Math.min(180, Math.round(cur + delta)));
    selectedEl.style.fontSize = nextSize + 'px';
    saveSlideEdit(current);
    showToast('글자 크기: ' + nextSize + 'px');
  }

  function adjustScale(factorDelta) {
    if (!selectedEl) {
      showToast('먼저 요소를 클릭해 선택해줘');
      return;
    }
    pushUndo(current);
    var t = readElementTransform(selectedEl);
    var nextSc = Math.max(0.25, Math.min(3.0, t.sc + factorDelta));
    applyElementTransform(selectedEl, t.dx, t.dy, nextSc);
    saveSlideEdit(current);
    showToast('요소 크기: ' + Math.round(nextSc * 100) + '%');
  }

  function deleteSelected() {
    if (!selectedEl) {
      showToast('먼저 삭제할 요소를 선택해줘');
      return;
    }
    var target = selectedEl;
    pushUndo(current);
    clearSelection();
    if (target.parentNode) target.parentNode.removeChild(target);
    saveSlideEdit(current);
    showToast('요소 삭제됨 (Ctrl+Z 되돌리기)');
  }

  function resetSelectedTransform() {
    if (!selectedEl) {
      showToast('먼저 요소를 선택해줘');
      return;
    }
    pushUndo(current);
    selectedEl.removeAttribute('data-tga-dx');
    selectedEl.removeAttribute('data-tga-dy');
    selectedEl.removeAttribute('data-tga-sc');
    selectedEl.style.transform = '';
    selectedEl.style.fontSize = '';
    saveSlideEdit(current);
    showToast('선택 요소 위치/크기 초기화됨');
  }

  function addFreeText() {
    var activeSlide = slides[current];
    if (!activeSlide) return;
    pushUndo(current);
    var box = document.createElement('div');
    box.className = 'tga-free-text';
    box.textContent = '새 텍스트 (더블클릭해 수정)';
    applyElementTransform(box, -120, -40, 1);
    activeSlide.appendChild(box);
    selectElement(box);
    startTextEditing(box, true);
    saveSlideEdit(current);
  }

  function startTextEditing(el, skipUndo) {
    if (!el) return;
    if (el.tagName && el.tagName.toLowerCase() === 'img') {
      showToast('이미지는 드래그로 이동하거나 확대/축소할 수 있어');
      return;
    }
    if (!skipUndo) pushUndo(current);
    editingTextEl = el;
    el.setAttribute('contenteditable', 'true');
    el.focus();
  }

  function undoCurrentSlide() {
    var st = undoStacks[current];
    if (!st || st.length === 0) {
      showToast('되돌릴 작업이 없어');
      return;
    }
    clearSelection();
    slides[current].innerHTML = st.pop();
    saveSlideEdit(current);
    showToast('실행 취소됨');
  }

  function resetCurrentSlide() {
    pushUndo(current);
    clearSelection();
    slides[current].innerHTML = originalSlidesHtml[current];
    saveSlideEdit(current);
    showToast('현재 슬라이드 원본 복구됨');
  }

  function exportEditedHtml() {
    stopTextEditing();
    var wasEditing = editMode;
    if (wasEditing) {
      clearSelection();
      document.body.classList.remove('tga-editing');
    }
    var docClone = document.documentElement.cloneNode(true);
    var bar = docClone.querySelector('#tga-edit-bar');
    if (bar && bar.parentNode) bar.parentNode.removeChild(bar);
    var toast = docClone.querySelector('.tga-edit-toast');
    if (toast && toast.parentNode) toast.parentNode.removeChild(toast);
    var ov = docClone.querySelector('#tga-overview');
    if (ov) {
      ov.classList.remove('open');
      var og = ov.querySelector('#tga-overview-grid');
      if (og) og.innerHTML = '';
    }
    var nd = docClone.querySelector('#tga-notes-drawer');
    if (nd) nd.classList.remove('open');
    var marked = docClone.querySelectorAll('.tga-edit-selected, .tga-edit-hover, [contenteditable]');
    for (var i = 0; i < marked.length; i++) {
      marked[i].classList.remove('tga-edit-selected', 'tga-edit-hover');
      marked[i].removeAttribute('contenteditable');
    }
    var outHtml = '<!DOCTYPE html>\n' + docClone.outerHTML;
    if (wasEditing) {
      document.body.classList.add('tga-editing');
    }
    var blob = new Blob([outHtml], { type: 'text/html;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'TGA-2026-v2-edited.html';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
    showToast('편집본 HTML 다운로드됨 (TGA-2026-v2-edited.html)');
  }

  function ensureEditBar() {
    if (editBar) return;
    editBar = document.createElement('div');
    editBar.id = 'tga-edit-bar';
    editBar.className = 'tga-edit-bar';
    editBar.innerHTML = [
      '<span class="tga-edit-pill" id="tga-edit-slide-pill">편집 #01</span>',
      '<span class="tga-edit-hint">클릭=선택/드래그 · 더블클릭=텍스트</span>',
      '<span class="tga-edit-sep"></span>',
      '<button type="button" class="tga-edit-btn" data-ed="font-minus" title="글자 작게">A-</button>',
      '<button type="button" class="tga-edit-btn" data-ed="font-plus" title="글자 크게">A+</button>',
      '<button type="button" class="tga-edit-btn" data-ed="scale-minus" title="요소 축소">축소</button>',
      '<button type="button" class="tga-edit-btn" data-ed="scale-plus" title="요소 확대">확대</button>',
      '<button type="button" class="tga-edit-btn" data-ed="add-text" title="새 텍스트 박스 추가">+ 텍스트</button>',
      '<button type="button" class="tga-edit-btn" data-ed="reset-el" title="선택 요소 원위치">원위치</button>',
      '<button type="button" class="tga-edit-btn danger" data-ed="delete" title="선택 요소 삭제 (Del)">삭제</button>',
      '<span class="tga-edit-sep"></span>',
      '<button type="button" class="tga-edit-btn" data-ed="undo" title="실행 취소 (Ctrl+Z)">되돌리기</button>',
      '<button type="button" class="tga-edit-btn" data-ed="reset-slide" title="이 슬라이드 원본 복구">슬라이드 복구</button>',
      '<button type="button" class="tga-edit-btn primary" data-ed="export" title="수정 반영된 단독 HTML 파일 저장">HTML 저장</button>',
      '<button type="button" class="tga-edit-btn" data-ed="close" title="편집 종료 (E)">완료 (E)</button>'
    ].join('');
    document.body.appendChild(editBar);

    editBar.addEventListener('click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('[data-ed]') : null;
      if (!btn) return;
      ev.stopPropagation();
      var act = btn.getAttribute('data-ed');
      if (act === 'font-minus') adjustFontSize(-4);
      else if (act === 'font-plus') adjustFontSize(4);
      else if (act === 'scale-minus') adjustScale(-0.08);
      else if (act === 'scale-plus') adjustScale(0.08);
      else if (act === 'add-text') addFreeText();
      else if (act === 'reset-el') resetSelectedTransform();
      else if (act === 'delete') deleteSelected();
      else if (act === 'undo') undoCurrentSlide();
      else if (act === 'reset-slide') resetCurrentSlide();
      else if (act === 'export') exportEditedHtml();
      else if (act === 'close') toggleEditMode(false);
    });
  }

  function updateEditBarSlideLabel() {
    var pill = document.getElementById('tga-edit-slide-pill');
    if (pill) {
      var n = (current + 1 < 10 ? '0' : '') + (current + 1);
      pill.textContent = '편집 #' + n;
    }
  }

  function toggleEditMode(forceState) {
    var nextState = typeof forceState === 'boolean' ? forceState : !editMode;
    if (nextState === editMode) return;
    editMode = nextState;
    if (editMode) {
      ensureEditBar();
      toggleOverview(false);
      document.body.classList.add('tga-editing');
      updateEditBarSlideLabel();
      showToast('편집 모드 ON (클릭: 이동/크기 · 더블클릭: 텍스트 · E: 종료)');
    } else {
      clearSelection();
      document.body.classList.remove('tga-editing');
      showToast('편집 모드 OFF (변경 자동 저장됨)');
    }
  }

  if (stage) {
    stage.addEventListener('mousemove', function (ev) {
      if (!editMode) return;
      if (dragState) {
        var dx = dragState.startDx + (ev.clientX - dragState.startX) / currentStageScale;
        var dy = dragState.startDy + (ev.clientY - dragState.startY) / currentStageScale;
        if (!dragState.moved && (Math.abs(ev.clientX - dragState.startX) > 3 || Math.abs(ev.clientY - dragState.startY) > 3)) {
          dragState.moved = true;
          pushUndo(current);
        }
        if (dragState.moved) {
          applyElementTransform(dragState.el, dx, dy, dragState.sc);
        }
        return;
      }
      if (editingTextEl) return;
      var t = getEditableTarget(ev.target);
      if (hoveredEl && hoveredEl !== t) {
        hoveredEl.classList.remove('tga-edit-hover');
      }
      hoveredEl = (t && t !== selectedEl) ? t : null;
      if (hoveredEl) hoveredEl.classList.add('tga-edit-hover');
    });

    stage.addEventListener('mousedown', function (ev) {
      if (!editMode || ev.button !== 0) return;
      var t = getEditableTarget(ev.target);
      if (!t) {
        clearSelection();
        return;
      }
      if (editingTextEl && (editingTextEl === t || editingTextEl.contains(t))) {
        return;
      }
      selectElement(t);
      var tr = readElementTransform(t);
      dragState = {
        el: t,
        startX: ev.clientX,
        startY: ev.clientY,
        startDx: tr.dx,
        startDy: tr.dy,
        sc: tr.sc,
        moved: false
      };
      ev.preventDefault();
    });

    window.addEventListener('mouseup', function () {
      if (dragState) {
        var didMove = dragState.moved;
        dragState = null;
        if (didMove) saveSlideEdit(current);
      }
    });

    stage.addEventListener('dblclick', function (ev) {
      if (!editMode) return;
      var t = getEditableTarget(ev.target);
      if (!t) return;
      ev.preventDefault();
      ev.stopPropagation();
      selectElement(t);
      startTextEditing(t);
    });
  }

  function handleKeyDown(ev) {
    var tag = ev.target && ev.target.tagName ? ev.target.tagName.toLowerCase() : '';
    var isEditable = (tag === 'input' || tag === 'textarea' || tag === 'select' || (ev.target && ev.target.isContentEditable));

    if (editMode && (ev.ctrlKey || ev.metaKey) && (ev.key === 'z' || ev.key === 'Z') && !isEditable) {
      ev.preventDefault();
      undoCurrentSlide();
      return;
    }

    if (isEditable) {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        stopTextEditing();
      }
      return;
    }

    if (ev.altKey || ev.ctrlKey || ev.metaKey) return;

    var key = ev.key;
    if (key === 'e' || key === 'E') {
      ev.preventDefault();
      toggleEditMode();
      return;
    }

    if (editMode) {
      if (key === 'Delete' || key === 'Backspace') {
        if (selectedEl) {
          ev.preventDefault();
          deleteSelected();
          return;
        }
      } else if (key === 'Escape') {
        ev.preventDefault();
        if (selectedEl) clearSelection();
        else toggleEditMode(false);
        return;
      }
    }

    if (key === 'ArrowRight' || key === 'ArrowDown' || key === ' ' || key === 'PageDown') {
      ev.preventDefault();
      if (editMode) clearSelection();
      next();
      if (editMode) updateEditBarSlideLabel();
    } else if (key === 'ArrowLeft' || key === 'ArrowUp' || key === 'PageUp') {
      ev.preventDefault();
      if (editMode) clearSelection();
      prev();
      if (editMode) updateEditBarSlideLabel();
    } else if (key === 'Home') {
      ev.preventDefault();
      if (editMode) clearSelection();
      goTo(0);
      if (editMode) updateEditBarSlideLabel();
    } else if (key === 'End') {
      ev.preventDefault();
      if (editMode) clearSelection();
      goTo(total - 1);
      if (editMode) updateEditBarSlideLabel();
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
    toggleEditMode: toggleEditMode,
    exportEditedHtml: exportEditedHtml,
    get current() { return current; },
    get total() { return total; }
  };

  loadSavedEdits();
  scaleStage();
  goTo(parseInitialSlide());
})();
