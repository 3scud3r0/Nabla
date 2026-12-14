"""Command group for offline research. Existing Nabla commands are unchanged."""

import json
from pathlib import Path

from ..core.semantic_ir import canonical_json, fingerprint
from . import atoms, benchmark, execute, experiment, generate, procedural, replay


def register(commands):
    group = commands.add_parser("genesis", help="Experimentos locais reproduzíveis")
    actions = group.add_subparsers(dest="action", required=True)
    actions.add_parser("catalog")
    actions.add_parser("benchmark")
    run = actions.add_parser("experiment")
    run.add_argument("output", type=Path)
    run.add_argument("--seed", type=int, default=42)
    for name in ["replay", "studio", "package", "compose", "compile"]:
        cmd = actions.add_parser(name)
        cmd.add_argument("input", type=Path)
        if name in ("studio", "package"):
            cmd.add_argument("output", type=Path)
        if name == "compose":
            cmd.add_argument("value")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field")
    return obj


def load(path):
    with path.open("rb") as stream:
        data = stream.read(2**20 + 1)
    if len(data) > 2**20:
        raise ValueError("Input exceeds 1 MiB")
    try:
        obj = json.loads(data.decode("utf8"), object_pairs_hook=unique)
        canonical_json(obj)
        return obj
    except RecursionError as exc:
        raise ValueError("Excessive nesting") from exc


def dispatch(args):
    if args.action == "catalog":
        return atoms()
    if args.action == "benchmark":
        return benchmark()
    if args.action == "experiment":
        report = experiment(args.seed)
        with args.output.open("x", encoding="utf8") as stream:
            stream.write(canonical_json(report) + "\n")
        return {
            "report_id": fingerprint(report),
            "accepted": {
                k: v["result"]["accepted"] for k, v in report["records"].items()
            },
        }
    data = load(args.input)
    if args.action == "compile":
        return procedural(data).to_data()
    if args.action == "compose":
        return execute(data, args.value)
    check = replay(data)
    if args.action == "studio":
        from .studio import render

        with args.output.open("x", encoding="utf8") as stream:
            stream.write(render(data))
    if args.action == "package":
        if not data["records"]["E"]["result"]["accepted"]:
            raise ValueError("Package gate failed")
        return generate(data["records"]["A"]["result"]["genome"], args.output)
    return check
