"""Tests for task contract parsing and validation."""

import unittest
from pathlib import Path

from harnessguard.core.contracts import ContractError, parse_contract


class TestContracts(unittest.TestCase):
    def test_parse_dict_contract(self) -> None:
        contract = parse_contract(
            {
                "operation": "issue.create",
                "target": {"owner": "example", "repo": "project"},
                "resource": {"number": 42},
                "assertions": [
                    {"field": "title", "operator": "equals", "expected": "Fix bug"}
                ],
            }
        )
        self.assertEqual(contract.provider, "github")
        self.assertEqual(contract.operation, "issue.create")
        self.assertEqual(contract.target.owner, "example")
        self.assertEqual(contract.resource.number, 42)
        self.assertEqual(len(contract.assertions), 1)

    def test_parse_example_file(self) -> None:
        example_path = Path(__file__).resolve().parents[1] / "examples" / "create-issue.json"
        contract = parse_contract(example_path)
        self.assertEqual(contract.operation, "issue.create")
        self.assertEqual(contract.resource.number, 42)

    def test_invalid_operator_raises(self) -> None:
        with self.assertRaises(ContractError):
            parse_contract(
                {
                    "operation": "issue.create",
                    "target": {"owner": "example", "repo": "project"},
                    "resource": {"number": 1},
                    "assertions": [
                        {"field": "title", "operator": "regex_magic", "expected": "x"}
                    ],
                }
            )

    def test_missing_target_raises(self) -> None:
        with self.assertRaises(ContractError):
            parse_contract({"operation": "issue.create", "resource": {"number": 1}})


if __name__ == "__main__":
    unittest.main()
