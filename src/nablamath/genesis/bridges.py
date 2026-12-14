"""Narrow, data-only interchange. No external evaluators are imported."""

import re

from .genome import normal_form


def godel(genome):
    """MLib AlgebraParser, one variable, fully parenthesized rational Horner."""
    p = normal_form(genome)
    if p.degree > 16:
        raise ValueError("Godel depth limit")
    term = "q(0)"
    for c in reversed(p.coefficients):
        if max(c.numerator.bit_length(), c.denominator.bit_length()) > 1024:
            raise ValueError("Godel literal budget")
        term = f"({term}*x0+q({c}))"
    return term


def verify_synthesis(genome):
    """Check the rational polynomial against the independent A contract over reals."""
    import z3

    x = z3.Real("x")
    p = normal_form(genome)
    if p.degree > 4:
        raise ValueError("SMT degree budget")
    y = z3.RealVal(0)
    for c in reversed(p.coefficients):
        y = y * x + z3.Q(c.numerator, c.denominator)
    solver = z3.SolverFor("QF_NRA")
    solver.set(timeout=2000)
    solver.add(y != (x + 1) * (x + 2))
    status = solver.check()
    return {
        "status": str(status),
        "equivalent": status == z3.unsat,
        "solver": z3.get_version_string(),
        "formula": solver.sexpr(),
        "counterexample": str(solver.model()) if status == z3.sat else None,
    }


def native_batch(genome, values):
    """NumPy binary64 batch kernel, restricted to exact small integer intermediates."""
    import numpy as np

    p = normal_form(genome)
    if (
        type(values) != list
        or not 1 <= len(values) <= 4096
        or any(type(x) != int or abs(x) > 100 for x in values)
    ):
        raise ValueError("Invalid batch")
    if p.degree > 4 or any(c.denominator != 1 or abs(c) > 1000 for c in p.coefficients):
        raise ValueError("Unsupported native polynomial")
    x = np.asarray(values, dtype=np.float64)
    y = np.zeros_like(x)
    for c in reversed(p.coefficients):
        y = y * x + int(c)
    return [int(v) for v in y]


def midline(proof):
    """Check a single GeoForge midline sequent independently of reported status.

    A, B, C noncollinear and D=(A+B)/2, E=(A+C)/2 imply
    E-D=(C-B)/2. This conditional rule does not establish its premises.
    """
    if type(proof) != dict or proof.get("schema") != "geoforge-proof-v1":
        return False
    premises = proof.get("assumptions")
    if (
        type(premises) != list
        or len(premises) != 3
        or any(
            type(p) != str or not re.fullmatch(r"(?:midp|ncoll) [a-z] [a-z] [a-z]", p)
            for p in premises
        )
    ):
        return False
    _, d, a, b = premises[0].split()
    _, e, _, c = premises[1].split()
    if len({a, b, c, d, e}) != 5 or premises != [
        f"midp {d} {a} {b}",
        f"midp {e} {a} {c}",
        f"ncoll {a} {b} {c}",
    ]:
        return False
    goal = f"para {b} {c} {d} {e}"
    return proof.get("goal") == goal and proof.get("steps") == [
        {"rule": "midline", "conclusion": goal, "premises": premises[:2], "data": {}}
    ]


def implication(problem):
    """Check a Nextorch implication problem by refuting source AND NOT target."""
    from ..calc.session import CalculationSession

    if type(problem) != dict or set(problem) != {"premises", "source", "target"}:
        raise ValueError("Invalid implication problem")
    edges = problem["premises"]
    if (
        type(edges) != list
        or len(edges) > 128
        or any(type(e) != list or len(e) != 2 for e in edges)
    ):
        raise ValueError("Invalid premise list")
    source, target = problem["source"], problem["target"]
    if any(
        type(v) != int or not 0 <= v < 64
        for v in [source, target] + [x for e in edges for x in e]
    ):
        raise ValueError("Invalid proposition")
    clauses = [[-(a + 1), b + 1] for a, b in edges] + [[source + 1], [-(target + 1)]]
    with CalculationSession() as session:
        record = session.execute("sat", clauses=clauses).to_data()
    return {"entailed": record["result"]["satisfiable"] is False, "receipt": record}
