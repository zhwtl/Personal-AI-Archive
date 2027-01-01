"""Second-round counterexample tests.

This file was added and run before changing archive_rules.py. The initial run
must fail on the defects described in the task; after the implementation these
same assertions are the regression contract.
"""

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


R_BASE = fx.R1
R_CAND = fx.R2
T = lambda second: f"2027-01-01T00:{second // 60:02d}:{second % 60:02d}Z"


def policy(*, hardware="declared", runtime="declared", benchmark="must_match"):
    modes = {"must_match": "must_match", "declared": "declared_difference_allowed"}
    return {
        "policy_id": "pai.fixture.coding-exact-minus-v1",
        "dimension": "coding",
        "metric_name": "exact task score",
        "subject_variables": ["model_revision", "quantization"],
        "rules": {
            "benchmark_version": {"mode": modes[benchmark], "required": True},
            "harness_revision": {"mode": "must_match", "required": True},
            "subset": {"mode": "must_match", "required": True},
            "prompt_template": {"mode": "must_match", "required": True},
            "runtime": {"mode": modes[runtime], "required": True},
            "hardware": {"mode": modes[hardware], "required": True},
        },
    }


def raw(
    evaluation_id: str,
    subject: str,
    value,
    *,
    observation_id: str,
    model_revision: str = "rev-base",
    quantization: str = "none",
    value_type: str = "integer",
    publisher: str = "Fixture Lab",
    hardware: str = "same-host",
    runtime: str = "same-runtime",
    benchmark: str = "fixture-v1",
    harness: str = "fixture-harness-v1",
    higher: bool | str = True,
) -> dict:
    return {
        "schema_version": "0.3.0-draft",
        "evaluation_id": evaluation_id,
        "observation_id": observation_id,
        "subject_resource_id": subject,
        "dimension": "coding",
        "source_class": "independent_third_party",
        "metric": {
            "name": "exact task score",
            "definition": "exact integer fixture score",
            "unit": "points",
            "higher_is_better": higher,
            "scale": {"minimum": -100000000000000000000, "maximum": 100000000000000000000},
        },
        "value_type": value_type,
        "value": value,
        "conditions": {
            "benchmark_version": benchmark,
            "harness_revision": harness,
            "subset": "fixture",
            "prompt_template": "fixed",
            "runtime": runtime,
            "hardware": hardware,
            "model_revision": model_revision,
            "quantization": quantization,
        },
        "source": {
            "publisher": publisher,
            "url": "https://example.invalid/round2/" + observation_id,
            "relationship_to_subject": "unknown",
            "reproducibility": "unknown",
        },
        "status": "recorded",
        "limitations": ["Synthetic round-two fixture only."],
        "recorded_at": T(1),
    }


def eval_id(tail: int) -> str:
    return fx.uid("e", tail)


class ComparisonConditionTests(unittest.TestCase):
    def test_model_revision_and_quantization_are_treatment_variables(self):
        b = raw(eval_id(1), R_BASE, 50, observation_id="b1")
        c = raw(
            eval_id(2), R_CAND, 60, observation_id="c1",
            model_revision="rev-candidate", quantization="gguf-q4",
        )
        result = rules.derive_comparison_result(
            b, c, baseline_resource_id=R_BASE, candidate_resource_id=R_CAND, policy=policy(),
        )
        self.assertEqual(result["outcome"], "improved")
        self.assertEqual(result["strength"], "strict")
        self.assertEqual(result["reason_codes"], [])

    def test_declared_environment_difference_is_allowed_but_not_strict(self):
        b = raw(eval_id(1), R_BASE, 50, observation_id="b1")
        c = raw(eval_id(2), R_CAND, 60, observation_id="c1", hardware="other-host")
        declaration = [{
            "field": "hardware", "baseline_value": "same-host", "candidate_value": "other-host",
            "expected_effect": "unknown", "rationale": "Synthetic declared hardware difference.",
        }]
        result = rules.derive_comparison_result(
            b, c, baseline_resource_id=R_BASE, candidate_resource_id=R_CAND,
            policy=policy(hardware="declared"), declared_differences=declaration,
        )
        self.assertEqual(result["outcome"], "improved")
        self.assertEqual(result["strength"], "declared_differences")
        self.assertIn("declared_condition_differences", result["notices"])

    def test_undeclared_or_forbidden_environment_difference_is_unknown(self):
        b = raw(eval_id(1), R_BASE, 50, observation_id="b1")
        c = raw(eval_id(2), R_CAND, 60, observation_id="c1", runtime="other-runtime")
        result = rules.derive_comparison_result(
            b, c, baseline_resource_id=R_BASE, candidate_resource_id=R_CAND,
            policy=policy(runtime="declared"), declared_differences=[],
        )
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("undeclared_condition_difference", result["reason_codes"])
        strict = rules.derive_comparison_result(
            b, c, baseline_resource_id=R_BASE, candidate_resource_id=R_CAND,
            policy=policy(runtime="must_match"), declared_differences=[],
        )
        self.assertEqual(strict["outcome"], "unknown")
        self.assertIn("condition_mismatch", strict["reason_codes"])

    def test_missing_sensitive_condition_is_not_ignored(self):
        b = raw(eval_id(1), R_BASE, 50, observation_id="b1")
        c = raw(eval_id(2), R_CAND, 60, observation_id="c1")
        c["conditions"].pop("harness_revision")
        result = rules.derive_comparison_result(
            b, c, baseline_resource_id=R_BASE, candidate_resource_id=R_CAND, policy=policy(),
        )
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("missing_condition", result["reason_codes"])


class EvidenceAggregationTests(unittest.TestCase):
    def derive(self, baselines, candidates, *, method="all_consistent", declared=None):
        return rules.derive_comparison_result(
            baselines, candidates, baseline_resource_id=R_BASE, candidate_resource_id=R_CAND,
            policy=policy(), declared_differences=declared or [], aggregation_method=method,
        )

    def test_all_evidence_improved(self):
        bs = [raw(eval_id(1), R_BASE, 50, observation_id="b1"), raw(eval_id(2), R_BASE, 52, observation_id="b2")]
        cs = [raw(eval_id(3), R_CAND, 60, observation_id="c1", model_revision="rev-c"), raw(eval_id(4), R_CAND, 62, observation_id="c2", model_revision="rev-c")]
        result = self.derive(bs, cs)
        self.assertEqual((result["outcome"], result["baseline_sample_count"], result["candidate_sample_count"]), ("improved", 2, 2))

    def test_all_evidence_regressed(self):
        bs = [raw(eval_id(1), R_BASE, 70, observation_id="b1"), raw(eval_id(2), R_BASE, 72, observation_id="b2")]
        cs = [raw(eval_id(3), R_CAND, 60, observation_id="c1", model_revision="rev-c"), raw(eval_id(4), R_CAND, 62, observation_id="c2", model_revision="rev-c")]
        self.assertEqual(self.derive(bs, cs)["outcome"], "regressed")

    def test_all_evidence_unchanged(self):
        bs = [raw(eval_id(1), R_BASE, 60, observation_id="b1"), raw(eval_id(2), R_BASE, 60, observation_id="b2")]
        cs = [raw(eval_id(3), R_CAND, 60, observation_id="c1", model_revision="rev-c"), raw(eval_id(4), R_CAND, 60, observation_id="c2", model_revision="rev-c")]
        self.assertEqual(self.derive(bs, cs)["outcome"], "unchanged")

    def test_conflicting_evidence_cannot_be_cherry_picked(self):
        bs = [raw(eval_id(1), R_BASE, 70, observation_id="b1"), raw(eval_id(2), R_BASE, 50, observation_id="b2")]
        cs = [raw(eval_id(3), R_CAND, 60, observation_id="c1", model_revision="rev-c")]
        result = self.derive(bs, cs)
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("conflicting_evidence", result["reason_codes"])

    def test_partial_missing_evidence_is_unknown(self):
        bs = [raw(eval_id(1), R_BASE, 70, observation_id="b1")]
        result = self.derive(bs, [])
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("missing_candidate_evidence", result["reason_codes"])

    def test_incomparable_subset_cannot_be_silently_mixed(self):
        bs = [raw(eval_id(1), R_BASE, 50, observation_id="b1"), raw(eval_id(2), R_BASE, 50, observation_id="b2")]
        cs = [
            raw(eval_id(3), R_CAND, 60, observation_id="c1", model_revision="rev-c"),
            raw(eval_id(4), R_CAND, 10, observation_id="c2", model_revision="rev-c", hardware="other-host"),
        ]
        result = self.derive(bs, cs)
        self.assertEqual(result["outcome"], "unknown")
        self.assertTrue({"undeclared_condition_difference", "condition_mismatch"} & set(result["reason_codes"]))

    def test_duplicate_observation_is_not_counted_twice(self):
        b1 = raw(eval_id(1), R_BASE, 50, observation_id="same-run", publisher="Same Lab")
        b_copy = raw(eval_id(2), R_BASE, 50, observation_id="same-run", publisher="Same Lab")
        c = raw(eval_id(3), R_CAND, 60, observation_id="c1", model_revision="rev-c")
        result = self.derive([b1, b_copy], [c])
        self.assertEqual(result["baseline_sample_count"], 1)
        self.assertEqual(result["candidate_sample_count"], 1)
        self.assertEqual(result["duplicate_observations_excluded"], 1)
        self.assertIn("duplicate_observations_deduplicated", result["notices"])

    def test_different_benchmark_versions_are_not_aggregated(self):
        b = raw(eval_id(1), R_BASE, 50, observation_id="b1", benchmark="v1")
        c = raw(eval_id(2), R_CAND, 60, observation_id="c1", benchmark="v2", model_revision="rev-c")
        result = self.derive([b], [c])
        self.assertEqual(result["outcome"], "unknown")
        self.assertIn("condition_mismatch", result["reason_codes"])

    def test_mean_and_median_are_exact_and_record_sample_counts(self):
        bs = [raw(eval_id(1), R_BASE, 50, observation_id="b1"), raw(eval_id(2), R_BASE, 70, observation_id="b2")]
        cs = [raw(eval_id(3), R_CAND, 61, observation_id="c1", model_revision="rev-c"), raw(eval_id(4), R_CAND, 79, observation_id="c2", model_revision="rev-c")]
        mean = self.derive(bs, cs, method="mean")
        self.assertEqual((mean["outcome"], mean["baseline_sample_count"], mean["candidate_sample_count"]), ("improved", 2, 2))
        bs3 = bs + [raw(eval_id(5), R_BASE, 100, observation_id="b3")]
        cs3 = cs + [raw(eval_id(6), R_CAND, 71, observation_id="c3", model_revision="rev-c")]
        median = self.derive(bs3, cs3, method="median")
        self.assertEqual((median["outcome"], median["baseline_sample_count"], median["candidate_sample_count"]), ("improved", 3, 3))

    def test_validate_comparison_rejects_conclusion_against_conflict_and_bad_counts(self):
        bs = [raw(eval_id(1), R_BASE, 70, observation_id="b1"), raw(eval_id(2), R_BASE, 50, observation_id="b2")]
        cs = [raw(eval_id(3), R_CAND, 60, observation_id="c1", model_revision="rev-c")]
        evidence = {item["evaluation_id"]: item for item in bs + cs}
        comparison = {
            "condition_policy_id": "pai.fixture.coding-exact-minus-v1", "comparison_strength": "strict",
            "declared_differences": [], "outcome": "improved", "reason_codes": [],
            "evidence_refs": [eval_id(1), eval_id(2), eval_id(3)],
            "aggregation": {"method": "all_consistent", "baseline_sample_count": 2, "candidate_sample_count": 1, "duplicate_observations_excluded": 0},
            "baseline_resource_id": R_BASE, "candidate_resource_id": R_CAND,
        }
        errors = rules.validate_comparison(comparison, evidence, policies={policy()["policy_id"]: policy()})
        self.assertTrue(errors)
        self.assertTrue(any("conflicting_evidence" in error or "not derivable" in error for error in errors))


class ExactNumericTests(unittest.TestCase):
    def outcome(self, baseline, candidate, *, value_type="integer", higher=True):
        b = raw(eval_id(1), R_BASE, baseline, observation_id="b1", value_type=value_type, higher=higher)
        c = raw(eval_id(2), R_CAND, candidate, observation_id="c1", model_revision="rev-c", value_type=value_type, higher=higher)
        return rules.derive_comparison_result(
            b, c, baseline_resource_id=R_BASE, candidate_resource_id=R_CAND, policy=policy(),
        )

    def test_safe_integer_boundary(self):
        limit = 2**53 - 1
        self.assertEqual(self.outcome(limit, limit)["outcome"], "unchanged")
        self.assertEqual(self.outcome(limit, limit + 1)["outcome"], "improved")

    def test_adjacent_integers_above_safe_integer_are_not_equal(self):
        two53 = 2**53
        self.assertEqual(self.outcome(two53, two53)["outcome"], "unchanged")
        self.assertEqual(self.outcome(two53, two53 + 1)["outcome"], "improved")
        self.assertEqual(self.outcome(2**100, 2**100 + 1)["outcome"], "improved")
        self.assertEqual(self.outcome(two53 + 1, two53)["outcome"], "regressed")

    def test_negative_boundary_and_direction(self):
        low = -(2**53) - 1
        high = -(2**53)
        self.assertEqual(self.outcome(low, high)["outcome"], "improved")
        self.assertEqual(self.outcome(low, high, higher=False)["outcome"], "regressed")
        self.assertEqual(self.outcome(-(2**80), -(2**80) + 1)["outcome"], "improved")

    def test_decimal_strings_are_exact_without_binary_float_rounding(self):
        self.assertEqual(self.outcome("0.1", "0.10", value_type="decimal")["outcome"], "unchanged")
        self.assertEqual(self.outcome("0.1000000000000000000000000001", "0.1", value_type="decimal")["outcome"], "regressed")
        self.assertEqual(self.outcome("9007199254740993.000000000000000001", "9007199254740993.000000000000000002", value_type="decimal")["outcome"], "improved")

    def test_invalid_numeric_types_return_unknown_with_reason(self):
        for value, value_type in [(True, "integer"), (1.5, "integer"), ("1.5", "integer"), ("NaN", "decimal"), (None, "integer")]:
            with self.subTest(value=value, value_type=value_type):
                result = self.outcome(value, 2, value_type=value_type)
                self.assertEqual(result["outcome"], "unknown")
                self.assertIn("invalid_numeric_value", result["reason_codes"])


class WindowsPortablePathTests(unittest.TestCase):
    def test_forbidden_windows_characters(self):
        for bad in ["bad?.txt", "bad*.txt", 'bad"name.txt', "bad<name>.txt", "bad>name.txt", "bad|name.txt"]:
            with self.subTest(path=bad):
                self.assertTrue(rules.validate_manifest_path(bad))

    def test_reserved_devices_and_extended_forms(self):
        for bad in ["CON", "con.txt", "PRN.log", "AUX", "NUL.tar.gz", "COM1.bin", "lpt9.txt", "COM1..txt", "CON .txt", "CONIN$", "CONIN$.log", "CONOUT$", "CLOCK$"]:
            with self.subTest(path=bad):
                self.assertTrue(rules.validate_manifest_path(bad))

    def test_superscript_device_forms(self):
        for bad in ["COM¹.txt", "com².log", "LPT³.bin", "lpt¹"]:
            with self.subTest(path=bad):
                self.assertTrue(rules.validate_manifest_path(bad))

    def test_trailing_space_and_dot(self):
        for bad in ["file.txt.", "file.txt ", "dir. /file.txt", "dir /file.txt", "dir./file.txt"]:
            with self.subTest(path=bad):
                self.assertTrue(rules.validate_manifest_path(bad))

    def test_case_collisions_are_detected_without_merging(self):
        paths = ["Readme.md", "README.md", "models/É.bin", "models/é.BIN", "normal.bin"]
        groups = rules.ntfs_alias_collisions(paths)
        self.assertEqual(len(groups), 2)
        flattened = [item for group in groups for item in group]
        self.assertIn("Readme.md", flattened)
        self.assertIn("README.md", flattened)
        self.assertEqual(len(flattened), len(set(flattened)))
        self.assertTrue(rules.validate_materialization_paths(paths, target="ntfs"))

    def test_nfc_and_non_nfc_are_not_silently_merged(self):
        self.assertEqual(rules.validate_manifest_path("词表/café.txt"), [])
        self.assertTrue(any("NFC" in e for e in rules.validate_manifest_path("词表/cafe\u0301.txt")))

    def test_traversal_and_absolute_paths_remain_rejected(self):
        for bad in ["../x", "a/../../x", "/absolute", "C:/drive", "\\\\server\\share", "a\\b"]:
            with self.subTest(path=bad):
                self.assertTrue(rules.validate_manifest_path(bad))

    def test_normal_unicode_and_multilevel_relative_paths_are_accepted(self):
        for good in ["模型/词表/tokenizer.json", "docs/说明/README.md", "a/b/c/weights-00001.safetensors", ".hidden/config.json"]:
            with self.subTest(path=good):
                self.assertEqual(rules.validate_manifest_path(good), [])


def proof(tail, kind, subject_type, subject_id, outcome, second, *, actor_type="automation", method="synthetic controlled observation"):
    return {
        "schema_version": "0.4.0-draft", "evidence_id": fx.uid("proof", tail),
        "evidence_type": kind, "subject_type": subject_type, "subject_id": subject_id,
        "outcome": outcome, "observed_at": T(second), "recorded_at": T(second),
        "actor": {"type": actor_type, "identity": "fixture-owner" if actor_type == "human" else "fixture-checker"},
        "method": method,
    }


def replica_event(tail, replica_id, action, before, after, second, refs, *, actor_type="automation"):
    return {
        "schema_version": "0.3.0-draft", "event_id": f"pai:revt:0193f0a0-0000-7000-8000-{tail:012d}",
        "replica_id": replica_id, "resource_id": R_BASE, "manifest_id": fx.M1,
        "occurred_at": T(second), "recorded_at": T(second),
        "actor": {"type": actor_type, "identity": "fixture-owner" if actor_type == "human" else "fixture-checker"},
        "action": action, "from_state": before, "to_state": after,
        "reason": "Synthetic replica transition fixture.", "evidence_refs": refs,
    }


REP = fx.uid("rep", 201)


def replica_record(state, head):
    return {
        "schema_version": "0.3.0-draft", "replica_id": REP, "resource_id": R_BASE,
        "manifest_id": fx.M1, "location_id": fx.LOC1, "store_instance_id": fx.STORE1,
        "state": state, "state_event_id": head, "storage_locator_hint": "E:\\SyntheticOnly\\replica",
        "created_at": T(1),
    }


class ReplicaStateMachineTests(unittest.TestCase):
    def test_active_damaged_and_restore_back_to_active(self):
        p1 = proof(1, "integrity_check", "replica", REP, "passed", 1)
        p2 = proof(2, "integrity_check", "replica", REP, "failed", 2)
        p3 = proof(3, "restore_check", "replica", REP, "passed", 3)
        p4 = proof(4, "integrity_check", "replica", REP, "passed", 4)
        events = [
            replica_event(1, REP, "activate_verified", "not_recorded", "active", 2, [p1["evidence_id"]]),
            replica_event(2, REP, "mark_damaged", "active", "damaged", 3, [p2["evidence_id"]]),
            replica_event(3, REP, "restore_as_active", "damaged", "active", 5, [p3["evidence_id"], p4["evidence_id"]]),
        ]
        self.assertEqual(rules.validate_replica_history(replica_record("active", events[-1]["event_id"]), events, [p1, p2, p3, p4]), [])

    def test_active_inaccessible_and_reaccess_requires_fresh_integrity_check(self):
        p1 = proof(11, "integrity_check", "replica", REP, "passed", 1)
        p2 = proof(12, "access_observation", "replica", REP, "inaccessible", 2)
        p3 = proof(13, "access_observation", "replica", REP, "accessible", 3)
        p4 = proof(14, "integrity_check", "replica", REP, "passed", 4)
        base = [
            replica_event(11, REP, "activate_verified", "not_recorded", "active", 2, [p1["evidence_id"]]),
            replica_event(12, REP, "lose_access", "active", "inaccessible", 3, [p2["evidence_id"]]),
        ]
        missing = base + [replica_event(13, REP, "reaccess_verified", "inaccessible", "active", 5, [p3["evidence_id"]])]
        self.assertTrue(any("integrity_check" in e for e in rules.validate_replica_history(replica_record("active", missing[-1]["event_id"]), missing, [p1, p2, p3])))
        valid = base + [replica_event(13, REP, "reaccess_verified", "inaccessible", "active", 5, [p3["evidence_id"], p4["evidence_id"]])]
        self.assertEqual(rules.validate_replica_history(replica_record("active", valid[-1]["event_id"]), valid, [p1, p2, p3, p4]), [])

    def test_removal_pending_to_verified_requires_authorization_and_confirmation(self):
        p1 = proof(21, "integrity_check", "replica", REP, "passed", 1)
        pa = proof(22, "removal_authorization", "replica", REP, "approved", 2, actor_type="human")
        pc = proof(23, "removal_confirmation", "replica", REP, "verified_absent", 3)
        events = [
            replica_event(21, REP, "activate_verified", "not_recorded", "active", 2, [p1["evidence_id"]]),
            replica_event(22, REP, "begin_removal", "active", "removal_pending", 3, [pa["evidence_id"]], actor_type="human"),
            replica_event(23, REP, "confirm_removal", "removal_pending", "removed_verified", 4, [pc["evidence_id"]]),
        ]
        self.assertEqual(rules.validate_replica_history(replica_record("removed_verified", events[-1]["event_id"]), events, [p1, pa, pc]), [])
        self.assertEqual(rules.project_replica_state(events, REP), "removed_verified")

    def test_pending_to_unverified_and_later_reaccess_requires_intermediate_verification(self):
        p1 = proof(31, "integrity_check", "replica", REP, "passed", 1)
        pa = proof(32, "removal_authorization", "replica", REP, "approved", 2, actor_type="human")
        pu = proof(33, "removal_attempt", "replica", REP, "unverified", 3)
        acc = proof(34, "access_observation", "replica", REP, "accessible", 4)
        res = proof(35, "residual_presence", "replica", REP, "present", 4)
        integ = proof(36, "integrity_check", "replica", REP, "passed", 5)
        cancel = proof(37, "removal_cancelled", "replica", REP, "cancelled", 5)
        base = [
            replica_event(31, REP, "activate_verified", "not_recorded", "active", 2, [p1["evidence_id"]]),
            replica_event(32, REP, "begin_removal", "active", "removal_pending", 3, [pa["evidence_id"]], actor_type="human"),
            replica_event(33, REP, "mark_removal_unverified", "removal_pending", "removal_unverified", 4, [pu["evidence_id"]]),
        ]
        unverified = replica_record("removal_unverified", base[-1]["event_id"])
        all_proofs = [p1, pa, pu, acc, res, integ, cancel]
        self.assertEqual(rules.validate_replica_history(unverified, base, all_proofs), [])
        reopened = base + [replica_event(34, REP, "reopen_reachable_residual", "removal_unverified", "removal_pending", 5, [acc["evidence_id"], res["evidence_id"]])]
        restored = reopened + [replica_event(35, REP, "cancel_removal_reverified", "removal_pending", "active", 6, [cancel["evidence_id"], integ["evidence_id"]])]
        self.assertEqual(rules.validate_replica_history(replica_record("active", restored[-1]["event_id"]), restored, all_proofs), [])
        indirect = rules.validate_replica_history(unverified, base + [replica_event(35, REP, "cancel_removal_reverified", "removal_unverified", "active", 6, [cancel["evidence_id"], integ["evidence_id"]])], all_proofs)
        self.assertTrue(any("illegal transition" in e for e in indirect))

    def test_removed_verified_but_residual_files_found_goes_back_to_pending_and_needs_new_proof(self):
        p1 = proof(41, "integrity_check", "replica", REP, "passed", 1)
        pa = proof(42, "removal_authorization", "replica", REP, "approved", 2, actor_type="human")
        pc = proof(43, "removal_confirmation", "replica", REP, "verified_absent", 3)
        residual = proof(44, "residual_presence", "replica", REP, "present", 4)
        fresh = proof(45, "removal_confirmation", "replica", REP, "verified_absent", 6)
        base = [
            replica_event(41, REP, "activate_verified", "not_recorded", "active", 2, [p1["evidence_id"]]),
            replica_event(42, REP, "begin_removal", "active", "removal_pending", 3, [pa["evidence_id"]], actor_type="human"),
            replica_event(43, REP, "confirm_removal", "removal_pending", "removed_verified", 4, [pc["evidence_id"]]),
        ]
        reopened = base + [replica_event(44, REP, "reopen_residual_copy", "removed_verified", "removal_pending", 5, [residual["evidence_id"]])]
        old_proof = reopened + [replica_event(45, REP, "confirm_removal", "removal_pending", "removed_verified", 7, [pc["evidence_id"]])]
        self.assertTrue(any("stale" in e or "after" in e for e in rules.validate_replica_history(replica_record("removed_verified", old_proof[-1]["event_id"]), old_proof, [p1, pa, pc, residual])))
        valid = reopened + [replica_event(45, REP, "confirm_removal", "removal_pending", "removed_verified", 7, [fresh["evidence_id"]])]
        self.assertEqual(rules.validate_replica_history(replica_record("removed_verified", valid[-1]["event_id"]), valid, [p1, pa, pc, residual, fresh]), [])

    def test_direct_unsafe_transitions_are_rejected(self):
        p1 = proof(51, "integrity_check", "replica", REP, "passed", 1)
        pc = proof(52, "removal_confirmation", "replica", REP, "verified_absent", 2)
        activation = replica_event(51, REP, "activate_verified", "not_recorded", "active", 2, [p1["evidence_id"]])
        illegal = [
            replica_event(52, REP, "confirm_removal", "active", "removed_verified", 3, [pc["evidence_id"]]),
            replica_event(53, REP, "restore_as_active", "active", "damaged", 3, [p1["evidence_id"]]),
        ]
        for event in illegal:
            with self.subTest(action=event["action"]):
                self.assertTrue(rules.validate_replica_history(replica_record(event["to_state"], event["event_id"]), [activation, event], [p1, pc]))

    def test_state_cannot_be_edited_without_matching_history_missing_refs_or_duplicate_event(self):
        p1 = proof(61, "integrity_check", "replica", REP, "passed", 1)
        e1 = replica_event(61, REP, "activate_verified", "not_recorded", "active", 2, [p1["evidence_id"]])
        self.assertTrue(rules.validate_replica_history(replica_record("damaged", e1["event_id"]), [e1], [p1]))
        self.assertTrue(rules.validate_replica_history(replica_record("active", e1["event_id"]), [], [p1]))
        missing = copy.deepcopy(e1); missing["evidence_refs"] = ["pai:proof:0193f0a0-0000-7000-8000-000000009999"]
        self.assertTrue(any("missing" in e for e in rules.validate_replica_history(replica_record("active", e1["event_id"]), [missing], [p1])))
        duplicate = [e1, copy.deepcopy(e1)]
        self.assertTrue(any("duplicate" in e for e in rules.validate_replica_history(replica_record("active", e1["event_id"]), duplicate, [p1])))
        wrong_owner = copy.deepcopy(p1); wrong_owner["subject_id"] = fx.uid("rep", 202)
        self.assertTrue(any("subject" in e or "belong" in e for e in rules.validate_replica_history(replica_record("active", e1["event_id"]), [e1], [wrong_owner])))


def lifecycle_evidence_close(*, snapshot_state="active", include_post_close_replica=False, fake_removed=False):
    """Build a full final-contract lifecycle with operational evidence."""

    unique = proof(101, "unique_use_assessment", "resource", R_BASE, "absent_proven", 0, actor_type="human")
    activate = proof(102, "integrity_check", "replica", REP, "passed", 1)
    r1_event = replica_event(101, REP, "activate_verified", "not_recorded", "active", 2, [activate["evidence_id"]])
    r1 = replica_record("active", r1_event["event_id"])
    r1["created_at"] = "2026-12-31T23:59:59Z"
    r1["state_changed_at"] = T(2)
    proofs = [unique, activate]
    revents = [r1_event]
    replicas = [r1]
    snapshot_refs = [activate["evidence_id"]]
    if snapshot_state != "active":
        if snapshot_state == "damaged":
            damage = proof(103, "integrity_check", "replica", REP, "failed", 3)
            revent = replica_event(102, REP, "mark_damaged", "active", "damaged", 4, [damage["evidence_id"]])
            proofs.append(damage); revents.append(revent)
            r1["state"] = "damaged"; r1["state_event_id"] = revent["event_id"]; r1["state_changed_at"] = T(4)
            snapshot_refs = [damage["evidence_id"]]
    plan = fx.exit_plan()
    plan["old_unique_uses"] = [{"use": "legacy niche", "assessment": "absent_proven", "evidence_refs": [unique["evidence_id"]]}]
    plan["planned_replica_actions"] = [{"replica_id": REP, "action": "leave_in_place"}]
    events = [
        {"event_id": fx.uid("evt", 1), "resource_id": R_BASE, "occurred_at": "2026-12-30T00:00:00Z", "actor": {"type": "human", "identity": "owner"}, "action": "register_collection", "from_state": "not_in_retention", "to_state": "retained", "reason": "fixture"},
        {"event_id": fx.uid("evt", 2), "resource_id": R_BASE, "occurred_at": "2026-12-31T00:00:00Z", "actor": {"type": "automation", "identity": "watcher"}, "action": "open_assessment", "from_state": "retained", "to_state": "pending_assessment", "reason": "fixture"},
    ]
    enter = {"event_id": fx.uid("evt", 3), "resource_id": R_BASE, "occurred_at": fx.T0, "actor": {"type": "human", "identity": "owner"}, "action": "enter_pre_deletion", "from_state": "pending_assessment", "to_state": "pre_deletion", "reason": "fixture", "approval": {"approved_by": "owner", "approved_at": fx.T0, "decision": "approved", "note": "fixture"}, "retention_exit_plan_id": plan["retention_exit_plan_id"], "retention_exit_plan": plan}
    auth = {"event_id": fx.uid("evt", 4), "resource_id": R_BASE, "occurred_at": "2027-04-01T00:00:00Z", "actor": {"type": "human", "identity": "owner"}, "action": "authorize_retention_end", "from_state": "pre_deletion", "to_state": "pre_deletion", "reason": "fixture", "approval": {"approved_by": "owner", "approved_at": "2027-04-01T00:00:00Z", "decision": "approved", "note": "fixture"}, "retention_exit_plan_id": plan["retention_exit_plan_id"], "review_report_refs": [unique["evidence_id"]]}
    events += [enter, auth]
    end = {"event_id": fx.uid("evt", 5), "resource_id": R_BASE, "occurred_at": "2027-04-02T00:00:00Z", "actor": {"type": "human", "identity": "owner"}, "action": "end_retention", "from_state": "pre_deletion", "to_state": "retention_ended", "reason": "fixture", "retention_exit_plan_id": plan["retention_exit_plan_id"], "authorization_event_id": auth["event_id"], "closure_report_id": fx.OP2, "replica_outcomes": [{"replica_id": REP, "state": snapshot_state, "evidence_refs": snapshot_refs}]}
    events.append(end)
    if include_post_close_replica:
        newrep = fx.uid("rep", 250)
        newproof = proof(110, "integrity_check", "replica", newrep, "passed", 5)
        nevent = replica_event(110, newrep, "activate_verified", "not_recorded", "active", 6, [newproof["evidence_id"]])
        # Move discovery after closure.
        nevent["occurred_at"] = "2027-04-03T00:00:00Z"; nevent["recorded_at"] = "2027-04-03T00:00:00Z"
        newrecord = replica_record("active", nevent["event_id"]); newrecord.update({"replica_id": newrep, "created_at": "2027-04-03T00:00:00Z", "state_changed_at": "2027-04-03T00:00:00Z", "last_verified_at": "2027-04-03T00:00:00Z"})
        # Keep evidence before event but after old closure: proof timestamp is adjusted below.
        newproof["observed_at"] = "2027-04-03T00:00:00Z"; newproof["recorded_at"] = "2027-04-03T00:00:00Z"
        proofs.append(newproof); revents.append(nevent); replicas.append(newrecord)
    return events, {"buffer_days": 90, "authorization_valid_days": 7, "approvers": {"owner"}}, replicas, proofs, revents, {"unique": unique, "activate": activate}


class LifecycleEvidenceTests(unittest.TestCase):
    def test_valid_close_with_resolved_evidence_and_matching_snapshot(self):
        events, pol, reps, proofs, revents, _ = lifecycle_evidence_close()
        self.assertEqual(rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents), [])

    def test_removed_verified_cannot_use_nonempty_fake_or_wrong_evidence(self):
        events, pol, reps, proofs, revents, _ = lifecycle_evidence_close()
        events[-1]["replica_outcomes"] = [{"replica_id": REP, "state": "removed_verified", "evidence_refs": ["not-a-real-proof"]}]
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("missing" in e or "removal_confirmation" in e for e in errors))
        # An integrity proof is real and belongs to the replica, but cannot prove removal.
        events[-1]["replica_outcomes"][0]["evidence_refs"] = [proofs[1]["evidence_id"]]
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("removal_confirmation" in e or "evidence type" in e for e in errors))

    def test_wrong_owner_evidence_is_rejected(self):
        attack, pol, reps, proofs, revents, _ = lifecycle_evidence_close()
        attack[-1]["replica_outcomes"] = [{"replica_id": REP, "state": "removed_verified", "evidence_refs": [proofs[1]["evidence_id"]]}]
        wrong = copy.deepcopy(proofs[1]); wrong["evidence_type"] = "removal_confirmation"; wrong["outcome"] = "verified_absent"; wrong["subject_id"] = fx.uid("rep", 999)
        proofs = [proofs[0], wrong]
        errors = rules.validate_lifecycle(attack, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("subject" in e or "belong" in e or "confirmation" in e for e in errors))

    def test_unverified_cloud_removal_cannot_be_relabelled_verified(self):
        events, pol, reps, proofs, revents, _ = lifecycle_evidence_close()
        attempt = proof(120, "removal_attempt", "replica", REP, "unverified", 5)
        proofs.append(attempt)
        events[-1]["replica_outcomes"] = [{"replica_id": REP, "state": "removed_verified", "evidence_refs": [attempt["evidence_id"]]}]
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("removal_confirmation" in e or "removal_attempt" in e or "evidence type" in e for e in errors))

    def test_old_unique_use_absence_needs_explicit_proof_owned_by_resource(self):
        events, pol, reps, proofs, revents, known = lifecycle_evidence_close()
        events[2]["retention_exit_plan"]["old_unique_uses"] = [{"use": "legacy niche", "assessment": "not_found", "evidence_refs": []}]
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(errors)
        events[2]["retention_exit_plan"]["old_unique_uses"] = [{"use": "legacy niche", "assessment": "absent_proven", "evidence_refs": []}]
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("evidence" in e for e in errors))
        fake = copy.deepcopy(known["unique"]); fake["subject_id"] = R_CAND
        wrong_owner = [fake if p["evidence_id"] == fake["evidence_id"] else p for p in proofs]
        events[2]["retention_exit_plan"]["old_unique_uses"] = [{"use": "legacy niche", "assessment": "absent_proven", "evidence_refs": [fake["evidence_id"]]}]
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=wrong_owner, replica_events=revents)
        self.assertTrue(any("subject" in e or "belong" in e for e in errors))

    def test_snapshot_state_must_match_replica_history(self):
        events, pol, reps, proofs, revents, _ = lifecycle_evidence_close()
        events[-1]["replica_outcomes"] = [{"replica_id": REP, "state": "damaged", "evidence_refs": [proofs[1]["evidence_id"]]}]
        # Current history says active at closure; snapshot claims damaged.
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(any("history" in e or "project" in e or "snapshot" in e for e in errors))
        valid_events, pol, reps, valid_proofs, revents, _ = lifecycle_evidence_close(snapshot_state="damaged")
        self.assertEqual(rules.validate_lifecycle(valid_events, pol, reps, evidence_records=valid_proofs, replica_events=revents), [])

    def test_post_close_new_replica_is_appended_and_not_required_in_old_snapshot(self):
        events, pol, reps, proofs, revents, _ = lifecycle_evidence_close(include_post_close_replica=True)
        # Snapshot still contains only REP; the newly discovered replica is a later record.
        self.assertEqual(len(events[-1]["replica_outcomes"]), 1)
        self.assertEqual(rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents), [])
        self.assertEqual(rules.project_replica_state(revents, fx.uid("rep", 250)), "active")

    def test_legacy_empty_evidence_acceptance_regression(self):
        # Before round two the old validator accepted the legacy literal "absent"
        # with no evidence. The final contract must reject this counterexample.
        events, pol, reps, proofs, revents, _ = lifecycle_evidence_close()
        events[2]["retention_exit_plan"]["old_unique_uses"] = [{"use": "legacy niche", "assessment": "absent", "evidence_refs": []}]
        errors = rules.validate_lifecycle(events, pol, reps, evidence_records=proofs, replica_events=revents)
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)
