#!/usr/bin/env python3
"""
generate_tests.py — AI Test Generator using Gemini
KustodyFi/.github shared script

Reads thread JSON (from read_chat_thread.py), reads codebase,
and uses Gemini to generate test files.

Usage:
    python3 generate_tests.py \
        --threads threads.json \
        --src-path src/main/kotlin \
        --output-dir tests/generated \
        --repo-name kustodyfi-dev-core
"""

import os
import sys
import json
import argparse
import re
import subprocess
from pathlib import Path


# ─── Gemini API ───────────────────────────────────────────────────────────────

def call_gemini(prompt: str, api_key: str) -> str:
    """Call Gemini 1.5 Flash API and return text response."""
    import urllib.request

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 4000,
        }
    }

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"models/gemini-1.5-flash:generateContent?key={api_key}"
    )
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"ERROR: Gemini API call failed: {e}")
        sys.exit(1)


# ─── Codebase Reader ──────────────────────────────────────────────────────────

def detect_language(src_path: str) -> dict:
    """Auto-detect language and test framework from codebase."""
    p = Path(src_path)

    # Kotlin / Spring Boot
    if list(p.rglob("*.kt")):
        build_gradle = Path("build.gradle.kts")
        framework = "junit5"
        if build_gradle.exists():
            content = build_gradle.read_text()
            if "testng" in content.lower():
                framework = "testng"
        return {
            "language": "kotlin",
            "extension": ".kt",
            "framework": framework,
            "test_import": "import org.junit.jupiter.api.*\nimport org.mockito.kotlin.*",
            "test_annotation": "@Test",
            "test_class_suffix": "Test",
        }

    # TypeScript / React
    if list(p.rglob("*.tsx")) or list(p.rglob("*.ts")):
        pkg = Path("package.json")
        framework = "jest"
        if pkg.exists():
            content = pkg.read_text()
            if "vitest" in content:
                framework = "vitest"
        return {
            "language": "typescript",
            "extension": ".test.ts",
            "framework": framework,
            "test_import": "import { describe, it, expect, vi } from 'vitest'" if framework == "vitest"
                          else "import { describe, it, expect, jest } from '@jest/globals'",
            "test_annotation": "it(",
            "test_class_suffix": ".test",
        }

    # Python
    if list(p.rglob("*.py")):
        return {
            "language": "python",
            "extension": "_test.py",
            "framework": "pytest",
            "test_import": "import pytest",
            "test_annotation": "def test_",
            "test_class_suffix": "_test",
        }

    # Default to Kotlin
    return {
        "language": "kotlin",
        "extension": ".kt",
        "framework": "junit5",
        "test_import": "import org.junit.jupiter.api.*\nimport org.mockito.kotlin.*",
        "test_annotation": "@Test",
        "test_class_suffix": "Test",
    }


def read_codebase_summary(src_path: str, lang_info: dict, max_files: int = 30) -> str:
    """Read and summarize source files for AI context."""
    ext = lang_info["extension"].replace(".test", "").replace("_test", "")
    files = list(Path(src_path).rglob(f"*{ext}"))

    # Prioritize Controller, Service, Entity files
    priority = ["Controller", "Service", "Entity", "Repository", "UseCase"]
    files_sorted = sorted(files, key=lambda f: (
        0 if any(p in f.name for p in priority) else 1,
        f.name
    ))[:max_files]

    summaries = []
    for f in files_sorted:
        try:
            content = f.read_text(encoding="utf-8")
            # Extract class/function signatures only (not full body)
            if lang_info["language"] == "kotlin":
                lines = [l for l in content.split("\n")
                         if re.match(r"^(class|data class|fun |    fun |object|enum class|interface)", l.strip())]
            elif lang_info["language"] == "typescript":
                lines = [l for l in content.split("\n")
                         if re.match(r"^(export|class|function|const|interface|type)", l.strip())]
            else:
                lines = [l for l in content.split("\n")
                         if re.match(r"^(class|def |async def )", l.strip())]

            if lines:
                summaries.append(f"// File: {f}\n" + "\n".join(lines[:20]))
        except Exception:
            continue

    return "\n\n".join(summaries)


def read_project_guidelines() -> str:
    """Read project docs/ folder for guidelines."""
    docs_dir = Path("docs")
    if not docs_dir.exists():
        return ""

    content_parts = []
    for md_file in sorted(docs_dir.rglob("*.md"))[:5]:
        try:
            text = md_file.read_text(encoding="utf-8")[:2000]
            content_parts.append(f"## {md_file.name}\n{text}")
        except Exception:
            continue

    return "\n\n".join(content_parts)


def read_existing_tests(output_dir: str) -> str:
    """Read existing generated tests for style reference."""
    test_dir = Path(output_dir)
    if not test_dir.exists():
        return "(No existing generated tests yet)"

    tests = list(test_dir.rglob("*"))[:5]
    if not tests:
        return "(No existing generated tests yet)"

    parts = []
    for t in tests:
        if t.is_file():
            try:
                parts.append(f"// {t}\n{t.read_text()[:1000]}")
            except Exception:
                continue
    return "\n\n".join(parts)


# ─── Thread Parsing ───────────────────────────────────────────────────────────

def extract_feat_id(title: str) -> str:
    """Extract [FEAT-023] → feat_023"""
    match = re.search(r"\[(FEAT|BUG|CHORE)-(\d+)\]", title, re.IGNORECASE)
    if match:
        return f"{match.group(1).lower()}_{match.group(2)}"
    return re.sub(r"[^a-z0-9_]", "_", title.lower())[:30]


def extract_domain(title: str) -> str:
    """Try to extract domain from thread title for directory grouping."""
    # e.g. [FEAT-023] blotter-4eyes → blotter
    match = re.search(r"\[.*?\]\s+([a-z]+)", title.lower())
    if match:
        return match.group(1)
    return "general"


# ─── Test Generation ──────────────────────────────────────────────────────────

def generate_test_for_thread(
    thread: dict,
    codebase_summary: str,
    guidelines: str,
    existing_tests: str,
    lang_info: dict,
    repo_name: str,
    api_key: str,
) -> tuple[str, str]:
    """
    Generate test file content for a thread.
    Returns (file_path, file_content).
    """
    feat_id = extract_feat_id(thread["title_message"])
    domain = extract_domain(thread["title_message"])
    language = lang_info["language"]
    framework = lang_info["framework"]

    # Determine output path
    if language == "kotlin":
        filename = f"{feat_id.replace('_', '').title()}Test.kt"
        file_path = f"{domain}/{filename}"
    elif language == "typescript":
        filename = f"{feat_id}.test.ts"
        file_path = f"{domain}/{filename}"
    else:
        filename = f"test_{feat_id}.py"
        file_path = f"{domain}/{filename}"

    prompt = f"""You are a senior QA engineer for {repo_name}, an FX trading platform.

Your task: Generate a comprehensive test file based on the Google Chat thread below.

## Project Guidelines
{guidelines}

## Google Chat Thread (this is the specification)
{thread['formatted']}

## Current Codebase Structure
{codebase_summary}

## Existing Test Style (follow this pattern)
{existing_tests}

## Requirements
- Language: {language}
- Test framework: {framework}
- Output file: tests/generated/{file_path}
- Test class/module name based on: {thread['title_message']}

## Instructions
1. Generate ONLY the test file content (no explanations, no markdown)
2. Include a header comment with:
   - AUTO-GENERATED warning
   - Source thread title
   - Last generated timestamp
   - Warning that modifications require PM approval
3. Generate tests for EVERY scenario explicitly or implicitly mentioned in the thread
4. Each test method must have a comment referencing the specific message it covers
5. Include edge cases implied by the business rules
6. Follow the exact coding style from the existing tests
7. Make tests runnable (proper imports, class structure, etc.)

Output ONLY the test file content:"""

    print(f"  Generating tests for: {thread['title_message'][:50]}")
    content = call_gemini(prompt, api_key)

    # Strip markdown code blocks if Gemini adds them
    content = re.sub(r"^```\w*\n", "", content)
    content = re.sub(r"\n```$", "", content)

    return file_path, content


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Generate tests from Chat threads")
    parser.add_argument("--threads", required=True, help="threads.json from read_chat_thread.py")
    parser.add_argument("--src-path", default="src", help="Source directory")
    parser.add_argument("--output-dir", default="tests/generated", help="Test output directory")
    parser.add_argument("--repo-name", default="", help="Repository display name")
    parser.add_argument("--dry-run", action="store_true", help="Print generated tests without writing")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        print("ERROR: GEMINI_API_KEY env var not set")
        sys.exit(1)

    # Load threads
    with open(args.threads, encoding="utf-8") as f:
        threads = json.load(f)

    if not threads:
        print("No threads to process. Exiting.")
        sys.exit(0)

    print(f"Processing {len(threads)} threads...")

    # Detect language
    lang_info = detect_language(args.src_path)
    print(f"Detected: {lang_info['language']} / {lang_info['framework']}")

    # Read context
    codebase_summary = read_codebase_summary(args.src_path, lang_info)
    guidelines = read_project_guidelines()
    existing_tests = read_existing_tests(args.output_dir)

    repo_name = args.repo_name or Path(".").resolve().name
    output_dir = Path(args.output_dir)
    generated = []

    for thread in threads:
        try:
            file_path, content = generate_test_for_thread(
                thread, codebase_summary, guidelines,
                existing_tests, lang_info, repo_name, api_key
            )
            full_path = output_dir / file_path

            if args.dry_run:
                print(f"\n{'='*60}")
                print(f"FILE: tests/generated/{file_path}")
                print('='*60)
                print(content[:500] + "...")
            else:
                full_path.parent.mkdir(parents=True, exist_ok=True)
                full_path.write_text(content, encoding="utf-8")
                print(f"  Written: tests/generated/{file_path}")
                generated.append(str(full_path))

        except Exception as e:
            print(f"  ERROR processing '{thread['title_message'][:40]}': {e}")
            continue

    if not args.dry_run and generated:
        # Write index
        index_path = output_dir / "README.md"
        index_lines = [
            "# AI Generated Tests",
            "",
            "> ⚠️ These files are AUTO-GENERATED. Modifications require PM approval (CODEOWNERS).",
            "",
            "| Test File | Source Thread |",
            "|---|---|",
        ]
        for t, g in zip(threads, generated):
            fname = Path(g).name
            title = t["title_message"][:60]
            index_lines.append(f"| `{fname}` | {title} |")

        index_path.write_text("\n".join(index_lines), encoding="utf-8")
        print(f"\nGenerated {len(generated)} test files in {args.output_dir}/")
        print(f"Index written: {index_path}")


if __name__ == "__main__":
    main()
