# THE GAME AWARDS 2026 — 방송 송출용 34슬라이드 덱 & 6AM 신속 업데이트 시스템

- **GitHub Pages 라이브**: `https://rrumo.github.io/tga-2026-v2/`
- **마스터 대본**: `TGA-2026-v2-대본.md` (`#01` ~ `#34` 슬라이드 1:1 큐 연동)
- **단독 오프라인 HTML**: `TGA-2026-v2.html` (외부 CDN·프레임워크 0개 · 폰트 `.woff2` + 이미지 100% Base64 인라인)

---

## 1. 슬라이드 엔진 단축키 (`1920×1080` 방송·Firefox 최적화)

| 키 | 동작 | 비고 |
|---|---|---|
| `→` / `↓` / `Space` / `PageDown` | 다음 슬라이드 | URL 해시 `#1`~`#34` 동기화 |
| `←` / `↑` / `PageUp` | 이전 슬라이드 | — |
| `O` | 전체 34장 그리드 개요 | 클릭 시 즉시 점프 |
| `S` | **발표자 모드 팝업** | `file://`에서도 `SecurityError` 없이 DOM 클론 미리보기·노트 양방향 동기화 |
| `N` | 하단 스피커 노트 서랍 토글 | `data/deck_data.json` `notes` 표시 |
| `F` | 전체화면 전환 | OBS / Firefox 방송 송출용 |

---

## 2. 오전 6시 신속 업데이트 워크플로 (2026-12-11)

### Step 1. 최신 소식 조회 (`--dry-run`)
`agent-reach`(`youtube`, `reddit`, `web`, `twitter`)를 조회해 `data/latest_intel.json`을 갱신하고 `NEW / UPDATED / NO CHANGE` 차이를 출력함(덱·대본은 수정하지 않음).

```bash
python scripts/morning_update.py --dry-run
```

> 특정 채널이 `RATE_LIMITED` / `NEED_LOGIN` / `TIMEOUT`을 반환해도 비치명적 경고로 `data/latest_intel.json`에 기록되며 성공한 채널 결과는 유지됨.

### Step 2. 패치 반영 · 대본 동기화 · 재빌드 · Firefox 고속 검증 (`--apply`)
신규 소식이 있을 때 패치 JSON(`updates.json`)을 작성해 반영하면 `data/deck_data.json` → `TGA-2026-v2-대본.md` → `index.html` → `TGA-2026-v2.html` → `Downloads` 복사 → `verify_firefox.py --fast` → GitHub 푸시까지 한 번에 실행됨.

```bash
# 패치 적용 + 재빌드 + Firefox 고속 검증
python scripts/morning_update.py --apply --patch updates.json

# GitHub(origin main) 커밋·푸시까지 일괄 실행
python scripts/morning_update.py --apply --patch updates.json --push
```

#### `updates.json` 패치 예시
```json
{
  "breaking_updates": [
    {
      "status": "공식 확정",
      "title": "신규 월드 프리미어 발표",
      "date": "2026-12-11",
      "note": "트레일러 공개 및 2027년 출시 확정"
    }
  ],
  "item_updates": [
    {
      "slide_id": 31,
      "match_title": "페르소나 6",
      "tier": "TIER S · 공식 확정",
      "tone": "emerald"
    }
  ]
}
```

---

## 3. 수동 빌드 및 검증 명령

```bash
# 1. 마스터 대본(#01~#34) 정렬 검증 및 속보 블록 동기화
python scripts/sync_script.py --append-updates

# 2. index.html 생성 + 단독 TGA-2026-v2.html 패키징 + Downloads 복사
python scripts/build_all.py

# 3. Firefox 1920x1080 전수 검수 (고속 모드 / 전체 스크린샷 모드)
python scripts/verify_firefox.py --fast
python scripts/verify_firefox.py
```

---

## 4. 디렉터리 구조

```
tga-2026-v2/
├── data/
│   ├── deck_data.json         # 34장 슬라이드 & breaking_updates 단일 데이터 소스
│   └── latest_intel.json      # agent-reach 6AM 조회 스냅샷 및 채널 상태
├── assets/
│   ├── brand/                 # TGA 2026 공식 키아트 & Baroque Gold/White SVG 로고
│   ├── fonts/                 # Paperlogy(700/800) · SUIT(500/700) 서브셋 .woff2
│   ├── heroes/                # 검증 완료 게임 커버·키아트 WebP
│   ├── logos/                 # 루미넌스·플레이트 검증 완료 공식 로고 PNG/SVG
│   ├── portraits/             # 인물 사진 WebP (배우·이스포츠·크리에이터·진행자)
│   └── manifest.json          # 해상도·용량·루미넌스·출처 메타데이터
├── src/
│   ├── engine/                # 제로 의존성 1920×1080 전용 CSS/JS 슬라이드 엔진
│   └── render_slides.py       # deck_data.json + manifest.json -> index.html
├── scripts/
│   ├── build_fonts.py         # 로컬 폰트 서브셋 생성
│   ├── fetch_all_assets.py    # 에셋 수집·무결성·루미넌스 검증
│   ├── sync_script.py         # TGA-2026-v2-대본.md #01~#34 큐 동기화·검증
│   ├── build_all.py           # index.html + TGA-2026-v2.html 빌드 & Downloads 동기화
│   ├── morning_update.py      # 오전 6시 agent-reach 조회 & 원커맨드 업데이트 파이프라인
│   └── verify_firefox.py      # Playwright Firefox 1920×1080 DOM/폰트/이미지/팝업 검수
├── index.html                 # GitHub Pages 및 로컬 HTTP 서빙용 덱
├── TGA-2026-v2.html           # 100% 오프라인 단독 실행 HTML
└── TGA-2026-v2-대본.md         # 마스터 진행 대본 (#01~#34 1:1 연동)
```
