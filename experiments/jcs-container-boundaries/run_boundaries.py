#!/usr/bin/env python3
"""Actual recursion, cycle, and candidate-guard probes for PAI JCS boundaries."""

from __future__ import annotations

import argparse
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
sys.path[:0] = [str(HERE), str(ROOT / "tools")]

import archive_rules as legacy  # noqa: E402
import rfc8785  # noqa: E402
from candidates import GuardedCanonicalizer, validate_iterative  # noqa: E402


BASELINE_COMMIT = "985ad20fa11eee30aecf9ef3d4a7baa91b697f06"
REQUIRED_DEPTHS = (100, 250, 500, 750, 900, 1000, 1500)
CANDIDATE_CAPS = (64, 128, 256, 512)


def load_pai33_adapter():
    path = ROOT / "experiments" / "jcs-adapter-poc" / "adapter.py"
    spec = importlib.util.spec_from_file_location("pai33_adapter_for_boundaries", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load PAI-33 adapter: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PAI33 = load_pai33_adapter()
PAI33_CANONICALIZE = PAI33.JcsAdapter().canonicalize
LEGACY_CANONICALIZE = legacy.jcs_canonicalize


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def error_record(exc: BaseException) -> dict[str, Any]:
    record: dict[str, Any] = {
        "type": type(exc).__name__,
        "message": str(exc),
        "cause_type": type(exc.__cause__).__name__ if exc.__cause__ is not None else None,
    }
    for name in ("stage", "code", "path", "original_type", "original_message", "max_depth", "observed_depth"):
        if hasattr(exc, name):
            record[name] = getattr(exc, name)
    record["recursion_error_seen"] = (
        isinstance(exc, RecursionError)
        or type(exc.__cause__).__name__ == "RecursionError"
        or record.get("original_type") == "RecursionError"
    )
    return record


def invoke(function: Callable[[Any], str | bytes], value: Any, *, external_calls: int | None = None) -> dict[str, Any]:
    try:
        output = function(value)
        encoded = output if isinstance(output, bytes) else output.encode("utf-8")
    except Exception as exc:
        result: dict[str, Any] = {"accepted": False, "error": error_record(exc)}
    else:
        result = {
            "accepted": True,
            "canonical_utf8_sha256": sha256(encoded),
            "canonical_utf8_bytes": len(encoded),
        }
    if external_calls is not None:
        result["external_calls"] = external_calls
    return result


def invoke_guarded(mode: str, cap: int | None, value: Any) -> dict[str, Any]:
    guard = GuardedCanonicalizer(validator=mode, max_depth=cap)
    result = invoke(guard.canonicalize, value)
    result["external_calls"] = guard.external_calls
    result["validator"] = mode
    result["max_depth"] = cap
    return result


def nested_list(depth: int) -> Any:
    value: Any = 0
    for _ in range(depth):
        value = [value]
    return value


def nested_dict(depth: int) -> Any:
    value: Any = 0
    for _ in range(depth):
        value = {"x": value}
    return value


def nested_mixed(depth: int) -> Any:
    value: Any = 0
    for level in range(depth):
        value = [value] if level % 2 == 0 else {"x": value}
    return value


SHAPES: dict[str, Callable[[int], Any]] = {
    "list": nested_list,
    "dict": nested_dict,
    "alternating-list-dict": nested_mixed,
}


def baseline_implementations() -> dict[str, Callable[[Any], str | bytes]]:
    return {
        "legacy_jcs_canonicalize": LEGACY_CANONICALIZE,
        "pai33_adapter": PAI33_CANONICALIZE,
        "rfc8785_direct": rfc8785.dumps,
    }


def run_required_depth_matrix() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    implementations = baseline_implementations()
    for depth in REQUIRED_DEPTHS:
        value = nested_list(depth)
        results = {name: invoke(function, value) for name, function in implementations.items()}
        successful_hashes = {
            result["canonical_utf8_sha256"]
            for result in results.values()
            if result["accepted"]
        }
        rows.append(
            {
                "depth": depth,
                "shape": "list",
                "results": results,
                "successful_implementations_agree": len(successful_hashes) <= 1,
            }
        )
    return rows


def outcome_key(result: dict[str, Any]) -> str:
    if result["accepted"]:
        return "accepted"
    error = result["error"]
    details = [error["type"]]
    if error.get("type") == "ExternalNormalizerError":
        details.append(f"original={error.get('original_type')}")
    if error.get("code"):
        details.append(f"code={error['code']}")
    return ":".join(details)


def find_boundary(
    function: Callable[[Any], str | bytes],
    build: Callable[[int], Any],
    *,
    maximum: int = 1205,
) -> dict[str, Any]:
    """Sweep actual calls until first failure plus five confirmation depths."""

    transitions: list[dict[str, Any]] = []
    previous: str | None = None
    first_failure: int | None = None
    max_success = -1
    for depth in range(maximum + 1):
        result = invoke(function, build(depth))
        state = outcome_key(result)
        if state != previous:
            transitions.append({"depth": depth, "outcome": state})
            previous = state
        if result["accepted"]:
            max_success = depth
        elif first_failure is None:
            first_failure = depth
        if first_failure is not None and depth >= first_failure + 5:
            break
    return {
        "method": "sequential actual calls; stop after first failure plus five confirmation depths",
        "max_success_depth": max_success,
        "first_failure_depth": first_failure,
        "transitions": transitions,
    }


def run_boundary_sweeps() -> dict[str, Any]:
    implementations = baseline_implementations()
    sweeps: dict[str, Any] = {}
    for name, function in implementations.items():
        sweeps[name] = {}
        for shape, builder in SHAPES.items():
            sweeps[name][shape] = find_boundary(function, builder)
    sweeps["candidate_a_iterative_no_limit"] = {
        shape: find_boundary(
            lambda value: GuardedCanonicalizer(validator="iterative", max_depth=None).canonicalize(value),
            nested_list if shape == "list" else nested_dict,
        )
        for shape in ("list", "dict")
    }
    return sweeps


def cycle_cases() -> list[tuple[str, str, Callable[[], Any]]]:
    def list_self() -> Any:
        value: list[Any] = []
        value.append(value)
        return value

    def dict_self() -> Any:
        value: dict[str, Any] = {}
        value["self"] = value
        return value

    def list_dict_mutual() -> Any:
        items: list[Any] = []
        mapping: dict[str, Any] = {"items": items}
        items.append(mapping)
        return items

    def tuple_indirect() -> Any:
        items: list[Any] = []
        wrapper = (items,)
        items.append(wrapper)
        return wrapper

    def multi_level() -> Any:
        root: dict[str, Any] = {"a": {"b": [{"c": []}]}}
        root["a"]["b"][0]["c"].append(root)
        return root

    return [
        ("cycle/list-direct-self", "list", list_self),
        ("cycle/dict-direct-self", "dict", dict_self),
        ("cycle/list-dict-mutual", "list<->dict", list_dict_mutual),
        ("cycle/tuple-indirect", "tuple->list->tuple", tuple_indirect),
        ("cycle/multi-level", "dict->dict->list->dict->list", multi_level),
    ]


def dag_cases() -> list[tuple[str, Callable[[], Any]]]:
    def repeated_child() -> Any:
        shared = {"items": [1, 2]}
        return [shared, shared]

    def shared_in_branches() -> Any:
        shared = ["value"]
        return {"left": shared, "right": {"nested": [shared]}}

    return [("dag/repeated-list-child", repeated_child), ("dag/shared-across-branches", shared_in_branches)]


def run_cycle_and_dag() -> dict[str, Any]:
    cycle_rows: list[dict[str, Any]] = []
    for case_id, shape, build in cycle_cases():
        baseline = {name: invoke(function, build()) for name, function in baseline_implementations().items()}
        candidates = {
            "candidate_a_iterative_no_limit": invoke_guarded("iterative", None, build()),
            "candidate_b_recursive_128": invoke_guarded("recursive", 128, build()),
            "candidate_c_iterative_128": invoke_guarded("iterative", 128, build()),
        }
        cycle_rows.append({"id": case_id, "shape": shape, "baseline": baseline, "candidates": candidates})

    dag_rows: list[dict[str, Any]] = []
    for case_id, build in dag_cases():
        baseline = {name: invoke(function, build()) for name, function in baseline_implementations().items()}
        candidates = {
            "candidate_a_iterative_no_limit": invoke_guarded("iterative", None, build()),
            "candidate_b_recursive_128": invoke_guarded("recursive", 128, build()),
            "candidate_c_iterative_128": invoke_guarded("iterative", 128, build()),
        }
        all_results = list(baseline.values()) + list(candidates.values())
        hashes = {item.get("canonical_utf8_sha256") for item in all_results if item["accepted"]}
        dag_rows.append(
            {
                "id": case_id,
                "baseline": baseline,
                "candidates": candidates,
                "all_accepted": all(item["accepted"] for item in all_results),
                "all_hashes_equal": len(hashes) == 1,
            }
        )
    return {"cycles": cycle_rows, "shared_acyclic_dags": dag_rows}


def run_candidate_caps() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cap in CANDIDATE_CAPS:
        for depth in (0, 1, cap, cap + 1, 1500):
            value = nested_list(depth)
            external_reference = invoke(rfc8785.dumps, value)
            for mode, candidate_name in (("recursive", "B"), ("iterative", "C")):
                result = invoke_guarded(mode, cap, value)
                if depth <= cap:
                    expected = (
                        result["accepted"]
                        and result["external_calls"] == 1
                        and result["canonical_utf8_sha256"] == external_reference["canonical_utf8_sha256"]
                    )
                else:
                    error = result.get("error", {})
                    expected = (
                        not result["accepted"]
                        and result["external_calls"] == 0
                        and error.get("code") == "JCS_CONTAINER_DEPTH_EXCEEDED"
                        and error.get("max_depth") == cap
                        and error.get("observed_depth") == cap + 1
                    )
                rows.append(
                    {
                        "candidate": candidate_name,
                        "validator": mode,
                        "cap": cap,
                        "depth": depth,
                        "expected_behavior_met": expected,
                        "result": result,
                    }
                )
    return rows


def run_validator_only_probe() -> dict[str, Any]:
    value = nested_list(1500)
    try:
        validate_iterative(value, max_depth=None)
    except Exception as exc:
        return {"depth": 1500, "accepted_by_validator": False, "error": error_record(exc)}
    return {"depth": 1500, "accepted_by_validator": True}


def validate_findings(
    matrix: list[dict[str, Any]],
    sweeps: dict[str, Any],
    cycle_dag: dict[str, Any],
    caps: list[dict[str, Any]],
) -> dict[str, bool]:
    cycle_baselines_rejected = all(
        not result["accepted"] and result["error"]["recursion_error_seen"]
        for row in cycle_dag["cycles"]
        for result in row["baseline"].values()
    )
    cycle_candidates_structured = all(
        not result["accepted"]
        and result["external_calls"] == 0
        and result["error"]["code"] == "JCS_CYCLIC_REFERENCE"
        for row in cycle_dag["cycles"]
        for result in row["candidates"].values()
    )
    dag_all_accepted_equal = all(row["all_accepted"] and row["all_hashes_equal"] for row in cycle_dag["shared_acyclic_dags"])
    candidate_caps_safe = all(row["expected_behavior_met"] for row in caps)
    successes_agree = all(row["successful_implementations_agree"] for row in matrix)
    return {
        "successful_baselines_agree_on_canonical_bytes": successes_agree,
        "baseline_cycles_end_in_recursion_error": cycle_baselines_rejected,
        "candidate_cycles_structured_before_external_call": cycle_candidates_structured,
        "shared_dags_accepted_and_equal": dag_all_accepted_equal,
        "tested_candidate_caps_handle_full_chain_as_expected": candidate_caps_safe,
        "all_observed_boundaries_are_monotonic": all(
            sweep["first_failure_depth"] is not None
            and all(
                transition["outcome"] != "accepted"
                for transition in sweep["transitions"]
                if transition["depth"] >= sweep["first_failure_depth"]
            )
            for name, group in sweeps.items()
            if name != "candidate_a_iterative_no_limit"
            for sweep in group.values()
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if importlib.metadata.version("rfc8785") != "0.1.4":
        raise SystemExit("this recorded experiment requires rfc8785==0.1.4")
    recursion_limit_start = sys.getrecursionlimit()

    matrix = run_required_depth_matrix()
    sweeps = run_boundary_sweeps()
    cycle_dag = run_cycle_and_dag()
    caps = run_candidate_caps()
    validator_only = run_validator_only_probe()
    recursion_limit_end = sys.getrecursionlimit()
    checks = validate_findings(matrix, sweeps, cycle_dag, caps)
    checks["iterative_validator_accepts_1500_without_python_recursion"] = validator_only[
        "accepted_by_validator"
    ]
    checks["recursion_limit_unchanged"] = recursion_limit_start == recursion_limit_end

    result = {
        "status": "BOUNDARY STUDY — NO PRODUCTION LIMIT OR IMPLEMENTATION APPROVED",
        "baseline_commit": BASELINE_COMMIT,
        "metadata": {
            "python": platform.python_version(),
            "operating_system": platform.system(),
            "machine": platform.machine(),
            "rfc8785_version": importlib.metadata.version("rfc8785"),
            "recursion_limit_start": recursion_limit_start,
            "recursion_limit_end": recursion_limit_end,
            "global_recursion_limit_changed": recursion_limit_start != recursion_limit_end,
        },
        "depth_definition": "scalar root depth=0; each list, tuple, or dict container adds one level",
        "required_depth_matrix_list": matrix,
        "actual_boundary_sweeps": sweeps,
        "cycle_and_shared_dag": cycle_dag,
        "candidate_cap_matrix": caps,
        "iterative_validator_only_probe": validator_only,
        "candidate_caps_are_illustrative_not_approved": list(CANDIDATE_CAPS),
        "checks": checks,
        "all_checks_passed": all(checks.values()),
        "production_decision": {
            "formal_max_depth_selected": False,
            "production_implementation_approved": False,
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
