# PAI-31 RFC 8785 JCS differential PoC

This directory is an isolated experiment. It does not change PAI production
code, Manifest input rules, digest exclusions, or dependency declarations.

## Recorded candidate

- Package: `rfc8785==0.1.4`, pure Python wheel
- Wheel SHA-256: `520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48`
- Official source: <https://github.com/trailofbits/rfc8785.py>, tag `v0.1.4`
- Runtime dependencies declared by the wheel: none

The lock file contains the exact package version and wheel hash. The dependency
was installed only in a temporary virtual environment outside the repository.

## Reproduce on Windows

Create a fresh environment outside the repository, install the pinned wheel,
then run the standard-library harness with the project root as the working
directory:

```powershell
$pocVenv = Join-Path $env:TEMP "pai31-jcs-poc-repro"
python -m venv $pocVenv
& (Join-Path $pocVenv "Scripts\python.exe") -m pip install --only-binary=:all: -r experiments/jcs-poc/requirements.lock
$env:PYTHONDONTWRITEBYTECODE = "1"
& (Join-Path $pocVenv "Scripts\python.exe") experiments/jcs-poc/run_poc.py --output experiments/jcs-poc/results.json
```

Installing the wheel needs a package source or a previously downloaded wheel.
After installation, the harness is offline: it reads only repository files and
does not make network calls. Omitting `--output` prints the JSON result instead.

## Scope of the harness

The harness imports `tools/archive_rules.py` read-only and compares its current
`jcs_canonicalize()` output with `rfc8785.dumps()`. It runs:

1. designed PAI-allowed structures, Unicode, key-order and integer cases;
2. exhaustive control-character and deterministic generated differential cases;
3. PAI-rejected numeric and type cases, recording both implementations;
4. six public reference vectors from the official `rfc8785.py` v0.1.4 tests;
5. the RFC/upstream IEEE-754 serialization examples;
6. a representative Manifest digest calculation without changing the producer;
7. a same-process microbenchmark, reported only as an environment-specific observation.

The committed `results.json` is the recorded run. It is experimental output,
not a production compatibility guarantee.
