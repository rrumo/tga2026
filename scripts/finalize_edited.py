#!/usr/bin/env python3
"""
Finalize user-edited TGA-2026-v2-edited.html:
1. Remove the last slide (#34) while keeping all user edits on slides #01-#33 intact
2. Update slide counters '/ 34' -> '/ 33' and clean runtime stage inline transform
3. Write index.html, build standalone TGA-2026-v2.html via build_all.inline_all(),
   and sync to C:\\Users\\user1\\Downloads\\TGA-2026-v2.html
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_all  # noqa: E402

EDITED_SRC = Path(r"C:\Users\user1\Downloads\TGA-2026-v2-edited (1).html")
INDEX_PATH = ROOT / "index.html"
STANDALONE_PATH = ROOT / "TGA-2026-v2.html"
DOWNLOADS_OUT = Path(r"C:\Users\user1\Downloads\TGA-2026-v2.html")


def remove_last_slide(html: str) -> str:
    # Find all <section ... class="...tga-slide..." ...> start indices
    starts = [m.start() for m in re.finditer(r"<section\b[^>]*\btga-slide\b[^>]*>", html, flags=re.I)]
    if len(starts) != 34:
        raise RuntimeError(f"Expected 34 slides in edited HTML, found {len(starts)}")
    last_start = starts[-1]
    # Walk nested <section> / </section> tags from last_start
    tag_re = re.compile(r"</?section\b[^>]*>", flags=re.I)
    depth = 0
    last_end = -1
    for m in tag_re.finditer(html, pos=last_start):
        tok = m.group(0)
        if tok.lower().startswith("</section"):
            depth -= 1
            if depth == 0:
                last_end = m.end()
                break
        else:
            depth += 1
    if last_end == -1:
        raise RuntimeError("Failed to find matching </section> for last slide")
    return html[:last_start] + html[last_end:]


def main() -> int:
    html = EDITED_SRC.read_text(encoding="utf-8")

    # 1. Remove last slide (#34)
    html = remove_last_slide(html)

    # 2. Update '/ 34' -> '/ 33' counters
    html = re.sub(r"(/\s*)34(\b)", r"\g<1>33\2", html)

    # 3. Clean runtime transform on .tga-stage if present
    html = re.sub(
        r'(<div\b[^>]*class="tga-stage"[^>]*?)\s+style="[^"]*transform:[^"]*"',
        r"\1",
        html,
        count=1,
        flags=re.I,
    )

    # 4. Ensure 33 slides remain
    slides_n = len(re.findall(r"<section\b[^>]*\btga-slide\b", html, flags=re.I))
    assert slides_n == 33, f"Expected 33 slides after removal, got {slides_n}"

    # 5. Write index.html
    INDEX_PATH.write_text(html, encoding="utf-8")
    print(f"[OK] Wrote {INDEX_PATH} ({len(html):,} chars, {slides_n} slides)")

    # 6. Build standalone HTML using build_all.inline_all
    standalone_html, font_count, img_refs, pooled_count = build_all.inline_all(html)
    STANDALONE_PATH.write_text(standalone_html, encoding="utf-8")

    # Validate (33 slides)
    assert len(re.findall(r"<section\b[^>]*\btga-slide\b", standalone_html, flags=re.I)) == 33
    assert not re.findall(r"""(?:src|href)\s*=\s*["']assets/[^"']+["']""", standalone_html, flags=re.I)
    size_bytes = STANDALONE_PATH.stat().st_size
    assert size_bytes <= build_all.MAX_STANDALONE_MIB, f"Too large: {size_bytes}"

    shutil.copy2(STANDALONE_PATH, DOWNLOADS_OUT)
    print(
        f"[OK] Built standalone {STANDALONE_PATH.name}: {size_bytes:,} bytes "
        f"({size_bytes / (1024*1024):.2f} MiB) | fonts={font_count}, img_refs={img_refs} (pool={pooled_count})"
    )
    print(f"[OK] Synced to {DOWNLOADS_OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
