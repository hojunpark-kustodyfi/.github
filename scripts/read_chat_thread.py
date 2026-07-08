#!/usr/bin/env python3
"""
read_chat_thread.py — Google Chat API Thread Reader
KustodyFi/.github shared script

Reads all threads matching a naming convention from a Google Chat space.
Requires: GOOGLE_CHAT_SERVICE_ACCOUNT_JSON env var (base64-encoded JSON)

Usage:
    python3 read_chat_thread.py --space-id SPACE_ID --output threads.json
"""

import os
import sys
import json
import base64
import argparse
import re
from datetime import datetime, timezone, timedelta


def get_chat_service():
    """Build Google Chat API service from service account credentials."""
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError:
        print("ERROR: google-api-python-client not installed.")
        print("       Add to requirements: google-api-python-client google-auth")
        sys.exit(1)

    sa_json_b64 = os.environ.get("GOOGLE_CHAT_SERVICE_ACCOUNT_JSON", "")
    if not sa_json_b64:
        print("ERROR: GOOGLE_CHAT_SERVICE_ACCOUNT_JSON env var not set")
        sys.exit(1)

    try:
        sa_json = base64.b64decode(sa_json_b64).decode("utf-8")
        sa_info = json.loads(sa_json)
    except Exception as e:
        print(f"ERROR: Failed to decode service account JSON: {e}")
        sys.exit(1)

    scopes = ["https://www.googleapis.com/auth/chat.readonly"]
    credentials = service_account.Credentials.from_service_account_info(
        sa_info, scopes=scopes
    )
    return build("chat", "v1", credentials=credentials, cache_discovery=False)


def list_spaces(service):
    """List all spaces the service account has access to."""
    result = []
    page_token = None
    while True:
        resp = service.spaces().list(pageToken=page_token).execute()
        result.extend(resp.get("spaces", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return result


def list_threads(service, space_id: str, watch_prefixes: list[str]) -> list[dict]:
    """
    List threads in a space whose display name matches any watch_prefix.
    Google Chat API doesn't expose thread names directly via list;
    we use message search to find threads by their first message content.
    """
    matched = []
    page_token = None

    while True:
        resp = service.spaces().messages().list(
            parent=f"spaces/{space_id}",
            pageSize=100,
            pageToken=page_token,
            # Only fetch thread-starter messages (no parent)
            filter='NOT has_parent:true'
        ).execute()

        messages = resp.get("messages", [])
        for msg in messages:
            text = msg.get("text", "")
            for prefix in watch_prefixes:
                if text.strip().startswith(prefix):
                    thread_name = msg.get("thread", {}).get("name", "")
                    matched.append({
                        "thread_name": thread_name,
                        "thread_key": msg.get("threadKey", ""),
                        "title_message": text.strip(),
                        "first_message_time": msg.get("createTime", ""),
                    })
                    break

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return matched


def read_thread_messages(service, space_id: str, thread_name: str) -> list[dict]:
    """Read all messages in a specific thread."""
    messages = []
    page_token = None

    while True:
        resp = service.spaces().messages().list(
            parent=f"spaces/{space_id}",
            pageSize=100,
            pageToken=page_token,
            filter=f'thread.name="{thread_name}"'
        ).execute()

        for msg in resp.get("messages", []):
            sender = msg.get("sender", {}).get("displayName", "Unknown")
            text = msg.get("text", "")
            timestamp = msg.get("createTime", "")
            if text:
                messages.append({
                    "sender": sender,
                    "text": text,
                    "timestamp": timestamp,
                })

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return messages


def format_thread_for_ai(thread_info: dict, messages: list[dict]) -> str:
    """Format thread as a readable string for AI consumption."""
    title = thread_info["title_message"]
    lines = [f"Thread: {title}", "=" * 60]
    for msg in messages:
        ts = msg["timestamp"][:16].replace("T", " ")
        lines.append(f"[{ts}] {msg['sender']}: {msg['text']}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Read Google Chat threads")
    parser.add_argument("--space-id", required=True, help="Google Chat space ID")
    parser.add_argument("--watch-prefixes", default="[FEAT-,[BUG-",
                        help="Comma-separated thread name prefixes to watch")
    parser.add_argument("--output", default="threads.json",
                        help="Output JSON file path")
    args = parser.parse_args()

    prefixes = [p.strip() for p in args.watch_prefixes.split(",")]

    print(f"Connecting to Google Chat API...")
    service = get_chat_service()

    print(f"Reading threads from space: {args.space_id}")
    print(f"Watching prefixes: {prefixes}")

    threads = list_threads(service, args.space_id, prefixes)
    print(f"Found {len(threads)} matching threads")

    result = []
    for thread_info in threads:
        thread_name = thread_info["thread_name"]
        print(f"  Reading: {thread_info['title_message'][:60]}")
        messages = read_thread_messages(service, args.space_id, thread_name)
        thread_info["messages"] = messages
        thread_info["formatted"] = format_thread_for_ai(thread_info, messages)
        thread_info["message_count"] = len(messages)
        result.append(thread_info)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(result)} threads to {args.output}")
    for t in result:
        print(f"  - {t['title_message'][:60]} ({t['message_count']} messages)")


if __name__ == "__main__":
    main()
