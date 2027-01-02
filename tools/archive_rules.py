#!/usr/bin/env python3
"""Independent business rules for Personal AI Archive draft 0.2.0.

JSON Schema validates record shape. This module intentionally handles rules that
need canonical bytes, multiple records, time, authority, or computation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata
from typing import Any, Iterable, Mapping


MAX_SAFE_INTEGER = 9007199254740991
MAX_BUFFER_DAYS = 3650
MAX_AUTHORIZATION_VALID_DAYS = 366
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
IDENTITY_RE = re.compile(r"^[^\W_][\w.@:-]{0,127}$", re.UNICODE)
REPLICA_STATES = {
    "active",
    "damaged",
    "removal_pending",
    "removed_verified",
    "removal_unverified",
    "inaccessible",
}
RETENTION_STATES = {
    "not_in_retention",
    "retained",
    "pending_assessment",
    "pre_deletion",
    "retention_ended",
}
COMPARISON_OUTCOMES = {"improved", "regressed", "unchanged", "unknown"}
SUBSTITUTION_ASSESSMENTS = {"full", "partial", "none", "unknown"}
DECIMAL_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
PROOF_ID_RE = re.compile(r"^pai:proof:[0-9a-f-]+$")
REPLICA_EVENT_ID_RE = re.compile(r"^pai:revt:[0-9a-f-]+$")


class ArchiveRuleError(ValueError):
    """Raised by seal/validation helpers that return no partial result."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def _jcs_string(value: str) -> str:
    # Encoding also rejects lone surrogates; valid JSON interchange should use
    # Unicode scalar values, and RFC 8785 emits UTF-8 without normalization.
    value.encode("utf-8", "strict")
    pieces = ['"']
    escapes = {
        '"': '\\"',
        "\\": "\\\\",
        "\b": "\\b",
        "\t": "\\t",
        "\n": "\\n",
        "\f": "\\f",
        "\r": "\\r",
    }
    for char in value:
        if char in escapes:
            pieces.append(escapes[char])
        elif ord(char) < 0x20:
            pieces.append(f"\\u{ord(char):04x}")
        else:
            pieces.append(char)
    pieces.append('"')
    return "".join(pieces)


def jcs_canonicalize(value: Any) -> str:
    """Return RFC 8785 JSON for the PAI manifest data subset.

    PAI manifests contain objects, arrays, Unicode strings, booleans, null and
    safe integers only. Floats (whose ECMAScript number formatting is outside
    this small standard-library implementation) are rejected explicitly.
    """

    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise ArchiveRuleError(["JCS integer outside IEEE-754 safe integer range"])
        return str(value)
    if isinstance(value, float):
        raise ArchiveRuleError(["JCS floats are not part of the PAI manifest profile"])
    if isinstance(value, str):
        return _jcs_string(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(jcs_canonicalize(item) for item in value) + "]"
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise ArchiveRuleError(["JCS object keys must be strings"])
        # RFC 8785 sorts properties by UTF-16 code units. Big-endian UTF-16
        # bytes compare in the same order as unsigned code units.
        keys = sorted(value, key=lambda key: key.encode("utf-16-be", "strict"))
        return "{" + ",".join(
            _jcs_string(key) + ":" + jcs_canonicalize(value[key]) for key in keys
        ) + "}"
    raise ArchiveRuleError([f"unsupported JCS value type: {type(value).__name__}"])


def manifest_digest_input(manifest: dict[str, Any]) -> dict[str, Any]:
    """Remove exactly the top-level canonical_digest field, without mutation."""

    return {key: value for key, value in manifest.items() if key != "canonical_digest"}


def compute_manifest_digest(manifest_without_digest: dict[str, Any]) -> str:
    canonical = jcs_canonicalize(manifest_without_digest)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def seal_manifest(manifest_without_digest: dict[str, Any]) -> dict[str, Any]:
    """Return a copy with canonical_digest computed after structural checks.

    Path and file-order checks are run first. There is no digest self-reference:
    canonical_digest is excluded from its own input.
    """

    if "canonical_digest" in manifest_without_digest:
        raise ArchiveRuleError(["unsigned manifest already contains canonical_digest"])
    candidate = dict(manifest_without_digest)
    candidate["canonical_digest"] = {"algorithm": "SHA-256", "value": "0" * 64}
    errors = [
        error
        for error in validate_manifest(candidate, verify_digest=False)
        if not error.startswith("canonical digest mismatch")
    ]
    if errors:
        raise ArchiveRuleError(errors)
    sealed = dict(manifest_without_digest)
    sealed["canonical_digest"] = {
        "algorithm": "SHA-256",
        "value": compute_manifest_digest(manifest_without_digest),
    }
    validate_manifest_or_raise(sealed)
    return sealed


_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "CONIN$",
    "CONOUT$",
    "CLOCK$",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
    *(f"COM{s}" for s in "¹²³"),
    *(f"LPT{s}" for s in "¹²³"),
}

_WINDOWS_FORBIDDEN_IN_SEGMENT = set('<>:"|?*')


def validate_manifest_path(path: str) -> list[str]:
    """Validate portable-windows-safe-relative-nfc-v2 without rewriting it."""

    errors: list[str] = []
    if not isinstance(path, str) or not path:
        return ["path must be a non-empty string"]
    try:
        unicodedata.normalize("NFC", path).encode("utf-8", "strict")
    except UnicodeError:
        return [f"path contains invalid Unicode: {path!r}"]
    if unicodedata.normalize("NFC", path) != path:
        errors.append(f"path is not NFC-normalized: {path!r}")
    if path.startswith("/") or path.endswith("/"):
        errors.append(f"path must be relative without an edge slash: {path!r}")
    if "\\" in path:
        errors.append(f"path must use forward slashes: {path!r}")
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in path):
        errors.append(f"path contains a control character: {path!r}")
    bad_characters = sorted({char for char in path if char in _WINDOWS_FORBIDDEN_IN_SEGMENT})
    if bad_characters:
        errors.append(f"path contains characters forbidden by the portable Windows-safe subset {bad_characters!r}: {path!r}")
    segments = path.split("/")
    for segment in segments:
        if not segment or segment in {".", ".."}:
            errors.append(f"path has an empty, dot, or parent segment: {path!r}")
            continue
        if segment.endswith((".", " ")):
            errors.append(f"path segment has a Windows-ambiguous trailing dot/space: {path!r}")
        # Check the device stem before the first dot and ignore trailing spaces.
        # Superscript 1/2/3 forms are in the explicit portable subset set.
        stem = segment.split(".", 1)[0].rstrip(" ").upper()
        if stem in _WINDOWS_RESERVED:
            errors.append(f"path uses a portable-filesystem reserved name: {path!r}")
    return errors


def ntfs_alias_collisions(paths: list[str]) -> list[list[str]]:
    """Return groups that need an explicit mapping before NTFS materialization.

    Manifest comparison stays case-sensitive. This helper is only for a
    case-insensitive materialization target; it never changes manifest identity.
    """

    grouped: dict[str, list[str]] = {}
    for path in paths:
        grouped.setdefault(path.casefold(), []).append(path)
    return [group for group in grouped.values() if len(set(group)) > 1]


def validate_materialization_paths(paths: Iterable[str], *, target: str = "ntfs") -> list[str]:
    """Detect target-filesystem alias collisions before any file is written.

    This never renames or merges paths. NTFS and other case-insensitive
    targets use a deliberately conservative Unicode case-fold check. POSIX
    targets compare the original case-sensitive strings.
    """

    items = list(paths)
    errors: list[str] = []
    for path in items:
        for problem in validate_manifest_path(path):
            errors.append(f"{path}: {problem}")
    if target.casefold() in {"ntfs", "windows", "casefold", "case-insensitive"}:
        for group in ntfs_alias_collisions(items):
            errors.append(f"target {target} materialization collision; explicit mapping required, no silent merge: {group!r}")
    elif target.casefold() not in {"posix", "case-sensitive"}:
        errors.append(f"unknown materialization target: {target!r}")
    return errors


def validate_manifest(manifest: dict[str, Any], *, verify_digest: bool = True) -> list[str]:
    errors: list[str] = []
    expected_profiles = {
        "json_canonicalization": "RFC8785",
        "encoding": "UTF-8",
        "digest_algorithm": "SHA-256",
        "digest_scope": "manifest_without_canonical_digest",
        "digest_field": "canonical_digest",
        "path_normalization": "portable-windows-safe-relative-nfc-v2",
        "path_comparison": "case-sensitive-unicode-scalar",
        "file_order": "path-utf8-bytes-ascending",
        "symlinks": "forbidden-and-not-followed",
    }
    profile = manifest.get("canonicalization", {})
    for key, expected in expected_profiles.items():
        if profile.get(key) != expected:
            errors.append(f"canonicalization.{key} must be {expected!r}")

    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        return errors + ["manifest files must be a non-empty array"]
    paths: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(files):
        if not isinstance(item, dict):
            errors.append(f"files[{index}] must be an object")
            continue
        if item.get("entry_type") != "regular_file":
            errors.append(f"files[{index}] must be a regular_file; symlinks and directories are forbidden")
        path = item.get("path")
        if not isinstance(path, str):
            errors.append(f"files[{index}].path must be a string")
            continue
        errors.extend(validate_manifest_path(path))
        paths.append(path)
        if path in seen:
            errors.append(f"duplicate normalized path: {path!r}")
        seen.add(path)
        size = item.get("size_bytes")
        if isinstance(size, bool) or not isinstance(size, int) or not 0 <= size <= MAX_SAFE_INTEGER:
            errors.append(f"files[{index}].size_bytes must be a safe non-negative integer")
        digest = item.get("sha256")
        if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
            errors.append(f"files[{index}].sha256 must be 64 lowercase hexadecimal digits")

    if len(paths) == len(files) and paths != sorted(paths, key=lambda value: value.encode("utf-8")):
        errors.append("files must be sorted by UTF-8 bytes of normalized path")

    digest_record = manifest.get("canonical_digest", {})
    if digest_record.get("algorithm") != "SHA-256":
        errors.append("canonical_digest.algorithm must be 'SHA-256'")
    value = digest_record.get("value")
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        errors.append("canonical_digest.value must be 64 lowercase hexadecimal digits")
    elif verify_digest:
        try:
            actual = compute_manifest_digest(manifest_digest_input(manifest))
        except ArchiveRuleError as exc:
            errors.extend(exc.errors)
        else:
            if actual != value:
                errors.append(f"canonical digest mismatch: expected {actual}, found {value}")
    return errors


def validate_manifest_or_raise(manifest: dict[str, Any]) -> None:
    errors = validate_manifest(manifest)
    if errors:
        raise ArchiveRuleError(errors)


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def verify_payload_tree(root: str | Path, manifest: dict[str, Any]) -> list[str]:
    """Verify actual regular-file bytes under root against a sealed manifest."""

    errors = validate_manifest(manifest)
    if errors:
        return errors
    base = Path(root).resolve()
    expected_paths = {item["path"] for item in manifest["files"]}
    for item in manifest["files"]:
        path_text = item["path"]
        candidate = base.joinpath(*path_text.split("/"))
        try:
            resolved = candidate.resolve(strict=True)
        except FileNotFoundError:
            errors.append(f"missing file: {path_text}")
            continue
        if base != resolved and base not in resolved.parents:
            errors.append(f"file resolves outside payload root: {path_text}")
            continue
        if candidate.is_symlink() or not resolved.is_file():
            errors.append(f"not a regular non-symlink file: {path_text}")
            continue
        if resolved.stat().st_size != item["size_bytes"]:
            errors.append(f"size mismatch: {path_text}")
        if sha256_file(resolved) != item["sha256"]:
            errors.append(f"SHA-256 mismatch: {path_text}")
    for candidate in sorted(base.rglob("*")):
        if candidate.is_symlink() or candidate.is_file():
            relative = candidate.relative_to(base).as_posix()
            if relative not in expected_paths:
                errors.append(f"unexpected file or symlink not present in manifest: {relative}")
    return errors


def validate_replica_link(
    replica: dict[str, Any],
    resources: dict[str, dict[str, Any]],
    manifests: dict[str, dict[str, Any]],
) -> list[str]:
    """Cross-record checks only; retention and replica states are independent."""

    errors: list[str] = []
    if replica.get("state") not in REPLICA_STATES:
        errors.append("unknown replica state")
    if replica.get("resource_id") not in resources:
        errors.append("replica references an unknown resource")
    manifest = manifests.get(replica.get("manifest_id"))
    if manifest is None:
        errors.append("replica references an unknown manifest")
    elif manifest.get("resource_id") != replica.get("resource_id"):
        errors.append("manifest belongs to a different resource")
    if not replica.get("storage_locator_hint"):
        errors.append("replica lacks a storage locator hint")
    return errors


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include an offset")
    return parsed.astimezone(timezone.utc)


EVIDENCE_TYPE_RULES: dict[str, dict[str, Any]] = {
    "integrity_check": {"subject": "replica", "outcomes": {"passed", "failed"}},
    "restore_check": {"subject": "replica", "outcomes": {"passed", "failed"}},
    "access_observation": {"subject": "replica", "outcomes": {"accessible", "inaccessible"}},
    "removal_authorization": {"subject": "replica", "outcomes": {"approved"}},
    "removal_confirmation": {"subject": "replica", "outcomes": {"verified_absent"}},
    "removal_attempt": {"subject": "replica", "outcomes": {"unverified"}},
    "removal_cancelled": {"subject": "replica", "outcomes": {"cancelled"}},
    "residual_presence": {"subject": "replica", "outcomes": {"present"}},
    "unique_use_assessment": {"subject": "resource", "outcomes": {"absent_proven", "present", "not_found"}},
    "retention_reopen_justification": {"subject": "resource", "outcomes": {"justified"}},
}


def _index_evidence(records: Iterable[dict[str, Any]] | None) -> tuple[dict[str, dict[str, Any]], list[str]]:
    indexed: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for record in records or []:
        evidence_id = record.get("evidence_id")
        if evidence_id in indexed:
            errors.append(f"duplicate evidence record ID: {evidence_id}")
            continue
        if not isinstance(evidence_id, str) or not PROOF_ID_RE.fullmatch(evidence_id):
            errors.append(f"invalid evidence_id: {evidence_id!r}")
            continue
        indexed[evidence_id] = record
    return indexed, errors


def validate_evidence_record(record: dict[str, Any]) -> list[str]:
    """Validate semantic evidence type/outcome/subject and observation time."""

    errors: list[str] = []
    evidence_type = record.get("evidence_type")
    rule = EVIDENCE_TYPE_RULES.get(evidence_type)
    if rule is None:
        return [f"unknown evidence_type: {evidence_type!r}"]
    if record.get("subject_type") != rule["subject"]:
        errors.append(f"{evidence_type} requires subject_type={rule['subject']!r}")
    subject_id = record.get("subject_id")
    prefix = "pai:rep:" if rule["subject"] == "replica" else "pai:r:"
    if not isinstance(subject_id, str) or not subject_id.startswith(prefix):
        errors.append(f"{evidence_type} has wrong subject ID form for {rule['subject']!r}")
    if record.get("outcome") not in rule["outcomes"]:
        errors.append(f"{evidence_type} has invalid outcome {record.get('outcome')!r}")
    actor = record.get("actor", {})
    if actor.get("type") not in {"human", "automation"} or not actor.get("identity"):
        errors.append("evidence actor must be an identified human or automation")
    if evidence_type == "removal_authorization" and actor.get("type") != "human":
        errors.append("removal_authorization evidence requires a human actor")
    if not isinstance(record.get("method"), str) or not record.get("method"):
        errors.append("evidence method must be a non-empty description")
    if evidence_type == "retention_reopen_justification":
        operation_ref = record.get("operation_ref")
        if not isinstance(operation_ref, str) or not re.fullmatch(
            r"^pai:evt:[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
            operation_ref,
        ):
            errors.append("retention_reopen_justification requires operation_ref for the specific reopen event")
    try:
        observed = _parse_time(record["observed_at"])
        recorded = _parse_time(record["recorded_at"])
        if recorded < observed:
            errors.append("evidence recorded_at precedes observed_at")
    except (KeyError, TypeError, ValueError):
        errors.append("evidence needs valid observed_at and recorded_at timestamps")
    return errors


# action: (allowed from-states, to-state, required (evidence_type, outcome) pairs, human actor required)
REPLICA_TRANSITIONS: dict[str, tuple[set[str], str, set[tuple[str, str]], bool]] = {
    "activate_verified": ({"not_recorded"}, "active", {("integrity_check", "passed")}, False),
    "mark_damaged": ({"active", "removal_pending"}, "damaged", {("integrity_check", "failed")}, False),
    "lose_access": ({"active", "damaged", "removal_pending"}, "inaccessible", {("access_observation", "inaccessible")}, False),
    "restore_as_active": ({"damaged"}, "active", {("integrity_check", "passed"), ("restore_check", "passed")}, False),
    "reaccess_verified": ({"inaccessible"}, "active", {("access_observation", "accessible"), ("integrity_check", "passed")}, False),
    "reaccess_damaged": ({"inaccessible"}, "damaged", {("access_observation", "accessible"), ("integrity_check", "failed")}, False),
    "begin_removal": ({"active", "damaged"}, "removal_pending", {("removal_authorization", "approved")}, True),
    "cancel_removal_reverified": ({"removal_pending"}, "active", {("integrity_check", "passed"), ("removal_cancelled", "cancelled")}, False),
    "confirm_removal": ({"removal_pending"}, "removed_verified", {("removal_confirmation", "verified_absent")}, False),
    "mark_removal_unverified": ({"removal_pending"}, "removal_unverified", {("removal_attempt", "unverified")}, False),
    "verify_prior_removal": ({"removal_unverified"}, "removed_verified", {("access_observation", "accessible"), ("removal_confirmation", "verified_absent")}, False),
    "reopen_residual_copy": ({"removed_verified"}, "removal_pending", {("residual_presence", "present")}, False),
    "reopen_reachable_residual": (
        {"removal_unverified"},
        "removal_pending",
        {("access_observation", "accessible"), ("residual_presence", "present")},
        False,
    ),
}


def project_replica_state(events: list[dict[str, Any]], replica_id: str | None = None) -> str:
    selected = [event for event in events if replica_id is None or event.get("replica_id") == replica_id]
    return selected[-1]["to_state"] if selected else "not_recorded"


def validate_replica_history(
    replica: dict[str, Any],
    events: list[dict[str, Any]],
    evidence_records: Iterable[dict[str, Any]] | None,
) -> list[str]:
    """Validate append-only physical replica transitions and linked evidence."""

    errors: list[str] = []
    evidence, evidence_errors = _index_evidence(evidence_records)
    errors.extend(evidence_errors)
    replica_id = replica.get("replica_id")
    all_event_ids: set[str] = set()
    for event in events:
        event_id = event.get("event_id")
        if event_id in all_event_ids:
            errors.append(f"duplicate replica event ID: {event_id}")
        all_event_ids.add(event_id)
    stream = [event for event in events if event.get("replica_id") == replica_id]
    if not stream:
        errors.append("replica has no state history; state JSON alone is not evidence")
        return errors
    current = "not_recorded"
    state_since: datetime | None = None
    previous_time: datetime | None = None
    for event in stream:
        event_id = event.get("event_id", "<unknown-event>")
        action = event.get("action")
        if not isinstance(event_id, str) or not REPLICA_EVENT_ID_RE.fullmatch(event_id):
            errors.append(f"{event_id}: invalid replica event ID")
        try:
            occurred = _parse_time(event["occurred_at"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{event_id}: invalid occurred_at")
            continue
        if event.get("recorded_at"):
            try:
                recorded = _parse_time(event["recorded_at"])
                if recorded < occurred:
                    errors.append(f"{event_id}: recorded_at precedes occurred_at")
            except (TypeError, ValueError):
                errors.append(f"{event_id}: invalid recorded_at")
        if previous_time is not None and occurred < previous_time:
            errors.append(f"{event_id}: replica history is not append-ordered")
        previous_time = occurred
        if event.get("resource_id") != replica.get("resource_id"):
            errors.append(f"{event_id}: event belongs to a different resource")
        if event.get("manifest_id") != replica.get("manifest_id"):
            errors.append(f"{event_id}: event belongs to a different manifest")
        if action not in REPLICA_TRANSITIONS:
            errors.append(f"{event_id}: unknown replica action {action!r}")
            break
        allowed_from, to_state, requirements, human_required = REPLICA_TRANSITIONS[action]
        if event.get("from_state") != current:
            errors.append(f"{event_id}: action {action} requires current state {current!r}, found {event.get('from_state')!r}")
            break
        if current not in allowed_from:
            errors.append(f"{event_id}: illegal transition {current} -> {event.get('to_state')} via {action}")
        if event.get("to_state") != to_state:
            errors.append(f"{event_id}: action {action} must end in {to_state!r}")
        if human_required and event.get("actor", {}).get("type") != "human":
            errors.append(f"{event_id}: action {action} requires a human actor")
        refs = event.get("evidence_refs")
        if not isinstance(refs, list) or not refs:
            errors.append(f"{event_id}: transition requires evidence_refs")
            refs = []
        if len(refs) != len(set(refs)):
            errors.append(f"{event_id}: duplicate evidence_refs are forbidden")

        required = set(requirements)
        resolved: dict[str, list[tuple[dict[str, Any], datetime]]] = {}
        for ref in refs:
            record = evidence.get(ref)
            if record is None:
                errors.append(f"{event_id}: missing evidence record {ref}")
                continue
            record_errors = validate_evidence_record(record)
            if record_errors:
                errors.extend(f"{event_id}: {item}" for item in record_errors)
                continue
            if record.get("subject_id") != replica_id:
                errors.append(f"{event_id}: evidence {ref} does not belong to replica {replica_id}")
                continue
            observed = _parse_time(record["observed_at"])
            recorded = _parse_time(record["recorded_at"])
            if observed > occurred or recorded > occurred:
                errors.append(f"{event_id}: evidence {ref} postdates the transition")
                continue
            if state_since is not None and observed < state_since:
                errors.append(f"{event_id}: evidence {ref} is stale for current state {current}; it must be observed on or after entering that state")
            key = record.get("evidence_type", "")
            resolved.setdefault(key, []).append((record, observed))
        for evidence_type, outcome in sorted(required):
            candidates = resolved.get(evidence_type, [])
            if not any(record.get("outcome") == outcome for record, _ in candidates):
                errors.append(f"{event_id}: transition {action} requires {evidence_type} with outcome {outcome}")
        if action == "confirm_removal":
            # Freshness is already enforced by state_since; this message makes
            # reuse of a pre-reopen confirmation explicit.
            confirmations = resolved.get("removal_confirmation", [])
            if state_since is not None and confirmations and not any(observed >= state_since for _, observed in confirmations):
                errors.append(f"{event_id}: stale removal_confirmation predates the current removal_pending interval")
        current = to_state
        state_since = occurred

    if replica.get("state") != current:
        errors.append(f"replica state {replica.get('state')!r} is not the projected history state {current!r}")
    if replica.get("state_event_id") != stream[-1].get("event_id"):
        errors.append("replica state_event_id must equal the last applied event; editing state JSON alone is insufficient")
    if replica.get("state_changed_at"):
        try:
            if _parse_time(replica["state_changed_at"]) != _parse_time(stream[-1]["occurred_at"]):
                errors.append("replica state_changed_at differs from the last applied event")
        except (KeyError, TypeError, ValueError):
            errors.append("replica state_changed_at is invalid")
    return errors


TRANSITIONS: dict[str, tuple[str, str]] = {
    "register_collection": ("not_in_retention", "retained"),
    "open_assessment": ("retained", "pending_assessment"),
    "close_assessment_retain": ("pending_assessment", "retained"),
    "enter_pre_deletion": ("pending_assessment", "pre_deletion"),
    "cancel_pre_deletion": ("pre_deletion", "retained"),
    "authorize_retention_end": ("pre_deletion", "pre_deletion"),
    "end_retention": ("pre_deletion", "retention_ended"),
    "reopen_retention": ("retention_ended", "retained"),
}


def project_retention(events: list[dict[str, Any]]) -> str:
    """Fold explicit events only. Time passage is deliberately not an input."""

    return events[-1]["to_state"] if events else "not_in_retention"


def _validate_lifecycle_policy(policy: Any) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate explicit policy without supplying defaults or mutating input."""

    if not isinstance(policy, dict):
        return None, ["lifecycle policy must be an explicit mapping"]
    errors: list[str] = []
    for key in ("buffer_days", "authorization_valid_days", "approvers"):
        if key not in policy:
            errors.append(f"lifecycle policy is missing {key}")
    if errors:
        return None, errors
    buffer_days = policy["buffer_days"]
    auth_days = policy["authorization_valid_days"]
    for field, value, maximum in (
        ("buffer_days", buffer_days, MAX_BUFFER_DAYS),
        ("authorization_valid_days", auth_days, MAX_AUTHORIZATION_VALID_DAYS),
    ):
        if type(value) is not int:
            errors.append(f"policy.{field} must be a strict integer (bool is not accepted)")
        elif not 1 <= value <= maximum:
            errors.append(f"policy.{field} must be in the inclusive range 1..{maximum}; zero is not allowed")
    approvers = policy["approvers"]
    normalized_approvers: set[str] | None = None
    if not isinstance(approvers, (list, set)):
        errors.append("policy.approvers must be an explicit non-empty list or set of full identity strings")
    else:
        values = list(approvers)
        if not values:
            errors.append("policy.approvers must not be empty")
        if isinstance(approvers, list):
            seen_identities: list[str] = []
            for identity in values:
                if isinstance(identity, str) and identity in seen_identities:
                    errors.append("policy.approvers must not contain duplicate identities")
                    break
                if isinstance(identity, str):
                    seen_identities.append(identity)
        valid_members = True
        for identity in values:
            if not isinstance(identity, str) or not IDENTITY_RE.fullmatch(identity):
                errors.append(f"policy.approvers contains an invalid full identity string: {identity!r}")
                valid_members = False
        if valid_members and values:
            normalized_approvers = set(values)
    if errors:
        return None, errors
    return {
        "buffer_days": buffer_days,
        "authorization_valid_days": auth_days,
        "approvers": normalized_approvers,
    }, []


def validate_lifecycle(
    events: list[dict[str, Any]],
    policy: dict[str, Any],
    replicas: list[dict[str, Any]] | None = None,
    *,
    evidence_records: Iterable[dict[str, Any]] | None = None,
    replica_events: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Validate explicit retention events, authority, buffer and closure facts.

    policy requires integer buffer_days, integer authorization_valid_days, and
    approvers (an iterable of permitted human identities). No duration defaults
    are supplied here because the user has not chosen archive policy values.
    """

    normalized_policy, policy_errors = _validate_lifecycle_policy(policy)
    if policy_errors:
        return policy_errors
    assert normalized_policy is not None
    policy = normalized_policy
    errors: list[str] = []
    evidence_list = list(evidence_records or [])
    evidence, evidence_index_errors = _index_evidence(evidence_list)
    errors.extend(evidence_index_errors)
    has_end_event = any(isinstance(event, dict) and event.get("action") == "end_retention" for event in events)
    if has_end_event:
        if replicas is None:
            errors.append("end_retention requires an explicit replicas list; None cannot bypass closure validation")
        if replica_events is None:
            errors.append("end_retention requires explicit replica_events history; None cannot bypass closure validation")
    elif replicas is not None and replica_events is None:
        errors.append("replica event histories are required to validate a supplied replica list")
    if replicas is not None and events:
        lifecycle_resource_id = events[0].get("resource_id")
        listed_replica_ids = {
            replica.get("replica_id") for replica in replicas if isinstance(replica.get("replica_id"), str)
        }
        for replica in replicas:
            if replica.get("resource_id") != lifecycle_resource_id:
                errors.append(
                    f"replica {replica.get('replica_id')} belongs to a foreign resource "
                    f"{replica.get('resource_id')!r}, not {lifecycle_resource_id!r}"
                )
        for replica_event in replica_events or []:
            if replica_event.get("resource_id") != lifecycle_resource_id:
                errors.append(
                    f"replica event {replica_event.get('event_id')} belongs to a foreign resource"
                )
            if replica_event.get("replica_id") not in listed_replica_ids:
                errors.append(
                    f"replica event {replica_event.get('event_id')} references a replica absent from the explicit replicas list"
                )

    current = "not_in_retention"
    resource_id: str | None = None
    active_plan: dict[str, Any] | None = None
    authorization: dict[str, Any] | None = None
    previous_time: datetime | None = None
    retention_state_since: datetime | None = None
    def replicas_known_at(when: datetime) -> set[str]:
        known: set[str] = set()
        for item in replicas or []:
            created = item.get("created_at")
            if created is None:
                known.add(item["replica_id"])
                continue
            try:
                if _parse_time(created) <= when:
                    known.add(item["replica_id"])
            except (TypeError, ValueError):
                errors.append(f"replica {item.get('replica_id')}: invalid created_at")
        return known

    def approval_time(event: dict[str, Any]) -> datetime | None:
        approval = event.get("approval")
        if not isinstance(approval, dict):
            errors.append(f"{event.get('event_id')}: approval is required")
            return None
        if event.get("actor", {}).get("type") != "human":
            errors.append(f"{event.get('event_id')}: approval-bearing action must be recorded by a human actor")
        approved_by = approval.get("approved_by")
        if (
            not isinstance(approved_by, str)
            or not IDENTITY_RE.fullmatch(approved_by)
            or approved_by not in policy["approvers"]
        ):
            errors.append(f"{event.get('event_id')}: approver is not authorized")
        if approval.get("decision") != "approved" or not approval.get("note"):
            errors.append(f"{event.get('event_id')}: affirmative documented approval is required")
        try:
            approved_at = _parse_time(approval["approved_at"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{event.get('event_id')}: valid approval timestamp is required")
            return None
        return approved_at

    seen_lifecycle_event_ids: set[str] = set()
    for event in events:
        event_id = event.get("event_id", "<unknown-event>")
        if not isinstance(event_id, str) or not event_id:
            errors.append("lifecycle event has an invalid event_id")
        elif event_id in seen_lifecycle_event_ids:
            errors.append(f"{event_id}: duplicate lifecycle event ID")
        else:
            seen_lifecycle_event_ids.add(event_id)
        action = event.get("action")
        try:
            occurred_at = _parse_time(event["occurred_at"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{event_id}: invalid occurred_at")
            break
        if previous_time is not None and occurred_at < previous_time:
            errors.append(f"{event_id}: events must be append-ordered by occurred_at")
        previous_time = occurred_at
        if resource_id is None:
            resource_id = event.get("resource_id")
        elif event.get("resource_id") != resource_id:
            errors.append(f"{event_id}: mixed resource IDs in one lifecycle stream")
        if action not in TRANSITIONS:
            errors.append(f"{event_id}: unknown lifecycle action {action!r}")
            break
        expected_from, expected_to = TRANSITIONS[action]
        if event.get("from_state") != current:
            errors.append(f"{event_id}: action {action} requires state {current}, found {event.get('from_state')}")
            break
        if event.get("to_state") != expected_to:
            errors.append(f"{event_id}: action {action} must end in {expected_to}")

        if action == "open_assessment" and event.get("actor", {}).get("type") not in {"human", "automation"}:
            errors.append(f"{event_id}: invalid assessment actor")

        if action == "enter_pre_deletion":
            approved_at = approval_time(event)
            plan = event.get("retention_exit_plan")
            if not isinstance(plan, dict):
                errors.append(f"{event_id}: retention_exit_plan is required")
                break
            if plan.get("retention_exit_plan_id") != event.get("retention_exit_plan_id"):
                errors.append(f"{event_id}: retention exit plan ID mismatch")
            if plan.get("upgrade_class") == "uncertain":
                errors.append(f"{event_id}: uncertain upgrade cannot enter pre-deletion")
            if plan.get("blocking_conditions"):
                errors.append(f"{event_id}: blocking conditions remain unresolved")
            if replicas is not None:
                planned = [item.get("replica_id") for item in plan.get("planned_replica_actions", [])]
                if len(planned) != len(set(planned)):
                    errors.append(f"{event_id}: planned replica actions contain duplicate IDs")
                if set(planned) != replicas_known_at(occurred_at):
                    errors.append(f"{event_id}: retention exit plan must account for every known replica")
            for item in plan.get("old_unique_uses", []):
                assessment = item.get("assessment")
                if assessment != "absent_proven":
                    errors.append(
                        f"{event_id}: old unique use for {item.get('use')!r} is {assessment!r}; "
                        "only absent_proven with evidence is sufficient (not_found and unknown are not proof)"
                    )
                    continue
                refs = item.get("evidence_refs")
                if not isinstance(refs, list) or not refs:
                    errors.append(f"{event_id}: absent_proven for {item.get('use')!r} requires evidence_refs")
                    continue
                supported = False
                for ref in refs:
                    proof = evidence.get(ref)
                    if proof is None:
                        errors.append(f"{event_id}: old unique use evidence is missing: {ref}")
                        continue
                    proof_errors = validate_evidence_record(proof)
                    if proof_errors:
                        errors.extend(f"{event_id}: {message}" for message in proof_errors)
                        continue
                    if proof.get("subject_type") != "resource" or proof.get("subject_id") != resource_id:
                        errors.append(f"{event_id}: old unique use evidence {ref} does not belong to resource {resource_id}")
                        continue
                    if proof.get("evidence_type") != "unique_use_assessment" or proof.get("outcome") != "absent_proven":
                        errors.append(f"{event_id}: old unique use evidence {ref} must be unique_use_assessment/absent_proven")
                        continue
                    try:
                        observed = _parse_time(proof["observed_at"])
                        recorded = _parse_time(proof["recorded_at"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if observed > occurred_at or recorded > occurred_at:
                        errors.append(f"{event_id}: old unique use evidence {ref} postdates pre-deletion entry")
                        continue
                    supported = True
                if not supported:
                    errors.append(f"{event_id}: absent_proven for {item.get('use')!r} has no valid supporting evidence")
            try:
                prepared_at = _parse_time(plan["prepared_at"])
                buffer_start = _parse_time(plan["buffer_started_at"])
                review_at = _parse_time(plan["review_not_before"])
                end_at = _parse_time(plan["end_retention_not_before"])
            except (KeyError, TypeError, ValueError):
                errors.append(f"{event_id}: plan has an invalid timestamp")
            else:
                earliest = buffer_start + timedelta(days=policy["buffer_days"])
                if prepared_at > buffer_start:
                    errors.append(f"{event_id}: plan prepared after buffer started")
                if approved_at is not None and not prepared_at <= approved_at <= occurred_at:
                    errors.append(f"{event_id}: approval must follow preparation and not postdate the event")
                if buffer_start > occurred_at:
                    errors.append(f"{event_id}: buffer cannot start after entry event")
                if review_at < earliest or end_at < earliest:
                    errors.append(f"{event_id}: planned dates do not satisfy the approved buffer duration")
                if end_at < review_at:
                    errors.append(f"{event_id}: end_retention_not_before precedes review_not_before")
            active_plan = plan
            authorization = None

        elif action == "cancel_pre_deletion":
            active_plan = None
            authorization = None

        elif action == "authorize_retention_end":
            approved_at = approval_time(event)
            if active_plan is None or event.get("retention_exit_plan_id") != active_plan.get("retention_exit_plan_id"):
                errors.append(f"{event_id}: authorization must reference the active retention exit plan")
            else:
                review_at = _parse_time(active_plan["review_not_before"])
                end_at = _parse_time(active_plan["end_retention_not_before"])
                if occurred_at < review_at or occurred_at < end_at:
                    errors.append(f"{event_id}: buffer/review period has not elapsed")
                if approved_at is not None and not review_at <= approved_at <= occurred_at:
                    errors.append(f"{event_id}: final approval must occur after review time and not after event")
                authorization = {
                    "event_id": event_id,
                    "approved_at": approved_at,
                    "plan_id": event.get("retention_exit_plan_id"),
                }

        elif action == "end_retention":
            if event.get("actor", {}).get("type") != "human":
                errors.append(f"{event_id}: ending formal retention requires an explicit human event")
            if active_plan is None or event.get("retention_exit_plan_id") != active_plan.get("retention_exit_plan_id"):
                errors.append(f"{event_id}: ending retention must reference the active plan")
            if authorization is None or event.get("authorization_event_id") != authorization.get("event_id"):
                errors.append(f"{event_id}: a prior same-plan retention-end authorization is required")
            else:
                approved_at = authorization.get("approved_at")
                if approved_at is not None and occurred_at > approved_at + timedelta(days=policy["authorization_valid_days"]):
                    errors.append(f"{event_id}: final authorization has expired")
                if occurred_at < approved_at:
                    errors.append(f"{event_id}: retention ended before authorization")
            if active_plan is not None and occurred_at < _parse_time(active_plan["end_retention_not_before"]):
                errors.append(f"{event_id}: retention cannot end before the buffer deadline")
            outcomes = event.get("replica_outcomes")
            if not isinstance(outcomes, list):
                errors.append(f"{event_id}: replica_outcomes must record the closure snapshot")
            else:
                seen: set[str] = set()
                known_at_closure = replicas_known_at(occurred_at) if replicas is not None else None
                for outcome in outcomes:
                    rid = outcome.get("replica_id")
                    state = outcome.get("state")
                    if rid in seen:
                        errors.append(f"{event_id}: duplicate replica outcome {rid}")
                    seen.add(rid)
                    if state not in REPLICA_STATES:
                        errors.append(f"{event_id}: invalid physical replica outcome {state!r}")
                    if replicas is not None and rid not in known_at_closure:
                        all_known = {item["replica_id"] for item in replicas}
                        if rid in all_known:
                            errors.append(f"{event_id}: outcome references replica {rid} that was not yet known at closure")
                        else:
                            errors.append(f"{event_id}: outcome references unknown or foreign replica {rid}")
                    outcome_refs = outcome.get("evidence_refs", [])
                    if outcome_refs and (not isinstance(outcome_refs, list) or len(outcome_refs) != len(set(outcome_refs))):
                        errors.append(f"{event_id}: replica outcome {rid} has invalid or duplicate evidence_refs")
                        outcome_refs = []
                    resolved_records: list[dict[str, Any]] = []
                    for ref in outcome_refs if isinstance(outcome_refs, list) else []:
                        record = evidence.get(ref)
                        if record is None:
                            errors.append(f"{event_id}: replica outcome {rid} references missing evidence {ref}")
                            continue
                        record_errors = validate_evidence_record(record)
                        if record_errors:
                            errors.extend(f"{event_id}: {message}" for message in record_errors)
                            continue
                        if record.get("subject_type") != "replica" or record.get("subject_id") != rid:
                            errors.append(f"{event_id}: outcome evidence {ref} does not belong to replica {rid}")
                            continue
                        try:
                            if _parse_time(record["observed_at"]) > occurred_at or _parse_time(record["recorded_at"]) > occurred_at:
                                errors.append(f"{event_id}: outcome evidence {ref} postdates closure")
                                continue
                        except (KeyError, TypeError, ValueError):
                            errors.append(f"{event_id}: outcome evidence {ref} has invalid timestamps")
                            continue
                        resolved_records.append(record)
                    if state == "removed_verified":
                        valid_removal = [
                            record for record in resolved_records
                            if record.get("evidence_type") == "removal_confirmation"
                            and record.get("outcome") == "verified_absent"
                        ]
                        if not outcome_refs:
                            errors.append(f"{event_id}: removed_verified outcome for {rid} lacks evidence_refs")
                        elif not valid_removal:
                            errors.append(
                                f"{event_id}: removed_verified outcome for {rid} requires owned removal_confirmation/verified_absent evidence"
                            )
                    if replicas is not None and replica_events is not None:
                        history = sorted(
                            [item for item in replica_events if item.get("replica_id") == rid],
                            key=lambda item: _parse_time(item["occurred_at"]),
                        )
                        history_at_closure = [
                            item for item in history
                            if _parse_time(item["occurred_at"]) <= occurred_at
                        ]
                        projected = project_replica_state(history_at_closure, rid)
                        if state != projected:
                            errors.append(
                                f"{event_id}: snapshot state {state!r} for {rid} does not match replica event history projection {projected!r} at closure"
                            )
                if known_at_closure is not None and seen != known_at_closure:
                    errors.append(f"{event_id}: closure snapshot must account for every managed replica")
            active_plan = None
            authorization = None

        elif action == "reopen_retention":
            approved_at = approval_time(event)
            if approved_at is not None and approved_at > occurred_at:
                errors.append(f"{event_id}: approval approved_at cannot postdate the reopen event")
            refs = event.get("evidence_refs")
            if not isinstance(refs, list) or not refs:
                errors.append(f"{event_id}: reopening requires non-empty operational evidence_refs")
                refs = []
            if len(refs) != len(set(refs)):
                errors.append(f"{event_id}: reopen evidence_refs contain duplicate IDs")
            valid_justifications = 0
            for ref in refs:
                record = evidence.get(ref)
                if record is None:
                    errors.append(f"{event_id}: missing evidence record {ref}")
                    continue
                record_errors = validate_evidence_record(record)
                if record_errors:
                    errors.extend(f"{event_id}: {message}" for message in record_errors)
                    continue
                if record.get("evidence_type") != "retention_reopen_justification" or record.get("outcome") != "justified":
                    errors.append(
                        f"{event_id}: reopen evidence {ref} has wrong evidence type/outcome; "
                        "requires retention_reopen_justification/justified"
                    )
                    continue
                if record.get("subject_type") != "resource" or record.get("subject_id") != resource_id:
                    errors.append(f"{event_id}: reopen evidence {ref} does not belong to current resource {resource_id}")
                    continue
                if record.get("operation_ref") != event_id:
                    errors.append(
                        f"{event_id}: retention_reopen_justification operation_ref must equal this reopen event ID; "
                        "one justification cannot be reused for another operation"
                    )
                    continue
                observed = _parse_time(record["observed_at"])
                recorded = _parse_time(record["recorded_at"])
                if observed > occurred_at:
                    errors.append(f"{event_id}: reopen evidence observed_at cannot postdate the reopen event")
                    continue
                if recorded > occurred_at:
                    errors.append(f"{event_id}: reopen evidence recorded_at cannot postdate the reopen event")
                    continue
                if retention_state_since is not None and observed < retention_state_since:
                    errors.append(f"{event_id}: reopen justification predates entry into retention_ended and is stale")
                    continue
                valid_justifications += 1
            if refs and valid_justifications == 0:
                errors.append(f"{event_id}: reopening has no valid owned retention_reopen_justification evidence")

        current = expected_to
        retention_state_since = occurred_at
    if replicas is not None and replica_events is not None:
        for replica in replicas:
            errors.extend(validate_replica_history(replica, replica_events, evidence_list))
    return errors


def validate_evaluation_subject(evaluation: dict[str, Any], resources: dict[str, dict[str, Any]]) -> list[str]:
    """Keep a result attached to the exact resource bytes actually tested."""

    errors: list[str] = []
    subject_id = evaluation.get("subject_resource_id")
    resource = resources.get(subject_id)
    if resource is None:
        return ["evaluation subject resource does not exist"]
    profile = resource.get("model_profile", {})
    quantization = profile.get("quantization", {})
    mode = quantization.get("mode")
    tested_quantization = evaluation.get("conditions", {}).get("quantization")
    if mode == "original" and isinstance(tested_quantization, str) and tested_quantization.casefold() not in {
        "none",
        "original",
        "unquantized",
    }:
        errors.append("a quantized test condition cannot be recorded against the unquantized base resource ID")
    if mode in {"quantized", "converted", "reconstructed"}:
        source_id = quantization.get("source_resource_id")
        if source_id and source_id == subject_id:
            errors.append("derived resource cannot be its own quantization source")
        if source_id and source_id in resources and resources[source_id].get("model_profile", {}).get("quantization", {}).get("mode") != "original":
            errors.append("quantized source should identify the original resource for this comparison")
    return errors


DEFAULT_COMPARISON_POLICY: dict[str, Any] = {
    "policy_id": "pai.strict-nuisance-v1",
    "dimension": "*",
    "metric_name": "*",
    "subject_variables": ["model_revision", "quantization"],
    "rules": {
        field: {"mode": "must_match", "required": True}
        for field in (
            "benchmark_version",
            "harness_revision",
            "subset",
            "shot_count",
            "prompt_template",
            "runtime",
            "hardware",
            "tool_budget",
        )
    },
}
DEFAULT_COMPARISON_POLICIES = {DEFAULT_COMPARISON_POLICY["policy_id"]: DEFAULT_COMPARISON_POLICY}
_POLICY_UNSET = object()
AGGREGATION_METHODS = {"all_consistent", "mean", "median"}
DECLARED_EFFECTS = {"unknown", "candidate_favored", "baseline_favored", "expected_negligible"}
JSON_CONDITION_TYPES = {"object", "array", "string", "integer", "number", "boolean", "null"}
DEFAULT_RULE_ALLOWED_TYPES = ("string", "integer", "number", "boolean", "null")


def _numeric_value(evaluation: dict[str, Any]) -> Fraction | None:
    """Parse an exact rational from integer or canonical decimal-string data.

    JSON floating-point values are deliberately rejected: converting them to
    Python float can already have lost decimal intent, and converting integers
    to float can merge adjacent values above 2**53.
    """

    value_type = evaluation.get("value_type")
    value = evaluation.get("value")
    if value_type == "integer":
        if type(value) is not int:
            return None
        return Fraction(value, 1)
    if value_type == "decimal":
        if not isinstance(value, str) or not DECIMAL_RE.fullmatch(value):
            return None
        try:
            return Fraction(value)
        except (ValueError, ZeroDivisionError):
            return None
    return None


def _as_evidence_list(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return value
    return []


def _observation_identity(evaluation: dict[str, Any]) -> tuple[Any, ...] | None:
    observation_id = evaluation.get("observation_id")
    if not isinstance(observation_id, str) or not observation_id:
        return None
    return (
        evaluation.get("source", {}).get("publisher"),
        observation_id,
        evaluation.get("subject_resource_id"),
        evaluation.get("dimension"),
        evaluation.get("metric", {}).get("name"),
    )


def _deduplicate_evidence(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    seen_ids: set[str] = set()
    seen_observations: set[tuple[Any, ...]] = set()
    unique: list[dict[str, Any]] = []
    excluded = 0
    for item in items:
        evaluation_id = item.get("evaluation_id")
        identity = _observation_identity(item)
        if (isinstance(evaluation_id, str) and evaluation_id in seen_ids) or (identity is not None and identity in seen_observations):
            excluded += 1
            continue
        if isinstance(evaluation_id, str):
            seen_ids.add(evaluation_id)
        if identity is not None:
            seen_observations.add(identity)
        unique.append(item)
    return unique, excluded


_MISSING = object()


def _json_condition_kind(value: Any, active: set[int] | None = None) -> tuple[str | None, str | None]:
    """Classify a strict JSON value for condition handling; never mutate it."""

    if value is None:
        return "null", None
    if type(value) is bool:
        return "boolean", None
    if type(value) is int:
        return "integer", None
    if type(value) is float:
        if not math.isfinite(value):
            return None, "non-finite float is not a JSON condition value"
        return "number", None
    if isinstance(value, str):
        return "string", None
    if isinstance(value, (list, dict)):
        active = active if active is not None else set()
        identity = id(value)
        if identity in active:
            return None, "cyclic container is not a JSON condition value"
        active.add(identity)
        try:
            if isinstance(value, list):
                for item in value:
                    _, error = _json_condition_kind(item, active)
                    if error:
                        return None, error
                return "array", None
            if not all(isinstance(key, str) for key in value):
                return None, "JSON object condition keys must be strings"
            for item in value.values():
                _, error = _json_condition_kind(item, active)
                if error:
                    return None, error
            return "object", None
        finally:
            active.remove(identity)
    return None, f"value of type {type(value).__name__} is not valid JSON"


def _condition_is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value == "")


def _canonical_condition_value(value: Any) -> tuple[str | None, str | None]:
    kind, error = _json_condition_kind(value)
    if error:
        return None, error
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False), None
    except (TypeError, ValueError) as exc:
        return None, f"cannot serialize JSON condition value: {exc}"


def _validate_condition_policy(policy: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(policy, dict):
        return [f"comparison policy must be an object, found {type(policy).__name__}"]
    allowed_policy_fields = {"policy_id", "dimension", "metric_name", "subject_variables", "rules"}
    unexpected_policy_fields = [key for key in policy if key not in allowed_policy_fields]
    if unexpected_policy_fields:
        errors.append(f"comparison policy has unexpected fields: {unexpected_policy_fields!r}")
    for key in ("policy_id", "subject_variables", "rules"):
        if key not in policy:
            errors.append(f"comparison policy missing {key}")
    policy_id = policy.get("policy_id")
    if "policy_id" in policy and (not isinstance(policy_id, str) or not policy_id.strip()):
        errors.append("policy.policy_id must be a non-empty string")
    for field in ("dimension", "metric_name"):
        if field in policy and (not isinstance(policy[field], str) or not policy[field].strip()):
            errors.append(f"policy.{field} must be a non-empty string when present")

    subjects = policy.get("subject_variables")
    normalized_subjects: list[str] = []
    if not isinstance(subjects, list) or not subjects:
        errors.append("policy.subject_variables must be a non-empty list of field names")
    else:
        for index, item in enumerate(subjects):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"policy.subject_variables[{index}] must be a non-empty string")
            else:
                normalized_subjects.append(item)
        if len(normalized_subjects) != len(set(normalized_subjects)):
            errors.append("policy.subject_variables must not contain duplicates")
        if not {"model_revision", "quantization"}.issubset(set(normalized_subjects)):
            errors.append("policy.subject_variables must include model_revision and quantization")

    rules = policy.get("rules")
    if not isinstance(rules, dict) or not rules:
        errors.append("policy.rules must be a non-empty object")
    else:
        string_rule_fields = [field for field in rules if isinstance(field, str)]
        if len(string_rule_fields) != len(rules):
            errors.append("policy.rules field names must all be strings")
        if set(normalized_subjects) & set(string_rule_fields):
            errors.append("policy subject variables cannot also be nuisance rules")
        allowed_rule_fields = {"mode", "required", "allowed_types"}
        for field, rule in rules.items():
            label = field if isinstance(field, str) else repr(field)
            if not isinstance(field, str) or not field.strip() or not isinstance(rule, dict):
                errors.append(f"policy rule {label} must map a field name to an object")
                continue
            unexpected_rule_fields = [key for key in rule if key not in allowed_rule_fields]
            if unexpected_rule_fields:
                errors.append(f"policy rule {field} has unexpected fields: {unexpected_rule_fields!r}")
            mode = rule.get("mode")
            if not isinstance(mode, str) or mode not in {"must_match", "declared_difference_allowed"}:
                errors.append(f"policy rule {field} has invalid mode")
            if not isinstance(rule.get("required", True), bool):
                errors.append(f"policy rule {field} required must be boolean")
            allowed_types = rule.get("allowed_types", list(DEFAULT_RULE_ALLOWED_TYPES))
            if (
                not isinstance(allowed_types, list)
                or not allowed_types
                or any(not isinstance(item, str) or item not in JSON_CONDITION_TYPES for item in allowed_types)
                or len(allowed_types) != len(set(allowed_types))
            ):
                errors.append(
                    f"policy rule {field} allowed_types must be a non-empty unique list drawn from {sorted(JSON_CONDITION_TYPES)}"
                )
    return errors


def _metric_compatibility(evaluation: dict[str, Any], policy: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    if evaluation.get("status") == "retracted":
        reasons.append("retracted_evidence")
    if policy.get("dimension") not in {"*", None} and evaluation.get("dimension") != policy.get("dimension"):
        reasons.append("metric_mismatch")
    if policy.get("metric_name") not in {"*", None} and evaluation.get("metric", {}).get("name") != policy.get("metric_name"):
        reasons.append("metric_mismatch")
    if evaluation.get("metric", {}).get("higher_is_better") not in {True, False}:
        reasons.append("missing_direction")
    return reasons


def _compare_conditions(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    policy: dict[str, Any],
    declarations: list[dict[str, Any]],
) -> tuple[list[str], list[str], bool]:
    reasons: list[str] = []
    details: list[str] = []
    bcond = baseline.get("conditions")
    ccond = candidate.get("conditions")
    if not isinstance(bcond, dict) or not isinstance(ccond, dict):
        return ["missing_condition"], ["conditions object is absent"], False
    subjects = set(policy.get("subject_variables", []))
    rules = policy.get("rules", {})
    known = subjects | set(rules)
    extras = sorted((set(bcond) | set(ccond)) - known)
    if extras:
        reasons.append("unlisted_condition")
        details.append(f"conditions not classified by policy: {extras}")

    for field in sorted(subjects):
        bvalue = bcond.get(field, _MISSING)
        cvalue = ccond.get(field, _MISSING)
        if bvalue is _MISSING or cvalue is _MISSING or _condition_is_missing(bvalue) or _condition_is_missing(cvalue):
            reasons.append("missing_condition")
            details.append(f"missing subject variable {field}")
            continue
        for label, value in (("baseline", bvalue), ("candidate", cvalue)):
            kind, kind_error = _json_condition_kind(value)
            if kind_error:
                reasons.append("invalid_condition_value")
                details.append(f"{label} subject variable {field}: {kind_error}")
            elif kind != "string":
                reasons.append("condition_type_not_allowed")
                details.append(f"{label} subject variable {field} must be a string, found {kind}")

    declared_used = False
    for field, rule in sorted(rules.items()):
        required = rule.get("required", True)
        in_b = field in bcond and not _condition_is_missing(bcond[field])
        in_c = field in ccond and not _condition_is_missing(ccond[field])
        if not in_b or not in_c:
            if required:
                reasons.append("missing_condition")
                details.append(f"missing required comparison condition {field}")
            continue
        allowed_types = rule.get("allowed_types", list(DEFAULT_RULE_ALLOWED_TYPES))
        if not isinstance(allowed_types, list) or not allowed_types or any(
            not isinstance(item, str) or item not in JSON_CONDITION_TYPES for item in allowed_types
        ):
            reasons.append("invalid_comparison_policy")
            details.append(f"policy rule {field} has invalid allowed_types")
            continue
        canonical_b, error_b = _canonical_condition_value(bcond[field])
        canonical_c, error_c = _canonical_condition_value(ccond[field])
        if error_b or error_c:
            reasons.append("invalid_condition_value")
            details.append(f"{field}: {error_b or error_c}")
            continue
        kind_b, _ = _json_condition_kind(bcond[field])
        kind_c, _ = _json_condition_kind(ccond[field])
        if kind_b not in allowed_types or kind_c not in allowed_types:
            reasons.append("condition_type_not_allowed")
            details.append(
                f"{field} policy allows {allowed_types!r}, found baseline={kind_b!r}, candidate={kind_c!r}"
            )
            continue
        if canonical_b == canonical_c:
            continue
        mode = rule.get("mode")
        if mode == "must_match":
            reasons.append("condition_mismatch")
            details.append(f"{field} differs but policy requires equality: {bcond[field]!r} != {ccond[field]!r}")
            continue
        matches: list[dict[str, Any]] = []
        for item in declarations:
            if not isinstance(item, dict) or item.get("field") != field:
                continue
            declared_b, declared_b_error = _canonical_condition_value(item.get("baseline_value"))
            declared_c, declared_c_error = _canonical_condition_value(item.get("candidate_value"))
            if declared_b_error or declared_c_error:
                reasons.append("invalid_declaration")
                details.append(f"{field} declaration contains a non-JSON value")
                continue
            if declared_b == canonical_b and declared_c == canonical_c:
                matches.append(item)
        if not matches:
            reasons.append("undeclared_condition_difference")
            details.append(f"{field} differs without a matching declaration")
            continue
        declaration = matches[0]
        if declaration.get("expected_effect") not in DECLARED_EFFECTS or not declaration.get("rationale"):
            reasons.append("invalid_declaration")
            details.append(f"{field} declaration lacks a valid expected_effect or rationale")
            continue
        declared_used = True
        details.append(
            f"declared {field} difference: {bcond[field]!r} vs {ccond[field]!r}; "
            f"expected_effect={declaration['expected_effect']}"
        )
    return sorted(set(reasons)), details, declared_used


def _direction_outcome(baseline: Fraction, candidate: Fraction, higher_is_better: bool) -> str:
    if candidate == baseline:
        return "unchanged"
    candidate_is_better = candidate > baseline if higher_is_better else candidate < baseline
    return "improved" if candidate_is_better else "regressed"


def _aggregate(values: list[Fraction], method: str) -> Fraction | None:
    if not values:
        return None
    if method == "mean":
        return sum(values, Fraction(0, 1)) / len(values)
    if method == "median":
        ordered = sorted(values)
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2
    return None


def derive_comparison_result(
    baseline: dict[str, Any] | list[dict[str, Any]] | None,
    candidate: dict[str, Any] | list[dict[str, Any]] | None,
    *,
    baseline_resource_id: str,
    candidate_resource_id: str,
    policy: Any = _POLICY_UNSET,
    declared_differences: list[dict[str, Any]] | None = None,
    aggregation_method: str = "all_consistent",
) -> dict[str, Any]:
    """Derive a comparison from all declared evidence without cherry-picking.

    Returns a structured result. Raw evaluations are never modified. Exact
    rational arithmetic is used for integers and canonical decimal strings.
    """

    active_policy = DEFAULT_COMPARISON_POLICY if policy is _POLICY_UNSET else policy
    declarations = declared_differences if declared_differences is not None else []
    baselines, duplicate_b = _deduplicate_evidence(_as_evidence_list(baseline))
    candidates, duplicate_c = _deduplicate_evidence(_as_evidence_list(candidate))
    excluded = duplicate_b + duplicate_c
    reasons: set[str] = set()
    details: list[str] = []
    notices: set[str] = set()
    if excluded:
        notices.add("duplicate_observations_deduplicated")
        details.append(f"{excluded} duplicate observation(s) excluded from counts")
    strength = "strict"

    def result(outcome: str) -> dict[str, Any]:
        return {
            "outcome": outcome,
            "strength": strength,
            "reason_codes": sorted(reasons),
            "notices": sorted(notices),
            "details": details,
            "policy_id": active_policy.get("policy_id") if isinstance(active_policy, dict) else None,
            "baseline_sample_count": len(baselines),
            "candidate_sample_count": len(candidates),
            "duplicate_observations_excluded": excluded,
        }

    policy_errors = _validate_condition_policy(active_policy)
    if policy_errors:
        reasons.add("invalid_comparison_policy")
        details.extend(policy_errors)
        return result("unknown")

    if not baselines:
        reasons.add("missing_baseline_evidence")
    if not candidates:
        reasons.add("missing_candidate_evidence")
    if baseline_resource_id == candidate_resource_id:
        reasons.add("invalid_subject")
    if aggregation_method not in AGGREGATION_METHODS:
        reasons.add("invalid_aggregation_method")
        details.append(f"unsupported aggregation method: {aggregation_method!r}")

    if not baselines or not candidates:
        return result("unknown")

    # Every referenced record must belong to the exact side and carry its own identity.
    for item in baselines:
        if item.get("subject_resource_id") != baseline_resource_id:
            reasons.add("invalid_subject")
            details.append(f"{item.get('evaluation_id')}: not a baseline subject")
        reasons.update(_metric_compatibility(item, active_policy))
    for item in candidates:
        if item.get("subject_resource_id") != candidate_resource_id:
            reasons.add("invalid_subject")
            details.append(f"{item.get('evaluation_id')}: not a candidate subject")
        reasons.update(_metric_compatibility(item, active_policy))

    # Metric definitions/units/scales must agree across the whole set.
    all_items = baselines + candidates
    reference_metric = all_items[0].get("metric", {}) if all_items else {}
    for item in all_items[1:]:
        for key in ("name", "definition", "unit", "higher_is_better", "scale"):
            if item.get("metric", {}).get(key) != reference_metric.get(key):
                reasons.add("metric_mismatch")
                details.append(f"{item.get('evaluation_id')}: metric field {key} differs")
    if all_items and any(item.get("dimension") != all_items[0].get("dimension") for item in all_items[1:]):
        reasons.add("metric_mismatch")
        details.append("dimension differs between evidence records")

    # Subject variables identify the tested variants. Multiple variants on one
    # side cannot be pooled as repeated runs of one resource configuration.
    subjects = active_policy.get("subject_variables", [])
    for label, items in (("baseline", baselines), ("candidate", candidates)):
        signatures = {
            tuple(item.get("conditions", {}).get(field) for field in subjects)
            for item in items if isinstance(item.get("conditions"), dict)
        }
        if len(signatures) > 1:
            reasons.add("mixed_subject_variables")
            details.append(f"{label} evidence mixes tested subject configurations")

    values_b: list[Fraction] = []
    values_c: list[Fraction] = []
    for label, items, output in (("baseline", baselines, values_b), ("candidate", candidates, values_c)):
        for item in items:
            parsed = _numeric_value(item)
            if parsed is None:
                reasons.add("invalid_numeric_value")
                details.append(f"{label} {item.get('evaluation_id')}: invalid value/value_type pair")
            else:
                output.append(parsed)

    pair_outcomes: list[str] = []
    declared_seen = False
    for b in baselines:
        for c in candidates:
            condition_reasons, condition_details, used = _compare_conditions(b, c, active_policy, declarations)
            reasons.update(condition_reasons)
            details.extend(condition_details)
            declared_seen = declared_seen or used
            if condition_reasons:
                continue
            bv, cv = _numeric_value(b), _numeric_value(c)
            if bv is not None and cv is not None:
                pair_outcomes.append(_direction_outcome(bv, cv, b["metric"]["higher_is_better"]))
    if declared_seen:
        strength = "declared_differences"
        notices.add("declared_condition_differences")

    # mean/median pool each side; forbid pooling across different allowed
    # nuisance values even if each pair had a declaration.
    if aggregation_method in {"mean", "median"} and not reasons:
        for field, rule in active_policy.get("rules", {}).items():
            if rule.get("mode") != "declared_difference_allowed":
                continue
            for label, items in (("baseline", baselines), ("candidate", candidates)):
                vals = {item["conditions"].get(field) for item in items}
                if len(vals) > 1:
                    reasons.add("heterogeneous_aggregation_conditions")
                    details.append(f"{label} {field} values differ within an aggregated sample")

    if reasons:
        return result("unknown")
    if not pair_outcomes:
        reasons.add("invalid_numeric_value")
        return result("unknown")
    higher = reference_metric.get("higher_is_better")
    if aggregation_method == "all_consistent":
        distinct = set(pair_outcomes)
        if len(distinct) > 1:
            reasons.add("conflicting_evidence")
            details.append(f"all-evidence rule produced conflicting directions: {sorted(distinct)}")
            return result("unknown")
        return result(pair_outcomes[0])
    aggregate_b = _aggregate(values_b, aggregation_method)
    aggregate_c = _aggregate(values_c, aggregation_method)
    if aggregate_b is None or aggregate_c is None or higher not in {True, False}:
        reasons.add("invalid_numeric_value")
        return result("unknown")
    return result(_direction_outcome(aggregate_b, aggregate_c, higher))


def derive_comparison_outcome(
    baseline: dict[str, Any] | list[dict[str, Any]] | None,
    candidate: dict[str, Any] | list[dict[str, Any]] | None,
    *,
    baseline_resource_id: str,
    candidate_resource_id: str,
    policy: Any = _POLICY_UNSET,
    declared_differences: list[dict[str, Any]] | None = None,
    aggregation_method: str = "all_consistent",
) -> str:
    """Compatibility wrapper returning only the controlled outcome string."""

    return derive_comparison_result(
        baseline, candidate,
        baseline_resource_id=baseline_resource_id,
        candidate_resource_id=candidate_resource_id,
        policy=policy,
        declared_differences=declared_differences,
        aggregation_method=aggregation_method,
    )["outcome"]


def validate_comparison(
    comparison: dict[str, Any],
    evaluations: dict[str, dict[str, Any]],
    *,
    policies: Mapping[str, dict[str, Any]] | None = None,
) -> list[str]:
    """Validate recorded outcome, strength, reasons and aggregation accounting."""

    errors: list[str] = []
    outcome = comparison.get("outcome")
    if outcome not in COMPARISON_OUTCOMES:
        return ["unknown comparison outcome"]
    baseline_id = comparison.get("baseline_resource_id")
    candidate_id = comparison.get("candidate_resource_id")
    if baseline_id == candidate_id:
        errors.append("comparison subjects must be different exact resources")
    refs = comparison.get("evidence_refs", [])
    if not isinstance(refs, list):
        return errors + ["evidence_refs must be a list"]
    if len(refs) != len(set(refs)):
        errors.append("duplicate evidence_refs are forbidden and were not counted twice")
    missing = [ref for ref in refs if ref not in evaluations]
    if missing:
        errors.append(f"comparison references missing evaluation evidence: {missing}")
    available = [evaluations[ref] for ref in dict.fromkeys(refs) if ref in evaluations]
    baselines = [item for item in available if item.get("subject_resource_id") == baseline_id]
    candidates = [item for item in available if item.get("subject_resource_id") == candidate_id]
    foreign = [item.get("evaluation_id") for item in available if item not in baselines and item not in candidates]
    if foreign:
        errors.append(f"comparison includes evidence for unrelated subjects: {foreign}")

    # A comparison may not relabel the meaning of its raw evidence. Check every
    # selected record on both sides before deriving any outcome.
    comparison_dimension = comparison.get("dimension")
    comparison_metric_name = comparison.get("metric_name")
    for item in available:
        evaluation_id = item.get("evaluation_id")
        if item.get("dimension") != comparison_dimension:
            errors.append(
                f"{evaluation_id}: evaluation dimension {item.get('dimension')!r} "
                f"does not match comparison dimension {comparison_dimension!r}"
            )
        actual_metric_name = item.get("metric", {}).get("name")
        if actual_metric_name != comparison_metric_name:
            errors.append(
                f"{evaluation_id}: evaluation metric.name {actual_metric_name!r} "
                f"does not match comparison metric_name {comparison_metric_name!r}"
            )
    if available:
        reference = available[0]
        reference_id = reference.get("evaluation_id")
        reference_metric = reference.get("metric", {})
        for item in available[1:]:
            evaluation_id = item.get("evaluation_id")
            item_metric = item.get("metric", {})
            for field in ("name", "definition", "unit", "higher_is_better", "scale"):
                if item_metric.get(field) != reference_metric.get(field):
                    errors.append(
                        f"{evaluation_id}: metric.{field} is incompatible with raw evidence {reference_id}"
                    )

    registry = dict(DEFAULT_COMPARISON_POLICIES)
    if policies is not None:
        if not isinstance(policies, Mapping):
            errors.append("comparison policies registry must be a mapping")
            return errors
        registry.update(policies)
    policy_id = comparison.get("condition_policy_id")
    selected_policy = registry.get(policy_id)
    if selected_policy is None:
        errors.append(f"missing comparison policy: {policy_id!r}")
        return errors
    if not isinstance(selected_policy, dict):
        errors.append(f"comparison policy {policy_id!r} must be an object, found {type(selected_policy).__name__}")
        return errors
    if selected_policy.get("policy_id") != policy_id:
        errors.append(f"comparison policy registry key {policy_id!r} does not match embedded policy_id {selected_policy.get('policy_id')!r}")
        return errors
    aggregation = comparison.get("aggregation", {})
    method = aggregation.get("method")
    result = derive_comparison_result(
        baselines, candidates,
        baseline_resource_id=baseline_id,
        candidate_resource_id=candidate_id,
        policy=selected_policy,
        declared_differences=comparison.get("declared_differences", []),
        aggregation_method=method,
    )
    if outcome != result["outcome"]:
        errors.append(f"recorded outcome {outcome!r} differs from derived {result['outcome']!r}: {result['reason_codes']}")
    if comparison.get("comparison_strength") != result["strength"]:
        errors.append(f"comparison_strength must be {result['strength']!r}, not {comparison.get('comparison_strength')!r}")
    if sorted(set(comparison.get("reason_codes", []))) != result["reason_codes"]:
        errors.append(f"reason_codes do not match derived reasons: {result['reason_codes']}")
    expected_counts = {
        "method": method,
        "baseline_sample_count": result["baseline_sample_count"],
        "candidate_sample_count": result["candidate_sample_count"],
        "duplicate_observations_excluded": result["duplicate_observations_excluded"],
    }
    for key, expected in expected_counts.items():
        if aggregation.get(key) != expected:
            errors.append(f"aggregation.{key} must record {expected!r}")
    if result["outcome"] != "unknown" and comparison.get("reason_codes"):
        errors.append("conclusive comparisons cannot carry unknown reason_codes")
    return errors


def validate_substitution(
    relation: dict[str, Any],
    evaluations: dict[str, dict[str, Any]],
) -> list[str]:
    """Check a use-scoped substitution record against raw evaluation subjects."""

    errors: list[str] = []
    if relation.get("relation_class") != "substitution":
        return ["not a substitution relation"]
    assessment = relation.get("assessment")
    if assessment not in SUBSTITUTION_ASSESSMENTS:
        return ["invalid substitution assessment"]
    replacement = relation.get("replacement_resource_id")
    incumbent = relation.get("incumbent_resource_id")
    if not replacement or not incumbent or replacement == incumbent:
        errors.append("replacement and incumbent must be two different resource IDs")
    applicable = relation.get("applicable_uses", [])
    uncovered = relation.get("uncovered_uses", [])
    refs = relation.get("evidence_refs", [])
    if assessment == "full" and (not applicable or uncovered):
        errors.append("full substitution needs covered uses and no uncovered uses")
    if assessment == "partial" and (not applicable or not uncovered):
        errors.append("partial substitution must list both applicable and uncovered uses")
    if assessment == "none" and (applicable or not uncovered):
        errors.append("none assessment needs no covered uses and at least one uncovered use")
    if assessment in {"full", "partial", "none"}:
        if not relation.get("assessed_at"):
            errors.append("conclusive substitution needs a judgment time")
        if len(refs) < 2:
            errors.append("conclusive substitution needs evidence for both resources")
        missing = [ref for ref in refs if ref not in evaluations]
        if missing:
            errors.append(f"substitution references missing evaluation evidence: {missing}")
        subjects = {evaluations[ref].get("subject_resource_id") for ref in refs if ref in evaluations}
        if replacement not in subjects or incumbent not in subjects:
            errors.append("substitution evidence must cover both exact replacement and incumbent resources")
    return errors
