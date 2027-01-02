"""Fail-closed policy tests and unified Schema -> business validation tests."""

from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import archive_rules as rules  # noqa: E402
import schema_cases as fx  # noqa: E402
import test_round2 as r2  # noqa: E402
import test_round3 as r3  # noqa: E402
import validate_record as entry  # noqa: E402


def _valid_inputs():
    baseline = r2.raw(r2.eval_id(2001), r2.R_BASE, 50, observation_id="entry-b")
    candidate = r2.raw(r2.eval_id(2002), r2.R_CAND, 60, observation_id="entry-c", model_revision="rev-c")
    return baseline, candidate, r2.policy()


def _derive(baseline, candidate, policy):
    return rules.derive_comparison_result(
        baseline, candidate,
        baseline_resource_id=r2.R_BASE,
        candidate_resource_id=r2.R_CAND,
        policy=policy,
    )


class MalformedPolicyFailClosedTests(unittest.TestCase):
    def assert_invalid_policy(self, policy):
        baseline, candidate, _ = _valid_inputs()
        result = _derive(baseline, candidate, policy)
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("invalid_comparison_policy", result["reason_codes"])
        return result

    def test_non_object_policy_values_are_rejected_without_fallback(self):
        for policy in ["policy", ["policy"], [], 0, 1, 1.25, True, False, None]:
            with self.subTest(policy=repr(policy)):
                self.assert_invalid_policy(policy)

    def test_dimension_and_metric_name_wrong_containers(self):
        baseline = r2.policy()
        cases = [
            {**baseline, "dimension": {}},
            {**baseline, "dimension": []},
            {**baseline, "dimension": None},
            {**baseline, "metric_name": []},
            {**baseline, "metric_name": {}},
            {**baseline, "metric_name": 3},
        ]
        for policy in cases:
            with self.subTest(policy=policy):
                self.assert_invalid_policy(policy)

    def test_subject_variables_wrong_members_and_duplicates(self):
        baseline = r2.policy()
        cases = [
            {**baseline, "subject_variables": ["model_revision", "quantization", {}]},
            {**baseline, "subject_variables": ["model_revision", "quantization", []]},
            {**baseline, "subject_variables": "model_revision"},
            {**baseline, "subject_variables": []},
            {**baseline, "subject_variables": ["model_revision", "quantization", "quantization"]},
            {**baseline, "subject_variables": ["model_revision", ""]},
        ]
        for policy in cases:
            with self.subTest(policy=policy):
                self.assert_invalid_policy(policy)

    def test_rules_wrong_container_and_non_object_rule_values(self):
        baseline = r2.policy()
        for rules_value in [[], "rules", None, 3, {"sampling": "not-an-object"}, {"sampling": []}, {"sampling": None}]:
            with self.subTest(rules_value=rules_value):
                self.assert_invalid_policy({**baseline, "rules": rules_value})

    def test_allowed_types_type_content_and_duplicates(self):
        baseline = r2.policy()
        for allowed in ["object", {}, [], ["object", "object"], ["object", {}], ["invented"], [""], [None]]:
            with self.subTest(allowed=allowed):
                policy = copy.deepcopy(baseline)
                policy["rules"]["sampling"] = {"mode": "must_match", "required": True, "allowed_types": allowed}
                self.assert_invalid_policy(policy)

    def test_missing_required_and_extra_malformed_policy_fields(self):
        baseline = r2.policy()
        for key in ("policy_id", "subject_variables", "rules"):
            policy = copy.deepcopy(baseline); policy.pop(key)
            with self.subTest(missing=key):
                self.assert_invalid_policy(policy)
        extra_policy = copy.deepcopy(baseline); extra_policy["unexpected"] = {"nested": []}
        self.assert_invalid_policy(extra_policy)
        extra_rule = copy.deepcopy(baseline); extra_rule["rules"]["hardware"]["unexpected"] = "bad"
        self.assert_invalid_policy(extra_rule)
        missing_mode = copy.deepcopy(baseline); missing_mode["rules"]["hardware"].pop("mode")
        self.assert_invalid_policy(missing_mode)
        bad_required = copy.deepcopy(baseline); bad_required["rules"]["hardware"]["required"] = "yes"
        self.assert_invalid_policy(bad_required)

    def test_policy_failure_returns_before_dependent_comparison_functions(self):
        baseline, candidate, _ = _valid_inputs()
        with mock.patch.object(rules, "_metric_compatibility", side_effect=AssertionError("called after policy failure")) as metric, \
             mock.patch.object(rules, "_compare_conditions", side_effect=AssertionError("called after policy failure")) as compare:
            result = _derive(baseline, candidate, {"policy_id": "broken", "rules": "not-an-object"})
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("invalid_comparison_policy", result["reason_codes"])
        metric.assert_not_called()
        compare.assert_not_called()

    def test_valid_policy_and_omitted_historical_default_are_unchanged(self):
        baseline, candidate, policy = _valid_inputs()
        self.assertEqual(_derive(baseline, candidate, policy)["outcome"], "improved")
        # Historical callers that omit policy still use the technical strict default.
        old_base = fx.evaluation(fx.R1, 50, baseline=True)
        old_candidate = fx.evaluation(fx.R2, 60, baseline=False)
        result = rules.derive_comparison_result(
            old_base, old_candidate,
            baseline_resource_id=fx.R1, candidate_resource_id=fx.R2,
        )
        self.assertEqual(result["outcome"], "improved")
        self.assertEqual(result["policy_id"], "pai.strict-nuisance-v1")


class UnifiedEntryTests(unittest.TestCase):
    def test_valid_and_invalid_resource_stop_at_schema_when_shape_fails(self):
        valid = entry.validate_record(fx.base_resource("model", "model_profile"))
        self.assertEqual(valid.record_type, "resource")
        self.assertTrue(valid.valid)
        self.assertEqual(valid.schema_status, "passed")
        self.assertEqual(valid.business_status, "not_applicable")
        self.assertFalse(valid.complete)  # reference closure needs a registry not present
        self.assertTrue(valid.unverified)

        invalid = entry.validate_record({"schema_version": "0.2.0-draft", "resource_type": "model"}, record_type="resource")
        self.assertFalse(invalid.valid)
        self.assertEqual(invalid.schema_status, "failed")
        self.assertEqual(invalid.business_status, "not_run")
        self.assertTrue(invalid.issues and all(issue.stage == "schema" for issue in invalid.issues))

    def test_schema_pass_then_business_pass_and_business_fail(self):
        manifest = fx.manifest_document(["a.txt"], [1])
        good = entry.validate_record(manifest)
        self.assertTrue(good.valid); self.assertTrue(good.complete)
        self.assertEqual(good.checks, ("validate_manifest",))

        tampered = copy.deepcopy(manifest); tampered["bundle_label"] = "changed after sealing"
        bad = entry.validate_record(tampered)
        self.assertFalse(bad.valid)
        self.assertEqual(bad.schema_status, "passed")
        self.assertEqual(bad.business_status, "failed")
        self.assertEqual(bad.checks, ("validate_manifest",))
        self.assertTrue(any(issue.stage == "business" and "digest mismatch" in issue.message for issue in bad.issues))

    def test_sampling_object_is_valid_and_array_fails_schema_before_business(self):
        resource = fx.base_resource("model", "model_profile")
        resource["model_profile"] = {"quantization": {"mode": "original"}}
        context = {"resources": {fx.R1: resource}}
        sampled = fx.evaluation(fx.R1, 50)
        sampled["conditions"]["sampling"] = {"temperature": 0.2, "top_p": 0.9, "seed": 42}
        good = entry.validate_record(sampled, context=context)
        self.assertTrue(good.valid); self.assertTrue(good.complete)
        self.assertEqual(good.checks, ("validate_evaluation_subject",))

        invalid = copy.deepcopy(sampled)
        invalid["conditions"]["sampling"] = [{"temperature": 0.2}]
        bad = entry.validate_record(invalid, context=context)
        self.assertFalse(bad.valid)
        self.assertEqual(bad.schema_status, "failed")
        self.assertEqual(bad.business_status, "not_run")
        self.assertFalse(bad.checks)
        self.assertTrue(any("/conditions/sampling" in issue.location for issue in bad.issues))

    def test_full_comparison_schema_then_business_with_valid_and_malformed_policy(self):
        baseline, candidate, policy = _valid_inputs()
        evaluations = {baseline["evaluation_id"]: baseline, candidate["evaluation_id"]: candidate}
        comparison = r3._comparison([baseline, candidate])
        comparison["condition_policy_id"] = policy["policy_id"]
        good = entry.validate_record(comparison, context={"evaluations": evaluations, "policies": {policy["policy_id"]: policy}})
        self.assertTrue(good.valid); self.assertTrue(good.complete)
        self.assertEqual(good.checks, ("validate_comparison",))

        malformed = copy.deepcopy(policy); malformed["dimension"] = {}
        bad = entry.validate_record(comparison, context={"evaluations": evaluations, "policies": {policy["policy_id"]: malformed}})
        self.assertFalse(bad.valid)
        self.assertEqual(bad.schema_status, "passed")  # external policy registry is a business-context rule
        self.assertEqual(bad.business_status, "failed")
        self.assertEqual(bad.checks, ())
        self.assertTrue(any(
            issue.stage == "context" and issue.code == "context_record_invalid"
            and issue.location == f"context.policies[{policy['policy_id']!r}]"
            for issue in bad.issues
        ))

    def test_schema_failure_prevents_business_call(self):
        comparison = r3._comparison([])
        comparison["evidence_refs"] = ["not-an-evaluation-id"]
        with mock.patch.object(rules, "validate_comparison", side_effect=AssertionError("business called after schema failure")) as business:
            result = entry.validate_record(comparison, context={"evaluations": {}, "policies": {}})
        self.assertFalse(result.valid)
        self.assertEqual(result.schema_status, "failed")
        business.assert_not_called()

    def test_missing_cross_object_context_is_not_fabricated(self):
        evaluation = fx.evaluation(fx.R1, 50)
        result = entry.validate_record(evaluation)
        self.assertFalse(result.valid)
        self.assertEqual(result.schema_status, "passed")
        self.assertEqual(result.business_status, "failed")
        self.assertTrue(any(issue.code == "context_missing" and issue.location == "context.resources" for issue in result.issues))

    def test_unknown_and_ambiguous_record_types_are_invalid_dispatch(self):
        for record in [None, [], {"x": 1}, {"resource_id": "x", "resource_type": "model", "manifest_id": "y", "files": []}]:
            with self.subTest(record=record):
                result = entry.validate_record(record)
                self.assertFalse(result.valid)
                self.assertEqual(result.schema_status, "not_run")
                self.assertEqual(result.issues[0].stage, "dispatch")

    def test_all_ten_supported_record_types_are_detected_and_schema_checked(self):
        samples = [
            ("resource", fx.base_resource("model", "model_profile")),
            ("manifest", fx.manifest_document(["a.txt"])),
            ("replica", fx.replica("active")),
            ("replica_event", next(case["document"] for case in fx.replica_event_cases() if case["expect_valid"])),
            ("operational_evidence", next(case["document"] for case in fx.operational_evidence_cases() if case["expect_valid"])),
            ("storage_location", next(case["document"] for case in fx.storage_cases() if case["expect_valid"])),
            ("resource_relation", fx.provenance("same_family")),
            ("evaluation", fx.evaluation()),
            ("evaluation_comparison", fx.comparison("improved")),
            ("lifecycle_event", fx.lifecycle_event("open_assessment")),
        ]
        for expected, record in samples:
            with self.subTest(record_type=expected):
                result = entry.validate_record(record)
                self.assertEqual(result.record_type, expected)
                self.assertEqual(result.schema_status, "passed")

    def test_schema_only_provenance_is_valid_but_explicitly_incomplete(self):
        relation = fx.provenance("same_family")
        result = entry.validate_record(relation)
        self.assertTrue(result.valid)
        self.assertFalse(result.complete)
        self.assertEqual(result.schema_status, "passed")
        self.assertEqual(result.business_status, "not_applicable")
        self.assertTrue(any("Provenance evidence" in item for item in result.unverified))

    def test_operational_evidence_passes_schema_and_typed_business_rules(self):
        proof = r2.proof(3501, "integrity_check", "replica", r2.REP, "passed", 3)
        good = entry.validate_record(proof)
        self.assertTrue(good.valid); self.assertTrue(good.complete)
        self.assertEqual(good.checks, ("validate_evidence_record",))

        wrong = copy.deepcopy(proof); wrong["outcome"] = "failed"
        # Changing a valid outcome to another schema-valid outcome still passes Schema,
        # but this proof alone is accepted by the standalone evidence function; the
        # transition-specific requirement is enforced by validate_replica_history.
        self.assertTrue(entry.validate_record(wrong).valid)

    def test_replica_requires_and_uses_real_caller_context(self):
        _, _, replicas, proofs, events, _ = r2.lifecycle_evidence_close()
        replica = fx.replica("active")
        replica["state_event_id"] = events[0]["event_id"]
        replica.pop("state_changed_at", None)
        context = {
            "resources": {r2.R_BASE: fx.base_resource("model", "model_profile")},
            "manifests": {fx.M1: fx.manifest_document(["a.txt"])},
            "replica_events": events,
            "evidence_records": proofs,
        }
        good = entry.validate_record(replica, context=context)
        self.assertTrue(good.valid); self.assertTrue(good.complete)
        self.assertEqual(good.checks, ("validate_replica_link", "validate_replica_history"))

        missing = dict(context); missing.pop("manifests")
        bad = entry.validate_record(replica, context=missing)
        self.assertFalse(bad.valid)
        self.assertTrue(any(issue.code == "context_missing" and issue.location == "context.manifests" for issue in bad.issues))

    def test_result_is_json_serializable_and_locatable(self):
        result = entry.validate_record({"resource_type": "model"}, record_type="resource")
        payload = result.to_dict()
        self.assertFalse(payload["valid"])
        self.assertIn("stage", payload["issues"][0])
        self.assertIn("location", payload["issues"][0])
        self.assertIn("schema_location", payload["issues"][0])
        self.assertEqual(payload, __import__("json").loads(__import__("json").dumps(payload)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
