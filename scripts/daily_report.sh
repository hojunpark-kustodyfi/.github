#!/bin/bash
# daily_report.sh — AI-powered daily progress report
# Central script hosted in KustodyFi/.github
# Called by GitHub Actions reusable workflow across all repos
#
# Required env vars:
#   GEMINI_API_KEY          — Google AI Studio key
#   GOOGLE_CHAT_WEBHOOK_URL — target channel webhook
#   REPO_NAME               — display name (e.g. "kustodyfi-dev-core")
#   LANGUAGE                — kotlin | typescript | python | mixed
#   SRC_PATH                — source directory (e.g. src/main/kotlin)
#   FILE_EXT                — file extension (e.g. .kt)

set -e

REPO="${REPO_NAME:-$(basename "$PWD")}"
LANGUAGE="${LANGUAGE:-kotlin}"
SRC_PATH="${SRC_PATH:-src}"
FILE_EXT="${FILE_EXT:-.kt}"
DATE=$(TZ="Asia/Seoul" date +"%Y-%m-%d")
DATE_KST=$(TZ="Asia/Seoul" date +"%Y-%m-%d %H:%M KST")

echo "=== [$REPO] $DATE 일일 리포트 생성 (language: $LANGUAGE) ==="

# ─── 1. 오늘 커밋 ─────────────────────────────────────────────────────────────
COMMITS_RAW=$(git log \
  --after="yesterday 00:00" \
  --before="today 00:00" \
  --no-merges \
  --format="%s" 2>/dev/null || echo "")

COMMIT_COUNT=$(echo "$COMMITS_RAW" | grep -c "." 2>/dev/null || echo "0")
[ "$COMMITS_RAW" = "" ] && COMMIT_COUNT=0

echo "커밋: $COMMIT_COUNT"

# ─── 2. 라인 변화량 ───────────────────────────────────────────────────────────
LINES_STAT=$(git log \
  --after="yesterday 00:00" \
  --before="today 00:00" \
  --no-merges \
  --shortstat 2>/dev/null | \
  python3 -c "
import sys, re
ins=del_=0
for line in sys.stdin:
    m=re.search(r'(\d+) insertion',line); ins+=int(m.group(1)) if m else 0
    m=re.search(r'(\d+) deletion',line); del_+=int(m.group(1)) if m else 0
print(f'+{ins} / -{del_}')
")

# ─── 3. 신규 파일 ─────────────────────────────────────────────────────────────
NEW_FILES=$(git log \
  --after="yesterday 00:00" \
  --before="today 00:00" \
  --no-merges \
  --diff-filter=A \
  --name-only \
  --format="" 2>/dev/null | grep "\\${FILE_EXT}$" | sort -u)

NEW_COUNT=$(echo "$NEW_FILES" | grep -c "." 2>/dev/null || echo "0")
[ "$NEW_FILES" = "" ] && NEW_COUNT=0

# ─── 4. 신규 파일 구조 스냅샷 (AI 컨텍스트용) ──────────────────────────────
CODE_SNAPSHOT=""
if [ -n "$NEW_FILES" ]; then
  while IFS= read -r f; do
    [ -z "$f" ] || [ ! -f "$f" ] && continue
    BASENAME=$(basename "$f")
    case "$FILE_EXT" in
      .kt)
        PREVIEW=$(head -50 "$f" 2>/dev/null | \
          grep -E "^(class|data class|object|enum class|fun |    fun )" | \
          grep -v "^//" | head -6 | \
          sed 's/fun \([a-zA-Z0-9_]*\).*/fun \1()/' | \
          sed 's/.*class \([a-zA-Z0-9_]*\).*/class \1/' | \
          tr '\n' ', ' | sed 's/, $//')
        ;;
      .ts|.tsx)
        PREVIEW=$(head -50 "$f" 2>/dev/null | \
          grep -E "^export (default )?(function|const|class|async function|interface|type)" | \
          head -6 | sed 's/export default //' | sed 's/export //' | \
          sed 's/function \([a-zA-Z0-9_]*\).*/function \1()/' | \
          sed 's/const \([a-zA-Z0-9_]*\).*/const \1/' | \
          tr '\n' ', ' | sed 's/, $//')
        ;;
      .py)
        PREVIEW=$(head -50 "$f" 2>/dev/null | \
          grep -E "^(def |class |async def )" | head -6 | \
          sed 's/def \([a-zA-Z0-9_]*\).*/def \1()/' | \
          sed 's/class \([a-zA-Z0-9_]*\).*/class \1/' | \
          tr '\n' ', ' | sed 's/, $//')
        ;;
      *)
        PREVIEW=""
        ;;
    esac
    [ -n "$PREVIEW" ] && CODE_SNAPSHOT="${CODE_SNAPSHOT}  ${BASENAME}: ${PREVIEW}\n"
  done <<< "$NEW_FILES"
fi

# ─── 5. 전체 현황 ─────────────────────────────────────────────────────────────
TOTAL_SRC=$(find "$SRC_PATH" -name "*${FILE_EXT}" 2>/dev/null | wc -l | tr -d ' ')
TOTAL_LOC=$(find "$SRC_PATH" -name "*${FILE_EXT}" 2>/dev/null | xargs wc -l 2>/dev/null | tail -1 | awk '{print $1}' || echo "0")

# Language-specific extras
case "$LANGUAGE" in
  kotlin)
    TOTAL_API=$(find "$SRC_PATH" -name "*Controller${FILE_EXT}" 2>/dev/null | \
      xargs grep -h "@GetMapping\|@PostMapping\|@PutMapping\|@PatchMapping\|@DeleteMapping" 2>/dev/null | \
      grep -v "^import\|^//" | wc -l | tr -d ' ' || echo "0")
    TOTAL_TEST=$(find src/test -name "*${FILE_EXT}" 2>/dev/null | wc -l | tr -d ' ' || echo "0")
    EXTRAS="API ${TOTAL_API}개  /  테스트 ${TOTAL_TEST}개"
    ;;
  typescript)
    TOTAL_COMP=$(find "$SRC_PATH" -name "*.tsx" 2>/dev/null | wc -l | tr -d ' ' || echo "0")
    TOTAL_TEST=$(find . -name "*.test.ts" -o -name "*.spec.ts" 2>/dev/null | wc -l | tr -d ' ' || echo "0")
    EXTRAS="컴포넌트 ${TOTAL_COMP}개  /  테스트 ${TOTAL_TEST}개"
    ;;
  python)
    TOTAL_TEST=$(find . -name "test_*.py" -o -name "*_test.py" 2>/dev/null | wc -l | tr -d ' ' || echo "0")
    EXTRAS="테스트 ${TOTAL_TEST}개"
    ;;
  *)
    EXTRAS=""
    ;;
esac

echo "현황: $TOTAL_SRC files / $TOTAL_LOC LOC"

# ─── 6. Gemini AI 분석 ────────────────────────────────────────────────────────
echo "Gemini 분석 중..."

PROMPT="당신은 소프트웨어 엔지니어링 분석가입니다.
아래는 ${REPO} (언어: ${LANGUAGE}) 리포지토리의 오늘(${DATE}) 개발 데이터입니다.

## 커밋 목록 (${COMMIT_COUNT}건)
${COMMITS_RAW}

## 신규 파일 구조 (${NEW_COUNT}개)
$(echo -e "$CODE_SNAPSHOT")

## 라인 변화
${LINES_STAT}

아래 형식으로 한국어 분석을 작성하세요. (마크다운 없이, Google Chat 형식)

*🔍 오늘의 핵심 주제*
(오늘 작업의 핵심 테마 1-2문장. 무엇이 왜 개발됐는지.)

*📌 주요 변경사항*
• (구체적인 변경 1 — 비즈니스 의미 포함)
• (구체적인 변경 2)
• (있으면 변경 3)

*🏗️ 아키텍처 인사이트*
(새 도메인/패턴/구조가 있으면 설명. 없으면 이 섹션 생략.)

*✅ 품질*
(테스트 추가 여부, 코드 정리 등. 없으면 '품질 변경 없음')

*⚠️ 주목할 점*
(리스크나 다음에 확인할 것. 없으면 이 섹션 생략.)

각 항목은 간결하게 1-2줄로."

AI_RESPONSE=$(python3 - <<PYEOF
import urllib.request, json, os, sys

api_key = os.environ.get('GEMINI_API_KEY', '')
if not api_key:
    print('(AI 분석 생략 — GEMINI_API_KEY 미설정)')
    sys.exit(0)

prompt = """${PROMPT}"""

payload = {
    'contents': [{'parts': [{'text': prompt}]}],
    'generationConfig': {'temperature': 0.3, 'maxOutputTokens': 900}
}

url = f'https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}'
req = urllib.request.Request(url,
    data=json.dumps(payload).encode(),
    headers={'Content-Type': 'application/json'})

try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read())
        print(data['candidates'][0]['content']['parts'][0]['text'].strip())
except Exception as e:
    print(f'(AI 분석 실패: {e})')
PYEOF
)

echo "AI 분석 완료"

# ─── 7. 메시지 조립 ──────────────────────────────────────────────────────────
NO_COMMIT_NOTE=""
[ "$COMMIT_COUNT" -eq 0 ] && NO_COMMIT_NOTE="\n> ⚠️ 오늘 커밋 없음"

# 신규 파일 목록 (최대 10개)
FILE_LIST=""
if [ -n "$NEW_FILES" ] && [ "$NEW_COUNT" -gt 0 ]; then
  COUNT=0
  while IFS= read -r f; do
    [ -z "$f" ] && continue
    COUNT=$((COUNT+1))
    [ $COUNT -gt 10 ] && FILE_LIST="${FILE_LIST}\n  └ ... 외 $((NEW_COUNT-10))개" && break
    FILE_LIST="${FILE_LIST}\n  └ $(basename "$f")"
  done <<< "$NEW_FILES"
else
  FILE_LIST="\n  └ 없음"
fi

MESSAGE="*📊 ${REPO} — 일일 리포트 (${DATE})*${NO_COMMIT_NOTE}

${AI_RESPONSE}

─────────────────────
*📈 오늘 지표*
커밋: ${COMMIT_COUNT}건  |  변화량: ${LINES_STAT}
신규 파일 (${NEW_COUNT}개):${FILE_LIST}

*📦 누적 현황*
${LANGUAGE} ${TOTAL_SRC}개 파일  /  ${TOTAL_LOC}줄  /  ${EXTRAS}
─────────────────────
_${DATE_KST} 자동 생성 · Gemini 분석_"

# ─── 8. Google Chat 전송 ─────────────────────────────────────────────────────
if [ -z "$GOOGLE_CHAT_WEBHOOK_URL" ]; then
  echo "GOOGLE_CHAT_WEBHOOK_URL 미설정 — 메시지 미리보기:"
  echo "$MESSAGE"
  exit 0
fi

JSON_BODY=$(python3 -c "
import sys, json
print(json.dumps({'text': sys.stdin.read()}))
" <<< "$MESSAGE")

STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
  -X POST "$GOOGLE_CHAT_WEBHOOK_URL" \
  -H "Content-Type: application/json" \
  -d "$JSON_BODY")

[ "$STATUS" = "200" ] && echo "✅ 전송 성공" || { echo "❌ 전송 실패 (HTTP $STATUS)"; exit 1; }
