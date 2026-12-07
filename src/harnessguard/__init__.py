"""HarnessGuard: Independent verification for AI coding agents."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from harnessguard.core.contracts import ContractError, TaskContract
from harnessguard.core.results import (
    AssertionResult,
    AssertionStatus,
    EvidenceRecord,
    VerificationResult,
    VerificationStatus,
)
from harnessguard.core.verifier import Verifier
from harnessguard.evidence.store import EvidenceStore
from harnessguard.providers.github import GitHubProvider, HttpGetFn


class HarnessGuard:
    """High-level Python SDK for HarnessGuard."""

    def __init__(
        self,
        provider: str = "github",
        token: str | None = None,
        evidence_dir: str | Path | None = None,
        http_get: HttpGetFn | None = None,
    ) -> None:
        if provider != "github":
            raise ValueError(f"Unsupported provider '{provider}'. Only 'github' is supported in v0.1.")

        self._provider = GitHubProvider(token=token, http_get=http_get)
        self._store = EvidenceStore(evidence_dir) if evidence_dir else None
        self._verifier = Verifier(provider=self._provider, evidence_store=self._store)

    def verify(self, contract: TaskContract | dict[str, Any] | str | Path) -> VerificationResult:
        """Verify an agent task contract against external state."""
        return self._verifier.verify(contract)


__all__ = [
    "HarnessGuard",
    "ContractError",
    "TaskContract",
    "VerificationResult",
    "VerificationStatus",
    "AssertionResult",
    "AssertionStatus",
    "EvidenceRecord",
]
