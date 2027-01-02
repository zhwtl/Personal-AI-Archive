#!/usr/bin/env python3
"""Offline RFC 8785 differential PoC for PAI's restricted JCS implementation."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import importlib.metadata
import json
import math
import platform
import random
import struct
import sys
import timeit
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import archive_rules as pai  # noqa: E402

try:
    import rfc8785
except ImportError as exc:  # pragma: no cover - command-line setup error
    raise SystemExit(
        "rfc8785 is required in an isolated environment; see experiments/jcs-poc/README.md"
    ) from exc


EXPECTED_CANDIDATE = "0.1.4"
WHEEL_SHA256 = "520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48"
REFERENCE_NAMES = ("arrays", "french", "structures", "unicode", "values", "weird")
FUZZ_SEED = 310001
FUZZ_CASES = 2000


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def attempt_pai(value: Any) -> dict[str, Any]:
    try:
        text = pai.jcs_canonicalize(value)
        data = text.encode("utf-8")
    except Exception as exc:  # The experiment records both public and lower-level errors.
        return {"accepted": False, "error_type": type(exc).__name__, "error": str(exc)}
    return {
        "accepted": True,
        "canonical_text": text,
        "canonical_utf8_hex": data.hex(),
        "sha256": sha256(data),
    }


def attempt_external(value: Any) -> dict[str, Any]:
    try:
        data = rfc8785.dumps(value)
    except Exception as exc:
        return {"accepted": False, "error_type": type(exc).__name__, "error": str(exc)}
    if not isinstance(data, bytes):
        raise AssertionError(f"rfc8785.dumps returned {type(data).__name__}, expected bytes")
    return {
        "accepted": True,
        "canonical_text": data.decode("utf-8"),
        "canonical_utf8_hex": data.hex(),
        "sha256": sha256(data),
    }


def designed_allowed_cases() -> list[tuple[str, Any]]:
    cases: list[tuple[str, Any]] = [
        ("basic/empty-object", {}),
        ("basic/empty-array", []),
        ("basic/simple-object", {"b": 2, "a": 1}),
        ("basic/nested-object-array", {"outer": [{"x": True}, [None, 7]]}),
        ("basic/string-scalar", "plain"),
        ("basic/boolean-true", True),
        ("basic/boolean-false", False),
        ("basic/null", None),
        ("basic/mixed-types", {"s": "x", "b": False, "n": None, "i": 0, "a": [1]}),
        ("basic/reordered-keys", {"z": 1, "a": 2, "m": 3}),
        ("unicode/ascii", "abcXYZ019 ~!@#$%^&*()-_=+|[]{};:' ,.<>/?"),
        ("unicode/chinese", "词表/中文档案"),
        ("unicode/multilingual", "Ελληνικά العربية 日本語 한국어"),
        ("unicode/supplementary", "😀𐐷"),
        ("unicode/combining-sequence", "A\u030a e\u0301"),
        ("unicode/precomposed", "Å é"),
        ("unicode/quote-backslash-slash", '"\\/'),
        ("unicode/line-paragraph-separators", "\u2028\u2029"),
        ("unicode/del-not-escaped", "\u007f"),
        ("keys/ascii", {"z": 1, "A": 2, "a": 3, "0": 4}),
        ("keys/bmp", {"é": 1, "ö": 2, "€": 3, "דּ": 4}),
        ("keys/supplementary-vs-bmp", {"\ue000": 1, "\U00010000": 2, "😀": 3}),
        (
            "keys/insertion-order-a",
            {"a": 1, "é": 2, "€": 3, "\U00010000": 4, "😀": 5},
        ),
        (
            "keys/insertion-order-b",
            {"😀": 5, "\U00010000": 4, "€": 3, "é": 2, "a": 1},
        ),
        ("numbers/zero", 0),
        ("numbers/positive-one", 1),
        ("numbers/negative-one", -1),
        ("numbers/max-safe", 2**53 - 1),
        ("numbers/min-safe", -(2**53 - 1)),
        ("numbers/extremes-in-structure", {"hi": 2**53 - 1, "lo": -(2**53 - 1), "z": 0}),
    ]
    for code_point in range(0x20):
        cases.append((f"controls/u{code_point:04x}", chr(code_point)))
    return cases


def designed_rejected_cases() -> list[tuple[str, Any]]:
    return [
        ("numbers/positive-2^53", 2**53),
        ("numbers/negative-2^53", -(2**53)),
        ("numbers/large-positive", 2**54),
        ("numbers/large-negative", -(2**54)),
        ("float/one-point-zero", 1.0),
        ("float/negative-zero", -0.0),
        ("float/one-point-five", 1.5),
        ("float/large-scientific", 1e30),
        ("float/small-scientific", 2e-3),
        ("float/tiny-rfc-example", 1e-27),
        ("float/nan", float("nan")),
        ("float/positive-infinity", float("inf")),
        ("float/negative-infinity", float("-inf")),
        ("unicode/lone-high-surrogate-value", "\ud800"),
        ("unicode/lone-low-surrogate-key", {"\udc00": 1}),
        ("types/non-string-key", {1: "x"}),
        ("types/set", {1, 2}),
        ("types/decimal", Decimal("1.1")),
    ]


def differential_case(case_id: str, value: Any) -> dict[str, Any]:
    left = attempt_pai(value)
    right = attempt_external(value)
    both_accepted = left["accepted"] and right["accepted"]
    return {
        "id": case_id,
        "pai": left,
        "rfc8785": right,
        "checks": {
            "canonical_string_equal": (
                left.get("canonical_text") == right.get("canonical_text") if both_accepted else None
            ),
            "canonical_utf8_equal": (
                left.get("canonical_utf8_hex") == right.get("canonical_utf8_hex")
                if both_accepted
                else None
            ),
            "sha256_equal": left.get("sha256") == right.get("sha256") if both_accepted else None,
        },
    }


def run_designed_allowed() -> dict[str, Any]:
    results = [differential_case(case_id, value) for case_id, value in designed_allowed_cases()]
    failures = [
        row["id"]
        for row in results
        if not row["pai"]["accepted"]
        or not row["rfc8785"]["accepted"]
        or not all(row["checks"].values())
    ]
    return {"total": len(results), "passed": len(results) - len(failures), "failed": len(failures), "failures": failures, "cases": results}


def run_designed_rejected() -> dict[str, Any]:
    results = [differential_case(case_id, value) for case_id, value in designed_rejected_cases()]
    passed = [row for row in results if not row["pai"]["accepted"]]
    return {
        "total": len(results),
        "pai_rejected": len(passed),
        "pai_unexpectedly_accepted": [row["id"] for row in results if row["pai"]["accepted"]],
        "external_accepted": [row["id"] for row in results if row["rfc8785"]["accepted"]],
        "external_rejected": [row["id"] for row in results if not row["rfc8785"]["accepted"]],
        "cases": results,
    }


def generated_value(rng: random.Random, depth: int) -> Any:
    alphabet = [
        "a", "Z", "0", " ", '"', "\\", "/", "\n", "\x00", "é", "e\u0301",
        "中", "€", "\u2028", "\u2029", "\ue000", "\U00010000", "😀", "דּ", "\u007f",
    ]

    def text() -> str:
        return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 6)))

    if depth <= 0 or rng.random() < 0.42:
        kind = rng.randrange(7)
        if kind == 0:
            return None
        if kind == 1:
            return False
        if kind == 2:
            return True
        if kind == 3:
            return rng.randint(-(2**53 - 1), 2**53 - 1)
        if kind in (4, 5):
            return text()
        return rng.choice([0, 1, -1, 2**53 - 1, -(2**53 - 1)])
    if rng.random() < 0.42:
        return [generated_value(rng, depth - 1) for _ in range(rng.randint(0, 4))]
    obj: dict[str, Any] = {}
    for _ in range(rng.randint(0, 4)):
        obj[text()] = generated_value(rng, depth - 1)
    return obj


def run_generated() -> dict[str, Any]:
    rng = random.Random(FUZZ_SEED)
    failures: list[dict[str, Any]] = []
    digest_accumulator = hashlib.sha256()
    for index in range(FUZZ_CASES):
        value = generated_value(rng, 4)
        row = differential_case(f"generated/{index:04d}", value)
        left = row["pai"]
        right = row["rfc8785"]
        if (not left["accepted"] or not right["accepted"] or not all(row["checks"].values())):
            failures.append({"index": index, **row})
        if right["accepted"]:
            digest_accumulator.update(bytes.fromhex(right["canonical_utf8_hex"]))
            digest_accumulator.update(b"\x00")
    return {
        "seed": FUZZ_SEED,
        "max_depth": 4,
        "total": FUZZ_CASES,
        "passed": FUZZ_CASES - len(failures),
        "failed": len(failures),
        "failures": failures,
        "ordered_canonical_bytes_sha256": digest_accumulator.hexdigest(),
    }


def run_reference_vectors() -> dict[str, Any]:
    base = HERE / "reference"
    cases: list[dict[str, Any]] = []
    pai_in_scope = 0
    pai_equal = 0
    for name in REFERENCE_NAMES:
        input_bytes = (base / "input" / f"{name}.json").read_bytes()
        expected = (base / "output" / f"{name}.json").read_bytes()
        outhex = bytes.fromhex((base / "outhex" / f"{name}.txt").read_text(encoding="ascii").strip())
        value = json.loads(input_bytes)
        external = attempt_external(value)
        left = attempt_pai(value)
        external_pass = external.get("accepted") and external.get("canonical_utf8_hex") == expected.hex()
        if left.get("accepted"):
            pai_in_scope += 1
            pai_equal += int(left.get("canonical_utf8_hex") == expected.hex())
        cases.append(
            {
                "name": name,
                "expected_forms_equal": expected == outhex,
                "rfc8785": {**external, "matches_expected": external_pass},
                "pai": left,
                "pai_matches_expected_when_in_scope": (
                    left.get("canonical_utf8_hex") == expected.hex() if left.get("accepted") else None
                ),
            }
        )
    return {
        "source": "trailofbits/rfc8785.py v0.1.4 test/assets, commit 4d9b161f6054301d98d0566e813d020fb019ee10",
        "total": len(cases),
        "rfc8785_passed": sum(bool(row["rfc8785"]["matches_expected"]) for row in cases),
        "rfc8785_failed": sum(not bool(row["rfc8785"]["matches_expected"]) for row in cases),
        "rfc8785_uncovered": 0,
        "pai_in_scope": pai_in_scope,
        "pai_equal_when_in_scope": pai_equal,
        "pai_rejected_by_existing_float_policy": len(cases) - pai_in_scope,
        "pai_mismatches_when_in_scope": pai_in_scope - pai_equal,
        "cases": cases,
    }


RFC_FLOAT_VECTORS = (
    ("0000000000000000", b"0"),
    ("8000000000000000", b"0"),
    ("0000000000000001", b"5e-324"),
    ("8000000000000001", b"-5e-324"),
    ("7fefffffffffffff", b"1.7976931348623157e+308"),
    ("ffefffffffffffff", b"-1.7976931348623157e+308"),
    ("4340000000000000", b"9007199254740992"),
    ("c340000000000000", b"-9007199254740992"),
    ("4430000000000000", b"295147905179352830000"),
    ("7fffffffffffffff", None),
    ("7ff0000000000000", None),
    ("44b52d02c7e14af5", b"9.999999999999997e+22"),
    ("44b52d02c7e14af6", b"1e+23"),
    ("44b52d02c7e14af7", b"1.0000000000000001e+23"),
    ("444b1ae4d6e2ef4e", b"999999999999999700000"),
    ("444b1ae4d6e2ef4f", b"999999999999999900000"),
    ("444b1ae4d6e2ef50", b"1e+21"),
    ("3eb0c6f7a0b5ed8c", b"9.999999999999997e-7"),
    ("3eb0c6f7a0b5ed8d", b"0.000001"),
    ("41b3de4355555553", b"333333333.3333332"),
    ("41b3de4355555554", b"333333333.33333325"),
    ("41b3de4355555555", b"333333333.3333333"),
    ("41b3de4355555556", b"333333333.3333334"),
    ("41b3de4355555557", b"333333333.33333343"),
    ("becbf647612f3696", b"-0.0000033333333333333333"),
    ("43143ff3c1cb0959", b"1424953923781206.2"),
)


def run_rfc_float_vectors() -> dict[str, Any]:
    cases: list[dict[str, Any]] = []
    for hex_ieee, expected in RFC_FLOAT_VECTORS:
        (number,) = struct.unpack(">d", bytes.fromhex(hex_ieee))
        if expected is None:
            try:
                external = rfc8785.dumps(number)
                passed = False
                actual: Any = external.hex()
            except Exception as exc:
                actual = {"error_type": type(exc).__name__, "error": str(exc)}
                passed = isinstance(exc, rfc8785.FloatDomainError)
            expected_text = None
        else:
            expected_text = expected.decode("ascii")
            actual = rfc8785.dumps(number).decode("ascii")
            passed = actual == expected_text
        cases.append(
            {
                "hex_ieee": hex_ieee,
                "expected": expected_text,
                "expected_error": expected is None,
                "actual": actual,
                "passed": passed,
            }
        )
    failed = sum(not row["passed"] for row in cases)
    return {"total": len(cases), "passed": len(cases) - failed, "failed": failed, "cases": cases}


def manifest_check() -> dict[str, Any]:
    unsigned = {
        "schema_version": "0.3.0-draft",
        "manifest_id": "pai:man:0193f0a0-0000-7000-8000-000000000101",
        "resource_id": "pai:r:0193f0a0-0000-7000-8000-000000000001",
        "generated_at": "2027-01-01T00:00:00Z",
        "bundle_label": "PAI-31 synthetic PoC fixture",
        "canonicalization": {
            "json_canonicalization": "RFC8785",
            "encoding": "UTF-8",
            "digest_algorithm": "SHA-256",
            "digest_scope": "manifest_without_canonical_digest",
            "digest_field": "canonical_digest",
            "path_normalization": "portable-windows-safe-relative-nfc-v2",
            "path_comparison": "case-sensitive-unicode-scalar",
            "file_order": "path-utf8-bytes-ascending",
            "symlinks": "forbidden-and-not-followed",
        },
        "files": [
            {
                "entry_type": "regular_file",
                "path": "config.json",
                "size_bytes": 0,
                "sha256": hashlib.sha256(b"").hexdigest(),
                "role": "synthetic_poc_fixture",
            },
            {
                "entry_type": "regular_file",
                "path": "词表/tokenizer.json",
                "size_bytes": 0,
                "sha256": hashlib.sha256(b"").hexdigest(),
                "role": "synthetic_poc_fixture",
            },
        ],
    }
    sealed = pai.seal_manifest(unsigned)
    digest_input = pai.manifest_digest_input(sealed)
    pai_bytes = pai.jcs_canonicalize(digest_input).encode("utf-8")
    external_bytes = rfc8785.dumps(digest_input)
    external_digest = sha256(external_bytes)
    checks = {
        "sealed_manifest_valid": pai.validate_manifest(sealed) == [],
        "digest_field_excluded": "canonical_digest" not in digest_input,
        "canonical_utf8_equal": pai_bytes == external_bytes,
        "external_sha256_equals_pai_digest": external_digest == sealed["canonical_digest"]["value"],
        "pai_direct_digest_equals_sealed": pai.compute_manifest_digest(digest_input)
        == sealed["canonical_digest"]["value"],
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "canonical_utf8_sha256": sha256(pai_bytes),
        "sealed_digest": sealed["canonical_digest"]["value"],
    }


PERF_VALUE = {
    "schema_version": "synthetic-poc",
    "files": [
        {"path": "config.json", "size_bytes": 2, "sha256": "a" * 64, "role": "fixture"},
        {"path": "词表/tokenizer.json", "size_bytes": 7, "sha256": "b" * 64, "role": "fixture"},
    ],
    "metadata": {"b": True, "a": None, "text": "A\u030a € 😀\n"},
}


def benchmark() -> dict[str, Any]:
    iterations = 2000
    repeats = 7
    left = lambda: pai.jcs_canonicalize(PERF_VALUE).encode("utf-8")
    right = lambda: rfc8785.dumps(PERF_VALUE)
    assert left() == right()
    pai_samples = timeit.repeat(left, number=iterations, repeat=repeats)
    external_samples = timeit.repeat(right, number=iterations, repeat=repeats)
    pai_median = sorted(pai_samples)[repeats // 2] / iterations
    external_median = sorted(external_samples)[repeats // 2] / iterations
    return {
        "method": "timeit.repeat; same process; median of 7 repeats of 2000 calls",
        "pai_nanoseconds_per_call": round(pai_median * 1e9),
        "rfc8785_nanoseconds_per_call": round(external_median * 1e9),
        "pai_over_rfc8785_ratio": round(pai_median / external_median, 3),
        "interpretation_limit": "Microbenchmark on one Windows/Python environment; not a throughput or production guarantee.",
    }


def metadata_snapshot() -> dict[str, Any]:
    dist = importlib.metadata.distribution("rfc8785")
    installed = sorted(
        f"{item.metadata['Name']}=={item.version}" for item in importlib.metadata.distributions()
    )
    requirements = dist.requires or []
    runtime_requirements = [item for item in requirements if 'extra ==' not in item]
    return {
        "candidate": {
            "distribution": "rfc8785",
            "version": dist.version,
            "tag": "v0.1.4",
            "official_repository": "https://github.com/trailofbits/rfc8785.py",
            "source_commit": "4d9b161f6054301d98d0566e813d020fb019ee10",
            "license": "Apache-2.0",
            "wheel_sha256": WHEEL_SHA256,
            "runtime_requirements": runtime_requirements,
            "optional_requirements_not_installed": [item for item in requirements if item not in runtime_requirements],
            "public_interface": ["dumps(obj) -> bytes", "dump(obj, binary_sink) -> None"],
        },
        "experiment": {
            "date_utc": datetime.now(timezone.utc).date().isoformat(),
            "python": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "operating_system": platform.system(),
            "platform_release": platform.release(),
            "machine": platform.machine(),
            "isolated_distributions": installed,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write the JSON result to this path instead of stdout")
    args = parser.parse_args()
    if importlib.metadata.version("rfc8785") != EXPECTED_CANDIDATE:
        raise SystemExit(f"this recorded PoC requires rfc8785=={EXPECTED_CANDIDATE}")

    metadata = metadata_snapshot()
    allowed = run_designed_allowed()
    rejected = run_designed_rejected()
    generated = run_generated()
    reference = run_reference_vectors()
    float_vectors = run_rfc_float_vectors()
    manifest = manifest_check()

    external_error_counts = Counter(
        row["rfc8785"].get("error_type", "accepted") for row in rejected["cases"]
    )
    results = {
        "status": "POC REPORT — NO PRODUCTION ADOPTION APPROVED",
        "baseline_commit": "d1badcc50d6a488c96b0bf3e6a8eff5997b69c0a",
        "metadata": metadata,
        "preserved_pai_policy": {
            "accepted_types": ["object", "array", "string", "boolean", "null", "safe integer"],
            "maximum_abs_integer": pai.MAX_SAFE_INTEGER,
            "floats_rejected": True,
            "manifest_digest_algorithm": "SHA-256",
            "manifest_digest_exclusion": "top-level canonical_digest",
        },
        "designed_pai_allowed": allowed,
        "designed_pai_rejected": {**rejected, "external_outcome_counts": dict(external_error_counts)},
        "deterministic_generated": generated,
        "public_reference_vectors": reference,
        "rfc_float_vectors": float_vectors,
        "manifest_digest_preservation": manifest,
        "performance_microbenchmark": benchmark(),
        "recommendation": {
            "code": "B",
            "text": "Suitable for reuse only behind an independent PAI input-validation layer.",
            "production_adoption_approved": False,
        },
    }
    rendered = json.dumps(results, ensure_ascii=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    checks = [
        allowed["failed"] == 0,
        rejected["pai_unexpectedly_accepted"] == [],
        generated["failed"] == 0,
        reference["rfc8785_failed"] == 0,
        reference["pai_mismatches_when_in_scope"] == 0,
        float_vectors["failed"] == 0,
        manifest["passed"],
        all(row["expected_forms_equal"] for row in reference["cases"]),
    ]
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
