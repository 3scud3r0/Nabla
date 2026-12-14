"""Synthetic force measurements, model selection and invariant-aware rollout."""

from fractions import Fraction as Q
from random import Random

from ..discovery.hypothesis import Observation, ObservationSet
from ..discovery.symbolic_regression import fit_and_evaluate
from .genome import compose, execute, rational

DEFAULT = {"position": 1, "momentum": 0, "mass": 1, "spring": 2, "step": "1/10"}


def oscillator(parameters, steps):
    """Omega quadratic Hamiltonian input, solved by exact implicit midpoint."""
    if (
        type(parameters) != dict
        or parameters.keys() != DEFAULT.keys()
        or type(steps) != int
        or not 1 <= steps <= 64
    ):
        raise ValueError("Invalid oscillator or step budget")
    q, p, m, k, h = (rational(parameters[key]) for key in DEFAULT)
    if not (0 < m <= 10 and 0 < k <= 10 and 0 < h <= 1 and max(abs(q), abs(p)) <= 10):
        raise ValueError("Outside physical domain")
    ratio = h * h * k / (4 * m)
    for _ in range(steps + 1):
        yield q, p, p * p / (2 * m) + k * q * q / 2
        q, p = (
            ((1 - ratio) * q + h * p / m) / (1 + ratio),
            ((1 - ratio) * p - h * k * q) / (1 + ratio),
        )


def discover(seed):
    rng = Random(seed)

    def observe(position, role):
        states = list(oscillator({**DEFAULT, "position": position}, 14))
        rows = []
        for q, p, _ in states:
            # Position channel quantization and bounded independent force sensor noise.
            x = round(q, 3)
            force = round(-DEFAULT["spring"] * q, 3) + Q(rng.randint(-5, 5), 1000)
            rows.append(Observation(x, force, Q(7, 1000)))
        return ObservationSet(
            tuple(rows), "synthetic midpoint trajectory " + str(position), role
        ), states

    calibration, states = observe(1, "calibration")
    holdout, _ = observe(3, "holdout")
    report, model = fit_and_evaluate(
        calibration, holdout, max_degree=2, complexity_penalty="1/10000"
    )

    def error(predict):
        return float(
            sum((predict(o.x) - o.y) ** 2 for o in holdout.observations)
            / len(holdout.observations)
        )

    mean = sum(o.y for o in calibration.observations) / len(calibration.observations)
    mse = error(model.predict)
    baseline = error(lambda x: mean)
    drift = max(abs(e - states[0][2]) for _, _, e in states)
    return {
        "report": report,
        "holdout_mse": mse,
        "constant_mse": baseline,
        "energy_drift": str(drift),
        "accepted": drift == 0 and mse < baseline and mse < 0.001,
    }


def rollout(discovery):
    """Snap fitted force to a small rational lattice, then test on new initial data."""
    chosen = discovery["report"]["candidates"][0]
    if chosen["degree"] != 1:
        return {"accepted": False, "reason": "linear model required"}
    bias, slope = map(Q, chosen["coefficients"])
    inferred = -slope.limit_denominator(8)
    genome = compose({"atom": "evaluate", "coefficients": [0, str(-inferred)]})
    params = {**DEFAULT, "position": -2, "momentum": 1}
    truth = list(oscillator(params, 24))
    predicted = list(oscillator({**params, "spring": str(inferred)}, 24))
    h = Q(params["step"])
    q, p = truth[0][:2]
    baseline = []
    for _ in truth:
        baseline.append(q)
        q, p = q + h * p, p + h * (bias + slope * q)
    errors = [float(abs(a[0] - b[0])) for a, b in zip(truth, predicted)]
    euler = [float(abs(a[0] - b)) for a, b in zip(truth, baseline)]
    trace = execute(genome, params["position"])
    return {
        "genome": genome,
        "trace": trace,
        "midpoint_errors": errors,
        "euler_errors": euler,
        "accepted": discovery["accepted"]
        and max(errors) < 1e-5
        and sum(errors) < sum(euler)
        and Q(trace["value"]) == -params["spring"] * params["position"],
    }
