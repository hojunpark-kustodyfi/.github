# KustodyFi Engineering Automation
### AI-Powered Development Intelligence Platform

> *How we use AI to turn daily code changes and team conversations into automated tests and actionable insights*

---
---

## 📌 배경 — 왜 이게 필요했나

우리는 외부 컨트랙터와 함께 빠르게 제품을 만들어가고 있습니다.

하지만 PM 입장에서 항상 불편한 지점이 있었습니다.

> **컨트랙터가 우리가 원하는 방향으로 코드를 짜고 있는가?**  
> **얼마나 효율적으로, 얼마나 생산적으로 일하고 있는가?**

커밋 로그를 직접 뒤지거나, 매번 미팅을 잡아서 물어보지 않으면 알 방법이 없었습니다.  
그렇다고 매일 코드 리뷰를 직접 할 수는 없는 노릇이고.

**필요한 건 두 가지였습니다.**

하나 — 오늘 어떤 코드가 추가됐는지, 그게 우리가 합의한 스펙과 맞는지를 자동으로 파악하는 것.  
둘 — 대화에서 나온 요구사항이 실제로 테스트로 검증되고 있는지를 추적하는 것.

---
---

## 💡 The Solution

Two automated systems that run every night at midnight KST — requiring **zero manual work** from the team.

| | Feature 1 | Feature 2 |
|---|---|---|
| **Name** | Daily AI Progress Report | AI Spec-to-Test Pipeline |
| **Question** | What changed today? | Is it correct? |
| **Status** | ✅ LIVE | ✅ IMPLEMENTED |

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

```mermaid
flowchart LR
    A([🕛 Midnight KST]) --> B[GitHub Actions\nscheduler fires]
    B --> C[Checkout repo\nfull git history]
    C --> D[Collect today's\ncommits + new files]
    D --> E[Gemini 1.5 Flash\nAI analysis]
    E --> F([📱 Google Chat\nchannel])

    style A fill:#1a1a2e,color:#fff,stroke:#4a90d9
    style F fill:#1a1a2e,color:#fff,stroke:#4a90d9
    style E fill:#2d5a27,color:#fff,stroke:#5cb85c
```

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

### Full flow

```mermaid
flowchart TD
    A["💬 Google Chat Thread\n[FEAT-023] blotter-4eyes-approval\n\nPM: Input and approver must differ\nDev: Implemented in BlotterService\nPM: Same session can't approve twice"] 
    B["📂 Codebase\nAll source files\ndocs/ guidelines"]
    C(["🤖 Gemini AI"])
    D["📝 Generated Test File\nBlotterApprovalTest.kt\n\n✓ different users test\n✓ same session test\n✓ edge cases"]
    E["🔀 Pull Request\nRequires PM approval\nCODEOWNERS enforced"]
    F["✅ Tests Merged\nto main branch"]
    G["⚙️ CI runs nightly"]
    H(["📱 Result posted\nback to thread"])

    A -->|reads| C
    B -->|reads| C
    C -->|generates| D
    D -->|opens| E
    E -->|PM approves| F
    F --> G
    G -->|pass or fail| H

    style A fill:#1e3a5f,color:#fff,stroke:#4a90d9
    style B fill:#1e3a5f,color:#fff,stroke:#4a90d9
    style C fill:#2d5a27,color:#fff,stroke:#5cb85c
    style D fill:#3d2b1f,color:#fff,stroke:#e8a838
    style E fill:#4a1942,color:#fff,stroke:#9b59b6
    style F fill:#1a3a1a,color:#fff,stroke:#5cb85c
    style H fill:#1a1a2e,color:#fff,stroke:#4a90d9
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

### Integrity model

```mermaid
flowchart LR
    subgraph protected ["🔒 tests/generated/  (PM-gated)"]
        T1[BlotterApprovalTest.kt]
        T2[RfqBroadcastTest.kt]
    end
    subgraph free ["🔓 src/test/  (contractor-owned)"]
        T3[UnitTests.kt]
        T4[IntegrationTests.kt]
    end

    AI([🤖 AI]) -->|opens PR| protected
    PM([👤 PM]) -->|must approve| protected
    DEV([👷 Contractor]) -->|free to edit| free
    DEV -->|can suggest| protected

    style protected fill:#4a1942,color:#fff,stroke:#9b59b6
    style free fill:#1a3a1a,color:#fff,stroke:#5cb85c
    style AI fill:#2d5a27,color:#fff,stroke:#5cb85c
    style PM fill:#1e3a5f,color:#fff,stroke:#4a90d9
```

---

### CI result posted back to thread

```
🤖 AI Test Results — [FEAT-023] blotter-4eyes-approval
2026-07-09 00:05 KST

✅ BlotterApprovalTest — 3/3 passed
  ✅ 4-eyes: input and approver must be different users
  ✅ 4-eyes: different users can approve
  ✅ same session cannot approve twice

View run → github.com/KustodyFi/kustodyfi-dev-core/actions/runs/1234
```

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

One thread = one feature = one test file.

---
---

## 🏗️ How It's Built — Central Template Model

```mermaid
flowchart TD
    subgraph central ["KustodyFi/.github  (central)"]
        S1[scripts/]
        S2[workflows/]
        S3[templates/]
    end

    subgraph be ["kustodyfi-dev-core"]
        B1["12-line caller\n+ config file"]
    end

    subgraph fe ["front-end-demo"]
        F1["12-line caller\n+ config file"]
    end

    subgraph fx ["fx-town"]
        X1["12-line caller\n+ config file"]
    end

    central -->|reused by| be
    central -->|reused by| fe
    central -->|reused by| fx

    style central fill:#1e3a5f,color:#fff,stroke:#4a90d9
    style be fill:#2d2d2d,color:#fff,stroke:#888
    style fe fill:#2d2d2d,color:#fff,stroke:#888
    style fx fill:#2d2d2d,color:#fff,stroke:#888
```

Update scripts once in the central repo → all repos get it automatically.

---
---

## 🔐 Secrets Required

| Secret | Set where | Used for |
|---|---|---|
| `GEMINI_API_KEY` | Org-level (once) | AI analysis + test generation |
| `GOOGLE_CHAT_WEBHOOK_URL` | Per-repo | Daily Report |
| `GOOGLE_CHAT_SERVICE_ACCOUNT_JSON` | Org-level (once) | Reading Chat threads |

---
---

## 📊 Current Status

| Feature | Code | Live | Needs |
|---|---|---|---|
| Daily Report | ✅ | ✅ Running | `GOOGLE_CHAT_WEBHOOK_URL` per repo |
| AI Test Pipeline | ✅ | ⏳ | `GOOGLE_CHAT_SERVICE_ACCOUNT_JSON` |

---
---

## 🗺️ Roadmap

| | Feature | Status |
|---|---|---|
| 1 | Daily AI Progress Report | ✅ Live |
| 2 | AI Spec-to-Test Pipeline | ✅ Implemented |
| 3 | PR Review AI — Gemini reviews PRs against spec | 🔮 Future |
| 4 | Contractor Scorecard — weekly quality metrics | 🔮 Future |
| 5 | MCP Server — expose all APIs as AI-callable tools | 🔨 In Design |

---
---

## 📎 Resources

| | Link |
|---|---|
| This repo | [github.com/KustodyFi/.github](https://github.com/KustodyFi/.github) |
| Feature 1 docs | [docs/01-daily-progress-report.md](./docs/01-daily-progress-report.md) |
| Feature 2 docs | [docs/02-ai-test-pipeline.md](./docs/02-ai-test-pipeline.md) |
| Templates | [templates/](./templates/) |

---

*KustodyFi Engineering · 2026-07-08*
