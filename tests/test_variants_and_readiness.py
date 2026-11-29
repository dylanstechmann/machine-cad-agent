"""Tests for comparative task variants and fabrication readiness packet export."""

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.audit_handoffs import (
    FIXTURES,
    VARIANT_COMPARISON_FIXTURE,
    audit_variant_comparison,
)
from scripts.export_readiness_packet import (
    HARDWARE_MEASUREMENT_FIELDS,
    build_readiness_packet,
)


ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = ROOT / "scripts/audit_handoffs.py"
READINESS_SCRIPT = ROOT / "scripts/export_readiness_packet.py"
PINNED_FIELD_SHA256 = "828b2733913e262f2994d97b2a70a675db85068d73533fc805cfb7b746fc0336"


class VariantComparisonTests(unittest.TestCase):
    def test_pinned_field_fixture_sha256_unchanged(self):
        raw = FIXTURES["field"].read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINNED_FIELD_SHA256)

    def test_existing_lab_and_field_outputs_unchanged(self):
        expected_lab = {
            "evidence": "storyboard declarations only",
            "fixture": "lab",
            "frame_count": 16,
            "human_review_frame": 15,
            "manufacturing_release": False,
            "schema": "pocket-pal-symbolic-custody/1",
            "source_sha256": hashlib.sha256(FIXTURES["lab"].read_bytes()).hexdigest(),
            "transfers": [
                {"grasp_frame": 4, "intended_arm": "right_arm", "object": "sample_vessel", "release_frame": 8},
                {"grasp_frame": 11, "intended_arm": "left_arm", "object": "pipette_tip_box", "release_frame": 14},
            ],
        }
        expected_field = {
            "evidence": "storyboard declarations only",
            "fixture": "field",
            "frame_count": 8,
            "human_review_frame": 7,
            "manufacturing_release": False,
            "schema": "pocket-pal-symbolic-custody/1",
            "source_sha256": PINNED_FIELD_SHA256,
            "transfers": [
                {"grasp_frame": 1, "intended_arm": "left_arm", "object": "farm_tote_label", "release_frame": 3},
                {"grasp_frame": 4, "intended_arm": "right_arm", "object": "equipment_asset_tag", "release_frame": 6},
            ],
        }
        lab_out = json.loads(subprocess.check_output([sys.executable, str(AUDIT_SCRIPT), "lab"]))
        field_out = json.loads(subprocess.check_output([sys.executable, str(AUDIT_SCRIPT), "field"]))
        self.assertEqual(lab_out, expected_lab)
        self.assertEqual(field_out, expected_field)

    def test_variants_cli_and_deterministic_scorecard(self):
        raw_fixture = VARIANT_COMPARISON_FIXTURE.read_bytes()
        self.assertNotIn(b"\r\n", raw_fixture)
        expected_sha = hashlib.sha256(raw_fixture).hexdigest()

        out_a = subprocess.check_output([sys.executable, str(AUDIT_SCRIPT), "variants"]).decode("utf-8")
        out_b = subprocess.check_output([sys.executable, str(AUDIT_SCRIPT), "variants"]).decode("utf-8")
        self.assertEqual(out_a, out_b)

        alias_out = json.loads(
            subprocess.check_output([sys.executable, str(AUDIT_SCRIPT), "compare-variants"])
        )
        scorecard = json.loads(out_a)
        self.assertEqual(scorecard["schema"], "pocket-pal-variant-scorecard/1")
        self.assertEqual(alias_out["schema"], "pocket-pal-variant-scorecard/1")
        self.assertEqual(scorecard["source_sha256"], expected_sha)
        self.assertEqual(alias_out["source_sha256"], expected_sha)
        self.assertIs(scorecard["concept_only"], True)
        self.assertIs(scorecard["manufacturing_release"], False)
        self.assertIs(scorecard["physical_operation_authorized"], False)
        self.assertIs(scorecard["physics_validated"], False)
        self.assertIs(scorecard["measured_capability"], False)
        self.assertEqual(scorecard["checked_poses"], 0)
        self.assertEqual(scorecard["shared_objects"], ["farm_tote_label", "inert_lab_carrier"])

        self.assertEqual(
            [row["variant_id"] for row in scorecard["variants"]],
            ["manual_fixture", "stationary_arm", "pocket_pal_humanoid"],
        )
        for row in scorecard["variants"]:
            self.assertIs(row["custody_valid"], True)
            self.assertEqual(row["completed_handoffs"], 2)
            self.assertEqual(row["missing_receipts"], 0)
            self.assertEqual(row["checked_poses"], 0)
            self.assertIs(row["physics_validated"], False)
            self.assertIs(row["measured_capability"], False)
            self.assertIs(row["manufacturing_release"], False)
            self.assertGreaterEqual(row["supervisor_interventions"], 1)

        summary = scorecard["summary"]
        self.assertEqual(summary["completed_handoffs"], 6)
        self.assertEqual(summary["missing_receipts"], 0)
        self.assertEqual(summary["supervisor_interventions"], 4)
        self.assertIs(summary["custody_valid"], True)
        self.assertEqual(summary["checked_poses"], 0)
        self.assertIs(summary["manufacturing_release"], False)

    def test_variants_rejects_tampered_custody_and_readiness(self):
        base = json.loads(VARIANT_COMPARISON_FIXTURE.read_bytes())

        # Missing release before end / review while still holding an object.
        missing_release = copy.deepcopy(base)
        missing_release["variants"][1]["frames"][6] = {
            "index": 6, "event": None, "held_object": "inert_lab_carrier"
        }
        with self.assertRaises(ValueError):
            audit_variant_comparison(missing_release)

        # Missing final human review event.
        missing_review = copy.deepcopy(base)
        missing_review["variants"][2]["frames"][-1]["event"] = None
        with self.assertRaises(ValueError):
            audit_variant_comparison(missing_review)

        # Double grasp without intermediate release.
        double_grasp = copy.deepcopy(base)
        double_grasp["variants"][0]["frames"][2] = {
            "index": 2, "event": "grasp", "held_object": "inert_lab_carrier"
        }
        with self.assertRaises(ValueError):
            audit_variant_comparison(double_grasp)

        # Refuses non-zero checked_poses or true manufacturing_release.
        bad_release = copy.deepcopy(base)
        bad_release["physical_readiness"]["manufacturing_release"] = True
        with self.assertRaises(ValueError):
            audit_variant_comparison(bad_release)

        bad_poses = copy.deepcopy(base)
        bad_poses["variants"][2]["evidence"]["checked_poses"] = 1
        with self.assertRaises(ValueError):
            audit_variant_comparison(bad_poses)

    def test_variants_records_missing_receipt_when_shared_object_omitted(self):
        bundle = json.loads(VARIANT_COMPARISON_FIXTURE.read_bytes())
        # Keep custody valid on stationary_arm, but omit inert_lab_carrier transfer.
        bundle["variants"][1]["frames"] = [
            {"index": 0, "event": None, "held_object": None},
            {"index": 1, "event": "grasp", "held_object": "farm_tote_label"},
            {"index": 2, "event": "release", "held_object": None},
            {"index": 3, "event": "human_review_required", "held_object": None},
        ]
        scorecard = audit_variant_comparison(bundle)
        stationary = next(v for v in scorecard["variants"] if v["variant_id"] == "stationary_arm")
        self.assertEqual(stationary["completed_handoffs"], 1)
        self.assertEqual(stationary["missing_receipts"], 1)
        self.assertEqual(stationary["missing_objects"], ["inert_lab_carrier"])
        self.assertIs(scorecard["all_custody_valid"], False)
        self.assertEqual(scorecard["summary"]["missing_receipts"], 1)
        self.assertIs(scorecard["manufacturing_release"], False)


class ReadinessPacketTests(unittest.TestCase):
    def test_cli_determinism_and_source_pins(self):
        out_a = subprocess.check_output([sys.executable, str(READINESS_SCRIPT)]).decode("utf-8")
        out_b = subprocess.check_output([sys.executable, str(READINESS_SCRIPT)]).decode("utf-8")
        self.assertEqual(out_a, out_b)

        packet = json.loads(out_a)
        self.assertEqual(packet["schema"], "pocket-pal-readiness-packet/1")
        self.assertIs(packet["concept_only"], True)
        self.assertIs(packet["manufacturing_release"], False)
        self.assertIs(packet["physical_operation_authorized"], False)
        self.assertEqual(packet["checked_poses_field_and_lab"], 0)
        self.assertEqual(
            packet["gates"],
            {
                "manufacturing_release": False,
                "physical_operation_authorized": False,
                "checked_poses_field_and_lab": 0,
            },
        )

        # Verify source SHA-256 pins match actual files on disk.
        for key, rel in {
            "pocket_pal_json": "configs/pocket_pal.json",
            "hardware_reference_json": "configs/hardware_reference.json",
            "lab_ops_task_json": "docs/assets/lab-ops-task.json",
            "field_inventory_handoff_json": "examples/field-inventory-handoff.json",
            "variant_comparison_inert_transfer_json": "examples/variant-comparison-inert-transfer.json",
        }.items():
            expected_sha = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
            self.assertEqual(packet["source_pins"][key]["sha256"], expected_sha)
        self.assertEqual(
            packet["source_pins"]["field_inventory_handoff_json"]["sha256"],
            PINNED_FIELD_SHA256,
        )

    def test_every_null_hardware_reference_measurement_is_missing(self):
        hw_ref = json.loads((ROOT / "configs/hardware_reference.json").read_bytes())
        packet = build_readiness_packet(ROOT)
        groups = packet["hardware_reference_status"]["groups"]

        expected_null_count = 0
        for group_name, tracked_fields in HARDWARE_MEASUREMENT_FIELDS.items():
            group_src = hw_ref[group_name]
            group_out = groups[group_name]
            self.assertEqual(group_out["measured_count"], 0)
            self.assertEqual(group_out["measured_fields"], [])
            for field in tracked_fields:
                value = group_src[field]
                entry = group_out["fields"][field]
                self.assertEqual(entry["value"], value)
                if value is None:
                    expected_null_count += 1
                    self.assertEqual(entry["status"], "missing")
                    self.assertIn(field, group_out["missing_fields"])
                else:
                    self.assertNotEqual(entry["status"], "measured")
                    self.assertIn(field, group_out["reference_only_fields"])

        self.assertEqual(packet["hardware_reference_status"]["summary"]["missing_count"], expected_null_count)
        self.assertEqual(packet["hardware_reference_status"]["summary"]["measured_count"], 0)
        self.assertGreater(expected_null_count, 0)

    def test_stage_blockers_and_oce_concept_links(self):
        packet = build_readiness_packet(ROOT)
        categories = {b["category"] for b in packet["stage_1_to_3_blockers"]}
        self.assertEqual(
            categories,
            {
                "owned_product_fit_measurements",
                "actuator_torque_thermal_backlash",
                "structural_fea_and_fastener_tolerances",
                "balance_and_contact_whole_body_simulation",
                "protective_functions_and_measured_stopping",
                "independent_drawing_review",
            },
        )
        self.assertTrue(all(b["status"] == "blocking" for b in packet["stage_1_to_3_blockers"]))

        oce_ids = [link["task_id"] for link in packet["oce_humanoid_concept_links"]]
        self.assertEqual(oce_ids, ["RI-015", "RI-019", "RI-020"])
        self.assertTrue(all(link["concept_only"] is True for link in packet["oce_humanoid_concept_links"]))
        self.assertTrue(all(link["evidence_status"] == "concept" for link in packet["oce_humanoid_concept_links"]))

    def test_fails_closed_on_pin_mismatch_or_nonzero_release(self):
        with self.assertRaises(ValueError):
            build_readiness_packet(ROOT, expected_pins={"pocket_pal_config": "0" * 64})

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            for rel in (
                "configs/pocket_pal.json",
                "configs/hardware_reference.json",
                "docs/assets/lab-ops-task.json",
                "examples/field-inventory-handoff.json",
                "examples/variant-comparison-inert-transfer.json",
            ):
                dst = tmp_root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, dst)

            hw_path = tmp_root / "configs/hardware_reference.json"
            hw_data = json.loads(hw_path.read_text(encoding="utf-8"))
            hw_data["manufacturing_release"] = True
            hw_path.write_text(json.dumps(hw_data), encoding="utf-8")

            with self.assertRaises(ValueError):
                build_readiness_packet(tmp_root)


if __name__ == "__main__":
    unittest.main()
