"""Enumerate a finite polynomial grammar, preserving negative evidence."""

from fractions import Fraction
from itertools import product

from ..calc.session import CalculationSession
from ..compiler.backends import compile_python
from ..compiler.ir import lower_expr
from ..expression import parse_expr
from .bridges import godel
from .genome import compose, execute, rational


def candidates(problem):
    """Read Neural-Improvement examples. Unlabelled points are never used to fit."""
    if type(problem) != dict or set(problem) != {"examples", "unlabeled_inputs"}:
        raise ValueError("Expected evolution problem")
    rows, queries = problem["examples"], problem["unlabeled_inputs"]
    if (
        type(rows) != list
        or not 3 <= len(rows) <= 32
        or type(queries) != list
        or len(queries) > 32
    ):
        raise ValueError("Example budget")
    if any(type(pair) != list or len(pair) != 2 for pair in rows):
        raise ValueError("Expected input, output pairs")
    samples = [tuple(map(rational, pair)) for pair in rows]
    xs = {x for x, _ in samples}
    held = list(map(rational, queries))
    if len(xs) != len(rows) or xs.intersection(held):
        raise ValueError("Duplicate or contaminated data")
    lineage = []
    for a, b, c in product(range(-1, 2), range(-3, 4), range(-3, 4)):
        source = f"({a})*x*x+({b})*x+({c})"
        program = lower_expr(parse_expr(source))
        run = compile_python(program)
        row = {
            "source": source,
            "coefficients": [c, b, a],
            "ir_hash": program.content_id,
        }
        for x, y in samples:
            actual = run({"x": x})
            if actual != y:
                row["counterexample"] = list(map(str, (x, y, actual)))
                break
        else:
            row["predictions"] = [str(run({"x": x})) for x in held]
            row["ir"] = program.to_data()
        lineage.append(row)
    return lineage


def synthesize():
    # Independent specification and unseen challenge range are owned by the evaluator.
    def reference(x):
        return (x + 1) * (x + 2)

    problem = {
        "examples": [[x, reference(x)] for x in (-2, 0, 3)],
        "unlabeled_inputs": [-13, 17],
    }
    lineage = candidates(problem)
    accepted = [r for r in lineage if "ir" in r]
    if len(accepted) != 1:
        raise ArithmeticError("No unique candidate")
    winner = accepted[0]
    genome = compose({"atom": "evaluate", "coefficients": winner["coefficients"]})
    with CalculationSession() as session:
        witness = session.execute(
            "rational_compare", left=winner["source"], right="(x+1)*(x+2)"
        ).to_data()
    checks = witness["result"]
    challenge = [Fraction(i, 2) for i in range(-32, 33)]
    passed = (
        checks["equal_on_common_domain"]
        and checks["domain_equivalence_established"]
        and all(
            Fraction(execute(genome, str(x))["value"]) == reference(x)
            for x in challenge
        )
    )
    return {
        "problem": problem,
        "lineage": lineage,
        "genome": genome,
        "godel": godel(genome),
        "witness": witness,
        "challenge_count": len(challenge),
        "accepted": passed,
    }
