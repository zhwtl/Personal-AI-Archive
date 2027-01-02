# PAI-38 integrated JCS adapter PoC

This isolated experiment composes existing experimental components rather than
creating another traversal:

1. PAI-37 C `validate_compact_lazy()` performs policy, type, Unicode, cycle and
   configured depth validation.
2. PAI-33 policy, external-normalizer, and output-contract exception concepts
   are retained; PAI-37 depth diagnostics are mapped into an integrated policy
   subclass.
3. Only after policy success is `rfc8785==0.1.4` called.
4. The returned object must be `bytes` and must strictly decode as UTF-8.
5. SHA-256 is computed only from the checked bytes, and a frozen result object
   containing those bytes and digest is returned only after all checks pass.

## Files

- `integrated_adapter.py`: thin end-to-end adapter and PoC result/error types.
- `run_integrated_poc.py`: PAI-33/PAI-37 regression suites, depth matrix,
  external RecursionError boundary, fault injection, and three-chain resources.
- `results.json`: per-case evidence.
- `requirements.lock`: pinned external wheel and hash.

## Reproduce on Windows

```powershell
$integratedVenv = Join-Path $env:TEMP "pai38-integrated-adapter-repro"
python -m venv $integratedVenv
& (Join-Path $integratedVenv "Scripts\python.exe") -m pip install --only-binary=:all: --require-hashes -r experiments/jcs-integrated-adapter-poc/requirements.lock
$env:PYTHONDONTWRITEBYTECODE = "1"
& (Join-Path $integratedVenv "Scripts\python.exe") experiments/jcs-integrated-adapter-poc/run_integrated_poc.py --output experiments/jcs-integrated-adapter-poc/results.json
```

Input construction is outside `tracemalloc` tracing. Timing is a median of five
warmed calls. The harness never changes Python's recursion limit. The PAI-33
reference chain in the resource comparison adds UTF-8 encoding and SHA-256
outside that prototype so normalization-plus-digest timing is comparable.

No production code, schema, dependency, test, OD, or governance decision is
modified or approved.
