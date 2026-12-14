"""Equal-update comparison with a held-out grid and independent gradient check."""

from random import Random
from statistics import mean, stdev

from ..autodiff.api import tanh, value_and_grad

TRAIN = tuple(i / 4 for i in range(-4, 5))
TEST = tuple(i / 8 for i in range(-7, 8, 2))


def forward(weights, x, activation):
    if activation == "linear":
        return weights[0] * x + weights[1], [x]
    function = tanh if activation == "tanh" else lambda t: t * t
    hidden = [function(a * x + b) for a, b in (weights[:2], weights[2:4])]
    return hidden[0] * weights[4] + hidden[1] * weights[5] + weights[6], hidden


def trial(seed, activation):
    rng = Random(seed)
    initial = [
        rng.uniform(-0.75, 0.75) for _ in range(2 if activation == "linear" else 7)
    ]

    def loss(*weights, points=TRAIN, shift=0):
        return sum(
            (forward(weights, x, activation)[0] - x * x - shift) ** 2 for x in points
        ) / len(points)

    _, gradient = value_and_grad(loss, *initial)

    def finite(i):
        delta = 1e-6

        def shifted(h):
            return loss(*(w + (h if j == i else 0) for j, w in enumerate(initial)))

        return (shifted(delta) - shifted(-delta)) / (2 * delta)

    error = max(abs(g - finite(i)) for i, g in enumerate(gradient))

    def learn(start, steps, objective):
        weights = start
        for _ in range(steps):
            _, grad = value_and_grad(objective, *weights)
            weights = [w - 0.1 * g for w, g in zip(weights, grad)]
        return weights

    checkpoint = learn(initial, 80, loss)
    adapted = learn(checkpoint, 12, lambda *w: loss(*w, shift=0.25))
    replayed = learn(checkpoint, 12, lambda *w: (loss(*w, shift=0.25) + loss(*w)) / 2)
    return {
        "seed": seed,
        "activation": activation,
        "initial": initial,
        "checkpoint": checkpoint,
        "gradient_max_error": error,
        "train": loss(*checkpoint),
        "test": loss(*checkpoint, points=TEST),
        "hidden": [forward(checkpoint, x, activation)[1] for x in TEST],
        "retention": {
            "after_task": loss(*adapted),
            "with_replay": loss(*replayed),
            "restored": loss(*checkpoint),
        },
        "new_task": {
            "after_task": loss(*adapted, shift=0.25),
            "with_replay": loss(*replayed, shift=0.25),
        },
    }


def compare(seed):
    modes = ["linear", "tanh", "square"]
    runs = [trial(seed + i, mode) for mode in modes for i in range(3)]
    summaries = {}
    for mode in modes:
        scores = [r["test"] for r in runs if r["activation"] == mode]
        summaries[mode] = {"mean": mean(scores), "sd": stdev(scores)}
    return {
        "train": list(TRAIN),
        "test": list(TEST),
        "steps": 80,
        "learning_rate": 0.1,
        "runs": runs,
        "summaries": summaries,
        "accepted": max(r["gradient_max_error"] for r in runs) < 1e-6
        and summaries["square"]["mean"] < summaries["linear"]["mean"],
    }
