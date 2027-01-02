# PAI-33 JCS adapter isolation PoC

This directory is an experimental prototype around the already-approved research
candidate `rfc8785==0.1.4`. Nothing here is imported by PAI production code.

## Files

- `adapter.py` contains the recursive PAI input guard, external-library call,
  output checks, and structured exception classes.
- `run_adapter_poc.py` imports the PAI-31 case generators read-only, runs all
  required differential cases, and adds nested-invalid, surrogate, tuple-parity,
  and fault-injection cases.
- `results.json` is the recorded per-case output.
- `requirements.lock` pins the only third-party wheel and its SHA-256.

## Reproduce on Windows

Create a fresh virtual environment outside the repository and install the pinned
wheel:

```powershell
$adapterVenv = Join-Path $env:TEMP "pai33-jcs-adapter-poc-repro"
python -m venv $adapterVenv
& (Join-Path $adapterVenv "Scripts\python.exe") -m pip install --only-binary=:all: --require-hashes -r experiments/jcs-adapter-poc/requirements.lock
$env:PYTHONDONTWRITEBYTECODE = "1"
& (Join-Path $adapterVenv "Scripts\python.exe") experiments/jcs-adapter-poc/run_adapter_poc.py --output experiments/jcs-adapter-poc/results.json
```

Package installation requires a source or pre-downloaded wheel. The harness is
offline after installation and reads only repository files.

## Prototype behavior

`JcsAdapter.canonicalize()` first validates the complete tree against the PAI
Manifest JCS policy, then calls the external normalizer, then checks its output
is UTF-8 bytes. Invalid input never receives a default or empty result.

The three error stages are intentionally distinct:

1. `PaiInputPolicyError` is an `ArchiveRuleError` raised before the external
   library is called.
2. `ExternalNormalizerError` preserves the original external exception type
   and message after PAI validation has succeeded.
3. `AdapterContractError` reports an adapter output-contract violation such as
   a non-`bytes` result or invalid UTF-8.

The harness also records two unresolved Python-container boundaries outside an
acyclic JSON tree: a self-referential list and 1500 nested lists. Both the
legacy function and this prototype currently raise raw `RecursionError` during
prevalidation/serialization. The prototype does not invent a production depth
limit or silently normalize those cases.

This isolated result does not modify `tools/archive_rules.py`, schemas, formal
dependencies, approved design decisions, or any OD status.
