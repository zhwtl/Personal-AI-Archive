"""Unified Schema -> business-rule validation for one archive record.

Draft 2020-12 shape validation is performed by the JsonSchema.Net assembly
bundled with PowerShell 7.7; no package is installed or downloaded. Business
rules reuse the existing functions in archive_rules.py. Cross-record checks
run only when the caller supplies the relevant in-memory context; this module
does not invent registries, persistent state, or physical evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any, Mapping

import archive_rules as rules


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas" / "draft"
SCHEMA_HELPER = ROOT / "tools" / "validate_record_schema.ps1"

SCHEMA_BY_TYPE = {
    "resource": "resource.schema.json",
    "manifest": "manifest.schema.json",
    "storage_location": "storage-location.schema.json",
    "resource_relation": "resource-relation.schema.json",
    "evaluation": "evaluation.schema.json",
    "evaluation_comparison": "evaluation-comparison.schema.json",
    "lifecycle_event": "lifecycle-event.schema.json",
    "replica_event": "replica-event.schema.json",
    "operational_evidence": "operational-evidence.schema.json",
    "replica": "replica.schema.json",
}


@dataclass(frozen=True)
class ValidationIssue:
    stage: str
    code: str
    location: str
    message: str
    schema_location: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result = {
            "stage": self.stage,
            "code": self.code,
            "location": self.location,
            "message": self.message,
        }
        if self.schema_location is not None:
            result["schema_location"] = self.schema_location
        return result


@dataclass(frozen=True)
class ValidationResult:
    record_type: str | None
    record_id: str | None
    valid: bool
    complete: bool
    schema_status: str
    business_status: str
    issues: tuple[ValidationIssue, ...]
    checks: tuple[str, ...]
    unverified: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_type": self.record_type,
            "record_id": self.record_id,
            "valid": self.valid,
            "complete": self.complete,
            "schema_status": self.schema_status,
            "business_status": self.business_status,
            "issues": [issue.to_dict() for issue in self.issues],
            "checks": list(self.checks),
            "unverified": list(self.unverified),
        }


def _record_id(record: Mapping[str, Any], record_type: str | None = None) -> str | None:
    primary = {
        "resource": "resource_id", "manifest": "manifest_id",
        "storage_location": "location_id", "resource_relation": "relation_id",
        "evaluation": "evaluation_id", "evaluation_comparison": "comparison_id",
        "replica": "replica_id", "replica_event": "event_id",
        "lifecycle_event": "event_id", "operational_evidence": "evidence_id",
    }
    keys = ([primary[record_type]] if record_type in primary else []) + [
        "resource_id", "manifest_id", "location_id", "relation_id",
        "evaluation_id", "comparison_id", "replica_id", "event_id", "evidence_id",
    ]
    for key in dict.fromkeys(keys):
        value = record.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def detect_record_type(record: Any) -> tuple[str | None, str | None]:
    """Identify one supported record shape without coercing malformed data."""

    if not isinstance(record, dict):
        return None, f"record must be an object, found {type(record).__name__}"
    candidates: list[str] = []
    if "resource_id" in record and "resource_type" in record:
        candidates.append("resource")
    if "manifest_id" in record and "files" in record and "resource_id" in record:
        candidates.append("manifest")
    if "location_id" in record and "kind" in record and "instances" in record:
        candidates.append("storage_location")
    if "relation_id" in record and "relation_class" in record:
        candidates.append("resource_relation")
    if "evaluation_id" in record and "subject_resource_id" in record:
        candidates.append("evaluation")
    if "comparison_id" in record and "baseline_resource_id" in record:
        candidates.append("evaluation_comparison")
    if "evidence_id" in record and "evidence_type" in record:
        candidates.append("operational_evidence")
    if "replica_id" in record and "state_event_id" in record and "state" in record:
        candidates.append("replica")
    if "event_id" in record and "action" in record and "from_state" in record:
        if isinstance(record.get("event_id"), str) and record["event_id"].startswith("pai:revt:"):
            candidates.append("replica_event")
        elif "resource_id" in record and "manifest_id" not in record:
            candidates.append("lifecycle_event")
    # A lifecycle event carries resource_id, an event carries no resource_type.
    if len(candidates) != 1:
        if not candidates:
            return None, "record type could not be identified"
        return None, f"record matched multiple types: {sorted(candidates)}"
    return candidates[0], None


def _schema_check(record: dict[str, Any], schema_name: str) -> tuple[bool, tuple[ValidationIssue, ...]]:
    try:
        record_json = json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        return False, (
            ValidationIssue("dispatch", "record_not_json", "$", f"record is not strict JSON data: {exc}"),
        )
    pwsh = shutil.which("pwsh")
    if not pwsh:
        return False, (
            ValidationIssue("infrastructure", "schema_engine_unavailable", "$", "PowerShell 7 pwsh was not found"),
        )
    try:
        completed = subprocess.run(
            [
                pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
                str(SCHEMA_HELPER), "-SchemaPath", str(SCHEMA_DIR / schema_name),
            ],
            input=record_json,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, (
            ValidationIssue("infrastructure", "schema_engine_failed", "$", f"schema engine invocation failed: {exc}"),
        )
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout or "schema engine returned no details").strip()
        return False, (
            ValidationIssue("infrastructure", "schema_engine_failed", "$", message),
        )
    try:
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        return False, (
            ValidationIssue("infrastructure", "schema_engine_output_invalid", "$", f"cannot parse schema result: {exc}"),
        )
    issues = tuple(
        ValidationIssue(
            stage="infrastructure" if item.get("code") == "schema_validation_infrastructure_error" else "schema",
            code=str(item.get("code", "schema_violation")),
            location=str(item.get("location", "")),
            schema_location=str(item.get("schema_location", "")),
            message=str(item.get("message", "")),
        )
        for item in payload.get("issues", [])
        if isinstance(item, dict)
    )
    return bool(payload.get("schema_valid", False)), issues


def _context_value(context: Mapping[str, Any] | None, key: str, expected: type) -> tuple[Any, ValidationIssue | None]:
    if context is None or key not in context:
        return None, ValidationIssue("context", "context_missing", f"context.{key}", f"context.{key} is required for cross-record validation")
    value = context[key]
    if not isinstance(value, expected):
        return None, ValidationIssue(
            "context", "context_type_invalid", f"context.{key}",
            f"context.{key} must be {expected.__name__}, found {type(value).__name__}",
        )
    return value, None


def _business_issues(
    record_type: str,
    record: dict[str, Any],
    context: Mapping[str, Any] | None,
) -> tuple[str, list[ValidationIssue], list[str], list[str]]:
    """Execute only existing business validators; never fabricate context."""

    issues: list[ValidationIssue] = []
    checks: list[str] = []
    unverified: list[str] = []

    def run(function_name: str, errors: list[str]) -> None:
        checks.append(function_name)
        for message in errors:
            location = message.split(":", 1)[0] if message.startswith("pai:") and ":" in message else "business"
            issues.append(ValidationIssue("business", "business_rule_violation", location, message))

    if record_type == "manifest":
        run("validate_manifest", rules.validate_manifest(record))
    elif record_type == "operational_evidence":
        run("validate_evidence_record", rules.validate_evidence_record(record))
    elif record_type == "resource":
        unverified.append("Resource reference closure is not checked by a persistent registry")
    elif record_type == "storage_location":
        unverified.append("Store-instance lifecycle and Replica references are not checked without a registry")
    elif record_type == "resource_relation":
        if record.get("relation_class") == "provenance":
            unverified.append("Provenance evidence references have no independent business validator")
        else:
            evaluations, error = _context_value(context, "evaluations", dict)
            if error:
                issues.append(error)
            else:
                run("validate_substitution", rules.validate_substitution(record, evaluations))
    elif record_type == "evaluation":
        resources, error = _context_value(context, "resources", dict)
        if error:
            issues.append(error)
        else:
            run("validate_evaluation_subject", rules.validate_evaluation_subject(record, resources))
    elif record_type == "evaluation_comparison":
        evaluations, eval_error = _context_value(context, "evaluations", dict)
        policies, policy_error = _context_value(context, "policies", dict)
        if eval_error:
            issues.append(eval_error)
        if policy_error:
            issues.append(policy_error)
        if not eval_error and not policy_error:
            run("validate_comparison", rules.validate_comparison(record, evaluations, policies=policies))
    elif record_type == "replica":
        resources, resources_error = _context_value(context, "resources", dict)
        manifests, manifests_error = _context_value(context, "manifests", dict)
        histories, histories_error = _context_value(context, "replica_events", list)
        evidence, evidence_error = _context_value(context, "evidence_records", list)
        for error in (resources_error, manifests_error, histories_error, evidence_error):
            if error:
                issues.append(error)
        if not any((resources_error, manifests_error, histories_error, evidence_error)):
            run("validate_replica_link", rules.validate_replica_link(record, resources, manifests))
            run("validate_replica_history", rules.validate_replica_history(record, histories, evidence))
    elif record_type == "replica_event":
        replica, replica_error = _context_value(context, "replica", dict)
        histories, histories_error = _context_value(context, "replica_events", list)
        evidence, evidence_error = _context_value(context, "evidence_records", list)
        for error in (replica_error, histories_error, evidence_error):
            if error:
                issues.append(error)
        if not any((replica_error, histories_error, evidence_error)):
            if not any(item == record for item in histories):
                issues.append(ValidationIssue("context", "record_not_in_context", "context.replica_events", "validated replica event is not present in context.replica_events"))
            run("validate_replica_history", rules.validate_replica_history(replica, histories, evidence))
    elif record_type == "lifecycle_event":
        lifecycle_events, events_error = _context_value(context, "lifecycle_events", list)
        lifecycle_policy, policy_error = _context_value(context, "lifecycle_policy", dict)
        replicas, replicas_error = _context_value(context, "replicas", list)
        histories, histories_error = _context_value(context, "replica_events", list)
        evidence, evidence_error = _context_value(context, "evidence_records", list)
        for error in (events_error, policy_error, replicas_error, histories_error, evidence_error):
            if error:
                issues.append(error)
        if not any((events_error, policy_error, replicas_error, histories_error, evidence_error)):
            if not any(item == record for item in lifecycle_events):
                issues.append(ValidationIssue("context", "record_not_in_context", "context.lifecycle_events", "validated lifecycle event is not present in context.lifecycle_events"))
            run(
                "validate_lifecycle",
                rules.validate_lifecycle(
                    lifecycle_events, lifecycle_policy, replicas,
                    evidence_records=evidence, replica_events=histories,
                ),
            )
    else:
        unverified.append(f"No business validator is registered for {record_type}")
    if issues:
        status = "failed"
    elif checks:
        status = "passed"
    else:
        status = "not_applicable"
    return status, issues, checks, unverified


def validate_record(
    record: Any,
    *,
    record_type: str | None = None,
    context: Mapping[str, Any] | None = None,
) -> ValidationResult:
    """Validate one record through Schema first, then applicable business rules."""

    detected = record_type
    detection_error: str | None = None
    if detected is None:
        detected, detection_error = detect_record_type(record)
    elif detected not in SCHEMA_BY_TYPE:
        detection_error = f"unsupported record_type: {detected!r}"
    if detection_error or detected is None:
        issue = ValidationIssue("dispatch", "record_type_unknown", "$", detection_error or "record type unknown")
        return ValidationResult(
            detected, _record_id(record, detected) if isinstance(record, dict) else None,
            False, False, "not_run", "not_run", (issue,), (), (),
        )
    record_id = _record_id(record, detected)
    schema_valid, schema_issues = _schema_check(record, SCHEMA_BY_TYPE[detected])
    if not schema_valid:
        infrastructure = any(issue.stage == "infrastructure" for issue in schema_issues)
        return ValidationResult(
            detected, record_id, False, False,
            "error" if infrastructure else "failed", "not_run",
            schema_issues, (), (),
        )
    business_status, business_issues, checks, unverified = _business_issues(detected, record, context)
    valid = not business_issues
    complete = valid and not unverified and business_status != "context_error"
    return ValidationResult(
        detected, record_id, valid, complete,
        "passed", business_status, tuple(business_issues),
        tuple(checks), tuple(unverified),
    )
