#!/usr/bin/env python3
"""
report_ci_results.py — Post CI test results back to Google Chat thread
KustodyFi/.github shared script

Reads JUnit XML results (or pytest JSON) and posts a summary
to the originating Google Chat thread.

Usage:
    python3 report_ci_results.py \
        --results-dir build/test-results \
        --threads threads.json \
        --space-id SPACE_ID
"""

import os
import sys
import json
import base64
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone, timedelta


KST = timezone(timedelta(hours=9))


def get_chat_service():
    """Build Google Chat API service."""
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError:
        print("ERROR: google-api-python-client not installed.")
        sys.exit(1)

    sa_json_b64 = os.environ.get("GOOGLE_CHAT_SERVICE_ACCOUNT_JSON", "")
    if not sa_json_b64:
        print("ERROR: GOOGLE_CHAT_SERVICE_ACCOUNT_JSON not set")
        sys.exit(1)

    sa_json = base64.b64decode(sa_json_b64).decode("utf-8")
    sa_info = json.loads(sa_json)

    scopes = ["https://www.googleapis.com/auth/chat"]
    credentials = service_account.Credentials.from_service_account_info(
        sa_info, scopes=scopes
    )
    return build("chat", "v1", credentials=credentials, cache_discovery=False)


# ─── Result Parsing ───────────────────────────────────────────────────────────

def parse_junit_xml(results_dir: str) -> list[dict]:
    """Parse JUnit XML test results (Kotlin/Java)."""
    results = []
    for xml_file in Path(results_dir).rglob("TEST-*.xml"):
        try:
            tree = ET.parse(xml_file)
            root = tree.getroot()
            suite_name = root.attrib.get("name", xml_file.stem)
            tests = int(root.attrib.get("tests", 0))
            failures = int(root.attrib.get("failures", 0))
            errors = int(root.attrib.get("errors", 0))
            skipped = int(root.attrib.get("skipped", 0))
            passed = tests - failures - errors - skipped

            test_cases = []
            for tc in root.findall("testcase"):
                failure = tc.find("failure")
                error = tc.find("error")
                status = "✅" if (failure is None and error is None) else "❌"
                detail = ""
                if failure is not None:
                    detail = failure.attrib.get("message", "")[:120]
                elif error is not None:
                    detail = error.attrib.get("message", "")[:120]
                test_cases.append({
                    "name": tc.attrib.get("name", ""),
                    "status": status,
                    "detail": detail,
                })

            results.append({
                "suite": suite_name,
                "total": tests,
                "passed": passed,
                "failed": failures + errors,
                "skipped": skipped,
                "cases": test_cases,
            })
        except Exception as e:
            print(f"  Warning: Could not parse {xml_file}: {e}")

    return results


def parse_pytest_json(results_file: str) -> list[dict]:
    """Parse pytest JSON report."""
    try:
        with open(results_file) as f:
            data = json.load(f)
    except Exception as e:
        print(f"ERROR: Could not parse pytest results: {e}")
        return []

    suite = data.get("summary", {})
    passed = suite.get("passed", 0)
    failed = suite.get("failed", 0)
    total = suite.get("total", 0)

    cases = []
    for test in data.get("tests", []):
        outcome = test.get("outcome", "")
        status = "✅" if outcome == "passed" else "❌" if outcome == "failed" else "⏭️"
        detail = ""
        if outcome == "failed":
            detail = test.get("call", {}).get("longrepr", "")[:120]
        cases.append({
            "name": test.get("nodeid", "").split("::")[-1],
            "status": status,
            "detail": detail,
        })

    return [{
        "suite": "pytest",
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": suite.get("skipped", 0),
        "cases": cases,
    }]


# ─── Message Formatting ───────────────────────────────────────────────────────

def format_result_message(
    suite: dict,
    thread_title: str,
    repo_name: str,
    run_url: str,
) -> str:
    """Format CI results as a Google Chat message."""
    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    total = suite["total"]
    passed = suite["passed"]
    failed = suite["failed"]

    overall = "✅" if failed == 0 else "❌"
    header = f"*{overall} AI Test Results — {thread_title}*\n{now_kst}\n"

    suite_line = f"*{suite['suite']}* — {passed}/{total} passed"
    if suite["skipped"] > 0:
        suite_line += f" ({suite['skipped']} skipped)"

    cases_lines = []
    for case in suite["cases"][:10]:  # max 10 cases shown
        name = case["name"][:60]
        line = f"  {case['status']} {name}"
        if case["detail"]:
            line += f"\n       ↳ {case['detail']}"
        cases_lines.append(line)

    if len(suite["cases"]) > 10:
        cases_lines.append(f"  ... and {len(suite['cases']) - 10} more")

    footer = f"\n_View full run: {run_url}_" if run_url else ""

    return "\n".join([header, suite_line] + cases_lines) + footer


# ─── Chat Posting ─────────────────────────────────────────────────────────────

def post_to_thread(service, space_id: str, thread_name: str, text: str):
    """Post a message to a specific Chat thread."""
    body = {
        "text": text,
        "thread": {"name": thread_name},
        "messageReplyOption": "REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD",
    }
    service.spaces().messages().create(
        parent=f"spaces/{space_id}",
        body=body
    ).execute()


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Post CI results to Google Chat")
    parser.add_argument("--results-dir", default="build/test-results/test",
                        help="JUnit XML results directory")
    parser.add_argument("--pytest-json", default="",
                        help="pytest JSON report file (alternative to JUnit XML)")
    parser.add_argument("--threads", required=True,
                        help="threads.json from read_chat_thread.py")
    parser.add_argument("--space-id", required=True,
                        help="Google Chat space ID")
    parser.add_argument("--repo-name", default="",
                        help="Repository name for display")
    parser.add_argument("--run-url", default="",
                        help="GitHub Actions run URL")
    args = parser.parse_args()

    # Load threads (to know which thread to reply to)
    with open(args.threads, encoding="utf-8") as f:
        threads = json.load(f)

    # Parse test results
    if args.pytest_json and Path(args.pytest_json).exists():
        suites = parse_pytest_json(args.pytest_json)
    else:
        suites = parse_junit_xml(args.results_dir)

    if not suites:
        print("No test results found. Skipping Chat notification.")
        return

    print(f"Connecting to Google Chat API...")
    service = get_chat_service()
    repo_name = args.repo_name or Path(".").resolve().name

    for suite in suites:
        suite_name = suite["suite"]
        # Match suite to thread by name pattern
        matched_thread = None
        for thread in threads:
            title = thread["title_message"]
            # e.g. BlotterApprovalTest ↔ [FEAT-023] blotter
            if any(word in suite_name.lower() for word in title.lower().split()):
                matched_thread = thread
                break

        thread_title = matched_thread["title_message"] if matched_thread else suite_name
        thread_name = matched_thread["thread_name"] if matched_thread else None

        msg = format_result_message(suite, thread_title, repo_name, args.run_url)
        print(f"\n--- Posting to Chat ---")
        print(msg)

        if thread_name:
            post_to_thread(service, args.space_id, thread_name, msg)
            print(f"Posted to thread: {thread_title[:50]}")
        else:
            print("No matching thread found — message not posted")


if __name__ == "__main__":
    main()
