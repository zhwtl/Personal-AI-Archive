# PAI-35 JCS depth requirements and resource study

This directory is an isolated measurement of current data shapes and the
resource cost of the PAI-34 candidate-C validator. It does not select a
production depth, node limit, or byte limit.

## Files

- `traversal_metrics.py` mirrors candidate C while counting visited nodes,
  container types/width/depth, and the maximum traversal-stack length.
- `run_depth_requirements.py` surveys repository fixtures, measures validation,
  external normalization and the combined call chain, and tests illustrative
  caps on nested lists.
- `results.json` contains the recorded per-case data and timing/memory values.
- `requirements.lock` pins the only external wheel and its hash.

## Reproduce on Windows

```powershell
$depthVenv = Join-Path $env:TEMP "pai35-jcs-depth-requirements-repro"
python -m venv $depthVenv
& (Join-Path $depthVenv "Scripts\python.exe") -m pip install --only-binary=:all: --require-hashes -r experiments/jcs-depth-requirements/requirements.lock
$env:PYTHONDONTWRITEBYTECODE = "1"
& (Join-Path $depthVenv "Scripts\python.exe") experiments/jcs-depth-requirements/run_depth_requirements.py --output experiments/jcs-depth-requirements/results.json
```

The harness is offline after installation. It never changes Python's recursion
limit. Timing is a same-machine median; peak memory is `tracemalloc` Python
traced memory for one call with the input built before tracing starts. These are
relative resource observations, not production budgets or capacity guarantees.

## Data classification

- Real business Manifest samples: none found in this repository.
- Ordinary synthetic test fixtures: generated from `tests/schema_cases.py` and
  its callers.
- Design illustrations: five explicitly non-record JSON blocks in docs/20.
- Resource stress objects: generated only by this experiment and excluded from
  business-sample statistics.
