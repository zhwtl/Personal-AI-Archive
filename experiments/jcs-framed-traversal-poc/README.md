# PAI-36 framed JCS traversal PoC

This isolated experiment compares PAI-34/35 candidate C (A: push every child
at entry) with a framed explicit stack (B: store one iterator/index per active
container and advance one child at a time). It approves no production change,
depth, node budget, or byte budget.

## Files

- `framed_validator.py`: actual framed validator B and its guarded
  normalization wrapper.
- `instrumentation.py`: separate instrumented A/B mirrors used only for stack,
  active-path and node metrics.
- `run_framed_poc.py`: correctness, output, timing and memory comparison.
- `results.json`: all 26 cases, including complete canonical UTF-8 hex for every
  accepted baseline result and SHA-256 values.
- `requirements.lock`: the only third-party wheel and its hash.

## Reproduce on Windows

```powershell
$framedVenv = Join-Path $env:TEMP "pai36-jcs-framed-traversal-repro"
python -m venv $framedVenv
& (Join-Path $framedVenv "Scripts\python.exe") -m pip install --only-binary=:all: --require-hashes -r experiments/jcs-framed-traversal-poc/requirements.lock
$env:PYTHONDONTWRITEBYTECODE = "1"
& (Join-Path $framedVenv "Scripts\python.exe") experiments/jcs-framed-traversal-poc/run_framed_poc.py --output experiments/jcs-framed-traversal-poc/results.json
```

Timing is a median of five calls after warm-up. Peak memory is the Python
`tracemalloc` allocation peak for one call; input construction and resident input
memory are outside tracing. Instrumented mirrors do not contribute to timing or
memory measurements. Python's recursion limit is never changed.

B's dictionary frame uses `iter(value.items())` and advances with `next()`. It
does not create `list(value.items())`, a reversed list, or any other temporary
allocation proportional to dictionary width. A list/tuple frame stores only an
integer next index.
