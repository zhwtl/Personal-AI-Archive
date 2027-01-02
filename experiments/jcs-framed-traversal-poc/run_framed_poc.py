#!/usr/bin/env python3
"""Correctness and resource comparison of push-all A and framed B."""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import statistics
import sys
import time
import tracemalloc
from typing import Any, Callable

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
sys.path[:0] = [str(HERE), str(BOUNDARY_DIR), str(ROOT / "tools")]

import rfc8785  # noqa: E402
from candidates import GuardedCanonicalizer, validate_iterative  # noqa: E402
from framed_validator import FramedGuardedCanonicalizer, validate_framed  # noqa: E402
from instrumentation import (  # noqa: E402
    instrumented_validate_framed,
    instrumented_validate_push_all,
)


BASELINE_COMMIT = "5984d628ed6bd040effade87b5df80d805e83b4e"
TIMING_REPEATS = 5


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def error_identity(exc: BaseException | None) -> dict[str, Any] | None:
    if exc is None:
        return None
    return {
        "type": type(exc).__name__,
        "stage": getattr(exc, "stage", None),
        "code": getattr(exc, "code", None),
        "path": getattr(exc, "path", None),
        "message": str(exc),
        "max_depth": getattr(exc, "max_depth", None),
        "observed_depth": getattr(exc, "observed_depth", None),
    }


def nested_list(depth: int) -> Any:
    value: Any = 0
    for _ in range(depth):
        value = [value]
    return value


def wide_dict(width: int) -> dict[str, int]:
    return {f"k{index:05d}": index for index in range(width)}


def wide_list(width: int) -> list[int]:
    return list(range(width))


def mixed_depth_width(depth: int = 64, width: int = 16) -> Any:
    value: Any = 0
    for level in range(depth - 1, -1, -1):
        node: dict[str, Any] = {"next": value}
        for index in range(width - 1):
            node[f"s{level:03d}_{index:02d}"] = index
        value = node
    return value


def full_binary_tree(depth: int) -> Any:
    def build(level: int) -> Any:
        if level == 0:
            return 0
        return [build(level - 1), build(level - 1)]

    return build(depth)


def shared_repeated_dict(count: int = 1000, members: int = 8) -> Any:
    shared = {f"field_{index}": index for index in range(members)}
    return [shared] * count


def direct_list_cycle() -> Any:
    value: list[Any] = []
    value.append(value)
    return value


def mutual_list_dict_cycle() -> Any:
    items: list[Any] = []
    mapping: dict[str, Any] = {"items": items}
    items.append(mapping)
    return items


def scenarios() -> list[dict[str, Any]]:
    accepted = [
        ("depth/list-64", 512, nested_list(64)),
        ("depth/list-128", 512, nested_list(128)),
        ("depth/list-256", 512, nested_list(256)),
        ("depth/list-512", 512, nested_list(512)),
        ("width/dict-1000", 512, wide_dict(1000)),
        ("width/dict-10000", 512, wide_dict(10000)),
        ("width/dict-50000", 512, wide_dict(50000)),
        ("width/list-1000", 512, wide_list(1000)),
        ("width/list-10000", 512, wide_list(10000)),
        ("width/list-50000", 512, wide_list(50000)),
        ("mixed/depth64-width16", 512, mixed_depth_width()),
        ("large/full-binary-depth12", 512, full_binary_tree(12)),
        ("shared/repeated-dict-1000", 512, shared_repeated_dict()),
    ]
    rejected = [
        ("reject/cycle-list-self", 512, "JCS_CYCLIC_REFERENCE", direct_list_cycle()),
        ("reject/cycle-list-dict", 512, "JCS_CYCLIC_REFERENCE", mutual_list_dict_cycle()),
        ("reject/depth65-cap64", 64, "JCS_CONTAINER_DEPTH_EXCEEDED", nested_list(65)),
        ("reject/depth129-cap128", 128, "JCS_CONTAINER_DEPTH_EXCEEDED", nested_list(129)),
        ("reject/depth257-cap256", 256, "JCS_CONTAINER_DEPTH_EXCEEDED", nested_list(257)),
        ("reject/depth513-cap512", 512, "JCS_CONTAINER_DEPTH_EXCEEDED", nested_list(513)),
        ("reject/depth1500-cap512", 512, "JCS_CONTAINER_DEPTH_EXCEEDED", nested_list(1500)),
        ("reject/non-string-key", 512, "JCS_OBJECT_KEY_NOT_STRING", {1: "x"}),
        ("reject/invalid-unicode-value", 512, "JCS_STRING_INVALID_UNICODE", {"x": "\ud800"}),
        ("reject/invalid-unicode-key", 512, "JCS_STRING_INVALID_UNICODE", {"\udc00": 1}),
        ("reject/float", 512, "JCS_FLOAT_FORBIDDEN", {"x": 1.5}),
        ("reject/unsafe-integer", 512, "JCS_INTEGER_OUT_OF_RANGE", [2**53]),
        ("reject/unsupported-set", 512, "JCS_UNSUPPORTED_TYPE", {"x": {1, 2}}),
    ]
    rows = [
        {"id": name, "cap": cap, "expected_accept": True, "expected_code": None, "value": value}
        for name, cap, value in accepted
    ]
    rows.extend(
        {
            "id": name,
            "cap": cap,
            "expected_accept": False,
            "expected_code": code,
            "value": value,
        }
        for name, cap, code, value in rejected
    )
    return rows


def median_time_ms(function: Callable[[], Any]) -> float:
    try:
        function()
    except Exception:
        pass
    samples: list[int] = []
    for _ in range(TIMING_REPEATS):
        gc.collect()
        start = time.perf_counter_ns()
        try:
            result = function()
        except Exception:
            result = None
        elapsed = time.perf_counter_ns() - start
        samples.append(elapsed)
        del result
    return round(statistics.median(samples) / 1_000_000, 6)


def traced_peak_bytes(function: Callable[[], Any]) -> int:
    gc.collect()
    tracemalloc.start()
    result: Any = None
    try:
        try:
            result = function()
        except Exception:
            pass
        _, peak = tracemalloc.get_traced_memory()
        return peak
    finally:
        del result
        tracemalloc.stop()


def run_one(scenario: dict[str, Any]) -> dict[str, Any]:
    value = scenario["value"]
    cap = scenario["cap"]
    expected_accept = scenario["expected_accept"]

    a_metrics, a_instrument_error = instrumented_validate_push_all(value, max_depth=cap)
    b_metrics, b_instrument_error = instrumented_validate_framed(value, max_depth=cap)

    try:
        validate_iterative(value, max_depth=cap)
        a_validator_error = None
    except Exception as exc:
        a_validator_error = exc
    try:
        validate_framed(value, max_depth=cap)
        b_validator_error = None
    except Exception as exc:
        b_validator_error = exc

    a_guard = GuardedCanonicalizer(validator="iterative", max_depth=cap)
    b_guard = FramedGuardedCanonicalizer(max_depth=cap)
    try:
        a_text = a_guard.canonicalize(value)
        a_full_error = None
    except Exception as exc:
        a_text = None
        a_full_error = exc
    try:
        b_text = b_guard.canonicalize(value)
        b_full_error = None
    except Exception as exc:
        b_text = None
        b_full_error = exc
    a_bytes = a_text.encode("utf-8") if a_text is not None else None
    b_bytes = b_text.encode("utf-8") if b_text is not None else None

    baseline_bytes: bytes | None = None
    baseline_error: str | None = None
    if expected_accept:
        try:
            baseline_bytes = rfc8785.dumps(value)
        except Exception as exc:
            baseline_error = type(exc).__name__

    a_validator_ms = median_time_ms(lambda: validate_iterative(value, max_depth=cap))
    b_validator_ms = median_time_ms(lambda: validate_framed(value, max_depth=cap))
    a_full_ms = median_time_ms(
        lambda: GuardedCanonicalizer(validator="iterative", max_depth=cap).canonicalize(value)
    )
    b_full_ms = median_time_ms(
        lambda: FramedGuardedCanonicalizer(max_depth=cap).canonicalize(value)
    )
    a_validator_peak = traced_peak_bytes(lambda: validate_iterative(value, max_depth=cap))
    b_validator_peak = traced_peak_bytes(lambda: validate_framed(value, max_depth=cap))
    a_full_peak = traced_peak_bytes(
        lambda: GuardedCanonicalizer(validator="iterative", max_depth=cap).canonicalize(value)
    )
    b_full_peak = traced_peak_bytes(
        lambda: FramedGuardedCanonicalizer(max_depth=cap).canonicalize(value)
    )

    a_error_identity = error_identity(a_full_error)
    b_error_identity = error_identity(b_full_error)
    same_acceptance = (a_full_error is None) == (b_full_error is None) == expected_accept
    if expected_accept:
        baseline_ok = (
            baseline_bytes is not None
            and a_bytes == baseline_bytes
            and b_bytes == baseline_bytes
        )
        same_rejection = True
        both_external_once = a_guard.external_calls == b_guard.external_calls == 1
    else:
        baseline_ok = True
        same_rejection = (
            a_error_identity == b_error_identity
            and a_error_identity is not None
            and a_error_identity["code"] == scenario["expected_code"]
        )
        both_external_once = a_guard.external_calls == b_guard.external_calls == 0

    a_instrument_matches = (
        (a_instrument_error is None) == (a_validator_error is None)
        and (
            a_instrument_error is None
            or getattr(a_instrument_error, "code", None)
            == getattr(a_validator_error, "code", None)
        )
    )
    b_instrument_matches = (
        (b_instrument_error is None) == (b_validator_error is None)
        and (
            b_instrument_error is None
            or getattr(b_instrument_error, "code", None)
            == getattr(b_validator_error, "code", None)
        )
    )
    checks = {
        "same_acceptance": same_acceptance,
        "same_rejection_identity_when_rejected": same_rejection,
        "both_canonical_bytes_equal_fixed_baseline_when_accepted": baseline_ok,
        "external_call_count_expected": both_external_once,
        "instrumented_a_matches_actual_a": a_instrument_matches,
        "instrumented_b_matches_actual_b": b_instrument_matches,
        "same_nodes_visited": a_metrics["nodes_visited"] == b_metrics["nodes_visited"],
        "same_max_active_path_length": (
            a_metrics["max_active_path_length"] == b_metrics["max_active_path_length"]
        ),
        "framed_stack_equals_active_path": (
            b_metrics["max_traversal_stack_length"]
            == b_metrics["max_active_path_length"]
        ),
        "framed_stack_not_greater_than_push_all": (
            b_metrics["max_traversal_stack_length"]
            <= a_metrics["max_traversal_stack_length"]
        ),
    }

    result: dict[str, Any] = {
        "id": scenario["id"],
        "cap": cap,
        "expected_accept": expected_accept,
        "baseline": (
            {
                "canonical_utf8_length": len(baseline_bytes),
                "canonical_utf8_sha256": sha256(baseline_bytes),
                "canonical_utf8_hex": baseline_bytes.hex(),
            }
            if baseline_bytes is not None
            else {"error_type": baseline_error}
        ),
        "A_push_all": {
            "validator_time_ms_median_of_5": a_validator_ms,
            "validator_peak_traced_bytes": a_validator_peak,
            "full_time_ms_median_of_5": a_full_ms,
            "full_peak_traced_bytes": a_full_peak,
            "external_calls": a_guard.external_calls,
            "error": a_error_identity,
            "traversal_metrics": a_metrics,
            "canonical_utf8_length": len(a_bytes) if a_bytes is not None else None,
            "canonical_utf8_sha256": sha256(a_bytes) if a_bytes is not None else None,
        },
        "B_framed": {
            "validator_time_ms_median_of_5": b_validator_ms,
            "validator_peak_traced_bytes": b_validator_peak,
            "full_time_ms_median_of_5": b_full_ms,
            "full_peak_traced_bytes": b_full_peak,
            "external_calls": b_guard.external_calls,
            "error": b_error_identity,
            "traversal_metrics": b_metrics,
            "canonical_utf8_length": len(b_bytes) if b_bytes is not None else None,
            "canonical_utf8_sha256": sha256(b_bytes) if b_bytes is not None else None,
        },
        "checks": checks,
        "passed": all(checks.values()),
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if importlib.metadata.version("rfc8785") != "0.1.4":
        raise SystemExit("this recorded experiment requires rfc8785==0.1.4")
    recursion_limit_start = sys.getrecursionlimit()
    rows = [run_one(item) for item in scenarios()]
    recursion_limit_end = sys.getrecursionlimit()
    checks = {
        "all_scenarios_passed": all(row["passed"] for row in rows),
        "scenario_count_is_26": len(rows) == 26,
        "recursion_limit_unchanged": recursion_limit_start == recursion_limit_end,
    }
    result = {
        "status": "FRAMED TRAVERSAL POC — NO PRODUCTION ADOPTION OR LIMIT APPROVED",
        "baseline_commit": BASELINE_COMMIT,
        "metadata": {
            "python": platform.python_version(),
            "operating_system": platform.system(),
            "machine": platform.machine(),
            "rfc8785_version": importlib.metadata.version("rfc8785"),
            "recursion_limit_start": recursion_limit_start,
            "recursion_limit_end": recursion_limit_end,
            "timing_repeats": TIMING_REPEATS,
            "timing_method": "median perf_counter_ns over repeated calls after warm-up; GC before each call",
            "memory_method": "tracemalloc Python traced peak for one call; input prebuilt before tracing and excluded",
        },
        "measurement_notes": {
            "validation_only": "actual uninstrumented validator only",
            "full_chain": "actual validator followed by rfc8785.dumps and strict UTF-8 decode",
            "traversal_metrics": "separate instrumented mirrors; counters and identity sets are not used in time/memory measurements",
            "nodes": "root/child value occurrences; dict keys validated but not separate value nodes; shared objects revisited per occurrence",
            "stack": "A includes exit markers and pending children; B contains active container frames only",
        },
        "summary": {
            "scenario_count": len(rows),
            "passed": sum(row["passed"] for row in rows),
            "failed": sum(not row["passed"] for row in rows),
            "failed_ids": [row["id"] for row in rows if not row["passed"]],
        },
        "scenarios": rows,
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
