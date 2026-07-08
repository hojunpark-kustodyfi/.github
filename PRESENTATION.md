# KustodyFi Engineering Automation
### AI-Powered Development Intelligence Platform

> *How we use AI to turn daily code changes and team conversations into automated tests and actionable insights*

---
---

## 📌 The Problem

We build fast. Contractors push code daily.  
But as a PM and CISO, I couldn't answer two simple questions:

> **"What actually happened in the codebase today?"**  
> **"Is the code doing what we agreed it should do?"**

The answers were buried in git logs, Slack threads, and memory.

---
---

## 💡 The Solution

Two automated systems that run every night at midnight KST — requiring **zero manual work** from the team.

---

```
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│   FEATURE 1           FEATURE 2                                  │
│                                                                  │
│   Daily Report        AI Test Pipeline                           │
│   ───────────         ────────────────                           │
│   What changed?       Is it correct?                             │
│   ✅ LIVE             ✅ IMPLEMENTED                              │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

---
---

## Feature 1 — Daily AI Progress Report

### What it does

Every night at midnight KST, this lands in a Google Chat channel:

---

```
📊 kustodyfi-dev-core — 일일 리포트 (2026-07-08)

🔍 오늘의 핵심 주제
SPOT 현물 FX 주문의 전체 생명주기(체결→승인→결제→취소)를
처음부터 끝까지 구현한 날입니다. 단순 CRUD가 아닌
상태머신 기반 워크플로우를 새로 도입했습니다.

📌 주요 변경사항
• SpotOrderService (477줄) — SPOT 주문 핵심 로직. 체결/취소/타임아웃 조율
• SpotOrderStateMachine — 주문 상태 전환 (DRAFT→PENDING→APPROVED→SETTLED)
• ControllerAuthorizationCoverageTest — Controller 인가 누락 자동 탐지

🏗️ 아키텍처 인사이트
spotorder/ 신규 도메인이 추가되며 기존 blotter와 분리됨.
타임아웃 처리를 별도 컴포넌트(SpotOrderTimer)로 분리한 설계.

✅ 품질
8개 테스트 파일 신규 추가. 상태머신, 타이머, 체결 로직 단위테스트 포함.

─────────────────────────────────────────────
📈 오늘 지표
커밋: 12건  |  변화량: +3,142 / -216  |  신규 파일: 24개

📦 누적 현황
Kotlin 280개 파일  /  15,100줄  /  API 92개  /  테스트 18개
─────────────────────────────────────────────
2026-07-09 00:00 KST 자동 생성 · Gemini 분석
```

---

### How it works

```
Midnight KST
     ↓
GitHub spins up a VM (their servers, not yours)
     ↓
Reads today's git commits + new files + code structure
     ↓
Sends everything to Gemini 1.5 Flash
     ↓
Gemini writes the analysis in Korean
     ↓
Posted to Google Chat
     ↓
VM shuts down
```

**Your Mac does not need to be on.**

---

### Currently live on

| Repository | Language | Channel |
|---|---|---|
| `kustodyfi-dev-core` | Kotlin | BE team |
| `front-end-demo` | TypeScript | FE team |
| `fx-town` | Python | FX Town team |

---
---

## Feature 2 — AI Spec-to-Test Pipeline

### The idea in one sentence

> *The Google Chat conversation IS the specification.  
> AI reads it, reads the code, and writes the tests.*

---

### The flow

```
  PM creates a thread in Google Chat
  ┌─────────────────────────────────────────────┐
  │ [FEAT-023] blotter-4eyes-approval            │
  │                                             │
  │ PM: "Input and approver must be different"   │
  │ Dev: "Implemented in BlotterService"         │
  │ PM: "Also — same session can't approve twice"│
  └────────────────────┬────────────────────────┘
                       │  AI reads this every night
                       ↓
         AI also reads the entire codebase
                       ↓
              Gemini generates tests
                       ↓
         ┌─────────────────────────┐
         │  BlotterApprovalTest.kt  │
         │                         │
         │  ✓ different users test  │
         │  ✓ same session test     │
         │  ✓ edge cases           │
         └─────────────┬───────────┘
                       ↓
              PR opened → PM reviews
                       ↓
                  Tests merged
                       ↓
         CI runs nightly → result posted back to thread
```

---

### Example generated test

```kotlin
// AUTO-GENERATED — requires PM approval to modify
// Source: [FEAT-023] blotter-4eyes-approval

@SpringBootTest
class BlotterApprovalTest {

    @Test
    fun `4-eyes - input and approver must be different users`() {
        // Thread: "Input and approver must be different people"
        val blotter = createBlotter(createdBy = "user-A")
        assertThrows<SameUserApprovalException> {
            blotterService.approve(blotter, approvedBy = "user-A")
        }
    }

    @Test
    fun `same session cannot approve twice`() {
        // Thread: "Also check same session cannot approve twice"
        val blotter = createBlotter(createdBy = "user-A")
        blotterService.approve(blotter, approvedBy = "user-B")
        assertThrows<AlreadyApprovedException> {
            blotterService.approve(blotter, approvedBy = "user-C")
        }
    }
}
```

Each test links back to the exact message in the conversation that created it.

---

### Integrity — who can change what

```
tests/
└── generated/                ← AI writes here
    └── BlotterApprovalTest.kt

CODEOWNERS:
  tests/generated/  →  @KustodyFi-JaeLee  (PM required)
  src/test/         →  @contractors       (free to modify)
```

**What this means:**
- AI opens a PR when tests are generated
- PM gets notified automatically
- Contractor can suggest edits
- **PR cannot merge without PM approval**
- Git blame shows PM approved every line

---

### CI result posted back to the thread

```
🤖 AI Test Results — [FEAT-023] blotter-4eyes-approval
2026-07-09 00:05 KST

✅ BlotterApprovalTest — 3/3 passed
  ✅ 4-eyes: input and approver must be different users
  ✅ 4-eyes: different users can approve
  ✅ same session cannot approve twice

View run → github.com/KustodyFi/kustodyfi-dev-core/actions/runs/1234
```

If a test fails, the thread is notified immediately with the failure reason.

---
---

## 📋 Thread Naming Convention

PM creates threads with this prefix system:

| Prefix | When | AI Action |
|---|---|---|
| `[FEAT-001]` | New feature | ✅ Generate tests |
| `[BUG-012]` | Bug investigation | ✅ Generate regression test |
| `[CHORE-03]` | Refactor / cleanup | ⏭️ Skip |
| `[SPIKE-07]` | Research | ⏭️ Skip |

**Examples:**
```
[FEAT-001] blotter-4eyes-approval
[FEAT-002] rfq-multi-cp-broadcast
[BUG-012]  rfq-timeout-not-resetting
```

Convention: numbers are org-wide sequential. One thread = one feature = one test file.

---
---

## 🏗️ How It's Built

Everything lives in one central repository: **`KustodyFi/.github`**

```
KustodyFi/.github/                ← central (maintained here)
├── scripts/
│   ├── daily_report.sh           ← Feature 1 engine
│   ├── read_chat_thread.py       ← reads Chat threads via API
│   ├── generate_tests.py         ← calls Gemini, writes test files
│   └── report_ci_results.py      ← posts CI results back to Chat
├── .github/workflows/
│   ├── daily-report.yml          ← reusable: nightly report
│   ├── ai-test-generator.yml     ← reusable: test generation + PR
│   └── ai-test-runner.yml        ← reusable: run tests + notify
└── templates/                    ← copy-paste to add to any repo
```

Each dev repo adds **one file** (12 lines):

```yaml
# .github/workflows/ai-test-generator.yml
jobs:
  generate:
    uses: KustodyFi/.github/.github/workflows/ai-test-generator.yml@main
    with:
      repo_name: kustodyfi-dev-core
      space_id: YOUR_CHAT_SPACE
    secrets:
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GOOGLE_CHAT_SERVICE_ACCOUNT_JSON: ${{ secrets.GOOGLE_CHAT_SERVICE_ACCOUNT_JSON }}
```

**That's it.** Update the central scripts once → all repos get it automatically.

---
---

## 🔐 Secrets Required

| Secret | Set where | Used for |
|---|---|---|
| `GEMINI_API_KEY` | Org-level (once) | AI analysis + test generation |
| `GOOGLE_CHAT_WEBHOOK_URL` | Per-repo | Daily Report posting |
| `GOOGLE_CHAT_SERVICE_ACCOUNT_JSON` | Org-level (once) | Reading Chat threads |

**Org-level** = set once in `github.com/organizations/KustodyFi/settings/secrets/actions`  
All repos automatically inherit it. No per-repo setup needed.

---
---

## 📊 Current Status

| Feature | Code | Live | Activation |
|---|---|---|---|
| Daily Report | ✅ Done | ✅ Running | Needs `GOOGLE_CHAT_WEBHOOK_URL` per repo |
| AI Test Pipeline | ✅ Done | ⏳ Pending | Needs `GOOGLE_CHAT_SERVICE_ACCOUNT_JSON` |

### To activate Feature 2:

```
Step 1 — Google Cloud Console
  → IAM → Service Accounts → Create
  → Grant: Google Chat API (read scope)
  → Download JSON key
  → base64 encode → add as GitHub org secret

Step 2 — Start using thread naming convention
  → PM creates threads with [FEAT-NNN] prefix

Step 3 — Branch protection
  → Settings → Branches → main
  → Require PR + CODEOWNERS review

Done. Tests generate every midnight automatically.
```

---
---

## 🗺️ What Comes Next

| | Idea | Status |
|---|---|---|
| Feature 3 | **PR Review AI** — Gemini reviews every PR against spec | Future |
| Feature 4 | **Contractor Scorecard** — weekly quality metrics per contributor | Future |
| Feature 5 | **MCP Server** — expose all APIs as AI-callable tools | In Design |

---
---

## 📎 Resources

| | Link |
|---|---|
| This repo | [github.com/KustodyFi/.github](https://github.com/KustodyFi/.github) |
| Feature 1 docs | [docs/01-daily-progress-report.md](./docs/01-daily-progress-report.md) |
| Feature 2 docs | [docs/02-ai-test-pipeline.md](./docs/02-ai-test-pipeline.md) |
| Templates | [templates/](./templates/) |
| BE repo | [github.com/KustodyFi/kustodyfi-dev-core](https://github.com/KustodyFi/kustodyfi-dev-core) |
| FE repo | [github.com/KustodyFi/front-end-demo](https://github.com/KustodyFi/front-end-demo) |

---

*Built by Jae Hyung Lee · KustodyFi Engineering*
