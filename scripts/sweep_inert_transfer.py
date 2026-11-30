"""Sweep synthetic inert-transfer parameters across the three concept variants.

This script reads the sweep concept fixture (default
``examples/inert-transfer-sweep.json``) and the existing variant comparison
fixture (``examples/variant-comparison-inert-transfer.json``) with the Python
standard library only. Baseline duration and energy come from the synthetic
assumptions validated by ``scripts/audit_handoffs.py``
``audit_variant_comparison``; the grid scales them through explicitly labeled
unitless gains. Every output value is symbolic bookkeeping: nothing is
measured, simulated, or released for fabrication.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.audit_handoffs import (
    REQUIRED_VARIANTS,
    VARIANT_COMPARISON_FIXTURE,
    audit_variant_comparison,
)


SCHEMA = "pocket-pal-inert-transfer-sweep/1"
FIXTURE_SCHEMA = "pocket-pal-inert-transfer-sweep-concept/1"
DEFAULT_FIXTURE = ROOT / "examples/inert-transfer-sweep.json"
ROUND_DIGITS = 6
PIN_KEYS = ("sweep_fixture", "variant_comparison_fixture")
GAIN_FIELDS = (
    "duration_mass_gain",
    "duration_reach_gain",
    "energy_mass_gain",
    "energy_reach_gain",
)


def _sha256_file(path: Path) -> tuple[bytes, str]:
    if not path.is_file():
        raise FileNotFoundError(f"Required source artifact not found: {path}")
    raw = path.read_bytes()
    return raw, hashlib.sha256(raw).hexdigest()


def _display_path(path: Path) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return str(resolved)


def _finite_number(value, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite")
    return result


def _nonneg_number(value, field: str) -> float:
    result = _finite_number(value, field)
    if result < 0.0:
        raise ValueError(f"{field} must be non-negative")
    return result


def _positive_number(value, field: str) -> float:
    result = _finite_number(value, field)
    if result <= 0.0:
        raise ValueError(f"{field} must be positive")
    return result


def _gain(value, field: str) -> float:
    result = _finite_number(value, field)
    if result < 0.0 or result > 1.0:
        raise ValueError(f"{field} must be a unitless gain between 0.0 and 1.0")
    return result


def _grid_values(raw, field: str) -> list[float]:
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"grid.{field} must be a non-empty list")
    values = [_positive_number(value, f"grid.{field}[{index}]") for index, value in enumerate(raw)]
    for previous, current in zip(values, values[1:]):
        if current <= previous:
            raise ValueError(f"grid.{field} must be strictly ascending")
    return values


def _load_variant_audit(path: Path) -> dict:
    raw, digest = _sha256_file(path)
    scorecard = audit_variant_comparison(json.loads(raw.decode("utf-8")))
    return {"scorecard": scorecard, "raw": raw, "sha256": digest, "bytes": len(raw)}


def _pin_entry(path: Path, raw: bytes, digest: str, expected: str | None) -> dict:
    entry = {
        "artifact": _display_path(path),
        "sha256": digest,
        "bytes": len(raw),
    }
    if expected is not None:
        if digest != expected:
            raise ValueError(
                f"SHA-256 mismatch for {_display_path(path)}: expected {expected}, got {digest}"
            )
        entry["expected_sha256"] = expected
        entry["pin_verified"] = True
    return entry


def _symbolic_cell(baseline_minutes: float, baseline_energy: float, gains: dict,
                   payload_kg: float, reach_m: float, reference: dict) -> tuple[float, float]:
    payload_ratio = payload_kg / reference["payload_kg"]
    reach_ratio = reach_m / reference["reach_m"]
    duration_factor = (
        1.0
        + gains["duration_mass_gain"] * (payload_ratio - 1.0)
        + gains["duration_reach_gain"] * (reach_ratio - 1.0)
    )
    energy_factor = (
        1.0
        + gains["energy_mass_gain"] * (payload_ratio - 1.0)
        + gains["energy_reach_gain"] * (reach_ratio - 1.0)
    )
    if duration_factor <= 0.0 or energy_factor <= 0.0:
        raise ValueError("symbolic scaling factors must stay positive over the declared grid")
    duration = round(baseline_minutes * duration_factor, ROUND_DIGITS)
    energy = round(baseline_energy * energy_factor, ROUND_DIGITS)
    if not (math.isfinite(duration) and math.isfinite(energy)) or duration < 0.0 or energy < 0.0:
        raise ValueError("symbolic estimates must be finite and non-negative")
    return duration, energy


def build_sweep(fixture_path: Path | None = None, variant_fixture_path: Path | None = None,
                expected_pins: dict[str, str] | None = None) -> dict:
    """Build a deterministic symbolic sweep over inert-transfer grid parameters."""
    fixture_path = Path(fixture_path) if fixture_path is not None else DEFAULT_FIXTURE
    variant_path = (
        Path(variant_fixture_path) if variant_fixture_path is not None
        else VARIANT_COMPARISON_FIXTURE
    )
    expected = expected_pins or {}

    fixture_raw, fixture_digest = _sha256_file(fixture_path)
    fixture = json.loads(fixture_raw.decode("utf-8"))
    if not isinstance(fixture, dict):
        raise ValueError("sweep fixture must be a JSON object")
    if fixture.get("schema") != FIXTURE_SCHEMA:
        raise ValueError(f"sweep fixture must declare schema {FIXTURE_SCHEMA}")
    readiness = fixture.get("physical_readiness")
    if (fixture.get("concept_only") is not True or not isinstance(readiness, dict)
            or readiness.get("manufacturing_release") is not False
            or readiness.get("physical_operation_authorized") is not False):
        raise ValueError("sweep fixture must be concept-only with manufacturing release false")
    evidence = fixture.get("evidence")
    if (not isinstance(evidence, dict)
            or evidence.get("checked_poses") != 0
            or evidence.get("physics_validated") is not False
            or evidence.get("measured_capability") is not False):
        raise ValueError("sweep fixture evidence must keep checked_poses=0 and unvalidated flags false")

    symbolic_model = fixture.get("symbolic_model")
    if not isinstance(symbolic_model, dict):
        raise ValueError("sweep fixture must declare a symbolic_model object")
    reference = symbolic_model.get("reference")
    if not isinstance(reference, dict):
        raise ValueError("symbolic_model.reference must be an object")
    reference_payload = _positive_number(reference.get("payload_kg"), "symbolic_model.reference.payload_kg")
    reference_reach = _positive_number(reference.get("reach_m"), "symbolic_model.reference.reach_m")
    reference = {"payload_kg": reference_payload, "reach_m": reference_reach}

    grid = fixture.get("grid")
    if not isinstance(grid, dict):
        raise ValueError("sweep fixture must declare a grid object")
    payloads = _grid_values(grid.get("payload_kg"), "payload_kg")
    reaches = _grid_values(grid.get("reach_m"), "reach_m")

    variant_audit = _load_variant_audit(variant_path)
    audit_rows = {row["variant_id"]: row for row in variant_audit["scorecard"]["variants"]}

    raw_variants = fixture.get("variants")
    if not isinstance(raw_variants, list) or not raw_variants:
        raise ValueError("sweep fixture variants must be a non-empty list")

    variant_summaries = []
    cells = []
    seen_ids = set()
    ordered_ids = []
    for variant in raw_variants:
        if not isinstance(variant, dict):
            raise ValueError("sweep variant entry must be an object")
        variant_id = variant.get("variant_id")
        if not isinstance(variant_id, str) or not variant_id or variant_id in seen_ids:
            raise ValueError("invalid or duplicate sweep variant_id")
        seen_ids.add(variant_id)
        ordered_ids.append(variant_id)
        if variant_id not in audit_rows:
            raise ValueError(f"{variant_id}: not present in the variant comparison fixture")

        audit_row = audit_rows[variant_id]
        morphology = variant.get("morphology")
        if not isinstance(morphology, str) or not morphology or morphology != audit_row["morphology"]:
            raise ValueError(f"{variant_id}: morphology must match the variant comparison fixture")

        baseline_minutes = _nonneg_number(
            variant.get("baseline_duration_minutes"), f"{variant_id}.baseline_duration_minutes"
        )
        baseline_energy = _nonneg_number(
            variant.get("baseline_energy_kwh"), f"{variant_id}.baseline_energy_kwh"
        )
        if baseline_minutes != audit_row["assumed_duration_minutes"]:
            raise ValueError(
                f"{variant_id}: baseline_duration_minutes diverges from the variant comparison fixture"
            )
        if baseline_energy != audit_row["assumed_energy_kwh"]:
            raise ValueError(
                f"{variant_id}: baseline_energy_kwh diverges from the variant comparison fixture"
            )

        gains = {
            field: _gain(variant.get(field), f"{variant_id}.{field}") for field in GAIN_FIELDS
        }

        variant_cells = []
        for payload_kg in payloads:
            for reach_m in reaches:
                duration, energy = _symbolic_cell(
                    baseline_minutes, baseline_energy, gains, payload_kg, reach_m, reference
                )
                cell = {
                    "variant_id": variant_id,
                    "payload_kg": payload_kg,
                    "reach_m": reach_m,
                    "symbolic_duration_minutes": duration,
                    "symbolic_energy_kwh": energy,
                }
                cells.append(cell)
                variant_cells.append(cell)

        durations = [cell["symbolic_duration_minutes"] for cell in variant_cells]
        energies = [cell["symbolic_energy_kwh"] for cell in variant_cells]
        variant_summaries.append({
            "variant_id": variant_id,
            "morphology": morphology,
            "baseline_duration_minutes": baseline_minutes,
            "baseline_energy_kwh": baseline_energy,
            **{field: gains[field] for field in GAIN_FIELDS},
            "cell_count": len(variant_cells),
            "symbolic_duration_minutes": {"min": min(durations), "max": max(durations)},
            "symbolic_energy_kwh": {"min": min(energies), "max": max(energies)},
        })

    if tuple(ordered_ids) != REQUIRED_VARIANTS:
        raise ValueError(
            f"sweep variants must be exactly {list(REQUIRED_VARIANTS)} in that order"
        )

    sweep_pin = _pin_entry(
        fixture_path, fixture_raw, fixture_digest, expected.get("sweep_fixture")
    )
    variant_pin = _pin_entry(
        variant_path, variant_audit["raw"], variant_audit["sha256"],
        expected.get("variant_comparison_fixture"),
    )

    return {
        "schema": SCHEMA,
        "concept_only": True,
        "symbolic_model_only": True,
        "checked_poses": 0,
        "physics_validated": False,
        "measured_capability": False,
        "manufacturing_release": False,
        "physical_operation_authorized": False,
        "evidence": "synthetic symbolic bookkeeping only",
        "shared_task_id": variant_audit["scorecard"].get("shared_task_id"),
        "grid": {
            "payload_kg": payloads,
            "reach_m": reaches,
            "grid_cells": len(payloads) * len(reaches),
        },
        "variant_count": len(variant_summaries),
        "row_count": len(cells),
        "symbolic_model": symbolic_model,
        "variants": variant_summaries,
        "cells": cells,
        "source_pins": {
            "sweep_fixture": sweep_pin,
            "variant_comparison_fixture": variant_pin,
        },
    }


def _parse_pin_args(pin_specs: list[str] | None) -> dict[str, str]:
    parsed: dict[str, str] = {}
    if not pin_specs:
        return parsed
    for spec in pin_specs:
        if "=" not in spec:
            raise ValueError(f"Expected KEY=SHA256 for --expect-pin, got: {spec}")
        key, digest = spec.split("=", 1)
        if key not in PIN_KEYS:
            raise ValueError(f"Unknown pin key '{key}'; expected one of {sorted(PIN_KEYS)}")
        parsed[key] = digest.strip().lower()
    return parsed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture",
        type=Path,
        default=None,
        help="Path to the sweep concept fixture (default: examples/inert-transfer-sweep.json).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional file path to write the JSON sweep instead of stdout.",
    )
    parser.add_argument(
        "--expect-pin",
        action="append",
        default=[],
        metavar="KEY=SHA256",
        help="Optional SHA-256 verification pin for sweep_fixture or variant_comparison_fixture.",
    )
    args = parser.parse_args()
    try:
        expected = _parse_pin_args(args.expect_pin)
        packet = build_sweep(fixture_path=args.fixture, expected_pins=expected)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Failed to build inert-transfer sweep: {exc}\n")

    rendered = json.dumps(packet, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
