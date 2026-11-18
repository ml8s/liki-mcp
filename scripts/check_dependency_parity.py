#!/usr/bin/env python3
"""Static dependency parity checks migrated from liki-mingli."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
LOCK = ROOT / "requirements.lock"
DOCKERFILE = ROOT / "Dockerfile"

PIN = re.compile(r"^(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)==(?P<version>[^\s;\\]+)")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def pins(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        match = PIN.match(line.strip())
        if match:
            values[normalize(match.group("name"))] = match.group("version")
    return values


def main() -> int:
    direct = pins(REQUIREMENTS.read_text(encoding="utf-8"))
    locked = pins(LOCK.read_text(encoding="utf-8"))
    mismatched = {
        name: (version, locked.get(name))
        for name, version in direct.items()
        if locked.get(name) != version
    }
    if mismatched:
        print("runtime requirements are not pinned identically in requirements.lock:", file=sys.stderr)
        print(mismatched, file=sys.stderr)
        return 1
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    if "python:3.12-" not in dockerfile:
        print("Dockerfile must compile the lock for Python 3.12", file=sys.stderr)
        return 1
    print("✓ dependency parity")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
