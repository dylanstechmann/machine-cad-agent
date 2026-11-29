import json
from pathlib import Path
import subprocess
import sys
import unittest

from scripts.audit_handoffs import FIXTURES, audit_custody


class CustodyTests(unittest.TestCase):
    def test_fixed_stories(self):
        for fixture, transfers in {
            "lab": [("sample_vessel", 4, 8), ("pipette_tip_box", 11, 14)],
            "field": [("farm_tote_label", 1, 3), ("equipment_asset_tag", 4, 6)],
        }.items():
            with self.subTest(fixture=fixture):
                script = Path(__file__).resolve().parents[1] / "scripts/audit_handoffs.py"
                report = json.loads(subprocess.check_output([sys.executable, script, fixture]))
                self.assertEqual(
                    [(t["object"], t["grasp_frame"], t["release_frame"]) for t in report["transfers"]],
                    transfers,
                )
                self.assertEqual(report["human_review_frame"], report["frame_count"] - 1)
                self.assertFalse(report["manufacturing_release"])

    def test_rejects_broken_custody(self):
        for index, fields in [
            (2, {"held_object": "equipment_asset_tag"}),
            (1, {"held_object": "unknown"}),
            (2, {"event": "grasp"}),
            (0, {"event": "release"}),
            (3, {"event": "release", "held_object": "farm_tote_label"}),
            (2, {"event": "human_review_required"}),
            (7, {"event": None}),
        ]:
            story = json.loads(FIXTURES["field"].read_bytes())
            story["frames"][index].update(fields)
            with self.subTest(index=index, fields=fields), self.assertRaises(ValueError):
                audit_custody(story)
