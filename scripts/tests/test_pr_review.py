#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

import pr_review  # noqa: E402


class GeminiSecretTest(unittest.TestCase):
    def test_requires_direct_key_or_explicit_secret_id(self) -> None:
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaisesRegex(pr_review.ReviewError, "GEMINI_API_KEY"):
                pr_review.read_gemini_api_key("", "ap-northeast-2")


class GeminiRetryTest(unittest.TestCase):
    def test_uses_retry_after_header_or_error_detail_with_cap(self) -> None:
        self.assertEqual(pr_review.gemini_retry_delay({"Retry-After": "3"}, ""), 4.0)
        self.assertAlmostEqual(
            pr_review.gemini_retry_delay({}, "Please retry in 19.8139s."),
            20.8139,
        )
        self.assertEqual(pr_review.gemini_retry_delay({"Retry-After": "120"}, ""), 59.0)

    def test_detects_daily_quota_as_non_retryable(self) -> None:
        detail = '"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"'
        self.assertTrue(pr_review.is_gemini_daily_quota_error(detail))
        self.assertFalse(pr_review.is_gemini_daily_quota_error("Please retry in 19.8s"))


class SecretRedactorTest(unittest.TestCase):
    def test_redacts_credentials_but_preserves_architecture_signals(self) -> None:
        fake_aws_key = "AKIA" + "1234567890ABCDEF"
        fake_google_key = "AIza" + "abcdefghijklmnopqrstuvwxyz123456"
        fake_jwt = "eyJabcdefghijk.eyJ1234567890.abcdefghijklmnop"
        redactor = pr_review.SecretRedactor()

        source = [
            "cpuArchitecture: ARM64",
            "requiresCompatibilities: FARGATE",
            "path: /tmp/corporate-members",
            "username: database-admin",
            "password: actual-password",
            f"api-key: {fake_google_key}",
            f"access-key: {fake_aws_key}",
            f"jwt: {fake_jwt}",
            "url: jdbc:mysql://db-user:db-password@private.cluster.amazonaws.com:3306/core",
            "role: arn:aws:iam::123456789012:role/example",
            "private_key: -----BEGIN PRIVATE KEY-----",
            "private-body",
            "-----END PRIVATE KEY-----",
        ]
        sanitized = "\n".join(redactor.redact(line) for line in source)

        self.assertIn("ARM64", sanitized)
        self.assertIn("FARGATE", sanitized)
        self.assertIn("/tmp/corporate-members", sanitized)
        self.assertIn("<DB_HOST>", sanitized)
        self.assertIn("<AWS_ACCOUNT_ID>", sanitized)
        self.assertNotIn("database-admin", sanitized)
        self.assertNotIn("actual-password", sanitized)
        self.assertNotIn(fake_google_key, sanitized)
        self.assertNotIn(fake_aws_key, sanitized)
        self.assertNotIn(fake_jwt, sanitized)
        self.assertNotIn("private.cluster.amazonaws.com", sanitized)
        self.assertNotIn("private-body", sanitized)


class GitDiffParsingTest(unittest.TestCase):
    def test_parse_name_status_handles_modified_and_renamed_files(self) -> None:
        raw = b"M\0src/App.kt\0R097\0old-name.kt\0new-name.kt\0"
        changes = pr_review.parse_name_status(raw)

        self.assertEqual(
            changes,
            [
                pr_review.ChangedPath(status="M", path="src/App.kt"),
                pr_review.ChangedPath(status="R097", path="new-name.kt", old_path="old-name.kt"),
            ],
        )

    def test_parse_unified_patch_maps_right_side_lines(self) -> None:
        patch = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -10,3 +10,4 @@
 context
-old_value = 1
+new_value = 2
+added = True
 tail
"""
        lines = pr_review.parse_unified_patch(patch)

        self.assertEqual(
            lines,
            [
                pr_review.DiffLine("context", "context", 10, 10),
                pr_review.DiffLine("delete", "old_value = 1", 11, None),
                pr_review.DiffLine("add", "new_value = 2", None, 11),
                pr_review.DiffLine("add", "added = True", None, 12),
                pr_review.DiffLine("context", "tail", 12, 13),
            ],
        )

    def test_excludes_generated_and_lock_files(self) -> None:
        self.assertFalse(pr_review.should_review_path("build/generated/App.kt"))
        self.assertFalse(pr_review.should_review_path("pnpm-lock.yaml"))
        self.assertFalse(pr_review.should_review_path("web/app.min.js"))
        self.assertTrue(pr_review.should_review_path("src/main/App.kt"))
        self.assertTrue(pr_review.should_review_path("ecs/task-definition.json"))


class EvidenceAndValidationTest(unittest.TestCase):
    def test_render_evidence_tracks_only_visible_added_lines(self) -> None:
        patch = pr_review.FilePatch(
            path="src/config.yml",
            status="M",
            lines=[
                pr_review.DiffLine("context", "management:", 1, 1),
                pr_review.DiffLine("delete", "  password: old-secret", 2, None),
                pr_review.DiffLine("add", "  password: new-secret", None, 2),
                pr_review.DiffLine("add", "  show-details: always", None, 3),
            ],
        )

        evidence, allowed, truncated = pr_review.render_evidence(
            [patch], max_lines_per_file=20, max_chars=5000
        )

        self.assertEqual(truncated, 0)
        self.assertEqual(allowed, {"src/config.yml": {2, 3}})
        self.assertIn("R2 +   password: <REDACTED>", evidence)
        self.assertIn("R3 +   show-details: always", evidence)
        self.assertNotIn("new-secret", evidence)
        self.assertNotIn("old-secret", evidence)

    def test_validation_rejects_hallucinated_or_low_confidence_findings(self) -> None:
        raw = {
            "summary": "요약",
            "findings": [
                {
                    "path": "src/App.kt",
                    "line": 12,
                    "severity": "high",
                    "confidence": 0.95,
                    "title": "유효한 문제",
                    "body": "실행 시 데이터가 유실됩니다.",
                },
                {
                    "path": "src/App.kt",
                    "line": 999,
                    "severity": "critical",
                    "confidence": 0.99,
                    "title": "없는 라인",
                    "body": "잘못된 위치입니다.",
                },
                {
                    "path": "src/App.kt",
                    "line": 13,
                    "severity": "medium",
                    "confidence": 0.50,
                    "title": "낮은 확신도",
                    "body": "확실하지 않습니다.",
                },
                {
                    "path": "src/App.kt",
                    "line": 13,
                    "severity": "low",
                    "confidence": 0.99,
                    "title": "낮은 심각도",
                    "body": "스타일 의견입니다.",
                },
            ],
        }

        result = pr_review.validate_review_result(
            raw,
            {"src/App.kt": {12, 13}},
            max_findings=5,
            min_confidence=0.85,
        )

        self.assertEqual(len(result.findings), 1)
        self.assertEqual(result.findings[0].line, 12)

    def test_review_payload_uses_comment_event_and_right_side(self) -> None:
        context = pr_review.ReviewContext(
            repository="KustodyFi/example",
            pr_number=7,
            base_sha="base",
            head_sha="abcdef1234567890",
        )
        finding = pr_review.Finding(
            path="src/App.kt",
            line=12,
            severity="high",
            confidence=0.95,
            title="문제",
            body="수정이 필요합니다.",
        )
        payload = pr_review.build_review_payload(
            context, pr_review.ReviewResult(summary="요약", findings=(finding,))
        )

        self.assertEqual(payload["event"], "COMMENT")
        self.assertEqual(payload["commit_id"], context.head_sha)
        self.assertEqual(payload["comments"][0]["side"], "RIGHT")
        self.assertEqual(payload["comments"][0]["line"], 12)
        self.assertIn(pr_review.review_marker(context.head_sha), payload["body"])


class ContextTest(unittest.TestCase):
    def test_context_detects_fork_and_draft(self) -> None:
        event = {
            "number": 11,
            "pull_request": {
                "title": "test",
                "body": "body",
                "draft": True,
                "base": {
                    "sha": "base-sha",
                    "repo": {"full_name": "KustodyFi/core"},
                },
                "head": {
                    "sha": "head-sha",
                    "repo": {"full_name": "someone/core"},
                },
            },
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            event_path = Path(temp_dir) / "event.json"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            args = argparse.Namespace(
                event_path=str(event_path),
                repository="KustodyFi/core",
                pr_number=None,
                base_sha=None,
                head_sha=None,
            )
            context = pr_review.build_context(args)

        self.assertEqual(context.pr_number, 11)
        self.assertTrue(context.is_fork)
        self.assertTrue(context.is_draft)


if __name__ == "__main__":
    unittest.main()
