"""Context collection identity and snapshot-contract tests."""

from __future__ import annotations

import copy
from pathlib import Path
import sys
from types import MappingProxyType
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import archive_rules as rules  # noqa: E402
import schema_cases as fx  # noqa: E402
import test_round2 as r2  # noqa: E402
from test_context_validation import (  # noqa: E402
    _comparison_fixture,
    _lifecycle_fixture,
    _replica_fixture,
    _valid_evaluation,
    _valid_resource,
)
import validate_record as entry  # noqa: E402


def _multi_record_lifecycle_fixture():
    """Return a target event and a context with two distinct records in each list."""

    register, base_context = _lifecycle_fixture()
    opening = fx.lifecycle_event("open_assessment")
    opening["event_id"] = fx.uid("evt", 6202)

    replica1, replica_context = _replica_fixture()
    event1 = replica_context["replica_events"][0]
    proof1 = next(item for item in replica_context["evidence_records"] if item["evidence_id"] == event1["evidence_refs"][0])
    replica2 = copy.deepcopy(replica1)
    replica2["replica_id"] = fx.uid("rep", 6202)
    replica2["state_event_id"] = fx.uid("revt", 6202)
    proof2 = copy.deepcopy(proof1)
    proof2["evidence_id"] = fx.uid("proof", 6202)
    proof2["subject_id"] = replica2["replica_id"]
    event2 = copy.deepcopy(event1)
    event2["event_id"] = replica2["state_event_id"]
    event2["replica_id"] = replica2["replica_id"]
    event2["evidence_refs"] = [proof2["evidence_id"]]

    context = {
        "lifecycle_events": [register, opening],
        "lifecycle_policy": base_context["lifecycle_policy"],
        "replicas": [replica1, replica2],
        "replica_events": [event1, event2],
        "evidence_records": [proof1, proof2],
    }
    return register, context


class ListIdentityUniquenessTests(unittest.TestCase):
    def build_duplicate(self, list_name: str):
        target, context = _multi_record_lifecycle_fixture()
        original = context[list_name].copy()
        context[list_name].append(copy.deepcopy(original[0]))
        id_field = {
            "replicas": "replica_id",
            "replica_events": "event_id",
            "evidence_records": "evidence_id",
            "lifecycle_events": "event_id",
        }[list_name]
        return target, context, id_field, original[0][id_field]

    def test_duplicate_replica_id_is_rejected_before_business(self):
        target, context, id_field, duplicate_id = self.build_duplicate("replicas")
        with mock.patch.object(rules, "validate_lifecycle", side_effect=AssertionError("business called")) as business:
            result = entry.validate_record(target, context=context)
        self.assertFalse(result.valid); self.assertFalse(result.complete)
        self.assertEqual(result.schema_status, "passed"); self.assertEqual(result.business_status, "failed")
        self.assertEqual(result.checks, ())
        business.assert_not_called()
        issue = result.issues[0]
        self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_record_invalid", "context.replicas[2]"))
        self.assertIn(f"duplicate {id_field} {duplicate_id!r}; first occurrence at index 0", issue.message)

    def test_duplicate_replica_event_id_is_rejected_before_business(self):
        target, context = _multi_record_lifecycle_fixture()
        duplicate = copy.deepcopy(context["replica_events"][0])
        context["replica_events"].append(duplicate)
        with mock.patch.object(rules, "validate_lifecycle", side_effect=AssertionError("business called")) as business:
            result = entry.validate_record(target, context=context)
        self.assertFalse(result.valid); self.assertFalse(result.complete)
        self.assertEqual(result.schema_status, "passed"); self.assertEqual(result.business_status, "failed")
        self.assertEqual(result.checks, ())
        business.assert_not_called()
        issue = result.issues[0]
        self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_record_invalid", "context.replica_events[2]"))
        self.assertIn(f"duplicate event_id {duplicate['event_id']!r}; first occurrence at index 0", issue.message)

    def test_duplicate_evidence_id_is_rejected_before_business(self):
        target, context = _multi_record_lifecycle_fixture()
        duplicate = copy.deepcopy(context["evidence_records"][0])
        context["evidence_records"].append(duplicate)
        with mock.patch.object(rules, "validate_lifecycle", side_effect=AssertionError("business called")) as business:
            result = entry.validate_record(target, context=context)
        self.assertFalse(result.valid); self.assertFalse(result.complete)
        self.assertEqual(result.schema_status, "passed"); self.assertEqual(result.business_status, "failed")
        self.assertEqual(result.checks, ())
        business.assert_not_called()
        issue = result.issues[0]
        self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_record_invalid", "context.evidence_records[2]"))
        self.assertIn(f"duplicate evidence_id {duplicate['evidence_id']!r}; first occurrence at index 0", issue.message)

    def test_duplicate_lifecycle_event_id_is_rejected_before_business(self):
        target, context = _multi_record_lifecycle_fixture()
        duplicate = copy.deepcopy(context["lifecycle_events"][1])
        context["lifecycle_events"].append(duplicate)
        with mock.patch.object(rules, "validate_lifecycle", side_effect=AssertionError("business called")) as business:
            result = entry.validate_record(target, context=context)
        self.assertFalse(result.valid); self.assertFalse(result.complete)
        self.assertEqual(result.schema_status, "passed"); self.assertEqual(result.business_status, "failed")
        self.assertEqual(result.checks, ())
        business.assert_not_called()
        issue = result.issues[0]
        self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_record_invalid", "context.lifecycle_events[2]"))
        self.assertIn(f"duplicate event_id {duplicate['event_id']!r}; first occurrence at index 1", issue.message)

    def test_duplicate_detection_does_not_mutate_original_lists(self):
        _, context, _, _ = self.build_duplicate("replicas")
        before = copy.deepcopy(context)
        result = entry.validate_record(context["lifecycle_events"][0], context=context)
        self.assertFalse(result.valid)
        self.assertEqual(context, before)
        self.assertEqual(len(context["replicas"]), 3)

    def test_four_lists_with_distinct_valid_ids_pass(self):
        target, context = _multi_record_lifecycle_fixture()
        self.assertEqual(len({x["replica_id"] for x in context["replicas"]}), 2)
        self.assertEqual(len({x["event_id"] for x in context["replica_events"]}), 2)
        self.assertEqual(len({x["evidence_id"] for x in context["evidence_records"]}), 2)
        self.assertEqual(len({x["event_id"] for x in context["lifecycle_events"]}), 2)
        # The same resource_id is intentionally shared across distinct list types.
        self.assertEqual(context["lifecycle_events"][0]["resource_id"], context["replica_events"][0]["resource_id"])
        result = entry.validate_record(target, context=context)
        self.assertTrue(result.valid); self.assertTrue(result.complete)
        self.assertEqual(result.business_status, "passed")
        self.assertEqual(result.checks, ("validate_lifecycle",))

    def test_single_replica_and_empty_lists_still_pass(self):
        replica, replica_context = _replica_fixture()
        one = entry.validate_record(replica, context=replica_context)
        self.assertTrue(one.valid); self.assertTrue(one.complete)

        event, empty_context = _lifecycle_fixture()
        self.assertEqual(empty_context["replicas"], [])
        empty = entry.validate_record(event, context=empty_context)
        self.assertTrue(empty.valid); self.assertTrue(empty.complete)


class ContextSnapshotContractTests(unittest.TestCase):
    def test_outer_mappingproxy_with_plain_dict_records_passes(self):
        target, context = _multi_record_lifecycle_fixture()
        result = entry.validate_record(target, context=MappingProxyType(context))
        self.assertTrue(result.valid); self.assertTrue(result.complete)

    def test_nested_mappingproxy_record_is_structured_invalid_not_exception(self):
        comparison, context = _comparison_fixture()
        key = next(iter(context["evaluations"]))
        context["evaluations"][key] = MappingProxyType(context["evaluations"][key])
        result = entry.validate_record(comparison, context=context)
        self.assertFalse(result.valid); self.assertFalse(result.complete)
        self.assertEqual(result.schema_status, "passed"); self.assertEqual(result.business_status, "failed")
        self.assertEqual(result.checks, ())
        self.assertEqual(result.issues[0].code, "context_record_invalid")
        self.assertEqual(result.issues[0].location, f"context.evaluations[{key!r}]")

    def test_unrelated_valid_resource_record_is_accepted(self):
        evaluation = _valid_evaluation()
        extra = _valid_resource(); extra["resource_id"] = fx.uid("r", 9001)
        context = {"resources": {fx.R1: _valid_resource(), extra["resource_id"]: extra}}
        result = entry.validate_record(evaluation, context=context)
        self.assertTrue(result.valid); self.assertTrue(result.complete)

    def test_unrelated_malformed_resource_rejects_entire_snapshot(self):
        evaluation = _valid_evaluation()
        bad_id = fx.uid("r", 9002)
        context = {"resources": {fx.R1: _valid_resource(), bad_id: "malformed"}}
        with mock.patch.object(rules, "validate_evaluation_subject", side_effect=AssertionError("business called")) as business:
            result = entry.validate_record(evaluation, context=context)
        self.assertFalse(result.valid); self.assertFalse(result.complete)
        self.assertEqual(result.business_status, "failed"); self.assertEqual(result.checks, ())
        business.assert_not_called()
        issue = result.issues[0]
        self.assertEqual((issue.stage, issue.code, issue.location), ("context", "context_type_invalid", f"context.resources[{bad_id!r}]"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
