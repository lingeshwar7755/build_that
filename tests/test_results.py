"""Tests for verification result models and status computation."""

import json
import tempfile
import unittest
from pathlib import Path

from harnessguard.core.contracts import Assertion
from harnessguard.core.results import (
    AssertionResult,
    AssertionStatus,
    EvidenceRecord,
    VerificationResult,
    VerificationStatus,
)
from harnessguard.core.verifier import compute_overall_status, evaluate_assertion
from harnessguard.evidence.store import EvidenceStore


class TestResults(unittest.TestCase):
    def test_evaluate_nested_field_and_operators(self) -> None:
        data = {"base": {"ref": "main"}, "labels": ["bug", "urgent"], "draft": False}

        res_eq = evaluate_assertion(Assertion("base.ref", "equals", "main"), data)
        self.assertEqual(res_eq.status, AssertionStatus.PASSED)

        res_contains = evaluate_assertion(Assertion("labels", "contains", "bug"), data)
        self.assertEqual(res_contains.status, AssertionStatus.PASSED)

        res_false = evaluate_assertion(Assertion("draft", "is_false"), data)
        self.assertEqual(res_false.status, AssertionStatus.PASSED)

    def test_compute_overall_status_rules(self) -> None:
        passed = AssertionResult("title", "equals", "a", "a", AssertionStatus.PASSED, True)
        failed = AssertionResult("title", "equals", "a", "b", AssertionStatus.FAILED, True)
        unknown_req = AssertionResult("checks.status", "equals", "completed", "pending", AssertionStatus.UNKNOWN, True)
        unknown_opt = AssertionResult("checks.status", "equals", "completed", "pending", AssertionStatus.UNKNOWN, False)

        self.assertEqual(compute_overall_status([passed], "OK"), VerificationStatus.VERIFIED)
        self.assertEqual(compute_overall_status([passed, failed], "OK"), VerificationStatus.FAILED)
        self.assertEqual(compute_overall_status([passed, unknown_req], "OK"), VerificationStatus.UNKNOWN)
        self.assertEqual(compute_overall_status([passed, unknown_opt], "OK"), VerificationStatus.VERIFIED)
        self.assertEqual(compute_overall_status([], "NOT_FOUND"), VerificationStatus.FAILED)
        self.assertEqual(compute_overall_status([], "UNKNOWN"), VerificationStatus.UNKNOWN)

    def test_evidence_store_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = EvidenceStore(tmp)
            result = VerificationResult(
                verification_id="hg_test123",
                status=VerificationStatus.VERIFIED,
                provider="github",
                operation="issue.create",
                resource={"type": "issue", "number": 42},
                evidence=[
                    EvidenceRecord(
                        type="github_api_observation",
                        source="GET /repos/example/project/issues/42",
                        timestamp="2026-12-07T18:30:00Z",
                    )
                ],
            )
            saved_path = store.save(result)
            self.assertTrue(Path(saved_path).exists())
            loaded = store.load("hg_test123")
            self.assertEqual(loaded["status"], "VERIFIED")
            self.assertEqual(json.loads(result.to_json())["verification_id"], "hg_test123")


if __name__ == "__main__":
    unittest.main()
