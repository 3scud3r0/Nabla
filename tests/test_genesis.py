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


def test_interventions_and_retention():
    from nablamath.genesis.learning import intervene, trial

    request = {"module": "hidden", "operation": "ablate", "indices": [0]}
    weights = [1, 0, 1, 0, 1, 1, 0]
    assert intervene(weights, 2, "square", request) == 4
    assert (
        intervene(
            weights, 2, "square", {**request, "operation": "scale", "strength": -1}
        )
        == 0
    )
    with pytest.raises(ValueError):
        intervene(weights, 2, "square", {**request, "indices": [-1]})
    run = trial(42, "linear")
    assert not run["admitted"] and run["active_weights"] == run["checkpoint"]


def test_scalar_omega():
    from nablamath.genesis.omega import omega

    problem = "parametro x = 2; perda f = x^2; "
    trace = omega(
        problem
        + "gradiente f em x; passo f em x taxa 2/1; reescrever f = x*x; mostrar f; provar (x+1)^2 == x*x+2*x+1;"
    )
    assert trace[2]["gradient"] == "4"
    assert not trace[3]["accepted"]
    assert trace[-2]["value"] == "4" and trace[-1]["equal"]
    for extra in [
        "reescrever f = x+1;",
        "gradiente f em f;",
        "perda g = x^5;",
        "mostrar z;",
        "import os;",
    ]:
        with pytest.raises(ValueError):
            omega(problem + extra)


def test_transitive_admission():
    from nablamath.genesis.bridges import implication

    problem = {"premises": [[0, 1], [1, 2]], "source": 0, "target": 2}
    report = implication(problem)
    assert report["entailed"] and verify_receipt(report["receipt"])
    assert not implication({**problem, "target": 3})["entailed"]


def test_persistence(tmp_path):
    from nablamath.genesis import episodes, preserve, restore

    report = experiment()
    root = preserve(report, tmp_path)
    assert restore(tmp_path, root) == report
    assert preserve(report, tmp_path) == root
    episode = episodes(report)
    assert episode["attempts"] == report["records"]["D"]["result"]["budget"]["spent"]
    assert episode["answer"] == episode["expected"]
    child = next(iter(report["graph"]))
    (tmp_path / child[:2] / child[2:]).write_bytes(b"{}")
    with pytest.raises(ValueError):
        restore(tmp_path, root)


def test_historical_beta():
    from nablamath.modules.relativity import RelativityBasics

    assert RelativityBasics.lorentz_gamma(0.5) == pytest.approx(2 / 3**0.5)
    assert RelativityBasics.time_dilation(3, 0.6) == pytest.approx(3.75)
    with pytest.raises(ValueError):
        RelativityBasics.lorentz_gamma(1)


def test_telemetry():
    from nablamath.genesis.telemetry import motion, timeline

    frames = [{"time": i, "speed": i * 2, "distance": i * i} for i in range(5)]
    for name in ("Snowy", "Flight-Simulator"):
        r = motion(frames, name)
        assert verify_receipt(r) and r["result"]["discrepancy"] == 0
        with pytest.raises(ValueError):
            motion(frames[::-1], name)
    event = {"id": "e", "time": 1, "duration": 2, "x": 0.5, "y": 0.5, "intensity": 1}
    show = {"events": [event], "seed": 42}
    film = timeline(show, [0, 1, 2, 3])
    assert film == timeline(show, [0, 1, 2, 3])
    assert [len(f["active"]) for f in film["result"]] == [0, 1, 1, 0]
    assert film["result"][2]["active"][0]["opacity"] == 0.5
    assert verify_receipt(film)
    with pytest.raises(ValueError):
        timeline({**show, "events": [event, event]}, [1])
    run = simulate(42)
    assert run["online_probe_baseline"]["predictions"][0]["probability"] == 0.5
