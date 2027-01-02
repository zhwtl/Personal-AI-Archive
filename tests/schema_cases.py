"""Synthetic schema fixtures for PAI draft 0.2.0. No real resource is assessed."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import archive_rules as rules  # noqa: E402


def uid(kind: str, tail: int) -> str:
    return f"pai:{kind}:0193f0a0-0000-7000-8000-{tail:012d}"


R1 = uid("r", 1)
R2 = uid("r", 2)
M1 = uid("man", 101)
LOC1 = uid("loc", 301)
STORE1 = uid("store", 401)
E1 = uid("e", 501)
E2 = uid("e", 502)
OP1 = uid("op", 601)
OP2 = uid("op", 602)
T0 = "2027-01-01T00:00:00Z"
T1 = "2027-01-02T00:00:00Z"


def case(schema: str, name: str, expected: bool, document: dict) -> dict:
    return {"schema": schema, "name": name, "expect_valid": expected, "document": document}


def base_resource(resource_type: str, profile: str | None = None) -> dict:
    item = {
        "schema_version": "0.2.0-draft",
        "resource_id": R1,
        "resource_type": resource_type,
        "name": "Synthetic schema fixture only",
        "version": {"label": "fixture-v0"},
        "creators": [{"name": "Fixture authors", "kind": "unknown"}],
        "sources": [{"kind": "model_card", "authority": "owner", "url": "https://example.invalid/fixture"}],
        "rights": {"components": [{"component": "weights", "status": "unclear", "gated": "unknown"}]},
        "collection": {"grade": "unassessed", "rationale": "Synthetic record; no model assessed.", "custody_scope": "undecided"},
        "created_at": T0,
        "updated_at": T0,
    }
    if profile:
        item[profile] = {}
    return item


def resource_cases() -> list[dict]:
    s = "resource.schema.json"
    cases: list[dict] = []
    for name, kind, profile in [
        ("valid_model_original_unknown_details", "model", "model_profile"),
        ("valid_ai_infrastructure", "ai_infrastructure", "infrastructure_profile"),
        ("valid_dataset_metadata_only", "dataset", "dataset_profile"),
        ("valid_technical_report", "technical_report", "technical_report_profile"),
        ("valid_other_no_profile", "other", None),
    ]:
        obj = base_resource(kind, profile)
        if kind == "model":
            obj["model_profile"] = {"quantization": {"mode": "original"}}
        elif kind == "dataset":
            obj["dataset_profile"] = {"retention_request": "metadata_only"}
        cases.append(case(s, name, True, obj))

    quantized = base_resource("model", "model_profile")
    quantized["resource_id"] = R2
    quantized["model_profile"] = {"quantization": {"mode": "quantized", "method": "synthetic-only", "bits": 4, "source_resource_id": R1}}
    cases.append(case(s, "valid_quantized_is_distinct_resource", True, quantized))

    for name, kind, profile, wrong in [
        ("invalid_model_missing_profile", "model", None, None),
        ("invalid_model_with_dataset_profile", "model", "dataset_profile", None),
        ("invalid_dataset_missing_profile", "dataset", None, None),
        ("invalid_dataset_with_model_profile", "dataset", "model_profile", None),
        ("invalid_infrastructure_missing_profile", "ai_infrastructure", "technical_report_profile", None),
        ("invalid_report_with_infrastructure_profile", "technical_report", "infrastructure_profile", None),
        ("invalid_other_with_profile", "other", "dataset_profile", None),
    ]:
        cases.append(case(s, name, False, base_resource(kind, profile or wrong)))

    missing_source = copy.deepcopy(quantized)
    del missing_source["model_profile"]["quantization"]["source_resource_id"]
    cases.append(case(s, "invalid_quantized_missing_source_resource", False, missing_source))
    old_version = base_resource("model", "model_profile")
    old_version["schema_version"] = "0.1.0-draft"
    cases.append(case(s, "invalid_old_schema_version", False, old_version))
    return cases


def manifest_document(paths: list[str], sizes: list[int] | None = None) -> dict:
    sizes = sizes or [0] * len(paths)
    unsigned = {
        "schema_version": "0.3.0-draft",
        "manifest_id": M1,
        "resource_id": R1,
        "generated_at": T0,
        "bundle_label": "synthetic fixture",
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
                "path": path,
                "size_bytes": size,
                "sha256": hashlib.sha256((path.encode("utf-8") * max(size, 0))[:size] if size else b"").hexdigest(),
                "role": "synthetic_fixture",
            }
            for path, size in zip(paths, sizes)
        ],
    }
    return rules.seal_manifest(unsigned)


def manifest_cases() -> list[dict]:
    s = "manifest.schema.json"
    good = manifest_document(["config.json", "model-00001.safetensors", "tokenizer.json"], [2, 9, 7])
    cases = [case(s, "valid_sealed_multifile_manifest", True, good)]
    cases.append(case(s, "valid_zero_byte_and_unicode_nfc_path", True, manifest_document(["词表/空文件.txt"], [0])))

    def mutate(name: str, fn) -> None:
        bad = copy.deepcopy(good)
        fn(bad)
        cases.append(case(s, name, False, bad))

    mutate("invalid_digest_scope_includes_self", lambda x: x["canonicalization"].__setitem__("digest_scope", "manifest_including_canonical_digest"))
    mutate("invalid_canonicalization_algorithm", lambda x: x["canonicalization"].__setitem__("json_canonicalization", "JSON-SORT-ONLY"))
    mutate("invalid_digest_algorithm", lambda x: x["canonical_digest"].__setitem__("algorithm", "SHA-1"))
    mutate("invalid_absolute_path", lambda x: x["files"][0].__setitem__("path", "/config.json"))
    mutate("invalid_parent_segment", lambda x: x["files"][0].__setitem__("path", "../config.json"))
    mutate("invalid_backslash_path", lambda x: x["files"][0].__setitem__("path", "sub\\config.json"))
    mutate("invalid_symlink_entry", lambda x: x["files"][0].__setitem__("entry_type", "symbolic_link"))
    mutate("invalid_uppercase_digest", lambda x: x["files"][0].__setitem__("sha256", "A" * 64))
    mutate("invalid_negative_size", lambda x: x["files"][0].__setitem__("size_bytes", -1))
    mutate("invalid_generated_at_format", lambda x: x.__setitem__("generated_at", "not-a-time"))
    for label, bad_path in [
        ("question_mark", "bad?.txt"), ("asterisk", "bad*.txt"), ("double_quote", 'bad"name.txt'),
        ("less_than", "bad<name>.txt"), ("greater_than", "bad>name.txt"), ("pipe", "bad|name.txt"),
    ]:
        mutate(f"invalid_windows_character_{label}", lambda x, value=bad_path: x["files"][0].__setitem__("path", value))
    return cases


def replica(state: str = "active") -> dict:
    item = {
        "schema_version": "0.3.0-draft",
        "replica_id": uid("rep", 201),
        "resource_id": R1,
        "manifest_id": M1,
        "location_id": LOC1,
        "store_instance_id": STORE1,
        "state": state,
        "state_event_id": uid("revt", 299),
        "storage_locator_hint": "E:\\SyntheticOnly\\pai-store\\v1",
        "created_at": T0,
        "last_verified_at": T0,
        "verification_report_refs": [OP1],
    }
    if state == "damaged":
        item["state_detail"] = "Synthetic checksum mismatch"
    if state == "removed_verified":
        item.update({"removed_at": T1, "removal_report_refs": [OP2]})
    if state == "removal_unverified":
        item["state_detail"] = "Synthetic manual cloud has no verifiable removal receipt"
    if state == "inaccessible":
        item["state_detail"] = "Synthetic offline medium is disconnected"
    return item


def replica_cases() -> list[dict]:
    s = "replica.schema.json"
    cases = [case(s, f"valid_{state}", True, replica(state)) for state in ["active", "damaged", "removal_pending", "removed_verified", "removal_unverified", "inaccessible"]]

    def invalid(name: str, fn) -> None:
        bad = replica("active")
        fn(bad)
        cases.append(case(s, name, False, bad))

    invalid("invalid_active_missing_verification_time", lambda x: x.pop("last_verified_at"))
    invalid("invalid_active_missing_report", lambda x: x.pop("verification_report_refs"))
    invalid("invalid_missing_state_history_head", lambda x: x.pop("state_event_id"))
    invalid("invalid_unknown_state", lambda x: x.__setitem__("state", "deleted"))
    invalid("invalid_restore_time_without_report", lambda x: x.__setitem__("last_restore_verified_at", T1))
    bad = replica("removed_verified"); bad.pop("removal_report_refs"); cases.append(case(s, "invalid_removed_verified_without_report", False, bad))
    bad = replica("removal_unverified"); bad.pop("state_detail"); cases.append(case(s, "invalid_removal_unverified_without_detail", False, bad))
    bad = replica("inaccessible"); bad.pop("state_detail"); cases.append(case(s, "invalid_inaccessible_without_detail", False, bad))
    bad = replica("active"); bad.pop("storage_locator_hint"); cases.append(case(s, "invalid_missing_locator_hint", False, bad))
    return cases


def provenance(relation_type: str) -> dict:
    return {
        "schema_version": "0.2.0-draft",
        "relation_id": uid("rel", 701),
        "relation_class": "provenance",
        "relation_type": relation_type,
        "subject_resource_id": R2,
        "object_resource_id": R1,
        "asserted_at": T0,
        "evidence_refs": ["https://example.invalid/provenance-fixture"],
    }


def substitution(assessment: str) -> dict:
    applicable = {"full": ["use-a"], "partial": ["use-a"], "none": [], "unknown": []}[assessment]
    uncovered = {"full": [], "partial": ["use-b"], "none": ["use-b"], "unknown": []}[assessment]
    return {
        "schema_version": "0.2.0-draft",
        "relation_id": uid("rel", 702),
        "relation_class": "substitution",
        "replacement_resource_id": R2,
        "incumbent_resource_id": R1,
        "assessment": assessment,
        "assessed_at": T0,
        "applicable_uses": applicable,
        "uncovered_uses": uncovered,
        "evidence_refs": [E1, E2] if assessment != "unknown" else [],
        "rationale": "Synthetic use-scoped judgment; not a real model comparison.",
    }


def relation_cases() -> list[dict]:
    s = "resource-relation.schema.json"
    cases: list[dict] = []
    for kind in ["same_family", "derived_from", "quantized_from", "fine_tuned_from", "converted_from", "supersedes_release"]:
        cases.append(case(s, f"valid_provenance_{kind}", True, provenance(kind)))
    for assessment in ["full", "partial", "none", "unknown"]:
        cases.append(case(s, f"valid_substitution_{assessment}", True, substitution(assessment)))

    def add_bad(name: str, item: dict) -> None:
        cases.append(case(s, name, False, item))

    x = provenance("same_family"); x["assessment"] = "full"; add_bad("invalid_provenance_carries_substitution", x)
    x = substitution("partial"); x["uncovered_uses"] = []; add_bad("invalid_partial_empty_uncovered_uses", x)
    x = substitution("partial"); x["applicable_uses"] = []; add_bad("invalid_partial_empty_applicable_uses", x)
    x = substitution("partial"); x["evidence_refs"] = [E1]; add_bad("invalid_partial_single_subject_evidence", x)
    x = substitution("partial"); x.pop("assessed_at"); add_bad("invalid_partial_missing_judgment_time", x)
    x = substitution("partial"); x.pop("uncovered_uses"); add_bad("invalid_partial_missing_uncovered_field", x)
    x = substitution("full"); x["uncovered_uses"] = ["hidden-gap"]; add_bad("invalid_full_with_uncovered_use", x)
    x = substitution("none"); x["applicable_uses"] = ["claimed-use"]; add_bad("invalid_none_with_applicable_use", x)
    x = substitution("partial"); x.pop("rationale"); add_bad("invalid_substitution_missing_rationale", x)
    x = provenance("same_family"); x["relation_type"] = "replaces_for_use"; add_bad("invalid_unknown_provenance_type", x)
    return cases


def evaluation(subject: str = R1, value=50, *, baseline: bool = True) -> dict:
    return {
        "schema_version": "0.3.0-draft",
        "evaluation_id": E1 if baseline else E2,
        "observation_id": "fixture-base-observation" if baseline else "fixture-candidate-observation",
        "subject_resource_id": subject,
        "dimension": "coding",
        "source_class": "independent_third_party",
        "metric": {"name": "synthetic pass rate", "definition": "fixture tasks passed divided by tasks", "unit": "percent", "higher_is_better": True, "scale": {"minimum": 0, "maximum": 100}},
        "value_type": "integer",
        "value": value,
        "conditions": {
            "benchmark_version": "fixture-v1",
            "harness_revision": "fixture-harness-v1",
            "subset": "fixture",
            "shot_count": 0,
            "prompt_template": "fixed",
            "tool_budget": 0,
            "runtime": "fixed",
            "hardware": "fixture-host",
            "model_revision": "fixture-base-rev" if baseline else "fixture-candidate-rev",
            "quantization": "none"
        },
        "source": {"publisher": "Synthetic evaluator", "url": "https://example.invalid/evaluation", "relationship_to_subject": "unknown", "reproducibility": "unknown"},
        "status": "recorded",
        "limitations": ["Synthetic shape fixture only; not a real evaluation."],
        "recorded_at": T0,
    }


def evaluation_cases() -> list[dict]:
    s = "evaluation.schema.json"
    cases = [case(s, "valid_raw_numeric_evidence", True, evaluation())]
    qual = evaluation(); qual["value_type"] = "text"; qual["value"] = "insufficient evidence"; qual["source_class"] = "community_feedback"; cases.append(case(s, "valid_raw_qualitative_evidence", True, qual))
    dec = evaluation(); dec["value_type"] = "decimal"; dec["value"] = "9007199254740993.000000000000000001"; cases.append(case(s, "valid_exact_decimal_string", True, dec))
    sampled = evaluation(); sampled["conditions"]["sampling"] = {"temperature": 0.2, "top_p": 0.9, "seed": 42, "stop": ["<END>"]}; cases.append(case(s, "valid_sampling_parameter_object", True, sampled))
    q = evaluation(R2, 48); q["conditions"]["quantization"] = "synthetic Q4"; cases.append(case(s, "valid_quantized_subject_own_id", True, q))

    def bad(name: str, fn) -> None:
        item = evaluation(); fn(item); cases.append(case(s, name, False, item))

    bad("invalid_legacy_tested_variant_alias", lambda x: x.__setitem__("tested_variant_resource_id", R2))
    bad("invalid_missing_subject", lambda x: x.pop("subject_resource_id"))
    bad("invalid_boolean_value", lambda x: x.__setitem__("value", True))
    bad("invalid_float_value", lambda x: x.__setitem__("value", 1.5))
    bad("invalid_integer_type_with_decimal_string", lambda x: x.__setitem__("value", "1.5"))
    bad("invalid_nonfinite_decimal_string", lambda x: (x.__setitem__("value_type", "decimal"), x.__setitem__("value", "NaN")))
    bad("invalid_missing_observation_id", lambda x: x.pop("observation_id"))
    bad("invalid_null_value", lambda x: x.__setitem__("value", None))
    bad("invalid_missing_recorded_at", lambda x: x.pop("recorded_at"))
    bad("invalid_dimension", lambda x: x.__setitem__("dimension", "general_vibes"))
    bad("invalid_sampling_array_not_parameter_object", lambda x: x["conditions"].__setitem__("sampling", [{"temperature": 0.2}]))
    bad("invalid_sampling_scalar_not_parameter_object", lambda x: x["conditions"].__setitem__("sampling", "temperature=0.2"))
    return cases


def comparison(outcome: str) -> dict:
    return {
        "schema_version": "0.4.0-draft",
        "comparison_id": uid("cmp", 801),
        "baseline_resource_id": R1,
        "candidate_resource_id": R2,
        "dimension": "coding",
        "metric_name": "synthetic pass rate",
        "condition_policy_id": "pai.strict-nuisance-v1",
        "comparison_strength": "strict",
        "declared_differences": [],
        "aggregation": {
            "method": "all_consistent",
            "baseline_sample_count": 1 if outcome != "unknown" else 0,
            "candidate_sample_count": 1 if outcome != "unknown" else 0,
            "duplicate_observations_excluded": 0
        },
        "outcome": outcome,
        "reason_codes": ["missing_baseline_evidence", "missing_candidate_evidence"] if outcome == "unknown" else [],
        "compared_at": T1,
        "evidence_refs": [] if outcome == "unknown" else [E1, E2],
        "rationale": "Synthetic comparison fixture only.",
    }


def comparison_cases() -> list[dict]:
    s = "evaluation-comparison.schema.json"
    cases = [case(s, f"valid_{outcome}", True, comparison(outcome)) for outcome in ["improved", "regressed", "unchanged", "unknown"]]
    structured = comparison("unknown")
    structured.update({
        "comparison_strength": "declared_differences",
        "declared_differences": [{
            "field": "sampling", "baseline_value": {"temperature": 0.1},
            "candidate_value": [0.1, 0.2], "expected_effect": "unknown", "rationale": "Synthetic structured difference."
        }],
        "reason_codes": ["condition_type_not_allowed"], "evidence_refs": [E1, E2],
    })
    structured["aggregation"]["baseline_sample_count"] = 1
    structured["aggregation"]["candidate_sample_count"] = 1
    cases.append(case(s, "valid_structured_declared_difference", True, structured))
    bad = comparison("improved"); bad["evidence_refs"] = [E1]; cases.append(case(s, "invalid_improved_single_resource_evidence", False, bad))
    bad = comparison("unchanged"); bad["evidence_refs"] = []; cases.append(case(s, "invalid_unchanged_without_evidence", False, bad))
    bad = comparison("regressed"); bad["evidence_refs"] = ["https://example.invalid/not-evaluation"] * 2; cases.append(case(s, "invalid_evidence_must_be_evaluation_ids", False, bad))
    bad = comparison("unknown"); bad["outcome"] = "not_worse"; cases.append(case(s, "invalid_slang_outcome", False, bad))
    bad = comparison("unknown"); bad["reason_codes"] = []; cases.append(case(s, "invalid_unknown_without_reason", False, bad))
    bad = comparison("improved"); bad["comparison_strength"] = "declared_differences"; cases.append(case(s, "invalid_declared_strength_without_differences", False, bad))
    bad = comparison("improved"); bad["comparison_strength"] = "declared_differences"; bad["declared_differences"] = [{"field": "hardware", "baseline_value": "a", "candidate_value": "b", "expected_effect": "unknown", "rationale": "fixture"}]; bad["reason_codes"] = ["condition_mismatch"]; cases.append(case(s, "invalid_conclusive_with_unknown_reason", False, bad))
    bad = comparison("improved"); bad["aggregation"]["duplicate_observations_excluded"] = -1; cases.append(case(s, "invalid_negative_duplicate_count", False, bad))
    return cases


def exit_plan() -> dict:
    return {
        "retention_exit_plan_id": uid("exit", 901),
        "prepared_by": "fixture-researcher",
        "prepared_at": "2026-12-31T00:00:00Z",
        "upgrade_class": "tradeoff",
        "why_end_retention": "Synthetic shape fixture only; no resource is proposed.",
        "replacement_refs": [R2],
        "capability_differences": [{"dimension": "coding", "old_version": "fixture 50", "replacement": "fixture 60", "evidence_refs": [E1, E2]}],
        "old_unique_uses": [{"use": "fixture legacy use", "assessment": "absent_proven", "evidence_refs": [uid("proof", 951)]}],
        "decision_basis": "Shape fixture only.",
        "risk_of_loss": "No real loss; fixture bytes do not exist.",
        "planned_replica_actions": [
            {"replica_id": uid("rep", 201), "action": "leave_in_place"},
            {"replica_id": uid("rep", 202), "action": "remove"},
            {"replica_id": uid("rep", 203), "action": "remove"},
            {"replica_id": uid("rep", 204), "action": "investigate"},
        ],
        "blocking_conditions": [],
        "buffer_started_at": T0,
        "review_not_before": "2027-04-01T00:00:00Z",
        "end_retention_not_before": "2027-04-01T00:00:00Z",
    }


def lifecycle_event(action: str) -> dict:
    transitions = {
        "register_collection": ("not_in_retention", "retained"),
        "open_assessment": ("retained", "pending_assessment"),
        "close_assessment_retain": ("pending_assessment", "retained"),
        "enter_pre_deletion": ("pending_assessment", "pre_deletion"),
        "cancel_pre_deletion": ("pre_deletion", "retained"),
        "authorize_retention_end": ("pre_deletion", "pre_deletion"),
        "end_retention": ("pre_deletion", "retention_ended"),
        "reopen_retention": ("retention_ended", "retained"),
    }
    before, after = transitions[action]
    event = {
        "schema_version": "0.4.0-draft",
        "event_id": uid("evt", 1001),
        "resource_id": R1,
        "occurred_at": T1,
        "actor": {"type": "human", "identity": "fixture-owner", "role": "archivist"},
        "action": action,
        "from_state": before,
        "to_state": after,
        "reason": "Synthetic shape fixture only.",
    }
    approval = {"approved_by": "fixture-owner", "approved_at": T1, "decision": "approved", "note": "Synthetic approval."}
    plan = exit_plan()
    if action == "enter_pre_deletion":
        event.update({"approval": approval, "retention_exit_plan_id": plan["retention_exit_plan_id"], "retention_exit_plan": plan})
    elif action == "authorize_retention_end":
        event.update({"approval": approval, "retention_exit_plan_id": plan["retention_exit_plan_id"], "review_report_refs": [OP1]})
    elif action == "end_retention":
        event.update({
            "retention_exit_plan_id": plan["retention_exit_plan_id"],
            "authorization_event_id": uid("evt", 1002),
            "closure_report_id": OP2,
            "replica_outcomes": [
                {"replica_id": uid("rep", 201), "state": "active"},
                {"replica_id": uid("rep", 202), "state": "removed_verified", "evidence_refs": [uid("proof", 952)]},
                {"replica_id": uid("rep", 203), "state": "removal_unverified", "detail": "Synthetic cloud receipt only"},
                {"replica_id": uid("rep", 204), "state": "inaccessible", "detail": "Synthetic disconnected media"},
            ],
        })
    elif action == "reopen_retention":
        event.update({"approval": approval, "evidence_refs": [uid("proof", 1402)]})
    return event


def lifecycle_cases() -> list[dict]:
    s = "lifecycle-event.schema.json"
    cases = [case(s, f"valid_{action}", True, lifecycle_event(action)) for action in ["register_collection", "open_assessment", "close_assessment_retain", "enter_pre_deletion", "cancel_pre_deletion", "authorize_retention_end", "end_retention", "reopen_retention"]]

    def bad(name: str, fn) -> None:
        item = lifecycle_event("enter_pre_deletion"); fn(item); cases.append(case(s, name, False, item))

    bad("invalid_predelete_missing_plan", lambda x: x.pop("retention_exit_plan"))
    bad("invalid_predelete_missing_approval", lambda x: x.pop("approval"))
    bad("invalid_predelete_wrong_from_state", lambda x: x.__setitem__("from_state", "retained"))
    x = lifecycle_event("end_retention"); x["to_state"] = "deleted"; cases.append(case(s, "invalid_legacy_deleted_state", False, x))
    x = lifecycle_event("end_retention"); x.pop("replica_outcomes"); cases.append(case(s, "invalid_end_missing_replica_outcomes", False, x))
    x = lifecycle_event("end_retention"); x["replica_outcomes"][1].pop("evidence_refs"); cases.append(case(s, "invalid_removed_verified_outcome_no_evidence", False, x))
    x = lifecycle_event("end_retention"); x["replica_outcomes"][0]["state"] = "deleted"; cases.append(case(s, "invalid_unknown_replica_outcome", False, x))
    x = lifecycle_event("authorize_retention_end"); x.pop("approval"); cases.append(case(s, "invalid_authorization_without_approval", False, x))
    x = lifecycle_event("reopen_retention"); x["evidence_refs"] = []; cases.append(case(s, "invalid_reopen_without_evidence", False, x))
    x = lifecycle_event("reopen_retention"); x["evidence_refs"] = ["https://example.invalid/unexpected-copy"]; cases.append(case(s, "invalid_reopen_url_not_proof", False, x))
    x = lifecycle_event("enter_pre_deletion"); x["retention_exit_plan"]["old_unique_uses"][0]["evidence_refs"] = []; cases.append(case(s, "invalid_absent_proven_without_evidence", False, x))
    x = lifecycle_event("enter_pre_deletion"); x["retention_exit_plan"]["old_unique_uses"][0]["evidence_refs"] = [OP1]; cases.append(case(s, "invalid_unique_use_evidence_not_operational_proof", False, x))
    return cases


def storage_cases() -> list[dict]:
    s = "storage-location.schema.json"
    base = {
        "schema_version": "0.1.0-draft",
        "location_id": LOC1,
        "name": "Synthetic candidate only",
        "kind": "local_fixed",
        "lifecycle": "candidate",
        "access": {"mode": "unknown", "interfaces": []},
        "protection": {"encryption_at_rest": "unknown", "sharing": "unknown"},
        "instances": [],
        "created_at": T0,
        "updated_at": T0,
    }
    cases = [case(s, "valid_unknown_candidate", True, copy.deepcopy(base))]
    full = copy.deepcopy(base)
    full["lifecycle"] = "approved"
    full["access"] = {"mode": "automated", "interfaces": [{"name": "local_filesystem", "status": "verified"}], "credential_ref": "secret://fixture/store"}
    full["assigned_content_classes"] = ["weights", "metadata"]
    full["instances"] = [{"store_instance_id": STORE1, "format_version": "1", "state": "active", "created_at": T0, "root_hint": "X:\\SyntheticOnly", "filesystem": {"type": "NTFS", "case_sensitive": False}}]
    full["capacity_snapshots"] = [{"store_instance_id": STORE1, "observed_at": T0, "total_bytes": 100, "available_bytes": 50, "source": "synthetic fixture"}]
    cases.append(case(s, "valid_approved_with_instance", True, full))

    def bad(name: str, fn) -> None:
        item = copy.deepcopy(base); fn(item); cases.append(case(s, name, False, item))

    bad("invalid_plaintext_credential", lambda x: x["access"].update({"mode": "automated", "credential_ref": "plain-token"}))
    bad("invalid_store_instance_id", lambda x: x["instances"].append({"store_instance_id": "store-1", "format_version": "1", "state": "active"}))
    bad("invalid_missing_protection", lambda x: x.pop("protection"))
    bad("invalid_negative_capacity", lambda x: x.__setitem__("capacity_snapshots", [{"observed_at": T0, "total_bytes": -1, "available_bytes": 0, "source": "fixture"}]))
    bad("invalid_location_kind", lambda x: x.__setitem__("kind", "magic_cloud"))
    return cases


def operational_evidence_cases() -> list[dict]:
    s = "operational-evidence.schema.json"

    def evidence(kind: str, subject_type: str, subject_id: str, outcome: str, actor_type: str = "automation") -> dict:
        return {
            "schema_version": "0.4.0-draft",
            "evidence_id": uid("proof", 1201),
            "evidence_type": kind,
            "subject_type": subject_type,
            "subject_id": subject_id,
            "outcome": outcome,
            "observed_at": T0,
            "recorded_at": T0,
            "actor": {"type": actor_type, "identity": "fixture-owner" if actor_type == "human" else "fixture-checker"},
            "method": "Synthetic operational evidence fixture.",
            "summary": "No real storage action was performed.",
        }

    rep = uid("rep", 201)
    valid_specs = [
        ("integrity_check", "replica", rep, "passed", "automation"),
        ("restore_check", "replica", rep, "passed", "automation"),
        ("access_observation", "replica", rep, "inaccessible", "automation"),
        ("removal_authorization", "replica", rep, "approved", "human"),
        ("removal_confirmation", "replica", rep, "verified_absent", "automation"),
        ("removal_attempt", "replica", rep, "unverified", "automation"),
        ("removal_cancelled", "replica", rep, "cancelled", "human"),
        ("residual_presence", "replica", rep, "present", "automation"),
        ("unique_use_assessment", "resource", R1, "absent_proven", "human"),
    ]
    cases = [case(s, f"valid_{kind}", True, evidence(kind, st, sid, out, actor)) for kind, st, sid, out, actor in valid_specs]

    def invalid(name: str, fn) -> None:
        item = evidence("integrity_check", "replica", rep, "passed")
        fn(item)
        cases.append(case(s, name, False, item))

    invalid("invalid_unknown_type", lambda x: x.__setitem__("evidence_type", "vibes_check"))
    invalid("invalid_integrity_resource_subject", lambda x: x.__setitem__("subject_type", "resource"))
    invalid("invalid_integrity_outcome", lambda x: x.__setitem__("outcome", "verified_absent"))
    invalid("invalid_bad_proof_id", lambda x: x.__setitem__("evidence_id", "pai:op:not-a-proof"))
    invalid("invalid_missing_method", lambda x: x.pop("method"))
    bad = evidence("removal_authorization", "replica", rep, "approved", "automation")
    cases.append(case(s, "invalid_automation_removal_authorization", False, bad))
    bad = evidence("removal_confirmation", "replica", rep, "unverified")
    cases.append(case(s, "invalid_removal_confirmation_unverified", False, bad))
    bad = evidence("unique_use_assessment", "resource", R1, "absent_proven", "human")
    bad["outcome"] = "verified_absent"
    cases.append(case(s, "invalid_unique_use_outcome", False, bad))
    reopen = evidence("retention_reopen_justification", "resource", R1, "justified", "human")
    reopen["operation_ref"] = uid("evt", 1401)
    cases.append(case(s, "valid_reopen_justification_with_operation_ref", True, reopen))
    missing_ref = copy.deepcopy(reopen); missing_ref.pop("operation_ref")
    cases.append(case(s, "invalid_reopen_justification_missing_operation_ref", False, missing_ref))
    bad_ref = copy.deepcopy(reopen); bad_ref["operation_ref"] = "https://example.invalid/reopen"
    cases.append(case(s, "invalid_reopen_operation_ref_not_event_id", False, bad_ref))
    bad_outcome = copy.deepcopy(reopen); bad_outcome["outcome"] = "approved"
    cases.append(case(s, "invalid_reopen_justification_outcome", False, bad_outcome))
    bad_subject = copy.deepcopy(reopen); bad_subject["subject_type"] = "replica"; bad_subject["subject_id"] = rep
    cases.append(case(s, "invalid_reopen_justification_replica_subject", False, bad_subject))
    return cases


def replica_event_cases() -> list[dict]:
    s = "replica-event.schema.json"
    rep = uid("rep", 201)
    proof_id = uid("proof", 1301)

    def event(action: str, before: str, after: str, actor_type: str = "automation") -> dict:
        return {
            "schema_version": "0.3.0-draft",
            "event_id": uid("revt", 1301),
            "replica_id": rep,
            "resource_id": R1,
            "manifest_id": M1,
            "occurred_at": T0,
            "recorded_at": T0,
            "actor": {"type": actor_type, "identity": "fixture-owner" if actor_type == "human" else "fixture-checker"},
            "action": action,
            "from_state": before,
            "to_state": after,
            "reason": "Synthetic replica event fixture.",
            "evidence_refs": [proof_id],
        }

    cases = [
        case(s, "valid_activate_verified", True, event("activate_verified", "not_recorded", "active")),
        case(s, "valid_begin_removal_by_human", True, event("begin_removal", "active", "removal_pending", "human")),
        case(s, "valid_restore_as_active", True, event("restore_as_active", "damaged", "active")),
        case(s, "valid_reopen_reachable_residual", True, event("reopen_reachable_residual", "removal_unverified", "removal_pending")),
    ]
    bad = event("activate_verified", "not_recorded", "active"); bad["evidence_refs"] = []
    cases.append(case(s, "invalid_missing_evidence_refs", False, bad))
    bad = event("activate_verified", "not_recorded", "active"); bad["evidence_refs"] = [uid("op", 1302)]
    cases.append(case(s, "invalid_report_ref_instead_of_proof", False, bad))
    bad = event("set_state_directly", "active", "removed_verified")
    cases.append(case(s, "invalid_unknown_action", False, bad))
    bad = event("activate_verified", "active", "active")
    bad["from_state"] = "mystery"
    cases.append(case(s, "invalid_unknown_from_state", False, bad))
    return cases


def all_cases() -> list[dict]:
    return resource_cases() + manifest_cases() + replica_cases() + relation_cases() + evaluation_cases() + comparison_cases() + lifecycle_cases() + storage_cases() + operational_evidence_cases() + replica_event_cases()


if __name__ == "__main__":
    import json
    print(json.dumps(all_cases(), ensure_ascii=False))
