"""Tests for GitHub verification engine using deterministic API fixtures."""

import unittest
from typing import Any

from harnessguard import AssertionStatus, HarnessGuard, VerificationStatus


def make_mock_http(routes: dict[str, tuple[int, dict[str, Any] | None, str | None]]):
    def _http_get(url: str, headers: dict[str, str]):
        for suffix, response in routes.items():
            if url.endswith(suffix):
                return response
        return 404, {"message": "Not Found"}, "Not Found"

    return _http_get


class TestGitHubVerification(unittest.TestCase):
    def test_correct_issue_created_verified(self) -> None:
        http_get = make_mock_http(
            {
                "/repos/example/project/issues/42": (
                    200,
                    {
                        "id": 9001,
                        "number": 42,
                        "title": "Fix login bug",
                        "state": "open",
                        "html_url": "https://github.com/example/project/issues/42",
                        "labels": [{"name": "bug"}],
                    },
                    None,
                )
            }
        )
        guard = HarnessGuard(provider="github", token="test-token", http_get=http_get)
        result = guard.verify(
            {
                "operation": "issue.create",
                "target": {"owner": "example", "repo": "project"},
                "resource": {"number": 42},
                "assertions": [
                    {"field": "title", "operator": "equals", "expected": "Fix login bug"},
                    {"field": "state", "operator": "equals", "expected": "open"},
                    {"field": "labels", "operator": "contains", "expected": "bug"},
                ],
            }
        )
        self.assertEqual(result.status, VerificationStatus.VERIFIED)
        self.assertEqual(len(result.evidence), 1)

    def test_wrong_issue_title_failed(self) -> None:
        http_get = make_mock_http(
            {
                "/repos/example/project/issues/42": (
                    200,
                    {"id": 9001, "number": 42, "title": "Different title", "state": "open"},
                    None,
                )
            }
        )
        guard = HarnessGuard(provider="github", token="test-token", http_get=http_get)
        result = guard.verify(
            {
                "operation": "issue.create",
                "target": {"owner": "example", "repo": "project"},
                "resource": {"number": 42},
                "assertions": [
                    {"field": "title", "operator": "equals", "expected": "Fix login bug"}
                ],
            }
        )
        self.assertEqual(result.status, VerificationStatus.FAILED)

    def test_resource_not_found_with_confirmed_repo_access_failed(self) -> None:
        http_get = make_mock_http(
            {
                "/repos/example/project/issues/999": (404, {"message": "Not Found"}, "Not Found"),
                "/repos/example/project": (200, {"id": 1, "full_name": "example/project"}, None),
            }
        )
        guard = HarnessGuard(provider="github", token="test-token", http_get=http_get)
        result = guard.verify(
            {
                "operation": "issue.create",
                "target": {"owner": "example", "repo": "project"},
                "resource": {"number": 999},
                "assertions": [],
            }
        )
        self.assertEqual(result.status, VerificationStatus.FAILED)

    def test_private_repo_inaccessible_unknown(self) -> None:
        http_get = make_mock_http(
            {
                "/repos/private/secret/issues/1": (404, {"message": "Not Found"}, "Not Found"),
                "/repos/private/secret": (404, {"message": "Not Found"}, "Not Found"),
            }
        )
        guard = HarnessGuard(provider="github", token="test-token", http_get=http_get)
        result = guard.verify(
            {
                "operation": "issue.create",
                "target": {"owner": "private", "repo": "secret"},
                "resource": {"number": 1},
                "assertions": [],
            }
        )
        self.assertEqual(result.status, VerificationStatus.UNKNOWN)

    def test_rate_limited_unknown(self) -> None:
        http_get = make_mock_http(
            {
                "/repos/example/project/issues/42": (
                    403,
                    {"message": "API rate limit exceeded"},
                    "API rate limit exceeded",
                )
            }
        )
        guard = HarnessGuard(provider="github", token="test-token", http_get=http_get)
        result = guard.verify(
            {
                "operation": "issue.create",
                "target": {"owner": "example", "repo": "project"},
                "resource": {"number": 42},
                "assertions": [],
            }
        )
        self.assertEqual(result.status, VerificationStatus.UNKNOWN)

    def test_pr_wrong_base_branch_failed(self) -> None:
        http_get = make_mock_http(
            {
                "/repos/example/project/pulls/10": (
                    200,
                    {
                        "id": 500,
                        "number": 10,
                        "state": "open",
                        "base": {"ref": "develop"},
                        "head": {"ref": "feat/auth", "sha": "abc123"},
                        "html_url": "https://github.com/example/project/pull/10",
                    },
                    None,
                )
            }
        )
        guard = HarnessGuard(provider="github", token="test-token", http_get=http_get)
        result = guard.verify(
            {
                "operation": "pr.create",
                "target": {"owner": "example", "repo": "project"},
                "resource": {"number": 10},
                "assertions": [
                    {"field": "base.ref", "operator": "equals", "expected": "main"}
                ],
            }
        )
        self.assertEqual(result.status, VerificationStatus.FAILED)

    def test_pr_ci_checks_pending_unknown(self) -> None:
        http_get = make_mock_http(
            {
                "/repos/example/project/pulls/10": (
                    200,
                    {
                        "id": 500,
                        "number": 10,
                        "state": "open",
                        "base": {"ref": "main"},
                        "head": {"ref": "feat/auth", "sha": "abc123"},
                        "html_url": "https://github.com/example/project/pull/10",
                    },
                    None,
                ),
                "/repos/example/project/commits/abc123/check-runs": (
                    200,
                    {
                        "total_count": 1,
                        "check_runs": [{"name": "ci", "status": "in_progress", "conclusion": None}],
                    },
                    None,
                ),
            }
        )
        guard = HarnessGuard(provider="github", token="test-token", http_get=http_get)
        result = guard.verify(
            {
                "operation": "pr.create",
                "target": {"owner": "example", "repo": "project"},
                "resource": {"number": 10},
                "assertions": [
                    {"field": "base.ref", "operator": "equals", "expected": "main"},
                    {"field": "checks.status", "operator": "equals", "expected": "completed"},
                ],
            }
        )
        self.assertEqual(result.status, VerificationStatus.UNKNOWN)
        self.assertEqual(result.assertions[0].status, AssertionStatus.PASSED)
        self.assertEqual(result.assertions[1].status, AssertionStatus.UNKNOWN)


if __name__ == "__main__":
    unittest.main()
