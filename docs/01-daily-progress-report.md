# Feature 1 — Daily AI Progress Report

**Status: ✅ LIVE**  
**Active on:** kustodyfi-dev-core, front-end-demo, fx-town

---

## What It Does

Every night at **midnight KST**, GitHub automatically sends an AI-powered progress report to a designated Google Chat channel.

The report is not just raw metadata — **Gemini 1.5 Flash reads the day's commits, new files, and code structure** and produces a human-readable analysis.

### Example Output

```
📊 kustodyfi-dev-core — 일일 리포트 (2026-07-08)

🔍 오늘의 핵심 주제
SPOT 현물 FX 주문의 전체 생명주기(체결→승인→결제→취소)를
처음부터 끝까지 구현한 날입니다. 단순 CRUD가 아닌
상태머신 기반의 복잡한 거래 워크플로우를 도입했습니다.

📌 주요 변경사항
• SpotOrderService (477줄) — SPOT 주문 핵심 로직. 체결/취소/타임아웃 조율
• SpotOrderStateMachine — 주문 상태 전환 (DRAFT→PENDING→APPROVED→SETTLED)
• ControllerAuthorizationCoverageTest — Controller 인가 누락 자동 탐지

🏗️ 아키텍처 인사이트
spotorder/ 신규 도메인이 추가되며 기존 blotter와 분리됨.
SpotOrderTimer + TimeoutScheduler 조합으로 타임아웃을 별도 컴포넌트로 분리.

✅ 품질
8개 테스트 파일 신규 추가. 상태머신, 타이머, 체결 로직 단위테스트 포함.

─────────────────────
📈 오늘 지표
커밋: 12건  |  변화량: +3,142 / -216    신규 파일: 24개

📦 누적 현황
kotlin 280개 파일  /  15,100줄  /  API 92개  /  테스트 18개
─────────────────────
2026-07-09 00:00 KST 자동 생성 · Gemini 분석
```

---

## How It Works

```
GitHub scheduler (15:00 UTC = midnight KST)
        ↓
Fresh Ubuntu VM spins up on GitHub's servers
        ↓
scripts/daily_report.sh runs:
  1. git log → today's commits
  2. find/grep → new files, class/function structure
  3. Gemini API → AI analysis
  4. curl POST → Google Chat webhook
        ↓
VM shuts down (your Mac doesn't need to be on)
```

The script lives in this repo at [`scripts/daily_report.sh`](../scripts/daily_report.sh).  
**Any update here automatically applies to all repos using it.**

---

## Setup: Adding to a New Repo

### Step 1 — Create caller workflow

Create `.github/workflows/daily-report.yml` in your repo:

```yaml
name: Daily Report

on:
  schedule:
    - cron: '0 15 * * *'   # midnight KST
  workflow_dispatch:         # manual trigger

jobs:
  report:
    uses: KustodyFi/.github/.github/workflows/daily-report.yml@main
    with:
      repo_name: YOUR-REPO-NAME
      language: kotlin                   # kotlin | typescript | python
      src_path: src/main/kotlin          # where source files are
      file_extension: .kt                # .kt | .ts | .tsx | .py
    secrets:
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GOOGLE_CHAT_WEBHOOK_URL: ${{ secrets.GOOGLE_CHAT_WEBHOOK_URL }}
```

**Language presets:**

| Stack | `language` | `src_path` | `file_extension` |
|---|---|---|---|
| Spring Boot (Kotlin) | `kotlin` | `src/main/kotlin` | `.kt` |
| React / Next.js | `typescript` | `src` | `.tsx` |
| Python | `python` | `src` or `agents` | `.py` |

### Step 2 — Set Secrets

**`GEMINI_API_KEY`** — get free at [aistudio.google.com](https://aistudio.google.com)  
Set at org-level once: `github.com/organizations/KustodyFi/settings/secrets/actions`

**`GOOGLE_CHAT_WEBHOOK_URL`** — one per channel  
Google Chat → channel → Apps & integrations → Manage webhooks → Add webhook  
Set at repo-level: `github.com/KustodyFi/YOUR-REPO/settings/secrets/actions`

### Step 3 — Test Manually

```
github.com/KustodyFi/YOUR-REPO/actions
→ "Daily Report"
→ Run workflow
```

Report appears in Google Chat within ~60 seconds.

---

## Configuration Reference

| Input | Required | Default | Description |
|---|---|---|---|
| `repo_name` | ✅ | — | Display name in report header |
| `language` | ❌ | `kotlin` | Language for analysis context |
| `src_path` | ❌ | `src` | Source directory |
| `file_extension` | ❌ | `.kt` | File extension to analyze |

---

## Troubleshooting

**No message in Google Chat**  
→ Check Actions tab. Most common cause: `GOOGLE_CHAT_WEBHOOK_URL` not set.

**"AI 분석 생략" in message**  
→ `GEMINI_API_KEY` missing or invalid. Report still sends, just without AI section.

**Workflow not running automatically**  
→ GitHub pauses scheduled workflows on inactive repos. Trigger once manually to reactivate.

**Commits not showing**  
→ Script looks for commits in UTC date range. Late-night commits may appear next day.
