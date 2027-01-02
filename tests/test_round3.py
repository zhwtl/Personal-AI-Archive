"""Round 3 counterexample tests, added before changing implementation."""

from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import archive_rules as rules  # noqa: E402
import schema_cases as fx  # noqa: E402
import test_round2 as r2  # noqa: E402


def _reopen_event(events, refs, *, approval_at="2027-04-03T00:30:00Z", occurred="2027-04-03T01:00:00Z"):
    result = copy.deepcopy(events)
    result.append({
        "event_id": fx.uid("evt", 6), "resource_id": r2.R_BASE,
        "occurred_at": occurred, "actor": {"type": "human", "identity": "owner"},
        "action": "reopen_retention", "from_state": "retention_ended", "to_state": "retained",
        "reason": "Synthetic round-three reopen fixture.",
        "approval": {"approved_by": "owner", "approved_at": approval_at, "decision": "approved", "note": "Synthetic approval."},
        "evidence_refs": refs,
    })
    return result


def _reopen_proof(*, tail=1501, kind="retention_reopen_justification", outcome="justified", subject=r2.R_BASE,
                  observed="2027-04-02T12:00:00Z", recorded="2027-04-02T12:00:00Z",
                  operation_ref=None):
    item = {
        "schema_version": "0.4.0-draft", "evidence_id": fx.uid("proof", tail),
        "evidence_type": kind, "subject_type": "resource", "subject_id": subject,
        "outcome": outcome, "observed_at": observed, "recorded_at": recorded,
        "actor": {"type": "human", "identity": "owner"}, "method": "Synthetic review of reopen justification.",
    }
    if operation_ref is not None:
        item["operation_ref"] = operation_ref
    return item


class ReopenEvidenceTests(unittest.TestCase):
    def _valid(self):
        events, policy, replicas, proofs, replica_events, _ = r2.lifecycle_evidence_close()
        reopen_id = fx.uid("evt", 6)
        proof = _reopen_proof(operation_ref=reopen_id)
        result = _reopen_event(events, [proof["evidence_id"]])
        self.assertEqual(result[-1]["event_id"], reopen_id)
        return result, policy, replicas, proofs + [proof], replica_events

    def validate(self, events, policy, replicas, proofs, replica_events):
        return rules.validate_lifecycle(events, policy, replicas, evidence_records=proofs, replica_events=replica_events)

    def test_valid_bound_reopen_evidence_and_human_approval(self):
        events, policy, replicas, proofs, revents = self._valid()
        self.assertEqual(self.validate(events, policy, replicas, proofs, revents), [])

    def test_missing_evidence_id_is_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        events[-1]["evidence_refs"] = [fx.uid("proof", 1599)]
        self.assertTrue(any("missing evidence" in e for e in self.validate(events, policy, replicas, proofs, revents)))

    def test_wrong_evidence_type_is_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        wrong = _reopen_proof(tail=1502, kind="integrity_check", outcome="passed", operation_ref=events[-1]["event_id"])
        # integrity_check cannot belong to a resource; make it internally valid but wrong for reopen.
        wrong["subject_type"] = "replica"; wrong["subject_id"] = r2.REP
        events[-1]["evidence_refs"] = [wrong["evidence_id"]]
        proofs = proofs + [wrong]
        self.assertTrue(any("retention_reopen_justification" in e or "evidence type" in e for e in self.validate(events, policy, replicas, proofs, revents)))

    def test_other_resource_evidence_is_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        wrong = _reopen_proof(tail=1503, subject=r2.R_CAND, operation_ref=events[-1]["event_id"])
        events[-1]["evidence_refs"] = [wrong["evidence_id"]]
        proofs = proofs + [wrong]
        self.assertTrue(any("does not belong to current resource" in e for e in self.validate(events, policy, replicas, proofs, revents)))

    def test_observation_time_after_reopen_is_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        wrong = _reopen_proof(tail=1504, observed="2027-04-03T01:00:01Z", recorded="2027-04-03T01:00:01Z", operation_ref=events[-1]["event_id"])
        events[-1]["evidence_refs"] = [wrong["evidence_id"]]
        proofs = proofs + [wrong]
        self.assertTrue(any("observed_at" in e or "postdate" in e or "after" in e for e in self.validate(events, policy, replicas, proofs, revents)))

    def test_record_time_after_reopen_is_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        wrong = _reopen_proof(tail=1505, observed="2027-04-02T12:00:00Z", recorded="2027-04-03T01:00:01Z", operation_ref=events[-1]["event_id"])
        events[-1]["evidence_refs"] = [wrong["evidence_id"]]
        proofs = proofs + [wrong]
        self.assertTrue(any("recorded_at" in e or "postdate" in e or "after" in e for e in self.validate(events, policy, replicas, proofs, revents)))

    def test_approval_after_reopen_is_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        events = _reopen_event(events[:-1], events[-1]["evidence_refs"], approval_at="2027-04-03T01:00:01Z")
        self.assertTrue(any("approved_at" in e or "approval" in e and "after" in e for e in self.validate(events, policy, replicas, proofs, revents)))

    def test_url_and_non_proof_strings_are_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        events[-1]["evidence_refs"] = ["https://example.invalid/unexpected-copy"]
        self.assertTrue(self.validate(events, policy, replicas, proofs, revents))
        events[-1]["evidence_refs"] = ["unexpected-copy"]
        self.assertTrue(self.validate(events, policy, replicas, proofs, revents))

    def test_empty_and_mixed_valid_invalid_refs_are_rejected(self):
        events, policy, replicas, proofs, revents = self._valid()
        good = events[-1]["evidence_refs"][0]
        events[-1]["evidence_refs"] = []
        self.assertTrue(self.validate(events, policy, replicas, proofs, revents))
        events[-1]["evidence_refs"] = [good, "https://example.invalid/extra"]
        self.assertTrue(self.validate(events, policy, replicas, proofs, revents))

    def test_reopen_justification_is_operation_bound_and_not_reusable(self):
        events, policy, replicas, proofs, revents = self._valid()
        good = events[-1]["evidence_refs"][0]
        proofs2 = copy.deepcopy(proofs)
        for proof in proofs2:
            if proof["evidence_id"] == good:
                proof["operation_ref"] = fx.uid("evt", 999)
        self.assertTrue(any("operation_ref" in e or "operation" in e for e in self.validate(events, policy, replicas, proofs2, revents)))


def _no_replica_fixture():
    events, policy, replicas, proofs, revents, _ = r2.lifecycle_evidence_close()
    events[2]["retention_exit_plan"]["planned_replica_actions"] = []
    events[-1]["replica_outcomes"] = []
    return events, policy, proofs


class ForcedClosureHistoryTests(unittest.TestCase):
    def test_none_replicas_and_none_history_cannot_bypass_end(self):
        events, policy, _, proofs, revents, _ = r2.lifecycle_evidence_close()
        errors = rules.validate_lifecycle(events, policy, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("explicit" in e and "replica" in e for e in errors))

    def test_none_replicas_cannot_bypass_even_with_events(self):
        events, policy, _, proofs, revents, _ = r2.lifecycle_evidence_close()
        errors = rules.validate_lifecycle(events, policy, replicas=None, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("explicit" in e and "replica" in e for e in errors))

    def test_none_history_cannot_bypass_even_with_replicas(self):
        events, policy, replicas, proofs, _, _ = r2.lifecycle_evidence_close()
        errors = rules.validate_lifecycle(events, policy, replicas, evidence_records=proofs, replica_events=None)
        self.assertTrue(any("history" in e for e in errors))

    def test_explicit_empty_replicas_and_history_pass_when_none_exist(self):
        events, policy, proofs = _no_replica_fixture()
        self.assertEqual(rules.validate_lifecycle(events, policy, [], evidence_records=proofs, replica_events=[]), [])

    def test_existing_replica_with_empty_history_is_rejected(self):
        events, policy, replicas, proofs, _, _ = r2.lifecycle_evidence_close()
        errors = rules.validate_lifecycle(events, policy, replicas, evidence_records=proofs, replica_events=[])
        self.assertTrue(any("no state history" in e for e in errors))

    def test_foreign_resource_replica_is_rejected_even_with_consistent_own_history(self):
        events, policy, replicas, proofs, revents, _ = r2.lifecycle_evidence_close()
        foreign_id = fx.uid("rep", 350)
        foreign = copy.deepcopy(replicas[0]); foreign["replica_id"] = foreign_id; foreign["resource_id"] = r2.R_CAND
        foreign_proof = copy.deepcopy(proofs[1]); foreign_proof["evidence_id"] = fx.uid("proof", 1350); foreign_proof["subject_id"] = foreign_id
        foreign_event = copy.deepcopy(revents[0]); foreign_event["event_id"] = fx.uid("revt", 1350); foreign_event["replica_id"] = foreign_id; foreign_event["resource_id"] = r2.R_CAND; foreign_event["evidence_refs"] = [foreign_proof["evidence_id"]]
        foreign["state_event_id"] = foreign_event["event_id"]
        replicas = replicas + [foreign]; proofs = proofs + [foreign_proof]; revents = revents + [foreign_event]
        events[2]["retention_exit_plan"]["planned_replica_actions"].append({"replica_id": foreign_id, "action": "leave_in_place"})
        events[-1]["replica_outcomes"].append({"replica_id": foreign_id, "state": "active", "evidence_refs": [foreign_proof["evidence_id"]]})
        errors = rules.validate_lifecycle(events, policy, replicas, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("foreign resource" in e or "belongs to" in e for e in errors))

    def test_missing_known_replica_from_snapshot_is_rejected(self):
        events, policy, replicas, proofs, revents, _ = r2.lifecycle_evidence_close()
        events[-1]["replica_outcomes"] = []
        errors = rules.validate_lifecycle(events, policy, replicas, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("must account for every managed replica" in e for e in errors))

    def test_snapshot_must_equal_historical_projection(self):
        events, policy, replicas, proofs, revents, _ = r2.lifecycle_evidence_close()
        events[-1]["replica_outcomes"][0]["state"] = "damaged"
        errors = rules.validate_lifecycle(events, policy, replicas, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("does not match replica event history projection" in e for e in errors))

    def test_old_snapshot_cannot_be_rewritten_to_include_post_close_discovery(self):
        events, policy, replicas, proofs, revents, _ = r2.lifecycle_evidence_close(include_post_close_replica=True)
        new_record = replicas[-1]; new_proof = proofs[-1]
        events[-1]["replica_outcomes"].append({"replica_id": new_record["replica_id"], "state": "active", "evidence_refs": [new_proof["evidence_id"]]})
        errors = rules.validate_lifecycle(events, policy, replicas, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("not yet known at closure" in e for e in errors))


def _wildcard_policy():
    result = copy.deepcopy(r2.policy())
    result["policy_id"] = "pai.fixture.round3-wildcard-v1"
    result["dimension"] = "*"; result["metric_name"] = "*"
    return result


def _comparison(evals, *, dimension="coding", metric_name="exact task score"):
    return {
        "schema_version": "0.4.0-draft", "comparison_id": fx.uid("cmp", 1801),
        "baseline_resource_id": r2.R_BASE, "candidate_resource_id": r2.R_CAND,
        "dimension": dimension, "metric_name": metric_name,
        "condition_policy_id": "pai.fixture.round3-wildcard-v1", "comparison_strength": "strict",
        "declared_differences": [],
        "aggregation": {"method": "all_consistent", "baseline_sample_count": 1, "candidate_sample_count": 1, "duplicate_observations_excluded": 0},
        "outcome": "improved", "reason_codes": [], "compared_at": "2027-01-02T00:00:00Z",
        "evidence_refs": [item["evaluation_id"] for item in evals], "rationale": "Synthetic metadata consistency fixture.",
    }


class ComparisonMetadataTests(unittest.TestCase):
    def _fixture(self):
        base = r2.raw(r2.eval_id(1801), r2.R_BASE, 50, observation_id="r3-b")
        cand = r2.raw(r2.eval_id(1802), r2.R_CAND, 60, observation_id="r3-c", model_revision="rev-c")
        policy = _wildcard_policy()
        return [base, cand], policy, {item["evaluation_id"]: item for item in [base, cand]}

    def validate(self, evals, comparison, policy, evidence):
        return rules.validate_comparison(comparison, evidence, policies={policy["policy_id"]: policy})

    def test_both_sides_matching_metadata_pass(self):
        evals, policy, evidence = self._fixture()
        self.assertEqual(self.validate(evals, _comparison(evals), policy, evidence), [])

    def test_coding_evaluations_disguised_as_vision_are_rejected(self):
        evals, policy, evidence = self._fixture()
        errors = self.validate(evals, _comparison(evals, dimension="vision"), policy, evidence)
        self.assertTrue(any("dimension" in e for e in errors))

    def test_vision_evaluations_disguised_as_coding_are_rejected(self):
        evals, policy, evidence = self._fixture()
        for item in evals:
            item["dimension"] = "vision"
        errors = self.validate(evals, _comparison(evals, dimension="coding"), policy, evidence)
        self.assertTrue(any("dimension" in e for e in errors))

    def test_fake_metric_name_is_rejected(self):
        evals, policy, evidence = self._fixture()
        errors = self.validate(evals, _comparison(evals, metric_name="vision mAP"), policy, evidence)
        self.assertTrue(any("metric_name" in e for e in errors))

    def test_only_candidate_metadata_mismatch_is_rejected(self):
        evals, policy, evidence = self._fixture()
        evals[1]["metric"]["name"] = "invented metric"
        errors = self.validate(evals, _comparison(evals), policy, evidence)
        self.assertTrue(any(evals[1]["evaluation_id"] in e and "metric" in e for e in errors))

    def test_only_baseline_metadata_mismatch_is_rejected(self):
        evals, policy, evidence = self._fixture()
        evals[0]["dimension"] = "vision"
        errors = self.validate(evals, _comparison(evals), policy, evidence)
        self.assertTrue(any(evals[0]["evaluation_id"] in e and "dimension" in e for e in errors))

    def test_any_mismatched_evaluation_in_larger_set_is_rejected(self):
        evals, policy, evidence = self._fixture()
        extra = r2.raw(r2.eval_id(1803), r2.R_CAND, 61, observation_id="r3-c2", model_revision="rev-c")
        extra["metric"]["unit"] = "different-unit"
        evals.append(extra); evidence[extra["evaluation_id"]] = extra
        comp = _comparison(evals); comp["aggregation"]["candidate_sample_count"] = 2
        errors = self.validate(evals, comp, policy, evidence)
        self.assertTrue(any(extra["evaluation_id"] in e and "metric" in e for e in errors))


def _structured_policy(rule, field="sampling"):
    result = copy.deepcopy(r2.policy())
    result["policy_id"] = "pai.fixture.round3-structured-v1"
    result["rules"][field] = rule
    return result


def _structured_pair(value_b, value_c, *, omit_b=False, omit_c=False, field="sampling"):
    b = r2.raw(r2.eval_id(1701), r2.R_BASE, 50, observation_id="r3-sb")
    c = r2.raw(r2.eval_id(1702), r2.R_CAND, 60, observation_id="r3-sc", model_revision="rev-c")
    if not omit_b: b["conditions"][field] = copy.deepcopy(value_b)
    if not omit_c: c["conditions"][field] = copy.deepcopy(value_c)
    return b, c


class StructuredConditionTests(unittest.TestCase):
    def derive(self, b, c, rule, field="sampling"):
        return rules.derive_comparison_result(b, c, baseline_resource_id=r2.R_BASE, candidate_resource_id=r2.R_CAND, policy=_structured_policy(rule, field))

    def test_equal_nested_objects_compare_deterministically(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["object"]}
        b, c = _structured_pair({"seed": 7, "nested": {"b": [2, {"y": True}], "a": "x"}}, {"nested": {"a": "x", "b": [2, {"y": True}]}, "seed": 7})
        self.assertEqual(self.derive(b, c, rule)["outcome"], "improved")

    def test_different_objects_are_mismatch_not_equal(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["object"]}
        b, c = _structured_pair({"seed": 7, "nested": {"x": [1, 2]}}, {"seed": 7, "nested": {"x": [1, 3]}})
        result = self.derive(b, c, rule)
        self.assertEqual(result["outcome"], "unknown"); self.assertIn("condition_mismatch", result["reason_codes"])

    def test_equal_lists_compare_in_order(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["array"]}
        value = [1, {"x": ["a", False, None]}, [2, 3]]
        b, c = _structured_pair(value, copy.deepcopy(value), field="sampler_schedule")
        self.assertEqual(self.derive(b, c, rule, field="sampler_schedule")["outcome"], "improved")

    def test_different_list_order_is_not_equal(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["array"]}
        b, c = _structured_pair([1, 2], [2, 1], field="sampler_schedule")
        result = self.derive(b, c, rule, field="sampler_schedule")
        self.assertEqual(result["outcome"], "unknown"); self.assertIn("condition_mismatch", result["reason_codes"])

    def test_nested_mixed_structures_are_supported_without_crash(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["object", "array"]}
        value = {"a": [{"k": {"z": None}}, 4], "b": {"c": [True, "s"]}}
        b, c = _structured_pair(value, copy.deepcopy(value))
        self.assertEqual(self.derive(b, c, rule)["outcome"], "improved")

    def test_optional_null_empty_or_missing_is_controlled_by_policy(self):
        rule = {"mode": "must_match", "required": False, "allowed_types": ["string", "null"]}
        for bv, cv, ob, oc in [(None, None, False, False), ("", "", False, False), (None, None, True, True)]:
            with self.subTest(bv=bv, cv=cv, omit_b=ob, omit_c=oc):
                b, c = _structured_pair(bv, cv, omit_b=ob, omit_c=oc, field="optional_condition")
                self.assertEqual(self.derive(b, c, rule, field="optional_condition")["outcome"], "improved")
        required = {"mode": "must_match", "required": True, "allowed_types": ["string", "null"]}
        for bv, cv in [(None, "x"), ("", "x"), ("x", None)]:
            b, c = _structured_pair(bv, cv, field="optional_condition")
            result = self.derive(b, c, required, field="optional_condition")
            self.assertEqual(result["outcome"], "unknown"); self.assertIn("missing_condition", result["reason_codes"])

    def test_field_not_allowing_structured_value_is_explicitly_rejected(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["string"]}
        b, c = _structured_pair({"seed": 7}, {"seed": 7})
        result = self.derive(b, c, rule)
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("condition_type_not_allowed", result["reason_codes"])

    def test_invalid_json_values_are_explicitly_rejected_without_typeerror(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["object", "array", "number"]}
        invalid_values = [float("nan"), float("inf"), {1: "non-string-key"}, {1, 2}, b"bytes"]
        for value in invalid_values:
            with self.subTest(kind=type(value).__name__):
                b, c = _structured_pair(value, value)
                result = self.derive(b, c, rule)
                self.assertEqual(result["outcome"], "unknown")
                self.assertIn("invalid_condition_value", result["reason_codes"])

    def test_invalid_allowed_types_in_policy_are_rejected_before_comparison(self):
        rule = {"mode": "must_match", "required": True, "allowed_types": ["definitely-not-json-type"]}
        b, c = _structured_pair("x", "x")
        result = self.derive(b, c, rule)
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("invalid_comparison_policy", result["reason_codes"])


def _valid_policy(**changes):
    value = {"buffer_days": 90, "authorization_valid_days": 7, "approvers": ["owner", "reviewer"]}
    value.update(changes)
    return value


class LifecyclePolicyTests(unittest.TestCase):
    def test_legal_strict_integers_and_exact_approver_list_pass(self):
        events, _, _, proofs, revents, _ = r2.lifecycle_evidence_close()
        # The valid fixture approvals use owner; reviewer is an additional exact identity.
        self.assertEqual(rules.validate_lifecycle(events, _valid_policy(), r2.lifecycle_evidence_close()[2], evidence_records=proofs, replica_events=revents), [])

    def test_bool_days_are_rejected_even_with_no_events(self):
        for field in ("buffer_days", "authorization_valid_days"):
            for value in (True, False):
                with self.subTest(field=field, value=value):
                    errors = rules.validate_lifecycle([], _valid_policy(**{field: value}))
                    self.assertTrue(any(field in e and "strict integer" in e for e in errors))

    def test_negative_zero_and_excessive_days_are_rejected(self):
        for field, values in [("buffer_days", [-1, 0, rules.MAX_BUFFER_DAYS + 1]), ("authorization_valid_days", [-1, 0, rules.MAX_AUTHORIZATION_VALID_DAYS + 1])]:
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertTrue(rules.validate_lifecycle([], _valid_policy(**{field: value})))

    def test_wrong_day_types_are_rejected(self):
        for value in ("90", 90.0, None, [90], {"days": 90}):
            with self.subTest(value=value):
                errors = rules.validate_lifecycle([], _valid_policy(buffer_days=value))
                self.assertTrue(any("buffer_days" in e and "strict integer" in e for e in errors))

    def test_string_and_other_non_collection_approvers_are_rejected_before_events(self):
        for value in ("owner-admin", "owner", b"owner", 7, None):
            with self.subTest(value=value):
                errors = rules.validate_lifecycle([], _valid_policy(approvers=value))
                self.assertTrue(any("approvers" in e for e in errors))

    def test_empty_or_duplicate_approvers_are_rejected(self):
        self.assertTrue(rules.validate_lifecycle([], _valid_policy(approvers=[])))
        self.assertTrue(rules.validate_lifecycle([], _valid_policy(approvers=["owner", "owner"])))
        errors = rules.validate_lifecycle([], _valid_policy(approvers={"owner"}))
        self.assertEqual(errors, [])  # set is an explicit collection and has no duplicates

    def test_invalid_identity_members_are_rejected(self):
        for value in ([""], [" owner"], ["owner admin"], ["owner/admin"], [7], [None], ["owner", ""]):
            with self.subTest(value=value):
                self.assertTrue(rules.validate_lifecycle([], _valid_policy(approvers=value)))

    def test_string_policy_cannot_substring_match_owner(self):
        events, _, replicas, proofs, revents, _ = r2.lifecycle_evidence_close()
        errors = rules.validate_lifecycle(events, _valid_policy(approvers="owner-admin"), replicas, evidence_records=proofs, replica_events=revents)
        self.assertTrue(errors)

    def test_unlisted_identity_is_rejected_and_exact_identity_passes(self):
        events, _, replicas, proofs, revents, _ = r2.lifecycle_evidence_close()
        bad = rules.validate_lifecycle(events, _valid_policy(approvers=["reviewer"]), replicas, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("not authorized" in e for e in bad))
        exact = rules.validate_lifecycle(events, _valid_policy(approvers={"owner", "reviewer"}), replicas, evidence_records=proofs, replica_events=revents)
        self.assertEqual(exact, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
