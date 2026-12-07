"""Core verification engine for HarnessGuard."""

from __future__ import annotations

import uuid
from typing import Any, Protocol

from harnessguard.core.contracts import Assertion, TaskContract, parse_contract
from harnessguard.core.results import (
    AssertionResult,
    AssertionStatus,
    EvidenceRecord,
    VerificationResult,
    VerificationStatus,
)


class ProviderObservation:
    """Normalized observation returned by a provider adapter."""

    def __init__(
        self,
        access_status: str,
        data: dict[str, Any] | None = None,
        resource_meta: dict[str, Any] | None = None,
        evidence: list[EvidenceRecord] | None = None,
        reason: str | None = None,
    ) -> None:
        # access_status: "OK" | "NOT_FOUND" | "UNKNOWN"
        self.access_status = access_status
        self.data = data or {}
        self.resource_meta = resource_meta or {}
        self.evidence = evidence or []
        self.reason = reason


class VerificationProvider(Protocol):
    """Protocol for read-only verification providers."""

    def observe(self, contract: TaskContract) -> ProviderObservation:
        ...


class EvidenceSink(Protocol):
    """Protocol for persisting verification results."""

    def save(self, result: VerificationResult) -> Any:
        ...


_MISSING = object()


def _get_nested_field(data: dict[str, Any], field_path: str) -> Any:
    """Resolve a dot-separated field path from a nested dictionary."""
    current: Any = data
    for part in field_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return _MISSING
    return current


def evaluate_assertion(assertion: Assertion, observed_data: dict[str, Any]) -> AssertionResult:
    """Evaluate a single assertion against observed provider data."""
    observed = _get_nested_field(observed_data, assertion.field)

    if observed is _MISSING:
        if assertion.operator == "exists":
            return AssertionResult(
                field=assertion.field,
                operator=assertion.operator,
                expected=assertion.expected,
                observed=None,
                status=AssertionStatus.FAILED,
                required=assertion.required,
                message=f"Field '{assertion.field}' is missing.",
            )
        return AssertionResult(
            field=assertion.field,
            operator=assertion.operator,
            expected=assertion.expected,
            observed=None,
            status=AssertionStatus.UNKNOWN,
            required=assertion.required,
            message=f"Field '{assertion.field}' was not present in observation.",
        )

    # Special handling for pending CI checks or explicit unknown state
    if assertion.field == "checks.status" and observed == "pending":
        return AssertionResult(
            field=assertion.field,
            operator=assertion.operator,
            expected=assertion.expected,
            observed=observed,
            status=AssertionStatus.UNKNOWN,
            required=assertion.required,
            message="CI checks are still pending.",
        )

    op = assertion.operator
    expected = assertion.expected
    passed = False

    if op == "equals":
        passed = observed == expected
    elif op == "not_equals":
        passed = observed != expected
    elif op == "contains":
        if isinstance(observed, (str, list, tuple, set, dict)):
            passed = expected in observed
    elif op == "in":
        if isinstance(expected, (list, tuple, set, dict, str)):
            passed = observed in expected
    elif op == "exists":
        passed = observed is not None
    elif op == "is_true":
        passed = observed is True
    elif op == "is_false":
        passed = observed is False

    return AssertionResult(
        field=assertion.field,
        operator=op,
        expected=expected,
        observed=observed,
        status=AssertionStatus.PASSED if passed else AssertionStatus.FAILED,
        required=assertion.required,
        message=None if passed else f"Expected {expected!r}, observed {observed!r}.",
    )


def compute_overall_status(
    assertion_results: list[AssertionResult], access_status: str
) -> VerificationStatus:
    """Compute overall VERIFIED / FAILED / UNKNOWN status."""
    if access_status == "UNKNOWN":
        return VerificationStatus.UNKNOWN
    if access_status == "NOT_FOUND":
        return VerificationStatus.FAILED

    for result in assertion_results:
        if result.required and result.status == AssertionStatus.FAILED:
            return VerificationStatus.FAILED

    for result in assertion_results:
        if result.required and result.status == AssertionStatus.UNKNOWN:
            return VerificationStatus.UNKNOWN

    return VerificationStatus.VERIFIED


class Verifier:
    """Executes contract verification against a read-only provider."""

    def __init__(
        self,
        provider: VerificationProvider,
        evidence_store: EvidenceSink | None = None,
    ) -> None:
        self.provider = provider
        self.evidence_store = evidence_store

    def verify(self, contract_source: TaskContract | dict[str, Any] | str) -> VerificationResult:
        contract = (
            contract_source
            if isinstance(contract_source, TaskContract)
            else parse_contract(contract_source)
        )
        observation = self.provider.observe(contract)

        assertion_results: list[AssertionResult] = []
        if observation.access_status == "OK":
            assertion_results = [
                evaluate_assertion(a, observation.data) for a in contract.assertions
            ]

        status = compute_overall_status(assertion_results, observation.access_status)
        verification_id = f"hg_{uuid.uuid4().hex[:10]}"

        result = VerificationResult(
            verification_id=verification_id,
            status=status,
            provider=contract.provider,
            operation=contract.operation,
            resource=observation.resource_meta,
            assertions=assertion_results,
            evidence=observation.evidence,
            reason=observation.reason,
        )

        if self.evidence_store is not None:
            self.evidence_store.save(result)

        return result
