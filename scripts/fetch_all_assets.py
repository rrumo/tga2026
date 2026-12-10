import concurrent.futures
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request
from io import BytesIO

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

BASE_DIR = r"C:\Users\user1\.gemini\antigravity\scratch\tga-2026-v2"
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
BRAND_DIR = os.path.join(ASSETS_DIR, "brand")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
HERO_DIR = os.path.join(ASSETS_DIR, "heroes")
LOGO_DIR = os.path.join(ASSETS_DIR, "logos")
PORTRAIT_DIR = os.path.join(ASSETS_DIR, "portraits")

MEDIA_KIT_DIR = r"C:\Users\user1\.gemini\antigravity\scratch\balguldan-tga-2026\live-kit\media_kit"

for d in (BRAND_DIR, FONTS_DIR, HERO_DIR, LOGO_DIR, PORTRAIT_DIR):
    os.makedirs(d, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
}

WIKI_HEADERS = {
    "User-Agent": "TGA2026DeckAssetBuilder/1.0 (https://github.com/rrumo/tga-2026-v2)",
}

_WIKI_LOCK = threading.Lock()
_LAST_WIKI_TS = 0.0


def fetch_bytes(url: str, referer: str | None = None, timeout: int = 15) -> bytes:
    global _LAST_WIKI_TS
    is_wiki = "wikimedia.org" in url or "wikipedia.org" in url
    hdrs = dict(WIKI_HEADERS if is_wiki else HEADERS)
    if referer:
        hdrs["Referer"] = referer
    last_err = None
    for attempt in range(3):
        try:
            if is_wiki:
                with _WIKI_LOCK:
                    now = time.monotonic()
                    wait = max(0.0, 0.45 - (now - _LAST_WIKI_TS)) + attempt * 0.7
                    if wait > 0:
                        time.sleep(wait)
                    _LAST_WIKI_TS = time.monotonic()
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:
            last_err = e
            if attempt < 2:
                time.sleep(0.4 * (attempt + 1))
    raise last_err


def get_steam_appinfo(appid: int) -> dict:
    url = f"https://store.steampowered.com/api/appdetails?appids={appid}&l=koreana"
    raw = fetch_bytes(url)
    data = json.loads(raw.decode("utf-8"))
    return data.get(str(appid), {}).get("data", {}) or {}


def copy_brand_kit(manifest: dict):
    print("\n=== 1. BRAND KIT ===")
    bg_src = os.path.join(MEDIA_KIT_DIR, "keyart", "TGA26_background.jpg")
    cu_src = os.path.join(MEDIA_KIT_DIR, "keyart", "TGA26_closeup_textless.png")

    for key, src, dst_name, q in [
        ("tga26_bg", bg_src, "tga26_bg.webp", 74),
        ("tga26_closeup", cu_src, "tga26_closeup.webp", 78),
    ]:
        im = Image.open(src).convert("RGB")
        if im.width > 1920:
            im = im.resize((1920, int(round(im.height * 1920 / im.width))), Image.LANCZOS)
        out = os.path.join(BRAND_DIR, dst_name)
        im.save(out, "WEBP", quality=q, method=6)
        b = os.path.getsize(out)
        std = round(float(np.array(im).std()), 2)
        manifest["brand"][key] = {
            "path": f"assets/brand/{dst_name}",
            "dims": [im.width, im.height],
            "bytes": b,
            "kb": round(b / 1024, 1),
            "rgb_std": std,
            "source_url": src,
            "fallback_kind": "official",
        }
        print(f"  [BRAND] {dst_name:22s} {im.width}x{im.height} {b/1024:6.1f} KB")

    svg_map = [
        ("tga_logo_gold", os.path.join(MEDIA_KIT_DIR, "logopack", "01 LOGOTYPES", "HORIZONTAL", "BAROQUE GOLD", "SVG", "TGA_HORIZONTAL_LOGOTYPE.svg"), "tga_logo_gold.svg"),
        ("tga_logo_white", os.path.join(MEDIA_KIT_DIR, "logopack", "01 LOGOTYPES", "HORIZONTAL", "WHITE", "SVG", "TGA_HORIZONTAL_LOGOTYPE.svg"), "tga_logo_white.svg"),
        ("tga_symbol_gold", os.path.join(MEDIA_KIT_DIR, "logopack", "02 SYMBOL", "BAROQUE GOLD", "SVG", "TGA_SYMBOL.svg"), "tga_symbol_gold.svg"),
        ("tga_symbol_white", os.path.join(MEDIA_KIT_DIR, "logopack", "02 SYMBOL", "WHITE", "SVG", "TGA_SYMBOL.svg"), "tga_symbol_white.svg"),
    ]
    for key, src, dst_name in svg_map:
        out = os.path.join(BRAND_DIR, dst_name)
        shutil.copy2(src, out)
        b = os.path.getsize(out)
        manifest["brand"][key] = {
            "path": f"assets/brand/{dst_name}",
            "dims": None,
            "bytes": b,
            "kb": round(b / 1024, 1),
            "source_url": src,
            "fallback_kind": "official",
        }
        print(f"  [BRAND] {dst_name:22s} SVG {b/1024:6.1f} KB")


def save_hero_webp(key: str, raw: bytes, max_w: int = 800, crop_aspect: float | None = None, top_bias: float = 0.25) -> tuple[str, int, int, int, float]:
    im = Image.open(BytesIO(raw))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (11, 18, 23, 255))
        im = Image.alpha_composite(bg, im).convert("RGB")
    else:
        im = im.convert("RGB")

    if crop_aspect is not None:
        cur_aspect = im.width / im.height
        if cur_aspect < crop_aspect - 0.05:
            new_h = int(round(im.width / crop_aspect))
            y0 = int(round((im.height - new_h) * top_bias))
            y0 = max(0, min(im.height - new_h, y0))
            im = im.crop((0, y0, im.width, y0 + new_h))
        elif cur_aspect > crop_aspect + 0.25:
            new_w = int(round(im.height * crop_aspect))
            x0 = (im.width - new_w) // 2
            im = im.crop((x0, 0, x0 + new_w, im.height))

    if im.width > max_w:
        im = im.resize((max_w, int(round(im.height * max_w / im.width))), Image.LANCZOS)

    out_path = os.path.join(HERO_DIR, f"{key}.webp")
    for q in (66, 74, 82, 90, 96):
        im.save(out_path, "WEBP", quality=q, method=6)
        b = os.path.getsize(out_path)
        if b >= 12288:
            break
    std = round(float(np.array(im).std()), 2)
    return out_path, im.width, im.height, b, std


def passes_hero_gate(w: int, h: int, b: int, std: float) -> bool:
    return w >= 480 and h >= 220 and b >= 12288 and std >= 18.0


HERO_SPECS = {
    # GOTY 6 + Clean
    "gta6": ("url", "https://www.rockstargames.com/VI/_next/static/media/Jason_Lucia_Rooftop_With_Logos_landscape.04l3xybfa4~6m.jpg", {"max_w": 860, "fallback_kind": "official"}),
    "gta6_clean": ("url", "https://www.rockstargames.com/VI/_next/static/media/meta.0t8ty~nlmxq2s.jpg", {"max_w": 860, "fallback_kind": "official"}),
    "re_requiem": ("steam", 3764200, {"max_w": 860, "fallback_kind": "official"}),
    "control_resonant": ("steam_shot", 3669870, {"shot_idx": 1, "max_w": 860, "fallback_kind": "official"}),
    "pbz": ("steam", 4115450, {"max_w": 860, "fallback_kind": "official"}),
    "zelda_oot_kr": ("url", "https://store.nintendo.co.kr/media/wysiwyg/okarina.jpg", {"max_w": 860, "crop_aspect": 16 / 9, "fallback_kind": "official"}),
    "007": ("steam_shot", 3768760, {"shot_idx": 2, "max_w": 860, "fallback_kind": "official"}),
    "max_payne": ("steam_shot", 204100, {"shot_idx": 0, "max_w": 640, "fallback_kind": "franchise_official"}),
    # Fixed broken / low-res heroes
    "nakwon": ("steam", 2582960, {"max_w": 720, "verify_name": ["낙원", "NAKWON"], "prefer_screenshot_if_hero_dim": True, "fallback_kind": "official"}),
    "spyro": ("steam", 4245560, {"max_w": 720, "prefer_screenshot_if_hero_dim": True, "fallback_kind": "official"}),
    "re_veronica_kr": ("steam", 4824610, {"max_w": 720, "prefer_screenshot_if_hero_dim": True, "fallback_kind": "official"}),
    "judas": ("steam", 388860, {"max_w": 720, "prefer_screenshot_if_hero_dim": True, "fallback_kind": "official"}),
    "vindictus": ("steam", 2814860, {"max_w": 720, "prefer_screenshot_if_hero_dim": True, "fallback_kind": "official"}),
    "persona6": ("steam", 2649560, {"max_w": 720, "prefer_screenshot_if_hero_dim": True, "fallback_kind": "official"}),
    # Existing good heroes
    "crimson_desert": ("steam", 3321460, {"max_w": 800, "fallback_kind": "official"}),
    "fire_emblem_kr": ("url", "https://store.nintendo.co.kr/media/wysiwyg/fire_emblem.jpg", {"max_w": 720, "crop_aspect": 16 / 9, "fallback_kind": "official"}),
    "witcher4_kr": ("url", "https://public.cdn.cdpr.app/thewitcher/website/home/og-image/ko.png", {"max_w": 800, "fallback_kind": "official"}),
    # Missing slides #03-#33 heroes
    "big_walk": ("steam", 1478500, {"max_w": 680, "fallback_kind": "official"}),
    "pragmata": ("steam", 3357650, {"max_w": 700, "fallback_kind": "official"}),
    "ace_combat_8": ("steam", 2288340, {"max_w": 700, "fallback_kind": "official"}),
    "kh4": ("steam", 3216600, {"max_w": 720, "prefer_screenshot_if_hero_dim": True, "fallback_kind": "official"}),
    "simpsons_hitrun": ("url", "https://static.wikia.nocookie.net/simpsons/images/8/83/HitandRun.jpg/revision/latest", {"referer": "https://simpsons.fandom.com/", "max_w": 680, "crop_aspect": 16 / 10, "top_bias": 0.18, "fallback_kind": "franchise_official"}),
    "marvel_rivals": ("steam", 2767030, {"max_w": 700, "fallback_kind": "official"}),
    "injustice3": ("steam_shot", 627270, {"shot_idx": 0, "max_w": 640, "fallback_kind": "franchise_official"}),
    "b4b2": ("steam_shot", 924970, {"shot_idx": 1, "max_w": 640, "fallback_kind": "franchise_official"}),
    "bioshock": ("steam", 409710, {"max_w": 680, "fallback_kind": "franchise_official"}),
    "jedi3": ("steam", 1774580, {"max_w": 680, "fallback_kind": "franchise_official"}),
    "divinity": ("steam_shot", 435150, {"shot_idx": 1, "max_w": 600, "fallback_kind": "franchise_official"}),
    "ghostlights": ("steam", 1888160, {"max_w": 680, "fallback_kind": "franchise_official"}),
    "valorant": ("url", "https://cmsassets.rgpub.io/sanity/images/dsfx7636/news_live/d6f9abc307f2b222d0e8c9ea8b48361957b76e5d-1920x1080.jpg", {"max_w": 680, "fallback_kind": "official"}),
    "atomic_cube": ("steam", 3230430, {"max_w": 700, "fallback_kind": "official"}),
    "exodus": ("steam", 3230960, {"max_w": 700, "fallback_kind": "official"}),
    "guilty_gear": ("steam", 1384160, {"max_w": 680, "fallback_kind": "official"}),
    "warframe": ("steam", 230410, {"max_w": 680, "fallback_kind": "official"}),
    "tomb_raider": ("steam", 3558670, {"max_w": 700, "fallback_kind": "official"}),
    "od_knock": ("url", "https://i.ytimg.com/vi/eHCqxLtwy5g/maxresdefault.jpg", {"max_w": 720, "fallback_kind": "official"}),
    "kotor": ("url", "https://i.ytimg.com/vi/aw9RaACjZmM/maxresdefault.jpg", {"max_w": 720, "fallback_kind": "official"}),
    "wolverine": ("url", "https://image.api.playstation.com/vulcan/ap/rnd/202605/2215/a69481c5fa50fe19f42896d84fb7cbf37ab8646801a93322.png", {"max_w": 680, "fallback_kind": "official"}),
    "dawnwalker": ("steam", 3751260, {"max_w": 680, "fallback_kind": "official"}),
    "mouse_pi": ("steam", 2416450, {"max_w": 680, "fallback_kind": "official"}),
    "mixtape": ("steam", 2582320, {"max_w": 680, "fallback_kind": "official"}),
    "saros": ("url", "https://image.api.playstation.com/vulcan/ap/rnd/202509/2318/78549217df5077bea107700e077d04be6a9a4b0dfbcd821a.png", {"max_w": 680, "fallback_kind": "official"}),
    "gears_eday": ("steam", 3010850, {"max_w": 680, "fallback_kind": "official"}),
    "onimusha": ("steam", 2638890, {"max_w": 680, "fallback_kind": "official"}),
    "trails_2nd_kr": ("steam", 4225980, {"max_w": 680, "fallback_kind": "official"}),
    "mhs3": ("steam", 2852190, {"max_w": 680, "fallback_kind": "official"}),
    "ff_resonance": ("steam", 3259780, {"max_w": 680, "fallback_kind": "official"}),
    "2xko": ("url", "https://cmsassets.rgpub.io/sanity/images/dsfx7636/news_live/957f07bc2f6f4ccd8fb330ea87bbf4141428ba42-1920x1080.jpg", {"max_w": 680, "fallback_kind": "official"}),
    "marvel_tokon": ("steam", 3787240, {"max_w": 680, "fallback_kind": "official"}),
    "invincible_vs": ("steam", 2353060, {"max_w": 680, "fallback_kind": "official"}),
    "slay_spire_2": ("steam", 2868840, {"max_w": 680, "fallback_kind": "official"}),
    "mewgenics": ("steam", 686060, {"max_w": 680, "fallback_kind": "official"}),
    "starwars_zero": ("steam", 2075800, {"max_w": 680, "fallback_kind": "official"}),
    "forza_horizon_6": ("steam", 2483190, {"max_w": 680, "fallback_kind": "official"}),
    "switch_sports_resort": ("url", "https://store.nintendo.co.kr/media/catalog/product/cache/69fca11704444074de0ecc4f2e43f422/a/7/a724203a76247a1771dfa77e3e9cc792badbd7122d711c05daa5d27429efdd5c_1.jpg", {"max_w": 680, "fallback_kind": "official"}),
    "ea_fc_27": ("steam", 4080220, {"max_w": 680, "fallback_kind": "official"}),
    "mina_hollower": ("steam", 1875580, {"max_w": 680, "fallback_kind": "official"}),
    "replaced": ("steam", 1663850, {"max_w": 680, "fallback_kind": "official"}),
    "esoteric_ebb": ("steam", 2057760, {"max_w": 680, "fallback_kind": "official"}),
    "yoshi_book": ("url", "https://store.nintendo.co.kr/media/catalog/product/cache/69fca11704444074de0ecc4f2e43f422/e/5/e51d5f3c6b5a7da18be07790db67ea3e2ddc227a112f51e2da382a528edf001a.jpg", {"max_w": 680, "fallback_kind": "official"}),
    "rhythm_heaven": ("url", "https://store.nintendo.co.kr/media/catalog/product/cache/69fca11704444074de0ecc4f2e43f422/1/9/19e6dd3c680a3e9b136cb03bf11595dfcf6933cb2ce4ba1624d851cd4c2c9782_1.jpg", {"max_w": 680, "fallback_kind": "official"}),
    "into_radius_2": ("steam", 2307350, {"max_w": 680, "fallback_kind": "official"}),
    "thief_vr": ("steam", 2800080, {"max_w": 680, "fallback_kind": "official"}),
    "create_aeronautics": ("url", "https://i.ytimg.com/vi/SO8tpWfZjGk/maxresdefault.jpg", {"max_w": 680, "fallback_kind": "official"}),
    "nopixel": ("url", "https://www.nopixel.net/api/media/file/GTARP_NoPixel_Keyart_16x9.webp", {"max_w": 680, "fallback_kind": "official"}),
    "yeonun_kr": ("steam", 3564740, {"max_w": 680, "fallback_kind": "official"}),
    "endfield": ("url", "https://image.api.playstation.com/vulcan/ap/rnd/202509/1910/09a9b373ea70f134fa0791b78ea4ef1a2f5148de45f95449.jpg", {"max_w": 720, "fallback_kind": "official"}),
    "arc_raiders": ("steam", 1808500, {"max_w": 680, "fallback_kind": "official"}),
    "witcher3": ("steam", 292030, {"max_w": 680, "fallback_kind": "official"}),
    "helldivers2": ("steam", 553850, {"max_w": 680, "fallback_kind": "official"}),
    "fallout_s2": ("url", "https://static.tvmaze.com/uploads/images/original_untouched/599/1499142.jpg", {"max_w": 640, "crop_aspect": 16 / 10, "top_bias": 0.2, "fallback_kind": "official"}),
    "edgerunners_s2": ("url", "https://static.tvmaze.com/uploads/images/original_untouched/498/1246519.jpg", {"max_w": 640, "crop_aspect": 16 / 10, "top_bias": 0.2, "fallback_kind": "official"}),
    "mario_galaxy": ("url", "https://i.ytimg.com/vi/GuCejewteF8/maxresdefault.jpg", {"max_w": 680, "fallback_kind": "official"}),
    "marathon": ("steam", 3065800, {"max_w": 680, "fallback_kind": "official"}),
    "wuthering_waves": ("steam", 3513350, {"max_w": 680, "fallback_kind": "official"}),
    "halflife": ("steam", 220, {"max_w": 680, "fallback_kind": "franchise_official"}),
    "life_is_strange": ("steam", 2624870, {"max_w": 680, "fallback_kind": "official"}),
}


LOGO_SPECS = {
    "gta6": ("url", "https://www.rockstargames.com/VI/_next/static/media/poster_logo.0m-7c805zusl7.png", False, "official"),
    "re_requiem_kr": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3764200/eb72437e3189209b84923e7b53f4fdec1b79fc72/logo_koreana_2x.png", True, "official"),
    "control_resonant": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3669870/bc80bd016dcccc3c2aa250f40300f711cd2cdbc3/logo_2x.png", False, "official"),
    "pbz": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/4115450/31e7af85afd14d7c0881a565b5b205af5b87a81c/logo_2x.png", False, "official"),
    "007_kr": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3768760/2af324b14b556bc589b3dd9124d8ab6cd2529e26/logo_koreana_2x.png", True, "official"),
    "crimson_desert_kr": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3321460/9a952c508ccf850001abbc78fb5b358961ff3a80/logo_koreana_2x.png", True, "official"),
    "pragmata": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3357650/405574ce52d96aaad729fa0fe926db98078e8efb/logo_2x.png", False, "official"),
    "trails_2nd_kr": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/4225980/f17457febff89e99c93e1afdd0cf272904f52ff3/logo_koreana_2x.png", True, "official"),
    "yeonun_kr": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3564740/50f6f39e38d4589a52fee63e15b3c28160745adc/logo_koreana_2x.png", True, "official"),
    "gears_eday": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3010850/3345984f772e14dc90a3f46f508f23437b1038c0/logo_2x.png", False, "official"),
    "onimusha": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/2638890/b67dd8218970ed7fc90ae774bbfe47c237ceaccc/logo_2x.png", False, "official"),
    "ace_combat_8": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/2288340/0756fedce4a2a5272ef1957a63972554a206e314/logo_2x.png", False, "official"),
    "mhs3": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/2852190/3b8055f52cea05cd38facf2c1a278cfed3a67edb/logo_2x.png", False, "official"),
    "endfield": ("url_ref", ("https://static.wikia.nocookie.net/mrfz/images/3/31/Arknights_Endfield_logo.png/revision/latest", "https://arknights.fandom.com/"), False, "official"),
    "wolverine": ("url", "https://image.api.playstation.com/vulcan/ap/rnd/202605/2716/dd6019ceff89c7547dad9382fb11d8256301f6f3af4a7e8a.png", False, "official"),
    "kotor": ("url", "https://upload.wikimedia.org/wikipedia/fr/8/88/Star_Wars_Knights_of_the_Old_Republic_Remake_Logo.png", False, "official"),
    "witcher4_kr": ("url", "https://public.cdn.cdpr.app/thewitcher/website/build/3089344972-9cec29fb/_next/static/media/logo-top-ko.0cnt_f68x6kv6.png", True, "official"),
    "re_veronica_kr": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/4824610/c22c9fdd65da735cb103dff80989cffb3e76ad91/logo_koreana_2x.png", True, "official"),
    "persona6": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/2649560/4bec9a1a77cb852ed7737929e421489696a3c3df/logo_2x.png", False, "official"),
    "spyro": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/4245560/3fdaf2c4a7653e675d6536b41148969ea693154b/logo_2x.png", False, "official"),
    "atomic_cube": ("url", "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3230430/beff0755822d36df44f23d2a0d0d7cd3e4477173/logo_2x.png", False, "official"),
    "gta6_vi": ("local_svg", os.path.join(LOGO_DIR, "gta6_vi.svg"), False, "official"),
    "2xko": ("local_svg", os.path.join(LOGO_DIR, "2xko.svg"), False, "official"),
    "halflife": ("local_svg", os.path.join(LOGO_DIR, "halflife.svg"), False, "franchise_official"),
    "zelda_oot": ("url_ref", ("https://static.wikia.nocookie.net/zelda_gamepedia_en/images/a/aa/OoT_English_Logo.png/revision/latest", "https://zelda.fandom.com/"), False, "official"),
    "kh4": ("url", "https://upload.wikimedia.org/wikipedia/en/b/b2/Kingdom_Hearts_IV_logo.png", False, "official"),
    "simpsons_hitrun": ("url", "https://upload.wikimedia.org/wikipedia/commons/thumb/9/98/The_Simpsons_yellow_logo.svg/500px-The_Simpsons_yellow_logo.svg.png", False, "franchise_official"),
    "marvel_rivals": ("steam_logo", 2767030, True, "official"),
    "injustice3": ("steam_logo", 627270, False, "franchise_official"),
    "nakwon": ("steam_logo", 2582960, True, "official"),
    "vindictus": ("steam_logo", 2814860, True, "official"),
    "judas": ("steam_logo", 388860, False, "official"),
    "tomb_raider": ("url", "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f7/Tomb_Raider_Logo_2022.svg/500px-Tomb_Raider_Logo_2022.svg.png", False, "official"),
    "geng": ("svg_url", "https://upload.wikimedia.org/wikipedia/commons/7/77/Gen.G_Logo.svg", False, "official"),
    "vitality": ("svg_url", "https://upload.wikimedia.org/wikipedia/en/4/49/Team_Vitality_logo.svg", False, "official"),
    "spirit": ("svg_url", "https://upload.wikimedia.org/wikipedia/commons/f/f5/Team_Spirit_new_em.svg", False, "official"),
}


PORTRAIT_SPECS = {
    "keighley": ("https://upload.wikimedia.org/wikipedia/commons/8/8b/Geoff_Keighley_Gameslab_2018_%28cropped%29.jpeg", None, None),
    "goodman": ("https://upload.wikimedia.org/wikipedia/commons/thumb/9/97/Sydnee_Goodman_at_the_Venice_Canals%2C_2019_-_47634226161.jpg/960px-Sydnee_Goodman_at_the_Venice_Canals%2C_2019_-_47634226161.jpg", None, None),
    "broche": ("https://upload.wikimedia.org/wikipedia/commons/thumb/0/08/Guillaume_Broche_and_Austin_Wintory_%E2%80%93_The_Game_Awards_2025.jpg/960px-Guillaume_Broche_and_Austin_Wintory_%E2%80%93_The_Game_Awards_2025.jpg", None, (0.0, 0.30, 0.47)),
    "justice": ("https://upload.wikimedia.org/wikipedia/commons/7/7d/Justice_%28band%29.jpg", None, None),
    "schafer": ("https://upload.wikimedia.org/wikipedia/commons/thumb/f/f6/Hunter_Schafer-64188.jpg/500px-Hunter_Schafer-64188.jpg", None, None),
    "lillis": ("https://upload.wikimedia.org/wikipedia/commons/thumb/d/d1/MKr22359_Sophia_Lillis_%28The_Adults%2C_Berlinale_2023%29.jpg/960px-MKr22359_Sophia_Lillis_%28The_Adults%2C_Berlinale_2023%29.jpg", None, None),
    "donnie_yen": ("https://upload.wikimedia.org/wikipedia/commons/thumb/3/3f/Donnie_Yen_Formal.jpeg/960px-Donnie_Yen_Formal.jpeg", None, None),
    "casey_hudson": ("https://static.wikia.nocookie.net/starwars/images/c/ce/Casey-Hudson.jpg/revision/latest", "https://starwars.fandom.com/", None),
    "manny_perez": ("https://static.wikia.nocookie.net/gtawiki/images/3/3e/ManniLPerez-VoiceActress.png/revision/latest", "https://gta.fandom.com/", None),
    "angela_santalbano": ("https://static.wikia.nocookie.net/residentevil/images/e/e9/Angela_Sant%27Albano.jpg/revision/latest", "https://residentevil.fandom.com/", None),
    "liam_mcintyre": ("https://upload.wikimedia.org/wikipedia/commons/thumb/4/46/Liam_McIntyre_at_53rd_Saturn_Awards_2026.jpg/500px-Liam_McIntyre_at_53rd_Saturn_Awards_2026.jpg", None, None),
    "patrick_gibson": ("https://upload.wikimedia.org/wikipedia/commons/thumb/b/bc/Patrick_Gibson_at_MCM_Brum_2026_01.jpg/500px-Patrick_Gibson_at_MCM_Brum_2026_01.jpg", None, None),
    "rahul_kohli": ("https://upload.wikimedia.org/wikipedia/commons/thumb/4/46/Rahul_Kohli_%2816438196723%29.jpg/960px-Rahul_Kohli_%2816438196723%29.jpg", None, None),
    "ishowspeed": ("https://upload.wikimedia.org/wikipedia/commons/thumb/e/ea/IShowSpeed_at_Chinatown_%28Portrait%29_04.jpg/500px-IShowSpeed_at_Chinatown_%28Portrait%29_04.jpg", None, None),
    "cdawgva": ("https://upload.wikimedia.org/wikipedia/commons/thumb/9/94/CDawgVA%2C_2023.jpg/500px-CDawgVA%2C_2023.jpg", None, None),
    "ohnepixel": ("https://upload.wikimedia.org/wikipedia/commons/3/39/OhnePixel_%28Mark_Zimmermann%29_on_August_20%2C_2026.png", None, None),
    "cellbit": ("https://static.wikia.nocookie.net/ordemparanormal/images/a/a3/Cellbit.jpg/revision/latest?path-prefix=pt-br", "https://ordemparanormal.fandom.com/", None),
    "lilsimsie": ("https://images.squarespace-cdn.com/content/v1/65eb2e27f2c70f03f88f6050/0a5294a8-118b-44b5-a5a1-83f15fdacf45/image.jpg", None, None),
    "chovy": ("https://upload.wikimedia.org/wikipedia/commons/thumb/5/50/Chovy_MSI_2025.jpg/500px-Chovy_MSI_2025.jpg", None, None),
    "donk": ("https://img-cdn.hltv.org/playerbodyshot/xVbHhluSLk5eWQqcYL-bBY.png?ixlib=java-2.1.0&w=400&s=8e517263589f06013ef1459fe040ec82", None, None),
    "zywoo": ("https://upload.wikimedia.org/wikipedia/commons/thumb/3/3b/ZywOo_StarLadder_Budapest_Major_2025.jpg/500px-ZywOo_StarLadder_Budapest_Major_2025.jpg", None, None),
}


def compute_png_luminance(im_rgba: Image.Image) -> float:
    arr = np.array(im_rgba.convert("RGBA"))
    mask = arr[:, :, 3] > 40
    if not mask.any():
        return 255.0
    rgb = arr[mask][:, :3]
    return float((0.299 * rgb[:, 0] + 0.587 * rgb[:, 1] + 0.114 * rgb[:, 2]).mean())


def ensure_svg_dims(svg_text: str) -> str:
    m_svg = re.search(r"<svg\b[^>]*>", svg_text, re.I)
    if not m_svg:
        return svg_text
    tag = m_svg.group(0)
    if re.search(r"\bwidth\s*=", tag, re.I) and re.search(r"\bheight\s*=", tag, re.I):
        return svg_text
    m_vb = re.search(r'viewBox\s*=\s*["\']\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)\s*["\']', tag, re.I)
    if not m_vb:
        return svg_text
    w = max(1, int(round(float(m_vb.group(1)))))
    h = max(1, int(round(float(m_vb.group(2)))))
    if w > 800:
        h = max(1, int(round(h * 500 / w)))
        w = 500
    new_tag = tag[:-1] + f' width="{w}" height="{h}">'
    return svg_text[:m_svg.start()] + new_tag + svg_text[m_svg.end():]


def estimate_svg_luminance(svg_text: str) -> float:
    cleaned = re.sub(r"<mask\b[^>]*>.*?</mask>", "", svg_text, flags=re.I | re.S)
    lums = []
    for h in re.findall(r"(?:fill|stroke|stop-color)\s*[:=]\s*['\"]?#([0-9a-fA-F]{6})\b", cleaned, re.I):
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        lums.append(0.299 * r + 0.587 * g + 0.114 * b)
    for h3 in re.findall(r"(?:fill|stroke|stop-color)\s*[:=]\s*['\"]?#([0-9a-fA-F]{3})\b(?![0-9a-fA-F])", cleaned, re.I):
        r, g, b = int(h3[0] * 2, 16), int(h3[1] * 2, 16), int(h3[2] * 2, 16)
        lums.append(0.299 * r + 0.587 * g + 0.114 * b)
    uniq_lums = list(dict.fromkeys(round(x, 1) for x in lums))
    # Only treat shapes as default-black when they lack fill=, class=, AND style=fill
    has_unstyled_shape = bool(re.search(r"<(path|polygon|rect|circle)\b(?![^>]*(?:\bfill=|\bclass=|fill\s*:))", cleaned, re.I))
    if has_unstyled_shape:
        uniq_lums.extend([0.0, 0.0])
    if not uniq_lums:
        if "white" in cleaned.lower():
            return 240.0
        return 0.0
    # Logos containing pure white (#FFFFFF) foreground text/elements require a dark plate
    if 255.0 in uniq_lums and max(uniq_lums) == 255.0:
        return max(140.0, float(sum(uniq_lums) / len(uniq_lums)))
    return float(sum(uniq_lums) / len(uniq_lums))


def process_one_hero(item: tuple) -> tuple[str, dict | None, str | None]:
    key, spec = item
    kind = spec[0]
    opts = spec[2]
    max_w = opts.get("max_w", 800)
    crop_aspect = opts.get("crop_aspect")
    top_bias = opts.get("top_bias", 0.25)
    fallback_kind = opts.get("fallback_kind", "official")

    try:
        if kind == "url":
            url = spec[1]
            raw = fetch_bytes(url, referer=opts.get("referer"))
            out_path, w, h, b, std = save_hero_webp(key, raw, max_w=max_w, crop_aspect=crop_aspect, top_bias=top_bias)
            if not passes_hero_gate(w, h, b, std):
                raise ValueError(f"Gate fail: {w}x{h} {b}B std={std}")
            src_used = url
        elif kind == "steam_shot":
            appid = spec[1]
            shot_idx = opts.get("shot_idx", 0)
            info = get_steam_appinfo(appid)
            shots = info.get("screenshots", [])
            if shot_idx >= len(shots):
                raise ValueError(f"Steam appid {appid} missing screenshot index {shot_idx}")
            src_used = shots[shot_idx]["path_full"]
            raw = fetch_bytes(src_used)
            out_path, w, h, b, std = save_hero_webp(key, raw, max_w=max_w, crop_aspect=crop_aspect, top_bias=top_bias)
            if not passes_hero_gate(w, h, b, std):
                raise ValueError(f"Gate fail: {w}x{h} {b}B std={std}")
        elif kind == "steam":
            appid = spec[1]
            prefer_shot = opts.get("prefer_screenshot_if_hero_dim", False)
            need_appdetails = ("verify_name" in opts) or prefer_shot

            info = get_steam_appinfo(appid) if need_appdetails else {}
            if "verify_name" in opts:
                app_name = info.get("name", "")
                if not any(tok.lower() in app_name.lower() for tok in opts["verify_name"]):
                    raise ValueError(f"Steam appid {appid} name mismatch: '{app_name}'")

            candidate_urls = [
                f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/library_hero_2x.jpg",
                f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/capsule_616x353.jpg",
                f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/capsule_616x353.jpg",
            ]
            if info:
                for shot in info.get("screenshots", [])[:2]:
                    if shot.get("path_full"):
                        candidate_urls.append(shot["path_full"])
                for mov in info.get("movies", [])[:1]:
                    if mov.get("thumbnail"):
                        candidate_urls.append(mov["thumbnail"])

            chosen = None
            fetched_cache = []
            for idx, u in enumerate(candidate_urls):
                # Lazy fetch appdetails if initial fast URLs didn't work
                try:
                    raw = fetch_bytes(u)
                except Exception:
                    raw = None
                if raw is None or len(raw) < 3000:
                    if not info and idx == 2:
                        info = get_steam_appinfo(appid)
                        for shot in info.get("screenshots", [])[:2]:
                            if shot.get("path_full"):
                                candidate_urls.append(shot["path_full"])
                    continue
                out_path, w, h, b, std = save_hero_webp(key, raw, max_w=max_w)
                if not passes_hero_gate(w, h, b, std):
                    continue
                fetched_cache.append((u, out_path, w, h, b, std))
                if prefer_shot and "library_hero" in u and (std < 28.0 or b < 18000):
                    continue
                chosen = (u, out_path, w, h, b, std)
                break

            if chosen is None and not info:
                info = get_steam_appinfo(appid)
                for shot in info.get("screenshots", [])[:2]:
                    u = shot.get("path_full")
                    if not u:
                        continue
                    try:
                        raw = fetch_bytes(u)
                    except Exception:
                        continue
                    out_path, w, h, b, std = save_hero_webp(key, raw, max_w=max_w)
                    if passes_hero_gate(w, h, b, std):
                        chosen = (u, out_path, w, h, b, std)
                        break

            if chosen is None and fetched_cache:
                chosen = fetched_cache[0]
                # Re-save chosen since loop might have overwritten out_path with failed later candidate
                raw = fetch_bytes(chosen[0])
                out_path, w, h, b, std = save_hero_webp(key, raw, max_w=max_w)
                chosen = (chosen[0], out_path, w, h, b, std)

            if chosen is None:
                raise ValueError(f"All Steam candidates failed gate for {appid}")
            src_used, out_path, w, h, b, std = chosen
        else:
            raise ValueError(f"Unknown kind {kind}")

        entry = {
            "path": f"assets/heroes/{key}.webp",
            "dims": [w, h],
            "bytes": b,
            "kb": round(b / 1024, 1),
            "rgb_std": std,
            "source_url": src_used,
            "fallback_kind": fallback_kind,
        }
        print(f"  [HERO] {key:22s} {w:3d}x{h:3d} {b/1024:5.1f} KB std={std:5.1f} ({fallback_kind})")
        return key, entry, None
    except Exception as e:
        msg = f"hero:{key} -> {e}"
        print(f"  [ERR]  {msg}")
        return key, None, msg


def process_one_logo(item: tuple) -> tuple[str, dict | None, str | None]:
    key, (kind, src, is_kr, fallback_kind) = item
    try:
        if kind == "local_svg":
            if not os.path.exists(src):
                raise FileNotFoundError(src)
            svg_text = ensure_svg_dims(open(src, "r", encoding="utf-8", errors="ignore").read())
            with open(src, "w", encoding="utf-8") as f:
                f.write(svg_text)
            lum = round(estimate_svg_luminance(svg_text), 1)
            plate = "light" if lum < 115 else "dark"
            b = os.path.getsize(src)
            entry = {
                "path": f"assets/logos/{os.path.basename(src)}",
                "kr": is_kr,
                "dims": None,
                "bytes": b,
                "kb": round(b / 1024, 1),
                "lum": lum,
                "plate": plate,
                "source_url": f"local:{os.path.basename(src)}",
                "fallback_kind": fallback_kind,
            }
            print(f"  [LOGO] {key:22s} SVG        {b/1024:5.1f} KB lum={lum:5.1f} plate={plate}")
            return key, entry, None

        if kind == "svg_url":
            raw = fetch_bytes(src)
            svg_text = ensure_svg_dims(raw.decode("utf-8", errors="ignore"))
            out_path = os.path.join(LOGO_DIR, f"{key}.svg")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(svg_text)
            lum = round(estimate_svg_luminance(svg_text), 1)
            plate = "light" if lum < 115 else "dark"
            b = os.path.getsize(out_path)
            entry = {
                "path": f"assets/logos/{key}.svg",
                "kr": is_kr,
                "dims": None,
                "bytes": b,
                "kb": round(b / 1024, 1),
                "lum": lum,
                "plate": plate,
                "source_url": src,
                "fallback_kind": fallback_kind,
            }
            print(f"  [LOGO] {key:22s} SVG        {b/1024:5.1f} KB lum={lum:5.1f} plate={plate}")
            return key, entry, None

        if kind == "steam_logo":
            appid = src
            cands = []
            if is_kr:
                cands.append(f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/logo_koreana_2x.png")
            cands.append(f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/logo_2x.png")
            cands.append(f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/logo.png")
            raw = None
            src_url = None
            for u in cands:
                try:
                    raw = fetch_bytes(u)
                    src_url = u
                    break
                except Exception:
                    continue
            if raw is None:
                html = fetch_bytes(f"https://store.steampowered.com/app/{appid}/?l=koreana").decode("utf-8", errors="ignore")
                m = re.findall(rf"https://[^\"']+?/steam/apps/{appid}/[^\"']*logo[^\"']*\.png", html)
                for u in m:
                    try:
                        raw = fetch_bytes(u)
                        src_url = u
                        break
                    except Exception:
                        continue
            if raw is None:
                raise ValueError(f"No Steam logo found for {appid}")
        elif kind == "url_ref":
            src_url, ref = src
            raw = fetch_bytes(src_url, referer=ref)
        else:
            src_url = src
            raw = fetch_bytes(src_url)

        im = Image.open(BytesIO(raw)).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        im.thumbnail((440, 160), Image.LANCZOS)
        lum = round(compute_png_luminance(im), 1)
        plate = "light" if lum < 115 else "dark"

        q_im = im.quantize(colors=256, method=Image.Quantize.FASTOCTREE)
        out_path = os.path.join(LOGO_DIR, f"{key}.png")
        q_im.save(out_path, "PNG", optimize=True)
        b = os.path.getsize(out_path)
        entry = {
            "path": f"assets/logos/{key}.png",
            "kr": is_kr,
            "dims": [im.width, im.height],
            "bytes": b,
            "kb": round(b / 1024, 1),
            "lum": lum,
            "plate": plate,
            "source_url": src_url,
            "fallback_kind": fallback_kind,
        }
        print(f"  [LOGO] {key:22s} {im.width:3d}x{im.height:3d}    {b/1024:5.1f} KB lum={lum:5.1f} plate={plate}")
        return key, entry, None
    except Exception as e:
        msg = f"logo:{key} -> {e}"
        print(f"  [ERR]  {msg}")
        return key, None, msg


def process_one_portrait(item: tuple) -> tuple[str, dict | None, str | None]:
    key, (url, referer, custom_crop) = item
    try:
        raw = fetch_bytes(url, referer=referer)
        im = Image.open(BytesIO(raw))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, (17, 27, 34, 255))
            im = Image.alpha_composite(bg, im).convert("RGB")
        else:
            im = im.convert("RGB")

        w, h = im.size
        if custom_crop is not None:
            xf, yf, sf = custom_crop
            side = int(round(w * sf))
            x0 = max(0, min(w - side, int(round(w * xf))))
            y0 = max(0, min(h - side, int(round(h * yf))))
            im = im.crop((x0, y0, x0 + side, y0 + side))
        else:
            side = min(w, h)
            if h > w:
                y0 = int(round((h - side) * 0.02))
                im = im.crop((0, y0, side, y0 + side))
            elif w > h:
                x0 = (w - side) // 2
                im = im.crop((x0, 0, x0 + side, side))

        target = min(320, max(240, side))
        if side != target:
            im = im.resize((target, target), Image.LANCZOS)

        out_path = os.path.join(PORTRAIT_DIR, f"{key}.webp")
        im.save(out_path, "WEBP", quality=80, method=6)
        b = os.path.getsize(out_path)
        std = round(float(np.array(im).std()), 2)
        if im.width < 200 or im.height < 200 or std < 15.0:
            raise ValueError(f"Portrait gate fail: {im.width}x{im.height} std={std}")

        entry = {
            "path": f"assets/portraits/{key}.webp",
            "dims": [im.width, im.height],
            "bytes": b,
            "kb": round(b / 1024, 1),
            "rgb_std": std,
            "source_url": url,
            "fallback_kind": "official",
        }
        print(f"  [PORT] {key:22s} {im.width:3d}x{im.height:3d} {b/1024:5.1f} KB std={std:5.1f}")
        return key, entry, None
    except Exception as e:
        msg = f"portrait:{key} -> {e}"
        print(f"  [ERR]  {msg}")
        return key, None, msg


def audit_fonts(manifest: dict):
    print("\n=== 5. FONTS AUDIT ===")
    for fn in sorted(os.listdir(FONTS_DIR)):
        if not fn.endswith(".woff2"):
            continue
        p = os.path.join(FONTS_DIR, fn)
        b = os.path.getsize(p)
        manifest["fonts"][fn] = {
            "path": f"assets/fonts/{fn}",
            "bytes": b,
            "kb": round(b / 1024, 1),
        }
        print(f"  [FONT] {fn:24s} {b/1024:5.1f} KB")


def main():
    manifest = {
        "brand": {},
        "fonts": {},
        "heroes": {},
        "logos": {},
        "portraits": {},
        "totals": {},
        "errors": [],
    }
    copy_brand_kit(manifest)

    print("\n=== 2. HEROES ===")
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for key, entry, err in ex.map(process_one_hero, HERO_SPECS.items()):
            if entry:
                manifest["heroes"][key] = entry
            if err:
                manifest["errors"].append(err)

    print("\n=== 3. LOGOS ===")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for key, entry, err in ex.map(process_one_logo, LOGO_SPECS.items()):
            if entry:
                manifest["logos"][key] = entry
            if err:
                manifest["errors"].append(err)

    print("\n=== 4. PORTRAITS ===")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for key, entry, err in ex.map(process_one_portrait, PORTRAIT_SPECS.items()):
            if entry:
                manifest["portraits"][key] = entry
            if err:
                manifest["errors"].append(err)

    audit_fonts(manifest)

    total_bytes = 0
    breakdown = {}
    for cat in ("brand", "fonts", "heroes", "logos", "portraits"):
        cat_bytes = sum(v["bytes"] for v in manifest[cat].values())
        breakdown[cat] = {"count": len(manifest[cat]), "bytes": cat_bytes, "kb": round(cat_bytes / 1024, 1)}
        total_bytes += cat_bytes
    manifest["totals"] = {
        "total_bytes": total_bytes,
        "total_kb": round(total_bytes / 1024, 1),
        "total_mb": round(total_bytes / (1024 * 1024), 3),
        "breakdown": breakdown,
    }

    out_json = os.path.join(ASSETS_DIR, "manifest.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("\n=== SUMMARY ===")
    for cat, info in breakdown.items():
        print(f"  {cat:10s}: {info['count']:2d} files, {info['kb']:7.1f} KB")
    print(f"  TOTAL RAW : {manifest['totals']['total_kb']:.1f} KB ({manifest['totals']['total_mb']:.3f} MB)")
    print(f"  ERRORS    : {len(manifest['errors'])}")
    for err in manifest["errors"]:
        print("    ERR:", err)


if __name__ == "__main__":
    main()
