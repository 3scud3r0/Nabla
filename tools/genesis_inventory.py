"""Index pinned public Git objects without importing or checking out upstream code."""

import argparse
import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def tree(repo, revision):
    for row in git(repo, "ls-tree", "-rlz", revision).split(b"\0"):
        if not row:
            continue
        meta, path = row.split(b"\t", 1)
        mode, kind, oid, size = meta.decode().split()
        yield {
            "path": path.decode(),
            "mode": mode,
            "git": oid,
            "bytes": int(size) if kind == "blob" else None,
        }


def blobs(repo, entries):
    """Batch by object ID. Never pass a filename to the git revision parser."""
    with subprocess.Popen(
        ["git", "-C", repo, "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:
        try:
            for entry in entries:
                if entry["bytes"] is None:
                    continue
                proc.stdin.write(entry["git"].encode() + b"\n")
                proc.stdin.flush()
                header = proc.stdout.readline().decode().split()
                if header != [entry["git"], "blob", str(entry["bytes"])]:
                    raise ValueError("object mismatch")
                data = proc.stdout.read(entry["bytes"])
                if len(data) != entry["bytes"] or proc.stdout.read(1) != b"\n":
                    raise ValueError("short read")
                yield entry, data
        finally:
            proc.stdin.close()


def inventory(root, pins, out):
    out.mkdir(exist_ok=True)
    with (out / "source_manifest.jsonl").open("w", encoding="utf8") as manifest:
        for pin in pins:
            if pin["visibility"] != "public":
                raise ValueError("Public pins only")
            repo = root / pin["name"]
            entries = list(tree(repo, pin["revision"]))
            for entry, body in blobs(repo, entries):
                entry["sha256"] = sha256(body).hexdigest()
            for entry in entries:
                path = entry["path"]
                flags = [
                    tag
                    for tag, rx in {
                        "vendor-review": r"(^|/)(vendor|third.party|node_modules|dist|external|upstream|\.venv)/",
                        "license": r"(^|/)(license|notice|copying)",
                        "test": r"(^|/)(test|spec)|\.test\.",
                        "workflow": r"^\.github/workflows/",
                        "benchmark": r"bench|experiment",
                        "dependency": r"(lock|requirements.*txt|pyproject.toml|package.json|Cargo.toml)$",
                    }.items()
                    if re.search(rx, path, re.IGNORECASE)
                ]
                manifest.write(
                    json.dumps(
                        dict(
                            repo=pin["name"],
                            **entry,
                            flags=flags,
                            disposition="historical",
                        ),
                        separators=(",", ":"),
                    )
                    + "\n"
                )


def bundle(repo, revision, approved, destination):
    """Export only explicitly reviewed path + digest pairs from a pinned tree."""
    if not re.fullmatch("[a-f0-9]{40}", revision) or not approved:
        raise ValueError("Require revision and reviewed hashes")
    entries = [e for e in tree(repo, revision) if e["path"] in approved]
    if len(entries) != len(approved) or any(
        e["mode"] not in ("100644", "100755") for e in entries
    ):
        raise ValueError("Missing or nonregular file")
    sections = []
    for entry, data in blobs(repo, entries):
        path = entry["path"]
        if (
            re.search(
                r"(^|/)(\.|node_modules/|vendor/|target/|dist/|build/)|\.(key|pem)$",
                path,
                re.IGNORECASE,
            )
            or b"\0" in data
            or b"PRIVATE KEY-----" in data
        ):
            raise ValueError("Restricted source")
        entry["sha256"] = sha256(data).hexdigest()
        if approved[path] != entry["sha256"]:
            raise ValueError("Unreviewed content")
        sections.append("\n## " + json.dumps(path) + "\n" + data.decode())
    with destination.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(
            json.dumps({"revision": revision, "index": entries}, indent=2) + "\n"
        )
        stream.writelines(sections)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reviewed", type=Path)
    parser.add_argument("--revision")
    args = parser.parse_args()
    if args.reviewed:
        bundle(
            args.root,
            args.revision or "",
            json.loads(args.reviewed.read_text()),
            args.output,
        )
    else:
        inventory(
            args.root,
            json.loads(Path("provenance/repositories.json").read_text()),
            args.output,
        )
