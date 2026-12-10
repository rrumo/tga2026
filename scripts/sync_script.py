#!/usr/bin/env python3
"""
Deterministic Master Script Sync & Validator for TGA 2026 v2.
Single source of truth: TGA-2026-v2-대본.md (synced 1:1 to 34 slides in data/deck_data.json).

Usage:
  python scripts/sync_script.py [--append-updates] [--check-only]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "TGA-2026-v2-대본.md"
DECK_DATA_PATH = ROOT / "data" / "deck_data.json"

UPDATES_START = "<!-- BREAKING_UPDATES_START -->"
UPDATES_END = "<!-- BREAKING_UPDATES_END -->"


def apply_26_to_34_migration(text: str) -> str:
    """Idempotently migrate 26-slide cues, splits, Part 4 cross-refs, and 2026-12-10 facts."""
    # If already migrated to 34 cues (and no old #26 closing cue), skip split insertions
    cues_now = [int(m) for m in re.findall(r"\[슬라이드\s*#(\d{2})\]", text)]
    already_34 = len(set(cues_now)) >= 34 and "## 4. [슬라이드 #34]" in text

    # 1. Header / TOC updates
    text = text.replace(
        "### 이동진 평론가 화법 완벽 구현 · 26장 에디토리얼 슬라이드 1:1 연동 · 3시간 30분 풀 러닝타임 바이블",
        "### 이동진 평론가 화법 완벽 구현 · 34장 에디토리얼 슬라이드 1:1 연동 · 3시간 30분 풀 러닝타임 바이블",
    )
    text = text.replace(
        "- **연동 슬라이드**: `TGA-2026-v2.html` (`#01` ~ `#26` ·",
        "- **연동 슬라이드**: `TGA-2026-v2.html` (`#01` ~ `#34` ·",
    )
    text = text.replace(
        "- **제2부 (`슬라이드 #10 ~ #16`)**:",
        "- **제2부 (`슬라이드 #10 ~ #22`)**:",
    )
    text = text.replace(
        "- **제3부 (`슬라이드 #17 ~ #25`)**:",
        "- **제3부 (`슬라이드 #23 ~ #33`)**:",
    )
    text = text.replace(
        "- **제4부 (`슬라이드 #26` & 실전 플레이북)**:",
        "- **제4부 (`슬라이드 #34` & 실전 플레이북)**:",
    )

    if not already_34:
        # 2. Sequential cue splits & renumbering (Part 2: old #10..#16 -> #10..#22)
        text = text.replace(
            "## [슬라이드 #10] 창작·연출·기술 5대 부문 — 본방송 핵심 크래프트 구간",
            "## [슬라이드 #10] 연출 · 내러티브 · 아트 디렉션 (크래프트 3대 부문)",
        )
        text = text.replace(
            "### 4. Best Score and Music (음악)",
            "## [슬라이드 #11] 스코어·음악 & 오디오 디자인\n\n### 4. Best Score and Music (음악)",
            1,
        )

        text = text.replace(
            "## [슬라이드 #11] 최우수 연기상(Best Performance) & 액션 2대 부문",
            "## [슬라이드 #12] 최우수 연기상(Best Performance) 5인 쇼케이스",
        )
        text = text.replace(
            "### 7. Best Action Game (액션)",
            "## [슬라이드 #13] 최우수 액션 & 최우수 액션/어드벤처\n\n### 7. Best Action Game (액션)",
            1,
        )

        text = text.replace(
            "## [슬라이드 #12] RPG · 격투 · 심/전략 · 스포츠/레이싱 부문",
            "## [슬라이드 #14] 최우수 RPG & 최우수 격투 게임",
        )
        text = text.replace(
            "### 11. Best Sim / Strategy (시뮬레이션/전략)",
            "## [슬라이드 #15] 최우수 심/전략 & 최우수 스포츠/레이싱\n\n### 11. Best Sim / Strategy (시뮬레이션/전략)",
            1,
        )

        text = text.replace(
            "## [슬라이드 #13] 인디 · 데뷔 인디 · 패밀리 · VR/AR · 접근성 · 임팩트",
            "## [슬라이드 #16] 인디 · 데뷔 인디 · 패밀리 게임",
        )
        text = text.replace(
            "### 16. Best VR / AR (가상·증강현실)",
            "## [슬라이드 #17] VR/AR · 접근성 혁신 · 게임스 포 임팩트\n\n### 16. Best VR / AR (가상·증강현실)",
            1,
        )

        text = text.replace(
            "## [슬라이드 #14] 신설 UGC · 라이브 · 모바일 · 각색 · 최고 기대작",
            "## [슬라이드 #18] 신설 유저 창작 · 지속 지원 · 커뮤니티 지원",
        )
        text = text.replace(
            "### 22. Best Mobile Game (모바일 게임)",
            "## [슬라이드 #19] 모바일 · 게임 원작 각색 · 최고 기대작\n\n### 22. Best Mobile Game (모바일 게임)",
            1,
        )

        text = text.replace(
            "## [슬라이드 #15] 멀티플레이 · 크리에이터 · 이스포츠 3대 부문 & 젠지·쵸비 해외 여론",
            "## [슬라이드 #20] 멀티플레이어 & 올해의 콘텐츠 크리에이터",
        )
        text = text.replace(
            "### 27, 28, 29. Esports 3대 부문 (올해의 이스포츠 게임 · 선수 · 팀)",
            "## [슬라이드 #21] 이스포츠 3대 부문 · Gen.G · Chovy vs CS2 강호\n\n### 27, 28, 29. Esports 3대 부문 (올해의 이스포츠 게임 · 선수 · 팀)",
            1,
        )

        text = text.replace(
            "## [슬라이드 #16] 특별 집중 비평 — '붉은사막' 스넙 논란과 'Players' Voice' 결선 화력전",
            "## [슬라이드 #22] <붉은사막> 스넙 논란 & Players' Voice 최종 5파전",
        )

        # 3. Part 3 splits & renumbering (old #17..#25 -> #23..#33)
        # Note: replace highest numbers first or exact unique headings so no collision occurs!
        text = text.replace(
            "## [슬라이드 #25] TIER C 미검증 루머 & TIER D 불참·반박 확정 7선 (새벽/아침 김칫국 방지 가이드)",
            "## [슬라이드 #33] TIER C 저신뢰 & TIER D 불참·반박 확정 7선 (새벽/아침 김칫국 방지 가이드)",
        )
        text = text.replace(
            "자, 이제 마지막 슬라이드 25번입니다.",
            "자, 이제 3부의 마지막 슬라이드 33번입니다.",
        )

        text = text.replace(
            "## [슬라이드 #24] TIER A~B (백엔드·심의·내부자 전언) — 백 4 블러드 2 · 바이오쇼크 · 제다이 3 · 디비니티 차기작",
            "## [슬라이드 #32] TIER A~B (백엔드·심의·내부자 전언) — 백 4 블러드 2 · 바이오쇼크 · 제다이 3 · 디비니티 차기작",
        )
        text = text.replace("이제 슬라이드 24번에서는", "이제 슬라이드 32번에서는")

        text = text.replace(
            "## [슬라이드 #23] TIER A (확률 75~80%, 12.09 백엔드·DMCA 물증) — 페르소나 6 & 인저스티스 3",
            "## [슬라이드 #31] TIER A (확률 75~80%, 12.09 백엔드·DMCA 물증) — 페르소나 6 & 인저스티스 3",
        )

        text = text.replace(
            "## [슬라이드 #22] 공식 확정 출격 라인업 — 한국 게임 투톱과 글로벌 확정작",
            "## [슬라이드 #29] 공식 확정 한국 신작 — 낙원: LAST PARADISE · 빈딕투스 · 크로스파이어",
        )
        text = text.replace(
            "자, 루머의 안개를 잠시 걷고 슬라이드 22번에서는 이미 공식적으로 출격이 확정된 이름들, 특히 한국 시청자라면 새벽잠을 쫓고 눈을 부릅떠야 할 주요 라인업을 짚어보겠습니다.",
            "자, 루머의 안개를 잠시 걷고 슬라이드 29번에서는 이미 공식적으로 출격이 확정된 이름들, 특히 한국 시청자라면 새벽잠을 쫓고 눈을 부릅떠야 할 한국 신작 라인업부터 짚어보겠습니다.",
        )
        text = text.replace(
            "글로벌 확정작들의 면면도 묵직합니다.",
            "## [슬라이드 #30] 공식 확정 글로벌 라인업 — EXODUS · 더 큐브 · 길티기어 · 워프레임 · 발로란트\n\n글로벌 확정작들의 면면도 묵직합니다.",
            1,
        )

        text = text.replace(
            '## [슬라이드 #21] TIER S (12.04~12.08 공식 티저·스토어 유출) — 스파이로 · 툼 레이더 · OD · 케일리 "SOUL"(유다)',
            "## [슬라이드 #27] TIER S (12.04~12.08 공식 티저·스토어 유출) — 스파이로: 어 렐름 비욘드 & 툼 레이더",
        )
        text = text.replace(
            "슬라이드 21번으로 넘어가면, 12월 4일에서 8일 사이에 공식 티저와 유통 DB 유출이 겹치며 확실해진 네 개의 타이틀이 기다리고 있습니다.",
            "슬라이드 27번으로 넘어가면, 12월 4일에서 8일 사이에 공식 티저와 유통 DB 유출이 겹치며 확실해진 타이틀들이 기다리고 있습니다.",
        )
        text = text.replace(
            "그리고 TGA 무대의 고유명사처럼 굳어진 이름, **코지마 히데오의 《OD》**입니다.",
            '---\n\n## [슬라이드 #28] TIER S — OD: Knock & 케일리 "SOUL" (<유다>)\n\n그리고 TGA 무대의 고유명사처럼 굳어진 이름, **코지마 히데오의 《OD》**입니다.',
            1,
        )
        text = text.replace(
            "그런데 슬라이드 21번에서 제가 가장 오래 음미하고 싶은 대목은 따로 있습니다.",
            "그런데 슬라이드 28번에서 제가 가장 오래 음미하고 싶은 대목은 따로 있습니다.",
        )

        text = text.replace(
            "## [슬라이드 #20] TIER S (12.03~12.05 케일리 직접 티저) — 바이오하자드 베로니카 & 더 위쳐 4",
            "## [슬라이드 #26] TIER S (12.03~12.05 케일리 직접 티저) — 바이오하자드 베로니카 & 더 위쳐 4",
        )
        text = text.replace(
            "## [슬라이드 #19] TIER S (12월 초 EIDR 연속 유출) — 심슨 가족: 히트 앤 런 & 마블 라이벌즈 시즌 12",
            "## [슬라이드 #25] TIER S (12월 초 EIDR 연속 유출) — 심슨 가족: 히트 앤 런 & 마블 라이벌즈 시즌 12",
        )
        text = text.replace(
            "## [슬라이드 #18] TIER S (확률 95~99%, 12.09~12.10 최신 물증) — 스타워즈: 구 공화국의 기사단 리메이크 & 킹덤 하츠 IV",
            "## [슬라이드 #24] TIER S (확률 95~99%, 12.09~12.10 최신 물증) — 스타워즈: 구 공화국의 기사단 리메이크 & 킹덤 하츠 IV",
        )
        text = text.replace(
            "## [슬라이드 #17] 루머를 읽는 네 개의 렌즈 & 디즈니+ EIDR 대유출의 전말",
            "## [슬라이드 #23] 루머를 읽는 네 개의 렌즈 & 디즈니+ EIDR 대유출의 전말",
        )

    # 4. Minimal 2026-12-10 agent-reach factual update: add Valorant (+ Warframe Tau) in #30
    old_global_para = (
        "글로벌 확정작들의 면면도 묵직합니다. 전 바이오웨어 베테랑 드류 카피쉰과 매튜 맥커너히가 참여해 시간의 상대성을 SF 서사로 풀어내는 "
        "아키타입 엔터테인먼트의 **《EXODUS》**가 새로운 트레일러를 예고했고요. 문드피쉬 스튜디오가 독창적인 레트로 퓨처리즘 세계관을 확장하는 "
        "**《아토믹 하트: 더 큐브》**, 그리고 아크시스템웍스의 격투 게임 **《길티기어 스트라이브》**의 신규 DLC 캐릭터 공개까지 확정되어 있습니다. "
        "루머를 기다리는 스릴도 좋지만, 이렇게 손에 잡히는 확정 라인업이 무대의 허리를 단단히 받쳐주고 있기 때문에 오늘 쇼의 밀도가 한층 안정적이라는 인상을 받습니다."
    )
    new_global_para = (
        "글로벌 확정작들의 면면도 묵직합니다. 전 바이오웨어 베테랑 드류 카피쉰과 매튜 맥커너히가 참여해 시간의 상대성을 SF 서사로 풀어내는 "
        "아키타입 엔터테인먼트의 **《EXODUS》**가 새로운 트레일러를 예고했고요. 문드피쉬 스튜디오가 독창적인 레트로 퓨처리즘 세계관을 확장하는 "
        "**《아토믹 하트: 더 큐브》**, 아크시스템웍스의 격투 게임 **《길티기어 스트라이브》**의 신규 DLC 캐릭터, 그리고 **《워프레임》**의 '타우(Tau)' 대형 확장팩 트레일러가 확정되어 있습니다. "
        "여기에 개막 직전 추가로 확인된 라이엇 게임즈의 **《발로란트(Valorant)》** 신규 시네마틱 단편 및 시즌 콘텐츠 프레젠테이션까지 합류하면서, "
        "루머를 기다리는 스릴 너머로 손에 잡히는 확정 라인업이 무대의 허리를 단단히 받쳐주는 안정적인 구도가 완성됐습니다."
    )
    if old_global_para in text:
        text = text.replace(old_global_para, new_global_para)

    # 5. Part 4 Runbook cross-reference remapping (per SPEC.md §3.1)
    # Note: Cross-references in Part 4 use `(슬라이드 #NN)` without `[슬라이드 #NN]` brackets
    # so only the 34 authoritative `[슬라이드 #01]`..`[슬라이드 #34]` cues match `[슬라이드 #\d{2}]`.
    text = text.replace(
        "`[슬라이드 #26]` 클로징은 약 5분 분량으로 설계됨.",
        "`슬라이드 #34` 클로징은 약 5분 분량으로 설계됨.",
    )
    text = text.replace(
        "### ① `09:15~09:30 KST` — 사전 프리뷰 오프닝 (`[슬라이드 #01 ~ #03]`)",
        "### ① `09:15~09:30 KST` — 사전 프리뷰 오프닝 (`슬라이드 #01 ~ #03`)",
    )
    text = text.replace(
        "### ② `09:30~10:00 KST` — 프리쇼 *Opening Act* (`[슬라이드 #12 ~ #14]`, `[슬라이드 #22]`)",
        "### ② `09:30~10:00 KST` — 프리쇼 *Opening Act* (`슬라이드 #14 ~ #19`, `슬라이드 #29 ~ #30`)",
    )
    text = text.replace(
        "- **화면 송출 슬라이드**: `#12`(장르별 주요 부문: 액션·RPG·격투·심/전략·스포츠) → `#13`(인디·데뷔·임팩트·접근성 부문) → `#14`(패밀리·모바일·커뮤니티 서포트·신설 부문 개요) → `#22`(프리쇼 기대작 및 인디·중소 월드 프리미어 체크리스트)",
        "- **화면 송출 슬라이드**: `#14 ~ #15`(RPG·격투·심/전략·스포츠/레이싱) → `#16 ~ #17`(인디·데뷔·패밀리·VR·접근성·임팩트) → `#18 ~ #19`(신설 UGC·커뮤니티·모바일·기대작) → `#29 ~ #30`(공식 확정 한국·글로벌 라인업)",
    )
    text = text.replace("잠깐 13번 슬라이드를 염두에 두면서 보시죠.", "잠깐 16~17번 슬라이드를 염두에 두면서 보시죠.")
    text = text.replace(
        "22번 슬라이드에 정리해 둔 키워드들을 대조하시면서,",
        "29~30번 슬라이드에 정리해 둔 키워드들을 대조하시면서,",
    )

    text = text.replace(
        "### ③ `10:00~10:45 KST` — 본방송 1막 (`[슬라이드 #11]`, `[슬라이드 #13]`, `[슬라이드 #18 ~ #21]`)",
        "### ③ `10:00~10:45 KST` — 본방송 1막 (`슬라이드 #12 ~ #13`, `슬라이드 #16 ~ #17`, `슬라이드 #24 ~ #28`)",
    )
    text = text.replace(
        "- **화면 송출 슬라이드**: `#11`(연기상·디렉팅·기술 부문) → `#13`(베스트 인디 본상 구도) → `#18 ~ #21`(본방송 1막 핵심 월드 프리미어 예상작: *007 퍼스트 라이트* 연계·서구권 AAA 신작·할리우드 협업작·주요 스튜디오 차기작)",
        "- **화면 송출 슬라이드**: `#12 ~ #13`(연기상·액션 본상) → `#16 ~ #17`(베스트 인디 본상 구도) → `#24 ~ #28`(KOTOR·킹덤 하츠 IV·심슨·베로니카·스파이로·OD·유다)",
    )
    text = text.replace(
        "11번 슬라이드에 있는 '베스트 퍼포먼스', 즉 연기상입니다.",
        "12번 슬라이드에 있는 '베스트 퍼포먼스', 즉 연기상입니다.",
    )

    text = text.replace(
        "### ④ `10:45~11:30 KST` — 본방송 2막 (`[슬라이드 #11 ~ #12]`, `[슬라이드 #15]`)",
        "### ④ `10:45~11:30 KST` — 본방송 2막 (`슬라이드 #13 ~ #15`, `슬라이드 #20 ~ #21`)",
    )
    text = text.replace(
        "- **화면 송출 슬라이드**: `#11`(기술/액션 연계) → `#12`(액션·RPG·격투 부문 구도) → `#15`(이스포츠 팀·선수·게임 부문: Gen.G / Chovy vs CS2 강호 구도)",
        "- **화면 송출 슬라이드**: `#13`(최우수 액션) → `#14 ~ #15`(RPG·격투·심/전략·스포츠) → `#20 ~ #21`(멀티·크리에이터·이스포츠 Gen.G / Chovy vs CS2 강호 구도)",
    )
    text = text.replace(
        "12번 슬라이드의 액션, RPG, 격투 부문과 함께 15번 슬라이드의 이스포츠 부문이 이 구간에 배치될 가능성이 높죠.",
        "13~15번 슬라이드의 액션, RPG, 격투, 심/전략 부문과 함께 21번 슬라이드의 이스포츠 부문이 이 구간에 배치될 가능성이 높죠.",
    )
    text = text.replace("15번 슬라이드 이스포츠 부문,", "21번 슬라이드 이스포츠 부문,")

    text = text.replace(
        "### ⑤ `11:30~12:15 KST` — 본방송 3막 (`[슬라이드 #10]`, `[슬라이드 #18]`, `[슬라이드 #20]`, `[슬라이드 #23]`)",
        "### ⑤ `11:30~12:15 KST` — 본방송 3막 (`슬라이드 #10 ~ #11`, `슬라이드 #24`, `슬라이드 #26`, `슬라이드 #31`)",
    )
    text = text.replace(
        "- **화면 송출 슬라이드**: `#10`(내러티브·아트·사운드·음악 부문) → `#18`(대형 AAA 프랜차이즈 동향) → `#20`(일본·아시아 대형 스튜디오 신작 전망) → `#23`(3막 최대급 월드 프리미어 예상 리스트: *위쳐 4*·*페르소나 6*·*킹덤 하츠 4*)",
        "- **화면 송출 슬라이드**: `#10 ~ #11`(연출·내러티브·아트·음악·오디오) → `#24`(KOTOR·킹덤 하츠 4) → `#26`(베로니카·더 위쳐 4) → `#31`(페르소나 6·인저스티스 3)",
    )
    text = text.replace(
        "10번 슬라이드에 모아둔 내러티브, 아트 디렉션, 그리고 음악상 부문들이 바로 그 무게중심이죠.",
        "10~11번 슬라이드에 모아둔 연출, 내러티브, 아트 디렉션, 그리고 음악상 부문들이 바로 그 무게중심이죠.",
    )
    text = text.replace(
        "20번과 23번 슬라이드를 함께 떠올려 보시면,",
        "26번과 31번 슬라이드를 함께 떠올려 보시면,",
    )
    text = text.replace(
        "23번 슬라이드의 빅3 예상작 — *더 위쳐 4*, *페르소나 6*, *킹덤 하츠 4* 중에서",
        "24·26·31번 슬라이드의 빅3 예상작 — *더 위쳐 4*, *페르소나 6*, *킹덤 하츠 4* 중에서",
    )

    text = text.replace(
        "### ⑥ `12:15~12:45 KST` — 본방송 4막 (`[슬라이드 #14]`, `[슬라이드 #16]`)",
        "### ⑥ `12:15~12:45 KST` — 본방송 4막 (`슬라이드 #18 ~ #19`, `슬라이드 #22`)",
    )
    text = text.replace(
        "- **화면 송출 슬라이드**: `#14`(신설 Best User Creation & 커뮤니티 서포트) → `#16`(Players' Voice 결선 구도 & 최고 기대작·특별상)",
        "- **화면 송출 슬라이드**: `#18 ~ #19`(신설 Best User Creation·커뮤니티 서포트·모바일·최고 기대작) → `#22`(붉은사막 스넙 논란 & Players' Voice 결선 구도)",
    )
    text = text.replace("14번과 16번 슬라이드를 보시면 아시겠지만,", "18번과 22번 슬라이드를 보시면 아시겠지만,")

    text = text.replace(
        "### ⑦ `12:45~13:00+ KST` — 본방송 5막 피날레 (`[슬라이드 #04 ~ #09]`, `[슬라이드 #26]`)",
        "### ⑦ `12:45~13:00+ KST` — 본방송 5막 피날레 (`슬라이드 #04 ~ #09`, `슬라이드 #34`)",
    )
    text = text.replace(
        "→ (수상 발표 직후) `#26`(클로징 에필로그 & 총평)",
        "→ (수상 발표 직후) `#34`(클로징 에필로그 & 총평)",
    )

    text = text.replace(
        "## 4. `[슬라이드 #26]` 클로징 대본 (시상식 종료 후 이동진식 5분 엔딩 모놀로그)",
        "## 4. [슬라이드 #34] 클로징 대본 (시상식 종료 후 이동진식 5분 엔딩 모놀로그)",
    )
    text = text.replace(
        "> **진행 가이드**: 본방송의 마지막 트로피와 '원 모어 씽' 트레일러까지 모두 끝난 뒤, `[슬라이드 #26]`(오늘의 4대 긴장과 에필로그)을 화면에 띄우고 숨을 한 번 고른 다음 차분하고 여운 있게 낭독한다.",
        "> **진행 가이드**: 본방송의 마지막 트로피와 '원 모어 씽' 트레일러까지 모두 끝난 뒤, `슬라이드 #34`(오늘의 4대 긴장과 에필로그)을 화면에 띄우고 숨을 한 번 고른 다음 차분하고 여운 있게 낭독한다.",
    )
    text = text.replace(
        "화면에 띄워드린 마지막 26번 슬라이드를 잠깐 보시면서 들어주시면 좋겠습니다.",
        "화면에 띄워드린 마지막 34번 슬라이드를 잠깐 보시면서 들어주시면 좋겠습니다.",
    )

    # 6. Appendix 5-2 & 5-3 factual fixes (nakwon.webp fixed + Valorant added)
    text = text.replace(
        "| **NAKWON: LAST PARADISE** | **낙원: LAST PARADISE** | 넥슨 민트로켓 | 히어로(`nakwon.webp`, 스팀 ID 매핑 점검 필요) | 한국산 좀비 아포칼립스 잠입 생존 신작 |",
        "| **NAKWON: LAST PARADISE** | **낙원: LAST PARADISE** | 넥슨 민트로켓 | `assets/heroes/nakwon.webp` · `assets/logos/nakwon.png` (`kr: true`, AppID `2582960` 검증 완료) | 한국산 좀비 아포칼립스 잠입 생존 신작 |",
    )
    text = text.replace(
        "| **Vindictus: Defying Fate** | **빈딕투스: 디파잉 페이트** | 넥슨 | 히어로(`vindictus.webp`) | *마비노기 영웅전* 기반 싱글 액션 RPG |",
        "| **Vindictus: Defying Fate** | **빈딕투스: 디파잉 페이트** | 넥슨 | `assets/heroes/vindictus.webp` · `assets/logos/vindictus.png` | *마비노기 영웅전* 기반 싱글 액션 RPG |",
    )
    text = text.replace(
        "| **Wuthering Waves** | **명조: 워더링 웨이브** | Kuro Games | 별도 에셋 미포함(텍스트/UI 표기) | **Players' Voice** 팬 투표 결선에서 *GTA VI* 대항마 |",
        "| **Wuthering Waves** | **명조: 워더링 웨이브** | Kuro Games | `assets/heroes/wuthering_waves.webp` | **Players' Voice** 팬 투표 결선에서 *GTA VI* 대항마 |",
    )
    text = text.replace(
        "| **킹덤 하츠 4** (*Kingdom Hearts IV*) | **출전 예상 루머** | 3막 디즈니+ 생중계 연계 맥락·오랜 공백 후 등판 예상 | 텍스트 표기 | 디즈니+ 중계와 엮어 무리하게 확정 보도하지 않음 |",
        "| **킹덤 하츠 4** (*Kingdom Hearts IV*) | **출전 유력 (TIER S · EIDR 5분 예고편)** | 3막 디즈니+ 생중계 연계 맥락·EIDR `PT5M` 레코드 포착 | `assets/heroes/kh4.webp` · `assets/logos/kh4.png` | 디즈니+ EIDR 물증 기반 설명 · 실제 영상 송출 전 최종 확인 |",
    )
    text = text.replace(
        "| **심슨 히트 앤 런** (*The Simpsons: Hit & Run*) | **직전 유출 (EIDR 기반 루머)** | EIDR 유출 리스트 포함 | 텍스트 표기 | 팬덤 향수 자극 포인트이나 공식 로고 뜰 때까지 유보 |",
        "| **심슨 히트 앤 런** (*The Simpsons: Hit & Run*) | **직전 유출 (TIER S · EIDR 기반)** | 디즈니+ EIDR 연속 등록 코드 포착 | `assets/heroes/simpsons_hitrun.webp` · `assets/logos/simpsons_hitrun.png` | 팬덤 향수 자극 포인트 · 리메이크/리마스터 구분 확인 |",
    )

    valorant_row = "| **발로란트** (*Valorant* 단편·콘텐츠) | **공식 확정 (12.10 신규 반영)** | 신규 시네마틱 단편 및 시즌 콘텐츠 프레젠테이션 | `assets/heroes/valorant.webp` | 글로벌 확정작(`#30`)에 포함 · 단편 공개 타이밍에 맞춰 소개 |"
    ironman_anchor = "| **EA 마블 아이언맨 프로젝트** |"
    if "**발로란트**" not in text and ironman_anchor in text:
        text = text.replace(ironman_anchor, f"{valorant_row}\n{ironman_anchor}", 1)

    return text


def sync_breaking_updates_block(text: str, updates: list[object]) -> str:
    """Insert, update, or remove the managed breaking_updates block in TGA-2026-v2-대본.md."""
    pattern = re.compile(
        rf"\n*{re.escape(UPDATES_START)}.*?{re.escape(UPDATES_END)}\n*",
        flags=re.S,
    )
    if pattern.search(text):
        text = pattern.sub("\n\n", text)

    if not updates:
        return text

    lines = [
        UPDATES_START,
        "## [당일 속보 · 6AM 신속 업데이트 반영분]",
        "",
    ]
    for item in updates:
        if isinstance(item, dict):
            status = item.get("status", "속보")
            title = item.get("title") or item.get("text") or ""
            date = item.get("date", "")
            note = item.get("note", "")
            suffix = f" ({date})" if date else ""
            detail = f" — {note}" if note else ""
            lines.append(f"- **[{status}]** {title}{suffix}{detail}")
        else:
            lines.append(f"- **[속보]** {item}")
    lines.extend(["", UPDATES_END])
    block = "\n".join(lines)

    anchor = "## ═══ PART 1 ═══"
    if anchor in text:
        return text.replace(anchor, f"{block}\n\n{anchor}", 1)
    return text.rstrip() + "\n\n" + block + "\n"


def validate_alignment(text: str, deck_data: dict) -> list[str]:
    errors: list[str] = []
    slides = deck_data.get("slides", [])
    expected_count = len(slides)
    if expected_count != 34:
        errors.append(f"Expected 34 slides in deck_data.json, got {expected_count}")

    cues = [int(m) for m in re.findall(r"\[슬라이드\s*#(\d{2})\]", text)]
    expected_cues = list(range(1, expected_count + 1))
    if cues != expected_cues:
        errors.append(
            f"Cue mismatch in script: found {len(cues)} cues ({cues[:10]}...); expected 1..{expected_count}"
        )

    for s in slides:
        sid = int(s["id"])
        prefix = f"[슬라이드 #{sid:02d}]"
        note = str(s.get("notes", ""))
        if not note.startswith(prefix):
            errors.append(f"Slide #{sid:02d} notes does not start with {prefix!r}")

    if "2429640" in text or "스팀 ID 매핑 점검 필요" in text:
        errors.append("Obsolete nakwon/Throne and Liberty caveat still present in script")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync & validate TGA-2026-v2-대본.md (#01-#34)")
    parser.add_argument(
        "--append-updates",
        action="store_true",
        help="Sync breaking_updates from data/deck_data.json into TGA-2026-v2-대본.md",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Validate alignment without modifying TGA-2026-v2-대본.md",
    )
    args = parser.parse_args()

    deck_data = json.loads(DECK_DATA_PATH.read_text(encoding="utf-8"))
    raw = SCRIPT_PATH.read_text(encoding="utf-8")

    updated = apply_26_to_34_migration(raw)
    if args.append_updates:
        updated = sync_breaking_updates_block(updated, deck_data.get("breaking_updates", []))

    errors = validate_alignment(updated, deck_data)
    if errors:
        for e in errors:
            print(f"[ERROR] {e}")
        return 1

    if not args.check_only and updated != raw:
        SCRIPT_PATH.write_text(updated, encoding="utf-8")
        print(f"[OK] Updated {SCRIPT_PATH}")
    else:
        print(f"[OK] Verified {SCRIPT_PATH} (no pending diff)")

    cues = re.findall(r"\[슬라이드\s*#(\d{2})\]", updated)
    no_space = len(re.sub(r"\s+", "", updated))
    print(
        f"[OK] Alignment verified: {len(cues)}/34 cues | chars={len(updated):,} | no-space={no_space:,}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
