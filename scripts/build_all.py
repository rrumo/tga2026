#!/usr/bin/env python3
"""
Single-Command Standalone Builder for TGA 2026 v2.
1. Runs src/render_slides.py -> index.html
2. Inlines src/engine/tga-deck.css, src/engine/tga-deck.js,
   all assets/fonts/*.woff2 (@font-face), and all assets/ images as base64 data URIs
   (deduplicating repeated >=2x images via a synchronous inline asset pool before </body>
   so standalone size stays <= 4.5 MB while keeping 100% offline zero-dependency execution)
3. Asserts 0 local(), 0 unresolved assets/, 0 external HTTP <link>/@import, <= 4.5 MB
4. Writes TGA-2026-v2.html and copies TGA-2026-v2.html + TGA-2026-v2-대본.md to Downloads
"""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = ROOT / "index.html"
CSS_PATH = ROOT / "src" / "engine" / "tga-deck.css"
JS_PATH = ROOT / "src" / "engine" / "tga-deck.js"
RENDER_SCRIPT = ROOT / "src" / "render_slides.py"
STANDALONE_PATH = ROOT / "TGA-2026-v2.html"
SCRIPT_MD_PATH = ROOT / "TGA-2026-v2-대본.md"
DOWNLOADS_DIR = Path(r"C:\Users\user1\Downloads")

MAX_STANDALONE_MIB = int(4.5 * 1024 * 1024)  # 4,718,592 bytes
WARN_STANDALONE_DEC = 4_500_000              # 4.5 MB decimal

MIME_MAP = {
    ".woff2": "font/woff2",
    ".png": "image/png",
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".gif": "image/gif",
}


def norm_asset(rel_path: str) -> str:
    return rel_path.strip().lstrip("./").replace("\\", "/")


def to_data_uri(rel_path: str, cache: dict[str, str]) -> str:
    norm = norm_asset(rel_path)
    if norm in cache:
        return cache[norm]
    full = ROOT / norm
    if not full.exists():
        raise FileNotFoundError(f"Missing asset referenced in deck: {full}")
    ext = full.suffix.lower()
    mime = MIME_MAP.get(ext) or mimetypes.guess_type(str(full))[0] or "application/octet-stream"
    b64 = base64.b64encode(full.read_bytes()).decode("ascii")
    uri = f"data:{mime};base64,{b64}"
    cache[norm] = uri
    return uri


def inline_all(html_text: str) -> tuple[str, int, int, int]:
    cache: dict[str, str] = {}

    # 1. Inline tga-deck.css (strip CSS comments so comment notes don't leave literal assets/ text)
    css_text = re.sub(r"/\*.*?\*/", "", CSS_PATH.read_text(encoding="utf-8"), flags=re.S).strip()
    css_tag_re = re.compile(
        r'<link\b[^>]*href=["\']src/engine/tga-deck\.css["\'][^>]*/?>',
        flags=re.I,
    )
    if not css_tag_re.search(html_text):
        raise RuntimeError("Could not find <link href='src/engine/tga-deck.css'> in index.html")
    html_text = css_tag_re.sub(
        lambda _m: f'<style id="tga-deck-css">\n{css_text}\n</style>',
        html_text,
        count=1,
    )

    # 2. Inline tga-deck.js
    js_text = JS_PATH.read_text(encoding="utf-8")
    js_tag_re = re.compile(
        r'<script\b[^>]*src=["\']src/engine/tga-deck\.js["\'][^>]*>\s*</script>',
        flags=re.I,
    )
    if not js_tag_re.search(html_text):
        raise RuntimeError("Could not find <script src='src/engine/tga-deck.js'> in index.html")
    html_text = js_tag_re.sub(
        lambda _m: f'<script id="tga-deck-js">\n{js_text}\n</script>',
        html_text,
        count=1,
    )

    # 3. Inline url('assets/...') inside CSS / <style> (fonts + any CSS images)
    font_count = 0

    def replace_css_url(match: re.Match[str]) -> str:
        nonlocal font_count
        rel = match.group(1)
        if "*" in rel:
            return match.group(0)
        if rel.lower().endswith(".woff2"):
            font_count += 1
        uri = to_data_uri(rel, cache)
        return f"url('{uri}')"

    html_text = re.sub(
        r"""url\(\s*["']?(assets/[^)"']+)["']?\s*\)""",
        replace_css_url,
        html_text,
        flags=re.I,
    )

    # 4. Count HTML src="assets/..." occurrences to deduplicate >=2x images
    src_pattern = re.compile(r"""src\s*=\s*["'](assets/[^"']+)["']""", flags=re.I)
    counts = Counter(norm_asset(m.group(1)) for m in src_pattern.finditer(html_text))

    pool_keys: dict[str, str] = {}
    pool_uris: dict[str, str] = {}
    img_refs = 0

    def replace_src(match: re.Match[str]) -> str:
        nonlocal img_refs
        img_refs += 1
        norm = norm_asset(match.group(1))
        uri = to_data_uri(norm, cache)
        if counts[norm] >= 2:
            if norm not in pool_keys:
                key = f"a{len(pool_keys)}"
                pool_keys[norm] = key
                pool_uris[key] = uri
            return f'data-tga-src="{pool_keys[norm]}"'
        return f'src="{uri}"'

    html_text = src_pattern.sub(replace_src, html_text)

    if pool_uris:
        pool_json = json.dumps(pool_uris, separators=(",", ":"))
        hydrate_script = (
            f'<script id="tga-asset-pool">'
            f'(function(){{var p={pool_json};'
            f'var els=document.querySelectorAll("img[data-tga-src]");'
            f'for(var i=0;i<els.length;i++){{'
            f'var k=els[i].getAttribute("data-tga-src");'
            f'if(p[k]){{els[i].setAttribute("src",p[k]);els[i].removeAttribute("data-tga-src");}}'
            f'}}}})();'
            f'</script>\n  '
        )
        anchor = '<script id="tga-deck-js">'
        if anchor not in html_text:
            raise RuntimeError("Missing tga-deck-js script anchor for asset hydration")
        html_text = html_text.replace(anchor, hydrate_script + anchor, 1)

    return html_text, font_count, img_refs, len(pool_uris)


def validate_standalone(html_text: str, out_path: Path) -> None:
    for block in re.findall(r"@font-face\s*\{[^}]*\}", html_text, flags=re.I | re.S):
        if re.search(r"\blocal\s*\(", block, re.I):
            raise AssertionError("Standalone HTML @font-face contains forbidden local() directive")
        if "data:font/woff2;base64," not in block:
            raise AssertionError("Standalone HTML @font-face missing inlined data:font/woff2;base64")

    unresolved_assets = re.findall(
        r"""(?:src|href)\s*=\s*["']assets/[^"']+["']|url\(\s*["']?assets/[^)"']+["']?\s*\)""",
        html_text,
        flags=re.I,
    )
    if unresolved_assets:
        raise AssertionError(f"Unresolved assets/ references remain: {unresolved_assets[:5]}")

    unresolved_engine = re.findall(
        r"""(?:src|href)\s*=\s*["']src/engine/[^"']+["']""",
        html_text,
        flags=re.I,
    )
    if unresolved_engine:
        raise AssertionError(f"Unresolved src/engine/ references remain: {unresolved_engine[:5]}")

    ext_links = re.findall(r"""<link\b[^>]*href=["']https?://[^"']+["'][^>]*>""", html_text, flags=re.I)
    if ext_links:
        raise AssertionError(f"External http(s) <link> found: {ext_links[:3]}")

    ext_imports = re.findall(r"""@import\s+url\(["']?https?://[^)]+\)""", html_text, flags=re.I)
    if ext_imports:
        raise AssertionError(f"External @import URL found: {ext_imports[:3]}")

    slides_n = len(re.findall(r"""<section\b[^>]*class=["'][^"']*\btga-slide\b""", html_text, flags=re.I))
    notes_n = len(re.findall(r"""<aside\b[^>]*class=["'][^"']*\bnotes\b""", html_text, flags=re.I))
    if slides_n != 34 or notes_n != 34:
        raise AssertionError(f"Expected 34 slides & 34 notes, got slides={slides_n}, notes={notes_n}")

    size_bytes = out_path.stat().st_size
    if size_bytes > MAX_STANDALONE_MIB:
        raise AssertionError(
            f"Standalone size {size_bytes:,} bytes ({size_bytes / (1024*1024):.2f} MiB) exceeds 4.5 MiB limit"
        )
    if size_bytes > WARN_STANDALONE_DEC:
        print(
            f"[WARN] Standalone size {size_bytes:,} bytes ({size_bytes / 1_000_000:.2f} MB) exceeds 4.5 MB decimal"
        )


def main() -> int:
    # Step 1: Render index.html deterministically
    res = subprocess.run([sys.executable, str(RENDER_SCRIPT)], cwd=str(ROOT), check=False)
    if res.returncode != 0:
        print(f"[ERROR] render_slides.py failed with exit code {res.returncode}")
        return res.returncode

    # Step 2: Inline engine + fonts + images
    raw_html = INDEX_PATH.read_text(encoding="utf-8")
    standalone_html, font_count, img_refs, pooled_count = inline_all(raw_html)
    STANDALONE_PATH.write_text(standalone_html, encoding="utf-8")

    # Step 3: Validate
    validate_standalone(standalone_html, STANDALONE_PATH)

    size_bytes = STANDALONE_PATH.stat().st_size
    size_mib = size_bytes / (1024 * 1024)
    size_mb_dec = size_bytes / 1_000_000
    print(
        f"[OK] Built {STANDALONE_PATH.name}: {size_bytes:,} bytes "
        f"({size_mib:.2f} MiB / {size_mb_dec:.2f} MB) | "
        f"fonts={font_count}, img_refs={img_refs} (deduped_pool={pooled_count})"
    )

    # Step 4: Copy deliverables to Downloads
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dl_html = DOWNLOADS_DIR / "TGA-2026-v2.html"
    dl_md = DOWNLOADS_DIR / "TGA-2026-v2-대본.md"
    shutil.copy2(STANDALONE_PATH, dl_html)
    if SCRIPT_MD_PATH.exists():
        shutil.copy2(SCRIPT_MD_PATH, dl_md)
        print(f"[OK] Copied to Downloads: {dl_html} & {dl_md}")
    else:
        print(f"[WARN] Script missing, copied HTML only: {dl_html}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
