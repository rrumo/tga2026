#!/usr/bin/env python3
"""
Black-Box Acceptance & Playwright Firefox 1920x1080 Verification Harness
for TGA 2026 v2 (SPEC.md §6).

Usage:
  python scripts/verify_firefox.py [--fast] [--target both|http|file]
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright

EXPECTED_SLIDES = 34
MAX_FONT_TOTAL_BYTES = int(1.2 * 1024 * 1024)  # 1.2 MB
MAX_STANDALONE_BYTES = int(4.5 * 1024 * 1024)  # 4.5 MB
WARN_STANDALONE_BYTES = 4_500_000
MIN_HERO_W = 480
MIN_HERO_H = 220
MIN_HERO_KB = 12.0
MIN_HERO_STD = 18.0
HARD_MIN_FONT_PX = 18.0
BODY_MIN_FONT_PX = 20.0
VIEWPORT_W = 1920
VIEWPORT_H = 1080

PLACEHOLDER_PATTERNS = [
    re.compile(r"\bplaceholder\b", re.I),
    re.compile(r"\btbd\b", re.I),
    re.compile(r"text[\s_-]?box", re.I),
    re.compile(r"throne\s+and\s+liberty", re.I),
    re.compile(r"2429640"),
]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def start_http_server(root: Path) -> tuple[ThreadingHTTPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def extract_font_face_blocks(css_or_html: str) -> list[str]:
    return re.findall(r"@font-face\s*\{[^}]*\}", css_or_html, flags=re.I | re.S)


def check_static_and_integrity(root: Path, target: str) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    details: dict[str, Any] = {}

    # 1. assets/manifest.json
    manifest_path = root / "assets" / "manifest.json"
    if not manifest_path.exists():
        errors.append("Missing assets/manifest.json")
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in assets/manifest.json: {exc}")
            manifest = {}

        m_errors = manifest.get("errors", None)
        if m_errors is None:
            errors.append("assets/manifest.json missing 'errors' field")
        elif len(m_errors) > 0:
            errors.append(f"assets/manifest.json has {len(m_errors)} errors: {m_errors[:5]}")

        manifest_text = json.dumps(manifest, ensure_ascii=False)
        for pat in PLACEHOLDER_PATTERNS:
            if pat.search(manifest_text):
                errors.append(f"assets/manifest.json contains forbidden/stale marker matching /{pat.pattern}/")

        # Validate hero/asset entries if present in manifest
        assets_entries: list[tuple[str, dict[str, Any]]] = []
        if isinstance(manifest.get("assets"), dict):
            for k, v in manifest["assets"].items():
                if isinstance(v, dict):
                    assets_entries.append((k, v))
        elif isinstance(manifest.get("items"), dict):
            for k, v in manifest["items"].items():
                if isinstance(v, dict):
                    assets_entries.append((k, v))
        else:
            for section_key in ("heroes", "logos", "portraits", "brand", "fonts"):
                sec = manifest.get(section_key)
                if isinstance(sec, dict):
                    for k, v in sec.items():
                        if isinstance(v, dict):
                            assets_entries.append((f"{section_key}/{k}", v))

        nakwon_checked = False
        for key, meta in assets_entries:
            rel_path = meta.get("path") or meta.get("file")
            if rel_path:
                full = root / rel_path
                if not full.exists():
                    errors.append(f"Manifest asset missing on disk: {rel_path}")
            is_hero = "heroes/" in key or (rel_path and "heroes/" in str(rel_path).replace("\\", "/"))
            if is_hero:
                w = meta.get("w") or meta.get("width")
                h = meta.get("h") or meta.get("height")
                kb = meta.get("kb") or meta.get("size_kb")
                std = meta.get("std") or meta.get("rgb_std")
                if w is not None and w < MIN_HERO_W:
                    errors.append(f"Hero {key} width {w} < {MIN_HERO_W}")
                if h is not None and h < MIN_HERO_H:
                    errors.append(f"Hero {key} height {h} < {MIN_HERO_H}")
                if kb is not None and kb < MIN_HERO_KB:
                    errors.append(f"Hero {key} size {kb} KB < {MIN_HERO_KB} KB")
                if std is not None and std < MIN_HERO_STD:
                    errors.append(f"Hero {key} rgb_std {std} < {MIN_HERO_STD}")
            if "nakwon" in key.lower() or (rel_path and "nakwon" in str(rel_path).lower()):
                nakwon_checked = True
                meta_str = json.dumps(meta, ensure_ascii=False).lower()
                if "throne and liberty" in meta_str or "2429640" in meta_str:
                    errors.append("nakwon.webp manifest metadata still references Throne and Liberty / 2429640")

        details["manifest_entries_checked"] = len(assets_entries)
        details["nakwon_in_manifest"] = nakwon_checked

    # 2. assets/fonts/*.woff2
    fonts_dir = root / "assets" / "fonts"
    woff2_files = sorted(fonts_dir.glob("*.woff2")) if fonts_dir.exists() else []
    font_total_bytes = sum(f.stat().st_size for f in woff2_files)
    details["woff2_files"] = [{"name": f.name, "bytes": f.stat().st_size} for f in woff2_files]
    details["woff2_total_bytes"] = font_total_bytes
    if not woff2_files:
        errors.append("No .woff2 font files found under assets/fonts/")
    else:
        for f in woff2_files:
            if f.stat().st_size == 0:
                errors.append(f"Empty font file: assets/fonts/{f.name}")
        if font_total_bytes > MAX_FONT_TOTAL_BYTES:
            errors.append(
                f"Total assets/fonts/*.woff2 size {font_total_bytes / (1024*1024):.2f} MB exceeds 1.20 MB budget"
            )

    # 3. Script cue check: TGA-2026-v2-대본.md
    script_path = root / "TGA-2026-v2-대본.md"
    if not script_path.exists():
        errors.append("Missing TGA-2026-v2-대본.md")
    else:
        script_text = script_path.read_text(encoding="utf-8")
        cues = [int(m) for m in re.findall(r"\[슬라이드\s*#(\d{2})\]", script_text)]
        expected_cues = list(range(1, EXPECTED_SLIDES + 1))
        details["script_cues_count"] = len(cues)
        if cues != expected_cues:
            missing = sorted(set(expected_cues) - set(cues))
            extra = sorted(set(cues) - set(expected_cues))
            errors.append(
                f"TGA-2026-v2-대본.md slide cues mismatch (count={len(cues)}, missing={missing}, extra={extra}, in_order={cues == sorted(cues)})"
            )

    # 4. index.html + engine CSS @font-face / CDN checks (when http or both)
    if target in ("both", "http"):
        index_path = root / "index.html"
        if not index_path.exists():
            errors.append("Missing index.html")
        else:
            idx_html = index_path.read_text(encoding="utf-8")
            slides_in_idx = len(re.findall(r"<section\b[^>]*class=[\"'][^\"']*\b(?:tga-)?slide\b", idx_html, re.I))
            notes_in_idx = len(re.findall(r"<aside\b[^>]*class=[\"'][^\"']*\bnotes\b", idx_html, re.I))
            details["index_slides"] = slides_in_idx
            details["index_notes"] = notes_in_idx
            if slides_in_idx != EXPECTED_SLIDES:
                errors.append(f"index.html has {slides_in_idx} <section class='slide'> elements (expected {EXPECTED_SLIDES})")
            if notes_in_idx != EXPECTED_SLIDES:
                errors.append(f"index.html has {notes_in_idx} <aside class='notes'> elements (expected {EXPECTED_SLIDES})")

            ext_links = re.findall(r"<link\b[^>]*href=[\"']https?://[^\"']+[\"'][^>]*>", idx_html, re.I)
            if ext_links:
                errors.append(f"index.html has external http(s) <link> tags: {ext_links[:3]}")

            for block in extract_font_face_blocks(idx_html):
                if re.search(r"\blocal\s*\(", block, re.I):
                    errors.append("index.html @font-face contains forbidden local() directive")
                    break

        css_path = root / "src" / "engine" / "tga-deck.css"
        if css_path.exists():
            css_text = css_path.read_text(encoding="utf-8")
            for block in extract_font_face_blocks(css_text):
                if re.search(r"\blocal\s*\(", block, re.I):
                    errors.append("src/engine/tga-deck.css @font-face contains forbidden local() directive")
                    break
            if re.search(r"@import\s+url\([\"']?https?://", css_text, re.I):
                errors.append("src/engine/tga-deck.css contains external @import url(http...)")

    # 5. Standalone TGA-2026-v2.html checks (when file or both)
    if target in ("both", "file"):
        standalone_path = root / "TGA-2026-v2.html"
        if not standalone_path.exists():
            errors.append("Missing standalone TGA-2026-v2.html")
        else:
            st_bytes = standalone_path.stat().st_size
            details["standalone_bytes"] = st_bytes
            details["standalone_mb"] = round(st_bytes / (1024 * 1024), 3)
            if st_bytes > MAX_STANDALONE_BYTES:
                errors.append(
                    f"TGA-2026-v2.html size {st_bytes / (1024*1024):.2f} MB exceeds 4.50 MB limit"
                )
            elif st_bytes > WARN_STANDALONE_BYTES:
                warnings.append(
                    f"TGA-2026-v2.html size {st_bytes / 1_000_000:.2f} MB approaches 4.5 MB ceiling"
                )

            st_html = standalone_path.read_text(encoding="utf-8")
            un_inlined_assets = re.findall(
                r"""(?:src|href)\s*=\s*["']assets/[^"']+["']|url\(\s*["']?assets/[^)"']+["']?\s*\)""",
                st_html,
                flags=re.I,
            )
            details["standalone_uninlined_assets"] = len(un_inlined_assets)
            if un_inlined_assets:
                errors.append(
                    f"TGA-2026-v2.html has {len(un_inlined_assets)} un-inlined assets/ references: {un_inlined_assets[:5]}"
                )

            ext_links = re.findall(r"<link\b[^>]*href=[\"']https?://[^\"']+[\"'][^>]*>", st_html, re.I)
            details["standalone_external_links"] = len(ext_links)
            if ext_links:
                errors.append(f"TGA-2026-v2.html has {len(ext_links)} external http(s) <link> tags: {ext_links[:3]}")

            ext_imports = re.findall(r"@import\s+url\([\"']?https?://[^)]+\)", st_html, re.I)
            if ext_imports:
                errors.append(f"TGA-2026-v2.html has external @import URLs: {ext_imports[:3]}")

            local_directives = 0
            for block in extract_font_face_blocks(st_html):
                if re.search(r"\blocal\s*\(", block, re.I):
                    local_directives += 1
            details["standalone_font_face_local_count"] = local_directives
            if local_directives > 0:
                errors.append(f"TGA-2026-v2.html has {local_directives} @font-face blocks using forbidden local()")

            slides_in_st = len(re.findall(r"<section\b[^>]*class=[\"'][^\"']*\b(?:tga-)?slide\b", st_html, re.I))
            notes_in_st = len(re.findall(r"<aside\b[^>]*class=[\"'][^\"']*\bnotes\b", st_html, re.I))
            details["standalone_slides"] = slides_in_st
            details["standalone_notes"] = notes_in_st
            if slides_in_st != EXPECTED_SLIDES:
                errors.append(f"TGA-2026-v2.html has {slides_in_st} <section class='slide'> elements (expected {EXPECTED_SLIDES})")
            if notes_in_st != EXPECTED_SLIDES:
                errors.append(f"TGA-2026-v2.html has {notes_in_st} <aside class='notes'> elements (expected {EXPECTED_SLIDES})")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "details": details,
    }


AUDIT_SLIDE_JS = r"""
(args) => {
  const { hardMinPx, bodyMinPx, viewportW, viewportH } = args;
  const stage = document.querySelector('.tga-stage') || document.body;
  const activeSlide =
    document.querySelector('.tga-slide.active') ||
    document.querySelector('section.slide.active') ||
    document.querySelector('.slide.active');

  if (!activeSlide) {
    return { error: 'No active slide element found (.tga-slide.active / section.slide.active)' };
  }

  const stageRect = stage.getBoundingClientRect();
  const slideRect = activeSlide.getBoundingClientRect();

  // Scroll overflow check on unscaled layout dimensions vs 1920x1080
  const slideScrollW = activeSlide.scrollWidth;
  const slideScrollH = activeSlide.scrollHeight;
  const stageScrollW = stage.scrollWidth;
  const stageScrollH = stage.scrollHeight;

  // Visible images check
  const brokenImages = [];
  const imgCount = { total: 0, checked: 0 };
  for (const img of activeSlide.querySelectorAll('img')) {
    imgCount.total++;
    const cs = getComputedStyle(img);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    const r = img.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    imgCount.checked++;
    if (!img.complete || img.naturalWidth === 0) {
      brokenImages.push({
        alt: img.alt || '',
        src: (img.getAttribute('src') || '').slice(0, 120),
        complete: img.complete,
        naturalWidth: img.naturalWidth,
        naturalHeight: img.naturalHeight,
      });
    }
  }

  // Clipping check against [0, 0, viewportW, viewportH]
  const clipped = [];
  const checkEls = activeSlide.querySelectorAll('h1,h2,h3,h4,p,li,span,div,img,svg,article,header,figure,figcaption,a');
  for (const el of checkEls) {
    if (el.closest('aside.notes')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    // Skip pure backdrop layers intentionally styled full-bleed
    if (el.classList.contains('tga-backdrop') || el.getAttribute('aria-hidden') === 'true') continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (r.left < -1.5 || r.top < -1.5 || r.right > viewportW + 1.5 || r.bottom > viewportH + 1.5) {
      clipped.push({
        tag: el.tagName.toLowerCase(),
        cls: (typeof el.className === 'string' ? el.className : '').slice(0, 80),
        rect: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)],
        text: (el.innerText || '').trim().slice(0, 50),
      });
    }
  }

  // Font size check via TextNodes
  const smallTextHard = [];
  const smallTextBody = [];
  const walker = document.createTreeWalker(activeSlide, NodeFilter.SHOW_TEXT, null);
  let node;
  const seenParents = new Set();
  while ((node = walker.nextNode())) {
    const txt = (node.nodeValue || '').trim();
    if (!txt) continue;
    const parent = node.parentElement;
    if (!parent || seenParents.has(parent)) continue;
    if (parent.closest('aside.notes, script, style, svg')) continue;
    const cs = getComputedStyle(parent);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    const r = parent.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    seenParents.add(parent);

    const fs = parseFloat(cs.fontSize);
    const info = {
      fontSize: Math.round(fs * 10) / 10,
      tag: parent.tagName.toLowerCase(),
      cls: (typeof parent.className === 'string' ? parent.className : '').slice(0, 80),
      text: txt.slice(0, 60),
    };
    if (fs < hardMinPx - 0.05) {
      smallTextHard.push(info);
    } else if (fs < bodyMinPx - 0.05) {
      const isCompact = /badge|pill|tag|topbar|counter|meta|chip|tier/i.test(info.cls);
      const isBody = ['p', 'li', 'td', 'dd'].includes(info.tag) || /bullet|body|desc|keyword/i.test(info.cls);
      if (isBody || !isCompact) {
        smallTextBody.push(info);
      }
    }
  }

  const notesEl = activeSlide.querySelector('aside.notes');
  const notesText = notesEl ? (notesEl.textContent || '').trim() : '';

  return {
    slideScrollW,
    slideScrollH,
    stageScrollW,
    stageScrollH,
    slideRect: [Math.round(slideRect.left), Math.round(slideRect.top), Math.round(slideRect.right), Math.round(slideRect.bottom)],
    stageRect: [Math.round(stageRect.left), Math.round(stageRect.top), Math.round(stageRect.right), Math.round(stageRect.bottom)],
    imgCount,
    brokenImages,
    clipped: clipped.slice(0, 15),
    smallTextHard: smallTextHard.slice(0, 15),
    smallTextBody: smallTextBody.slice(0, 15),
    hasNotes: Boolean(notesEl && notesText.length > 0),
    notesLen: notesText.length,
  };
}
"""

FONT_AUDIT_JS = r"""
async () => {
  await document.fonts.ready;
  const faces = Array.from(document.fonts).map(f => ({
    family: f.family.replace(/["']/g, ''),
    weight: f.weight,
    style: f.style,
    status: f.status,
  }));
  const fontFaceSources = [];
  for (const sheet of Array.from(document.styleSheets)) {
    try {
      for (const rule of Array.from(sheet.cssRules || [])) {
        if (rule.type === CSSRule.FONT_FACE_RULE) {
          const src = rule.style.getPropertyValue('src') || '';
          fontFaceSources.push({
            family: (rule.style.getPropertyValue('font-family') || '').replace(/["']/g, ''),
            weight: rule.style.getPropertyValue('font-weight') || '',
            srcPreview: src.slice(0, 80),
            hasLocal: /\blocal\s*\(/i.test(src),
            hasWoff2: /woff2/i.test(src),
          });
        }
      }
    } catch (_) {
      // Cross-origin stylesheet if any
    }
  }
  return {
    status: document.fonts.status,
    faces,
    fontFaceSources,
  };
}
"""


def get_active_slide_index(page: Page) -> int | None:
    return page.evaluate(
        """() => {
          const slides = Array.from(document.querySelectorAll('.tga-slide, section.slide'));
          const idx = slides.findIndex(s => s.classList.contains('active'));
          return idx >= 0 ? idx + 1 : null;
        }"""
    )


def run_browser_target(
    playwright: Any,
    label: str,
    url: str,
    fast: bool,
    capture_slides: bool,
    capture_presenter: bool,
    capture_dir: Path,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    console_errors: list[str] = []
    page_errors: list[str] = []
    popup_console_errors: list[str] = []
    popup_page_errors: list[str] = []
    slide_results: list[dict[str, Any]] = []

    browser = playwright.firefox.launch(headless=True)
    context = browser.new_context(viewport={"width": VIEWPORT_W, "height": VIEWPORT_H})
    page = context.new_page()

    page.on("console", lambda msg: console_errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    try:
        page.goto(url, wait_until="load", timeout=30000)
        page.wait_for_timeout(300)

        # Slide count check
        total_slides = page.evaluate("() => document.querySelectorAll('.tga-slide, section.slide').length")
        if total_slides != EXPECTED_SLIDES:
            errors.append(f"[{label}] Expected {EXPECTED_SLIDES} slides in DOM, found {total_slides}")

        # Font audit
        font_info = page.evaluate(FONT_AUDIT_JS)
        if font_info.get("status") != "loaded":
            errors.append(f"[{label}] document.fonts.status is {font_info.get('status')!r}, expected 'loaded'")

        faces = font_info.get("faces", [])
        for ff in font_info.get("fontFaceSources", []):
            if ff.get("hasLocal"):
                errors.append(f"[{label}] Runtime @font-face for '{ff.get('family')}' contains forbidden local()")
            if not ff.get("hasWoff2"):
                errors.append(f"[{label}] Runtime @font-face for '{ff.get('family')}' does not reference woff2: {ff.get('srcPreview')}")
        for req_family in ("Paperlogy", "SUIT"):
            matching = [f for f in faces if req_family.lower() in f["family"].lower()]
            loaded = [f for f in matching if f["status"] == "loaded"]
            if not matching:
                errors.append(f"[{label}] Required font family '{req_family}' missing from document.fonts")
            elif not loaded:
                errors.append(f"[{label}] Font family '{req_family}' failed to load (statuses: {[f['status'] for f in matching]})")

        # Ensure we start at slide 1
        cur_idx = get_active_slide_index(page)
        if cur_idx != 1:
            page.evaluate("() => { if (window.__TGA_DECK__ && window.__TGA_DECK__.goTo) window.__TGA_DECK__.goTo(0); else location.hash = '#1'; }")
            page.wait_for_timeout(150)

        for idx in range(1, EXPECTED_SLIDES + 1):
            if idx > 1:
                page.keyboard.press("ArrowRight")
                page.wait_for_timeout(120)
                cur_idx = get_active_slide_index(page)
                if cur_idx != idx:
                    errors.append(f"[{label}] ArrowRight from slide {idx - 1} landed on slide {cur_idx} (expected {idx})")
                    # Fallback jump so remaining slides still get audited
                    page.evaluate(f"() => {{ if (window.__TGA_DECK__ && window.__TGA_DECK__.goTo) window.__TGA_DECK__.goTo({idx - 1}); else location.hash = '#{idx}'; }}")
                    page.wait_for_timeout(120)

            res = page.evaluate(
                AUDIT_SLIDE_JS,
                {
                    "hardMinPx": HARD_MIN_FONT_PX,
                    "bodyMinPx": BODY_MIN_FONT_PX,
                    "viewportW": VIEWPORT_W,
                    "viewportH": VIEWPORT_H,
                },
            )
            res["slide"] = idx
            slide_results.append(res)

            if "error" in res:
                errors.append(f"[{label}] Slide #{idx:02d}: {res['error']}")
                continue

            if res["brokenImages"]:
                errors.append(f"[{label}] Slide #{idx:02d}: {len(res['brokenImages'])} broken images: {res['brokenImages']}")

            if res["slideScrollH"] > VIEWPORT_H or res["stageScrollH"] > VIEWPORT_H:
                errors.append(
                    f"[{label}] Slide #{idx:02d}: vertical overflow (slideScrollH={res['slideScrollH']}, stageScrollH={res['stageScrollH']})"
                )
            if res["slideScrollW"] > VIEWPORT_W or res["stageScrollW"] > VIEWPORT_W:
                errors.append(
                    f"[{label}] Slide #{idx:02d}: horizontal overflow (slideScrollW={res['slideScrollW']}, stageScrollW={res['stageScrollW']})"
                )
            if res["clipped"]:
                errors.append(f"[{label}] Slide #{idx:02d}: {len(res['clipped'])} elements clipped outside 1920x1080: {res['clipped'][:3]}")

            if res["smallTextHard"]:
                errors.append(f"[{label}] Slide #{idx:02d}: text smaller than {HARD_MIN_FONT_PX}px: {res['smallTextHard'][:3]}")
            if res["smallTextBody"]:
                warnings.append(f"[{label}] Slide #{idx:02d}: body/non-badge text < {BODY_MIN_FONT_PX}px: {res['smallTextBody'][:3]}")
            if not res["hasNotes"]:
                errors.append(f"[{label}] Slide #{idx:02d}: missing or empty <aside class='notes'>")

            if capture_slides and not fast:
                out_png = capture_dir / f"slide_{idx:02d}.png"
                page.screenshot(path=str(out_png), full_page=False)

        # Reset to slide 1 for interactive shortcut & presenter checks
        page.evaluate("() => { if (window.__TGA_DECK__ && window.__TGA_DECK__.goTo) window.__TGA_DECK__.goTo(0); else location.hash = '#1'; }")
        page.wait_for_timeout(150)

        # Overview (O) check
        page.keyboard.press("o")
        page.wait_for_timeout(180)
        overview_open = page.evaluate(
            """() => {
              const ov = document.querySelector('.tga-overview, #tga-overview, [data-overview]');
              if (!ov) return { found: false, visible: false, count: 0 };
              const cs = getComputedStyle(ov);
              const visible = cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0;
              const count = ov.querySelectorAll('.tga-overview-item, .overview-item, [data-slide-idx], button, .tga-thumb').length;
              return { found: true, visible, count };
            }"""
        )
        if not (overview_open["found"] and overview_open["visible"] and overview_open["count"] >= EXPECTED_SLIDES):
            errors.append(f"[{label}] Overview (O) failed to open with 34 items: {overview_open}")

        page.keyboard.press("o")
        page.wait_for_timeout(150)
        overview_closed = page.evaluate(
            """() => {
              const ov = document.querySelector('.tga-overview, #tga-overview, [data-overview]');
              if (!ov) return true;
              const cs = getComputedStyle(ov);
              return cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0;
            }"""
        )
        if not overview_closed:
            errors.append(f"[{label}] Overview (O) failed to close on second 'O' press")

        # Notes drawer (N) check
        page.keyboard.press("n")
        page.wait_for_timeout(150)
        notes_open = page.evaluate(
            """() => {
              const dr = document.querySelector('.tga-notes-drawer, #tga-notes-drawer, [data-notes-drawer]');
              if (!dr) return { found: false, visible: false, len: 0 };
              const cs = getComputedStyle(dr);
              const visible = cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0;
              return { found: true, visible, len: (dr.innerText || '').trim().length };
            }"""
        )
        if not (notes_open["found"] and notes_open["visible"] and notes_open["len"] > 0):
            errors.append(f"[{label}] Notes drawer (N) failed to open with speaker notes: {notes_open}")

        page.keyboard.press("n")
        page.wait_for_timeout(120)
        notes_closed = page.evaluate(
            """() => {
              const dr = document.querySelector('.tga-notes-drawer, #tga-notes-drawer, [data-notes-drawer]');
              if (!dr) return true;
              const cs = getComputedStyle(dr);
              return cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0;
            }"""
        )
        if not notes_closed:
            errors.append(f"[{label}] Notes drawer (N) failed to close on second 'N' press")

        # Presenter popup (S) check
        presenter_info: dict[str, Any] = {}
        try:
            with page.expect_popup(timeout=5000) as popup_info:
                page.keyboard.press("s")
            popup = popup_info.value
            popup.on("console", lambda msg: popup_console_errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None)
            popup.on("pageerror", lambda err: popup_page_errors.append(str(err)))
            popup.wait_for_load_state("load")
            popup.wait_for_timeout(300)

            presenter_dom = popup.evaluate(
                """() => {
                  const hasSlidePreview = Boolean(document.querySelector('.tga-slide, section.slide'));
                  const iframes = document.querySelectorAll('iframe').length;
                  const bodyTextLen = (document.body.innerText || '').trim().length;
                  const nextBtn = Boolean(
                    document.querySelector('[data-action="next"], #btn-next, button.next') ||
                    Array.from(document.querySelectorAll('button')).find(b => /next|다음/i.test(b.innerText || ''))
                  );
                  return { hasSlidePreview, iframes, bodyTextLen, nextBtn };
                }"""
            )
            presenter_info["initial_dom"] = presenter_dom
            if presenter_dom["iframes"] > 0:
                errors.append(f"[{label}] Presenter popup uses <iframe> (violates file:// DOM-clone contract)")
            if not presenter_dom["hasSlidePreview"] or presenter_dom["bodyTextLen"] < 10:
                errors.append(f"[{label}] Presenter popup missing scaled slide preview or notes: {presenter_dom}")

            before_idx = get_active_slide_index(page)
            clicked = popup.evaluate(
                """() => {
                  const btn = document.querySelector('[data-action="next"], #btn-next, button.next') ||
                    Array.from(document.querySelectorAll('button')).find(b => /next|다음/i.test(b.innerText || ''));
                  if (!btn) return false;
                  btn.click();
                  return true;
                }"""
            )
            if not clicked:
                errors.append(f"[{label}] Presenter popup Next button not found")
            else:
                popup.wait_for_timeout(200)
                page.wait_for_timeout(200)
                after_idx = get_active_slide_index(page)
                presenter_info["opener_before"] = before_idx
                presenter_info["opener_after_popup_next"] = after_idx
                if after_idx != (before_idx or 1) + 1:
                    errors.append(
                        f"[{label}] Presenter popup Next did not advance opener slide (before={before_idx}, after={after_idx})"
                    )

            if capture_presenter and not fast:
                popup.set_viewport_size({"width": 1920, "height": 1080})
                popup.evaluate("window.dispatchEvent(new Event('resize'))")
                popup.wait_for_timeout(150)
                popup.screenshot(path=str(capture_dir / "presenter_popup.png"))

            popup.close()
        except Exception as exc:
            errors.append(f"[{label}] Presenter mode (S) popup test failed: {exc}")

        if console_errors:
            errors.append(f"[{label}] Main page console errors ({len(console_errors)}): {console_errors[:5]}")
        if page_errors:
            errors.append(f"[{label}] Main page uncaught errors ({len(page_errors)}): {page_errors[:5]}")
        if popup_console_errors:
            errors.append(f"[{label}] Presenter popup console errors ({len(popup_console_errors)}): {popup_console_errors[:5]}")
        if popup_page_errors:
            errors.append(f"[{label}] Presenter popup uncaught errors ({len(popup_page_errors)}): {popup_page_errors[:5]}")

        return {
            "passed": len(errors) == 0,
            "url": url,
            "total_slides": total_slides,
            "fonts": font_info,
            "overview": overview_open,
            "notes": notes_open,
            "presenter": presenter_info,
            "console_errors": console_errors,
            "page_errors": page_errors,
            "popup_console_errors": popup_console_errors,
            "popup_page_errors": popup_page_errors,
            "errors": errors,
            "warnings": warnings,
            "slides_summary": {
                "checked": len(slide_results),
                "broken_image_slides": [s["slide"] for s in slide_results if s.get("brokenImages")],
                "overflow_slides": [
                    s["slide"]
                    for s in slide_results
                    if s.get("slideScrollH", 0) > VIEWPORT_H
                    or s.get("stageScrollH", 0) > VIEWPORT_H
                    or s.get("slideScrollW", 0) > VIEWPORT_W
                    or s.get("stageScrollW", 0) > VIEWPORT_W
                ],
                "clipped_slides": [s["slide"] for s in slide_results if s.get("clipped")],
                "small_font_hard_slides": [s["slide"] for s in slide_results if s.get("smallTextHard")],
                "small_font_body_slides": [s["slide"] for s in slide_results if s.get("smallTextBody")],
            },
        }
    finally:
        context.close()
        browser.close()


def main() -> int:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Verify TGA 2026 v2 deck in real Playwright Firefox (1920x1080) over HTTP and file://."
    )
    parser.add_argument("--fast", action="store_true", help="Skip 34 PNG & presenter PNG captures; run full DOM/font/image/key audit")
    parser.add_argument("--target", choices=("both", "http", "file"), default="both", help="Which deck target(s) to verify")
    parser.add_argument("--root", type=Path, default=default_root, help="Workspace root directory")
    parser.add_argument("--output", type=Path, default=None, help="Output JSON report path (default: <root>/_qa/firefox_report.json)")
    parser.add_argument("--capture-dir", type=Path, default=None, help="Screenshot directory (default: <root>/_qa)")
    parser.add_argument("--skip-static", action="store_true", help="Skip static manifest/font/standalone/script pre-checks")
    args = parser.parse_args()

    root = args.root.resolve()
    capture_dir = (args.capture_dir or (root / "_qa")).resolve()
    capture_dir.mkdir(parents=True, exist_ok=True)
    report_path = (args.output or (capture_dir / "firefox_report.json")).resolve()

    t0 = time.perf_counter()
    report: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": "fast" if args.fast else "full",
        "target": args.target,
        "root": str(root),
        "static_checks": None,
        "targets": {},
        "passed": True,
    }

    if not args.skip_static:
        static_res = check_static_and_integrity(root, args.target)
        report["static_checks"] = static_res
        if not static_res["passed"]:
            report["passed"] = False

    server: ThreadingHTTPServer | None = None
    try:
        with sync_playwright() as p:
            if args.target in ("both", "http"):
                index_file = root / "index.html"
                if not index_file.exists():
                    report["targets"]["http"] = {"passed": False, "errors": ["Missing index.html"], "warnings": []}
                    report["passed"] = False
                else:
                    server, port = start_http_server(root)
                    http_url = f"http://127.0.0.1:{port}/index.html"
                    capture_here = args.target == "http"
                    res_http = run_browser_target(
                        p, "http", http_url, args.fast, capture_here, capture_here, capture_dir
                    )
                    report["targets"]["http"] = res_http
                    if not res_http["passed"]:
                        report["passed"] = False

            if args.target in ("both", "file"):
                standalone_file = root / "TGA-2026-v2.html"
                if not standalone_file.exists():
                    report["targets"]["file"] = {"passed": False, "errors": ["Missing TGA-2026-v2.html"], "warnings": []}
                    report["passed"] = False
                else:
                    file_url = standalone_file.resolve().as_uri()
                    res_file = run_browser_target(
                        p, "file", file_url, args.fast, True, True, capture_dir
                    )
                    report["targets"]["file"] = res_file
                    if not res_file["passed"]:
                        report["passed"] = False
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()

    report["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # Concise CLI summary
    status_str = "PASS" if report["passed"] else "FAIL"
    print(f"[{status_str}] verify_firefox.py ({report['mode']}, target={args.target}, {report['elapsed_sec']}s) -> {report_path}")
    if report["static_checks"] and report["static_checks"]["errors"]:
        print(f"  Static errors ({len(report['static_checks']['errors'])}):")
        for e in report["static_checks"]["errors"][:10]:
            print(f"    - {e}")
    for tname, tres in report["targets"].items():
        if tres.get("errors"):
            print(f"  {tname} errors ({len(tres['errors'])}):")
            for e in tres["errors"][:10]:
                print(f"    - {e}")
        if tres.get("warnings"):
            print(f"  {tname} warnings ({len(tres['warnings'])}):")
            for w in tres["warnings"][:5]:
                print(f"    - {w}")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
