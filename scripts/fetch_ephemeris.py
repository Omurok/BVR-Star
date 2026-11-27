#!/usr/bin/env python3
"""Download the two pinned Swiss Ephemeris files used by BVR-Star."""

from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Callable

# Immutable upstream commit (aloistr/swisseph) whose blobs match the pinned SHA-256 values.
# Never point at a mutable ref such as `master`: upstream rewrote sepl_18.se1 on
# 2026-11-21 (bab4682a "compressed ephemeris update"), which broke the old pin.
UPSTREAM_COMMIT = "cae9ecd4b201544d85e411aced17660932514d43"
BASE_URL = f"https://raw.githubusercontent.com/aloistr/swisseph/{UPSTREAM_COMMIT}/ephe"
ATTEMPTS = 3

FILES = {
    "sepl_18.se1": (
        f"{BASE_URL}/sepl_18.se1",
        "ca1393ceab3a44fbc895887cf789c68819ae6a1cbc9b22225872dbe4ccd99a66",
    ),
    "semo_18.se1": (
        f"{BASE_URL}/semo_18.se1",
        "1ca07bd67c24374d77226180c20a4f9996cba013697894810518e7eb582ca4f7",
    ),
}


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def _download(url: str, temporary: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "BVR-Star/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as out:
        while block := response.read(1024 * 1024):
            out.write(block)


def fetch(
    target_dir: Path,
    files: dict[str, tuple[str, str]] | None = None,
    downloader: Callable[[str, Path], None] = _download,
    attempts: int = ATTEMPTS,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Download pinned files; a file is only published after its SHA-256 matches.

    Hash mismatches fail closed immediately (retrying cannot fix them); transient
    network errors are retried. Verified files already present are left untouched.
    """
    files = FILES if files is None else files
    target_dir.mkdir(parents=True, exist_ok=True)
    for filename, (url, expected) in files.items():
        target = target_dir / filename
        if target.is_file() and digest(target) == expected:
            continue
        for attempt in range(1, attempts + 1):
            descriptor, temporary_name = tempfile.mkstemp(prefix=f".{filename}.", dir=target_dir)
            os.close(descriptor)
            temporary = Path(temporary_name)
            try:
                try:
                    downloader(url, temporary)
                except OSError as error:  # URLError/timeouts are OSError subclasses
                    if attempt == attempts:
                        raise RuntimeError(f"download failed for {filename}: {error}") from error
                    sleep(2**attempt)
                    continue
                actual = digest(temporary)
                if actual != expected:
                    raise RuntimeError(
                        f"SHA-256 mismatch for {filename}: expected {expected}, got {actual}"
                    )
                temporary.replace(target)
                break
            finally:
                temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", nargs="?", type=Path)
    parser.add_argument("--output", dest="output", type=Path)
    arguments = parser.parse_args()
    destination = arguments.output or arguments.destination or Path("ephe")
    fetch(destination)
