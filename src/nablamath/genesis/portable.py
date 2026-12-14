"""Exact scalar calibration runtime. Only the Python standard library is required."""

from fractions import Fraction


def calibrate(value, coefficients):
    """Evaluate a low-to-high coefficient vector by Horner's rule."""
    if isinstance(value, (float, bool)):
        raise TypeError("Use an exact rational")
    x = Fraction(value)
    y = Fraction()
    for coefficient in reversed(coefficients):
        y = y * x + Fraction(coefficient)
    return y
