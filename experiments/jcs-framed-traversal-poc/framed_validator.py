"""Framed one-child-at-a-time traversal for the PAI-36 isolated PoC."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
for path in (str(BOUNDARY_DIR), str(ROOT / "tools")):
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


class _Frame:
    """One active container with its next child position."""

    __slots__ = ("value", "depth", "path", "index", "items")

    def __init__(self, value: Any, depth: int, path: str) -> None:
        self.value = value
        self.depth = depth
        self.path = path
        self.index = 0
        self.items: Iterator[tuple[str, Any]] | None = (
            iter(value.items()) if isinstance(value, dict) else None
        )


def validate_framed(root: Any, *, max_depth: int | None = None) -> None:
    """Validate with only active containers held on the traversal stack.

    Dictionary children are consumed through iter(dict.items()). This avoids
    reversed(list(value.items())) and any other allocation proportional to the
    container's width. The active identity set is path-scoped: entries are
    removed on exit, so shared acyclic objects remain legal.
    """

    _require_valid_limit(max_depth)
    active: set[int] = set()
    stack: list[_Frame] = []

    def enter_container(value: Any, depth: int, path: str) -> None:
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
        observed_depth = depth + 1
        if max_depth is not None and observed_depth > max_depth:
            raise BoundaryPolicyError(
                "JCS_CONTAINER_DEPTH_EXCEEDED",
                f"container depth {observed_depth} exceeds configured limit {max_depth}",
                path=path,
                max_depth=max_depth,
                observed_depth=observed_depth,
            )
        active.add(identity)
        stack.append(_Frame(value, observed_depth, path))

    if _validate_scalar(root, "$"):
        return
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

        if _validate_scalar(item, child_path):
            continue
        enter_container(item, frame.depth, child_path)


class FramedGuardedCanonicalizer:
    """Experimental full chain: framed PAI guard followed by rfc8785."""

    def __init__(
        self,
        *,
        max_depth: int | None,
        normalizer: Callable[[Any], bytes] = rfc8785.dumps,
    ) -> None:
        self.max_depth = max_depth
        self.normalizer = normalizer
        self.external_calls = 0

    def canonicalize(self, value: Any) -> str:
        validate_framed(value, max_depth=self.max_depth)
        self.external_calls += 1
        encoded = self.normalizer(value)
        if not isinstance(encoded, bytes):
            raise TypeError("experimental normalizer must return bytes")
        return encoded.decode("utf-8", "strict")
