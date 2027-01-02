#!/usr/bin/env python3
"""Compare current framed frames, compact eager frames, and lazy-path frames."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
from typing import Any, Callable

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAI36_DIR = ROOT / "experiments" / "jcs-framed-traversal-poc"
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
sys.path[:0] = [str(HERE), str(PAI36_DIR), str(BOUNDARY_DIR), str(ROOT / "tools")]

import rfc8785  # noqa: E402
from candidates import (  # noqa: E402
    GuardedCanonicalizer,
    validate_iterative,
)
from framed_validator import (  # noqa: E402
    FramedGuardedCanonicalizer,
    validate_framed,
)
from instrumentation import (  # noqa: E402
    instrumented_validate_framed,
    instrumented_validate_push_all,
)
from optimized_instrumentation import (  # noqa: E402
    instrumented_validate_compact_eager,
    instrumented_validate_compact_lazy,
)
from optimized_validators import (  # noqa: E402
    OptimizedGuardedCanonicalizer,
    validate_compact_eager,
    validate_compact_lazy,
)
from run_framed_poc import (  # noqa: E402
    error_identity,
    median_time_ms,
    scenarios as pai36_scenarios,
    sha256,
    traced_peak_bytes,
)


BASELINE_COMMIT = "611b650e6baf34ffa1e879193bb7ba639ccc5f92"


def nested_list(depth: int) -> Any:
    value: Any = 0
    for _ in range(depth):
        value = [value]
    return value


def alternating_depth(depth: int) -> Any:
    value: Any = 0
    for level in range(depth - 1, -1, -1):
        value = [value] if level % 2 == 0 else {"next": value}
    return value


def long_key(level: int) -> str:
    return f"k{level:03d}_" + "x" * 123


def long_key_acceptance(depth: int = 64) -> Any:
    value: Any = 0
    for level in range(depth - 1, -1, -1):
        value = {long_key(level): value}
    return value


def long_key_invalid(depth: int = 32) -> Any:
    value: Any = 1.5
    for level in range(depth - 1, -1, -1):
        value = {long_key(level): value}
    return value


def all_scenarios() -> list[dict[str, Any]]:
    rows = list(pai36_scenarios())
    rows.extend(
        [
            {
                "id": "deep/list-600-cap640",
                "cap": 640,
                "expected_accept": True,
                "expected_code": None,
                "value": nested_list(600),
            },
            {
                "id": "deep/list-700-cap768",
                "cap": 768,
                "expected_accept": True,
                "expected_code": None,
                "value": nested_list(700),
            },
            {
                "id": "deep/alternating-list-dict-600-cap640",
                "cap": 640,
                "expected_accept": True,
                "expected_code": None,
                "value": alternating_depth(600),
            },
            {
                "id": "long-key/accepted-depth64-key128",
                "cap": 512,
                "expected_accept": True,
                "expected_code": None,
                "value": long_key_acceptance(64),
            },
            {
                "id": "long-key/rejected-depth32-key128-float",
                "cap": 512,
                "expected_accept": False,
                "expected_code": "JCS_FLOAT_FORBIDDEN",
                "value": long_key_invalid(32),
            },
        ]
    )
    return rows


VARIANTS: dict[str, dict[str, Any]] = {
    "push_all_reference": {
        "validator": validate_iterative,
        "instrument": instrumented_validate_push_all,
        "new_guard": lambda cap: GuardedCanonicalizer(validator="iterative", max_depth=cap),
    },
    "A_framed_current": {
        "validator": validate_framed,
        "instrument": instrumented_validate_framed,
        "new_guard": lambda cap: FramedGuardedCanonicalizer(max_depth=cap),
    },
    "B_compact_eager": {
        "validator": validate_compact_eager,
        "instrument": instrumented_validate_compact_eager,
        "new_guard": lambda cap: OptimizedGuardedCanonicalizer(
            variant="compact_eager", max_depth=cap
        ),
    },
    "C_compact_lazy": {
        "validator": validate_compact_lazy,
        "instrument": instrumented_validate_compact_lazy,
        "new_guard": lambda cap: OptimizedGuardedCanonicalizer(
            variant="compact_lazy", max_depth=cap
        ),
    },
}


def measure_variant(
    name: str, specification: dict[str, Any], scenario: dict[str, Any], baseline: bytes | None
) -> dict[str, Any]:
    value = scenario["value"]
    cap = scenario["cap"]
    validator: Callable[..., None] = specification["validator"]
    instrument: Callable[..., tuple[dict[str, Any], BaseException | None]] = specification[
        "instrument"
    ]

    metrics, instrument_error = instrument(value, max_depth=cap)
    try:
        validator(value, max_depth=cap)
        validation_error = None
    except Exception as exc:
        validation_error = exc

    guard = specification["new_guard"](cap)
    try:
        text = guard.canonicalize(value)
        full_error = None
    except Exception as exc:
        text = None
        full_error = exc
    encoded = text.encode("utf-8") if text is not None else None

    validator_ms = median_time_ms(lambda: validator(value, max_depth=cap))
    full_ms = median_time_ms(lambda: specification["new_guard"](cap).canonicalize(value))
    validator_peak = traced_peak_bytes(lambda: validator(value, max_depth=cap))
    full_peak = traced_peak_bytes(
        lambda: specification["new_guard"](cap).canonicalize(value)
    )

    instrument_matches = (
        (instrument_error is None) == (validation_error is None)
        and (
            instrument_error is None
            or getattr(instrument_error, "code", None)
            == getattr(validation_error, "code", None)
        )
    )
    return {
        "validator_time_ms_median_of_5": validator_ms,
        "validator_peak_traced_bytes": validator_peak,
        "full_time_ms_median_of_5": full_ms,
        "full_peak_traced_bytes": full_peak,
        "external_calls": guard.external_calls,
        "error": error_identity(full_error),
        "traversal_metrics": metrics,
        "instrumentation_matches_actual": instrument_matches,
        "canonical_utf8_length": len(encoded) if encoded is not None else None,
        "canonical_utf8_sha256": sha256(encoded) if encoded is not None else None,
        "exact_bytes_equal_baseline": (
            baseline is not None and encoded == baseline if encoded is not None else False
        ),
    }


def run_scenario(scenario: dict[str, Any]) -> dict[str, Any]:
    expected_accept = scenario["expected_accept"]
    baseline: bytes | None = None
    baseline_error: str | None = None
    if expected_accept:
        try:
            baseline = rfc8785.dumps(scenario["value"])
        except Exception as exc:
            baseline_error = type(exc).__name__

    variants = {
        name: measure_variant(name, specification, scenario, baseline)
        for name, specification in VARIANTS.items()
    }
    first_error = variants["A_framed_current"]["error"]
    same_errors = all(variant["error"] == first_error for variant in variants.values())
    same_acceptance = all(
        (variant["error"] is None) == expected_accept for variant in variants.values()
    )
    nodes = {variant["traversal_metrics"]["nodes_visited"] for variant in variants.values()}
    active = {
        variant["traversal_metrics"]["max_active_path_length"]
        for variant in variants.values()
    }
    checks = {
        "all_acceptance_matches_expected": same_acceptance,
        "all_error_identity_and_path_match": same_errors,
        "all_nodes_visited_equal": len(nodes) == 1,
        "all_max_active_path_equal": len(active) == 1,
        "all_instrumentation_matches_actual": all(
            variant["instrumentation_matches_actual"] for variant in variants.values()
        ),
        "framed_stack_equals_active_path": all(
            variants[name]["traversal_metrics"]["max_traversal_stack_length"]
            == variants[name]["traversal_metrics"]["max_active_path_length"]
            for name in ("A_framed_current", "B_compact_eager", "C_compact_lazy")
        ),
    }
    if expected_accept:
        checks.update(
            {
                "all_exact_utf8_bytes_equal_fixed_baseline": baseline is not None
                and all(variant["exact_bytes_equal_baseline"] for variant in variants.values()),
                "all_external_calls_once": all(
                    variant["external_calls"] == 1 for variant in variants.values()
                ),
            }
        )
    else:
        checks.update(
            {
                "all_external_calls_zero": all(
                    variant["external_calls"] == 0 for variant in variants.values()
                ),
                "expected_error_code_present": first_error is not None
                and first_error["code"] == scenario["expected_code"],
            }
        )
    return {
        "id": scenario["id"],
        "cap": scenario["cap"],
        "expected_accept": expected_accept,
        "baseline": (
            {
                "canonical_utf8_length": len(baseline),
                "canonical_utf8_sha256": sha256(baseline),
                "canonical_utf8_hex": baseline.hex(),
            }
            if baseline is not None
            else {"error_type": baseline_error}
        ),
        "variants": variants,
        "checks": checks,
        "passed": all(checks.values()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if importlib.metadata.version("rfc8785") != "0.1.4":
        raise SystemExit("this recorded experiment requires rfc8785==0.1.4")
    recursion_limit_start = sys.getrecursionlimit()
    rows = [run_scenario(item) for item in all_scenarios()]
    recursion_limit_end = sys.getrecursionlimit()
    checks = {
        "all_scenarios_passed": all(row["passed"] for row in rows),
        "scenario_count_is_31": len(rows) == 31,
        "recursion_limit_unchanged": recursion_limit_start == recursion_limit_end,
    }
    result = {
        "status": "FRAME LAYOUT OPTIMIZATION POC — NO PRODUCTION ADOPTION APPROVED",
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
            "memory_method": "tracemalloc Python peak for one actual call; prebuilt input excluded",
        },
        "variants": {
            "push_all_reference": "PAI-34/35 candidate C, included as resource reference",
            "A_framed_current": "PAI-36 _Frame with slots, eager full path per active frame",
            "B_compact_eager": "specialized 3-field list/dict slots frames, eager full path",
            "C_compact_lazy": "specialized 2/3-field slots frames, error path built only on rejection",
        },
        "measurement_notes": {
            "instrumentation": "separate mirrors; counters do not affect timing or memory",
            "nodes": "root/child occurrences; dict keys validated but not separate value nodes",
            "shared_references": "visited per occurrence; no memoized validation or deduplication",
            "full_chain": "validator followed by rfc8785.dumps and strict UTF-8 decode",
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
            "formal_layout_selected": False,
            "formal_depth_or_budget_selected": False,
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
