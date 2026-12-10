#!/usr/bin/env python3
"""
6:00 AM Rapid Update Pipeline for TGA 2026 v2 (SPEC.md §4.3).

Usage:
  python scripts/morning_update.py [--dry-run | --apply] [--patch <updates.json>] [--push]

Channels queried via agent-reach:
  - youtube  : agent-reach youtube search "The Game Awards 2026" --limit 5 --timeout 20
  - reddit   : agent-reach reddit search "The Game Awards 2026" --limit 5 --backend public-web --timeout 20
  - web      : agent-reach web search "The Game Awards 2026" --limit 5 --timeout 20
  - twitter  : agent-reach twitter search "The Game Awards 2026" --limit 5 --timeout 15

Per-channel failures (RATE_LIMITED, NEED_LOGIN, TIMEOUT, etc.) are non-fatal
and recorded in data/latest_intel.json while preserving succeeded channels.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DECK_DATA_PATH = ROOT / "data" / "deck_data.json"
INTEL_PATH = ROOT / "data" / "latest_intel.json"
SYNC_SCRIPT = ROOT / "scripts" / "sync_script.py"
BUILD_SCRIPT = ROOT / "scripts" / "build_all.py"
VERIFY_SCRIPT = ROOT / "scripts" / "verify_firefox.py"

DEFAULT_QUERY = "The Game Awards 2026"

CHANNEL_SPECS: list[tuple[str, list[str], int]] = [
    ("youtube", ["agent-reach", "youtube", "search", DEFAULT_QUERY, "--limit", "5", "--timeout", "20"], 24),
    ("reddit", ["agent-reach", "reddit", "search", DEFAULT_QUERY, "--limit", "5", "--backend", "public-web", "--timeout", "20"], 24),
    ("web", ["agent-reach", "web", "search", DEFAULT_QUERY, "--limit", "5", "--timeout", "20"], 24),
    ("twitter", ["agent-reach", "twitter", "search", DEFAULT_QUERY, "--limit", "5", "--timeout", "15"], 20),
]


def query_channel(channel: str, cmd: list[str], proc_timeout: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    env = {**os.environ, "PYTHONUTF8": "1"}
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=proc_timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return (
            {"status": "TIMEOUT", "ok": False, "error": f"Subprocess exceeded {proc_timeout}s"},
            [],
        )
    except FileNotFoundError:
        return (
            {"status": "NEED_SETUP", "ok": False, "error": "agent-reach CLI not found on PATH"},
            [],
        )

    raw_out = (proc.stdout or "").strip()
    if not raw_out:
        err_msg = (proc.stderr or "").strip() or f"Empty output (exit={proc.returncode})"
        status = "TIMEOUT" if "timeout" in err_msg.lower() else "ERROR"
        return ({"status": status, "ok": False, "error": err_msg[:300]}, [])

    # agent-reach outputs 1-line JSON; pick last JSON line if logs precede it
    payload: dict[str, Any] | None = None
    for line in reversed(raw_out.splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                payload = json.loads(s)
                break
            except json.JSONDecodeError:
                continue

    if payload is None:
        return (
            {"status": "ERROR", "ok": False, "error": f"Non-JSON output: {raw_out[:220]}"},
            [],
        )

    if payload.get("ok"):
        raw_items = payload.get("items") or []
        norm_items: list[dict[str, Any]] = []
        for it in raw_items:
            if not isinstance(it, dict):
                continue
            text = (it.get("text") or "").strip()
            norm_items.append(
                {
                    "channel": channel,
                    "title": (it.get("title") or "").strip(),
                    "url": (it.get("url") or "").strip(),
                    "author": it.get("author"),
                    "published_at": it.get("published_at"),
                    "snippet": text[:280],
                }
            )
        return (
            {
                "status": "OK",
                "ok": True,
                "count": len(norm_items),
                "backend": payload.get("backend"),
                "error": None,
            },
            norm_items,
        )

    err_obj = payload.get("error") or {}
    if isinstance(err_obj, dict):
        code = str(err_obj.get("code") or "ERROR").upper()
        msg = str(err_obj.get("message") or err_obj)
    else:
        code = "ERROR"
        msg = str(err_obj)

    known_codes = {
        "RATE_LIMITED",
        "NEED_LOGIN",
        "TIMEOUT",
        "PLATFORM_BLOCKED",
        "BUSY",
        "UPSTREAM_BROKEN",
        "NEED_SETUP",
    }
    status = code if code in known_codes else "ERROR"
    return ({"status": status, "ok": False, "error": msg[:300]}, [])


def item_key(item: dict[str, Any]) -> str:
    url = (item.get("url") or "").strip()
    if url:
        return url
    return f"{item.get('channel','')}::{item.get('title','')}"


def compute_diff(prev_items: list[dict[str, Any]], new_items: list[dict[str, Any]]) -> dict[str, Any]:
    prev_map = {item_key(it): it for it in prev_items}
    new_list: list[dict[str, Any]] = []
    updated_list: list[dict[str, Any]] = []
    unchanged_count = 0

    for it in new_items:
        k = item_key(it)
        if k not in prev_map:
            new_list.append(it)
        else:
            old = prev_map[k]
            if (
                old.get("title") != it.get("title")
                or old.get("published_at") != it.get("published_at")
                or old.get("snippet") != it.get("snippet")
            ):
                updated_list.append(it)
            else:
                unchanged_count += 1

    return {
        "new": new_list,
        "updated": updated_list,
        "unchanged_count": unchanged_count,
    }


def apply_patch_to_deck(patch_path: Path) -> list[str]:
    if not patch_path.exists():
        raise FileNotFoundError(f"Patch file not found: {patch_path}")
    patch = json.loads(patch_path.read_text(encoding="utf-8"))
    deck = json.loads(DECK_DATA_PATH.read_text(encoding="utf-8"))
    changes: list[str] = []

    # 1. breaking_updates
    if "breaking_updates" in patch:
        incoming = patch["breaking_updates"]
        if patch.get("replace_breaking"):
            deck["breaking_updates"] = list(incoming)
            changes.append(f"breaking_updates replaced ({len(incoming)} items)")
        else:
            existing = deck.setdefault("breaking_updates", [])
            seen = {
                (u.get("title") or u.get("text") or "") if isinstance(u, dict) else str(u)
                for u in existing
            }
            added = 0
            for u in incoming:
                key = (u.get("title") or u.get("text") or "") if isinstance(u, dict) else str(u)
                if key and key not in seen:
                    existing.append(u)
                    seen.add(key)
                    added += 1
            changes.append(f"breaking_updates appended (+{added}, total={len(existing)})")

    # 2. notes_updates: { "24": "[슬라이드 #24] ..." }
    slides_by_id = {int(s["id"]): s for s in deck.get("slides", [])}
    for sid_str, note_val in (patch.get("notes_updates") or {}).items():
        sid = int(sid_str)
        if sid in slides_by_id:
            slides_by_id[sid]["notes"] = str(note_val)
            changes.append(f"slide #{sid:02d} notes updated")

    # 3. slide_updates / item_updates
    updates_list = list(patch.get("slide_updates") or []) + list(patch.get("item_updates") or [])
    for upd in updates_list:
        sid = int(upd["slide_id"])
        slide = slides_by_id.get(sid)
        if not slide:
            changes.append(f"[WARN] slide #{sid:02d} not found")
            continue

        for field in ("title", "sub", "section_tag", "tag_tone", "notes"):
            if field in upd:
                slide[field] = upd[field]
                changes.append(f"slide #{sid:02d}.{field} updated")

        match_title = upd.get("match_title")
        if match_title:
            data = slide.get("data", {})
            patched = False
            for container_key in ("cards", "items", "tier_c", "tier_d", "pv_final5"):
                arr = data.get(container_key)
                if not isinstance(arr, list):
                    continue
                for entry in arr:
                    if not isinstance(entry, dict):
                        continue
                    hay = " ".join(
                        str(entry.get(k, "")) for k in ("title_kr", "title_en", "title", "name")
                    )
                    if match_title.lower() in hay.lower():
                        for k in ("tier", "tone", "badge", "date", "source", "desc", "bullets", "status", "prob", "reason"):
                            if k in upd:
                                entry[k] = upd[k]
                        patched = True
                        changes.append(f"slide #{sid:02d} item '{match_title}' updated")
            if not patched:
                changes.append(f"[WARN] slide #{sid:02d} item '{match_title}' not matched")

    DECK_DATA_PATH.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changes


def run_step(cmd: list[str], label: str) -> None:
    print(f"[RUN] {label}: {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed (exit={proc.returncode})")


def print_korean_summary(intel: dict[str, Any], diff: dict[str, Any]) -> None:
    print("\n=== [6AM 신속 업데이트 조회 결과] ===")
    print(f"조회 시각(UTC): {intel['fetched_at']}")
    print("채널별 상태:")
    for ch, st in intel["channel_status"].items():
        if st.get("ok"):
            print(f"  - {ch:8s}: OK ({st.get('count', 0)}건)")
        else:
            print(f"  - {ch:8s}: {st.get('status')} (비치명적 스킵 · {st.get('error')})")

    n_new = len(diff["new"])
    n_upd = len(diff["updated"])
    n_same = diff["unchanged_count"]
    if n_new == 0 and n_upd == 0:
        verdict = "NO CHANGE (변동 없음)"
    else:
        verdict = f"NEW {n_new}건 / UPDATED {n_upd}건 / NO CHANGE {n_same}건"
    print(f"변동 요약: {verdict}")

    for it in diff["new"][:8]:
        print(f"  [NEW/{it['channel']}] {it['title']} ({it['url']})")
    for it in diff["updated"][:5]:
        print(f"  [UPDATED/{it['channel']}] {it['title']} ({it['url']})")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description="TGA 2026 v2 6AM Rapid Update Pipeline")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Query agent-reach & print diff only (default)")
    mode.add_argument("--apply", action="store_true", help="Apply patch (if any), sync script, build HTML, verify Firefox")
    parser.add_argument("--patch", type=str, default=None, help="Path to updates.json to patch data/deck_data.json")
    parser.add_argument("--push", action="store_true", help="Git commit & push to origin main after --apply succeeds")
    args = parser.parse_args()

    is_apply = bool(args.apply)
    if args.push and not is_apply:
        print("[ERROR] --push requires --apply")
        return 2

    prev_intel: dict[str, Any] = {}
    if INTEL_PATH.exists():
        try:
            prev_intel = json.loads(INTEL_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            prev_intel = {}
    prev_items = prev_intel.get("items") or []

    channel_status: dict[str, Any] = {}
    collected_items: list[dict[str, Any]] = []
    for ch, cmd, proc_timeout in CHANNEL_SPECS:
        st, items = query_channel(ch, cmd, proc_timeout)
        channel_status[ch] = st
        collected_items.extend(items)

    diff = compute_diff(prev_items, collected_items)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    intel_out = {
        "fetched_at": now_iso,
        "query": DEFAULT_QUERY,
        "channel_status": channel_status,
        "diff_summary": {
            "new_count": len(diff["new"]),
            "updated_count": len(diff["updated"]),
            "unchanged_count": diff["unchanged_count"],
        },
        "items": collected_items,
    }
    INTEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    INTEL_PATH.write_text(json.dumps(intel_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print_korean_summary(intel_out, diff)
    print(f"[OK] Saved {INTEL_PATH} ({len(collected_items)} total items)")

    if not is_apply:
        print("[DRY-RUN] 덱·대본·HTML 파일은 수정하지 않았습니다.")
        return 0

    if args.patch:
        patch_changes = apply_patch_to_deck(Path(args.patch))
        print(f"[OK] Patched deck_data.json: {', '.join(patch_changes) or 'no-op'}")

    run_step([sys.executable, str(SYNC_SCRIPT), "--append-updates"], "sync_script")
    run_step([sys.executable, str(BUILD_SCRIPT)], "build_all")
    run_step([sys.executable, str(VERIFY_SCRIPT), "--fast"], "verify_firefox --fast")

    if args.push:
        run_step(["git", "add", "-A"], "git add")
        diff_chk = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(ROOT))
        if diff_chk.returncode == 0:
            print("[OK] Git working tree clean; nothing to commit.")
        else:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M")
            run_step(["git", "commit", "-m", f"chore: 6am update {ts}"], "git commit")
            run_step(["git", "push", "origin", "main"], "git push")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
