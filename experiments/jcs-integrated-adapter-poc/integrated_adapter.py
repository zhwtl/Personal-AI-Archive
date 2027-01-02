"""PAI-38 end-to-end JCS adapter PoC.

Thin composition of the existing PAI-33 exception/output boundary and PAI-37 C.
No production module imports this file.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib.util
from pathlib import Path
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
PAI33_ADAPTER = ROOT / "experiments" / "jcs-adapter-poc" / "adapter.py"
PAI37_VALIDATORS = ROOT / "experiments" / "jcs-frame-layout-optimization" / "optimized_validators.py"
BOUNDARY_DIR = ROOT / "experiments" / "jcs-container-boundaries"
for path in (
    str(ROOT / "experiments" / "jcs-frame-layout-optimization"),
    str(BOUNDARY_DIR),
    str(ROOT / "tools"),
):
    if path not in sys.path:
        sys.path.insert(0, path)


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PAI33 = _load_module("pai33_adapter_boundary", PAI33_ADAPTER)
PAI37 = _load_module("pai37_compact_lazy_validator", PAI37_VALIDATORS)

import rfc8785  # noqa: E402
from candidates import BoundaryPolicyError  # noqa: E402


class IntegratedInputPolicyError(PAI33.PaiInputPolicyError):
    """PAI-33 policy exception carrying PAI-37 depth diagnostics when present."""

    def __init__(
        self,
        code: str,
        reason: str,
        *,
        path: str,
        original: BaseException | None = None,
        max_depth: int | None = None,
        observed_depth: int | None = None,
    ) -> None:
        super().__init__(code, reason, path=path, original=original)
        self.max_depth = max_depth
        self.observed_depth = observed_depth

    def diagnostic(self) -> dict[str, Any]:
        value = super().diagnostic()
        value["max_depth"] = self.max_depth
        value["observed_depth"] = self.observed_depth
        return value


@dataclass(frozen=True)
class CanonicalizationResult:
    canonical_utf8: bytes
    sha256: str


class IntegratedJcsAdapter:
    """Validate with PAI-37 C, normalize externally, check output, then hash."""

    def __init__(
        self,
        *,
        max_depth: int | None,
        normalizer: Callable[[Any], bytes] = rfc8785.dumps,
        digest_factory: Callable[[bytes], Any] = hashlib.sha256,
    ) -> None:
        self.max_depth = max_depth
        self.normalizer = normalizer
        self.digest_factory = digest_factory
        self.external_calls = 0
        self.digest_calls = 0

    def _translate_policy_error(self, exc: BoundaryPolicyError) -> IntegratedInputPolicyError:
        original = exc.__cause__ if isinstance(exc.__cause__, UnicodeEncodeError) else None
        return IntegratedInputPolicyError(
            exc.code,
            exc.reason,
            path=exc.path,
            original=original,
            max_depth=getattr(exc, "max_depth", None),
            observed_depth=getattr(exc, "observed_depth", None),
        )

    def canonicalize(self, value: Any) -> CanonicalizationResult:
        try:
            PAI37.validate_compact_lazy(value, max_depth=self.max_depth)
        except BoundaryPolicyError as exc:
            raise self._translate_policy_error(exc) from exc

        self.external_calls += 1
        try:
            encoded = self.normalizer(value)
        except rfc8785.CanonicalizationError as exc:
            raise PAI33.ExternalNormalizerError(
                "JCS_EXTERNAL_CANONICALIZATION_REJECTED",
                "external normalizer rejected an input that passed PAI policy validation",
                original=exc,
            ) from exc
        except Exception as exc:
            raise PAI33.ExternalNormalizerError(
                "JCS_EXTERNAL_UNEXPECTED_FAILURE",
                "external normalizer raised an unexpected exception",
                original=exc,
            ) from exc

        if not isinstance(encoded, bytes):
            raise PAI33.AdapterContractError(
                "JCS_ADAPTER_OUTPUT_NOT_BYTES",
                f"external normalizer returned {type(encoded).__name__}, expected bytes",
            )
        try:
            encoded.decode("utf-8", "strict")
        except UnicodeDecodeError as exc:
            raise PAI33.AdapterContractError(
                "JCS_ADAPTER_OUTPUT_INVALID_UTF8",
                "external normalizer returned bytes that are not valid UTF-8",
                original=exc,
            ) from exc

        # Digest and result are created only after policy, external call, byte
        # type, and strict UTF-8 checks have all succeeded.
        self.digest_calls += 1
        digest = self.digest_factory(encoded).hexdigest()
        return CanonicalizationResult(canonical_utf8=encoded, sha256=digest)
