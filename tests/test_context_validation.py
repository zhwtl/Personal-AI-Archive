"""Context preflight tests for the unified validation entry."""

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


def _valid_resource():
    return fx.base_resource("model", "model_profile")


def _valid_manifest():
    return fx.manifest_document(["a.txt"])


def _valid_evaluation():
    return fx.evaluation(fx.R1, 50)


def _comparison_fixture():
    baseline = r2.raw(r2.eval_id(5001), r2.R_BASE, 50, observation_id="ctx-b")
    candidate = r2.raw(r2.eval_id(5002), r2.R_CAND, 60, observation_id="ctx-c", model_revision="rev-c")
    policy = r2.policy()
    comparison = r3._comparison([baseline, candidate])
    comparison["condition_policy_id"] = policy["policy_id"]
    evaluations = {baseline["evaluation_id"]: baseline, candidate["evaluation_id"]: candidate}
    return comparison, {"evaluations": evaluations, "policies": {policy["policy_id"]: policy}}


def _replica_fixture():
    _, _, _, proofs, events, _ = r2.lifecycle_evidence_close()
    replica = fx.replica("active")
    replica["state_event_id"] = events[0]["event_id"]
    replica.pop("state_changed_at", None)
    context = {
        "resources": {r2.R_BASE: _valid_resource()},
        "manifests": {fx.M1: _valid_manifest()},
        "replica_events": events,
        "evidence_records": proofs,
    }
    return replica, context


def _lifecycle_fixture():
    event = fx.lifecycle_event("register_collection")
    context = {
        "lifecycle_events": [event],
        "lifecycle_policy": {"buffer_days": 90, "authorization_valid_days": 7, "approvers": ["owner"]},
        "replicas": [],
        "replica_events": [],
        "evidence_records": [],
    }
    return event, context


class ContextContainerTests(unittest.TestCase):
    def test_non_mapping_context_is_structured_invalid_for_required_and_no_context_types(self):
        for context in ["resources", 42, [], True]:
            for record in (_valid_evaluation(), _valid_manifest()):
                with self.subTest(context=context, record=type(record).__name__):
                    result = entry.validate_record(record, context=context)
                    self.assertFalse(result.valid)
                    self.assertFalse(result.complete)
                    self.assertEqual(result.schema_status, "passed")
                    self.assertEqual(result.business_status, "failed")
                    self.assertEqual(result.checks, ())
                    self.assertEqual(len(result.issues), 1)
                    issue = result.issues[0]
                    self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_type_invalid", "context"))

    def test_null_context_keeps_missing_vs_not_required_semantics(self):
        missing = entry.validate_record(_valid_evaluation(), context=None)
        self.assertFalse(missing.valid)
        self.assertEqual(missing.schema_status, "passed")
        self.assertEqual(missing.business_status, "failed")
        self.assertTrue(any(issue.code == "context_missing" and issue.location == "context.resources" for issue in missing.issues))
        self.assertFalse(any(issue.code == "context_type_invalid" for issue in missing.issues))

        manifest = entry.validate_record(_valid_manifest(), context=None)
        self.assertTrue(manifest.valid); self.assertTrue(manifest.complete)


class ComparisonAndEvaluationContextTests(unittest.TestCase):
    def test_comparison_evaluations_non_object_members(self):
        comparison, context = _comparison_fixture()
        key, valid = next(iter(context["evaluations"].items()))
        for bad in ["not-a-record", None, []]:
            with self.subTest(bad=type(bad).__name__):
                broken = copy.deepcopy(context); broken["evaluations"][key] = bad
                with mock.patch.object(rules, "validate_comparison", side_effect=AssertionError("business called")) as business:
                    result = entry.validate_record(comparison, context=broken)
                self.assertFalse(result.valid); self.assertFalse(result.complete)
                self.assertEqual(result.schema_status, "passed"); self.assertEqual(result.business_status, "failed")
                self.assertEqual(result.checks, ())
                business.assert_not_called()
                issue = result.issues[0]
                self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_type_invalid", f"context.evaluations[{key!r}]"))

    def test_comparison_evaluation_nested_metric_null_string_list_is_context_record_invalid(self):
        comparison, context = _comparison_fixture()
        key = next(iter(context["evaluations"]))
        for bad_metric in [None, "accuracy", []]:
            with self.subTest(metric=bad_metric):
                broken = copy.deepcopy(context); broken["evaluations"][key]["metric"] = bad_metric
                result = entry.validate_record(comparison, context=broken)
                self.assertFalse(result.valid); self.assertFalse(result.complete)
                self.assertEqual(result.schema_status, "passed"); self.assertEqual(result.business_status, "failed")
                self.assertEqual(result.checks, ())
                issue = result.issues[0]
                self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_record_invalid", f"context.evaluations[{key!r}]"))
                self.assertIn("evaluation.schema.json", issue.message)

    def test_comparison_mapping_key_mismatch_and_malformed_policies(self):
        comparison, context = _comparison_fixture()
        old_key = next(iter(context["evaluations"]))
        broken = copy.deepcopy(context)
        broken["evaluations"]["different-id"] = broken["evaluations"].pop(old_key)
        result = entry.validate_record(comparison, context=broken)
        self.assertFalse(result.valid); self.assertEqual(result.issues[0].code, "context_record_invalid")
        self.assertIn("does not match", result.issues[0].message)

        policy_key = next(iter(context["policies"]))
        for bad in ["policy", None, [], {}, {**context["policies"][policy_key], "rules": []}]:
            with self.subTest(policy=bad):
                broken = copy.deepcopy(context); broken["policies"][policy_key] = bad
                result = entry.validate_record(comparison, context=broken)
                self.assertFalse(result.valid); self.assertEqual(result.business_status, "failed"); self.assertEqual(result.checks, ())
                self.assertTrue(result.issues)
                self.assertIn(f"context.policies[{policy_key!r}]", result.issues[0].location)
                self.assertIn(result.issues[0].code, {"context_type_invalid", "context_record_invalid"})

    def test_target_evaluation_with_bad_metric_still_fails_at_schema_stage(self):
        evaluation = _valid_evaluation(); evaluation["metric"] = None
        with mock.patch.object(rules, "validate_evaluation_subject", side_effect=AssertionError("business called")) as business:
            result = entry.validate_record(evaluation, context={"resources": {fx.R1: _valid_resource()}})
        self.assertFalse(result.valid); self.assertEqual(result.schema_status, "failed"); self.assertEqual(result.business_status, "not_run")
        business.assert_not_called()

    def test_evaluation_resources_containing_string_or_null_are_rejected_before_business(self):
        evaluation = _valid_evaluation()
        for bad in ["not-a-record", None]:
            with self.subTest(bad=type(bad).__name__):
                with mock.patch.object(rules, "validate_evaluation_subject", side_effect=AssertionError("business called")) as business:
                    result = entry.validate_record(evaluation, context={"resources": {fx.R1: bad}})
                self.assertFalse(result.valid); self.assertEqual(result.business_status, "failed"); self.assertEqual(result.checks, ())
                business.assert_not_called()
                issue = result.issues[0]
                self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_type_invalid", f"context.resources[{fx.R1!r}]"))

    def test_valid_resources_mapping_still_passes_business_rule(self):
        evaluation = _valid_evaluation()
        result = entry.validate_record(evaluation, context={"resources": {fx.R1: _valid_resource()}})
        self.assertTrue(result.valid); self.assertTrue(result.complete)
        self.assertEqual(result.checks, ("validate_evaluation_subject",))

    def test_comparison_accepts_read_only_mapping_context(self):
        comparison, context = _comparison_fixture()
        from types import MappingProxyType
        readonly = MappingProxyType({
            "evaluations": MappingProxyType(context["evaluations"]),
            "policies": MappingProxyType(context["policies"]),
        })
        result = entry.validate_record(comparison, context=readonly)
        self.assertTrue(result.valid); self.assertTrue(result.complete)


class ReplicaLifecycleContextTests(unittest.TestCase):
    def test_replica_manifest_members_malformed(self):
        replica, context = _replica_fixture()
        for bad in ["string", None, []]:
            with self.subTest(bad=type(bad).__name__):
                broken = copy.deepcopy(context); broken["manifests"] = {fx.M1: bad}
                with mock.patch.object(rules, "validate_replica_link", side_effect=AssertionError("business called")) as link:
                    result = entry.validate_record(replica, context=broken)
                self.assertFalse(result.valid); self.assertFalse(result.complete); self.assertEqual(result.business_status, "failed"); self.assertEqual(result.checks, ())
                link.assert_not_called()
                self.assertEqual(result.issues[0].code, "context_type_invalid")
                self.assertEqual(result.issues[0].location, f"context.manifests[{fx.M1!r}]")

    def test_replica_event_and_evidence_list_members_malformed_type_and_structure(self):
        replica, context = _replica_fixture()
        for key, schema_name in (("replica_events", "replica-event.schema.json"), ("evidence_records", "operational-evidence.schema.json")):
            for bad in ["string", None, [], {"wrong": "record"}]:
                with self.subTest(key=key, bad=type(bad).__name__):
                    broken = copy.deepcopy(context); broken[key] = [context[key][0], bad] if context[key] else [bad]
                    result = entry.validate_record(replica, context=broken)
                    self.assertFalse(result.valid); self.assertFalse(result.complete); self.assertEqual(result.checks, ())
                    issue = result.issues[0]
                    self.assertEqual(issue.location, f"context.{key}[{len(broken[key]) - 1}]")
                    if isinstance(bad, str) or bad is None or bad == []:
                        self.assertEqual(issue.code, "context_type_invalid")
                    else:
                        self.assertEqual(issue.code, "context_record_invalid")
                        self.assertIn(schema_name, issue.message)

    def test_replica_valid_history_context_still_passes(self):
        replica, context = _replica_fixture()
        result = entry.validate_record(replica, context=context)
        self.assertTrue(result.valid); self.assertTrue(result.complete)
        self.assertEqual(result.checks, ("validate_replica_link", "validate_replica_history"))

    def test_lifecycle_events_and_replicas_malformed_members(self):
        event, context = _lifecycle_fixture()
        for key, schema_name in (("lifecycle_events", "lifecycle-event.schema.json"), ("replicas", "replica.schema.json")):
            for bad in ["string", None, [], {}]:
                with self.subTest(key=key, bad=type(bad).__name__):
                    broken = copy.deepcopy(context); broken[key] = [*context[key], bad]
                    with mock.patch.object(rules, "validate_lifecycle", side_effect=AssertionError("business called")) as lifecycle:
                        result = entry.validate_record(event, context=broken)
                    self.assertFalse(result.valid); self.assertFalse(result.complete); self.assertEqual(result.business_status, "failed"); self.assertEqual(result.checks, ())
                    lifecycle.assert_not_called()
                    issue = result.issues[0]
                    self.assertEqual(issue.location, f"context.{key}[{len(broken[key]) - 1}]")
                    if isinstance(bad, str) or bad is None or bad == []:
                        self.assertEqual(issue.code, "context_type_invalid")
                    else:
                        self.assertEqual(issue.code, "context_record_invalid")
                        self.assertIn(schema_name, issue.message)

    def test_lifecycle_policy_malformed_and_missing(self):
        event, context = _lifecycle_fixture()
        for bad in ["policy", 7, [], {"buffer_days": True, "authorization_valid_days": 7, "approvers": ["owner"]}]:
            with self.subTest(policy=bad):
                broken = copy.deepcopy(context); broken["lifecycle_policy"] = bad
                result = entry.validate_record(event, context=broken)
                self.assertFalse(result.valid); self.assertEqual(result.business_status, "failed"); self.assertEqual(result.checks, ())
                self.assertIn(result.issues[0].code, {"context_type_invalid", "context_record_invalid"})
                self.assertEqual(result.issues[0].location, "context.lifecycle_policy")
        broken = copy.deepcopy(context); broken.pop("replicas")
        result = entry.validate_record(event, context=broken)
        self.assertFalse(result.valid)
        self.assertTrue(any(issue.code == "context_missing" and issue.location == "context.replicas" for issue in result.issues))

    def test_valid_lifecycle_context_still_passes(self):
        event, context = _lifecycle_fixture()
        result = entry.validate_record(event, context=context)
        self.assertTrue(result.valid); self.assertTrue(result.complete)
        self.assertEqual(result.checks, ("validate_lifecycle",))

    def test_schema_failure_with_malformed_context_never_enters_context_or_business(self):
        _, context = _lifecycle_fixture()
        invalid_event = fx.lifecycle_event("register_collection"); invalid_event["to_state"] = "pending_assessment"
        context["lifecycle_events"] = ["not-a-record"]
        with mock.patch.object(rules, "validate_lifecycle", side_effect=AssertionError("business called")) as lifecycle:
            result = entry.validate_record(invalid_event, context=context)
        self.assertFalse(result.valid); self.assertEqual(result.schema_status, "failed"); self.assertEqual(result.business_status, "not_run")
        self.assertTrue(all(issue.stage == "schema" for issue in result.issues))
        lifecycle.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
