"""Instrumented PAI-34 candidate-C traversal for resource measurements."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
for path in (str(BOUNDARY_DIR), str(ROOT / "tools")):
    if path not in sys.path:
        sys.path.insert(0, path)

from candidates import (  # noqa: E402
    BoundaryPolicyError,
    _member_path,
    _require_valid_limit,
    _validate_scalar,
    _validate_unicode,
)


def instrumented_validate_iterative(root: Any, *, max_depth: int | None) -> tuple[dict[str, Any], BaseException | None]:
    """Mirror PAI-34 candidate C while recording traversal resource metrics.

    Nodes count each root/child occurrence visited. Dictionary keys are not
    separate value nodes; they are still validated. Repeated references in an
    acyclic DAG are visited once per occurrence, as they are in the real guard.
    """

    _require_valid_limit(max_depth)
    metrics: dict[str, Any] = {
        "nodes_visited": 0,
        "scalar_nodes": 0,
        "container_occurrences": 0,
        "unique_container_objects": 0,
        "dict_containers": 0,
        "list_containers": 0,
        "tuple_containers": 0,
        "dict_keys_validated": 0,
        "max_container_depth": 0,
        "max_container_width": 0,
        "max_traversal_stack_length": 1,
        "accepted": False,
    }
    active: set[int] = set()
    unique_containers: set[int] = set()
    stack: list[tuple[str, Any, int, str]] = [("enter", root, 0, "$")]

    try:
        while stack:
            action, value, depth, path = stack.pop()
            if action == "exit":
                active.remove(value)
                continue

            metrics["nodes_visited"] += 1
            if _validate_scalar(value, path):
                metrics["scalar_nodes"] += 1
                continue
            if not isinstance(value, (list, tuple, dict)):
                raise BoundaryPolicyError(
                    "JCS_UNSUPPORTED_TYPE",
                    f"unsupported JCS value type: {type(value).__name__}",
                    path=path,
                )

            if isinstance(value, dict):
                metrics["dict_containers"] += 1
                if not all(isinstance(key, str) for key in value):
                    raise BoundaryPolicyError(
                        "JCS_OBJECT_KEY_NOT_STRING",
                        "JCS object keys must be strings",
                        path=path,
                    )
                for key in value:
                    metrics["dict_keys_validated"] += 1
                    _validate_unicode(key, _member_path(path, key))
            elif isinstance(value, tuple):
                metrics["tuple_containers"] += 1
            else:
                metrics["list_containers"] += 1

            metrics["container_occurrences"] += 1
            width = len(value)
            metrics["max_container_width"] = max(metrics["max_container_width"], width)
            identity = id(value)
            if identity in active:
                raise BoundaryPolicyError(
                    "JCS_CYCLIC_REFERENCE",
                    "container reappears on its own active traversal path",
                    path=path,
                )

            observed_depth = depth + 1
            metrics["max_container_depth"] = max(metrics["max_container_depth"], observed_depth)
            if max_depth is not None and observed_depth > max_depth:
                raise BoundaryPolicyError(
                    "JCS_CONTAINER_DEPTH_EXCEEDED",
                    f"container depth {observed_depth} exceeds configured limit {max_depth}",
                    path=path,
                    max_depth=max_depth,
                    observed_depth=observed_depth,
                )

            unique_containers.add(identity)
            metrics["unique_container_objects"] = len(unique_containers)
            active.add(identity)
            stack.append(("exit", identity, 0, ""))
            if isinstance(value, dict):
                for key, item in reversed(list(value.items())):
                    stack.append(("enter", item, observed_depth, _member_path(path, key)))
            else:
                for index in range(len(value) - 1, -1, -1):
                    stack.append(("enter", value[index], observed_depth, f"{path}[{index}]"))
            metrics["max_traversal_stack_length"] = max(
                metrics["max_traversal_stack_length"], len(stack)
            )
    except Exception as exc:
        return metrics, exc

    metrics["accepted"] = True
    return metrics, None
