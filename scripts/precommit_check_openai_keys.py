#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Pre-commit check that blocks committing likely OpenAI API keys."""

from __future__ import annotations

import re
import sys
from pathlib import Path

# OpenAI key prefixes seen in practice:
# - sk-proj-...
# - sk-live-...
# - sk-...
# Keep patterns strict enough to avoid obvious false positives.
KEY_PATTERNS = [
    re.compile(r"\bsk-proj-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bsk-live-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"),
]


def is_binary(path: Path) -> bool:
    try:
        chunk = path.read_bytes()[:4096]
    except OSError:
        return False
    return b"\x00" in chunk


def find_matches(path: Path) -> list[tuple[int, str]]:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []

    matches: list[tuple[int, str]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for pattern in KEY_PATTERNS:
            for match in pattern.finditer(line):
                matches.append((lineno, match.group(0)))
    return matches


def main(argv: list[str]) -> int:
    failed = False
    for raw_path in argv[1:]:
        path = Path(raw_path)
        if not path.exists() or path.is_dir() or is_binary(path):
            continue

        matches = find_matches(path)
        if not matches:
            continue

        failed = True
        print(f"[openai-key-check] Potential OpenAI key found in {path}:")
        for lineno, token in matches:
            redacted = token[:8] + "..." + token[-4:]
            print(f"  line {lineno}: {redacted}")

    if failed:
        print(
            "\nCommit blocked: remove the key, rotate it if exposed, and use env vars or local .env (ignored by git)."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
