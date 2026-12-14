"""Run public data-only cross-repository checks against the recorded Git revisions."""

import argparse
import ast
import json
from hashlib import sha256
from pathlib import Path

from genesis_inventory import git

from nablamath.compiler.backends import compile_python
from nablamath.genesis import candidates, procedural
from nablamath.genesis.bridges import implication, midline
from nablamath.genesis.omega import omega
from nablamath.genesis.science import oscillator
from nablamath.genesis.world import grammar
from nablamath.math.statistics.multivariate import exact_least_squares


def check(root):
    sources = []
    pins = {
        r["name"]: r["revision"]
        for r in json.loads(Path("provenance/repositories.json").read_text())
    }
    with Path("provenance/source_manifest.jsonl").open() as stream:
        hashes = {
            (r["repo"], r["path"]): r.get("sha256") for r in map(json.loads, stream)
        }

    def read(name, path):
        data = git(root / name, "show", pins[name] + ":" + path)
        digest = sha256(data).hexdigest()
        if digest != hashes[name, path] or len(data) > 131072:
            raise ValueError("Source mismatch")
        sources.append(
            {"repository": name, "path": path, "revision": pins[name], "sha256": digest}
        )
        return data.decode()

    fn = compile_python(
        procedural(json.loads(read("Procedural", "examples/arithmetic.json")))
    )
    accepted = [
        r
        for r in candidates(
            json.loads(read("Neural-Improvement", "examples/evolution_problem.json"))
        )
        if "ir" in r
    ]
    wrapper = json.loads(
        read("AlphaGeometry-Engine-Clone", "geoforge_deterministic_example_proof.json")
    )
    states = list(
        oscillator(json.loads(read("Omega", "exemplos/ciencia/oscilador.json")), 32)
    )
    task = json.loads(
        read("Neural-Lab", "ouroboros-engine/data/v2/tasks/novel_affine.json")
    )
    model = exact_least_squares(
        [r["inputs"] for r in task["train"]], [r["expected"] for r in task["train"]]
    )
    statement = ast.parse(
        read("Markov-Procedural", "examples/language/grammar/main.mp")
    ).body[0]
    if not isinstance(statement, ast.Assign):
        raise TypeError("Expected grammar assignment")
    productions = ast.literal_eval(statement.value)
    checksums = read("Alem-do-Voto", "MANIFEST.sha256").splitlines()
    mismatches = []
    for row in checksums:
        digest, path = row.split("  ", 1)
        if hashes.get(("Alem-do-Voto", path.removeprefix("./"))) != digest:
            mismatches.append(path)
    # The benchmark references are external to the models under evaluation.
    checks = {
        "omega_scalar": omega(read("Omega", "exemplos/primeiro_programa.omega"))[-1][
            "value"
        ]
        == "5/4",
        "implication": implication(
            json.loads(read("Nextorch", "examples/transitivity.json"))
        )["entailed"],
        "quadratic": all(fn({"x": x}) == (x + 1) * (x + 2) for x in range(-50, 51)),
        "heldout_predictions": len(accepted) == 1
        and accepted[0]["predictions"] == ["-57", "25", "203"],
        "midline": midline(wrapper["certificate"]["certificate"]),
        "conservation": len({e for _, _, e in states}) == 1,
        "affine": all(
            model.predict(r["inputs"]) == r["expected"]
            for part in ("validation", "test")
            for r in task[part]
        ),
        "grammar": all(grammar(productions, i).endswith(".") for i in range(8)),
        "manifest": bool(checksums) and not mismatches,
    }
    return {"sources": sources, "checks": checks, "mismatches": mismatches}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    report = check(parser.parse_args().root)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(not all(report["checks"].values())))
