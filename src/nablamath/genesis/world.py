"""Small periodic Life laboratory with bounded active identification."""

import re
from itertools import product
from random import Random

OFFSETS = tuple(pair for pair in product(range(-1, 2), repeat=2) if pair != (0, 0))
RULES = {
    "Life": ({3}, {2, 3}),
    "HighLife": ({3, 6}, {2, 3}),
    "Seeds": ({2}, set()),
    "DayNight": ({3, 6, 7, 8}, {3, 4, 6, 7, 8}),
}


def grammar(rules, seed):
    """Finite subset of Markov-Procedural's named productions."""
    if type(rules) != dict or not 1 <= len(rules) <= 32:
        raise ValueError("Grammar budget")
    rng = Random(seed)
    text = "<start>"
    for _ in range(64):
        token = re.search(r"<([a-z]+)>", text)
        if not token:
            if "<" in text or ">" in text:
                raise ValueError("Unsupported placeholder")
            return text
        choices = rules.get(token[1])
        if (
            type(choices) != list
            or not 1 <= len(choices) <= 32
            or any(type(x) != str or len(x) > 128 for x in choices)
        ):
            raise ValueError("Invalid production")
        text = text[: token.start()] + rng.choice(choices) + text[token.end() :]
    raise ValueError("Expansion limit")


def rle(text):
    """Headerless Life RLE body compatible with the 2D Nova exchange format."""
    if (
        type(text) != str
        or len(text) > 512
        or not re.fullmatch(r"(?:[1-9]?[0-9]?[bo$])+!", text)
    ):
        raise ValueError("Invalid RLE")
    x = y = 0
    cells = set()
    for count, op in re.findall(r"(\d*)([bo$])", text):
        n = int(count or 1)
        if not 1 <= n <= 16:
            raise ValueError("Invalid run")
        if op == "$":
            y += n
            x = 0
        else:
            if op == "o":
                cells.update((i, y) for i in range(x, x + n))
            x += n
        if x > 16 or y >= 16:
            raise ValueError("Grid budget")
    return cells


def step(cells, rule):
    def live(x, y):
        count = sum(((x + i) % 16, (y + j) % 16) in cells for i, j in OFFSETS)
        return count in RULES[rule][(x, y) in cells]

    return {(x, y) for x, y in product(range(16), repeat=2) if live(x, y)}


def identify(probe):
    choices = list(RULES)
    trace = []
    for _ in range(4):
        if len(choices) == 1:
            break

        def split(pair, choices=choices):
            alive, n = pair
            return [r for r in choices if n in RULES[r][alive]]

        pair = min(
            product((False, True), range(9)),
            key=lambda t: abs(2 * len(split(t)) - len(choices)),
        )
        result = probe(*pair)
        choices = [r for r in choices if (r in split(pair)) == result]
        trace.append(
            {
                "alive": pair[0],
                "neighbors": pair[1],
                "observed": result,
                "remaining": choices,
            }
        )
    return choices, trace


def simulate(seed):
    hidden = Random(seed).choice(sorted(RULES))

    def probe(alive, n):
        cells = {(8 + i, 8 + j) for i, j in OFFSETS[:n]}
        if alive:
            cells.add((8, 8))
        return (8, 8) in step(cells, hidden)

    choices, trace = identify(probe)
    body = grammar(
        {"start": ["<pattern>!"], "pattern": ["bo$2bo$3o", "3o", "2o$2o", "3o$3o"]},
        seed + 1,
    )
    cells = rle(body)
    frames = []
    for _ in range(10):
        frames.append(sorted([list(p) for p in cells]))
        cells = step(cells, hidden)
    return {
        "hidden": hidden,
        "online_probe_baseline": online_baseline(trace),
        "trace": trace,
        "frames": frames,
        "rle": body,
        "uniform_baseline": 0.25,
        "budget": {
            "initial": 4,
            "remaining": 4 - len(trace),
            "spent": len(trace),
            "ledger": [1] * len(trace),
        },
        "accepted": choices == [hidden],
    }


def online_baseline(trace):
    """Online logistic predictor on the same probes, scored before each update."""
    from math import exp

    weights = [0.0, 0.0, 0.0]
    predictions = []
    for row in trace:
        features = [1.0, float(row["alive"]), row["neighbors"] / 8]
        probability = 1 / (1 + exp(-sum(x * w for x, w in zip(features, weights))))
        error = float(row["observed"]) - probability
        predictions.append({"probability": probability, "squared_error": error**2})
        weights = [w + 0.08 * error * x for x, w in zip(features, weights)]
    return {"predictions": predictions, "weights": weights}
