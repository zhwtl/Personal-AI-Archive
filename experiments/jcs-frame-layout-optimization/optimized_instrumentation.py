"""Instrumented mirrors of the two PAI-37 optimized validators."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
for path in (str(HERE), str(BOUNDARY_DIR), str(ROOT / "tools")):
    if path not in sys.path:
        sys.path.insert(0, path)

from candidates import (  # noqa: E402
    BoundaryPolicyError,
    _member_path,
    _require_valid_limit,
    _validate_scalar,
    _validate_unicode,
)
from optimized_validators import (  # noqa: E402
    _EagerDictFrame,
    _EagerListFrame,
    _LazyDictFrame,
    _LazyListFrame,
    _lazy_path,
    _validate_scalar_lazy,
    _validate_unicode_lazy,
)


def _metrics() -> dict[str, Any]:
    return {
        "nodes_visited": 0,
        "max_container_depth_observed": 0,
        "max_traversal_stack_length": 0,
        "max_active_path_length": 0,
        "accepted": False,
    }


def instrumented_validate_compact_eager(
    root: Any, *, max_depth: int | None
) -> tuple[dict[str, Any], BaseException | None]:
    _require_valid_limit(max_depth)
    metrics = _metrics()
    active: set[int] = set()
    stack: list[_EagerListFrame | _EagerDictFrame] = []

    def enter(value: Any, path: str) -> None:
        if not isinstance(value, (list, tuple, dict)):
            raise BoundaryPolicyError(
                "JCS_UNSUPPORTED_TYPE",
                f"unsupported JCS value type: {type(value).__name__}",
                path=path,
            )
        if isinstance(value, dict):
            if not all(isinstance(key, str) for key in value):
                raise BoundaryPolicyError(
                    "JCS_OBJECT_KEY_NOT_STRING",
                    "JCS object keys must be strings",
                    path=path,
                )
            for key in value:
                _validate_unicode(key, _member_path(path, key))
        identity = id(value)
        if identity in active:
            raise BoundaryPolicyError(
                "JCS_CYCLIC_REFERENCE",
                "container reappears on its own active traversal path",
                path=path,
            )
        observed_depth = len(stack) + 1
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
        active.add(identity)
        frame = _EagerDictFrame(value, path) if isinstance(value, dict) else _EagerListFrame(value, path)
        stack.append(frame)
        metrics["max_traversal_stack_length"] = max(
            metrics["max_traversal_stack_length"], len(stack)
        )
        metrics["max_active_path_length"] = max(
            metrics["max_active_path_length"], len(active)
        )

    try:
        metrics["nodes_visited"] = 1
        if _validate_scalar(root, "$"):
            metrics["accepted"] = True
            return metrics, None
        enter(root, "$")
        while stack:
            frame = stack[-1]
            value = frame.value
            if isinstance(frame, _EagerDictFrame):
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
                continue
            enter(item, child_path)
    except Exception as exc:
        return metrics, exc
    metrics["accepted"] = True
    return metrics, None


def instrumented_validate_compact_lazy(
    root: Any, *, max_depth: int | None
) -> tuple[dict[str, Any], BaseException | None]:
    _require_valid_limit(max_depth)
    metrics = _metrics()
    active: set[int] = set()
    stack: list[_LazyListFrame | _LazyDictFrame] = []

    def enter(value: Any) -> None:
        def current_path() -> str:
            return _lazy_path(stack)

        if not isinstance(value, (list, tuple, dict)):
            raise BoundaryPolicyError(
                "JCS_UNSUPPORTED_TYPE",
                f"unsupported JCS value type: {type(value).__name__}",
                path=current_path(),
            )
        if isinstance(value, dict):
            if not all(isinstance(key, str) for key in value):
                raise BoundaryPolicyError(
                    "JCS_OBJECT_KEY_NOT_STRING",
                    "JCS object keys must be strings",
                    path=current_path(),
                )
            for key in value:
                _validate_unicode_lazy(
                    key,
                    lambda key=key: current_path()
                    + "[" + json.dumps(key, ensure_ascii=True) + "]",
                )
        identity = id(value)
        if identity in active:
            raise BoundaryPolicyError(
                "JCS_CYCLIC_REFERENCE",
                "container reappears on its own active traversal path",
                path=current_path(),
            )
        observed_depth = len(stack) + 1
        metrics["max_container_depth_observed"] = max(
            metrics["max_container_depth_observed"], observed_depth
        )
        if max_depth is not None and observed_depth > max_depth:
            raise BoundaryPolicyError(
                "JCS_CONTAINER_DEPTH_EXCEEDED",
                f"container depth {observed_depth} exceeds configured limit {max_depth}",
                path=current_path(),
                max_depth=max_depth,
                observed_depth=observed_depth,
            )
        active.add(identity)
        stack.append(_LazyDictFrame(value) if isinstance(value, dict) else _LazyListFrame(value))
        metrics["max_traversal_stack_length"] = max(
            metrics["max_traversal_stack_length"], len(stack)
        )
        metrics["max_active_path_length"] = max(
            metrics["max_active_path_length"], len(active)
        )

    try:
        metrics["nodes_visited"] = 1
        if _validate_scalar_lazy(root, lambda: "$"):
            metrics["accepted"] = True
            return metrics, None
        enter(root)
        while stack:
            frame = stack[-1]
            value = frame.value
            if isinstance(frame, _LazyDictFrame):
                try:
                    key, item = next(frame.items)
                except StopIteration:
                    active.remove(id(value))
                    stack.pop()
                    continue
                frame.last_key = key
                path_builder = (
                    lambda key=key: _lazy_path(stack[:-1])
                    + "[" + json.dumps(key, ensure_ascii=True) + "]"
                )
            else:
                if frame.index >= len(value):
                    active.remove(id(value))
                    stack.pop()
                    continue
                item = value[frame.index]
                frame.index += 1
                path_builder = lambda: _lazy_path(stack)
            metrics["nodes_visited"] += 1
            if _validate_scalar_lazy(item, path_builder):
                continue
            enter(item)
    except Exception as exc:
        return metrics, exc
    metrics["accepted"] = True
    return metrics, None
