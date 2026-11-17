"""Meaningful rejection checks for the interaction production contract."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("checker", ROOT / "tools/check_workbench_asset_contract.py")
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "assets/contracts/workbench_interactions_v1.json").read_text(encoding="utf-8"))

    def test_current_contract_is_pending_not_accepted(self):
        errors, pending = CHECKER.check_contract(self.data)
        self.assertEqual(errors, [])
        self.assertTrue(pending)

    def test_missing_right_pedal_is_rejected(self):
        self.data["interactions"]["bicycle"]["anchors"].remove("pedal_right")
        errors, _ = CHECKER.check_contract(self.data)
        self.assertTrue(any("pedal_right" in item for item in errors))

    def test_no_safe_exit_guard_is_rejected(self):
        self.data["interactions"]["bench"]["guards"] = []
        errors, _ = CHECKER.check_contract(self.data)
        self.assertTrue(any("standing_capsule" in item for item in errors))

    def test_unbounded_retry_is_rejected(self):
        self.data["retry_policy"]["max_targeted_attempts_per_issue_before_method_change"] = 999
        self.assertTrue(CHECKER.check_contract(self.data)[0])

    def test_walk_only_manifest_does_not_supply_interactions(self):
        errors, _ = CHECKER.check_manifest({"canvas": [576, 576], "anchor": [288, 501], "animations": {}}, ROOT)
        self.assertTrue(any("sit_down" in item for item in errors))
        self.assertTrue(any("pedal" in item for item in errors))

    def test_invalid_canvas_is_rejected(self):
        errors, _ = CHECKER.check_manifest({"canvas": [0, 512], "animations": {}}, ROOT)
        self.assertTrue(any("canvas" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
