# PAI-34 JCS container-boundary study

This directory contains isolated experiments for cycle detection, maximum
container depth, and full-chain recursion behavior with `rfc8785==0.1.4`.
Nothing here is imported by production code or approves a production depth.

## Files

- `candidates.py`: an explicit-stack validator and a recursive bounded validator;
  both permit acyclic shared references and reject only objects active on the
  current traversal path.
- `run_boundaries.py`: actual probes for required depths, exact observed
  boundaries, cycle/DAG cases, and the full validation-plus-normalization chain.
- `results.json`: recorded per-case output. No value in this directory changes
  `sys.getrecursionlimit()`.
- `requirements.lock`: the only third-party wheel and its SHA-256.

## Reproduce on Windows

Use a fresh virtual environment outside the repository:

```powershell
$boundaryVenv = Join-Path $env:TEMP "pai34-jcs-container-boundaries-repro"
python -m venv $boundaryVenv
& (Join-Path $boundaryVenv "Scripts\python.exe") -m pip install --only-binary=:all: --require-hashes -r experiments/jcs-container-boundaries/requirements.lock
$env:PYTHONDONTWRITEBYTECODE = "1"
& (Join-Path $boundaryVenv "Scripts\python.exe") experiments/jcs-container-boundaries/run_boundaries.py --output experiments/jcs-container-boundaries/results.json
```

The harness is offline after installation. Exact recursion thresholds are
observations for its Python version, platform, library, and call stack; they
are not portable security constants.

## Candidates

- A validates with an explicit stack but has no depth limit. It detects cycles,
  yet the full chain still fails inside the recursive external serializer.
- B keeps a recursive validator, adds active-path cycle tracking and an explicit
  depth cap, then calls the external serializer.
- C combines the explicit-stack validator with an explicit depth cap before
  calling the external serializer. The tested caps are illustrative only.

All cap decisions, error names, and any production implementation remain
unapproved.
