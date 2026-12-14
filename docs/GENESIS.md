# Genesis research notebook

This increment works on the existing Nabla calculation catalog and keeps the
`nablamath` import path. It implements six bounded studies. See the
[migration ledger](MIGRATION_LEDGER.md) for the larger integration contract and
[acceptance report](GENESIS_ACCEPTANCE.md) for the release decision.

## Reproduce from the repository root

Use Python 3.12.14 on Linux x86-64 to replay the checked-in measurements byte
for byte. Generate a fresh report on other runtimes. The base package requires
only Python. Research and formal extras enable the numerical and SMT checks.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test,research,formal]'
python -m pytest -q tests/test_genesis.py
mkdir -p .nabla
nabla genesis catalog
nabla genesis compose examples/genesis.json 3/2
nabla genesis experiment .nabla/run.json --seed 42
nabla genesis replay .nabla/run.json
nabla genesis studio .nabla/run.json .nabla/studio.html
nabla genesis benchmark
nabla genesis package .nabla/run.json .nabla/calibration
```

Use new destinations on successive runs. Open the HTML locally to explore
counterexamples, activations, simulation frames, the evidence graph and raw
receipts. Exported JSON is accepted by the same replay command. A successful
experiment command records outcomes including rejected hypotheses. Inspect
the per-study `accepted` flags. A nonzero exit indicates an execution or
verification error. Use Ctrl-C to cancel a synchronous run.

### Independent descendant

```sh
D=$(mktemp -d)
python -m pip wheel --no-deps -w "$D" .nabla/calibration
cp .nabla/calibration/test_calibration.py .nabla/calibration/benchmark.py "$D"
cd "$D"
python -m venv env
env/bin/python -m pip install --no-index ./*.whl
env/bin/python -m unittest
env/bin/python -I benchmark.py
env/bin/python -I -c "from calibration import predict; print(predict('3/2'))"
```

The last command returns 35/4. Building uses the pinned setuptools and wheel
versions with access to a package index or a prepared cache. Installation and
evaluation work offline. The generated source records its genome, source hash,
license, file digests and independent test vectors. For a new specialization
use a new project name/version before distribution. The generated module
exposes GENOME_ID. A new protocol version is required to change the meaning of
a step. Keep prior manifests and receipts alongside new outputs. No release,
publishing or deployment is performed.

## Architecture and SDK

```python
from nablamath.genesis import compose, execute, normal_form, experiment, replay
from nablamath.genesis.bridges import verify_synthesis
g = compose({"atom": "evaluate", "coefficients": [2, 3, 1]})
assert execute(g, "3/2")["value"] == "35/4"
assert normal_form(g).degree == 2
assert verify_synthesis(g)["equivalent"]  # optional Z3
assert replay(experiment(42))["accepted"]
```

* [Genome v1](../protocol/schema/genesis-genome-v1.json) is a linear graph.
  The output rational feeds the next step. Coefficients are in ascending
  powers. The derivative atom evaluates the derivative of its own polynomial.
  Use JSON integers or strings like "-1/2". Decimal literals are refused.
  Expansion by polynomial Horner composition permits semantic comparison.
  Substitution changes one step and requires renewed verification. Normal
  forms preserve mathematical values, not intermediate resource costs.
* The session parses an exact expression. The compiler lowers to topological
  SSA. Results must agree with polynomial evaluation and receipt values.
  `nabla genesis compile file.json` lifts a small integer subset of
  `procedural.arithmetic/1` to rational semantics. It makes no bitwise
  float64 claim. `bridges.godel` emits one-variable terms. The optional
  NumPy batch backend bounds integer intermediate magnitudes below 2^53.
* `experiment` creates six catalog observation receipts and content-addressed
  knowledge objects, with A → E and B → F edges. Save each report separately.
  Replay checks the receipt hashes, re-executes the fixed evaluator and
  compares the complete graph, measurements and contracts. The application
  recreates reports at the experiment layer. The individual observation
  receipts remain non-replayable. A digest identifies bytes and does not
  authenticate the author.
* The evidence contains runtime and package source hashes. Strict replay can
  reject equivalent results after a runtime, source or numerical library
  change. Preserve the producing checkout and environment. Timing samples
  are kept outside the deterministic graph.

## Scientific interpretation

| Study | Procedure and acceptance contract |
| --- | --- |
| A | Enumerate 147 integer quadratics. Reject on the first failed example. Check the winner against the product (x+1)(x+2) by domain-aware normalization and 65 half-integer challenges. The optional SMT check searches for a real counterexample. |
| B | Integrate q'=p/m and p'=-kq by implicit midpoint. Quantize position and force to thousandths and add seeded uniform discrete force noise in [-0.005,0.005]. Fit degrees 0–2 on 15 observations using exact least squares with a 0.0001 complexity penalty. Compare on 15 points from a different initial state. Require zero sampled energy drift and MSE below both 0.001 and the calibration mean predictor. |
| C | Learn x² on nine grid points. Test at eight midpoints. Train an affine model and two width-two networks with tanh or square activations. Compare three seeds, 80 equal full-batch updates, finite differences at initialization, hidden activations and retention after shifting labels by 0.25. The square activation encodes a strong prior. |
| D | Choose one of four deterministic cellular rules. Query a central cell with a chosen neighborhood to minimize worst-case ambiguity. Stop at a unique rule or four probes. Display ten periodic 16 by 16 states from seeded grammar output. |
| E | Specialize the A genome to exact Horner evaluation, compare six rational examples and separately build, install and test its wheel. |
| F | Use B's selected force slope rounded to denominator at most eight, a zero-intercept prior and midpoint integration on a new initial state. Require correct initial force, lower summed position error than fitted Euler and peak error under 0.00001. The reference is a discrete model. This comparison combines two changes and cannot isolate their individual effects. |

## Security boundary and rollback

Inputs are data. The experiment controller owns the references, split, grammar,
seed range, evaluation limits and decision rules. Programs have no instructions
for I/O, networking, dynamic imports or modifying policy. The CLI reads at most
1 MiB of UTF-8 JSON, uses fresh output files and never runs upstream source.
Choose trusted local files and directories. Python library calls assume trusted
callers. These constraints offer no sandbox for arbitrary Python, native code,
external plugins or hostile operating systems. Do not execute upstream programs
through this interface. Offline HTML has no remote dependencies. Inspect any
third-party HTML in isolation.

No database or previous receipt migration is required. To roll back, install
the prior reviewed wheel or return to the pinned baseline in a clean checkout.
Keep evidence files and generated projects separate. Existing programs should
continue to use their prior `nablamath` APIs.

## Additional bridges

- `nablamath.genesis.omega.omega(text)` accepts at most 32 terminated scalar
  statements and 4 KiB of source. Use the research extra. Polynomial IR is
  evaluated through SymPy objects built directly from arithmetic instructions.
  Parameters, loss, gradients, non-increasing rational steps, identity checks
  and guarded rewrites cover Omega's first scalar example. Matrix, tensor,
  procedural and full compiler semantics are outside this fragment.
- `preserve(report, directory)` returns the root object ID of a verified
  snapshot. `restore(directory, identifier)` checks stored objects, edges,
  source identity and replay. Use trusted local storage. `episodes(report)`
  produces the D trace in Evoloop episode form.
- `bridges.implication` reduces bounded propositional implication to a
  catalog SAT receipt. `bridges.midline` checks a single guarded GeoForge
  proof shape. The Lean lemmas live in `lean/NablaMath/Genesis.lean`.
- `telemetry.motion` accepts 2–4096 time-stamped speed and distance samples
  from Snowy or Flight-Simulator. It reports trapezoidal discrepancy in scene
  units. `telemetry.timeline` samples at most 128 virtual PyroWorks-style
  visual events at up to 256 times. No asset renderer or external engine runs.
- `learning.intervene` accepts Neuralis-style hidden ablation and scaling
  requests on the two-unit models. C stores ablation errors and refuses
  adaptation when retained training probes regress. These are model
  interventions with no causal claim about the external world.
