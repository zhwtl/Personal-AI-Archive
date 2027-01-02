"""Compact-frame eager-path and lazy-path validators for PAI-37."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
PAI36_DIR = ROOT / "experiments" / "jcs-framed-traversal-poc"
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
for path in (str(PAI36_DIR), str(BOUNDARY_DIR), str(ROOT / "tools")):
    if path not in sys.path:
        sys.path.insert(0, path)

import rfc8785  # noqa: E402
from candidates import (  # noqa: E402
    BoundaryPolicyError,
    _member_path,
    _require_valid_limit,
    _validate_scalar,
    _validate_unicode,
)


class _EagerListFrame:
    __slots__ = ("value", "path", "index")

    def __init__(self, value: Any, path: str) -> None:
        self.value = value
        self.path = path
        self.index = 0


class _EagerDictFrame:
    __slots__ = ("value", "path", "items")

    def __init__(self, value: dict[str, Any], path: str) -> None:
        self.value = value
        self.path = path
        self.items = iter(value.items())


def validate_compact_eager(root: Any, *, max_depth: int | None = None) -> None:
    """B: specialized compact frames, but full path strings remain eager."""

    _require_valid_limit(max_depth)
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
        if max_depth is not None and observed_depth > max_depth:
            raise BoundaryPolicyError(
                "JCS_CONTAINER_DEPTH_EXCEEDED",
                f"container depth {observed_depth} exceeds configured limit {max_depth}",
                path=path,
                max_depth=max_depth,
                observed_depth=observed_depth,
            )
        active.add(identity)
        if isinstance(value, dict):
            stack.append(_EagerDictFrame(value, path))
        else:
            stack.append(_EagerListFrame(value, path))

    if _validate_scalar(root, "$"):
        return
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
        if _validate_scalar(item, child_path):
            continue
        enter(item, child_path)


class _LazyListFrame:
    __slots__ = ("value", "index")

    def __init__(self, value: list[Any] | tuple[Any, ...]) -> None:
        self.value = value
        self.index = 0


class _LazyDictFrame:
    __slots__ = ("value", "items", "last_key")

    def __init__(self, value: dict[str, Any]) -> None:
        self.value = value
        self.items = iter(value.items())
        self.last_key = ""


def _lazy_path(stack: list[_LazyListFrame | _LazyDictFrame]) -> str:
    path = "$"
    for frame in stack:
        if isinstance(frame, _LazyDictFrame):
            path += "[" + json.dumps(frame.last_key, ensure_ascii=True) + "]"
        else:
            path += f"[{frame.index - 1}]"
    return path


def _validate_unicode_lazy(value: str, path: Callable[[], str]) -> None:
    try:
        value.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise BoundaryPolicyError(
            "JCS_STRING_INVALID_UNICODE",
            "JCS strings must contain only Unicode scalar values encodable as UTF-8",
            path=path(),
        ) from exc


def _validate_scalar_lazy(value: Any, path: Callable[[], str]) -> bool:
    if value is None or value is True or value is False:
        return True
    if isinstance(value, int):
        if abs(value) > 9007199254740991:
            raise BoundaryPolicyError(
                "JCS_INTEGER_OUT_OF_RANGE",
                "JCS integer outside IEEE-754 safe integer range",
                path=path(),
            )
        return True
    if isinstance(value, float):
        raise BoundaryPolicyError(
            "JCS_FLOAT_FORBIDDEN",
            "JCS floats are not part of the PAI manifest profile",
            path=path(),
        )
    if isinstance(value, str):
        _validate_unicode_lazy(value, path)
        return True
    return False


def validate_compact_lazy(root: Any, *, max_depth: int | None = None) -> None:
    """C: specialized compact frames and paths materialized only on errors."""

    _require_valid_limit(max_depth)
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
        if max_depth is not None and observed_depth > max_depth:
            raise BoundaryPolicyError(
                "JCS_CONTAINER_DEPTH_EXCEEDED",
                f"container depth {observed_depth} exceeds configured limit {max_depth}",
                path=current_path(),
                max_depth=max_depth,
                observed_depth=observed_depth,
            )
        active.add(identity)
        if isinstance(value, dict):
            stack.append(_LazyDictFrame(value))
        else:
            stack.append(_LazyListFrame(value))

    def top_path() -> str:
        return _lazy_path(stack)

    if _validate_scalar_lazy(root, lambda: "$"):
        return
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
            path_builder = lambda key=key: _lazy_path(stack[:-1]) + "[" + json.dumps(key, ensure_ascii=True) + "]"
        else:
            if frame.index >= len(value):
                active.remove(id(value))
                stack.pop()
                continue
            item = value[frame.index]
            frame.index += 1
            path_builder = top_path
        if _validate_scalar_lazy(item, path_builder):
            continue
        enter(item)


class OptimizedGuardedCanonicalizer:
    """Experimental full chain for B or C."""

    def __init__(
        self,
        *,
        variant: str,
        max_depth: int | None,
        normalizer: Callable[[Any], bytes] = rfc8785.dumps,
    ) -> None:
        if variant not in {"compact_eager", "compact_lazy"}:
            raise ValueError("variant must be compact_eager or compact_lazy")
        self.variant = variant
        self.max_depth = max_depth
        self.normalizer = normalizer
        self.external_calls = 0

    def canonicalize(self, value: Any) -> str:
        if self.variant == "compact_eager":
            validate_compact_eager(value, max_depth=self.max_depth)
        else:
            validate_compact_lazy(value, max_depth=self.max_depth)
        self.external_calls += 1
        encoded = self.normalizer(value)
        if not isinstance(encoded, bytes):
            raise TypeError("experimental normalizer must return bytes")
        return encoded.decode("utf-8", "strict")
