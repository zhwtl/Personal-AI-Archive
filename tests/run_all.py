#!/usr/bin/env python3
"""Run Draft 2020-12 shape tests and independent archive-rule tests."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def run_schema_checks() -> dict:
    pwsh = shutil.which("pwsh")
    if not pwsh:
        raise RuntimeError("PowerShell 7 with JsonSchema.Net is required for schema checks")
    cases = subprocess.run(
        [sys.executable, str(ROOT / "tests" / "schema_cases.py")],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    with tempfile.TemporaryDirectory(prefix="pai-schema-tests-") as directory:
        cases_file = Path(directory) / "cases.json"
        cases_file.write_text(cases, encoding="utf-8")
        completed = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-File",
                str(ROOT / "tests" / "validate_with_jsonschema_net.ps1"),
                "-CasesFile",
                str(cases_file),
                "-SchemaDirectory",
                str(ROOT / "schemas" / "draft"),
            ],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    # The helper emits one compact JSON object as its only stdout line.
    return json.loads(completed.stdout.strip().splitlines()[-1])


def main() -> int:
    schema = run_schema_checks()
    print(f"Draft 2020-12 metaschema checks: {schema['metaschema_passed']}/{schema['metaschema_total']} passed")
    print(f"Schema positive/negative samples: {schema['sample_passed']}/{schema['sample_total']} passed")
    for failure in schema["failures"]:
        print(f"FAIL {failure}")

    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    total = schema["metaschema_total"] + schema["sample_total"] + result.testsRun
    passed = schema["metaschema_passed"] + schema["sample_passed"] + result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)
    print(f"Independent archive-rule tests: {result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)}/{result.testsRun} passed")
    print(f"TOTAL: {passed}/{total} passed; failures={len(schema['failures']) + len(result.failures)}; errors={len(result.errors)}; skipped={len(result.skipped)}")
    return 0 if not schema["failures"] and result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
