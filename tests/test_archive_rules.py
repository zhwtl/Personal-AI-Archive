"""Business-rule tests independent of JSON Schema shape validation."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import archive_rules as rules  # noqa: E402
import schema_cases as fx  # noqa: E402


class ManifestRulesTests(unittest.TestCase):
    def test_rfc8785_key_order_and_string_escapes(self):
        value = {"z": "line\n\t\"quoted\"\\", "a": [True, False, None, 7]}
        self.assertEqual(rules.jcs_canonicalize(value), '{"a":[true,false,null,7],"z":"line\\n\\t\\"quoted\\"\\\\"}')
        # UTF-16 code-unit order puts U+10000 (D800 DC00) before U+E000.
        self.assertEqual(rules.jcs_canonicalize({"\ue000": 1, "\U00010000": 2}), '{"\U00010000":2,"\ue000":1}')
        self.assertEqual(rules.jcs_canonicalize({"control": "\u0001\b\f\r"}), '{"control":"\\u0001\\b\\f\\r"}')
        with self.assertRaises(rules.ArchiveRuleError):
            rules.jcs_canonicalize({"float": 1.5})

    def test_manifest_digest_roundtrip_and_self_exclusion(self):
        sealed = fx.manifest_document(["config.json", "weights.safetensors"], [2, 4])
        self.assertEqual(rules.validate_manifest(sealed), [])
        unsigned = rules.manifest_digest_input(sealed)
        self.assertNotIn("canonical_digest", unsigned)
        expected = hashlib.sha256(rules.jcs_canonicalize(unsigned).encode("utf-8")).hexdigest()
        self.assertEqual(sealed["canonical_digest"]["value"], expected)
        # Changing only the excluded digest field changes validation, not the input.
        changed_digest = copy.deepcopy(sealed)
        changed_digest["canonical_digest"]["value"] = "0" * 64
        self.assertEqual(rules.manifest_digest_input(changed_digest), unsigned)
        self.assertTrue(any("canonical digest mismatch" in error for error in rules.validate_manifest(changed_digest)))
        tampered = copy.deepcopy(sealed)
        tampered["bundle_label"] = "tampered after sealing"
        self.assertTrue(any("canonical digest mismatch" in error for error in rules.validate_manifest(tampered)))

    def test_manifest_path_order_duplicates_case_and_unicode_rules(self):
        self.assertEqual(rules.validate_manifest_path("词表/tokenizer.json"), [])
        for bad in ["../escape", "a/../b", "a//b", "a\\b", "C:/drive", "a/.", "trailing./x", "CON.txt", "A\x00B"]:
            with self.subTest(path=bad):
                self.assertTrue(rules.validate_manifest_path(bad))
        decomposed = "cafe\u0301.txt"
        self.assertTrue(any("NFC" in error for error in rules.validate_manifest_path(decomposed)))
        with self.assertRaises(rules.ArchiveRuleError):
            rules.seal_manifest({
                **rules.manifest_digest_input(fx.manifest_document(["a.txt"])),
                "files": [
                    {"entry_type": "regular_file", "path": "b.txt", "size_bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()},
                    {"entry_type": "regular_file", "path": "a.txt", "size_bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()},
                ],
            })
        with self.assertRaises(rules.ArchiveRuleError):
            rules.seal_manifest({
                **rules.manifest_digest_input(fx.manifest_document(["a.txt"])),
                "files": [
                    {"entry_type": "regular_file", "path": "a.txt", "size_bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()},
                    {"entry_type": "regular_file", "path": "a.txt", "size_bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()},
                ],
            })
        mixed_case = fx.manifest_document(["A.txt", "a.txt"])
        self.assertEqual(rules.validate_manifest(mixed_case), [])
        self.assertEqual(rules.ntfs_alias_collisions(["A.txt", "a.txt", "b.txt"]), [["A.txt", "a.txt"]])

    def test_actual_file_sha256_and_payload_tree(self):
        payload = {"config.json": b"{}", "weights.bin": bytes(range(32))}
        unsigned = rules.manifest_digest_input(fx.manifest_document(["config.json", "weights.bin"], [2, 32]))
        unsigned["files"] = [
            {"entry_type": "regular_file", "path": path, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for path, data in payload.items()
        ]
        sealed = rules.seal_manifest(unsigned)
        with tempfile.TemporaryDirectory(prefix="pai-rules-") as directory:
            root = Path(directory)
            for name, data in payload.items():
                (root / name).write_bytes(data)
            self.assertEqual(rules.verify_payload_tree(root, sealed), [])
            (root / "weights.bin").write_bytes(b"X" + bytes(range(1, 32)))
            errors = rules.verify_payload_tree(root, sealed)
            self.assertTrue(any("SHA-256 mismatch" in error for error in errors))
            (root / "unexpected.tmp").write_bytes(b"extra")
            errors = rules.verify_payload_tree(root, sealed)
            self.assertTrue(any("unexpected file" in error for error in errors))
            (root / "config.json").unlink()
            self.assertTrue(any("missing file" in error for error in rules.verify_payload_tree(root, sealed)))


class ReplicaRulesTests(unittest.TestCase):
    def test_one_manifest_multiple_replicas_and_resource_multiple_manifests(self):
        resources = {fx.R1: {"resource_id": fx.R1}}
        manifest_one = {"manifest_id": fx.M1, "resource_id": fx.R1}
        second_manifest_id = fx.uid("man", 102)
        manifest_two = {"manifest_id": second_manifest_id, "resource_id": fx.R1}
        manifests = {fx.M1: manifest_one, second_manifest_id: manifest_two}
        first = fx.replica("active")
        second = fx.replica("damaged"); second["replica_id"] = "pai:rep:0193f0a0-0000-7000-8000-000000000202"
        third = fx.replica("active"); third["manifest_id"] = second_manifest_id
        third["replica_id"] = "pai:rep:0193f0a0-0000-7000-8000-000000000203"
        self.assertEqual(rules.validate_replica_link(first, resources, manifests), [])
        self.assertEqual(rules.validate_replica_link(second, resources, manifests), [])
        self.assertEqual(rules.validate_replica_link(third, resources, manifests), [])
        wrong = copy.deepcopy(first); wrong["resource_id"] = "pai:r:0193f0a0-0000-7000-8000-000000000999"
        self.assertTrue(rules.validate_replica_link(wrong, resources, manifests))

    def test_retention_and_replica_states_are_independent(self):
        resources = {fx.R1: {"resource_id": fx.R1}}
        manifests = {fx.M1: {"manifest_id": fx.M1, "resource_id": fx.R1}}
        active = fx.replica("active")
        removed = fx.replica("removed_verified")
        # The same physical state is valid regardless of resource retention state.
        for retention in ["retained", "pre_deletion", "retention_ended"]:
            with self.subTest(retention=retention, replica=active["state"]):
                self.assertEqual(rules.validate_replica_link(active, resources, manifests), [])
        self.assertEqual(rules.validate_replica_link(removed, resources, manifests), [])


def _event(tail: int, action: str, before: str, after: str, when: str, *, actor_type: str = "human", actor: str = "owner") -> dict:
    return {
        "event_id": fx.uid("evt", tail), "resource_id": fx.R1, "occurred_at": when,
        "actor": {"type": actor_type, "identity": actor}, "action": action,
        "from_state": before, "to_state": after, "reason": "Synthetic business-rule fixture.",
    }


def _approval(when: str, by: str = "owner") -> dict:
    return {"approved_by": by, "approved_at": when, "decision": "approved", "note": "Synthetic approval."}


def _policy() -> dict:
    return {"buffer_days": 90, "authorization_valid_days": 7, "approvers": {"owner"}}


def _proof(tail: int, kind: str, subject: str, outcome: str, when: str, *, human: bool = False) -> dict:
    return {
        "schema_version": "0.4.0-draft", "evidence_id": fx.uid("proof", tail),
        "evidence_type": kind, "subject_type": "resource" if subject == fx.R1 else "replica",
        "subject_id": subject, "outcome": outcome, "observed_at": when, "recorded_at": when,
        "actor": {"type": "human" if human else "automation", "identity": "owner" if human else "checker"},
        "method": "Synthetic business-rule observation.",
    }


def _revt(tail: int, replica_id: str, action: str, before: str, after: str, when: str, refs: list[str], *, human: bool = False) -> dict:
    return {
        "schema_version": "0.3.0-draft", "event_id": fx.uid("revt", tail),
        "replica_id": replica_id, "resource_id": fx.R1, "manifest_id": fx.M1,
        "occurred_at": when, "recorded_at": when,
        "actor": {"type": "human" if human else "automation", "identity": "owner" if human else "checker"},
        "action": action, "from_state": before, "to_state": after,
        "reason": "Synthetic replica history.", "evidence_refs": refs,
    }


def _physical_fixture():
    proofs = [_proof(951, "unique_use_assessment", fx.R1, "absent_proven", "2026-12-31T23:00:00Z", human=True)]
    reopen_proof = _proof(1598, "retention_reopen_justification", fx.R1, "justified", "2027-04-02T12:00:00Z", human=True)
    reopen_proof["operation_ref"] = fx.uid("evt", 6)
    proofs.append(reopen_proof)
    replicas: list[dict] = []
    events: list[dict] = []
    active_when = "2026-12-30T02:00:00Z"
    active_obs = "2026-12-30T01:00:00Z"
    for offset, replica_id in enumerate(fx.uid("rep", n) for n in (201, 202, 203, 204)):
        activation = _proof(1011 + offset * 10, "integrity_check", replica_id, "passed", active_obs)
        event = _revt(1101 + offset * 10, replica_id, "activate_verified", "not_recorded", "active", active_when, [activation["evidence_id"]])
        proofs.append(activation); events.append(event)
        replicas.append({"schema_version": "0.3.0-draft", "replica_id": replica_id, "resource_id": fx.R1, "manifest_id": fx.M1, "location_id": fx.LOC1, "store_instance_id": fx.STORE1, "state": "active", "state_event_id": event["event_id"], "storage_locator_hint": "E:\\SyntheticOnly\\fixture", "created_at": "2026-12-30T00:30:00Z", "state_changed_at": active_when})
    # Replica 202: authorized then verified removed.
    auth2 = _proof(1022, "removal_authorization", replicas[1]["replica_id"], "approved", "2027-04-01T01:00:00Z", human=True)
    begin2 = _revt(1112, replicas[1]["replica_id"], "begin_removal", "active", "removal_pending", "2027-04-01T02:00:00Z", [auth2["evidence_id"]], human=True)
    confirm2 = _proof(1023, "removal_confirmation", replicas[1]["replica_id"], "verified_absent", "2027-04-01T03:00:00Z")
    done2 = _revt(1113, replicas[1]["replica_id"], "confirm_removal", "removal_pending", "removed_verified", "2027-04-01T04:00:00Z", [confirm2["evidence_id"]])
    proofs += [auth2, confirm2]; events += [begin2, done2]
    replicas[1].update({"state": "removed_verified", "state_event_id": done2["event_id"], "state_changed_at": done2["occurred_at"], "removed_at": done2["occurred_at"]})
    # Replica 203: authorized attempt, outcome remains unverified.
    auth3 = _proof(1032, "removal_authorization", replicas[2]["replica_id"], "approved", "2027-04-01T01:00:00Z", human=True)
    begin3 = _revt(1122, replicas[2]["replica_id"], "begin_removal", "active", "removal_pending", "2027-04-01T02:00:00Z", [auth3["evidence_id"]], human=True)
    attempt3 = _proof(1033, "removal_attempt", replicas[2]["replica_id"], "unverified", "2027-04-01T03:00:00Z")
    done3 = _revt(1123, replicas[2]["replica_id"], "mark_removal_unverified", "removal_pending", "removal_unverified", "2027-04-01T04:00:00Z", [attempt3["evidence_id"]])
    proofs += [auth3, attempt3]; events += [begin3, done3]
    replicas[2].update({"state": "removal_unverified", "state_event_id": done3["event_id"], "state_changed_at": done3["occurred_at"]})
    # Replica 204: active then inaccessible.
    inaccessible = _proof(1042, "access_observation", replicas[3]["replica_id"], "inaccessible", "2026-12-31T01:00:00Z")
    lost = _revt(1142, replicas[3]["replica_id"], "lose_access", "active", "inaccessible", "2026-12-31T02:00:00Z", [inaccessible["evidence_id"]])
    proofs.append(inaccessible); events.append(lost)
    replicas[3].update({"state": "inaccessible", "state_event_id": lost["event_id"], "state_changed_at": lost["occurred_at"]})
    return replicas, proofs, events


def _validate_events(events: list[dict]) -> list[str]:
    replicas, proofs, replica_events = _physical_fixture()
    return rules.validate_lifecycle(events, _policy(), replicas, evidence_records=proofs, replica_events=replica_events)


def _valid_events(*, include_authorization: bool = True, include_end: bool = True) -> list[dict]:
    events = [
        _event(1, "register_collection", "not_in_retention", "retained", "2026-12-30T00:00:00Z"),
        _event(2, "open_assessment", "retained", "pending_assessment", "2026-12-31T12:00:00Z", actor_type="automation", actor="watcher"),
    ]
    plan = fx.exit_plan()
    enter = _event(3, "enter_pre_deletion", "pending_assessment", "pre_deletion", fx.T0)
    enter.update({"approval": _approval(fx.T0), "retention_exit_plan_id": plan["retention_exit_plan_id"], "retention_exit_plan": plan})
    events.append(enter)
    if include_authorization:
        auth = _event(4, "authorize_retention_end", "pre_deletion", "pre_deletion", "2027-04-01T00:00:00Z")
        auth.update({"approval": _approval("2027-04-01T00:00:00Z"), "retention_exit_plan_id": plan["retention_exit_plan_id"], "review_report_refs": [fx.OP1]})
        events.append(auth)
    if include_end:
        end = _event(5, "end_retention", "pre_deletion", "retention_ended", "2027-04-02T00:00:00Z")
        end.update({
            "retention_exit_plan_id": plan["retention_exit_plan_id"], "authorization_event_id": fx.uid("evt", 4), "closure_report_id": fx.OP2,
            "replica_outcomes": [
                {"replica_id": fx.uid("rep", 201), "state": "active"},
                {"replica_id": fx.uid("rep", 202), "state": "removed_verified", "evidence_refs": [fx.uid("proof", 1023)]},
                {"replica_id": fx.uid("rep", 203), "state": "removal_unverified", "evidence_refs": [fx.uid("proof", 1033)], "detail": "Manual cloud has no verifiable receipt"},
                {"replica_id": fx.uid("rep", 204), "state": "inaccessible", "evidence_refs": [fx.uid("proof", 1042)], "detail": "Offline media is disconnected"},
            ],
        })
        events.append(end)
    return events


class LifecycleRulesTests(unittest.TestCase):
    def test_valid_two_stage_transition_and_independent_closure_outcomes(self):
        events = _valid_events()
        self.assertEqual(_validate_events(events), [])
        self.assertEqual(rules.project_retention(events), "retention_ended")
        # Formal retention ended while one physical replica is still active.
        self.assertEqual(events[-1]["replica_outcomes"][0]["state"], "active")

    def test_approval_must_be_human_authorized_and_two_stage(self):
        events = _valid_events(include_authorization=False, include_end=False)
        events[2]["actor"]["type"] = "automation"
        self.assertTrue(any("human actor" in error for error in _validate_events(events)))
        events = _valid_events(include_authorization=False, include_end=False)
        events[2]["approval"]["approved_by"] = "intruder"
        self.assertTrue(any("not authorized" in error for error in _validate_events(events)))
        no_auth = _valid_events(include_authorization=False, include_end=True)
        self.assertTrue(any("prior same-plan" in error for error in _validate_events(no_auth)))
        auto_end = _valid_events()
        auto_end[-1]["actor"]["type"] = "automation"
        self.assertTrue(any("explicit human event" in error for error in _validate_events(auto_end)))

    def test_uncertain_upgrade_unknown_unique_use_and_blockers_stop_predelete(self):
        for field, value in [("upgrade_class", "uncertain")]:
            events = _valid_events(include_authorization=False, include_end=False)
            events[2]["retention_exit_plan"][field] = value
            self.assertTrue(_validate_events(events))
        events = _valid_events(include_authorization=False, include_end=False)
        events[2]["retention_exit_plan"]["old_unique_uses"][0]["assessment"] = "unknown"
        self.assertTrue(any("only absent_proven" in error for error in _validate_events(events)))
        events = _valid_events(include_authorization=False, include_end=False)
        events[2]["retention_exit_plan"]["blocking_conditions"] = ["reproduction still depends on this release"]
        self.assertTrue(any("blocking conditions" in error for error in _validate_events(events)))

    def test_buffer_cannot_be_shortened_or_bypassed_by_clock(self):
        events = _valid_events(include_authorization=False, include_end=False)
        events[2]["retention_exit_plan"]["review_not_before"] = "2027-03-31T23:59:59Z"
        events[2]["retention_exit_plan"]["end_retention_not_before"] = "2027-03-31T23:59:59Z"
        self.assertTrue(any("buffer duration" in error for error in _validate_events(events)))
        entered = _valid_events(include_authorization=False, include_end=False)
        # Projection has no clock input; even far past the deadline it stays pre-deletion.
        self.assertEqual(rules.project_retention(entered), "pre_deletion")
        early_auth = copy.deepcopy(entered)
        early = _event(4, "authorize_retention_end", "pre_deletion", "pre_deletion", "2027-03-31T23:59:59Z")
        early.update({"approval": _approval("2027-03-31T23:59:59Z"), "retention_exit_plan_id": fx.exit_plan()["retention_exit_plan_id"], "review_report_refs": [fx.OP1]})
        early_auth.append(early)
        self.assertTrue(any("has not elapsed" in error for error in _validate_events(early_auth)))

    def test_expired_final_authorization_and_closure_accounting(self):
        late = _valid_events(include_end=False)
        end = copy.deepcopy(_valid_events()[-1]); end["occurred_at"] = "2027-04-09T00:00:01Z"
        late.append(end)
        self.assertTrue(any("expired" in error for error in _validate_events(late)))
        missing_replica = _valid_events()
        missing_replica[-1]["replica_outcomes"].pop()
        self.assertTrue(any("closure snapshot must account for every managed replica" in error for error in _validate_events(missing_replica)))
        no_evidence = _valid_events()
        no_evidence[-1]["replica_outcomes"][1].pop("evidence_refs")
        self.assertTrue(any("lacks evidence" in error for error in _validate_events(no_evidence)))

    def test_cancel_and_reopen_are_explicit_transitions(self):
        events = _valid_events(include_authorization=False, include_end=False)
        events.append(_event(6, "cancel_pre_deletion", "pre_deletion", "retained", "2027-02-01T00:00:00Z"))
        self.assertEqual(_validate_events(events), [])
        self.assertEqual(rules.project_retention(events), "retained")
        ended = _valid_events()
        reopen = _event(6, "reopen_retention", "retention_ended", "retained", "2027-04-03T00:00:00Z")
        reopen.update({"approval": _approval("2027-04-03T00:00:00Z"), "evidence_refs": [fx.uid("proof", 1598)]})
        ended.append(reopen)
        self.assertEqual(_validate_events(ended), [])


class RelationAndEvaluationRulesTests(unittest.TestCase):
    def _evidence(self):
        baseline = fx.evaluation(fx.R1, 50, baseline=True)
        candidate = fx.evaluation(fx.R2, 60, baseline=False)
        return {"baseline": baseline, "candidate": candidate, "map": {fx.E1: baseline, fx.E2: candidate}}

    def test_partial_substitution_requires_both_scopes_and_exact_subjects(self):
        ev = self._evidence()
        relation = fx.substitution("partial")
        self.assertEqual(rules.validate_substitution(relation, ev["map"]), [])
        no_uncovered = copy.deepcopy(relation); no_uncovered["uncovered_uses"] = []
        self.assertTrue(rules.validate_substitution(no_uncovered, ev["map"]))
        same_subject = copy.deepcopy(relation); same_subject["evidence_refs"] = [fx.E2, fx.E2]
        self.assertTrue(any("both exact" in error for error in rules.validate_substitution(same_subject, ev["map"])))
        missing = copy.deepcopy(relation); missing["evidence_refs"] = [fx.E1, "pai:e:0193f0a0-0000-7000-8000-000000000999"]
        self.assertTrue(any("missing" in error for error in rules.validate_substitution(missing, ev["map"])))

    def test_provenance_and_unknown_substitution_do_not_imply_replacement(self):
        provenance = fx.provenance("same_family")
        self.assertEqual(provenance["relation_class"], "provenance")
        self.assertNotIn("assessment", provenance)
        self.assertTrue(rules.validate_substitution(provenance, {}))
        unknown = fx.substitution("unknown")
        self.assertEqual(unknown["evidence_refs"], [])
        self.assertEqual(rules.validate_substitution(unknown, {}), [])
        self.assertNotEqual(unknown["assessment"], "none")

    def test_raw_evidence_is_immutable_and_direction_is_honored(self):
        ev = self._evidence(); before = copy.deepcopy(ev)
        kwargs = {"baseline_resource_id": fx.R1, "candidate_resource_id": fx.R2}
        self.assertEqual(rules.derive_comparison_outcome(ev["baseline"], ev["candidate"], **kwargs), "improved")
        worse = copy.deepcopy(ev["candidate"]); worse["value"] = 40
        self.assertEqual(rules.derive_comparison_outcome(ev["baseline"], worse, **kwargs), "regressed")
        self.assertEqual(ev, before)
        lower_better = copy.deepcopy(ev["baseline"]); lower_better["metric"]["higher_is_better"] = False
        lower_candidate = copy.deepcopy(worse); lower_candidate["metric"]["higher_is_better"] = False
        self.assertEqual(rules.derive_comparison_outcome(lower_better, lower_candidate, **kwargs), "improved")
        same = copy.deepcopy(ev["candidate"]); same["value"] = 50
        self.assertEqual(rules.derive_comparison_outcome(ev["baseline"], same, **kwargs), "unchanged")

    def test_no_test_or_incomparable_evidence_is_unknown_never_unchanged(self):
        ev = self._evidence(); kwargs = {"baseline_resource_id": fx.R1, "candidate_resource_id": fx.R2}
        self.assertEqual(rules.derive_comparison_outcome(ev["baseline"], None, **kwargs), "unknown")
        self.assertEqual(rules.derive_comparison_outcome(None, None, **kwargs), "unknown")
        different = copy.deepcopy(ev["candidate"]); different["conditions"]["prompt_template"] = "different"
        self.assertEqual(rules.derive_comparison_outcome(ev["baseline"], different, **kwargs), "unknown")
        no_protocol = copy.deepcopy(ev["baseline"]); no_protocol["conditions"].pop("benchmark_version")
        candidate_copy = copy.deepcopy(ev["candidate"]); candidate_copy["conditions"].pop("benchmark_version")
        self.assertEqual(rules.derive_comparison_outcome(no_protocol, candidate_copy, **kwargs), "unknown")
        retracted = copy.deepcopy(ev["candidate"]); retracted["status"] = "retracted"
        self.assertEqual(rules.derive_comparison_outcome(ev["baseline"], retracted, **kwargs), "unknown")
        self.assertNotIn("unchanged", {rules.derive_comparison_outcome(ev["baseline"], None, **kwargs), rules.derive_comparison_outcome(no_protocol, candidate_copy, **kwargs)})

    def test_recorded_comparison_must_match_raw_evidence_and_subjects(self):
        ev = self._evidence()
        good = fx.comparison("improved")
        self.assertEqual(rules.validate_comparison(good, ev["map"]), [])
        wrong = copy.deepcopy(good); wrong["outcome"] = "regressed"
        self.assertTrue(any("differs from derived" in error for error in rules.validate_comparison(wrong, ev["map"])))
        unknown = fx.comparison("unknown")
        self.assertEqual(rules.validate_comparison(unknown, ev["map"]), [])
        wrong_subject = copy.deepcopy(good); wrong_subject["candidate_resource_id"] = fx.R1
        self.assertTrue(rules.validate_comparison(wrong_subject, ev["map"]))

    def test_evaluation_points_to_actual_base_or_quantized_resource(self):
        base = fx.base_resource("model", "model_profile"); base["model_profile"] = {"quantization": {"mode": "original"}}
        quant = fx.base_resource("model", "model_profile"); quant["resource_id"] = fx.R2
        quant["model_profile"] = {"quantization": {"mode": "quantized", "source_resource_id": fx.R1}}
        resources = {fx.R1: base, fx.R2: quant}
        self.assertEqual(rules.validate_evaluation_subject(fx.evaluation(fx.R1, 50), resources), [])
        quant_eval = fx.evaluation(fx.R2, 48); quant_eval["conditions"]["quantization"] = "Q4_K_M"
        self.assertEqual(rules.validate_evaluation_subject(quant_eval, resources), [])
        misattached = fx.evaluation(fx.R1, 48); misattached["conditions"]["quantization"] = "Q4_K_M"
        self.assertTrue(any("cannot be recorded against" in error for error in rules.validate_evaluation_subject(misattached, resources)))
        missing = fx.evaluation("pai:r:0193f0a0-0000-7000-8000-000000000999", 48)
        self.assertTrue(rules.validate_evaluation_subject(missing, resources))


if __name__ == "__main__":
    unittest.main(verbosity=2)
