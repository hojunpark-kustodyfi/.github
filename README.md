# KustodyFi Shared GitHub Workflows

> This repository contains shared GitHub Actions workflows used across all KustodyFi repositories.

---

## 📋 What's in here

```
.github/
└── workflows/
    └── daily-report.yml     ← Reusable workflow (the engine)
scripts/
└── daily_report.sh          ← AI-powered report generation script
README.md                    ← This file
```

---

## 🚀 Daily AI Progress Report

Every night at **midnight KST**, an automated report is sent to a designated Google Chat channel.

The report includes:
- **AI Analysis** (Gemini 1.5 Flash) — What was the theme of today's work? What changed and why?
- **Commit summary** — All commits made today
- **Code changes** — Lines added / removed
- **New files** — New source files added with their class/function structure
- **Running totals** — Total files, LOC, API count, test count

### Example Report

```
📊 kustodyfi-dev-core — 일일 리포트 (2026-07-08)

🔍 오늘의 핵심 주제
SPOT 현물 FX 주문의 전체 생명주기(체결→승인→결제→취소)를
처음부터 끝까지 구현한 날입니다. 상태머신 기반의 복잡한
거래 워크플로우를 새로 도입했습니다.

📌 주요 변경사항
• SpotOrderService (477줄) — SPOT 주문 핵심 로직. 체결/취소/타임아웃 조율
• SpotOrderStateMachine — 주문 상태 전환 제어 (DRAFT→PENDING→APPROVED→SETTLED)
• ControllerAuthorizationCoverageTest — 전체 Controller 인가 어노테이션 누락 자동 탐지

🏗️ 아키텍처 인사이트
spotorder/ 신규 도메인이 추가되며 기존 blotter와 분리됨.
SpotOrderTimer + SpotOrderTimeoutScheduler 조합으로
타임아웃 처리를 별도 컴포넌트로 분리한 설계가 특징.

✅ 품질
8개 테스트 파일 신규 추가. 상태머신, 타이머, 체결 로직 단위테스트 포함.

─────────────────────
📈 오늘 지표
커밋: 12건  |  변화량: +3,142 / -216
신규 파일 (24개):
  └ SpotOrderController.kt (spotorder)
  └ SpotOrderService.kt (spotorder)
  └ SpotOrderStateMachine.kt (spotorder)
  ... 외 21개

📦 누적 현황
kotlin 280개 파일  /  15,100줄  /  API 92개  /  테스트 18개
─────────────────────
2026-07-09 00:00 KST 자동 생성 · Gemini 분석
```

---

## 🏗️ How It Works

```
┌─────────────────────────────────────────────────────┐
│                  KustodyFi/.github                  │
│                                                     │
│  .github/workflows/daily-report.yml  (engine)      │
│  scripts/daily_report.sh             (script)      │
└───────────────┬─────────────────────────────────────┘
                │  referenced by
     ┌──────────┼──────────────┐
     ▼          ▼              ▼
kustodyfi-  front-end-      fx-town
dev-core    demo            
(Kotlin)    (TypeScript)    (Python)
     │          │              │
     └──────────┴──────────────┘
                │
         Google Chat channels
         (one per repo, or shared)
```

**Flow:**
1. GitHub's scheduler fires at 15:00 UTC (= midnight KST) every day
2. A fresh Ubuntu VM spins up on GitHub's servers
3. The repo is checked out with full git history
4. `daily_report.sh` runs:
   - Collects today's commits via `git log`
   - Counts new/modified files
   - Extracts class/function structure from new files
   - Calls **Gemini 1.5 Flash API** with all the data
   - Gemini returns a structured Korean analysis
5. Result is posted to Google Chat via webhook
6. VM shuts down

**Your Mac does not need to be on. This runs entirely on GitHub's infrastructure.**

---

## ⚙️ Setup: Adding This to a New Repository

### Step 1 — Create the caller workflow

Create this file in your repo: `.github/workflows/daily-report.yml`

```yaml
name: Daily Report

on:
  schedule:
    - cron: '0 15 * * *'   # midnight KST (15:00 UTC)
  workflow_dispatch:         # allows manual trigger from GitHub Actions UI

jobs:
  report:
    uses: KustodyFi/.github/.github/workflows/daily-report.yml@main
    with:
      repo_name: YOUR-REPO-NAME          # display name in the report
      language: kotlin                   # kotlin | typescript | python | mixed
      src_path: src/main/kotlin          # where your source files live
      file_extension: .kt                # .kt | .ts | .tsx | .py
    secrets:
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GOOGLE_CHAT_WEBHOOK_URL: ${{ secrets.GOOGLE_CHAT_WEBHOOK_URL }}
```

**Language presets:**

| Language | `language` | `src_path` | `file_extension` |
|---|---|---|---|
| Spring Boot (Kotlin) | `kotlin` | `src/main/kotlin` | `.kt` |
| React (TypeScript) | `typescript` | `src` | `.tsx` |
| Python | `python` | `src` or `agents` | `.py` |

### Step 2 — Add Secrets

You need **2 secrets** per repository.

#### Secret 1: `GEMINI_API_KEY` (get a free key)

1. Go to [aistudio.google.com](https://aistudio.google.com)
2. Click **Get API key** → **Create API key**
3. Copy the key

> **Tip:** Set this as an **org-level secret** once, and all repos share it automatically.
> Go to: `github.com/organizations/KustodyFi/settings/secrets/actions`

#### Secret 2: `GOOGLE_CHAT_WEBHOOK_URL` (one per channel)

1. Open your Google Chat space/channel
2. Click the channel name at the top → **Apps & integrations** → **Manage webhooks**
3. Click **Add webhook**
   - Name: `KustodyFi Daily Report`
   - Avatar URL: (optional)
4. Click **Save** and copy the webhook URL

> The URL looks like: `https://chat.googleapis.com/v1/spaces/XXXXX/messages?key=...`

**Adding the secret to GitHub:**
```
github.com/KustodyFi/YOUR-REPO/settings/secrets/actions
→ New repository secret
→ Name:  GOOGLE_CHAT_WEBHOOK_URL
→ Value: (paste webhook URL)
```

### Step 3 — Test it

Once secrets are set, you can trigger a manual run immediately:

```
github.com/KustodyFi/YOUR-REPO/actions
→ "Daily Report" workflow
→ Run workflow button (top right)
```

You should see the report appear in Google Chat within ~60 seconds.

---

## 🔧 Configuration Reference

All inputs to the reusable workflow:

| Input | Required | Default | Description |
|---|---|---|---|
| `repo_name` | ✅ | — | Display name shown in the report header |
| `language` | ❌ | `kotlin` | Primary language for analysis hints |
| `src_path` | ❌ | `src` | Directory containing source files |
| `file_extension` | ❌ | `.kt` | File extension to count and analyze |

All secrets:

| Secret | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | ✅ | Google AI Studio API key (free tier works) |
| `GOOGLE_CHAT_WEBHOOK_URL` | ✅ | Google Chat incoming webhook URL |

---

## 🕐 Timing

The report runs at `cron: '0 15 * * *'` which is:

| Timezone | Time |
|---|---|
| **KST (Seoul)** | **00:00 (midnight)** |
| UTC | 15:00 |
| EST (New York) | 10:00 |

To change the time, update the cron expression in your repo's caller workflow.  
Use [crontab.guru](https://crontab.guru) to calculate UTC times.

---

## 🛠️ Updating the Script

The script lives centrally in this repo at `scripts/daily_report.sh`.

**Any update here automatically applies to ALL repos** — no changes needed in individual repos.

To update:
1. Edit `scripts/daily_report.sh` in this repo
2. Commit and push to `main`
3. All repos will use the new version at their next scheduled run

---

## 📌 Currently Using This Workflow

| Repository | Language | Channel |
|---|---|---|
| [kustodyfi-dev-core](https://github.com/KustodyFi/kustodyfi-dev-core) | Kotlin | BE team channel |
| [front-end-demo](https://github.com/KustodyFi/front-end-demo) | TypeScript | FE team channel |
| [fx-town](https://github.com/KustodyFi/fx-town) | Python | FX team channel |

---

## ❓ Troubleshooting

**Report didn't arrive in Google Chat**
- Check the Actions tab in your repo: `github.com/KustodyFi/YOUR-REPO/actions`
- Look for the "Daily Report" run — click it to see logs
- Most common cause: `GOOGLE_CHAT_WEBHOOK_URL` secret not set or incorrect

**AI analysis shows "(AI 분석 생략)"**
- `GEMINI_API_KEY` secret is missing or invalid
- The report will still send, just without the AI analysis section

**No commits showing up**
- The script looks for commits from "yesterday 00:00" to "today 00:00" in UTC
- If your team commits late at night (after midnight UTC), they appear the next day

**Workflow not running automatically**
- GitHub sometimes pauses scheduled workflows on inactive repos
- Trigger it manually once to re-activate

---

## 📞 Questions

Contact: Jae Hyung Lee (CISO)
