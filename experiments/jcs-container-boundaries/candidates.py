"""Candidate cycle/depth guards for PAI's RFC 8785 boundary study.

Experimental only. No production module imports this file.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import archive_rules as pai  # noqa: E402
import rfc8785  # noqa: E402


Normalizer = Callable[[Any], bytes]


class BoundaryPolicyError(pai.ArchiveRuleError):
    """Structured policy rejection from either candidate container guard."""

    stage = "pai_container_policy"

    def __init__(
        self,
        code: str,
        reason: str,
        *,
        path: str,
        max_depth: int | None = None,
        observed_depth: int | None = None,
    ) -> None:
        self.code = code
        self.reason = reason
        self.path = path
        self.max_depth = max_depth
        self.observed_depth = observed_depth
        super().__init__([f"{code} at {path}: {reason}"])


def _member_path(parent: str, key: str) -> str:
    return f"{parent}[{json.dumps(key, ensure_ascii=True)}]"


def _validate_unicode(value: str, path: str) -> None:
    try:
        value.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise BoundaryPolicyError(
            "JCS_STRING_INVALID_UNICODE",
            "JCS strings must contain only Unicode scalar values encodable as UTF-8",
            path=path,
        ) from exc


def _validate_scalar(value: Any, path: str) -> bool:
    if value is None or value is True or value is False:
        return True
    if isinstance(value, int):
        if abs(value) > pai.MAX_SAFE_INTEGER:
            raise BoundaryPolicyError(
                "JCS_INTEGER_OUT_OF_RANGE",
                "JCS integer outside IEEE-754 safe integer range",
                path=path,
            )
        return True
    if isinstance(value, float):
        raise BoundaryPolicyError(
            "JCS_FLOAT_FORBIDDEN",
            "JCS floats are not part of the PAI manifest profile",
            path=path,
        )
    if isinstance(value, str):
        _validate_unicode(value, path)
        return True
    return False


def _require_valid_limit(max_depth: int | None) -> None:
    if max_depth is None:
        return
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 0:
        raise ValueError("max_depth must be None or a non-negative integer")


def validate_iterative(root: Any, *, max_depth: int | None = None) -> None:
    """Validate without Python recursion and track only the active DFS path.

    A container contributes one level. A scalar root has depth zero; ``[0]``
    has depth one. Shared containers are permitted after the first branch has
    exited; seeing an object again while it is still active means a cycle.
    """

    _require_valid_limit(max_depth)
    active: set[int] = set()
    stack: list[tuple[str, Any, int, str]] = [("enter", root, 0, "$")]

    while stack:
        action, value, depth, path = stack.pop()
        if action == "exit":
            active.remove(value)
            continue

        if _validate_scalar(value, path):
            continue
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
        stack.append(("exit", identity, 0, ""))
        if isinstance(value, dict):
            for key, item in reversed(list(value.items())):
                stack.append(("enter", item, observed_depth, _member_path(path, key)))
        else:
            for index in range(len(value) - 1, -1, -1):
                stack.append(("enter", value[index], observed_depth, f"{path}[{index}]"))


def validate_recursive(root: Any, *, max_depth: int) -> None:
    """Recursive candidate with active-path cycle detection and a hard guard."""

    _require_valid_limit(max_depth)
    if max_depth is None:
        raise ValueError("recursive candidate requires a finite max_depth")
    active: set[int] = set()

    def walk(value: Any, depth: int, path: str) -> None:
        if _validate_scalar(value, path):
            return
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
        if observed_depth > max_depth:
            raise BoundaryPolicyError(
                "JCS_CONTAINER_DEPTH_EXCEEDED",
                f"container depth {observed_depth} exceeds configured limit {max_depth}",
                path=path,
                max_depth=max_depth,
                observed_depth=observed_depth,
            )

        active.add(identity)
        try:
            if isinstance(value, dict):
                for key, item in value.items():
                    walk(item, observed_depth, _member_path(path, key))
            else:
                for index, item in enumerate(value):
                    walk(item, observed_depth, f"{path}[{index}]")
        finally:
            active.remove(identity)

    walk(root, 0, "$")


class GuardedCanonicalizer:
    """Run a guard and then the real external normalizer.

    Candidate A uses iterative validation with no depth limit.
    Candidate B uses recursive validation with an explicit depth limit.
    Candidate C uses iterative validation with that same explicit limit.
    """

    def __init__(
        self,
        *,
        validator: str,
        max_depth: int | None,
        normalizer: Normalizer = rfc8785.dumps,
    ) -> None:
        if validator not in {"iterative", "recursive"}:
            raise ValueError("validator must be 'iterative' or 'recursive'")
        self.validator = validator
        self.max_depth = max_depth
        self.normalizer = normalizer
        self.external_calls = 0

    def canonicalize(self, value: Any) -> str:
        if self.validator == "iterative":
            validate_iterative(value, max_depth=self.max_depth)
        else:
            validate_recursive(value, max_depth=self.max_depth)  # type: ignore[arg-type]
        self.external_calls += 1
        encoded = self.normalizer(value)
        if not isinstance(encoded, bytes):
            raise TypeError("experimental normalizer must return bytes")
        return encoded.decode("utf-8", "strict")
