"""Prototype PAI policy adapter around RFC 8785 canonicalization.

This module is experimental. It is not imported by production code.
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


class _Diagnostic:
    """Common diagnostic fields; subclasses keep distinct exception types."""

    stage: str
    code: str
    path: str | None
    reason: str
    original_type: str | None
    original_message: str | None

    def diagnostic(self) -> dict[str, Any]:
        return {
            "type": type(self).__name__,
            "stage": self.stage,
            "code": self.code,
            "path": self.path,
            "reason": self.reason,
            "original_type": self.original_type,
            "original_message": self.original_message,
            "message": str(self),
        }


class PaiInputPolicyError(pai.ArchiveRuleError, _Diagnostic):
    """PAI rejected the value before the external normalizer was called."""

    stage = "pai_input_policy"

    def __init__(
        self,
        code: str,
        reason: str,
        *,
        path: str = "$",
        original: BaseException | None = None,
    ) -> None:
        self.code = code
        self.path = path
        self.reason = reason
        self.original_type = type(original).__name__ if original is not None else None
        self.original_message = str(original) if original is not None else None
        super().__init__([f"{code} at {path}: {reason}"])


class ExternalNormalizerError(_Diagnostic, ValueError):
    """The external normalizer failed after PAI input validation succeeded."""

    stage = "external_rfc8785"

    def __init__(
        self,
        code: str,
        reason: str,
        *,
        original: BaseException,
    ) -> None:
        self.code = code
        self.path = None
        self.reason = reason
        self.original_type = type(original).__name__
        self.original_message = str(original)
        super().__init__(f"{code}: {reason}; original={self.original_type}: {self.original_message}")


class AdapterContractError(_Diagnostic, ValueError):
    """The adapter's own output contract was violated; no value is returned."""

    stage = "adapter_output_contract"

    def __init__(
        self,
        code: str,
        reason: str,
        *,
        original: BaseException | None = None,
    ) -> None:
        self.code = code
        self.path = None
        self.reason = reason
        self.original_type = type(original).__name__ if original is not None else None
        self.original_message = str(original) if original is not None else None
        super().__init__(f"{code}: {reason}")


def _member_path(parent: str, key: str) -> str:
    return f"{parent}[{json.dumps(key, ensure_ascii=True)}]"


def _policy_error(
    code: str,
    reason: str,
    path: str,
    original: BaseException | None = None,
) -> PaiInputPolicyError:
    return PaiInputPolicyError(code, reason, path=path, original=original)


def _validate_unicode(value: str, path: str) -> None:
    try:
        value.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise _policy_error(
            "JCS_STRING_INVALID_UNICODE",
            "JCS strings must contain only Unicode scalar values encodable as UTF-8",
            path,
            exc,
        ) from exc


def validate_pai_jcs_input(value: Any, path: str = "$") -> None:
    """Validate the complete tree without invoking a serializer.

    The accepted type branches intentionally mirror `archive_rules.jcs_canonicalize`:
    None, bool, safe int, str, list/tuple, and dict with string keys. Floats and
    every other type are rejected before recursion can return.
    """

    if value is None or value is True or value is False:
        return
    if isinstance(value, int):
        if abs(value) > pai.MAX_SAFE_INTEGER:
            raise _policy_error(
                "JCS_INTEGER_OUT_OF_RANGE",
                "JCS integer outside IEEE-754 safe integer range",
                path,
            )
        return
    if isinstance(value, float):
        raise _policy_error(
            "JCS_FLOAT_FORBIDDEN",
            "JCS floats are not part of the PAI manifest profile",
            path,
        )
    if isinstance(value, str):
        _validate_unicode(value, path)
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            validate_pai_jcs_input(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        # This is the same whole-object key-type gate used by the current JCS function.
        if not all(isinstance(key, str) for key in value):
            raise _policy_error(
                "JCS_OBJECT_KEY_NOT_STRING",
                "JCS object keys must be strings",
                path,
            )
        for key in value:
            _validate_unicode(key, _member_path(path, key))
        for key, item in value.items():
            validate_pai_jcs_input(item, _member_path(path, key))
        return
    raise _policy_error(
        "JCS_UNSUPPORTED_TYPE",
        f"unsupported JCS value type: {type(value).__name__}",
        path,
    )


class JcsAdapter:
    """Validate PAI policy first, then obtain canonical bytes from rfc8785."""

    def __init__(self, normalizer: Normalizer = rfc8785.dumps) -> None:
        self._normalizer = normalizer

    def canonicalize(self, value: Any) -> str:
        # Policy validation is deliberately outside the external-call try block.
        # Its structured errors therefore cannot be reclassified as library failures.
        validate_pai_jcs_input(value)

        try:
            encoded = self._normalizer(value)
        except rfc8785.CanonicalizationError as exc:
            raise ExternalNormalizerError(
                "JCS_EXTERNAL_CANONICALIZATION_REJECTED",
                "external normalizer rejected an input that passed PAI policy validation",
                original=exc,
            ) from exc
        except Exception as exc:
            raise ExternalNormalizerError(
                "JCS_EXTERNAL_UNEXPECTED_FAILURE",
                "external normalizer raised an unexpected exception",
                original=exc,
            ) from exc

        if not isinstance(encoded, bytes):
            raise AdapterContractError(
                "JCS_ADAPTER_OUTPUT_NOT_BYTES",
                f"external normalizer returned {type(encoded).__name__}, expected bytes",
            )
        try:
            return encoded.decode("utf-8", "strict")
        except UnicodeDecodeError as exc:
            raise AdapterContractError(
                "JCS_ADAPTER_OUTPUT_INVALID_UTF8",
                "external normalizer returned bytes that are not valid UTF-8",
                original=exc,
            ) from exc


def canonicalize(value: Any) -> str:
    """Convenience entry point used by the PAI-33 harness."""

    return JcsAdapter().canonicalize(value)
