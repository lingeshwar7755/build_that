"""Verification result models and three-state status definitions."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class VerificationStatus(str, Enum):
    """Overall verification outcome."""

    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"


class AssertionStatus(str, Enum):
    """Outcome of a single assertion."""

    PASSED = "PASSED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class AssertionResult:
    """Result of evaluating a single contract assertion."""

    field: str
    operator: str
    expected: Any
    observed: Any
    status: AssertionStatus
    required: bool = True
    message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass(frozen=True)
class EvidenceRecord:
    """Authoritative observation record captured during verification."""

    type: str
    source: str
    timestamp: str
    resource_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class VerificationResult:
    """Complete verification report for a task contract."""

    verification_id: str
    status: VerificationStatus
    provider: str
    operation: str
    resource: dict[str, Any]
    assertions: list[AssertionResult] = field(default_factory=list)
    evidence: list[EvidenceRecord] = field(default_factory=list)
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "verification_id": self.verification_id,
            "status": self.status.value,
            "provider": self.provider,
            "operation": self.operation,
            "resource": self.resource,
            "assertions": [a.to_dict() for a in self.assertions],
            "evidence": [e.to_dict() for e in self.evidence],
            "reason": self.reason,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)
