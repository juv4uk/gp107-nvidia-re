from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from scripts.check_nvdriver_evidence_scope import validate_ledger, build_report

ROOT = Path(__file__).resolve().parents[1]
LEDGER_PATH = ROOT / "evidence" / "nvdriver-target-stage-ledger.json"


class NvdriverEvidenceScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))

    def test_repository_ledger_is_valid(self) -> None:
        self.assertEqual(validate_ledger(self.ledger), [])

    def test_external_passes_never_count_toward_target(self) -> None:
        report = build_report(self.ledger)
        self.assertEqual(report["target_pci_id"], "10de:1c82")
        self.assertFalse(report["external_witnesses_count_toward_target"])
        self.assertEqual(report["target_stages"]["level_0_offline"], "PASS")
        self.assertEqual(report["target_stages"]["level_1_first_open"], "NOT_RUN")
        self.assertEqual(report["target_stages"]["level_2_runtime"], "NOT_RUN")

    def test_level_zero_is_only_an_offline_rom_decode_witness(self) -> None:
        evidence = self.ledger["target_stages"][0]["evidence"]
        self.assertEqual(evidence["kind"], "offline-target")
        self.assertIn("does not exercise", evidence["scope"])

    def test_foreign_device_cannot_become_target_stage(self) -> None:
        changed = copy.deepcopy(self.ledger)
        changed["target_stages"][1]["pci_id"] = "10de:1cba"
        self.assertTrue(any("must match exact target" in p for p in validate_ledger(changed)))

    def test_external_device_cannot_be_listed_as_target_witness(self) -> None:
        changed = copy.deepcopy(self.ledger)
        changed["target_stages"][1]["status"] = "PASS"
        changed["target_stages"][1]["evidence"] = {
            "kind": "physical-target",
            "pci_id": "10de:1cb3",
            "url": "https://github.com/nvdriver/nvdriver/pull/1637",
            "scope": "Display/KMS run on a different board.",
        }
        problems = validate_ledger(changed)
        self.assertTrue(any("evidence PCI ID must equal 10de:1c82" in p for p in problems))

    def test_offline_witness_cannot_pass_first_open(self) -> None:
        changed = copy.deepcopy(self.ledger)
        changed["target_stages"][1]["status"] = "PASS"
        changed["target_stages"][1]["evidence"] = {
            "kind": "offline-target",
            "pci_id": "10de:1c82",
            "url": "https://example.invalid/offline-only",
            "scope": "Offline ROM parse only.",
        }
        self.assertTrue(any("requires kind=physical-target" in p for p in validate_ledger(changed)))

    def test_exact_target_offline_pass_requires_scoped_evidence(self) -> None:
        changed = copy.deepcopy(self.ledger)
        changed["target_stages"][0]["status"] = "PASS"
        changed["target_stages"][0]["evidence"] = {
            "kind": "offline-target",
            "pci_id": "10de:1c82",
            "url": "https://example.invalid/offline-witness",
            "scope": "Offline parser test only.",
        }
        self.assertEqual(validate_ledger(changed), [])

    def test_target_pass_without_evidence_is_rejected(self) -> None:
        changed = copy.deepcopy(self.ledger)
        changed["target_stages"][1]["status"] = "PASS"
        changed["target_stages"][1]["evidence"] = None
        self.assertTrue(any("requires an evidence object" in p for p in validate_ledger(changed)))

    def test_duplicate_or_missing_stage_is_rejected(self) -> None:
        changed = copy.deepcopy(self.ledger)
        changed["target_stages"][2]["name"] = "level_1_first_open"
        problems = validate_ledger(changed)
        self.assertTrue(any("duplicate stage names" in p for p in problems))
        self.assertTrue(any("missing: level_2_runtime" in p for p in problems))

    def test_external_target_alias_is_rejected(self) -> None:
        changed = copy.deepcopy(self.ledger)
        changed["external_witnesses"][0]["pci_id"] = "10de:1c82"
        self.assertTrue(any("external witness cannot use the exact target" in p
                            for p in validate_ledger(changed)))


if __name__ == "__main__":
    unittest.main()
