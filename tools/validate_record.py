"""Unified Schema -> business-rule validation for one archive record.

Draft 2020-12 shape validation is performed by the JsonSchema.Net assembly
bundled with PowerShell 7.7; no package is installed or downloaded. Business
rules reuse the existing functions in archive_rules.py. Cross-record checks
run only when the caller supplies the relevant in-memory context; this module
does not invent registries, persistent state, or physical evidence.
"""

from __future__ import annotations

from collections.abc import Mapping as MappingABC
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


def _context_value(context: Mapping[str, Any] | None, key: str, expected: type | tuple[type, ...]) -> tuple[Any, ValidationIssue | None]:
    if context is None or key not in context:
        return None, ValidationIssue("context", "context_missing", f"context.{key}", f"context.{key} is required for cross-record validation")
    value = context[key]
    if not isinstance(value, expected):
        return None, ValidationIssue(
            "context", "context_type_invalid", f"context.{key}",
            f"context.{key} must be {getattr(expected, '__name__', expected)}, found {type(value).__name__}",
        )
    return value, None


def _schema_issue_summary(issues: tuple[ValidationIssue, ...]) -> str:
    messages = [issue.message for issue in issues[:3] if issue.message]
    suffix = f"; ... (+{len(issues) - 3} more)" if len(issues) > 3 else ""
    return "; ".join(messages) + suffix if messages else "Schema rejected context record"


def _check_mapping_records(
    name: str,
    value: MappingABC,
    schema_name: str,
    id_field: str,
    issues: list[ValidationIssue],
) -> None:
    for key, record in value.items():
        location = f"context.{name}[{key!r}]"
        if not isinstance(key, str) or not key:
            issues.append(ValidationIssue("context", "context_type_invalid", location, "mapping key must be a non-empty string"))
            continue
        if not isinstance(record, MappingABC):
            issues.append(ValidationIssue(
                "context", "context_type_invalid", location,
                f"context record must be an object, found {type(record).__name__}",
            ))
            continue
        record_id = record.get(id_field)
        if record_id != key:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", location,
                f"mapping key {key!r} does not match record {id_field} {record_id!r}",
            ))
            continue
        valid, schema_issues = _schema_check(record, schema_name)
        if not valid:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", location,
                f"context record failed {schema_name}: {_schema_issue_summary(schema_issues)}",
            ))


def _check_list_records(
    name: str,
    value: list[Any],
    schema_name: str,
    id_field: str,
    issues: list[ValidationIssue],
) -> None:
    first_index_by_id: dict[str, int] = {}
    for index, record in enumerate(value):
        location = f"context.{name}[{index}]"
        if not isinstance(record, MappingABC):
            issues.append(ValidationIssue(
                "context", "context_type_invalid", location,
                f"context record must be an object, found {type(record).__name__}",
            ))
            continue
        valid, schema_issues = _schema_check(record, schema_name)
        if not valid:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", location,
                f"context record failed {schema_name}: {_schema_issue_summary(schema_issues)}",
            ))
            continue
        record_id = record.get(id_field)
        if record_id in first_index_by_id:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", location,
                f"duplicate {id_field} {record_id!r}; first occurrence at index {first_index_by_id[record_id]}",
            ))
        else:
            first_index_by_id[record_id] = index


def _check_policy_mapping(value: MappingABC, issues: list[ValidationIssue]) -> None:
    for key, policy in value.items():
        location = f"context.policies[{key!r}]"
        if not isinstance(key, str) or not key:
            issues.append(ValidationIssue("context", "context_type_invalid", location, "policy registry key must be a non-empty string"))
            continue
        if not isinstance(policy, dict):
            issues.append(ValidationIssue(
                "context", "context_type_invalid", location,
                f"comparison policy must be an object, found {type(policy).__name__}",
            ))
            continue
        if policy.get("policy_id") != key:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", location,
                f"policy registry key {key!r} does not match embedded policy_id {policy.get('policy_id')!r}",
            ))
            continue
        policy_errors = rules._validate_condition_policy(policy)
        if policy_errors:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", location,
                "comparison policy failed structural validation: " + "; ".join(policy_errors),
            ))


def _preflight_context(
    record_type: str,
    record: Mapping[str, Any],
    context: Mapping[str, Any] | None,
) -> list[ValidationIssue]:
    """Validate only structures read by business rules; never run business checks."""

    if context is not None and not isinstance(context, MappingABC):
        return [ValidationIssue(
            "context", "context_type_invalid", "context",
            f"context must be a mapping, found {type(context).__name__}",
        )]

    required: dict[str, type | tuple[type, ...]] = {}
    if record_type == "evaluation":
        required = {"resources": MappingABC}
    elif record_type == "evaluation_comparison":
        required = {"evaluations": MappingABC, "policies": MappingABC}
    elif record_type == "resource_relation" and record.get("relation_class") == "substitution":
        required = {"evaluations": MappingABC}
    elif record_type == "replica":
        required = {
            "resources": MappingABC, "manifests": MappingABC,
            "replica_events": list, "evidence_records": list,
        }
    elif record_type == "replica_event":
        required = {"replica": MappingABC, "replica_events": list, "evidence_records": list}
    elif record_type == "lifecycle_event":
        required = {
            "lifecycle_events": list, "lifecycle_policy": dict,
            "replicas": list, "replica_events": list, "evidence_records": list,
        }

    issues: list[ValidationIssue] = []
    values: dict[str, Any] = {}
    for key, expected in required.items():
        value, error = _context_value(context, key, expected)
        if error:
            issues.append(error)
        else:
            values[key] = value
    if issues:
        return issues

    for key in ("resources", "evaluations", "manifests"):
        if key in values:
            schema_name, id_field = {
                "resources": ("resource.schema.json", "resource_id"),
                "evaluations": ("evaluation.schema.json", "evaluation_id"),
                "manifests": ("manifest.schema.json", "manifest_id"),
            }[key]
            _check_mapping_records(key, values[key], schema_name, id_field, issues)
    if "policies" in values:
        _check_policy_mapping(values["policies"], issues)
    for key, schema_name, id_field in (
        ("replica_events", "replica-event.schema.json", "event_id"),
        ("evidence_records", "operational-evidence.schema.json", "evidence_id"),
        ("lifecycle_events", "lifecycle-event.schema.json", "event_id"),
        ("replicas", "replica.schema.json", "replica_id"),
    ):
        if key in values:
            _check_list_records(key, values[key], schema_name, id_field, issues)
    if "replica" in values:
        valid, schema_issues = _schema_check(values["replica"], "replica.schema.json")
        if not valid:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", "context.replica",
                f"context record failed replica.schema.json: {_schema_issue_summary(schema_issues)}",
            ))
    if "lifecycle_policy" in values:
        normalized, policy_errors = rules._validate_lifecycle_policy(values["lifecycle_policy"])
        if normalized is None or policy_errors:
            issues.append(ValidationIssue(
                "context", "context_record_invalid", "context.lifecycle_policy",
                "lifecycle policy failed structural validation: " + "; ".join(policy_errors),
            ))
    return issues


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
            evaluations, error = _context_value(context, "evaluations", MappingABC)
            if error:
                issues.append(error)
            else:
                run("validate_substitution", rules.validate_substitution(record, evaluations))
    elif record_type == "evaluation":
        resources, error = _context_value(context, "resources", MappingABC)
        if error:
            issues.append(error)
        else:
            run("validate_evaluation_subject", rules.validate_evaluation_subject(record, resources))
    elif record_type == "evaluation_comparison":
        evaluations, eval_error = _context_value(context, "evaluations", MappingABC)
        policies, policy_error = _context_value(context, "policies", MappingABC)
        if eval_error:
            issues.append(eval_error)
        if policy_error:
            issues.append(policy_error)
        if not eval_error and not policy_error:
            run("validate_comparison", rules.validate_comparison(record, evaluations, policies=policies))
    elif record_type == "replica":
        resources, resources_error = _context_value(context, "resources", MappingABC)
        manifests, manifests_error = _context_value(context, "manifests", MappingABC)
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
    context_issues = _preflight_context(detected, record, context)
    if context_issues:
        return ValidationResult(
            detected, record_id, False, False,
            "passed", "failed", tuple(context_issues), (), (),
        )
    business_status, business_issues, checks, unverified = _business_issues(detected, record, context)
    valid = not business_issues
    complete = valid and not unverified and business_status != "context_error"
    return ValidationResult(
        detected, record_id, valid, complete,
        "passed", business_status, tuple(business_issues),
        tuple(checks), tuple(unverified),
    )
