"""Local evidence store for HarnessGuard verification results."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from harnessguard.core.results import VerificationResult


class EvidenceStore:
    """Stores verification results and evidence locally as JSON files."""

    def __init__(self, base_dir: str | Path = ".harnessguard/evidence") -> None:
        self.base_dir = Path(base_dir)

    def save(self, result: VerificationResult) -> Path:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        path = self.base_dir / f"{result.verification_id}.json"
        path.write_text(result.to_json(indent=2), encoding="utf-8")
        return path

    def load(self, verification_id: str) -> dict[str, Any]:
        path = self.base_dir / f"{verification_id}.json"
        if not path.exists():
            raise FileNotFoundError(f"Evidence record not found: {verification_id}")
        return json.loads(path.read_text(encoding="utf-8"))
