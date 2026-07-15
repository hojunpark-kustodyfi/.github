# Feature 1 — Daily AI Progress Report

**Status: ✅ LIVE**  
**Active on:** kustodyfi-dev-core, front-end-demo, fx-town

---

## What It Does

Every night at **midnight KST**, GitHub automatically sends an AI-powered progress report to a designated Google Chat channel.

The report is not just raw metadata — **Gemma 4 31B interprets the sanitized commit and code evidence** and produces a human-readable analysis. Git metrics, secret redaction, evidence validation, formatting, and delivery remain deterministic Python operations.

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
2026-07-09 00:00 KST 자동 생성 · Gemma 분석
```

---

## How It Works

```
GitHub scheduler (15:00 UTC = midnight KST)
        ↓
Fresh Ubuntu VM spins up on GitHub's servers
        ↓
GitHub OIDC → AWS Secrets Manager
        ↓
scripts/daily_report.py runs:
  1. Git → KST mainline snapshots and deterministic metrics
  2. Python → evidence catalog and secret redaction
  3. Gemma 4 31B → semantic analysis through forced function calls
  4. Python → evidence validation and message formatting
  5. Python → Google Chat webhook
        ↓
VM shuts down (your Mac doesn't need to be on)
```

The implementation lives in this repo at [`scripts/daily_report.py`](../scripts/daily_report.py). The small [`scripts/daily_report.sh`](../scripts/daily_report.sh) launcher only preserves compatibility with older callers.
**Any update here automatically applies to all repos using it.**

### Data handling

Only the locally sanitized evidence catalog and bounded configuration/infra diff are sent to the model. Google currently lists Gemma 4 API input and output as free on the free tier and marks free-tier content as eligible for product improvement. The sanitizer is not a substitute for an organizational data policy; repositories that prohibit external model processing should not enable AI analysis. See the [Gemini API pricing table](https://ai.google.dev/gemini-api/docs/pricing#gemma-4).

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
```

**Language presets:**

| Stack | `language` | `src_path` | `file_extension` |
|---|---|---|---|
| Spring Boot (Kotlin) | `kotlin` | `src/main/kotlin` | `.kt` |
| React / Next.js | `typescript` | `src` | `.tsx` |
| Python | `python` | `src` or `agents` | `.py` |

### Step 2 — Configure AWS access

Store `GEMINI_API_KEY` and `GOOGLE_CHAT_WEBHOOK_URL` in AWS Secrets Manager. Configure the following GitHub Actions variables at repository or Organization scope:

| Variable | Description |
|---|---|
| `AWS_DAILY_REPORT_ROLE_ARN` | OIDC role assumed by GitHub Actions |
| `GEMINI_SECRET_ID` | Secret ID containing `GEMINI_API_KEY`, or a raw key secret |
| `GOOGLE_CHAT_SECRET_ID` | Secret ID containing `GOOGLE_CHAT_WEBHOOK_URL`, or a raw webhook secret |

The OIDC role needs only `secretsmanager:GetSecretValue` for those two secrets. Do not commit account IDs, role ARNs, secret ARNs, or IAM policy documents containing live identifiers.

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
| `gemini_model` | ❌ | `gemma-4-31b-it` | Gemini API hosted analysis model |
| `gemini_secret_id` | ❌ | `vars.GEMINI_SECRET_ID` | Gemini API key Secret ID override |
| `google_chat_secret_id` | ❌ | `vars.GOOGLE_CHAT_SECRET_ID` | Chat webhook Secret ID override |

---

## Troubleshooting

**No message in Google Chat**  
→ Check Actions tab. Most common causes are a missing `GOOGLE_CHAT_SECRET_ID` variable or insufficient OIDC role permission.

**"AI 분석 생략" in message**  
→ The Gemini API key secret is missing, invalid, or inaccessible. Report still sends without the AI section when key loading fails.

**Workflow not running automatically**  
→ GitHub pauses scheduled workflows on inactive repos. Trigger once manually to reactivate.

**Commits not showing**  
→ The report compares first-parent mainline snapshots at consecutive KST midnights. Confirm the commit was reachable from mainline before the end snapshot.
