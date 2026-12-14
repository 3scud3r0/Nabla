"""Versioned linear genomes for dimensionless exact rational polynomials."""

import re
from fractions import Fraction

from ..calc.catalog import catalog
from ..calc.session import CalculationSession
from ..compiler.backends import compile_python
from ..compiler.ir import lower_expr
from ..core.semantic_ir import fingerprint
from ..expression import parse_expr
from ..math.polynomials.univariate import Polynomial


def rational(value):
    if type(value) is int and value.bit_length() <= 128:
        return Fraction(value)
    if type(value) is str and re.fullmatch(r"-?[0-9]{1,38}(/[1-9][0-9]{0,37})?", value):
        return Fraction(value)
    raise ValueError("Expected bounded integer or rational string")


def procedural(document):
    """Lift a checked integer subset of procedural.arithmetic/1 to Q[x]."""
    if (
        type(document) != dict
        or set(document) != {"schema", "name", "expression"}
        or document["schema"] != "procedural.arithmetic/1"
        or type(document["name"]) != str
        or not re.fullmatch("[a-z][a-z0-9_]{0,63}", document["name"])
    ):
        raise ValueError("Invalid arithmetic envelope")
    count = 0

    def visit(node, depth):
        nonlocal count
        count += 1
        if count > 63 or depth > 12 or type(node) != dict:
            raise ValueError("Invalid tree or budget exceeded")
        if node == {"op": "x"}:
            return "x"
        if (
            set(node) == {"op", "value"}
            and node["op"] == "constant"
            and type(node["value"]) == int
            and abs(node["value"]) <= 1000
        ):
            return f"({node['value']})"
        if set(node) != {"op", "left", "right"} or node["op"] not in (
            "add",
            "sub",
            "mul",
        ):
            raise ValueError("Unknown node")
        sign = {"add": "+", "sub": "-", "mul": "*"}[node["op"]]
        return (
            f"({visit(node['left'], depth + 1)}{sign}{visit(node['right'], depth + 1)})"
        )

    return lower_expr(parse_expr(visit(document["expression"], 0)))


def atoms():
    operations = {o["name"]: o for o in catalog()["operations"]}
    return [
        {
            "identity": name,
            "semantic_version": "1.0.0",
            "implementation_reference": "nablamath.calc.session.CalculationSession.execute",
            "input_schema": "Q",
            "output_schema": "Q",
            "mathematical_domain": "dimensionless polynomials over Q",
            "preconditions": "bounded canonical coefficients",
            "postconditions": "exact rational value",
            "invariants": ["unitless", "no domain holes"],
            "execution_backend": "python",
            "resource_contract": "1..4 steps, degree <= 4 per step, <= 124 bits per result component",
            "determinism_contract": "pure",
            "precision_contract": "exact",
            "proof_obligations": ["agree with Horner at input"],
            "verification_status": "checked at execution",
            "benchmark_results": [],
            "failure_modes": ["bounds", "disagreement"],
            "dependency_references": [operations["evaluate"]],
            "provenance": "nablamath.math.polynomials.univariate",
            "license": "MIT",
        }
        for name in ("evaluate", "derivative")
    ]


def validate(genome):
    if (
        type(genome) != dict
        or set(genome) != {"version", "steps"}
        or genome["version"] != "genesis/1"
        or type(genome["steps"]) != list
        or not 1 <= len(genome["steps"]) <= 4
    ):
        raise ValueError("Invalid genome")
    result = []
    for step in genome["steps"]:
        if (
            type(step) != dict
            or set(step) != {"atom", "coefficients"}
            or step["atom"] not in ("evaluate", "derivative")
            or type(step["coefficients"]) != list
            or not 1 <= len(step["coefficients"]) <= 5
        ):
            raise ValueError("Invalid step")
        p = Polynomial(tuple(map(rational, step["coefficients"])))
        result.append(p if step["atom"] == "evaluate" else p.derivative())
    return result


def compose(*steps):
    genome = {"version": "genesis/1", "steps": list(steps)}
    validate(genome)
    return genome


def substitute(genome, index, step):
    validate(genome)
    steps = list(genome["steps"])
    if type(index) != int or not 0 <= index < len(steps):
        raise ValueError("No such step")
    steps[index] = step
    return compose(*steps)


def normal_form(genome):
    """Canonical expansion proves polynomial identity, without extending runtime budgets."""
    x = Polynomial((0, 1))
    for p in validate(genome):
        y = Polynomial(())
        for c in reversed(p.coefficients):
            y = y * x + Polynomial((c,))
        x = y
    return x


def expression(p):
    source = "0"
    for c in reversed(p.coefficients):
        source = f"(({source})*x+({c}))"
    return source


def execute(genome, value):
    x = rational(value)
    trace = []
    with CalculationSession() as session:
        for p in validate(genome):
            source = expression(p)
            program = lower_expr(parse_expr(source))
            y = p(x)
            if max(y.numerator.bit_length(), y.denominator.bit_length()) > 124:
                raise ValueError("Result budget exceeded")
            record = session.evaluate(source, {"x": str(x)}).to_data()
            if (
                compile_python(program)({"x": x}) != y
                or Fraction(record["result"]["value"]) != y
            ):
                raise ArithmeticError("IR, Horner or catalog disagreement")
            trace.append({"ir": program.to_data(), "receipt": record})
            x = y
    return {"genome_id": fingerprint(genome), "value": str(x), "trace": trace}
