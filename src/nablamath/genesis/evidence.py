"""Fixed evaluation policy. Replay only recomputes trusted, named experiments."""

import platform
from hashlib import sha256
from pathlib import Path
from timeit import repeat

from ..calc.receipt import receipt, verify_receipt
from ..core.semantic_ir import fingerprint
from ..knowledge.graph import KnowledgeGraph
from ..network.objects import KnowledgeObject
from .learning import compare
from .package import specialize
from .science import discover, rollout
from .synthesis import synthesize
from .world import simulate

CONTRACTS = {
    "A": (
        "Arithmetic synthesis",
        "factored polynomial",
        "equal normalized rational forms and 65 exact probes",
        "147 quadratics",
        "finite grammar",
    ),
    "B": (
        "Force law recovery",
        "constant mean",
        "held-out MSE below baseline and 0.001, zero exact energy drift",
        "2 x 15 observations",
        "synthetic bounded sensor errors",
    ),
    "C": (
        "Architecture comparison",
        "affine regression",
        "square MSE beats affine mean and gradient error below 1e-6",
        "3 seeds x 3 models x 80 full-batch updates",
        "equal updates, unequal FLOPs, no population inference",
    ),
    "D": (
        "Active rule identification",
        "uniform guess",
        "unique correct rule",
        "4 probes and 10 frames",
        "known deterministic rule family",
    ),
    "E": (
        "Portable calibration",
        "catalog replay",
        "exact agreement at six probes",
        "degree at most 16",
        "installation checked separately",
    ),
    "F": (
        "Invariant-aware rollout",
        "fitted Euler",
        "smaller summed position error, max below 1e-5, correct initial force",
        "24 steps",
        "linear conservative prior and small rational lattice",
    ),
}
PARENTS = {"E": "A", "F": "B"}


def environment():
    root = Path(__file__).resolve().parents[1]
    sources = {
        p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*.py")
    }
    return {
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "source_sha256": fingerprint(sources),
    }


def experiment(seed=42):
    if type(seed) != int or not 0 <= seed < 2**32:
        raise ValueError("Expected uint32 seed")
    metadata = environment()
    records = {}
    nodes = {}
    graph = {}
    for key, contract in CONTRACTS.items():
        parent = PARENTS.get(key)
        if key == "A":
            result = synthesize()
        elif key == "B":
            result = discover(seed)
        elif key == "C":
            result = compare(seed)
        elif key == "D":
            result = simulate(seed)
        elif key == "E":
            a = records["A"]["result"]
            result = {"package": specialize(a["genome"]), "accepted": a["accepted"]}
        else:
            result = rollout(records["B"]["result"])
        inputs = dict(
            seed=seed,
            **dict(
                zip(
                    ("hypothesis", "baseline", "criterion", "budget", "limitations"),
                    contract,
                )
            ),
        )
        item = receipt(
            "genesis/1/" + key,
            inputs,
            result,
            metadata=metadata,
            parents=[records[parent]["content_id"]] if parent else [],
        )
        records[key] = item
        node = KnowledgeObject(
            "experiment",
            {"receipt": item["content_id"], "accepted": result["accepted"]},
            "MIT",
            metadata,
            parents=(nodes[parent].object_id,) if parent else (),
        )
        nodes[key] = node
        graph[node.object_id] = node.to_data()
    KnowledgeGraph(nodes.values())
    return {"protocol": "genesis/1", "seed": seed, "records": records, "graph": graph}


def replay(report):
    if type(report) != dict or report.get("protocol") != "genesis/1":
        raise ValueError("Unsupported report")
    records = report.get("records")
    if type(records) != dict or records.keys() != CONTRACTS.keys():
        raise ValueError("Missing experiments")
    for key, item in records.items():
        if (
            type(item) != dict
            or item.get("kind") != "execution_observation"
            or item.get("operation") != "genesis/1/" + key
            or not verify_receipt(item)
        ):
            raise ValueError("Invalid receipt " + key)
    # Recompute instead of trusting supplied criteria, links, results or positive flags.
    if fingerprint(report) != fingerprint(experiment(report.get("seed"))):
        raise ValueError("Replay mismatch (data, source or runtime)")
    return {
        "verified": True,
        "accepted": all(r["result"]["accepted"] for r in records.values()),
        "report_id": fingerprint(report),
    }


def benchmark():
    from .genome import normal_form
    from .portable import calibrate

    genome = synthesize()["genome"]
    polynomial = normal_form(genome)
    inputs = list(range(-32, 33))
    methods = {
        "reference": lambda x: (x + 1) * (x + 2),
        "portable": lambda x: calibrate(x, polynomial.coefficients),
        "horner": polynomial,
    }
    timings = {}
    for name, fn in methods.items():
        if list(map(fn, inputs)) != list(map(methods["reference"], inputs)):
            raise ArithmeticError(name)
        timings[name] = repeat(lambda fn=fn: list(map(fn, inputs)), number=20, repeat=7)
    return {
        "environment": environment(),
        "warmup": 1,
        "inputs": inputs,
        "passes": 20,
        "seconds": timings,
    }
