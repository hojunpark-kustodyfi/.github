#!/bin/bash

set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPORT_SCRIPT=$(cd "$SCRIPT_DIR/.." && pwd)/daily_report.sh

if [ -n "${PYTHON_BIN:-}" ]; then
  export PYTHON_BIN
elif python3 -c 'import sys' >/dev/null 2>&1; then
  export PYTHON_BIN=python3
elif python -c 'import sys' >/dev/null 2>&1; then
  export PYTHON_BIN=python
else
  echo 'Python 3 executable not found' >&2
  exit 1
fi

export DAILY_REPORT_SOURCE_ONLY=true
# shellcheck source=../daily_report.sh
source "$REPORT_SCRIPT"

FAKE_AWS_KEY="AKIA""1234567890ABCDEF"
FAKE_GOOGLE_KEY="AIza""abcdefghijklmnopqrstuvwxyz123456"
FAKE_GITHUB_TOKEN="ghp_""abcdefghijklmnopqrstuvwxyz123456"
FAKE_JWT="eyJabcdefghijk.eyJ1234567890.abcdefghijklmnop"

SANITIZED=$(
  printf '%s\n' \
    'diff --git a/ecs/task-definition-dev.json b/ecs/task-definition-dev.json' \
    '+++ b/ecs/task-definition-dev.json' \
    '@@ -1,2 +1,12 @@' \
    '+"cpuArchitecture": "ARM64"' \
    '+"requiresCompatibilities": ["FARGATE"]' \
    '+"executionRoleArn": "arn:aws:iam::123456789012:role/example-ecs-execution"' \
    '+"name": "DB_PASSWORD",' \
    '+"valueFrom": "arn:aws:secretsmanager:ap-northeast-2:123456789012:secret:example/db-password"' \
    'diff --git a/src/main/resources/application-develop.yml b/src/main/resources/application-develop.yml' \
    '+++ b/src/main/resources/application-develop.yml' \
    '@@ -1,2 +1,12 @@' \
    '+username: database-admin' \
    '+password: actual-password-value' \
    "+api-key: ${FAKE_GOOGLE_KEY}" \
    "+access-key: ${FAKE_AWS_KEY}" \
    "+github-token: ${FAKE_GITHUB_TOKEN}" \
    "+jwt: ${FAKE_JWT}" \
    '+webhook: https://chat.googleapis.com/v1/spaces/example/messages?key=actual-key&token=actual-token' \
    '+url: jdbc:mysql://db-user:db-password@private.cluster.amazonaws.com:3306/core?password=actual-password' \
    '+host: 10.20.30.40' \
    '+path: /tmp/corporate-members' \
    '+private_key: -----BEGIN PRIVATE KEY-----' \
    '+private-key-body-must-not-remain' \
    '+-----END PRIVATE KEY-----' | \
    sanitize_report_evidence
)

assert_contains() {
  [[ "$SANITIZED" == *"$1"* ]] || {
    echo "expected sanitized evidence to contain: $1" >&2
    exit 1
  }
}

assert_not_contains() {
  [[ "$SANITIZED" != *"$1"* ]] || {
    echo "sensitive value remained in sanitized evidence" >&2
    exit 1
  }
}

assert_contains 'ARM64'
assert_contains 'FARGATE'
assert_contains '/tmp/corporate-members'
assert_contains '<AWS_ACCOUNT_ID>'
assert_contains '<REDACTED>'
assert_contains '<SECRET_REFERENCE>'
assert_contains '<DB_HOST>'
assert_contains '<IP_ADDRESS>'
assert_contains '<PRIVATE_KEY_BLOCK_REDACTED>'

assert_not_contains '123456789012'
assert_not_contains 'actual-password-value'
assert_not_contains 'database-admin'
assert_not_contains "$FAKE_GOOGLE_KEY"
assert_not_contains "$FAKE_AWS_KEY"
assert_not_contains "$FAKE_GITHUB_TOKEN"
assert_not_contains "$FAKE_JWT"
assert_not_contains 'chat.googleapis.com'
assert_not_contains 'db-user'
assert_not_contains 'db-password'
assert_not_contains 'private.cluster.amazonaws.com'
assert_not_contains '10.20.30.40'
assert_not_contains 'private-key-body-must-not-remain'

LIMITED=$(
  {
    printf '%s\n' 'diff --git a/infra/example.yml b/infra/example.yml'
    for number in $(seq 1 20); do
      printf '+setting_%s: safe-value\n' "$number"
    done
  } | REPORT_EVIDENCE_MAX_LINES=8 REPORT_EVIDENCE_FILE_LINES=3 sanitize_report_evidence
)

[[ "$LIMITED" == *'<FILE_DIFF_TRUNCATED>'* ]] || {
  echo 'per-file evidence limit was not applied' >&2
  exit 1
}
[[ $(printf '%s\n' "$LIMITED" | wc -l | tr -d ' ') -le 8 ]] || {
  echo 'global evidence line limit was not applied' >&2
  exit 1
}

echo "daily_report evidence sanitization tests passed"
