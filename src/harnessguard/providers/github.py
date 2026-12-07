"""Read-only GitHub API verification provider."""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable

from harnessguard.core.contracts import TaskContract
from harnessguard.core.results import EvidenceRecord
from harnessguard.core.verifier import ProviderObservation


HttpGetFn = Callable[[str, dict[str, str]], tuple[int, dict[str, Any] | None, str | None]]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_github_token(explicit_token: str | None = None) -> str | None:
    """Resolve a read-only GitHub token from argument, env, or gh CLI."""
    if explicit_token:
        return explicit_token
    for env_var in ("HARNESSGUARD_GITHUB_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_var)
        if val:
            return val.strip()
    try:
        proc = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def default_http_get(
    url: str, headers: dict[str, str]
) -> tuple[int, dict[str, Any] | None, str | None]:
    """Perform a standard library HTTP GET returning (status_code, json_body, error_msg)."""
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}, None
    except urllib.error.HTTPError as exc:
        body_text = ""
        try:
            body_text = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(body_text) if body_text else None
        except Exception:
            parsed = None
        return exc.code, parsed, body_text or str(exc)
    except urllib.error.URLError as exc:
        return 0, None, f"Network error: {exc.reason}"
    except Exception as exc:
        return 0, None, f"Unexpected error: {exc}"


class GitHubProvider:
    """Read-only GitHub verification adapter."""

    def __init__(
        self,
        token: str | None = None,
        api_base: str = "https://api.github.com",
        http_get: HttpGetFn | None = None,
    ) -> None:
        self._token = resolve_github_token(token)
        self.api_base = api_base.rstrip("/")
        self._http_get = http_get or default_http_get

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "harnessguard/0.1.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _confirm_repo_access(self, owner: str, repo: str) -> bool:
        """Check whether the repository itself is accessible."""
        url = f"{self.api_base}/repos/{owner}/{repo}"
        status, _, _ = self._http_get(url, self._headers())
        return status == 200

    def observe(self, contract: TaskContract) -> ProviderObservation:
        owner = contract.target.owner
        repo = contract.target.repo
        op = contract.operation.lower()

        if op.startswith("issue"):
            return self._observe_issue(owner, repo, contract)
        if op.startswith("pr") or op.startswith("pull_request"):
            return self._observe_pr(owner, repo, contract)

        return ProviderObservation(
            access_status="UNKNOWN",
            reason=f"Unsupported GitHub operation '{contract.operation}'.",
        )

    def _handle_error_status(
        self, status: int, owner: str, repo: str, resource_desc: str, err_msg: str | None
    ) -> ProviderObservation:
        if status == 404:
            if self._confirm_repo_access(owner, repo):
                return ProviderObservation(
                    access_status="NOT_FOUND",
                    reason=f"{resource_desc} does not exist in {owner}/{repo} (repository access confirmed).",
                )
            return ProviderObservation(
                access_status="UNKNOWN",
                reason=f"404 returned for {resource_desc} and repository {owner}/{repo} is inaccessible or private.",
            )
        if status in (401, 403):
            return ProviderObservation(
                access_status="UNKNOWN",
                reason=f"GitHub API authentication/permission or rate-limit error ({status}): {err_msg or 'forbidden'}",
            )
        return ProviderObservation(
            access_status="UNKNOWN",
            reason=f"GitHub API error ({status}): {err_msg or 'request failed'}",
        )

    def _observe_issue(
        self, owner: str, repo: str, contract: TaskContract
    ) -> ProviderObservation:
        number = contract.resource.number
        if number is None:
            return ProviderObservation(
                access_status="UNKNOWN",
                reason="Issue verification requires 'resource.number'.",
            )

        url = f"{self.api_base}/repos/{owner}/{repo}/issues/{number}"
        status, body, err = self._http_get(url, self._headers())
        if status != 200 or not isinstance(body, dict):
            return self._handle_error_status(status, owner, repo, f"Issue #{number}", err)

        normalized = dict(body)
        normalized["labels"] = [
            lbl["name"] for lbl in body.get("labels", []) if isinstance(lbl, dict) and "name" in lbl
        ]

        evidence = [
            EvidenceRecord(
                type="github_api_observation",
                source=f"GET /repos/{owner}/{repo}/issues/{number}",
                timestamp=_utc_now_iso(),
                resource_id=str(body.get("id", number)),
                details={"html_url": body.get("html_url"), "state": body.get("state")},
            )
        ]

        return ProviderObservation(
            access_status="OK",
            data=normalized,
            resource_meta={
                "type": "issue",
                "number": number,
                "url": body.get("html_url"),
            },
            evidence=evidence,
        )

    def _observe_pr(
        self, owner: str, repo: str, contract: TaskContract
    ) -> ProviderObservation:
        number = contract.resource.number
        if number is None:
            return ProviderObservation(
                access_status="UNKNOWN",
                reason="Pull request verification requires 'resource.number'.",
            )

        url = f"{self.api_base}/repos/{owner}/{repo}/pulls/{number}"
        status, body, err = self._http_get(url, self._headers())
        if status != 200 or not isinstance(body, dict):
            return self._handle_error_status(status, owner, repo, f"Pull request #{number}", err)

        normalized = dict(body)
        normalized["labels"] = [
            lbl["name"] for lbl in body.get("labels", []) if isinstance(lbl, dict) and "name" in lbl
        ]

        evidence = [
            EvidenceRecord(
                type="github_api_observation",
                source=f"GET /repos/{owner}/{repo}/pulls/{number}",
                timestamp=_utc_now_iso(),
                resource_id=str(body.get("id", number)),
                details={"html_url": body.get("html_url"), "state": body.get("state")},
            )
        ]

        # Fetch CI check-runs if head sha is available and any assertion references checks
        needs_checks = any(a.field.startswith("checks.") for a in contract.assertions)
        head_sha = (body.get("head") or {}).get("sha")
        if needs_checks and head_sha:
            checks_url = f"{self.api_base}/repos/{owner}/{repo}/commits/{head_sha}/check-runs"
            c_status, c_body, _ = self._http_get(checks_url, self._headers())
            if c_status == 200 and isinstance(c_body, dict):
                runs = c_body.get("check_runs", [])
                if not runs:
                    normalized["checks"] = {"status": "pending", "conclusion": None, "total": 0}
                elif any(r.get("status") != "completed" for r in runs):
                    normalized["checks"] = {"status": "pending", "conclusion": None, "total": len(runs)}
                else:
                    conclusions = {r.get("conclusion") for r in runs}
                    overall_conclusion = "success" if conclusions == {"success"} else "failure"
                    normalized["checks"] = {
                        "status": "completed",
                        "conclusion": overall_conclusion,
                        "total": len(runs),
                    }
                evidence.append(
                    EvidenceRecord(
                        type="github_api_observation",
                        source=f"GET /repos/{owner}/{repo}/commits/{head_sha}/check-runs",
                        timestamp=_utc_now_iso(),
                        resource_id=head_sha,
                        details={"total_count": c_body.get("total_count", len(runs))},
                    )
                )

        return ProviderObservation(
            access_status="OK",
            data=normalized,
            resource_meta={
                "type": "pull_request",
                "number": number,
                "url": body.get("html_url"),
            },
            evidence=evidence,
        )
