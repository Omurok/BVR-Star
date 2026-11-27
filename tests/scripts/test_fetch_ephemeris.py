import hashlib
import importlib.util
import urllib.error
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "fetch_ephemeris", Path(__file__).parents[2] / "scripts" / "fetch_ephemeris.py"
)
fe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fe)

DATA = b"synthetic ephemeris payload"
SHA = hashlib.sha256(DATA).hexdigest()
FILES = {"x.se1": ("https://example.invalid/x.se1", SHA)}


def writer(payload):
    calls = []

    def download(url, path):
        calls.append(url)
        path.write_bytes(payload)

    download.calls = calls
    return download


def leftovers(directory):
    return [p.name for p in directory.iterdir() if p.name != "x.se1"]


def test_pins_are_immutable_commit_urls():
    assert len(fe.UPSTREAM_COMMIT) == 40
    for url, sha in fe.FILES.values():
        assert fe.UPSTREAM_COMMIT in url and "/master/" not in url
        assert len(sha) == 64


def test_success_writes_file_atomically(tmp_path):
    fe.fetch(tmp_path, FILES, writer(DATA))
    assert (tmp_path / "x.se1").read_bytes() == DATA
    assert leftovers(tmp_path) == []


def test_hash_mismatch_fails_closed_without_retry_or_file(tmp_path):
    download = writer(b"tampered")
    with pytest.raises(RuntimeError, match="SHA-256 mismatch"):
        fe.fetch(tmp_path, FILES, download, sleep=lambda _: None)
    assert len(download.calls) == 1
    assert not (tmp_path / "x.se1").exists()
    assert leftovers(tmp_path) == []


def test_mismatch_does_not_replace_existing_bad_file_with_unverified(tmp_path):
    (tmp_path / "x.se1").write_bytes(b"stale")
    with pytest.raises(RuntimeError, match="SHA-256 mismatch"):
        fe.fetch(tmp_path, FILES, writer(b"tampered"))
    assert (tmp_path / "x.se1").read_bytes() == b"stale"


def test_verified_cache_skips_download(tmp_path):
    (tmp_path / "x.se1").write_bytes(DATA)
    download = writer(b"unused")
    fe.fetch(tmp_path, FILES, download)
    assert download.calls == []


def test_transient_error_is_retried_then_succeeds(tmp_path):
    state = {"n": 0}

    def flaky(url, path):
        state["n"] += 1
        if state["n"] < 3:
            raise urllib.error.URLError("boom")
        path.write_bytes(DATA)

    sleeps = []
    fe.fetch(tmp_path, FILES, flaky, attempts=3, sleep=sleeps.append)
    assert state["n"] == 3 and len(sleeps) == 2
    assert (tmp_path / "x.se1").read_bytes() == DATA
    assert leftovers(tmp_path) == []


def test_partial_write_then_error_leaves_no_file(tmp_path):
    def broken(url, path):
        path.write_bytes(DATA[:5])
        raise TimeoutError("cut off")

    with pytest.raises(RuntimeError, match="download failed"):
        fe.fetch(tmp_path, FILES, broken, attempts=2, sleep=lambda _: None)
    assert list(tmp_path.iterdir()) == []
