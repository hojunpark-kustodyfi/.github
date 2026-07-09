# KustodyFi/.github — State of Play

> 이 파일은 Antigravity(AI 에이전트)와 작업 시 컨텍스트 공유용입니다.  
> 새 대화 시작할 때 "STATE.md 읽고 시작해" 하면 됩니다.

**Last updated:** 2026-07-09

---

## ✅ 완료된 것

### Feature 1 — Daily AI Progress Report
- 중앙 스크립트: `scripts/daily_report.sh`
- Reusable workflow: `.github/workflows/daily-report.yml`
- 연결된 리포: `kustodyfi-dev-core` (Kotlin), `front-end-demo` (TS), `fx-town` (Python)
- **Secrets 미등록** → 자정 실행 안 됨

### Feature 2 — AI Spec-to-Test Pipeline
- 스크립트 3개 완료: `read_chat_thread.py`, `generate_tests.py`, `report_ci_results.py`
- Reusable workflows 완료: `ai-test-generator.yml`, `ai-test-runner.yml`
- Templates 완료: `templates/`
- **Secrets 미등록** → 비활성 상태

### 문서
- `README.md` — 기능 인덱스
- `2026-07-08-engineering-automation.md` — 프레젠테이션 (Mermaid 다이어그램)
- `docs/01-daily-progress-report.md` — Feature 1 상세
- `docs/02-ai-test-pipeline.md` — Feature 2 상세

---

## ⏳ 활성화 대기 (Secrets 등록 필요)

| Secret | 용도 | 등록 위치 |
|---|---|---|
| `GEMINI_API_KEY` | AI 분석 | GitHub Org-level |
| `GOOGLE_CHAT_WEBHOOK_URL` | Daily report 전송 | 각 리포별 |
| `GOOGLE_CHAT_SERVICE_ACCOUNT_JSON` | Chat 스레드 읽기 (Feature 2) | GitHub Org-level |

**Org Secrets 등록 URL:**  
`https://github.com/organizations/KustodyFi/settings/secrets/actions`

---

## 📋 다음 할 일

- [ ] `GEMINI_API_KEY` Org Secret 등록
- [ ] `GOOGLE_CHAT_WEBHOOK_URL` 각 리포 등록 (채널 webhook URL 필요)
- [ ] `GOOGLE_CHAT_SERVICE_ACCOUNT_JSON` 발급 + Org 등록
- [ ] `kustodyfi-dev-core`, `front-end-demo` 에 ai-test caller 파일 추가
- [ ] Branch protection + CODEOWNERS 설정 (AI test pipeline 활성화 시)
- [ ] `[FEAT-NNN]` 스레드 네이밍 컨벤션 팀 공유

---

## 🗂️ 로컬 경로

| 리포 | 로컬 경로 |
|---|---|
| `KustodyFi/.github` | `/Users/jaehyunglee/Desktop/Github/.github-org` |
| `kustodyfi-dev-core` | `/Users/jaehyunglee/Desktop/Github/kustodyfi-dev-core` |
| `front-end-demo` | `/Users/jaehyunglee/Desktop/Github/front-end-demo` |
| `fx-town` | `/Users/jaehyunglee/Desktop/Github/fx-town` |

---

## 💡 스레드 네이밍 컨벤션

```
[FEAT-NNN] feature-description   → AI 테스트 생성
[BUG-NNN]  bug-description       → AI 회귀 테스트 생성
[CHORE-NNN] ...                  → 스킵
[SPIKE-NNN] ...                  → 스킵
```
