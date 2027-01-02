#!/usr/bin/env python3
"""End-to-end correctness, boundary, fault, and resource PoC for PAI-38."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import sys
from typing import Any, Callable

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAI36_DIR = ROOT / "experiments" / "jcs-framed-traversal-poc"
PAI37_DIR = ROOT / "experiments" / "jcs-frame-layout-optimization"
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
sys.path[:0] = [str(HERE), str(PAI37_DIR), str(PAI36_DIR), str(BOUNDARY_DIR), str(ROOT / "tools")]

import archive_rules as production  # noqa: E402
import rfc8785  # noqa: E402
from integrated_adapter import (  # noqa: E402
    IntegratedJcsAdapter,
    IntegratedInputPolicyError,
    PAI33,
    PAI37,
)
from optimized_instrumentation import instrumented_validate_compact_lazy  # noqa: E402
from run_framed_poc import (  # noqa: E402
    full_binary_tree,
    median_time_ms,
    mixed_depth_width,
    shared_repeated_dict,
    traced_peak_bytes,
    wide_dict,
    wide_list,
)
from run_layout_poc import (  # noqa: E402
    all_scenarios as pai37_scenarios,
    alternating_depth,
    long_key_acceptance,
    nested_list,
)


BASELINE_COMMIT = "b3b885fa5f6f5633f65e50598bbafbdca4204b22"
CAPS = (64, 128, 256, 512)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PAI31 = load_module("pai31_cases_for_pai38", ROOT / "experiments" / "jcs-poc" / "run_poc.py")


def error_record(exc: BaseException | None) -> dict[str, Any] | None:
    if exc is None:
        return None
    record: dict[str, Any] = {
        "type": type(exc).__name__,
        "message": str(exc),
        "stage": getattr(exc, "stage", None),
        "code": getattr(exc, "code", None),
        "path": getattr(exc, "path", None),
        "reason": getattr(exc, "reason", None),
        "original_type": getattr(exc, "original_type", None),
        "original_message": getattr(exc, "original_message", None),
        "max_depth": getattr(exc, "max_depth", None),
        "observed_depth": getattr(exc, "observed_depth", None),
        "cause_type": type(exc.__cause__).__name__ if exc.__cause__ is not None else None,
        "cause_message": str(exc.__cause__) if exc.__cause__ is not None else None,
    }
    return record


def attempt(function: Callable[[], Any]) -> dict[str, Any]:
    try:
        value = function()
    except Exception as exc:
        return {"accepted": False, "error": error_record(exc)}
    return {"accepted": True, "value": value}


def integrated_probe(value: Any, cap: int | None, **kwargs: Any):
    adapter = IntegratedJcsAdapter(max_depth=cap, **kwargs)
    try:
        result = adapter.canonicalize(value)
    except Exception as exc:
        return {
            "adapter": adapter,
            "accepted": False,
            "error_object": exc,
            "error": error_record(exc),
        }
    return {
        "adapter": adapter,
        "accepted": True,
        "result": result,
        "bytes_length": len(result.canonical_utf8),
        "sha256": result.sha256,
    }


def run_pai33_allowed() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case_id, value in PAI31.designed_allowed_cases():
        baseline = rfc8785.dumps(value)
        result = integrated_probe(value, 512)
        pai33_text = PAI33.canonicalize(value)
        checks = {
            "integrated_accepts": result["accepted"],
            "exact_bytes_equal_rfc8785": result.get("result") is not None
            and result["result"].canonical_utf8 == baseline,
            "sha256_matches_bytes": result.get("result") is not None
            and result["result"].sha256 == sha256(baseline),
            "pai33_adapter_bytes_equal": result.get("result") is not None
            and result["result"].canonical_utf8 == pai33_text.encode("utf-8"),
            "external_calls_one": result["adapter"].external_calls == 1,
            "digest_calls_one": result["adapter"].digest_calls == 1,
        }
        rows.append(
            {
                "id": case_id,
                "baseline_utf8_length": len(baseline),
                "baseline_sha256": sha256(baseline),
                "result": {
                    "canonical_utf8_length": result.get("bytes_length"),
                    "sha256": result.get("sha256"),
                    "external_calls": result["adapter"].external_calls,
                    "digest_calls": result["adapter"].digest_calls,
                    "error": result.get("error"),
                },
                "checks": checks,
                "passed": all(checks.values()),
            }
        )
    return rows


def run_pai33_rejected() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case_id, value in PAI31.designed_rejected_cases():
        baseline = attempt(lambda value=value: PAI33.canonicalize(value))
        result = integrated_probe(value, 512)
        error = result.get("error") or {}
        baseline_error = baseline.get("error") or {}
        checks = {
            "pai33_rejects": not baseline["accepted"],
            "integrated_rejects": not result["accepted"],
            "policy_exception_type": isinstance(result.get("error_object"), IntegratedInputPolicyError),
            "same_stage_code_path_reason": all(
                error.get(key) == baseline_error.get(key)
                for key in ("stage", "code", "path", "reason")
            ),
            "external_calls_zero": result["adapter"].external_calls == 0,
            "digest_calls_zero": result["adapter"].digest_calls == 0,
        }
        rows.append(
            {
                "id": case_id,
                "pai33_baseline_error": baseline_error,
                "integrated_error": error,
                "external_calls": result["adapter"].external_calls,
                "digest_calls": result["adapter"].digest_calls,
                "checks": checks,
                "passed": all(checks.values()),
            }
        )
    return rows


def run_pai37_suite() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for scenario in pai37_scenarios():
        value = scenario["value"]
        cap = scenario["cap"]
        expected_accept = scenario["expected_accept"]
        result = integrated_probe(value, cap)
        checks: dict[str, bool] = {
            "acceptance_matches_expected": result["accepted"] == expected_accept
        }
        baseline_sha: str | None = None
        if expected_accept:
            baseline = rfc8785.dumps(value)
            baseline_sha = sha256(baseline)
            checks.update(
                {
                    "exact_bytes_equal_rfc8785": result.get("result") is not None
                    and result["result"].canonical_utf8 == baseline,
                    "sha256_matches": result.get("result") is not None
                    and result["result"].sha256 == baseline_sha,
                    "external_calls_one": result["adapter"].external_calls == 1,
                    "digest_calls_one": result["adapter"].digest_calls == 1,
                }
            )
        else:
            try:
                PAI37.validate_compact_lazy(value, max_depth=cap)
                direct_error: dict[str, Any] | None = None
            except Exception as exc:
                direct_error = error_record(exc)
            error = result.get("error") or {}
            checks.update(
                {
                    "external_calls_zero": result["adapter"].external_calls == 0,
                    "digest_calls_zero": result["adapter"].digest_calls == 0,
                    "code_matches_pai37": error.get("code") == scenario["expected_code"],
                    "path_reason_depth_match_pai37": all(
                        error.get(key) == (direct_error or {}).get(key)
                        for key in ("path", "reason", "max_depth", "observed_depth")
                    ),
                }
            )
        rows.append(
            {
                "id": scenario["id"],
                "cap": cap,
                "expected_accept": expected_accept,
                "baseline_sha256": baseline_sha,
                "integrated": {
                    "accepted": result["accepted"],
                    "sha256": result.get("sha256"),
                    "canonical_utf8_length": result.get("bytes_length"),
                    "external_calls": result["adapter"].external_calls,
                    "digest_calls": result["adapter"].digest_calls,
                    "error": result.get("error"),
                },
                "checks": checks,
                "passed": all(checks.values()),
            }
        )
    return rows


def run_depth_bounds() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cap in CAPS:
        cases = [
            (f"cap{cap}/list-exact", cap, nested_list(cap), True),
            (f"cap{cap}/alternating-exact", cap, alternating_depth(cap), True),
            (f"cap{cap}/list-plus-one", cap, nested_list(cap + 1), False),
            (f"cap{cap}/alternating-plus-one", cap, alternating_depth(cap + 1), False),
            (f"cap{cap}/list-1500", cap, nested_list(1500), False),
            (f"cap{cap}/alternating-1500", cap, alternating_depth(1500), False),
        ]
        for case_id, limit, value, expected_accept in cases:
            result = integrated_probe(value, limit)
            checks: dict[str, bool] = {
                "acceptance_matches": result["accepted"] == expected_accept
            }
            if expected_accept:
                baseline = rfc8785.dumps(value)
                checks.update(
                    {
                        "exact_bytes_equal": result.get("result") is not None
                        and result["result"].canonical_utf8 == baseline,
                        "external_calls_one": result["adapter"].external_calls == 1,
                        "digest_calls_one": result["adapter"].digest_calls == 1,
                    }
                )
            else:
                error = result.get("error") or {}
                checks.update(
                    {
                        "policy_stage": error.get("stage") == "pai_input_policy",
                        "depth_code": error.get("code") == "JCS_CONTAINER_DEPTH_EXCEEDED",
                        "max_depth_correct": error.get("max_depth") == limit,
                        "observed_depth_cap_plus_one": error.get("observed_depth") == limit + 1,
                        "external_calls_zero": result["adapter"].external_calls == 0,
                        "digest_calls_zero": result["adapter"].digest_calls == 0,
                    }
                )
            rows.append(
                {
                    "id": case_id,
                    "cap": limit,
                    "expected_accept": expected_accept,
                    "result": {
                        "accepted": result["accepted"],
                        "sha256": result.get("sha256"),
                        "external_calls": result["adapter"].external_calls,
                        "digest_calls": result["adapter"].digest_calls,
                        "error": result.get("error"),
                    },
                    "checks": checks,
                    "passed": all(checks.values()),
                }
            )
    return rows


def run_external_boundary() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name, value in (
        ("uncapped/list-1500", nested_list(1500)),
        ("uncapped/alternating-1500", alternating_depth(1500)),
    ):
        result = integrated_probe(value, None)
        error = result.get("error") or {}
        checks = {
            "policy_validation_passed_external_attempted": result["adapter"].external_calls == 1,
            "external_exception_class": error.get("type") == "ExternalNormalizerError",
            "external_stage": error.get("stage") == "external_rfc8785",
            "unexpected_code_not_depth_code": error.get("code") == "JCS_EXTERNAL_UNEXPECTED_FAILURE",
            "original_recursion_error": error.get("original_type") == "RecursionError",
            "cause_is_recursion_error": error.get("cause_type") == "RecursionError",
            "not_pai_depth_policy": error.get("stage") != "pai_input_policy"
            and error.get("code") != "JCS_CONTAINER_DEPTH_EXCEEDED",
            "digest_not_called": result["adapter"].digest_calls == 0,
        }
        rows.append(
            {
                "id": name,
                "result": {
                    "accepted": result["accepted"],
                    "external_calls": result["adapter"].external_calls,
                    "digest_calls": result["adapter"].digest_calls,
                    "error": error,
                },
                "checks": checks,
                "passed": all(checks.values()),
            }
        )
    return rows


def raising(exc: BaseException) -> Callable[[Any], bytes]:
    def normalizer(_: Any) -> bytes:
        raise exc

    return normalizer


def returning(value: Any) -> Callable[[Any], bytes]:
    def normalizer(_: Any) -> bytes:
        return value

    return normalizer


def run_fault_injection() -> list[dict[str, Any]]:
    value = {"ok": [1, True, None]}
    documented = rfc8785.CanonicalizationError("injected documented rejection")
    unicode_error = UnicodeEncodeError("utf-8", "\ud800", 0, 1, "injected external unicode failure")
    runtime = RuntimeError("injected unexpected external failure")
    cases = [
        ("fault/external-canonicalization-error", raising(documented), "ExternalNormalizerError", "JCS_EXTERNAL_CANONICALIZATION_REJECTED", documented),
        ("fault/external-unicode-error", raising(unicode_error), "ExternalNormalizerError", "JCS_EXTERNAL_UNEXPECTED_FAILURE", unicode_error),
        ("fault/external-runtime-error", raising(runtime), "ExternalNormalizerError", "JCS_EXTERNAL_UNEXPECTED_FAILURE", runtime),
        ("fault/output-not-bytes", returning("not-bytes"), "AdapterContractError", "JCS_ADAPTER_OUTPUT_NOT_BYTES", None),
        ("fault/output-invalid-utf8", returning(b"\xff"), "AdapterContractError", "JCS_ADAPTER_OUTPUT_INVALID_UTF8", "unicode-decode"),
    ]
    rows: list[dict[str, Any]] = []
    for case_id, normalizer, expected_type, expected_code, injected in cases:
        result = integrated_probe(value, 64, normalizer=normalizer)
        error_obj = result.get("error_object")
        error = result.get("error") or {}
        cause_ok = (
            error.get("cause_type") is None
            if injected is None
            else (
                error.get("cause_type") == "UnicodeDecodeError"
                if injected == "unicode-decode"
                else error_obj is not None and error_obj.__cause__ is injected
            )
        )
        checks = {
            "exception_type": error.get("type") == expected_type,
            "code": error.get("code") == expected_code,
            "cause_expected": cause_ok,
            "original_type_preserved": (
                error.get("original_type") == type(injected).__name__
                if expected_type == "ExternalNormalizerError"
                else (
                    error.get("original_type") == "UnicodeDecodeError"
                    if case_id.endswith("invalid-utf8")
                    else error.get("original_type") is None
                )
            ),
            "normalizer_called_once": result["adapter"].external_calls == 1,
            "digest_calls_zero": result["adapter"].digest_calls == 0,
        }
        rows.append(
            {
                "id": case_id,
                "result": {
                    "accepted": result["accepted"],
                    "external_calls": result["adapter"].external_calls,
                    "digest_calls": result["adapter"].digest_calls,
                    "error": error,
                },
                "checks": checks,
                "passed": all(checks.values()),
            }
        )
    return rows


def production_chain(value: Any) -> tuple[bytes, str]:
    text = production.jcs_canonicalize(value)
    encoded = text.encode("utf-8")
    return encoded, sha256(encoded)


def pai33_chain(value: Any) -> tuple[bytes, str, int]:
    calls = 0

    def counted_normalizer(item: Any) -> bytes:
        nonlocal calls
        calls += 1
        return rfc8785.dumps(item)

    adapter = PAI33.JcsAdapter(normalizer=counted_normalizer)
    text = adapter.canonicalize(value)
    encoded = text.encode("utf-8")
    return encoded, sha256(encoded), calls


def resource_scenarios() -> list[tuple[str, int, Any]]:
    return [
        ("deep/list-256", 512, nested_list(256)),
        ("deep/list-512", 512, nested_list(512)),
        ("deep/alternating-256", 512, alternating_depth(256)),
        ("width/dict-50000", 512, wide_dict(50000)),
        ("width/list-50000", 512, wide_list(50000)),
        ("mixed/depth64-width16", 512, mixed_depth_width(64, 16)),
        ("long-key/accepted-depth64-key128", 512, long_key_acceptance(64)),
        ("large/full-binary-depth12", 512, full_binary_tree(12)),
        ("shared/repeated-dict-1000", 512, shared_repeated_dict(1000, 8)),
    ]


def run_resource_comparison() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case_id, cap, value in resource_scenarios():
        baseline = rfc8785.dumps(value)
        expected_sha = sha256(baseline)
        metrics, metric_error = instrumented_validate_compact_lazy(value, max_depth=cap)
        if metric_error is not None:
            raise RuntimeError(f"resource scenario unexpectedly rejected by C: {case_id}")

        a_probe = attempt(lambda value=value: production_chain(value))
        b_probe = attempt(lambda value=value: pai33_chain(value))
        c_adapter = IntegratedJcsAdapter(max_depth=cap)
        c_probe = attempt(lambda: c_adapter.canonicalize(value))

        a_result: dict[str, Any]
        if a_probe["accepted"]:
            a_bytes, a_sha = a_probe["value"]
            a_result = {
                "completed": True,
                "sha256": a_sha,
                "exact_bytes_equal_rfc8785": a_bytes == baseline,
                "policy_validation_time_ms": None,
                "full_time_ms_median_of_5": median_time_ms(lambda: production_chain(value)),
                "validator_peak_traced_bytes": None,
                "full_peak_traced_bytes": traced_peak_bytes(lambda: production_chain(value)),
                "max_explicit_stack": None,
                "logical_nodes": metrics["nodes_visited"],
                "external_rfc8785_calls": "not applicable: production uses internal implementation",
            }
        else:
            a_result = {
                "completed": False,
                "error": a_probe.get("error"),
                "full_time_ms_median_of_5": None,
                "full_peak_traced_bytes": None,
                "max_explicit_stack": None,
                "logical_nodes": metrics["nodes_visited"],
                "external_rfc8785_calls": "not applicable: production uses internal implementation",
            }

        b_bytes, b_sha, b_calls = b_probe["value"] if b_probe["accepted"] else (None, None, None)
        b_result = {
            "completed": b_probe["accepted"],
            "sha256": b_sha,
            "exact_bytes_equal_rfc8785": b_bytes == baseline if b_bytes is not None else False,
            "policy_validation_time_ms": median_time_ms(
                lambda: PAI33.validate_pai_jcs_input(value)
            ),
            "full_time_ms_median_of_5": (
                median_time_ms(lambda: pai33_chain(value)) if b_probe["accepted"] else None
            ),
            "validator_peak_traced_bytes": traced_peak_bytes(
                lambda: PAI33.validate_pai_jcs_input(value)
            ),
            "full_peak_traced_bytes": (
                traced_peak_bytes(lambda: pai33_chain(value)) if b_probe["accepted"] else None
            ),
            "max_explicit_stack": None,
            "logical_nodes": metrics["nodes_visited"],
            "external_rfc8785_calls": b_calls,
        }

        if c_probe["accepted"]:
            c_result_obj = c_probe["value"]
            c_sha = c_result_obj.sha256
            c_equal = c_result_obj.canonical_utf8 == baseline
        else:
            c_sha = None
            c_equal = False
        c_result = {
            "completed": c_probe["accepted"],
            "sha256": c_sha,
            "exact_bytes_equal_rfc8785": c_equal,
            "policy_validation_time_ms": median_time_ms(
                lambda: PAI37.validate_compact_lazy(value, max_depth=cap)
            ),
            "full_time_ms_median_of_5": median_time_ms(
                lambda: IntegratedJcsAdapter(max_depth=cap).canonicalize(value)
            ),
            "validator_peak_traced_bytes": traced_peak_bytes(
                lambda: PAI37.validate_compact_lazy(value, max_depth=cap)
            ),
            "full_peak_traced_bytes": traced_peak_bytes(
                lambda: IntegratedJcsAdapter(max_depth=cap).canonicalize(value)
            ),
            "max_explicit_stack": metrics["max_traversal_stack_length"],
            "max_active_path": metrics["max_active_path_length"],
            "logical_nodes": metrics["nodes_visited"],
            "external_rfc8785_calls": c_adapter.external_calls,
            "digest_calls": c_adapter.digest_calls,
        }
        checks = {
            "pai33_chain_completed": b_probe["accepted"],
            "integrated_completed": c_probe["accepted"],
            "integrated_exact_baseline": c_equal,
            "integrated_sha_correct": c_sha == expected_sha,
            "pai33_exact_baseline": b_bytes == baseline if b_probe["accepted"] else False,
            "integrated_one_external_and_digest": c_adapter.external_calls == 1
            and c_adapter.digest_calls == 1,
        }
        rows.append(
            {
                "id": case_id,
                "cap": cap,
                "baseline_sha256": expected_sha,
                "logical_nodes": metrics["nodes_visited"],
                "A_production": a_result,
                "B_pai33_adapter_plus_digest": b_result,
                "C_integrated_adapter": c_result,
                "checks": checks,
                "passed": all(checks.values()),
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if importlib.metadata.version("rfc8785") != "0.1.4":
        raise SystemExit("this recorded experiment requires rfc8785==0.1.4")
    recursion_limit_start = sys.getrecursionlimit()
    suites = {
        "pai33_allowed": run_pai33_allowed(),
        "pai33_rejected": run_pai33_rejected(),
        "pai37_scenarios": run_pai37_suite(),
        "depth_bounds": run_depth_bounds(),
        "external_boundary": run_external_boundary(),
        "fault_injection": run_fault_injection(),
        "resource_comparison": run_resource_comparison(),
    }
    recursion_limit_end = sys.getrecursionlimit()
    summaries = {
        name: {
            "total": len(rows),
            "passed": sum(row["passed"] for row in rows),
            "failed": sum(not row["passed"] for row in rows),
            "failed_ids": [row["id"] for row in rows if not row["passed"]],
        }
        for name, rows in suites.items()
    }
    checks = {
        "all_suites_pass": all(summary["failed"] == 0 for summary in summaries.values()),
        "pai33_allowed_62": summaries["pai33_allowed"]["total"] == 62,
        "pai33_rejected_18": summaries["pai33_rejected"]["total"] == 18,
        "pai37_scenarios_31": summaries["pai37_scenarios"]["total"] == 31,
        "depth_bounds_24": summaries["depth_bounds"]["total"] == 24,
        "external_boundary_2": summaries["external_boundary"]["total"] == 2,
        "fault_injection_5": summaries["fault_injection"]["total"] == 5,
        "resource_comparison_9": summaries["resource_comparison"]["total"] == 9,
        "recursion_limit_unchanged": recursion_limit_start == recursion_limit_end,
    }
    result = {
        "status": "INTEGRATED ADAPTER POC — NO PRODUCTION ADOPTION APPROVED",
        "baseline_commit": BASELINE_COMMIT,
        "metadata": {
            "python": platform.python_version(),
            "operating_system": platform.system(),
            "machine": platform.machine(),
            "rfc8785_version": importlib.metadata.version("rfc8785"),
            "recursion_limit_start": recursion_limit_start,
            "recursion_limit_end": recursion_limit_end,
            "timing_repeats": 5,
            "timing_method": "median perf_counter_ns after warm-up; GC before each call",
            "memory_method": "tracemalloc Python peak for one successful/attempted call; prebuilt input excluded",
        },
        "component_map": {
            "policy_and_cycle_guard": "experiments/jcs-frame-layout-optimization/optimized_validators.py::validate_compact_lazy",
            "policy_exception_mapping": "PAI-33 PaiInputPolicyError concept; IntegratedInputPolicyError adds depth fields",
            "external_error_boundary": "PAI-33 ExternalNormalizerError and AdapterContractError reused",
            "normalizer": "rfc8785==0.1.4 dumps",
            "digest": "hashlib.sha256 over checked canonical UTF-8 bytes",
        },
        "summaries": summaries,
        "suites": suites,
        "checks": checks,
        "all_checks_passed": all(checks.values()),
        "production_decision": {
            "production_implementation_approved": False,
            "formal_depth_selected": False,
            "formal_node_or_byte_limit_selected": False,
        },
    }
    rendered = json.dumps(result, ensure_ascii=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0 if result["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
