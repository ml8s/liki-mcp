#!/usr/bin/env python3
"""Static dependency parity checks migrated from liki-mingli."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
LOCK = ROOT / "requirements.lock"
DEV_REQUIREMENTS = ROOT / "requirements-dev.txt"
DEV_LOCK = ROOT / "requirements-dev.lock"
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


def check_duplicates(path: Path, source: str) -> bool:
    counts: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith(("#", "-")):
            continue
        name = normalize(re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*", text).group(0))
        counts[name] = counts.get(name, 0) + 1
    duplicated = {name: count for name, count in counts.items() if count > 1}
    if duplicated:
        print(f"{source} contains duplicate requirements:", file=sys.stderr)
        print(duplicated, file=sys.stderr)
        return False
    return True


def check_parity(direct_path: Path, locked_path: Path, source: str, lock_source: str) -> bool:
    direct = pins(direct_path.read_text(encoding="utf-8"))
    locked = pins(locked_path.read_text(encoding="utf-8"))
    mismatched = {
        name: (version, locked.get(name))
        for name, version in direct.items()
        if locked.get(name) != version
    }
    if mismatched:
        print(f"{source} requirements are not pinned identically in {lock_source}:", file=sys.stderr)
        print(mismatched, file=sys.stderr)
        return False
    return True


def main() -> int:
    valid = check_duplicates(REQUIREMENTS, "requirements.txt")
    valid &= check_parity(REQUIREMENTS, LOCK, "runtime", "requirements.lock")
    valid &= check_duplicates(DEV_REQUIREMENTS, "requirements-dev.txt")
    valid &= check_parity(DEV_REQUIREMENTS, DEV_LOCK, "development", "requirements-dev.lock")
    if not valid:
        return 1
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    if "python:3.12-" not in dockerfile:
        print("Dockerfile must compile the lock for Python 3.12", file=sys.stderr)
        return 1
    print("✓ dependency parity")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
