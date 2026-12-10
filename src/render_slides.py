#!/usr/bin/env python3
"""
Deterministic 34-Slide Broadcast HTML Builder for TGA 2026 v2.
Reads data/deck_data.json + assets/manifest.json -> writes index.html.
Zero external presentation frameworks.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DECK_DATA_PATH = ROOT / "data" / "deck_data.json"
MANIFEST_PATH = ROOT / "assets" / "manifest.json"
OUTPUT_HTML_PATH = ROOT / "index.html"


def esc(text: Any) -> str:
    return html.escape(str(text or ""), quote=True)


def rich(text: str) -> str:
    """Allow safe <strong> tags inside controlled deck_data strings while escaping others."""
    s = html.escape(text, quote=True)
    return s.replace("&lt;strong&gt;", "<strong>").replace("&lt;/strong&gt;", "</strong>")


class AssetResolver:
    def __init__(self, manifest: dict[str, Any]) -> None:
        self.manifest = manifest

    def brand(self, key: str) -> str:
        return self.manifest["brand"][key]["path"]

    def hero(self, key: str) -> str:
        return self.manifest["heroes"][key]["path"]

    def portrait(self, key: str) -> str:
        return self.manifest["portraits"][key]["path"]

    def logo_info(self, key: str) -> dict[str, Any]:
        return self.manifest["logos"][key]

    def logo_html(self, key: str | None, alt: str = "", cls: str = "", img_style: str = "") -> str:
        if not key:
            return ""
        info = self.logo_info(key)
        plate = info.get("plate", "dark")
        plate_cls = "logo-plate--light" if plate == "light" else "logo-plate--dark"
        extra_cls = f" {cls}" if cls else ""
        style_attr = f' style="{esc(img_style)}"' if img_style else ""
        return (
            f'<div class="logo-plate {plate_cls}{extra_cls}">'
            f'<img src="{esc(info["path"])}" alt="{esc(alt or key)}"{style_attr}/>'
            f"</div>"
        )


def render_topbar(slide: dict[str, Any], total: int) -> str:
    sid = int(slide["id"])
    num_str = f"{sid:02d} / {total:02d}"
    tag = esc(slide.get("section_tag", ""))
    tone = esc(slide.get("tag_tone", "cyan"))
    return f"""
    <header class="tga-topbar">
      <div class="tga-topbar-left">
        <img class="tga-topbar-symbol" src="assets/brand/tga_symbol_gold.svg" alt="TGA Symbol"/>
        <span class="tga-topbar-brand">THE GAME AWARDS 2026</span>
      </div>
      <div class="tga-topbar-right">
        <span class="tga-section-tag {tone}">{tag}</span>
        <span class="tga-counter">{num_str}</span>
      </div>
    </header>"""


def render_head_row(slide: dict[str, Any]) -> str:
    title = esc(slide.get("title", ""))
    sub = esc(slide.get("sub", ""))
    sub_html = f'<div class="tga-h2-sub">{sub}</div>' if sub else ""
    return f"""
    <div class="tga-head-row">
      <h2 class="tga-h2">{title}</h2>
      {sub_html}
    </div>"""


def render_breaking_strip(updates: list[Any], limit: int = 2) -> str:
    if not updates:
        return ""
    items = []
    for u in updates[:limit]:
        if isinstance(u, dict):
            lbl = esc(u.get("title") or u.get("text") or "")
            status = esc(u.get("status") or "속보")
            items.append(f'<span class="tga-badge crimson">{status}</span> <span>{lbl}</span>')
        else:
            items.append(f'<span class="tga-badge crimson">속보</span> <span>{esc(u)}</span>')
    return f'<div class="breaking-strip">{" · ".join(items)}</div>'


# ============================================================
# SLIDE LAYOUT RENDERERS
# ============================================================

def render_opening(slide: dict[str, Any], res: AssetResolver, updates: list[Any]) -> str:
    d = slide["data"]
    tiles = []
    for item in d["goty_mosaic"]:
        tiles.append(f"""
        <div class="mosaic-tile">
          <img src="{esc(res.hero(item['hero']))}" alt="{esc(item['title'])}"/>
          <div class="mosaic-scrim"></div>
          <div class="mosaic-meta">
            <span class="mosaic-title">{esc(item['title'])}</span>
            <span class="mosaic-count">{esc(item['count'])}</span>
          </div>
        </div>""")
    breaking = render_breaking_strip(updates, limit=2)
    return f"""
    <img class="tga-backdrop" src="{esc(res.brand('tga26_closeup'))}" alt="" aria-hidden="true"/>
    <div class="tga-backdrop" aria-hidden="true" style="background:linear-gradient(95deg,rgba(6,11,15,0.92) 0%,rgba(6,11,15,0.68) 48%,rgba(6,11,15,0.38) 100%);"></div>
    <div class="opening-grid">
      <div class="opening-left">
        <div>
          <img class="opening-logo" src="{esc(res.brand('tga_logo_gold'))}" alt="The Game Awards 2026"/>
        </div>
        <div>
          <h1 class="opening-kicker">{esc(d['kicker'])}</h1>
          <div class="opening-sub">{esc(d['sub'])}</div>
        </div>
        <div style="display:flex; flex-direction:column; gap:12px;">
          <div style="display:flex; gap:12px; flex-wrap:wrap;">
            <span class="tga-badge gold">GOTY 6작품 심층 분석</span>
            <span class="tga-badge cyan">부문별 판세 · 이스포츠</span>
            <span class="tga-badge emerald">월드 프리미어 루머 검증</span>
          </div>
          {breaking}
        </div>
      </div>
      <div class="opening-mosaic">
        {''.join(tiles)}
      </div>
    </div>"""


def render_timeline_cast(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    phases_html = []
    for p in d["phases"]:
        cls = "phase-card peak" if p.get("peak") else "phase-card"
        phases_html.append(f"""
        <div class="{cls}">
          <div class="phase-time">{esc(p['time'])} KST</div>
          <div class="phase-name">{esc(p['name'])}</div>
          <div class="phase-desc">{esc(p['desc'])}</div>
        </div>""")

    cast_html = []
    for c in d["cast"]:
        cast_html.append(f"""
        <div class="cast-card">
          <div class="cast-photo">
            <img class="tga-portrait-img" src="{esc(res.portrait(c['portrait']))}" alt="{esc(c['name'])}"/>
          </div>
          <div class="cast-info">
            <div class="cast-name">{esc(c['name'])}</div>
            <div class="cast-role">{esc(c['role'])}</div>
          </div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-body">
      <div class="timeline-row">{''.join(phases_html)}</div>
      <div class="vote-bar-wrap">
        <span class="tga-badge gold">심사 비중</span>
        <div class="vote-bar-track">
          <div class="vote-bar-jury">글로벌 매체 심사위원단 90%</div>
          <div class="vote-bar-fan">10%</div>
        </div>
        <span class="tga-badge cyan">Players' Voice 100% 팬 투표</span>
      </div>
      <div class="cast-strip">{''.join(cast_html)}</div>
    </div>"""


def render_leaderboard_issues(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    rows_html = []
    for r in d["top8"]:
        base_pct = int(round((r["base"] / 9.0) * 88))
        fill_cls = "leader-bar-fill indie" if r.get("indie") else "leader-bar-fill"
        pv_html = '<div class="leader-bar-pv"></div>' if r.get("pv") else ""
        rows_html.append(f"""
        <div class="leader-row">
          <img class="leader-thumb" src="{esc(res.hero(r['hero']))}" alt="{esc(r['title'])}"/>
          <div class="leader-title">{esc(r['title'])}</div>
          <div class="leader-bar-bg">
            <div class="{fill_cls}" style="width:{base_pct}%;"></div>
            {pv_html}
          </div>
          <div class="leader-score">{esc(r['label'])}</div>
        </div>""")

    issues_html = []
    for iss in d["issues"]:
        if iss.get("bullets"):
            pts = "".join(f"<li>{rich(b)}</li>" for b in iss["bullets"])
            body_html = f'<ul class="tga-list" style="gap:8px;">{pts}</ul>'
        else:
            body_html = f'<p style="font-size:22px; line-height:1.42; color:var(--text-2);">{esc(iss["summary"])}</p>'
        issues_html.append(f"""
        <div class="issue-card" style="justify-content:space-between;">
          <div><span class="tga-badge gold">{esc(iss['tag'])}</span></div>
          <h3 class="tga-card-title" style="font-size:30px;">{esc(iss['title'])}</h3>
          {body_html}
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="leader-grid">
      <div class="tga-card" style="gap:12px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h3 class="tga-card-title" style="font-size:28px;">작품별 최다 지명 Top 8</h3>
          <span class="tga-badge cyan">금색 정규 + 하늘색 PV</span>
        </div>
        <div class="leader-rows">{''.join(rows_html)}</div>
      </div>
      <div class="issue-stack">{''.join(issues_html)}</div>
    </div>"""


def render_goty_spotlight(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    scores_html = []
    for sc in d["scores"]:
        scores_html.append(f"""
        <div class="score-pill">
          <span class="score-num">{esc(sc['num'])}</span>
          <span class="score-lbl">{esc(sc['label'])}</span>
        </div>""")

    actor_html = ""
    if d.get("actor"):
        a = d["actor"]
        actor_html = f"""
        <div class="actor-inset">
          <div class="actor-inset-thumb">
            <img class="tga-portrait-img" src="{esc(res.portrait(a['portrait']))}" alt="{esc(a['name'])}"/>
          </div>
          <div>
            <div class="actor-inset-name">{esc(a['name'])}</div>
            <div class="actor-inset-role">{esc(a['role'])}</div>
          </div>
        </div>"""

    specs_html = "".join(f'<span class="spec-chip"><strong>{esc(sp)}</strong></span>' for sp in d["specs"])
    noms_html = "".join(
        f'<span class="nom-chip{" key" if n.get("key") else ""}">{esc(n["label"])}</span>'
        for n in d["noms"]
    )
    praise_items = "".join(f"<li>{rich(p)}</li>" for p in d["praise"])
    debate_items = "".join(f"<li>{rich(p)}</li>" for p in d["debate"])

    p_pct = int(d["praise_pct"])
    d_pct = 100 - p_pct

    logo_block = res.logo_html(d["logo"], alt=d["title_kr"], cls="goty-logo-box")

    return f"""
    {render_topbar(slide, total)}
    <div class="goty-split">
      <div class="goty-poster">
        <img class="goty-poster-bg" src="{esc(res.hero(d['hero']))}" alt="{esc(d['title_kr'])}"/>
        <div class="goty-poster-scrim"></div>
        <div class="goty-poster-top">
          <div class="score-row">{''.join(scores_html)}</div>
          {actor_html}
        </div>
        <div class="goty-poster-bottom">
          {logo_block}
          <div class="spec-row">{specs_html}</div>
        </div>
      </div>

      <div class="goty-dossier">
        <div class="dossier-head">
          <div>
            <h2 class="dossier-title-kr">{esc(d['title_kr'])}</h2>
            <div class="dossier-title-en">{esc(d['title_en'])}</div>
          </div>
          <span class="tga-badge {esc(d['badge_tone'])}" style="font-size:20px; padding:8px 16px;">{esc(d['badge'])}</span>
        </div>

        <div class="nom-chip-row">{noms_html}</div>

        <div class="sentiment-bar-box">
          <div class="sentiment-bar-labels">
            <span style="color:var(--emerald);">{esc(d['praise_label'])}</span>
            <span style="color:var(--amber);">{esc(d['debate_label'])}</span>
          </div>
          <div class="sentiment-bar-track">
            <div style="width:{p_pct}%; background:var(--emerald); border-radius:6px;"></div>
            <div style="width:{d_pct}%; background:var(--amber); border-radius:6px;"></div>
          </div>
        </div>

        <div class="sent-cols">
          <div class="sent-box praise">
            <div><span class="tga-badge emerald">해외 찬사 포인트</span></div>
            <ul class="tga-list">{praise_items}</ul>
          </div>
          <div class="sent-box debate">
            <div><span class="tga-badge amber">논쟁 · 변수</span></div>
            <ul class="tga-list">{debate_items}</ul>
          </div>
        </div>

        <div class="verdict-strip">
          <div class="verdict-text">{esc(d['verdict'])}</div>
          <span class="tga-badge gold">{esc(d['verdict_tag'])}</span>
        </div>
      </div>
    </div>"""


def render_nominee_lis(items: list[dict[str, Any]]) -> str:
    out = []
    for it in items:
        cls = ' class="lead"' if it.get("lead") else ""
        badge = f'<span class="nom-badge">{esc(it["badge"])}</span>' if it.get("badge") else ""
        out.append(f'<li{cls}><span class="nom-name">{esc(it["name"])}</span>{badge}</li>')
    return "".join(out)


def render_three_col_visual(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    cols = []
    for col in slide["data"]["columns"]:
        cls = "tga-card featured" if col.get("featured") else "tga-card"
        # Build top visual: either single hero + logo or dual mini hero strip
        if col.get("hero_2"):
            l1 = res.logo_html(col.get("logo"), alt=col["title"], img_style="max-height:36px; max-width:160px;")
            l2 = res.logo_html(col.get("logo_2"), alt=col["title"], img_style="max-height:36px; max-width:160px;")
            banner_html = f"""
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; flex-shrink:0;">
              <div class="col-hero-banner" style="height:142px;">
                <img class="hero-cover" src="{esc(res.hero(col['hero']))}" alt="{esc(col['title'])}"/>
                <div class="banner-scrim"></div>
                <div class="banner-caption">{l1}</div>
              </div>
              <div class="col-hero-banner" style="height:142px;">
                <img class="hero-cover" src="{esc(res.hero(col['hero_2']))}" alt="{esc(col['title'])}"/>
                <div class="banner-scrim"></div>
                <div class="banner-caption">{l2}</div>
              </div>
            </div>"""
        else:
            l1 = res.logo_html(col.get("logo"), alt=col["title"], img_style="max-height:42px; max-width:210px;")
            banner_html = f"""
            <div class="col-hero-banner">
              <img class="hero-cover" src="{esc(res.hero(col['hero']))}" alt="{esc(col['title'])}"/>
              <div class="banner-scrim"></div>
              <div class="banner-caption">{l1}</div>
            </div>"""

        cols.append(f"""
        <div class="{cls}">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <h3 class="tga-card-title">{esc(col['title'])}</h3>
            <span class="tga-cat-pill">{esc(col['en'])}</span>
          </div>
          {banner_html}
          <ul class="tga-nominees">{render_nominee_lis(col['items'])}</ul>
          <div class="insight-foot">{esc(col['insight'])}</div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-grid-3">{''.join(cols)}</div>"""


def render_two_col_visual_strip(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    panels = []
    for p in d["panels"]:
        cls = "tga-card featured" if p.get("featured") else "tga-card"
        panels.append(f"""
        <div class="{cls}">
          <div style="display:flex; justify-content:space-between; align-items:baseline;">
            <h3 class="tga-card-title">{esc(p['title'])}</h3>
            <span class="tga-badge cyan">{esc(p['en'])}</span>
          </div>
          <ul class="tga-nominees">{render_nominee_lis(p['items'])}</ul>
          <div class="insight-foot">{esc(p['insight'])}</div>
        </div>""")

    strip_tiles = []
    for st in d["strip"]:
        logo_tag = res.logo_html(st.get("logo"), alt=st["title"], img_style="max-height:34px; max-width:140px;")
        strip_tiles.append(f"""
        <div class="mini-visual-tile" style="height:175px;">
          <img src="{esc(res.hero(st['hero']))}" alt="{esc(st['title'])}"/>
          <div class="tile-scrim"></div>
          <div style="position:absolute; left:14px; right:14px; bottom:12px; display:flex; align-items:flex-end; justify-content:space-between; gap:10px;">
            <span style="font-size:20px; font-weight:700; color:var(--text-1);">{esc(st['title'])}</span>
            {logo_tag}
          </div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-body">
      <div class="tga-grid-2" style="flex:1.15;">{''.join(panels)}</div>
      <div class="tga-grid-4" style="flex:0 0 175px;">{''.join(strip_tiles)}</div>
    </div>"""


def render_performance_5(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    cards = []
    for n in slide["data"]["nominees"]:
        cls = "perf-card lead" if n.get("lead") else "perf-card"
        logo_corner = ""
        if n.get("logo"):
            logo_corner = (
                f'<div style="position:absolute; top:10px; right:10px; z-index:4;">'
                f'{res.logo_html(n["logo"], alt=n["role"], img_style="max-height:36px; max-width:118px;")}'
                f"</div>"
            )
        cards.append(f"""
        <div class="{cls}">
          <div class="perf-photo-box">
            <img class="tga-portrait-img" src="{esc(res.portrait(n['portrait']))}" alt="{esc(n['actor'])}"/>
            <div style="position:absolute; inset:0; background:linear-gradient(180deg,transparent 55%,rgba(6,11,15,0.84) 100%);"></div>
            <div style="position:absolute; left:12px; bottom:12px;">
              <span class="tga-badge on-art {esc(n['tone'])}">{esc(n['badge'])}</span>
            </div>
            {logo_corner}
          </div>
          <div class="perf-body">
            <div class="perf-actor">{esc(n['actor'])}</div>
            <div class="perf-role">{esc(n['role'])}</div>
            <div><span class="tga-badge slate">{esc(n.get('game', ''))}</span></div>
            <div class="perf-note-box">{esc(n['note'])}</div>
          </div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-grid-5">{''.join(cards)}</div>"""


def render_two_col_covers(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    panels = []
    for p in slide["data"]["panels"]:
        cls = "tga-card featured" if p.get("featured") else "tga-card"
        vis_html = []
        for v in p["visuals"]:
            l_html = res.logo_html(v.get("logo"), alt=v["label"], img_style="max-height:36px; max-width:150px;")
            vis_html.append(f"""
            <div class="mini-visual-tile" style="height:164px;">
              <img src="{esc(res.hero(v['hero']))}" alt="{esc(v['label'])}"/>
              <div class="tile-scrim"></div>
              <div style="position:absolute; left:12px; right:12px; bottom:10px; display:flex; flex-direction:column; gap:6px; align-items:flex-start;">
                {l_html}
                <span style="font-size:20px; font-weight:700; color:var(--text-1);">{esc(v['label'])}</span>
              </div>
            </div>""")
        panels.append(f"""
        <div class="{cls}">
          <div style="display:flex; justify-content:space-between; align-items:baseline; gap:10px;">
            <h3 class="tga-card-title">{esc(p['title'])}</h3>
            <span class="tga-badge gold">{esc(p['en'])}</span>
          </div>
          <div class="mini-thumb-strip">{''.join(vis_html)}</div>
          <ul class="tga-nominees">{render_nominee_lis(p['items'])}</ul>
          <div class="insight-foot">{esc(p['insight'])}</div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-grid-2">{''.join(panels)}</div>"""


def render_multi_creators(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    mp = d["multiplayer"]
    cr = d["creators"]

    mp_vis = []
    for v in mp["visuals"]:
        mp_vis.append(f"""
        <div class="mini-visual-tile" style="height:132px;">
          <img src="{esc(res.hero(v['hero']))}" alt="{esc(v['label'])}"/>
          <div class="tile-scrim"></div>
          <div class="tile-label">{esc(v['label'])}</div>
        </div>""")

    cr_cards = []
    for idx, c in enumerate(cr["items"]):
        span_cls = " hero-span" if idx == 0 else ""
        photo_size = "width:168px; height:168px;" if idx == 0 else "width:144px; height:144px;"
        cr_cards.append(f"""
        <div class="creator-card{span_cls}">
          <div class="creator-photo" style="{photo_size}">
            <img class="tga-portrait-img" src="{esc(res.portrait(c['portrait']))}" alt="{esc(c['name'])}"/>
          </div>
          <div class="creator-meta">
            <div style="font-family:var(--font-display); font-size:24px; font-weight:800; color:var(--text-1);">{esc(c['name'])}</div>
            <div><span class="tga-badge gold" style="padding:4px 10px;">{esc(c['badge'])}</span></div>
            <div style="font-size:20px; color:var(--text-2); line-height:1.35;">{esc(c['note'])}</div>
          </div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div style="display:grid; grid-template-columns:0.86fr 1.14fr; gap:22px; flex:1; min-height:0;">
      <div class="tga-card featured">
        <div style="display:flex; justify-content:space-between; align-items:baseline;">
          <h3 class="tga-card-title">{esc(mp['title'])}</h3>
          <span class="tga-badge cyan">협동 vs 경쟁</span>
        </div>
        <div class="mini-thumb-strip">{''.join(mp_vis)}</div>
        <ul class="tga-nominees">{render_nominee_lis(mp['items'])}</ul>
        <div class="insight-foot">{esc(mp['insight'])}</div>
      </div>

      <div class="tga-card">
        <div style="display:flex; justify-content:space-between; align-items:baseline;">
          <h3 class="tga-card-title">{esc(cr['title'])}</h3>
          <span class="tga-badge gold">CONTENT CREATOR</span>
        </div>
        <div class="creator-grid">{''.join(cr_cards)}</div>
      </div>
    </div>"""


def render_esports_focus(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    player_cards = []
    for pl in d["players"]:
        cls = "esports-player-card kr-focus" if pl.get("kr") else "esports-player-card"
        tone = "gold" if pl.get("kr") else "cyan"
        team_logo_html = res.logo_html(
            pl["team_logo"],
            alt=pl["team"],
            cls="esports-team-logo",
            img_style="max-height:38px; max-width:90px;",
        )
        player_cards.append(f"""
        <div class="{cls}">
          <div class="esports-photo">
            <img class="tga-portrait-img" src="{esc(res.portrait(pl['portrait']))}" alt="{esc(pl['name'])}"/>
            <div style="position:absolute; inset:0; background:linear-gradient(180deg,transparent 50%,rgba(6,11,15,0.85) 100%);"></div>
            <div style="position:absolute; left:14px; bottom:14px;">
              <span class="tga-badge {tone}">{esc(pl['badge'])}</span>
            </div>
            {team_logo_html}
          </div>
          <div style="padding:6px 4px 2px; display:flex; flex-direction:column; gap:8px; flex:1;">
            <div style="font-family:var(--font-display); font-size:28px; font-weight:800; color:var(--text-1);">{esc(pl['name'])}</div>
            <div style="font-size:21px; font-weight:700; color:var(--gold-bright);">{esc(pl['team'])}</div>
            <div style="font-size:21px; color:var(--text-2); line-height:1.38; margin-top:auto; background:var(--bg-surface); border:1px solid var(--border); border-radius:12px; padding:12px 14px;">{esc(pl['note'])}</div>
          </div>
        </div>""")

    cats_html = []
    for c in d["categories"]:
        cats_html.append(f"""
        <div class="tga-card" style="padding:18px 20px; gap:10px;">
          <h3 class="tga-card-title" style="font-size:26px;">{esc(c['title'])}</h3>
          <ul class="tga-nominees">{render_nominee_lis(c['items'])}</ul>
        </div>""")

    reddit_lis = "".join(f"<li>{esc(t)}</li>" for t in d["reddit_tension"])

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div style="display:grid; grid-template-columns:1.12fr 0.88fr; gap:22px; flex:1; min-height:0;">
      <div style="display:flex; flex-direction:column; gap:16px; min-height:0;">
        <div class="tga-grid-3" style="flex:1;">{''.join(player_cards)}</div>
        <div class="tga-card" style="flex:0 0 auto; border-color:var(--crimson-border); padding:16px 20px;">
          <div style="display:flex; align-items:center; gap:12px;">
            <span class="tga-badge crimson">해외 레딧 r/PedroPeepos 온도차</span>
            <span style="font-size:20px; font-weight:700; color:var(--text-1);">LCK 기대감 vs 서구권 CS2 대세론</span>
          </div>
          <ul class="tga-list">{reddit_lis}</ul>
        </div>
      </div>
      <div style="display:flex; flex-direction:column; gap:16px; min-height:0;">
        {''.join(cats_html)}
      </div>
    </div>"""


def render_snub_pv(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    cd = d["crimson_desert"]
    cd_logo = res.logo_html(cd["logo"], alt="붉은사막", img_style="max-height:84px; max-width:340px;")
    cd_pts = "".join(f"<li>{esc(p)}</li>" for p in cd["points"])

    pv_rows = []
    for item in d["pv_final5"]:
        bar_color = "var(--gold)" if item["rank"] == 1 else ("var(--emerald)" if item["rank"] == 2 else "var(--cyan)")
        pv_rows.append(f"""
        <div style="display:grid; grid-template-columns:78px 1fr 140px; align-items:center; gap:14px; background:var(--bg-surface); border:1px solid var(--border); border-radius:14px; padding:10px 14px;">
          <img src="{esc(res.hero(item['hero']))}" alt="{esc(item['name'])}" style="width:78px; height:52px; border-radius:8px; object-fit:cover; display:block;"/>
          <div style="min-width:0; display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; justify-content:space-between; align-items:baseline; gap:8px;">
              <span style="font-size:22px; font-weight:800; color:var(--text-1);">{item['rank']}. {esc(item['name'])}</span>
              <span style="font-size:20px; color:var(--text-3);">{esc(item['studio'])}</span>
            </div>
            <div style="height:12px; border-radius:6px; background:rgba(244,239,230,0.08); overflow:hidden;">
              <div style="width:{item['pct']}%; height:100%; background:{bar_color}; border-radius:6px;"></div>
            </div>
          </div>
          <span class="tga-badge slate" style="justify-content:center;">{esc(item['badge'])}</span>
        </div>""")

    pv_pts = "".join(f"<li>{esc(p)}</li>" for p in d["pv_notes"])

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-grid-2">
      <div class="tga-card featured" style="padding:0; overflow:hidden;">
        <div style="position:relative; height:270px; overflow:hidden; flex-shrink:0;">
          <img src="{esc(res.hero(cd['hero']))}" alt="붉은사막" style="width:100%; height:100%; object-fit:cover; display:block;"/>
          <div style="position:absolute; inset:0; background:linear-gradient(90deg,rgba(6,11,15,0.92) 0%,rgba(6,11,15,0.28) 100%);"></div>
          <div style="position:absolute; left:24px; bottom:20px; display:flex; flex-direction:column; gap:10px; align-items:flex-start;">
            <span class="tga-badge crimson">본상 스넙 논란</span>
            {cd_logo}
          </div>
        </div>
        <div style="padding:20px 24px; display:flex; flex-direction:column; gap:16px; flex:1;">
          <div class="tga-grid-2" style="flex:0 0 auto; gap:14px;">
            <div style="background:var(--emerald-soft); border:1px solid var(--emerald-border); border-radius:12px; padding:14px 16px;">
              <div style="font-size:20px; font-weight:700; color:#8ff0be;">외부 수상</div>
              <div style="font-size:21px; font-weight:800; color:var(--text-1); margin-top:4px;">{esc(cd['awards'])}</div>
            </div>
            <div style="background:var(--crimson-soft); border:1px solid var(--crimson-border); border-radius:12px; padding:14px 16px;">
              <div style="font-size:20px; font-weight:700; color:#ffb3ae;">TGA 2026</div>
              <div style="font-size:21px; font-weight:800; color:var(--text-1); margin-top:4px;">{esc(cd['tga_status'])}</div>
            </div>
          </div>
          <ul class="tga-list">{cd_pts}</ul>
        </div>
      </div>

      <div class="tga-card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h3 class="tga-card-title">Players' Voice 최종 5파전</h3>
          <span class="tga-badge gold">100% 팬 투표</span>
        </div>
        <div style="display:flex; flex-direction:column; gap:10px; flex:1; justify-content:space-between;">
          {''.join(pv_rows)}
        </div>
        <div style="background:var(--bg-panel); border:1px solid var(--border); border-radius:12px; padding:14px 18px;">
          <ul class="tga-list">{pv_pts}</ul>
        </div>
      </div>
    </div>"""


def render_rumor_map(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    tier_colors = {
        "S": "#45c486",
        "A": "#d6b168",
        "BC": "#e89444",
        "D": "#e24a42",
    }
    svg_nodes = []
    for nd in d["nodes"]:
        c = tier_colors[nd["tier"]]
        tx = nd["x"] - 16 if nd["align"] == "end" else nd["x"] + 16
        svg_nodes.append(
            f'<circle cx="{nd["x"]}" cy="{nd["y"]}" r="8" fill="{c}"/>'
            f'<text x="{tx}" y="{nd["y"] + 6}" text-anchor="{nd["align"]}" '
            f'font-family="SUIT, sans-serif" font-size="18" font-weight="700" fill="#f4efe6" '
            f'style="paint-order:stroke; stroke:#0b1217; stroke-width:6px; stroke-linejoin:round;">'
            f'{esc(nd["label"])}</text>'
        )

    svg_chart = f"""
    <svg viewBox="0 0 1060 570" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" role="img" aria-label="루머 공신력 맵">
      <rect x="110" y="14" width="930" height="192" rx="12" fill="rgba(69,196,134,0.10)" stroke="rgba(69,196,134,0.35)"/>
      <rect x="110" y="216" width="930" height="122" rx="12" fill="rgba(214,177,104,0.10)" stroke="rgba(214,177,104,0.35)"/>
      <rect x="110" y="348" width="930" height="96" rx="12" fill="rgba(232,148,68,0.10)" stroke="rgba(232,148,68,0.35)"/>
      <rect x="110" y="454" width="930" height="66" rx="12" fill="rgba(226,74,66,0.12)" stroke="rgba(226,74,66,0.38)"/>
      <g font-family="Paperlogy, SUIT, sans-serif" font-size="19" font-weight="800">
        <text x="12" y="114" fill="#45c486">TIER S</text>
        <text x="12" y="282" fill="#d6b168">TIER A</text>
        <text x="12" y="402" fill="#e89444">TIER B/C</text>
        <text x="12" y="494" fill="#e24a42">TIER D</text>
      </g>
      <g font-family="SUIT, sans-serif" font-size="18" font-weight="700" fill="#99a6b2">
        <text x="122" y="554">11월 하순</text>
        <text x="330" y="554">12.03~05 케일리 티저</text>
        <text x="605" y="554">12.06~08 EIDR·백엔드</text>
        <text x="860" y="554" fill="#ffb3ae">12.09~10 개막 직전</text>
      </g>
      {''.join(svg_nodes)}
    </svg>"""

    tier_cards = []
    for t in d["tiers"]:
        tier_cards.append(f"""
        <div style="background:var(--bg-surface); border:1px solid var(--border); border-radius:14px; padding:14px 18px; display:flex; flex-direction:column; gap:8px;">
          <div><span class="tga-badge {esc(t['tone'])}">{esc(t['tier'])}</span></div>
          <div style="font-size:21px; line-height:1.35; color:var(--text-1);">{esc(t['desc'])}</div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div style="display:grid; grid-template-columns:1.38fr 0.62fr; gap:22px; flex:1; min-height:0;">
      <div class="tga-card" style="padding:18px 20px;">
        {svg_chart}
      </div>
      <div style="display:flex; flex-direction:column; gap:12px; min-height:0;">
        {''.join(tier_cards)}
        <div class="tga-card featured" style="padding:16px 18px; margin-top:auto;">
          <span class="tga-badge cyan" style="align-self:flex-start;">Disney+ EIDR 포착</span>
          <p style="font-size:21px; line-height:1.38; color:var(--text-1);">{esc(d['eidr_summary'])}</p>
        </div>
      </div>
    </div>"""


def render_rumor_dual_hero(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    cards_html = []
    for c in slide["data"]["cards"]:
        tone = esc(c.get("tone", "emerald"))
        tier_cls = "tier-s" if tone in ("emerald", "cyan") else "tier-a"
        logo_corner = res.logo_html(c.get("logo"), alt=c["title_kr"], cls="rumor-logo-corner")

        portraits_corner = ""
        if c.get("portraits"):
            p_chips = []
            for pt in c["portraits"]:
                p_chips.append(f"""
                <div style="display:flex; align-items:center; gap:8px; background:rgba(6,11,15,0.88); border:1px solid var(--gold-border); border-radius:12px; padding:5px 12px 5px 5px;">
                  <img class="tga-portrait-img" src="{esc(res.portrait(pt['portrait']))}" alt="{esc(pt['name'])}" style="width:58px; height:58px; border-radius:8px;"/>
                  <span style="font-size:20px; font-weight:700; color:var(--text-1);">{esc(pt['name'])}</span>
                </div>""")
            portraits_corner = f'<div style="display:flex; gap:10px;">{"".join(p_chips)}</div>'

        bullets = "".join(f"<li>{rich(b)}</li>" for b in c["bullets"])
        cards_html.append(f"""
        <div class="tga-card {tier_cls}">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:10px;">
            <span class="tga-badge {tone}">{esc(c['tier'])}</span>
            <span class="tga-badge slate">{esc(c['date'])}</span>
          </div>
          <div class="rumor-hero-banner">
            <img class="hero-img" src="{esc(res.hero(c['hero']))}" alt="{esc(c['title_kr'])}"/>
            <div class="rumor-hero-scrim"></div>
            <div class="rumor-hero-overlay">
              <div>
                <h3 class="tga-card-title" style="font-size:34px;">{esc(c['title_kr'])}</h3>
                <div class="tga-card-sub" style="color:var(--text-2);">{esc(c['title_en'])}</div>
              </div>
              {logo_corner}
              {portraits_corner}
            </div>
          </div>
          <div class="source-strip">
            <span>{esc(c['source'])}</span>
          </div>
          <ul class="tga-list" style="margin-top:4px;">{bullets}</ul>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-grid-2">{''.join(cards_html)}</div>"""


def render_korean_confirmed(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    cards_html = []
    for c in d["cards"]:
        logo_corner = res.logo_html(c.get("logo"), alt=c["title_kr"], cls="rumor-logo-corner")
        bullets = "".join(f"<li>{rich(b)}</li>" for b in c["bullets"])
        cards_html.append(f"""
        <div class="tga-card featured">
          <div><span class="tga-badge gold">{esc(c['badge'])}</span></div>
          <div class="rumor-hero-banner" style="height:280px;">
            <img class="hero-img" src="{esc(res.hero(c['hero']))}" alt="{esc(c['title_kr'])}"/>
            <div class="rumor-hero-scrim"></div>
            <div class="rumor-hero-overlay">
              <div>
                <h3 class="tga-card-title" style="font-size:34px;">{esc(c['title_kr'])}</h3>
                <div class="tga-card-sub" style="color:var(--text-2);">{esc(c['title_en'])}</div>
              </div>
              {logo_corner}
            </div>
          </div>
          <ul class="tga-list">{bullets}</ul>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-body">
      <div class="tga-grid-2">{''.join(cards_html)}</div>
      <div class="verdict-strip">
        <div class="verdict-text">{esc(d['crossfire'])}</div>
        <span class="tga-badge emerald">K-게임 3종 공식 확정</span>
      </div>
    </div>"""


def render_global_confirmed_5(slide: dict[str, Any], res: AssetResolver, total: int, updates: list[Any]) -> str:
    items = slide["data"]["items"]
    cards = []
    for idx, it in enumerate(items):
        logo_tag = res.logo_html(it.get("logo"), alt=it["title"], img_style="max-height:40px; max-width:160px;")
        cards.append(f"""
        <div class="tga-card" style="padding:0; overflow:hidden;">
          <div class="rumor-hero-banner" style="height:200px; border-radius:0; border:none;">
            <img class="hero-img" src="{esc(res.hero(it['hero']))}" alt="{esc(it['title'])}"/>
            <div class="rumor-hero-scrim"></div>
            <div style="position:absolute; left:16px; top:14px; z-index:4;">
              <span class="tga-badge on-art cyan">{esc(it['badge'])}</span>
            </div>
            <div class="rumor-hero-overlay">
              <div>
                <h3 class="tga-card-title" style="font-size:28px;">{esc(it['title'])}</h3>
                <div class="tga-card-sub" style="color:var(--text-2); font-size:20px;">{esc(it['studio'])}</div>
              </div>
              {logo_tag}
            </div>
          </div>
          <div style="padding:16px 20px; font-size:21px; line-height:1.38; color:var(--text-2);">
            {esc(it['desc'])}
          </div>
        </div>""")

    top_row = "".join(cards[:3])
    bot_row = "".join(cards[3:])
    breaking = render_breaking_strip(updates, limit=2)
    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="tga-body">
      {breaking}
      <div class="tga-grid-3" style="flex:1;">{top_row}</div>
      <div class="tga-grid-2" style="flex:0.95;">{bot_row}</div>
    </div>"""


def render_rumor_quad(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    cards = []
    for c in slide["data"]["cards"]:
        tone = esc(c.get("tone", "amber"))
        tier_cls = "tier-a" if tone == "gold" else "tier-b"
        cards.append(f"""
        <div class="quad-card {tier_cls}">
          <div class="quad-art">
            <img src="{esc(res.hero(c['hero']))}" alt="{esc(c['title'])}"/>
            <div style="position:absolute; inset:0; background:linear-gradient(90deg,transparent 65%,rgba(17,27,34,0.95) 100%);"></div>
            <div style="position:absolute; left:14px; top:14px; z-index:4;">
              <span class="tga-badge on-art {tone}">{esc(c['tier'])}</span>
            </div>
          </div>
          <div class="quad-info">
            <div>
              <h3 class="tga-card-title" style="font-size:30px;">{esc(c['title'])}</h3>
              <div class="tga-card-sub" style="margin-top:4px;">{esc(c['studio'])}</div>
            </div>
            <div class="source-strip" style="padding:10px 14px;">{esc(c['source'])}</div>
            <p style="font-size:21px; line-height:1.38; color:var(--text-2);">{esc(c['desc'])}</p>
          </div>
        </div>""")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div class="quad-grid">{''.join(cards)}</div>"""


def render_tier_cd(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    c_cards = []
    for c in d["tier_c"]:
        c_cards.append(f"""
        <div class="tga-card tier-c" style="flex:1; padding:0; overflow:hidden;">
          <div class="rumor-hero-banner" style="height:190px; border-radius:0; border:none;">
            <img class="hero-img" src="{esc(res.hero(c['hero']))}" alt="{esc(c['title'])}"/>
            <div class="rumor-hero-scrim"></div>
            <div style="position:absolute; left:16px; top:14px; z-index:4;">
              <span class="tga-badge on-art amber">{esc(c['tier'])}</span>
            </div>
            <div class="rumor-hero-overlay">
              <h3 class="tga-card-title" style="font-size:28px;">{esc(c['title'])}</h3>
            </div>
          </div>
          <div style="padding:16px 20px; display:flex; flex-direction:column; gap:10px;">
            <div style="font-size:20px; font-weight:700; color:var(--amber);">{esc(c['source'])}</div>
            <p style="font-size:21px; line-height:1.38; color:var(--text-2);">{esc(c['desc'])}</p>
          </div>
        </div>""")

    d_rows = []
    for idx, item in enumerate(d["tier_d"], 1):
        d_rows.append(f"""
        <div style="display:grid; grid-template-columns:280px 210px 1fr; align-items:center; gap:12px; padding:11px 16px; border-radius:12px; background:var(--bg-surface); border:1px solid var(--border);">
          <span style="font-size:21px; font-weight:800; color:var(--text-1);">{idx}. {esc(item['title'])}</span>
          <span class="tga-badge slate" style="justify-content:center;">{esc(item['source'])}</span>
          <span style="font-size:20px; color:var(--text-2);">{esc(item['reason'])}</span>
        </div>""")

    hl_logo = res.logo_html("halflife", alt="Half-Life", img_style="max-height:36px;")

    return f"""
    {render_topbar(slide, total)}
    {render_head_row(slide)}
    <div style="display:grid; grid-template-columns:0.78fr 1.22fr; gap:22px; flex:1; min-height:0;">
      <div style="display:flex; flex-direction:column; gap:18px; min-height:0;">
        {''.join(c_cards)}
      </div>
      <div class="tga-card tier-d">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
          <div style="display:flex; align-items:center; gap:12px;">
            <span class="tga-badge crimson">TIER D · DEBUNKED</span>
            <h3 class="tga-card-title">불참 · 반박 확정 7선</h3>
          </div>
          {hl_logo}
        </div>
        <div style="display:flex; flex-direction:column; justify-content:space-between; gap:10px; flex:1; min-height:0;">
          {''.join(d_rows)}
        </div>
      </div>
    </div>"""


def render_closing(slide: dict[str, Any], res: AssetResolver, total: int) -> str:
    d = slide["data"]
    axes_html = []
    for ax in d["axes"]:
        pair_html = f'<div class="axis-pair">{esc(ax["pair"])}</div>' if ax.get("pair") else ""
        axes_html.append(f"""
        <div class="axis-card">
          <div>
            <div class="axis-num">{esc(ax['num'])}</div>
            <h3 class="axis-title" style="margin-top:12px;">{esc(ax['title'])}</h3>
          </div>
          <p class="axis-desc">{esc(ax['desc'])}</p>
          {pair_html}
        </div>""")

    return f"""
    <img class="tga-backdrop" src="{esc(res.brand('tga26_bg'))}" alt="" aria-hidden="true"/>
    <div class="tga-backdrop" aria-hidden="true" style="background:linear-gradient(180deg,rgba(6,11,15,0.78) 0%,rgba(6,11,15,0.88) 100%);"></div>
    {render_topbar(slide, total)}
    <div style="display:flex; align-items:center; justify-content:space-between; gap:24px; margin-top:6px;">
      <div>
        <h2 class="tga-h2" style="font-size:54px;">{esc(slide['title'])}</h2>
        <div style="font-size:23px; font-weight:700; color:var(--gold-bright); margin-top:8px;">{esc(slide['sub'])}</div>
      </div>
      <img src="{esc(res.brand('tga_symbol_gold'))}" alt="TGA Symbol" style="height:86px; width:auto; flex-shrink:0;"/>
    </div>
    <div class="closing-axes">{''.join(axes_html)}</div>
    <div class="verdict-strip">
      <div class="verdict-text" style="font-size:25px;">{esc(d['epilogue'])}</div>
      <span class="tga-badge gold">THE GAME AWARDS 2026</span>
    </div>"""


LAYOUT_DISPATCH = {
    "opening": lambda s, r, t, u: render_opening(s, r, u),
    "timeline_cast": lambda s, r, t, u: render_timeline_cast(s, r, t),
    "leaderboard_issues": lambda s, r, t, u: render_leaderboard_issues(s, r, t),
    "goty_spotlight": lambda s, r, t, u: render_goty_spotlight(s, r, t),
    "three_col_visual": lambda s, r, t, u: render_three_col_visual(s, r, t),
    "two_col_visual_strip": lambda s, r, t, u: render_two_col_visual_strip(s, r, t),
    "performance_5": lambda s, r, t, u: render_performance_5(s, r, t),
    "two_col_covers": lambda s, r, t, u: render_two_col_covers(s, r, t),
    "multi_creators": lambda s, r, t, u: render_multi_creators(s, r, t),
    "esports_focus": lambda s, r, t, u: render_esports_focus(s, r, t),
    "snub_pv": lambda s, r, t, u: render_snub_pv(s, r, t),
    "rumor_map": lambda s, r, t, u: render_rumor_map(s, r, t),
    "rumor_dual_hero": lambda s, r, t, u: render_rumor_dual_hero(s, r, t),
    "korean_confirmed": lambda s, r, t, u: render_korean_confirmed(s, r, t),
    "global_confirmed_5": lambda s, r, t, u: render_global_confirmed_5(s, r, t, u),
    "rumor_quad": lambda s, r, t, u: render_rumor_quad(s, r, t),
    "tier_cd": lambda s, r, t, u: render_tier_cd(s, r, t),
    "closing": lambda s, r, t, u: render_closing(s, r, t),
}


def build_html(deck_data: dict[str, Any], manifest: dict[str, Any]) -> str:
    resolver = AssetResolver(manifest)
    slides = deck_data["slides"]
    total = len(slides)
    updates = deck_data.get("breaking_updates", [])
    title = esc(deck_data.get("meta", {}).get("title", "THE GAME AWARDS 2026"))

    sections_html = []
    for idx, slide in enumerate(slides):
        layout = slide["layout"]
        renderer = LAYOUT_DISPATCH.get(layout)
        if renderer is None:
            raise ValueError(f"Unknown layout {layout!r} on slide #{slide['id']}")
        inner_html = renderer(slide, resolver, total, updates)
        active_cls = " active" if idx == 0 else ""
        notes_text = esc(slide.get("notes", ""))
        sections_html.append(
            f'<section class="tga-slide slide{active_cls}" id="slide-{int(slide["id"]):02d}" data-title="{esc(slide.get("title", ""))}">'
            f"{inner_html}"
            f'<aside class="notes">{notes_text}</aside>'
            f"</section>"
        )

    font_style_block = """<style id="tga-fonts">
@font-face {
  font-family: 'Paperlogy';
  src: url('assets/fonts/Paperlogy-700.woff2') format('woff2');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Paperlogy';
  src: url('assets/fonts/Paperlogy-800.woff2') format('woff2');
  font-weight: 800;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'SUIT';
  src: url('assets/fonts/SUIT-500.woff2') format('woff2');
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'SUIT';
  src: url('assets/fonts/SUIT-700.woff2') format('woff2');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
</style>"""

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>{title}</title>
  <link rel="stylesheet" href="src/engine/tga-deck.css"/>
  {font_style_block}
</head>
<body>
  <div class="tga-viewport">
    <main class="tga-stage" role="main">
      {''.join(sections_html)}
    </main>
  </div>

  <div class="tga-overview" id="tga-overview" data-overview aria-hidden="true">
    <div class="tga-overview-header">
      <div class="tga-overview-title">THE GAME AWARDS 2026 · 전체 슬라이드 34장</div>
      <button type="button" class="tga-overview-close" id="tga-overview-close">닫기 (ESC / O)</button>
    </div>
    <div class="tga-overview-grid" id="tga-overview-grid"></div>
  </div>

  <div class="tga-notes-drawer" id="tga-notes-drawer" data-notes-drawer aria-hidden="true">
    <div class="tga-notes-drawer-head">
      <span id="tga-notes-meta">SPEAKER NOTES</span>
      <span>N 키로 닫기</span>
    </div>
    <div class="tga-notes-drawer-body" id="tga-notes-body"></div>
  </div>

  <script src="src/engine/tga-deck.js"></script>
</body>
</html>
"""


def main() -> int:
    deck_data = json.loads(DECK_DATA_PATH.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    html_out = build_html(deck_data, manifest)
    OUTPUT_HTML_PATH.write_text(html_out, encoding="utf-8")
    print(f"[OK] Rendered {len(deck_data['slides'])} slides -> {OUTPUT_HTML_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
