"""Generate a standalone calibrated polynomial module from validated genomes."""

import json
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from ..core.semantic_ir import fingerprint
from .genome import execute, normal_form
from .portable import calibrate


def specialize(genome):
    p = normal_form(genome)
    if p.degree > 16:
        raise ValueError("Portable degree budget")
    coefficients = list(map(str, p.coefficients))
    if any(len(c) > 128 for c in coefficients):
        raise ValueError("Portable coefficient budget")
    examples = {}
    for x in ("-2", "-1/2", "0", "1", "3/2", "4"):
        value = execute(genome, x)["value"]
        if calibrate(x, coefficients) != Fraction(value):
            raise ArithmeticError("Portable result mismatch")
        examples[x] = value
    return {
        "coefficients": coefficients,
        "examples": examples,
        "genome": genome,
        "genome_id": fingerprint(genome),
    }


def generate(genome, directory):
    spec = specialize(genome)
    # Only trusted fixed code and canonical Fraction strings reach the Python module.
    module = Path(__file__).with_name("portable.py").read_text(encoding="utf8")
    spec["runtime_sha256"] = sha256(module.encode()).hexdigest()
    module += f"\nGENOME_ID = {spec['genome_id']!r}\n"
    module += f"\nCOEFFICIENTS = {spec['coefficients']!r}\n\ndef predict(value):\n    return calibrate(value, COEFFICIENTS)\n"
    files = {
        "calibration.py": module,
        "pyproject.toml": """[build-system]
requires = ["setuptools==78.1.0", "wheel==0.48.0"]
build-backend = "setuptools.build_meta"
[project]
name = "nabla-calibration"
version = "1.0.0"
requires-python = ">=3.10"
dependencies = []
[tool.setuptools]
py-modules = ["calibration"]
""",
        "requirements.lock": "# No runtime dependencies outside the standard library.\n",
        "test_calibration.py": """import unittest
from fractions import Fraction
from calibration import predict

class TestCalibration(unittest.TestCase):
    def test_vectors(self):
        for x, y in {!r}.items():
            self.assertEqual(predict(x), Fraction(y))
""".format(spec["examples"]),
        "benchmark.py": """from timeit import repeat
print(repeat("predict('1/2')", setup="from calibration import predict", number=1000, repeat=5))
""",
        "README.md": """# Exact scalar calibration

Install with `python -m pip install .`. Run `python -m unittest` and
`python benchmark.py` here. Use `from calibration import predict` then
`predict('1/2')`. Inputs must be trusted, reasonably sized rational strings
or integers. See lineage.json for exact coefficients and reproduction vectors.
Expansion preserves the polynomial, not the parent's intermediate size checks.
""",
        "LICENSE": Path(__file__).with_name("LICENSE.txt").read_text(encoding="utf8"),
    }
    spec["files"] = {
        path: sha256(text.encode()).hexdigest() for path, text in files.items()
    }
    files["lineage.json"] = json.dumps(spec, indent=2)
    directory = Path(directory)
    directory.mkdir()
    for name, text in files.items():
        (directory / name).write_bytes(text.encode())
    return spec
