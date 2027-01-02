# PAI-37 JCS frame-layout optimization PoC

This isolated experiment starts from PAI-36's framed traversal and measures:

- a one-push reference from PAI-34/35;
- A, the current PAI-36 five-field `_Frame` with eager full paths;
- B, specialized compact slots frames that still build full paths eagerly;
- C, compact frames that construct full error paths only when rejecting.

No variant changes scalar/container policy, depth counting, active-path cycle
detection, logical expansion of shared references, or production files.

## Files

- `optimized_validators.py`: actual B and C validators plus guarded wrappers.
- `optimized_instrumentation.py`: separate B/C counting mirrors; counters do not
  affect timing or memory measurements.
- `run_layout_poc.py`: 31-scenario correctness, timing, peak-allocation and stack
  comparison across the reference, A, B and C.
- `results.json`: per-case data, including full baseline UTF-8 hex bytes and
  SHA-256 for every accepted output.
- `requirements.lock`: pinned external wheel and hash.

## Reproduce on Windows

```powershell
$layoutVenv = Join-Path $env:TEMP "pai37-jcs-frame-layout-repro"
python -m venv $layoutVenv
& (Join-Path $layoutVenv "Scripts\python.exe") -m pip install --only-binary=:all: --require-hashes -r experiments/jcs-frame-layout-optimization/requirements.lock
$env:PYTHONDONTWRITEBYTECODE = "1"
& (Join-Path $layoutVenv "Scripts\python.exe") experiments/jcs-frame-layout-optimization/run_layout_poc.py --output experiments/jcs-frame-layout-optimization/results.json
```

Timing is a median of five calls after warm-up. Peak memory is the `tracemalloc`
Python allocation peak for one call with the input constructed before tracing.
Interpretation is limited to the recorded CPython/Windows environment. The
harness never changes Python's recursion limit.
