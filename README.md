# KustodyFi Shared Workflows & Automation

> Shared GitHub Actions workflows, AI tooling, and engineering automation  
> used across all KustodyFi repositories.

📊 **[View Presentation → 2026-07-08-engineering-automation.md](./2026-07-08-engineering-automation.md)**

---

## 🗂️ Features

| # | Feature | Status | Description |
|---|---|---|---|
| 1 | [Daily AI Progress Report](./docs/01-daily-progress-report.md) | ✅ **LIVE** | Nightly Gemini-powered report to Google Chat |
| 2 | [AI Spec-to-Test Pipeline](./docs/02-ai-test-pipeline.md) | ✅ **IMPLEMENTED** | Chat threads → AI generates tests → PM-gated PR |

---

## 📁 Repository Structure

```
.github/
├── workflows/
│   ├── daily-report.yml          ← Reusable: nightly progress report
│   └── ai-test-generator.yml     ← Reusable: AI test generation (coming)
scripts/
├── daily_report.py               ← Daily report pipeline (Gemini + Google Chat)
└── generate_tests.py             ← AI test generator (coming)
templates/
├── daily-report-caller.yml       ← Copy into any repo to enable daily report
└── ai-test-generator-caller.yml  ← Copy into any repo to enable test gen (coming)
docs/
├── 01-daily-progress-report.md   ← Feature 1 documentation
└── 02-ai-test-pipeline.md        ← Feature 2 documentation
README.md                         ← This file
```

---

## 🚀 Quick Start — Adding a Feature to Your Repo

### Daily Progress Report (30 seconds)

```yaml
# Create: .github/workflows/daily-report.yml in your repo
name: Daily Report
on:
  schedule:
    - cron: '0 15 * * *'
  workflow_dispatch:
jobs:
  report:
    uses: KustodyFi/.github/.github/workflows/daily-report.yml@main
    with:
      repo_name: your-repo-name
      language: kotlin          # kotlin | typescript | python
      src_path: src/main/kotlin
      file_extension: .kt
    secrets:
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GOOGLE_CHAT_WEBHOOK_URL: ${{ secrets.GOOGLE_CHAT_WEBHOOK_URL }}
```

→ See full setup: [docs/01-daily-progress-report.md](./docs/01-daily-progress-report.md)

---

## 🔐 Required Secrets

| Secret | Scope | Used by |
|---|---|---|
| `GEMINI_API_KEY` | Org-level (set once) | All features |
| `GOOGLE_CHAT_WEBHOOK_URL` | Per-repo | Daily Report |
| `GOOGLE_CHAT_API_TOKEN` | Org-level | AI Test Pipeline (coming) |

Set org-level secrets at:  
`github.com/organizations/KustodyFi/settings/secrets/actions`

---

## 📌 Repos Using This

| Repository | Daily Report | AI Tests |
|---|---|---|
| [kustodyfi-dev-core](https://github.com/KustodyFi/kustodyfi-dev-core) | ✅ | 📋 planned |
| [front-end-demo](https://github.com/KustodyFi/front-end-demo) | ✅ | 📋 planned |
| [fx-town](https://github.com/KustodyFi/fx-town) | ✅ | — |

---

## 📞 Contact

Questions or proposals: Jae Hyung Lee (CISO / PM)
