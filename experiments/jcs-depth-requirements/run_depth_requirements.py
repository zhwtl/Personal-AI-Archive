#!/usr/bin/env python3
"""Survey repository containers and measure candidate-C traversal resources."""

from __future__ import annotations

import argparse
from collections import Counter
import gc
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import re
import statistics
import sys
import time
import tracemalloc
from typing import Any, Callable

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [
    str(HERE),
    str(ROOT / "experiments" / "jcs-container-boundaries"),
    str(ROOT / "tools"),
    str(ROOT / "tests"),
]

import archive_rules as legacy  # noqa: E402
import rfc8785  # noqa: E402
import schema_cases  # noqa: E402
from candidates import GuardedCanonicalizer, validate_iterative  # noqa: E402
from traversal_metrics import instrumented_validate_iterative  # noqa: E402


BASELINE_COMMIT = "232705a9348e1a0d524cd73e58c20f8463cf1d8d"
CANDIDATE_CAPS = (64, 128, 256, 512)
TIMING_REPEATS = 5


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def error_summary(exc: BaseException | None) -> dict[str, Any] | None:
    if exc is None:
        return None
    record: dict[str, Any] = {"type": type(exc).__name__, "message": str(exc)}
    for name in ("stage", "code", "path", "max_depth", "observed_depth"):
        if hasattr(exc, name):
            record[name] = getattr(exc, name)
    return record


def metrics_only(metrics: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in metrics.items() if key != "accepted"}


def collect_repository_inventory() -> dict[str, Any]:
    all_json = sorted(
        path.relative_to(ROOT).as_posix()
        for path in ROOT.rglob("*.json")
        if ".git" not in path.parts
    )
    non_experiment = [path for path in all_json if not path.startswith("experiments/")]
    schema_files = [path for path in non_experiment if path.startswith("schemas/")]
    return {
        "all_json_files_including_experiments": len(all_json),
        "non_experiment_json_files": non_experiment,
        "non_experiment_json_count": len(non_experiment),
        "schema_json_count": len(schema_files),
        "manifest_instance_json_files": [path for path in non_experiment if path not in schema_files],
        "real_business_manifest_samples": 0,
        "note": "The repository has no enabled archive/data directory; non-experiment JSON files are schemas only.",
    }


def sample_metrics(value: Any, *, cap: int = 512) -> dict[str, Any]:
    metrics, error = instrumented_validate_iterative(value, max_depth=cap)
    if error is not None:
        raise RuntimeError(f"survey sample unexpectedly rejected: {type(error).__name__}: {error}")
    return metrics_only(metrics)


def summarize_samples(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if not samples:
        return {"count": 0}
    metrics = [sample["metrics"] for sample in samples]
    depth_distribution = Counter(str(item["max_container_depth"]) for item in metrics)
    summary = {
        "count": len(samples),
        "max_container_depth": max(item["max_container_depth"] for item in metrics),
        "min_container_depth": min(item["max_container_depth"] for item in metrics),
        "depth_distribution": dict(sorted(depth_distribution.items(), key=lambda pair: int(pair[0]))),
        "max_nodes_visited": max(item["nodes_visited"] for item in metrics),
        "min_nodes_visited": min(item["nodes_visited"] for item in metrics),
        "max_container_width": max(item["max_container_width"] for item in metrics),
        "container_usage": {
            "dict_present_samples": sum(item["dict_containers"] > 0 for item in metrics),
            "list_present_samples": sum(item["list_containers"] > 0 for item in metrics),
            "tuple_present_samples": sum(item["tuple_containers"] > 0 for item in metrics),
            "dict_total_occurrences": sum(item["dict_containers"] for item in metrics),
            "list_total_occurrences": sum(item["list_containers"] for item in metrics),
            "tuple_total_occurrences": sum(item["tuple_containers"] for item in metrics),
        },
        "all_acyclic_and_guard_accepted": all(sample.get("accepted", True) for sample in samples),
    }
    if all("expected_valid_manifest" in sample for sample in samples):
        summary["expected_valid_manifest_count"] = sum(
            sample["expected_valid_manifest"] for sample in samples
        )
        summary["expected_invalid_manifest_count"] = sum(
            not sample["expected_valid_manifest"] for sample in samples
        )
    return summary


def ordinary_test_fixtures() -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    for case in schema_cases.manifest_cases():
        metrics = sample_metrics(case["document"])
        samples.append(
            {
                "id": f"schema_cases/{case['name']}",
                "classification": "ordinary_synthetic_test_fixture",
                "expected_valid_manifest": case["expect_valid"],
                "metrics": metrics,
                "accepted": True,
            }
        )

    additional = [
        ("archive_rules/digest-roundtrip", ["config.json", "weights.safetensors"], [2, 4]),
        ("archive_rules/actual-file-payload", ["config.json", "weights.bin"], [2, 32]),
        ("archive_rules/case-distinct-paths", ["A.txt", "a.txt"], [0, 0]),
        ("validation-entry/single-manifest", ["a.txt"], [1]),
    ]
    for label, paths, sizes in additional:
        document = schema_cases.manifest_document(paths, sizes)
        samples.append(
            {
                "id": label,
                "classification": "ordinary_synthetic_test_fixture",
                "expected_valid_manifest": True,
                "metrics": sample_metrics(document),
                "accepted": True,
            }
        )
    return samples


def design_illustrations() -> list[dict[str, Any]]:
    text = (ROOT / "docs" / "20-acquisition-schema-design-baseline.md").read_text(encoding="utf-8")
    blocks = re.findall(r"~~~json\s*(\{.*?\})\s*~~~", text, flags=re.S)
    samples: list[dict[str, Any]] = []
    for index, block in enumerate(blocks, 1):
        value = json.loads(block)
        samples.append(
            {
                "id": f"docs20/json-example-{index}",
                "classification": "design_placeholder_not_a_record",
                "record_type": value.get("record_type"),
                "metrics": sample_metrics(value),
                "accepted": True,
            }
        )
    return samples


def schema_instance_depth(node: Any, depth: int = 0, path: str = "$") -> tuple[int, list[str], bool]:
    maximum = depth
    paths: list[str] = []
    has_ref = False
    node_type = node.get("type") if isinstance(node, dict) else None
    if node_type == "object":
        depth += 1
        maximum = depth
        paths.append(path)
        for key, child in node.get("properties", {}).items():
            child_max, child_paths, child_ref = schema_instance_depth(
                child, depth, f"{path}.properties.{key}"
            )
            has_ref = has_ref or child_ref
            if child_max >= maximum:
                maximum = child_max
                paths = child_paths or paths
    elif node_type == "array":
        depth += 1
        maximum = depth
        paths.append(path)
        if isinstance(node.get("items"), dict):
            child_max, child_paths, child_ref = schema_instance_depth(
                node["items"], depth, f"{path}.items"
            )
            has_ref = has_ref or child_ref
            if child_max >= maximum:
                maximum = child_max
                paths = child_paths or paths
    if isinstance(node, dict):
        if "$ref" in node:
            has_ref = True
        for key, child in node.items():
            if key in {"properties", "items"}:
                continue
            if isinstance(child, dict):
                _, _, child_ref = schema_instance_depth(child, depth, f"{path}.{key}")
                has_ref = has_ref or child_ref
            elif isinstance(child, list):
                for index, item in enumerate(child):
                    if isinstance(item, dict):
                        _, _, child_ref = schema_instance_depth(item, depth, f"{path}.{key}[{index}]")
                        has_ref = has_ref or child_ref
    return maximum, paths[-4:], has_ref


def current_manifest_schema_analysis() -> dict[str, Any]:
    path = ROOT / "schemas" / "draft" / "manifest.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    depth, deepest_paths, has_ref = schema_instance_depth(schema)
    return {
        "schema": "schemas/draft/manifest.schema.json",
        "declared_instance_max_container_depth": depth,
        "deepest_instance_paths": deepest_paths,
        "contains_ref_keyword": has_ref,
        "recursive_schema_reference": False if not has_ref else "inspect",
        "files_array_has_max_items": "maxItems" in schema["properties"]["files"],
        "file_path_has_max_length": "maxLength" in schema["properties"]["files"]["items"]["properties"]["path"],
        "bundle_label_has_max_length": "maxLength" in schema["properties"]["bundle_label"],
        "note": "This is a structural bound of the finite draft Schema, not an observed business sample bound.",
    }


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


def resource_scenarios() -> list[dict[str, Any]]:
    scenarios = [
        {"id": "depth/list-64", "cap": 512, "expected": "accepted", "value": nested_list(64), "classification": "artificial_resource_stress"},
        {"id": "depth/list-128", "cap": 512, "expected": "accepted", "value": nested_list(128), "classification": "artificial_resource_stress"},
        {"id": "depth/list-256", "cap": 512, "expected": "accepted", "value": nested_list(256), "classification": "artificial_resource_stress"},
        {"id": "depth/list-512", "cap": 512, "expected": "accepted", "value": nested_list(512), "classification": "artificial_resource_stress"},
        {"id": "width/dict-10", "cap": 512, "expected": "accepted", "value": wide_dict(10), "classification": "artificial_resource_stress"},
        {"id": "width/dict-1000", "cap": 512, "expected": "accepted", "value": wide_dict(1000), "classification": "artificial_resource_stress"},
        {"id": "width/dict-10000", "cap": 512, "expected": "accepted", "value": wide_dict(10000), "classification": "artificial_resource_stress"},
        {"id": "width/dict-50000", "cap": 512, "expected": "accepted", "value": wide_dict(50000), "classification": "artificial_resource_stress"},
        {"id": "width/list-50000", "cap": 512, "expected": "accepted", "value": wide_list(50000), "classification": "artificial_resource_stress"},
        {"id": "mixed/depth64-width16", "cap": 512, "expected": "accepted", "value": mixed_depth_width(64, 16), "classification": "artificial_resource_stress"},
        {"id": "large/full-binary-depth12", "cap": 512, "expected": "accepted", "value": full_binary_tree(12), "classification": "artificial_resource_stress"},
        {"id": "shared/repeated-dict-1000", "cap": 512, "expected": "accepted", "value": shared_repeated_dict(1000, 8), "classification": "artificial_resource_stress"},
        {"id": "reject/cycle-list-self", "cap": 512, "expected": "cycle", "value": direct_list_cycle(), "classification": "artificial_rejection_stress"},
        {"id": "reject/cycle-list-dict", "cap": 512, "expected": "cycle", "value": mutual_list_dict_cycle(), "classification": "artificial_rejection_stress"},
        {"id": "reject/depth65-cap64", "cap": 64, "expected": "depth", "value": nested_list(65), "classification": "artificial_rejection_stress"},
        {"id": "reject/depth129-cap128", "cap": 128, "expected": "depth", "value": nested_list(129), "classification": "artificial_rejection_stress"},
        {"id": "reject/depth257-cap256", "cap": 256, "expected": "depth", "value": nested_list(257), "classification": "artificial_rejection_stress"},
        {"id": "reject/depth513-cap512", "cap": 512, "expected": "depth", "value": nested_list(513), "classification": "artificial_rejection_stress"},
        {"id": "reject/depth1500-cap512", "cap": 512, "expected": "depth", "value": nested_list(1500), "classification": "artificial_rejection_stress"},
    ]
    return scenarios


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


def traced_peak_bytes(function: Callable[[], Any]) -> tuple[int, str | None]:
    gc.collect()
    tracemalloc.start()
    result: Any = None
    error_type: str | None = None
    try:
        try:
            result = function()
        except Exception as exc:
            error_type = type(exc).__name__
        _, peak = tracemalloc.get_traced_memory()
        return peak, error_type
    finally:
        del result
        tracemalloc.stop()


def run_resource_scenario(scenario: dict[str, Any]) -> dict[str, Any]:
    value = scenario["value"]
    cap = scenario["cap"]
    expected = scenario["expected"]

    metrics, instrument_error = instrumented_validate_iterative(value, max_depth=cap)
    try:
        validate_iterative(value, max_depth=cap)
        actual_error = None
    except Exception as exc:
        actual_error = exc
    instrumentation_matches = (
        (instrument_error is None and actual_error is None)
        or (
            instrument_error is not None
            and actual_error is not None
            and type(instrument_error).__name__ == type(actual_error).__name__
            and getattr(instrument_error, "code", None) == getattr(actual_error, "code", None)
        )
    )

    guard_for_probe = GuardedCanonicalizer(validator="iterative", max_depth=cap)
    try:
        candidate_output = guard_for_probe.canonicalize(value)
        candidate_error = None
    except Exception as exc:
        candidate_output = None
        candidate_error = exc
    candidate_data = candidate_output.encode("utf-8") if candidate_output is not None else None

    external_output = rfc8785.dumps(value) if expected == "accepted" else None
    external_sha = sha256(external_output) if external_output is not None else None
    legacy_output: str | None = None
    legacy_error: str | None = None
    if expected == "accepted":
        try:
            legacy_output = legacy.jcs_canonicalize(value)
        except Exception as exc:
            legacy_error = type(exc).__name__

    guard_for_timing = GuardedCanonicalizer(validator="iterative", max_depth=cap)
    validator_time = median_time_ms(lambda: validate_iterative(value, max_depth=cap))
    external_time = median_time_ms(lambda: rfc8785.dumps(value)) if expected == "accepted" else None
    full_time = median_time_ms(lambda: guard_for_timing.canonicalize(value))
    validator_peak, _ = traced_peak_bytes(lambda: validate_iterative(value, max_depth=cap))
    external_peak = traced_peak_bytes(lambda: rfc8785.dumps(value))[0] if expected == "accepted" else None
    full_peak, _ = traced_peak_bytes(lambda: GuardedCanonicalizer(validator="iterative", max_depth=cap).canonicalize(value))

    if expected == "accepted":
        behavior_match = (
            candidate_error is None
            and guard_for_probe.external_calls == 1
            and external_sha is not None
            and candidate_data is not None
            and sha256(candidate_data) == external_sha
        )
    else:
        desired_code = "JCS_CYCLIC_REFERENCE" if expected == "cycle" else "JCS_CONTAINER_DEPTH_EXCEEDED"
        behavior_match = (
            candidate_error is not None
            and getattr(candidate_error, "code", None) == desired_code
            and guard_for_probe.external_calls == 0
        )

    return {
        "id": scenario["id"],
        "classification": scenario["classification"],
        "cap": cap,
        "expected": expected,
        "metrics": metrics_only(metrics),
        "instrumentation_matches_candidate_validator": instrumentation_matches,
        "validator_error": error_summary(actual_error),
        "validator_time_ms_median_of_5": validator_time,
        "validator_peak_traced_bytes": validator_peak,
        "external_time_ms_median_of_5": external_time,
        "external_peak_traced_bytes": external_peak,
        "full_validator_plus_external_time_ms_median_of_5": full_time,
        "full_validator_plus_external_peak_traced_bytes": full_peak,
        "external_call_occurred": guard_for_probe.external_calls == 1,
        "external_calls_during_single_probe": guard_for_probe.external_calls,
        "candidate_outcome": (
            {"accepted": True, "canonical_utf8_sha256": sha256(candidate_data)}
            if candidate_data is not None
            else {"accepted": False, "error": error_summary(candidate_error)}
        ),
        "external_baseline_sha256": external_sha,
        "candidate_matches_external_baseline": candidate_data is not None and sha256(candidate_data) == external_sha,
        "legacy_result": (
            {"accepted": True, "matches": legacy_output.encode("utf-8") == external_output}
            if legacy_output is not None
            else ({"accepted": False, "error_type": legacy_error} if expected == "accepted" else None)
        ),
        "expected_behavior_met": behavior_match,
    }


def candidate_depth_matrix() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cap in CANDIDATE_CAPS:
        for depth in (0, 1, 64, 65, 128, 129, 256, 257, 512, 513, 1500):
            value = nested_list(depth)
            guard = GuardedCanonicalizer(validator="iterative", max_depth=cap)
            try:
                guard.canonicalize(value)
                result = {"accepted": True}
            except Exception as exc:
                result = {"accepted": False, "code": getattr(exc, "code", None), "type": type(exc).__name__}
            rows.append({"cap": cap, "depth": depth, "result": result, "external_calls": guard.external_calls})
    return rows


def summarise_resources(rows: list[dict[str, Any]]) -> dict[str, Any]:
    accepted = [row for row in rows if row["expected"] == "accepted"]
    rejected = [row for row in rows if row["expected"] != "accepted"]
    return {
        "scenario_count": len(rows),
        "accepted_scenarios": len(accepted),
        "rejected_scenarios": len(rejected),
        "all_expected_behaviors_met": all(row["expected_behavior_met"] for row in rows),
        "all_instrumentation_matched": all(row["instrumentation_matches_candidate_validator"] for row in rows),
        "accepted_results_match_external_except_depth512_legacy_unavailable": all(
            row["candidate_matches_external_baseline"] for row in accepted
        ),
        "rejected_external_calls_zero": all(row["external_calls_during_single_probe"] == 0 for row in rejected),
        "max_accepted_validator_peak_traced_bytes": max(
            row["validator_peak_traced_bytes"] for row in accepted
        ),
        "max_accepted_stack_length": max(row["metrics"]["max_traversal_stack_length"] for row in accepted),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if importlib.metadata.version("rfc8785") != "0.1.4":
        raise SystemExit("this recorded experiment requires rfc8785==0.1.4")
    recursion_limit_start = sys.getrecursionlimit()

    ordinary = ordinary_test_fixtures()
    illustrations = design_illustrations()
    resource_rows = [run_resource_scenario(item) for item in resource_scenarios()]
    cap_rows = candidate_depth_matrix()
    recursion_limit_end = sys.getrecursionlimit()

    resource_summary = summarise_resources(resource_rows)
    checks = {
        "real_business_sample_count_is_explicitly_zero": True,
        "ordinary_fixture_count_is_22": len(ordinary) == 22,
        "design_illustration_count_is_5": len(illustrations) == 5,
        "all_resource_behaviors_match": resource_summary["all_expected_behaviors_met"],
        "all_resource_instrumentation_matches": resource_summary["all_instrumentation_matched"],
        "resource_cap_matrix_size_is_44": len(cap_rows) == 44,
        "recursion_limit_unchanged": recursion_limit_start == recursion_limit_end,
    }
    result = {
        "status": "RESOURCE AND DEPTH REQUIREMENTS STUDY — NO LIMIT APPROVED",
        "baseline_commit": BASELINE_COMMIT,
        "metadata": {
            "python": platform.python_version(),
            "operating_system": platform.system(),
            "machine": platform.machine(),
            "rfc8785_version": importlib.metadata.version("rfc8785"),
            "recursion_limit_start": recursion_limit_start,
            "recursion_limit_end": recursion_limit_end,
            "timing_repeats": TIMING_REPEATS,
            "memory_method": "tracemalloc Python traced peak allocations for one call; input prebuilt; excludes interpreter/native baseline",
            "timing_method": "median perf_counter_ns over repeated calls after one warm-up; GC collected before each call",
        },
        "depth_definition": "scalar root=0; list, tuple, and dict each add one container level",
        "node_definition": "each root/child occurrence visited; dictionary keys validated but not counted as separate value nodes; shared objects revisited per occurrence",
        "repository_inventory": collect_repository_inventory(),
        "current_manifest_schema_analysis": current_manifest_schema_analysis(),
        "ordinary_test_fixture_summary": summarize_samples(ordinary),
        "ordinary_test_fixtures": ordinary,
        "design_illustration_summary": summarize_samples(illustrations),
        "design_illustrations": illustrations,
        "resource_summary": resource_summary,
        "resource_scenarios": resource_rows,
        "candidate_depth_matrix": cap_rows,
        "candidate_caps_are_illustrative_not_approved": list(CANDIDATE_CAPS),
        "checks": checks,
        "all_checks_passed": all(checks.values()),
        "production_decision": {
            "formal_max_depth_selected": False,
            "formal_node_limit_selected": False,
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
