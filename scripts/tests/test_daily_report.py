#!/usr/bin/env python3

from __future__ import annotations

import json
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from unittest import mock


SCRIPTS_DIR = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

import daily_report  # noqa: E402


def sample_report_state(model: str) -> daily_report.ReportState:
    config = daily_report.Config(repo_name="example", gemini_model=model)
    window = daily_report.ReportWindow.yesterday_kst(
        datetime(2026, 7, 15, 9, 0, tzinfo=daily_report.KST)
    )
    evidence = {
        "C01": daily_report.EvidenceItem("C01", "abc1234", "commit: example"),
        "F01": daily_report.EvidenceItem("F01", "src/app.py", "file status: M"),
    }
    return daily_report.ReportState(
        config=config,
        window=window,
        report_base="base",
        report_head="head",
        diff_base="base",
        report_range="base..head",
        base_label="base",
        head_label="head",
        commit_count=1,
        merge_count=0,
        changed_files=["src/app.py"],
        changed_status=["M\tsrc/app.py"],
        new_files=[],
        insertions=1,
        deletions=0,
        categories={
            "product": 1,
            "test": 0,
            "infra": 0,
            "config": 0,
            "docs": 0,
            "other": 0,
        },
        evidence=evidence,
        architecture_evidence="",
        code_snapshot="src/app.py: def changed()",
        total_source_files=1,
        total_loc=10,
        extras="테스트 파일 0개",
    )


class EvidenceSanitizationTests(unittest.TestCase):
    def test_sensitive_values_are_redacted_but_architecture_signals_remain(
        self,
    ) -> None:
        fake_aws_key = "AKIA" + "1234567890ABCDEF"
        fake_google_key = "AIza" + "abcdefghijklmnopqrstuvwxyz123456"
        fake_github_token = "ghp_" + "abcdefghijklmnopqrstuvwxyz123456"
        fake_jwt = "eyJabcdefghijk.eyJ1234567890.abcdefghijklmnop"
        raw = "\n".join(
            [
                "diff --git a/ecs/task-definition-dev.json b/ecs/task-definition-dev.json",
                "+++ b/ecs/task-definition-dev.json",
                "@@ -1,2 +1,12 @@",
                '+"cpuArchitecture": "ARM64"',
                '+"requiresCompatibilities": ["FARGATE"]',
                '+"executionRoleArn": "arn:aws:iam::123456789012:role/example-ecs-execution"',
                '+"name": "DB_PASSWORD",',
                '+"valueFrom": "arn:aws:secretsmanager:ap-northeast-2:123456789012:secret:example/db-password"',
                "diff --git a/src/main/resources/application-develop.yml b/src/main/resources/application-develop.yml",
                "+++ b/src/main/resources/application-develop.yml",
                "@@ -1,2 +1,12 @@",
                "+username: database-admin",
                "+password: actual-password-value",
                f"+api-key: {fake_google_key}",
                f"+access-key: {fake_aws_key}",
                f"+github-token: {fake_github_token}",
                f"+jwt: {fake_jwt}",
                "+webhook: https://chat.googleapis.com/v1/spaces/example/messages?key=actual-key&token=actual-token",
                "+url: jdbc:mysql://db-user:db-password@private.cluster.amazonaws.com:3306/core?password=actual-password",
                "+host: 10.20.30.40",
                "+path: /tmp/corporate-members",
                "+private_key: -----BEGIN PRIVATE KEY-----",
                "+private-key-body-must-not-remain",
                "+-----END PRIVATE KEY-----",
            ]
        )

        sanitized = daily_report.sanitize_report_evidence(raw)

        for expected in (
            "ARM64",
            "FARGATE",
            "/tmp/corporate-members",
            "<AWS_ACCOUNT_ID>",
            "<REDACTED>",
            "<SECRET_REFERENCE>",
            "<DB_HOST>",
            "<IP_ADDRESS>",
            "<PRIVATE_KEY_BLOCK_REDACTED>",
        ):
            self.assertIn(expected, sanitized)
        for secret in (
            "123456789012",
            "actual-password-value",
            "database-admin",
            fake_google_key,
            fake_aws_key,
            fake_github_token,
            fake_jwt,
            "chat.googleapis.com",
            "db-user",
            "db-password",
            "private.cluster.amazonaws.com",
            "10.20.30.40",
            "private-key-body-must-not-remain",
        ):
            self.assertNotIn(secret, sanitized)

    def test_evidence_limits_are_applied(self) -> None:
        raw = "\n".join(
            ["diff --git a/infra/example.yml b/infra/example.yml"]
            + [f"+setting_{number}: safe-value" for number in range(1, 21)]
        )
        sanitized = daily_report.sanitize_report_evidence(
            raw,
            max_lines=8,
            per_file_lines=3,
        )
        self.assertIn("<FILE_DIFF_TRUNCATED>", sanitized)
        self.assertLessEqual(len(sanitized.splitlines()), 8)


class SecretLoadingTests(unittest.TestCase):
    @staticmethod
    def completed(stdout: str, returncode: int = 0) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            ["aws"], returncode, stdout=stdout, stderr=""
        )

    @mock.patch.object(daily_report.shutil, "which", return_value="/usr/bin/aws")
    @mock.patch.object(daily_report, "_run_text")
    def test_reads_raw_and_json_aws_secrets(
        self, run_text: mock.Mock, _which: mock.Mock
    ) -> None:
        run_text.return_value = self.completed("test-raw-key")
        self.assertEqual(
            daily_report.read_aws_secret(
                "example/raw", "GEMINI_API_KEY", "ap-northeast-2"
            ),
            "test-raw-key",
        )

        run_text.return_value = self.completed('{"GEMINI_API_KEY":"test-json-key"}')
        self.assertEqual(
            daily_report.read_aws_secret(
                "example/json", "GEMINI_API_KEY", "ap-northeast-2"
            ),
            "test-json-key",
        )

    @mock.patch.object(daily_report.shutil, "which", return_value="/usr/bin/aws")
    @mock.patch.object(daily_report, "_run_text")
    def test_rejects_missing_json_key(
        self, run_text: mock.Mock, _which: mock.Mock
    ) -> None:
        run_text.return_value = self.completed('{"OTHER_KEY":"not-used"}')
        with self.assertRaisesRegex(daily_report.ReportError, "GEMINI_API_KEY"):
            daily_report.read_aws_secret(
                "example/missing", "GEMINI_API_KEY", "ap-northeast-2"
            )

    @mock.patch.object(daily_report, "read_aws_secret")
    def test_direct_secret_overrides_do_not_call_aws(
        self, read_secret: mock.Mock
    ) -> None:
        config = daily_report.Config(
            repo_name="example",
            gemini_api_key="existing-key",
            google_chat_webhook_url="existing-webhook",
        )
        self.assertEqual(daily_report.resolve_gemini_api_key(config), "existing-key")
        self.assertEqual(
            daily_report.resolve_google_chat_webhook(config), "existing-webhook"
        )
        read_secret.assert_not_called()


class DeliveryTests(unittest.TestCase):
    def test_google_chat_payload_preserves_korean_text(self) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value.status = 200
        message = "📊 한글 인코딩 테스트 — 일일 리포트\n  └ 정상"
        with mock.patch.object(
            daily_report.urllib.request, "urlopen", return_value=response
        ) as urlopen:
            daily_report.send_google_chat("https://example.invalid/webhook", message)

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["text"], message)
        self.assertNotIn("�", payload["text"])


class ModelCallTests(unittest.TestCase):
    @staticmethod
    def api_response(payload: dict[str, object]) -> mock.MagicMock:
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode(
            "utf-8"
        )
        return response

    def test_default_model_is_gemma_4_31b(self) -> None:
        self.assertEqual(
            daily_report.Config.from_env({"REPO_NAME": "example"}).gemini_model,
            "gemma-4-31b-it",
        )

    def test_gemma_uses_forced_function_calling(self) -> None:
        analyzer = daily_report.ReportAnalyzer(
            sample_report_state("gemma-4-31b-it"), "test-key"
        )
        delivery_schema = analyzer._schemas()[0]
        expected = {
            "core": {"text": "핵심 변경", "evidence_id": "C01"},
            "changes": [
                {"text": "변경 하나", "evidence_id": "F01"},
                {"text": "변경 둘", "evidence_id": "C01"},
            ],
        }
        response = self.api_response(
            {
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {
                                    "functionCall": {
                                        "name": "submit_delivery_analysis",
                                        "args": expected,
                                    }
                                }
                            ]
                        },
                    }
                ]
            }
        )
        with (
            mock.patch.object(
                daily_report.urllib.request, "urlopen", return_value=response
            ) as urlopen,
            mock.patch.object(daily_report.sys, "stderr", new=io.StringIO()),
        ):
            actual = analyzer._call("delivery", "분석", delivery_schema, 640)

        self.assertEqual(actual, expected)
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        generation_config = payload["generationConfig"]
        self.assertEqual(
            generation_config["thinkingConfig"]["thinkingLevel"], "minimal"
        )
        self.assertNotIn("responseSchema", generation_config)
        self.assertEqual(payload["toolConfig"]["functionCallingConfig"]["mode"], "ANY")
        self.assertEqual(
            payload["tools"][0]["functionDeclarations"][0]["parameters"],
            delivery_schema,
        )

    def test_gemini_override_keeps_structured_output(self) -> None:
        analyzer = daily_report.ReportAnalyzer(
            sample_report_state("gemini-3.5-flash"), "test-key"
        )
        architecture_schema = analyzer._schemas()[1]
        expected = {"architecture": {"text": "구조 변경", "evidence_id": "F01"}}
        response = self.api_response(
            {
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {"text": json.dumps(expected, ensure_ascii=False)}
                            ]
                        },
                    }
                ]
            }
        )
        with (
            mock.patch.object(
                daily_report.urllib.request, "urlopen", return_value=response
            ) as urlopen,
            mock.patch.object(daily_report.sys, "stderr", new=io.StringIO()),
        ):
            actual = analyzer._call("architecture", "분석", architecture_schema, 384)

        self.assertEqual(actual, expected)
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        generation_config = payload["generationConfig"]
        self.assertEqual(generation_config["thinkingConfig"]["thinkingLevel"], "low")
        self.assertEqual(generation_config["responseSchema"], architecture_schema)
        self.assertNotIn("tools", payload)

    def test_gemma_full_analysis_uses_four_validated_calls(self) -> None:
        analyzer = daily_report.ReportAnalyzer(
            sample_report_state("gemma-4-31b-it"), "test-key"
        )
        delivery = {
            "core": {"text": "핵심 변경", "evidence_id": "C01"},
            "changes": [
                {"text": "변경 하나", "evidence_id": "F01"},
                {"text": "변경 둘", "evidence_id": "C01"},
            ],
        }
        architecture = {"architecture": {"text": "구조 변경", "evidence_id": "F01"}}
        quality = {"quality": {"text": "검증 대상", "evidence_id": "F01"}}
        verified = {**delivery, **architecture, **quality}

        def function_response(
            role: str, arguments: dict[str, object]
        ) -> mock.MagicMock:
            return self.api_response(
                {
                    "candidates": [
                        {
                            "finishReason": "STOP",
                            "content": {
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": f"submit_{role}_analysis",
                                            "args": arguments,
                                        }
                                    }
                                ]
                            },
                        }
                    ]
                }
            )

        responses = [
            function_response("delivery", delivery),
            function_response("architecture", architecture),
            function_response("quality", quality),
            function_response("verify", verified),
        ]
        with (
            mock.patch.object(
                daily_report.urllib.request, "urlopen", side_effect=responses
            ) as urlopen,
            mock.patch.object(daily_report.sys, "stderr", new=io.StringIO()),
        ):
            report = analyzer.run()

        self.assertEqual(urlopen.call_count, 4)
        self.assertEqual(analyzer.call_count, 4)
        self.assertIn("*🔍 오늘의 핵심*", report)
        self.assertIn("• 핵심 변경 [근거: abc1234]", report)
        self.assertIn("• 구조 변경 [근거: app.py]", report)


class GitCollectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_cwd = pathlib.Path.cwd()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.temp_dir.name)
        os.chdir(self.repo)
        self.git("init", "-q")
        self.git("config", "user.name", "Daily Report Test")
        self.git("config", "user.email", "daily-report@example.invalid")

    def tearDown(self) -> None:
        os.chdir(self.previous_cwd)
        self.temp_dir.cleanup()

    def git(self, *args: str, timestamp: str | None = None) -> None:
        env = os.environ.copy()
        if timestamp:
            env["GIT_AUTHOR_DATE"] = timestamp
            env["GIT_COMMITTER_DATE"] = timestamp
        subprocess.run(
            ["git", *args],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )

    def test_collects_yesterday_mainline_delta_from_committed_snapshot(self) -> None:
        source = self.repo / "src" / "app.py"
        source.parent.mkdir(parents=True)
        source.write_text("def before():\n    return 1\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base", timestamp="2026-07-13T12:00:00+09:00")

        source.write_text(
            "def before():\n    return 2\n\ndef added():\n    return 3\n",
            encoding="utf-8",
        )
        test_file = self.repo / "src" / "tests" / "test_app.py"
        test_file.parent.mkdir(parents=True)
        test_file.write_text("def test_added():\n    assert True\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "feature", timestamp="2026-07-14T10:00:00+09:00")

        config = daily_report.Config(
            repo_name="example",
            language="python",
            src_path="src",
            file_ext=".py",
            dry_run=True,
            skip_gemini_analysis=True,
        )
        state = daily_report.collect_report_state(
            config,
            now=datetime(2026, 7, 15, 9, 0, tzinfo=daily_report.KST),
        )

        self.assertEqual(state.window.period_date, "2026-07-14")
        self.assertEqual(state.commit_count, 1)
        self.assertEqual(state.merge_count, 0)
        self.assertEqual(state.changed_count, 2)
        self.assertEqual(state.new_count, 1)
        self.assertEqual(state.categories["product"], 1)
        self.assertEqual(state.categories["test"], 1)
        self.assertEqual(state.total_source_files, 2)
        self.assertEqual(state.total_loc, 7)
        self.assertIn("테스트 파일 1개", state.extras)
        self.assertIn("F01", state.evidence)


if __name__ == "__main__":
    unittest.main()
