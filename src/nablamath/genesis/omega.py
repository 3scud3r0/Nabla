"""Checked scalar polynomial fragment of Omega. Uses no Python code evaluation."""

import re

from ..compiler.ir import lower_expr
from ..expression import parse_expr


def polynomial(source):
    import sympy as sp

    if not re.fullmatch(r"[a-zA-Z0-9_ +*^()-]{1,256}", source) or "**" in source:
        raise ValueError("Unsupported polynomial syntax")
    program = lower_expr(parse_expr(source))
    if len(program.symbols) > 3 or len(program.instructions) > 48:
        raise ValueError("Polynomial budget")
    values = []
    degrees = []
    for inst in program.instructions:
        if inst.op == "number":
            if abs(inst.value) > 1000:
                raise ValueError("Literal budget")
            degree = 0
            result = sp.Integer(int(inst.value))
        elif inst.op == "symbol":
            degree = 1
            result = sp.Symbol(inst.value)
        else:
            i, j = inst.args
            a, b = values[i], values[j]
            if inst.op == "**":
                if b not in (1, 2, 3, 4):
                    raise ValueError("Power budget")
                degree = degrees[i] * int(b)
            elif inst.op == "*":
                degree = degrees[i] + degrees[j]
            else:
                degree = max(degrees[i], degrees[j])
            if degree > 4:
                raise ValueError("Degree budget")
            if inst.op == "+":
                result = a + b
            elif inst.op == "-":
                result = a - b
            elif inst.op == "*":
                result = a * b
            else:
                result = a**b
        values.append(result)
        degrees.append(degree)
    return program, sp.expand(values[program.output])


def omega(source):
    """Run scalar declarations, gradient, monotone step, proof and rewrite commands."""
    import sympy as sp

    if type(source) != str or len(source) > 4096:
        raise ValueError("Omega input limit")
    commands = re.sub(r"#[^\n]*", "", source).strip().split(";")
    if commands[-1] or not 2 <= len(commands) <= 33:
        raise ValueError("Expected 1..32 terminated commands")
    bindings = {}
    losses = {}
    trace = []
    for raw in commands[:-1]:
        text = raw.strip()
        row = {"command": text}
        if m := re.fullmatch(r"parametro (\w+) = (-?\d{1,6})", text):
            name = m[1]
            if (
                not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]*", name)
                or name in losses
                or sp.Symbol(name) in bindings
            ):
                raise ValueError("Duplicate or invalid name")
            bindings[sp.Symbol(name)] = sp.Integer(int(m[2]))
        elif m := re.fullmatch(r"(perda|reescrever) (\w+) = (.+)", text):
            name = m[2]
            program, formula = polynomial(m[3])
            if (
                not set(program.symbols) <= {str(s) for s in bindings}
                or sp.Symbol(name) in bindings
            ):
                raise ValueError("Invalid binding")
            if m[1] == "reescrever":
                if name not in losses or losses[name] != formula:
                    raise ValueError("Unproved rewrite")
            elif name in losses:
                raise ValueError("Duplicate loss")
            losses[name] = formula
            row["ir"] = program.to_data()
        elif m := re.fullmatch(r"mostrar (\w+)", text):
            name = m[1]
            if name in losses:
                row["value"] = str(losses[name].subs(bindings))
            elif sp.Symbol(name) in bindings:
                row["value"] = str(bindings[sp.Symbol(name)])
            else:
                raise ValueError("Unknown name")
        elif m := re.fullmatch(
            r"(gradiente|passo) (\w+) em (\w+)(?: taxa (\d{1,4})/([1-9]\d{0,3}))?", text
        ):
            name, x = m[2], sp.Symbol(m[3])
            if (
                name not in losses
                or x not in bindings
                or (m[1] == "passo") != bool(m[4])
            ):
                raise ValueError("Invalid gradient request")
            loss = losses[name]
            grad = loss.diff(x).subs(bindings)
            row["gradient"] = str(grad)
            if m[4]:
                value = bindings[x] - sp.Rational(int(m[4]), int(m[5])) * grad
                if max(int(t).bit_length() for t in value.as_numer_denom()) > 256:
                    raise ValueError("Step budget")
                updated = {**bindings, x: value}
                row["accepted"] = bool(loss.subs(updated) <= loss.subs(bindings))
                if row["accepted"]:
                    bindings = updated
        elif m := re.fullmatch(r"provar (.+) == (.+)", text):
            row["equal"] = polynomial(m[1])[1] == polynomial(m[2])[1]
        else:
            raise ValueError("Unsupported Omega command")
        trace.append(row)
    return trace
