#!/usr/bin/env python3
"""
Clean backgrounds from all PNG logos in assets/logos/ and inspect results.
- Uses flood-fill from image borders for solid/near-solid opaque backgrounds (e.g., kh4 black bg, wolverine yellow bg, gta6 purple bg)
- Also supports rembg fallback if needed
- Cleans faint alpha halo/noise (alpha <= 16 -> 0) on borders
- Crops tight bounding box (with 2px pad) so logos render crisp and large without invisible dead padding
- Updates assets/manifest.json lum & plate metadata if changed
"""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOGOS_DIR = ROOT / "assets" / "logos"
MANIFEST_PATH = ROOT / "assets" / "manifest.json"


def border_flood_remove(rgba: np.ndarray, tol: float = 42.0, soft_tol: float = 70.0) -> np.ndarray:
    """Remove background connected to image borders based on corner/border dominant color."""
    out = rgba.copy()
    h, w, _ = out.shape
    # Sample border pixels that are opaque
    border_pts = []
    for x in range(w):
        border_pts.append((0, x))
        border_pts.append((h - 1, x))
    for y in range(1, h - 1):
        border_pts.append((y, 0))
        border_pts.append((y, w - 1))

    opaque_border = [out[y, x, :3].astype(np.float32) for (y, x) in border_pts if out[y, x, 3] > 20]
    if len(opaque_border) < len(border_pts) * 0.25:
        return out

    # Use median RGB of opaque border pixels as background color
    bg_rgb = np.median(np.stack(opaque_border, axis=0), axis=0)
    rgb = out[:, :, :3].astype(np.float32)
    dist = np.linalg.norm(rgb - bg_rgb[None, None, :], axis=2)

    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    for (y, x) in border_pts:
        if out[y, x, 3] == 0 or dist[y, x] <= soft_tol:
            if not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        if dist[cy, cx] <= tol:
            out[cy, cx, 3] = 0
        elif dist[cy, cx] <= soft_tol:
            # Feather alpha smoothly near edge
            ratio = (dist[cy, cx] - tol) / max(1.0, (soft_tol - tol))
            out[cy, cx, 3] = int(out[cy, cx, 3] * (ratio ** 1.4))

        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx]:
                if out[ny, nx, 3] == 0 or dist[ny, nx] <= soft_tol:
                    visited[ny, nx] = True
                    q.append((ny, nx))

    return out


def remove_interior_holes(rgba: np.ndarray, bg_rgb: np.ndarray, tol: float = 34.0) -> np.ndarray:
    """For solid-bg logos like kh4 (pure black) or wolverine (pure yellow), also clear enclosed background holes."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    dist = np.linalg.norm(rgb - bg_rgb[None, None, :], axis=2)
    mask = (out[:, :, 3] > 0) & (dist <= tol)
    out[mask, 3] = 0
    return out


def trim_alpha(img: Image.Image, pad: int = 2) -> Image.Image:
    rgba = img.convert("RGBA")
    arr = np.array(rgba)
    ys, xs = np.where(arr[:, :, 3] > 12)
    if len(xs) == 0 or len(ys) == 0:
        return rgba
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(arr.shape[1], int(xs.max()) + 1 + pad)
    y1 = min(arr.shape[0], int(ys.max()) + 1 + pad)
    return rgba.crop((x0, y0, x1, y1))


def compute_lum(rgba: np.ndarray) -> float:
    vis = rgba[rgba[:, :, 3] > 40]
    if len(vis) == 0:
        return 128.0
    lum = 0.299 * vis[:, 0] + 0.587 * vis[:, 1] + 0.114 * vis[:, 2]
    return float(np.mean(lum))


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    logos_meta = manifest.get("logos", {})

    # Special logos with full opaque or semi-opaque backgrounds
    changed = []
    for png_path in sorted(LOGOS_DIR.glob("*.png")):
        name = png_path.name
        orig = Image.open(png_path).convert("RGBA")
        arr = np.array(orig)
        h, w, _ = arr.shape

        border = np.concatenate([arr[0, :], arr[-1, :], arr[:, 0], arr[:, -1]], axis=0)
        border_opaque_pct = float(np.mean(border[:, 3] > 20) * 100.0)
        border_semi_pct = float(np.mean((border[:, 3] > 0) & (border[:, 3] <= 20)) * 100.0)

        modified = False

        if name == "kh4.png":
            # Black background -> flood fill + enclosed black holes removal
            arr = border_flood_remove(arr, tol=40.0, soft_tol=72.0)
            arr = remove_interior_holes(arr, np.array([0.0, 0.0, 0.0], dtype=np.float32), tol=28.0)
            modified = True
        elif name == "wolverine.png":
            # Yellow gradient background: remove border-connected yellow pixels (R>130, G>100, B<110, R-B>70)
            r = arr[:, :, 0].astype(np.int16)
            g = arr[:, :, 1].astype(np.int16)
            b = arr[:, :, 2].astype(np.int16)
            is_yellow = (r > 110) & (g > 85) & (b < 115) & ((r - b) > 65) & ((g - b) > 45)
            # Flood fill from borders through yellow pixels
            visited = np.zeros((h, w), dtype=bool)
            q: deque[tuple[int, int]] = deque()
            for x in range(w):
                for y in (0, h - 1):
                    if is_yellow[y, x] and not visited[y, x]:
                        visited[y, x] = True
                        q.append((y, x))
            for y in range(1, h - 1):
                for x in (0, w - 1):
                    if is_yellow[y, x] and not visited[y, x]:
                        visited[y, x] = True
                        q.append((y, x))
            while q:
                cy, cx = q.popleft()
                arr[cy, cx, 3] = 0
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_yellow[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
            # Soft feather 1px halo around removed yellow
            arr = border_flood_remove(arr, tol=55.0, soft_tol=90.0)
            modified = True
        elif name == "gta6.png":
            # Dark purple box corners (29, 0, 48, 215)
            arr = border_flood_remove(arr, tol=48.0, soft_tol=82.0)
            modified = True

        # Clean faint alpha noise across all PNGs (alpha <= 14 -> 0)
        faint_mask = (arr[:, :, 3] > 0) & (arr[:, :, 3] <= 14)
        if np.any(faint_mask):
            arr[faint_mask, 3] = 0
            modified = True

        out_img = Image.fromarray(arr, mode="RGBA")
        trimmed = trim_alpha(out_img, pad=2)

        if modified or trimmed.size != orig.size:
            compressed = trimmed.quantize(colors=256, method=Image.Quantize.FASTOCTREE)
            compressed.save(png_path, format="PNG", optimize=True)
            changed.append((name, orig.size, trimmed.size, round(border_opaque_pct, 1), round(border_semi_pct, 1)))

        # Update manifest lum if entry exists
        key = png_path.stem
        if key in logos_meta:
            new_arr = np.array(trimmed)
            new_lum = round(compute_lum(new_arr), 1)
            logos_meta[key]["lum"] = new_lum
            logos_meta[key]["plate"] = "light" if new_lum < 105.0 else "dark"

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Processed {len(list(LOGOS_DIR.glob('*.png')))} PNG logos, updated {len(changed)}:")
    for item in changed:
        print(f"  - {item[0]:24s} {item[1]} -> {item[2]} (border_op={item[3]}%, border_semi={item[4]}%)")


if __name__ == "__main__":
    main()
