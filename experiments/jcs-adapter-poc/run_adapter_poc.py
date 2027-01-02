#!/usr/bin/env python3
"""Differential and fault-injection tests for the PAI JCS adapter prototype."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
import platform
from pathlib import Path
import sys
from typing import Any, Callable

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))

import archive_rules as legacy  # noqa: E402
import rfc8785  # noqa: E402
from adapter import (  # noqa: E402
    AdapterContractError,
    ExternalNormalizerError,
    JcsAdapter,
    PaiInputPolicyError,
)


BASELINE_COMMIT = "ac15fa6c6a32e9224c3e29663eb0aa6874f9b4fe"


def load_pai31_cases():
    path = ROOT / "experiments" / "jcs-poc" / "run_poc.py"
    spec = importlib.util.spec_from_file_location("pai31_jcs_cases", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load PAI-31 case generator: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PAI31 = load_pai31_cases()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def exception_record(exc: BaseException) -> dict[str, Any]:
    record: dict[str, Any] = {
        "type": type(exc).__name__,
        "message": str(exc),
    }
    if hasattr(exc, "stage"):
        record.update(exc.diagnostic())
    if isinstance(exc, legacy.ArchiveRuleError):
        record["is_archive_rule_error"] = True
    return record


def attempt_legacy(value: Any) -> dict[str, Any]:
    try:
        text = legacy.jcs_canonicalize(value)
        data = text.encode("utf-8")
    except Exception as exc:
        return {"accepted": False, "error": exception_record(exc)}
    return {
        "accepted": True,
        "canonical_utf8_hex": data.hex(),
        "sha256": sha256(data),
    }


def attempt_adapter(adapter: JcsAdapter, value: Any) -> dict[str, Any]:
    try:
        text = adapter.canonicalize(value)
        data = text.encode("utf-8")
    except Exception as exc:
        return {"accepted": False, "error": exception_record(exc)}
    return {
        "accepted": True,
        "canonical_utf8_hex": data.hex(),
        "sha256": sha256(data),
    }


class SpyNormalizer:
    def __init__(self, delegate: Callable[[Any], bytes] = rfc8785.dumps) -> None:
        self.delegate = delegate
        self.calls = 0

    def __call__(self, value: Any) -> bytes:
        self.calls += 1
        return self.delegate(value)


def allowed_row(case_id: str, value: Any) -> dict[str, Any]:
    expected = attempt_legacy(value)
    spy = SpyNormalizer()
    actual = attempt_adapter(JcsAdapter(spy), value)
    checks = {
        "legacy_accepts": expected["accepted"],
        "adapter_accepts": actual["accepted"],
        "canonical_string_equal": (
            expected.get("canonical_utf8_hex") == actual.get("canonical_utf8_hex")
            if expected["accepted"] and actual["accepted"]
            else False
        ),
        "canonical_utf8_equal": expected.get("canonical_utf8_hex") == actual.get("canonical_utf8_hex"),
        "sha256_equal": expected.get("sha256") == actual.get("sha256"),
        "normalizer_called_once": spy.calls == 1,
    }
    return {
        "id": case_id,
        "legacy": expected,
        "adapter": actual,
        "normalizer_calls": spy.calls,
        "checks": checks,
        "passed": all(checks.values()),
    }


def run_pai31_allowed() -> dict[str, Any]:
    rows = [allowed_row(case_id, value) for case_id, value in PAI31.designed_allowed_cases()]
    return summarize(rows)


def run_parity_extensions() -> dict[str, Any]:
    cases = [
        ("parity/empty-tuple", ()),
        ("parity/mixed-tuple", ("a", 1, True, None)),
        ("parity/nested-tuple", {"x": (None, True, [2**53 - 1, -(2**53 - 1)])}),
    ]
    return summarize([allowed_row(case_id, value) for case_id, value in cases])


def policy_rejection_row(
    case_id: str,
    value: Any,
    *,
    expected_code: str | None = None,
    expected_path: str | None = None,
) -> dict[str, Any]:
    old = attempt_legacy(value)
    spy = SpyNormalizer()
    new = attempt_adapter(JcsAdapter(spy), value)
    error = new.get("error", {})
    checks = {
        "legacy_rejects": not old["accepted"],
        "adapter_rejects": not new["accepted"],
        "policy_stage": error.get("stage") == "pai_input_policy",
        "policy_exception": error.get("type") == "PaiInputPolicyError",
        "archive_rule_error_type": error.get("is_archive_rule_error") is True,
        "external_not_called": spy.calls == 0,
        "code_matches": expected_code is None or error.get("code") == expected_code,
        "path_matches": expected_path is None or error.get("path") == expected_path,
    }
    return {
        "id": case_id,
        "legacy": old,
        "adapter": new,
        "normalizer_calls": spy.calls,
        "checks": checks,
        "passed": all(checks.values()),
    }


NESTED_INVALID_CASES = (
    ("nested/float-after-valid", {"outer": [0, {"bad": 1.5}]}, "JCS_FLOAT_FORBIDDEN", '$["outer"][1]["bad"]'),
    ("nested/integer-after-valid", {"outer": [{"good": 1}, 2**53]}, "JCS_INTEGER_OUT_OF_RANGE", '$["outer"][1]'),
    ("nested/non-string-key", {"outer": [{1: "x"}]}, "JCS_OBJECT_KEY_NOT_STRING", '$["outer"][0]'),
    ("nested/set", {"outer": [{"bad": {1, 2}}]}, "JCS_UNSUPPORTED_TYPE", '$["outer"][0]["bad"]'),
    ("nested/decimal", {"outer": [{"bad": PAI31.Decimal("1.1")}]}, "JCS_UNSUPPORTED_TYPE", '$["outer"][0]["bad"]'),
    ("nested/lone-surrogate-value", {"outer": [{"bad": "\ud800"}]}, "JCS_STRING_INVALID_UNICODE", '$["outer"][0]["bad"]'),
    ("nested/lone-surrogate-key", {"outer": [{"\udc00": 1}]}, "JCS_STRING_INVALID_UNICODE", '$["outer"][0]["\\udc00"]'),
)


def run_pai31_rejected() -> dict[str, Any]:
    rows = [policy_rejection_row(case_id, value) for case_id, value in PAI31.designed_rejected_cases()]
    return summarize(rows)


def run_nested_invalid() -> dict[str, Any]:
    rows = [
        policy_rejection_row(case_id, value, expected_code=code, expected_path=path)
        for case_id, value, code, path in NESTED_INVALID_CASES
    ]
    return summarize(rows)


SURROGATE_CASES = (
    ("surrogate/high-as-root-value", "\ud800", "JCS_STRING_INVALID_UNICODE", "$"),
    ("surrogate/low-as-root-value", "\udc00", "JCS_STRING_INVALID_UNICODE", "$"),
    ("surrogate/high-as-root-key", {"\ud800": 1}, "JCS_STRING_INVALID_UNICODE", '$["\\ud800"]'),
    ("surrogate/low-as-root-key", {"\udc00": 1}, "JCS_STRING_INVALID_UNICODE", '$["\\udc00"]'),
    ("surrogate/high-inside-tuple", ("ok", {"x": "\ud800"}), "JCS_STRING_INVALID_UNICODE", '$[1]["x"]'),
    ("surrogate/low-inside-nested-dict", {"x": [{"\udc00": "ok"}]}, "JCS_STRING_INVALID_UNICODE", '$["x"][0]["\\udc00"]'),
)


def run_surrogate_matrix() -> dict[str, Any]:
    rows = [
        policy_rejection_row(case_id, value, expected_code=code, expected_path=path)
        for case_id, value, code, path in SURROGATE_CASES
    ]
    return summarize(rows)


def raising(exc: BaseException) -> Callable[[Any], bytes]:
    def normalizer(_: Any) -> bytes:
        raise exc

    return normalizer


def returning(value: Any) -> Callable[[Any], bytes]:
    def normalizer(_: Any) -> bytes:
        return value

    return normalizer


def fault_row(case_id: str, normalizer: Callable[[Any], bytes], expected_stage: str, expected_code: str, original_type: str | None) -> dict[str, Any]:
    spy = SpyNormalizer(normalizer)
    result = attempt_adapter(JcsAdapter(spy), {"valid": [1, True, None]})
    error = result.get("error", {})
    checks = {
        "adapter_raises": not result["accepted"],
        "stage_matches": error.get("stage") == expected_stage,
        "code_matches": error.get("code") == expected_code,
        "original_type_matches": error.get("original_type") == original_type,
        "original_message_preserved": original_type is None or bool(error.get("original_message")),
        "normalizer_called_once": spy.calls == 1,
    }
    return {
        "id": case_id,
        "result": result,
        "normalizer_calls": spy.calls,
        "checks": checks,
        "passed": all(checks.values()),
    }


def run_fault_injection() -> dict[str, Any]:
    injected_unicode = UnicodeEncodeError("utf-8", "\ud800", 0, 1, "injected external failure")
    rows = [
        fault_row(
            "fault/external-canonicalization-error",
            raising(rfc8785.CanonicalizationError("injected documented rejection")),
            "external_rfc8785",
            "JCS_EXTERNAL_CANONICALIZATION_REJECTED",
            "CanonicalizationError",
        ),
        fault_row(
            "fault/external-raw-unicode-error",
            raising(injected_unicode),
            "external_rfc8785",
            "JCS_EXTERNAL_UNEXPECTED_FAILURE",
            "UnicodeEncodeError",
        ),
        fault_row(
            "fault/external-runtime-error",
            raising(RuntimeError("injected unexpected external failure")),
            "external_rfc8785",
            "JCS_EXTERNAL_UNEXPECTED_FAILURE",
            "RuntimeError",
        ),
        fault_row(
            "fault/adapter-output-not-bytes",
            returning("not-bytes"),
            "adapter_output_contract",
            "JCS_ADAPTER_OUTPUT_NOT_BYTES",
            None,
        ),
        fault_row(
            "fault/adapter-output-invalid-utf8",
            returning(b"\xff"),
            "adapter_output_contract",
            "JCS_ADAPTER_OUTPUT_INVALID_UTF8",
            "UnicodeDecodeError",
        ),
    ]
    result = summarize(rows)
    result["stage_counts"] = dict(Counter(row["result"].get("error", {}).get("stage") for row in rows))
    return result


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "total": len(rows),
        "passed": sum(row["passed"] for row in rows),
        "failed": sum(not row["passed"] for row in rows),
        "failures": [row["id"] for row in rows if not row["passed"]],
        "cases": rows,
    }


def run_unresolved_boundary_probes() -> dict[str, Any]:
    cyclic: list[Any] = []
    cyclic.append(cyclic)
    deeply_nested: Any = 0
    for _ in range(1500):
        deeply_nested = [deeply_nested]

    probes: list[dict[str, Any]] = []
    for case_id, value in (("cycle/self-referential-list", cyclic), ("depth/1500-nested-lists", deeply_nested)):
        old = attempt_legacy(value)
        spy = SpyNormalizer()
        new = attempt_adapter(JcsAdapter(spy), value)
        probes.append(
            {
                "id": case_id,
                "scope": "outside acyclic JSON input; observed unresolved Python boundary",
                "legacy": old,
                "adapter": new,
                "normalizer_calls": spy.calls,
                "adapter_structured_error": bool(new.get("error", {}).get("stage")),
            }
        )
    shared: dict[str, Any] = {"a": [1]}
    shared_result = attempt_adapter(JcsAdapter(), {"x": shared, "y": shared})
    return {
        "note": "These probes are evidence of unresolved boundaries, not passing conformance cases.",
        "probes": probes,
        "acyclic_shared_reference": shared_result,
    }


def metadata() -> dict[str, Any]:
    installed = sorted(
        f"{item.metadata['Name']}=={item.version}" for item in importlib.metadata.distributions()
    )
    return {
        "date_utc": datetime.now(timezone.utc).date().isoformat(),
        "python": platform.python_version(),
        "operating_system": platform.system(),
        "machine": platform.machine(),
        "rfc8785_version": importlib.metadata.version("rfc8785"),
        "rfc8785_wheel_sha256": PAI31.WHEEL_SHA256,
        "installed_distributions": installed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write JSON results instead of stdout")
    args = parser.parse_args()
    if importlib.metadata.version("rfc8785") != "0.1.4":
        raise SystemExit("this recorded PoC requires rfc8785==0.1.4")

    groups = {
        "pai31_allowed": run_pai31_allowed(),
        "parity_extensions": run_parity_extensions(),
        "pai31_rejected": run_pai31_rejected(),
        "nested_invalid": run_nested_invalid(),
        "surrogate_matrix": run_surrogate_matrix(),
        "fault_injection": run_fault_injection(),
    }
    result = {
        "status": "POC REPORT — NO PRODUCTION ADOPTION APPROVED",
        "baseline_commit": BASELINE_COMMIT,
        "metadata": metadata(),
        "exception_model": {
            "pai_input_policy": "PaiInputPolicyError(ArchiveRuleError)",
            "external_rfc8785": "ExternalNormalizerError(ValueError)",
            "adapter_output_contract": "AdapterContractError(ValueError)",
            "policy_rejection_before_external_call": True,
            "errors_are_never_replaced_by_default_values": True,
        },
        "groups": groups,
        "unresolved_boundary_probes": run_unresolved_boundary_probes(),
        "conclusion": {
            "adapter_feasible": all(group["failed"] == 0 for group in groups.values()),
            "production_adoption_approved": False,
            "remaining_boundary_work": [
                "resolve recursive-input depth and cycle behavior",
                "define and approve the permanent exception API and error codes",
                "obtain separate approval before modifying production code or dependencies",
            ],
        },
    }
    rendered = json.dumps(result, ensure_ascii=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0 if result["conclusion"]["adapter_feasible"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
