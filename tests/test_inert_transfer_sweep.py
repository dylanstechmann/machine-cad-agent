"""Tests for the synthetic inert-transfer parameter sweep."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.audit_handoffs import VARIANT_COMPARISON_FIXTURE, audit_variant_comparison
from scripts.sweep_inert_transfer import DEFAULT_FIXTURE, build_sweep


ROOT = Path(__file__).resolve().parents[1]
SWEEP_SCRIPT = ROOT / "scripts/sweep_inert_transfer.py"
PINNED_SWEEP_FIXTURE_SHA256 = "f34988fae862b22122ed1c80ba0e243bd6936027d5f8ad05295769f6969830ed"
PINNED_VARIANT_FIXTURE_SHA256 = "c35a2f2e17d88de70e847a3f8e0b1ba78f269a9763ab6200eed0a42f91f96337"
ZERO_SHA256 = "0" * 64


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write_fixture(tmpdir, name, data):
    path = Path(tmpdir) / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _cell(sweep, variant_id, payload_kg, reach_m):
    matches = [
        cell for cell in sweep["cells"]
        if cell["variant_id"] == variant_id
        and cell["payload_kg"] == payload_kg
        and cell["reach_m"] == reach_m
    ]
    assert len(matches) == 1
    return matches[0]


class InertTransferSweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sweep = build_sweep()
        cls.fixture = _load(DEFAULT_FIXTURE)

    def test_cli_determinism_and_output_file(self):
        first = subprocess.check_output([sys.executable, str(SWEEP_SCRIPT)])
        second = subprocess.check_output([sys.executable, str(SWEEP_SCRIPT)])
        self.assertEqual(first, second)
        self.assertTrue(first.endswith(b"\n"))
        self.assertNotIn(b"\r\n", first)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "sweep.json"
            subprocess.check_call(
                [sys.executable, str(SWEEP_SCRIPT), "--output", str(out_path)]
            )
            self.assertEqual(out_path.read_bytes(), first)

    def test_schema_flags_and_grid(self):
        sweep = self.sweep
        self.assertEqual(sweep["schema"], "pocket-pal-inert-transfer-sweep/1")
        self.assertIs(sweep["concept_only"], True)
        self.assertIs(sweep["symbolic_model_only"], True)
        self.assertEqual(sweep["checked_poses"], 0)
        self.assertIs(sweep["physics_validated"], False)
        self.assertIs(sweep["measured_capability"], False)
        self.assertIs(sweep["manufacturing_release"], False)
        self.assertIs(sweep["physical_operation_authorized"], False)
        self.assertEqual(sweep["shared_task_id"], "inert-carrier-variant-comparison")

        self.assertEqual(sweep["grid"]["payload_kg"], [2.0, 4.0, 6.0, 8.0])
        self.assertEqual(sweep["grid"]["reach_m"], [0.4, 0.6, 0.8])
        self.assertEqual(sweep["grid"]["grid_cells"], 12)
        self.assertEqual(sweep["variant_count"], 3)
        self.assertEqual(sweep["row_count"], 36)
        self.assertEqual(len(sweep["cells"]), 36)

        expected_order = [
            (variant, payload, reach)
            for variant in ("manual_fixture", "stationary_arm", "pocket_pal_humanoid")
            for payload in (2.0, 4.0, 6.0, 8.0)
            for reach in (0.4, 0.6, 0.8)
        ]
        actual_order = [
            (cell["variant_id"], cell["payload_kg"], cell["reach_m"])
            for cell in sweep["cells"]
        ]
        self.assertEqual(actual_order, expected_order)
        for cell in sweep["cells"]:
            self.assertEqual(
                sorted(cell),
                [
                    "payload_kg", "reach_m", "symbolic_duration_minutes",
                    "symbolic_energy_kwh", "variant_id",
                ],
            )

    def test_reference_cell_reproduces_variant_baselines(self):
        scorecard = audit_variant_comparison(_load(VARIANT_COMPARISON_FIXTURE))
        for row in scorecard["variants"]:
            cell = _cell(self.sweep, row["variant_id"], 4.0, 0.6)
            self.assertEqual(cell["symbolic_duration_minutes"], row["assumed_duration_minutes"])
            self.assertEqual(cell["symbolic_energy_kwh"], row["assumed_energy_kwh"])

    def test_grid_arithmetic_spot_checks(self):
        manual = _cell(self.sweep, "manual_fixture", 8.0, 0.8)
        self.assertAlmostEqual(manual["symbolic_duration_minutes"], 16.75, places=6)
        self.assertEqual(manual["symbolic_energy_kwh"], 0.0)

        stationary = _cell(self.sweep, "stationary_arm", 8.0, 0.8)
        self.assertAlmostEqual(stationary["symbolic_duration_minutes"], 22.266667, places=6)
        self.assertAlmostEqual(stationary["symbolic_energy_kwh"], 0.513333, places=6)

        humanoid = _cell(self.sweep, "pocket_pal_humanoid", 2.0, 0.4)
        self.assertAlmostEqual(humanoid["symbolic_duration_minutes"], 27.25, places=6)
        self.assertAlmostEqual(humanoid["symbolic_energy_kwh"], 0.85, places=6)

        self.assertEqual(
            _cell(self.sweep, "manual_fixture", 2.0, 0.4)["symbolic_duration_minutes"],
            14.0,
        )

    def test_per_variant_min_max_matches_cells(self):
        for summary in self.sweep["variants"]:
            variant_cells = [
                cell for cell in self.sweep["cells"]
                if cell["variant_id"] == summary["variant_id"]
            ]
            durations = [cell["symbolic_duration_minutes"] for cell in variant_cells]
            energies = [cell["symbolic_energy_kwh"] for cell in variant_cells]
            self.assertEqual(summary["cell_count"], 12)
            self.assertEqual(summary["symbolic_duration_minutes"], {"min": min(durations), "max": max(durations)})
            self.assertEqual(summary["symbolic_energy_kwh"], {"min": min(energies), "max": max(energies)})

        summaries = {summary["variant_id"]: summary for summary in self.sweep["variants"]}
        self.assertEqual(
            summaries["manual_fixture"]["symbolic_duration_minutes"], {"min": 14.0, "max": 16.75}
        )
        self.assertEqual(
            summaries["manual_fixture"]["symbolic_energy_kwh"], {"min": 0.0, "max": 0.0}
        )
        self.assertEqual(
            summaries["stationary_arm"]["symbolic_duration_minutes"],
            {"min": 18.533333, "max": 22.266667},
        )
        self.assertEqual(
            summaries["pocket_pal_humanoid"]["symbolic_energy_kwh"],
            {"min": 0.85, "max": 1.25},
        )

    def test_source_pins_match_disk_and_known_hashes(self):
        pins = self.sweep["source_pins"]
        fixture_raw = DEFAULT_FIXTURE.read_bytes()
        variant_raw = VARIANT_COMPARISON_FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(fixture_raw).hexdigest(), PINNED_SWEEP_FIXTURE_SHA256)
        self.assertEqual(hashlib.sha256(variant_raw).hexdigest(), PINNED_VARIANT_FIXTURE_SHA256)
        self.assertEqual(pins["sweep_fixture"]["sha256"], PINNED_SWEEP_FIXTURE_SHA256)
        self.assertEqual(pins["variant_comparison_fixture"]["sha256"], PINNED_VARIANT_FIXTURE_SHA256)
        self.assertEqual(pins["sweep_fixture"]["bytes"], len(fixture_raw))
        self.assertEqual(pins["variant_comparison_fixture"]["bytes"], len(variant_raw))
        self.assertEqual(pins["sweep_fixture"]["artifact"], "examples/inert-transfer-sweep.json")
        self.assertEqual(
            pins["variant_comparison_fixture"]["artifact"],
            "examples/variant-comparison-inert-transfer.json",
        )

    def test_verified_pin_records_expected_hash(self):
        sweep = build_sweep(expected_pins={"sweep_fixture": PINNED_SWEEP_FIXTURE_SHA256})
        entry = sweep["source_pins"]["sweep_fixture"]
        self.assertIs(entry["pin_verified"], True)
        self.assertEqual(entry["expected_sha256"], PINNED_SWEEP_FIXTURE_SHA256)
        self.assertNotIn("pin_verified", sweep["source_pins"]["variant_comparison_fixture"])

    def test_cli_pin_and_input_fail_closed(self):
        mismatch = subprocess.run(
            [sys.executable, str(SWEEP_SCRIPT), "--expect-pin", f"sweep_fixture={ZERO_SHA256}"],
            capture_output=True,
        )
        self.assertEqual(mismatch.returncode, 1)
        self.assertIn(b"SHA-256 mismatch", mismatch.stderr)

        unknown = subprocess.run(
            [sys.executable, str(SWEEP_SCRIPT), "--expect-pin", "bogus=abc"],
            capture_output=True,
        )
        self.assertEqual(unknown.returncode, 1)

        malformed = subprocess.run(
            [sys.executable, str(SWEEP_SCRIPT), "--expect-pin", "no-equals-sign"],
            capture_output=True,
        )
        self.assertEqual(malformed.returncode, 1)

        missing = subprocess.run(
            [sys.executable, str(SWEEP_SCRIPT), "--fixture", "/nonexistent/sweep.json"],
            capture_output=True,
        )
        self.assertEqual(missing.returncode, 1)

        good = subprocess.run(
            [sys.executable, str(SWEEP_SCRIPT), "--expect-pin",
             f"sweep_fixture={PINNED_SWEEP_FIXTURE_SHA256}",
             "--expect-pin", f"variant_comparison_fixture={PINNED_VARIANT_FIXTURE_SHA256}"],
            capture_output=True,
        )
        self.assertEqual(good.returncode, 0)

    def test_fails_closed_on_tampered_sweep_fixture(self):
        base = _load(DEFAULT_FIXTURE)
        with tempfile.TemporaryDirectory() as tmpdir:
            tampered = copy.deepcopy(base)
            tampered["physical_readiness"]["manufacturing_release"] = True
            with self.assertRaises(ValueError):
                build_sweep(fixture_path=_write_fixture(tmpdir, "release.json", tampered))

            tampered = copy.deepcopy(base)
            tampered["evidence"]["checked_poses"] = 1
            with self.assertRaises(ValueError):
                build_sweep(fixture_path=_write_fixture(tmpdir, "poses.json", tampered))

            tampered = copy.deepcopy(base)
            tampered["grid"]["payload_kg"] = [2.0, 4.0, 4.0, 8.0]
            with self.assertRaises(ValueError):
                build_sweep(fixture_path=_write_fixture(tmpdir, "grid.json", tampered))

            tampered = copy.deepcopy(base)
            tampered["variants"][0]["duration_mass_gain"] = -0.1
            with self.assertRaises(ValueError):
                build_sweep(fixture_path=_write_fixture(tmpdir, "gain.json", tampered))

            tampered = copy.deepcopy(base)
            tampered["variants"][1]["baseline_duration_minutes"] = 99.0
            with self.assertRaises(ValueError):
                build_sweep(fixture_path=_write_fixture(tmpdir, "baseline.json", tampered))

            tampered = copy.deepcopy(base)
            tampered["variants"] = [tampered["variants"][1], tampered["variants"][0], tampered["variants"][2]]
            with self.assertRaises(ValueError):
                build_sweep(fixture_path=_write_fixture(tmpdir, "order.json", tampered))

            tampered = copy.deepcopy(base)
            tampered["schema"] = "pocket-pal-inert-transfer-sweep-concept/2"
            with self.assertRaises(ValueError):
                build_sweep(fixture_path=_write_fixture(tmpdir, "schema.json", tampered))

    def test_fails_closed_on_tampered_variant_fixture(self):
        base = _load(VARIANT_COMPARISON_FIXTURE)
        base["physical_readiness"]["manufacturing_release"] = True
        with tempfile.TemporaryDirectory() as tmpdir:
            tampered_path = _write_fixture(tmpdir, "variant.json", base)
            with self.assertRaises(ValueError):
                build_sweep(variant_fixture_path=tampered_path)

    def test_pin_mismatch_on_variant_fixture(self):
        with self.assertRaises(ValueError):
            build_sweep(expected_pins={"variant_comparison_fixture": ZERO_SHA256})


if __name__ == "__main__":
    unittest.main()
