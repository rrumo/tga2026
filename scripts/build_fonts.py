import os
from fontTools.subset import main as subset_main
from fontTools.ttLib import TTFont

BASE_DIR = r"C:\Users\user1\.gemini\antigravity\scratch\tga-2026-v2"
WIN_FONTS_DIR = r"C:\Users\user1\AppData\Local\Microsoft\Windows\Fonts"
OUT_DIR = os.path.join(BASE_DIR, "assets", "fonts")
os.makedirs(OUT_DIR, exist_ok=True)

FONT_SPECS = [
    ("Paperlogy-7Bold.ttf", "Paperlogy-700.woff2", 700),
    ("Paperlogy-8ExtraBold.ttf", "Paperlogy-800.woff2", 800),
    ("SUIT-Medium.ttf", "SUIT-500.woff2", 500),
    ("SUIT-Bold.ttf", "SUIT-700.woff2", 700),
]

UNICODES = ",".join([
    "U+0020-007E",  # ASCII
    "U+00A0-00FF",  # Latin-1 Supplement
    "U+2000-27BF",  # Punctuation, Symbols, Arrows, Dingbats
    "U+1100-11FF",  # Hangul Jamo
    "U+3130-318F",  # Hangul Compatibility Jamo
    "U+AC00-D7A3",  # Hangul Syllables
])


def build_fonts():
    total_bytes = 0
    for src_name, dst_name, weight in FONT_SPECS:
        src_path = os.path.join(WIN_FONTS_DIR, src_name)
        dst_path = os.path.join(OUT_DIR, dst_name)
        if not os.path.exists(src_path):
            raise FileNotFoundError(f"Missing source font: {src_path}")

        args = [
            src_path,
            f"--output-file={dst_path}",
            "--flavor=woff2",
            f"--unicodes={UNICODES}",
            "--layout-features=*",
            "--no-hinting",
            "--desubroutinize",
        ]
        subset_main(args)

        # Validate via fontTools
        tt = TTFont(dst_path)
        glyph_count = len(tt.getGlyphOrder())
        tt.close()

        size_bytes = os.path.getsize(dst_path)
        size_kb = size_bytes / 1024.0
        total_bytes += size_bytes
        print(f"[FONT] {dst_name:22s} weight={weight} glyphs={glyph_count:5d} size={size_kb:6.1f} KB")
        assert size_kb <= 280.0, f"{dst_name} exceeds 280 KB ({size_kb:.1f} KB)"

    total_kb = total_bytes / 1024.0
    print(f"[FONT TOTAL] {total_kb:.1f} KB ({total_bytes / (1024*1024):.2f} MB)")
    assert total_kb <= 1228.8, f"Total fonts exceed 1.2 MB ({total_kb:.1f} KB)"


if __name__ == "__main__":
    build_fonts()
