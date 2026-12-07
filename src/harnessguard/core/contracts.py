"""Task contract models and parser for HarnessGuard."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


SUPPORTED_OPERATORS = frozenset(
    {"equals", "not_equals", "contains", "in", "exists", "is_true", "is_false"}
)


class ContractError(ValueError):
    """Raised when a task contract is invalid or cannot be parsed."""


@dataclass(frozen=True)
class Assertion:
    """A single postcondition assertion on an observed resource."""

    field: str
    operator: str = "equals"
    expected: Any = None
    required: bool = True

    def __post_init__(self) -> None:
        if not self.field or not isinstance(self.field, str):
            raise ContractError("Assertion 'field' must be a non-empty string.")
        if self.operator not in SUPPORTED_OPERATORS:
            raise ContractError(
                f"Unsupported operator '{self.operator}'. "
                f"Supported: {sorted(SUPPORTED_OPERATORS)}"
            )


@dataclass(frozen=True)
class Target:
    """Target repository or system scope."""

    owner: str
    repo: str

    def __post_init__(self) -> None:
        if not self.owner or not self.repo:
            raise ContractError("Target 'owner' and 'repo' must be non-empty.")


@dataclass(frozen=True)
class Resource:
    """Target resource identifier."""

    type: str | None = None
    number: int | None = None
    ref: str | None = None


@dataclass(frozen=True)
class TaskContract:
    """Contract defining what an AI agent is expected to have accomplished."""

    operation: str
    target: Target
    resource: Resource
    assertions: list[Assertion] = field(default_factory=list)
    provider: str = "github"
    version: str = "0.1"

    def __post_init__(self) -> None:
        if not self.operation or not isinstance(self.operation, str):
            raise ContractError("Contract 'operation' must be a non-empty string.")
        if not self.provider or not isinstance(self.provider, str):
            raise ContractError("Contract 'provider' must be a non-empty string.")


def parse_contract(source: dict[str, Any] | str | Path) -> TaskContract:
    """Parse a TaskContract from a dict, JSON string, or file path."""
    if isinstance(source, Path):
        data = json.loads(source.read_text(encoding="utf-8"))
    elif isinstance(source, str):
        stripped = source.strip()
        if stripped.startswith("{"):
            data = json.loads(stripped)
        else:
            path = Path(source)
            if not path.exists():
                raise ContractError(f"Contract file not found: {source}")
            data = json.loads(path.read_text(encoding="utf-8"))
    elif isinstance(source, dict):
        data = source
    else:
        raise ContractError(f"Unsupported contract source type: {type(source).__name__}")

    if not isinstance(data, dict):
        raise ContractError("Contract JSON root must be an object.")

    # Support wrapped {"contract": {...}} payload as well as flat contract dict.
    if "contract" in data and isinstance(data["contract"], dict) and "operation" not in data:
        data = data["contract"]

    target_raw = data.get("target")
    if not isinstance(target_raw, dict):
        raise ContractError("Contract 'target' must be an object with 'owner' and 'repo'.")

    resource_raw = data.get("resource") or {}
    if not isinstance(resource_raw, dict):
        raise ContractError("Contract 'resource' must be an object.")

    assertions_raw = data.get("assertions") or []
    if not isinstance(assertions_raw, list):
        raise ContractError("Contract 'assertions' must be a list.")

    assertions = [
        Assertion(
            field=item["field"],
            operator=item.get("operator", "equals"),
            expected=item.get("expected"),
            required=bool(item.get("required", True)),
        )
        for item in assertions_raw
    ]

    return TaskContract(
        version=str(data.get("version", "0.1")),
        provider=str(data.get("provider", "github")),
        operation=data.get("operation", ""),
        target=Target(
            owner=str(target_raw.get("owner", "")),
            repo=str(target_raw.get("repo", "")),
        ),
        resource=Resource(
            type=resource_raw.get("type"),
            number=resource_raw.get("number"),
            ref=resource_raw.get("ref"),
        ),
        assertions=assertions,
    )
