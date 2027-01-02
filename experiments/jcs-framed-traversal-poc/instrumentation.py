"""Instrumented mirrors of A and B for stack/path/node metrics only."""

from __future__ import annotations

from collections.abc import Iterator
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


def _new_metrics() -> dict[str, Any]:
    return {
        "nodes_visited": 0,
        "scalar_nodes": 0,
        "container_occurrences": 0,
        "unique_container_objects": 0,
        "dict_containers": 0,
        "list_containers": 0,
        "tuple_containers": 0,
        "dict_keys_validated": 0,
        "max_container_depth_observed": 0,
        "max_container_width": 0,
        "max_traversal_stack_length": 0,
        "max_active_path_length": 0,
        "accepted": False,
    }


def _record_container(
    metrics: dict[str, Any],
    value: list[Any] | tuple[Any, ...] | dict[str, Any],
    unique: set[int],
) -> None:
    metrics["container_occurrences"] += 1
    if isinstance(value, dict):
        metrics["dict_containers"] += 1
    elif isinstance(value, tuple):
        metrics["tuple_containers"] += 1
    else:
        metrics["list_containers"] += 1
    metrics["max_container_width"] = max(metrics["max_container_width"], len(value))
    unique.add(id(value))
    metrics["unique_container_objects"] = len(unique)


def _validate_dict_keys(value: dict[str, Any], path: str, metrics: dict[str, Any]) -> None:
    if not all(isinstance(key, str) for key in value):
        raise BoundaryPolicyError(
            "JCS_OBJECT_KEY_NOT_STRING",
            "JCS object keys must be strings",
            path=path,
        )
    for key in value:
        metrics["dict_keys_validated"] += 1
        _validate_unicode(key, _member_path(path, key))


def instrumented_validate_push_all(
    root: Any, *, max_depth: int | None
) -> tuple[dict[str, Any], BaseException | None]:
    """Instrumented copy of PAI-34 candidate C (push all children)."""

    _require_valid_limit(max_depth)
    metrics = _new_metrics()
    active: set[int] = set()
    unique: set[int] = set()
    stack: list[tuple[str, Any, int, str]] = [("enter", root, 0, "$")]
    metrics["max_traversal_stack_length"] = 1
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
                _validate_dict_keys(value, path, metrics)
            identity = id(value)
            if identity in active:
                raise BoundaryPolicyError(
                    "JCS_CYCLIC_REFERENCE",
                    "container reappears on its own active traversal path",
                    path=path,
                )
            observed_depth = depth + 1
            metrics["max_container_depth_observed"] = max(
                metrics["max_container_depth_observed"], observed_depth
            )
            if max_depth is not None and observed_depth > max_depth:
                raise BoundaryPolicyError(
                    "JCS_CONTAINER_DEPTH_EXCEEDED",
                    f"container depth {observed_depth} exceeds configured limit {max_depth}",
                    path=path,
                    max_depth=max_depth,
                    observed_depth=observed_depth,
                )
            _record_container(metrics, value, unique)
            active.add(identity)
            metrics["max_active_path_length"] = max(
                metrics["max_active_path_length"], len(active)
            )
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


class _MetricFrame:
    __slots__ = ("value", "depth", "path", "index", "items")

    def __init__(self, value: Any, depth: int, path: str) -> None:
        self.value = value
        self.depth = depth
        self.path = path
        self.index = 0
        self.items: Iterator[tuple[str, Any]] | None = (
            iter(value.items()) if isinstance(value, dict) else None
        )


def instrumented_validate_framed(
    root: Any, *, max_depth: int | None
) -> tuple[dict[str, Any], BaseException | None]:
    """Instrumented B; stack contains active container frames only."""

    _require_valid_limit(max_depth)
    metrics = _new_metrics()
    active: set[int] = set()
    unique: set[int] = set()
    stack: list[_MetricFrame] = []

    def enter_container(value: Any, depth: int, path: str) -> None:
        if not isinstance(value, (list, tuple, dict)):
            raise BoundaryPolicyError(
                "JCS_UNSUPPORTED_TYPE",
                f"unsupported JCS value type: {type(value).__name__}",
                path=path,
            )
        if isinstance(value, dict):
            _validate_dict_keys(value, path, metrics)
        identity = id(value)
        if identity in active:
            raise BoundaryPolicyError(
                "JCS_CYCLIC_REFERENCE",
                "container reappears on its own active traversal path",
                path=path,
            )
        observed_depth = depth + 1
        metrics["max_container_depth_observed"] = max(
            metrics["max_container_depth_observed"], observed_depth
        )
        if max_depth is not None and observed_depth > max_depth:
            raise BoundaryPolicyError(
                "JCS_CONTAINER_DEPTH_EXCEEDED",
                f"container depth {observed_depth} exceeds configured limit {max_depth}",
                path=path,
                max_depth=max_depth,
                observed_depth=observed_depth,
            )
        _record_container(metrics, value, unique)
        active.add(identity)
        stack.append(_MetricFrame(value, observed_depth, path))
        metrics["max_active_path_length"] = max(
            metrics["max_active_path_length"], len(active)
        )
        metrics["max_traversal_stack_length"] = max(
            metrics["max_traversal_stack_length"], len(stack)
        )

    try:
        metrics["nodes_visited"] = 1
        if _validate_scalar(root, "$"):
            metrics["scalar_nodes"] = 1
            metrics["accepted"] = True
            return metrics, None
        enter_container(root, 0, "$")
        while stack:
            frame = stack[-1]
            value = frame.value
            if isinstance(value, dict):
                assert frame.items is not None
                try:
                    key, item = next(frame.items)
                except StopIteration:
                    active.remove(id(value))
                    stack.pop()
                    continue
                child_path = _member_path(frame.path, key)
            else:
                if frame.index >= len(value):
                    active.remove(id(value))
                    stack.pop()
                    continue
                item = value[frame.index]
                child_path = f"{frame.path}[{frame.index}]"
                frame.index += 1

            metrics["nodes_visited"] += 1
            if _validate_scalar(item, child_path):
                metrics["scalar_nodes"] += 1
                continue
            enter_container(item, frame.depth, child_path)
    except Exception as exc:
        return metrics, exc
    metrics["accepted"] = True
    return metrics, None
