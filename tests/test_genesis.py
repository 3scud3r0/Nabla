import json
import subprocess
import sys
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

import pytest

from nablamath.calc.receipt import verify_receipt
from nablamath.cli import main
from nablamath.compiler.backends import compile_python
from nablamath.compiler.ir import Program
from nablamath.core.semantic_ir import fingerprint
from nablamath.genesis import (
    candidates,
    compose,
    execute,
    experiment,
    normal_form,
    procedural,
    replay,
    substitute,
)
from nablamath.genesis.bridges import godel, midline, native_batch, verify_synthesis
from nablamath.genesis.science import DEFAULT, oscillator
from nablamath.genesis.world import grammar, rle, simulate, step

SQUARE = {"atom": "evaluate", "coefficients": [0, 0, 1]}
AFFINE = {"atom": "evaluate", "coefficients": [1, 2]}
SPEC = compose({"atom": "evaluate", "coefficients": [2, 3, 1]})
X = {"op": "x"}
DOC = {
    "schema": "procedural.arithmetic/1",
    "name": "square",
    "expression": {"op": "mul", "left": X, "right": X},
}


def test_composition_and_substitution():
    genome = compose(AFFINE, SQUARE)
    other = substitute(genome, 1, {**SQUARE, "atom": "derivative"})
    assert normal_form(genome) == normal_form(
        compose({"atom": "evaluate", "coefficients": [1, 4, 4]})
    )
    for i in range(-10, 11):
        x = Fraction(i, 3)
        result = execute(genome, str(x))
        assert all(verify_receipt(r["receipt"]) for r in result["trace"])
        assert Fraction(result["value"]) == (1 + 2 * x) ** 2
        assert normal_form(other)(x) == 2 * (1 + 2 * x)
    with pytest.raises(ValueError):
        compose(*[SQUARE] * 5)
    with pytest.raises(ValueError):
        execute(compose(SQUARE), 2**80)
    with pytest.raises(ValueError):
        execute(compose(SQUARE), True)
    assert "x0" in godel(genome)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        {"op": "constant", "value": True},
        {"op": "constant", "value": 1.2},
        {"op": "import"},
        {"op": "x", "extra": 1},
    ],
)
def test_invalid_tree(bad):
    with pytest.raises(ValueError):
        procedural({**DOC, "expression": bad})


def test_lift_and_ir_tampering():
    doc = procedural(DOC).to_data()
    fn = compile_python(Program.from_data(doc))
    for i in range(-50, 51):
        assert fn({"x": i}) == i * i
    doc["instructions"][-1]["args"][0] = 100
    with pytest.raises(ValueError):
        Program.from_data(doc)
    tree = X
    for _ in range(14):
        tree = {"op": "sub", "left": X, "right": tree}
    with pytest.raises(ValueError):
        procedural({**DOC, "expression": tree})


def test_heldout():
    problem = {"examples": [[0, 3], [1, 5], [-1, 1]], "unlabeled_inputs": [100]}
    winners = [r for r in candidates(problem) if "ir" in r]
    assert len(winners) == 1 and winners[0]["predictions"] == ["203"]
    with pytest.raises(ValueError):
        candidates({**problem, "unlabeled_inputs": [1]})


def test_smt():
    pytest.importorskip("z3")
    assert verify_synthesis(SPEC)["equivalent"]
    assert verify_synthesis(compose(SQUARE))["counterexample"]


def test_vectorization():
    pytest.importorskip("numpy")
    assert native_batch(SPEC, [-100, 0, 100]) == [9702, 2, 10302]
    with pytest.raises(ValueError):
        native_batch(SPEC, [101])


def test_guarded_geometry():
    premises = ["midp d a b", "midp e a c", "ncoll a b c"]
    goal = "para b c d e"
    proof = {
        "schema": "geoforge-proof-v1",
        "assumptions": premises,
        "goal": goal,
        "steps": [
            {
                "rule": "midline",
                "premises": premises[:2],
                "conclusion": goal,
                "data": {},
            }
        ],
    }
    assert midline(proof)
    assert not midline({**proof, "goal": "para a c d e"})
    assert not midline({**proof, "assumptions": premises[:2]})


def test_exact_invariant_and_world():
    states = list(oscillator({**DEFAULT, "mass": "7/4", "momentum": "-3/5"}, 32))
    assert len({e for _, _, e in states}) == 1
    with pytest.raises(ValueError):
        list(oscillator({**DEFAULT, "mass": 0}, 4))
    cells = rle("3o!")
    assert step(step(cells, "Life"), "Life") == cells
    for bad in ["0o!", "17o!", "100o!", "o", ""]:
        with pytest.raises(ValueError):
            rle(bad)
    with pytest.raises(ValueError):
        grammar({"start": ["<start>"]}, 0)
    for i in range(12):
        assert simulate(i)["accepted"]


def test_integrated_evidence():
    report = experiment()
    assert replay(report)["accepted"]
    rows = report["records"]
    assert len(rows["A"]["result"]["lineage"]) == 147
    assert rows["F"]["parents"] == [rows["B"]["content_id"]]
    c = rows["C"]["result"]
    assert not set(c["train"]).intersection(c["test"])
    assert len(c["runs"]) == 9
    assert all(
        r["gradient_max_error"] < 1e-6 and r["retention"]["restored"] == r["train"]
        for r in c["runs"]
    )
    item = rows["C"]
    item["result"]["runs"][0]["test"] = 0
    with pytest.raises(ValueError, match="Invalid receipt"):
        replay(report)
    item.pop("content_id")
    item["content_id"] = fingerprint(item)
    assert verify_receipt(item)
    with pytest.raises(ValueError, match="Replay mismatch"):
        replay(report)
    with pytest.raises(ValueError):
        experiment(-1)


def test_cli(tmp_path, capsys):
    path = tmp_path / "experiment.json"

    def call(*args):
        assert main(["genesis", *map(str, args)]) == 0
        return json.loads(capsys.readouterr().out)

    assert len(call("catalog")) == 2
    assert len(call("benchmark")["seconds"]["reference"]) == 7
    path.write_text(json.dumps(DOC))
    assert call("compile", path)["symbols"] == ["x"]
    path.write_text(json.dumps(SPEC))
    assert call("compose", path, "2")["value"] == "12"
    assert main(["genesis", "experiment", str(path)]) == 1
    assert json.loads(path.read_text()) == SPEC
    path = tmp_path / "research.json"
    assert all(call("experiment", path)["accepted"].values())
    assert call("replay", path)["verified"]
    html = tmp_path / "lab.html"
    call("studio", path, html)
    assert "Arithmetic synthesis" in html.read_text(encoding="utf8")
    target = tmp_path / "portable"
    result = call("package", path, target)
    for name, digest in result["files"].items():
        assert sha256((target / name).read_bytes()).hexdigest() == digest
    subprocess.run(
        [sys.executable, "-m", "unittest"], cwd=target, timeout=20, check=True
    )
    path.write_bytes(b" " * 1048577)
    assert main(["genesis", "replay", str(path)]) == 1


def test_public_manifest():
    root = Path(__file__).resolve().parents[1] / "provenance"
    pins = json.loads((root / "repositories.json").read_text())
    assert all(p["visibility"] == "public" and len(p["revision"]) == 40 for p in pins)
    expected = {p["name"]: p["files"] for p in pins}
    seen = set()
    with (root / "source_manifest.jsonl").open() as f:
        for line in f:
            row = json.loads(line)
            expected[row["repo"]] -= 1
            key = (row["repo"], row["path"])
            assert key not in seen
            seen.add(key)
            assert row["bytes"] is None or len(row["sha256"]) == 64
    assert not any(expected.values())
