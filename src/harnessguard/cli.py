"""Command-line interface for HarnessGuard."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from harnessguard import HarnessGuard, VerificationStatus
from harnessguard.core.contracts import ContractError
from harnessguard.ui.server import serve_ui


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="harnessguard",
        description="Independent verification for AI coding agents.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    verify_parser = subparsers.add_parser(
        "verify",
        help="Verify a task contract JSON file against external state.",
    )
    verify_parser.add_argument("contract", help="Path to the task contract JSON file.")
    verify_parser.add_argument(
        "--token",
        default=None,
        help="Read-only GitHub token (defaults to env or gh auth token).",
    )
    verify_parser.add_argument(
        "--evidence-dir",
        default=None,
        help="Directory to store local evidence JSON files.",
    )
    verify_parser.add_argument(
        "--json",
        action="store_true",
        help="Output full verification result as JSON.",
    )

    ui_parser = subparsers.add_parser(
        "ui",
        help="Start the local web UI to view verification results and evidence.",
    )
    ui_parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="Port to bind the local UI server (default: 8765).",
    )
    ui_parser.add_argument(
        "--evidence-dir",
        default=".harnessguard/evidence",
        help="Directory containing saved evidence JSON files.",
    )
    ui_parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the browser.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "verify":
        try:
            guard = HarnessGuard(
                provider="github",
                token=args.token,
                evidence_dir=args.evidence_dir,
            )
            result = guard.verify(args.contract)
        except (ContractError, ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        if args.json:
            print(result.to_json())
        else:
            print(f"Verification ID: {result.verification_id}")
            print(f"Status: {result.status.value}")
            if result.reason:
                print(f"Reason: {result.reason}")
            for assertion in result.assertions:
                print(
                    f"  - [{assertion.status.value}] {assertion.field} "
                    f"({assertion.operator} {assertion.expected!r}) -> observed {assertion.observed!r}"
                )

        if result.status == VerificationStatus.VERIFIED:
            return 0
        if result.status == VerificationStatus.FAILED:
            return 1
        return 2

    if args.command == "ui":
        serve_ui(
            port=args.port,
            evidence_dir=args.evidence_dir,
            open_browser=not args.no_browser,
        )
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
