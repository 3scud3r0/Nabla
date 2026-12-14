"""Test public Git object hashing and the reviewed source export."""

import json
import runpy
import subprocess
from hashlib import sha256
from pathlib import Path

import pytest


def test_approved_export(tmp_path):
    tool = Path(__file__).resolve().parents[1] / "tools/genesis_inventory.py"
    export = runpy.run_path(str(tool))["bundle"]

    def git(*args):
        return subprocess.check_output(["git", "-C", tmp_path, *args]).decode().strip()

    git("init", "-q")
    git("config", "core.autocrlf", "false")
    good = tool.read_bytes()
    key = b"-----BEGIN PRIVATE KEY" + b"-" * 5
    (tmp_path / "index.py").write_bytes(good)
    (tmp_path / "restricted.txt").write_bytes(key)
    git("add", "index.py", "restricted.txt")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-qm",
        "fixture",
    )
    rev = git("rev-parse", "HEAD")
    target = tmp_path / "bundle"
    for path, body in [
        ("restricted.txt", key),
        ("index.py", b"changed"),
        ("absent", b""),
    ]:
        with pytest.raises(ValueError):
            export(tmp_path, rev, {path: sha256(body).hexdigest()}, target)
        assert not target.exists()
    approved = {"index.py": sha256(good).hexdigest()}
    export(tmp_path, rev, approved, target)
    data = target.read_bytes()
    meta, extracted = data.split(b'\n## "index.py"\n', 1)
    assert json.loads(meta)["revision"] == rev
    assert extracted == good
    with pytest.raises(FileExistsError):
        export(tmp_path, rev, approved, target)
