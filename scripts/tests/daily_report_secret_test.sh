#!/bin/bash

set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPORT_SCRIPT=$(cd "$SCRIPT_DIR/.." && pwd)/daily_report.sh
TEMP_DIR=$(mktemp -d)
trap 'rm -rf "$TEMP_DIR"' EXIT

mkdir -p "$TEMP_DIR/bin"
cat > "$TEMP_DIR/bin/aws" <<'FAKE_AWS'
#!/bin/bash
set -euo pipefail

case "${FAKE_AWS_MODE:?}" in
  raw-gemini)
    printf '%s' 'test-raw-gemini-key'
    ;;
  json-gemini)
    printf '%s' '{"GEMINI_API_KEY":"test-json-key"}'
    ;;
  raw-chat)
    printf '%s' 'https://example.invalid/test-webhook'
    ;;
  json-chat)
    printf '%s' '{"GOOGLE_CHAT_WEBHOOK_URL":"https://example.invalid/json-webhook"}'
    ;;
  missing)
    printf '%s' '{"OTHER_KEY":"not-used"}'
    ;;
  should-not-run)
    exit 99
    ;;
esac
FAKE_AWS
chmod +x "$TEMP_DIR/bin/aws"

cat > "$TEMP_DIR/bin/python3" <<'PYTHON3_WRAPPER'
#!/bin/bash
exec python "$@"
PYTHON3_WRAPPER
chmod +x "$TEMP_DIR/bin/python3"

export PATH="$TEMP_DIR/bin:$PATH"
export DAILY_REPORT_SOURCE_ONLY=true
# shellcheck source=../daily_report.sh
source "$REPORT_SCRIPT"
set +e

GEMINI_API_KEY='existing-key'
export FAKE_AWS_MODE='should-not-run'
load_gemini_api_key
[ "$?" -eq 0 ] && [ "$GEMINI_API_KEY" = 'existing-key' ] || exit 1

GEMINI_API_KEY=''
unset GEMINI_SECRET_ID
export FAKE_AWS_MODE='should-not-run'
load_gemini_api_key >/dev/null 2>&1
[ "$?" -ne 0 ] || exit 1

export GEMINI_SECRET_ID='example/gemini-secret'
export FAKE_AWS_MODE='raw-gemini'
load_gemini_api_key
[ "$?" -eq 0 ] && [ "$GEMINI_API_KEY" = 'test-raw-gemini-key' ] || exit 1

GEMINI_API_KEY=''
export FAKE_AWS_MODE='json-gemini'
load_gemini_api_key
[ "$?" -eq 0 ] && [ "$GEMINI_API_KEY" = 'test-json-key' ] || exit 1

GEMINI_API_KEY=''
export FAKE_AWS_MODE='missing'
load_gemini_api_key >/dev/null 2>&1
[ "$?" -ne 0 ] || exit 1

GOOGLE_CHAT_WEBHOOK_URL='existing-webhook'
export FAKE_AWS_MODE='should-not-run'
load_google_chat_webhook_url
[ "$?" -eq 0 ] && [ "$GOOGLE_CHAT_WEBHOOK_URL" = 'existing-webhook' ] || exit 1

GOOGLE_CHAT_WEBHOOK_URL=''
unset GOOGLE_CHAT_SECRET_ID
export FAKE_AWS_MODE='should-not-run'
load_google_chat_webhook_url >/dev/null 2>&1
[ "$?" -ne 0 ] || exit 1

export GOOGLE_CHAT_SECRET_ID='example/chat-secret'
export FAKE_AWS_MODE='raw-chat'
load_google_chat_webhook_url
[ "$?" -eq 0 ] && [ "$GOOGLE_CHAT_WEBHOOK_URL" = 'https://example.invalid/test-webhook' ] || exit 1

GOOGLE_CHAT_WEBHOOK_URL=''
export FAKE_AWS_MODE='json-chat'
load_google_chat_webhook_url
[ "$?" -eq 0 ] && [ "$GOOGLE_CHAT_WEBHOOK_URL" = 'https://example.invalid/json-webhook' ] || exit 1

EXPECTED_MESSAGE=$'📊 한글 인코딩 테스트 — 일일 리포트\n  └ 정상'
JSON_BODY=$("$PYTHON_BIN" -c '
import json
import sys

sys.stdout.write(json.dumps({"text": sys.stdin.read()}))
' <<< "$EXPECTED_MESSAGE")
printf '%s' "$JSON_BODY" | "$PYTHON_BIN" -c '
import json
import sys

text = json.load(sys.stdin)["text"]
assert "📊 한글 인코딩 테스트 — 일일 리포트" in text
assert "└ 정상" in text
assert "�" not in text
'

echo "daily_report secret loading tests passed"
