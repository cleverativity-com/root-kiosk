#!/usr/bin/env python3
"""Raise the Pi image number in the kiosk release ledger.

The status bar label is v1.<Pi images>.<kiosk UI merges>. Each image build
adds one Pi image id before the UI is built, so the bar and the GitHub
release use the next number without a hand edit. Existing v1.x.y release
tags are the record of images already published.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RELEASE_TAG = re.compile(r"^v1\.\d+\.\d+$")


def next_os_image_count(tags: list[str], already_recorded: int) -> int:
    """Return how many Pi image ids the ledger should hold after this build."""
    published = sum(1 for tag in tags if RELEASE_TAG.fullmatch(tag.strip()))
    return max(already_recorded, published) + 1


def apply_os_image_count(ledger: dict, count: int) -> dict:
    """Return a ledger whose osImages list has ``count`` entries."""
    if count < 1:
        raise ValueError("os image count must be at least 1")
    existing = [
        item
        for item in ledger.get("osImages", [])
        if isinstance(item, str) and item
    ]
    images = list(existing)
    while len(images) < count:
        images.append(f"root-kiosk-{len(images) + 1}")
    updated = dict(ledger)
    updated["osImages"] = images
    return updated


def bump_ledger(path: Path, tags: list[str]) -> int:
    ledger = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(ledger, dict):
        raise SystemExit("kiosk release ledger is not an object")
    already = ledger.get("osImages", [])
    recorded = len(already) if isinstance(already, list) else 0
    count = next_os_image_count(tags, recorded)
    updated = apply_os_image_count(ledger, count)
    path.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
    return count


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print(
            "usage: bump_kiosk_release.py <kiosk-releases.json> <tags-file>",
            file=sys.stderr,
        )
        return 2
    ledger_path = Path(args[0])
    tags = Path(args[1]).read_text(encoding="utf-8").splitlines()
    count = bump_ledger(ledger_path, tags)
    print(f"os_images={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
