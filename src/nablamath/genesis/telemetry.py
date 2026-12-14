"""Deterministic timeline and movement diagnostics for virtual environments."""

import itertools
from math import fsum, isfinite
from random import Random

from ..calc.receipt import receipt


def scalar(value):
    if (
        type(value) not in (float, int)
        or not -1e8 <= value <= 1e8
        or not isfinite(value)
    ):
        raise ValueError("Expected bounded finite scalar")
    return float(value)


def motion(samples, origin):
    """Integrate recorded speed by trapezoids, report discrepancy in scene units.

    Both environments expose x/z, speed and distance. Neither the meaning of
    distance nor scene units are inferred to be physically interchangeable.
    """
    if (
        origin not in ("Flight-Simulator", "Snowy")
        or type(samples) != list
        or not 2 <= len(samples) <= 4096
    ):
        raise ValueError("Invalid telemetry")
    rows = []
    for frame in samples:
        fields = ["time", "speed", "distance"]
        if type(frame) != dict or not set(fields) <= frame.keys():
            raise ValueError("Missing frame fields")
        t, v, d = map(scalar, [frame[k] for k in fields])
        if v < 0 or d < 0 or (rows and (t <= rows[-1][0] or d < rows[-1][2])):
            raise ValueError("Invalid trajectory")
        rows.append((t, v, d))
    estimated = fsum(
        (b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in itertools.pairwise(rows)
    )
    recorded = rows[-1][2] - rows[0][2]
    return receipt(
        "genesis.motion",
        {"origin": origin, "rows": rows},
        {
            "integrated_speed": estimated,
            "distance_delta": recorded,
            "discrepancy": estimated - recorded,
            "units": "scene units",
        },
    )


def timeline(show, times):
    """Sample PyroWorks-style virtual visual events on half-open intervals."""
    if (
        type(show) != dict
        or type(show.get("seed")) != int
        or not 0 <= show["seed"] < 2**32
    ):
        raise ValueError("Expected seeded show")
    events = show.get("events")
    if (
        type(events) != list
        or len(events) > 128
        or type(times) != list
        or not 1 <= len(times) <= 256
    ):
        raise ValueError("Timeline budget")
    rng = Random(show["seed"])
    tracks = {}
    for event in events:
        if (
            type(event) != dict
            or not {"id", "time", "duration", "intensity", "x", "y"} <= event.keys()
        ):
            raise ValueError("Incomplete visual event")
        key = event["id"]
        if type(key) != str or not 1 <= len(key) <= 64 or key in tracks:
            raise ValueError("Ambiguous event id")
        t, d, v, x, y = (
            scalar(event[k]) for k in ("time", "duration", "intensity", "x", "y")
        )
        if not (
            0 <= t <= 60 and 0 < d <= 60 and 0 <= v <= 1 and 0 <= x <= 1 and 0 <= y <= 1
        ):
            raise ValueError("Invalid visual parameters")
        tracks[key] = (t, d, v, x, y, rng.random())
    frames = []
    for time in times:
        now = scalar(time)
        active = []
        for key, (t, d, v, x, y, phase) in tracks.items():
            if t <= now < t + d:
                fraction = (now - t) / d
                active.append(
                    {
                        "id": key,
                        "x": x,
                        "y": y,
                        "opacity": v * (1 - fraction),
                        "phase": (phase + fraction) % 1,
                    }
                )
        frames.append({"time": now, "active": active})
    return receipt(
        "genesis.timeline",
        {"tracks": tracks, "seed": show["seed"], "times": times},
        frames,
    )
