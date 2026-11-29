"""Export a deterministic, fail-closed Pocket Pal fabrication readiness packet."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "pocket-pal-readiness-packet/1"

SOURCE_ARTIFACTS = {
    "pocket_pal_config": "configs/pocket_pal.json",
    "hardware_reference": "configs/hardware_reference.json",
    "lab_ops_storyboard": "docs/assets/lab-ops-task.json",
    "field_inventory_storyboard": "examples/field-inventory-handoff.json",
    "variant_comparison_fixture": "examples/variant-comparison-inert-transfer.json",
}

HARDWARE_MEASUREMENT_FIELDS = {
    "blender": (
        "outer_diameter_mm",
        "overall_height_mm",
        "usable_capacity_ml",
        "maximum_fill_ml",
        "cup_opening_height_mm",
        "base_height_mm",
        "cap_diameter_mm",
        "thread_pitch_mm",
        "mass_empty_kg",
        "cap_seating_torque_nm",
        "cap_damage_torque_nm",
        "cap_reopening_torque_nm",
    ),
    "powder": (
        "manufacturer_serving_scoops",
        "manufacturer_serving_mass_g",
        "net_content_mass_g",
        "tub_outer_diameter_mm",
        "tub_overall_height_mm",
        "cap_diameter_mm",
        "included_scoop_volume_ml",
        "actual_level_scoop_mass_g",
        "powder_bulk_density_g_per_ml",
        "thread_pitch_mm",
        "cap_seating_torque_nm",
    ),
}

# Advertised or manufacturer-published reference figures are not owner-measured hardware.
NON_OWNER_REFERENCE_FIELDS = {
    "blender": {
        "outer_diameter_mm": "advertised_listing_unmeasured",
        "overall_height_mm": "advertised_listing_unmeasured",
    },
    "powder": {
        "manufacturer_serving_scoops": "manufacturer_reference_unmeasured",
        "manufacturer_serving_mass_g": "manufacturer_reference_unmeasured",
        "net_content_mass_g": "manufacturer_reference_unmeasured",
    },
}

STAGE_1_TO_3_BLOCKERS = (
    {
        "id": "BLK-FIT-01",
        "stage": "Stage 1-3",
        "category": "owned_product_fit_measurements",
        "status": "blocking",
        "summary": "Owner-measured dimensions, thread geometry, masses, and usable fill limits are missing (null) in configs/hardware_reference.json.",
    },
    {
        "id": "BLK-ACT-02",
        "stage": "Stage 2-3",
        "category": "actuator_torque_thermal_backlash",
        "status": "blocking",
        "summary": "No purchased actuator selection or bench-measured torque, speed, thermal, current, or backlash evidence exists.",
    },
    {
        "id": "BLK-STR-03",
        "stage": "Stage 3",
        "category": "structural_fea_and_fastener_tolerances",
        "status": "blocking",
        "summary": "No structural FEA, load-case verification, print/machining tolerances, bearings, or fastener stackups are qualified.",
    },
    {
        "id": "BLK-SIM-04",
        "stage": "Stage 1",
        "category": "balance_and_contact_whole_body_simulation",
        "status": "blocking",
        "summary": "No whole-body balance, walking dynamics, contact/slip grasp model, or checked lab/field poses exist.",
    },
    {
        "id": "BLK-SAF-05",
        "stage": "Stage 2-3",
        "category": "protective_functions_and_measured_stopping",
        "status": "blocking",
        "summary": "No independent protective-function design, hardware emergency stop, fault-response record, or measured stopping distance/time exists.",
    },
    {
        "id": "BLK-REV-06",
        "stage": "Stage 3",
        "category": "independent_drawing_review",
        "status": "blocking",
        "summary": "No versioned fabrication drawings, released BOM, assembly records, or signed independent engineering review exists.",
    },
)

OCE_HUMANOID_CONCEPT_LINKS = (
    {
        "task_id": "RI-015",
        "work_package": "BW-015",
        "source_project": "open-construction-equipment",
        "source_artifact": "projects/bunker01/construction/robot-interface-register.csv",
        "role_class": "humanoid-concept",
        "autonomy_class": "teleop-concept",
        "evidence_status": "concept",
        "human_gates": ["BG-009", "BG-010"],
        "concept_only": True,
        "scope_note": "Concept-only reference for future confined-space valve operation and tool handoff; unresolved specialist gates remain with Open Construction Equipment.",
    },
    {
        "task_id": "RI-019",
        "work_package": "BW-019",
        "source_project": "open-construction-equipment",
        "source_artifact": "projects/bunker01/construction/robot-interface-register.csv",
        "role_class": "humanoid-concept",
        "autonomy_class": "teleop-concept",
        "evidence_status": "concept",
        "human_gates": ["BG-010", "BG-012"],
        "concept_only": True,
        "scope_note": "Concept-only reference for future inspection carry and tool handoff; unresolved specialist gates remain with Open Construction Equipment.",
    },
    {
        "task_id": "RI-020",
        "work_package": "BW-020",
        "source_project": "open-construction-equipment",
        "source_artifact": "projects/bunker01/construction/robot-interface-register.csv",
        "role_class": "humanoid-concept",
        "autonomy_class": "supervised-sim-concept",
        "evidence_status": "concept",
        "human_gates": ["BG-010", "BG-012"],
        "concept_only": True,
        "scope_note": "Concept-only reference for future inspection carry and sensor placement; unresolved commissioning gates remain with Open Construction Equipment.",
    },
)


def _sha256_file(path: Path) -> tuple[bytes, str]:
    if not path.is_file():
        raise FileNotFoundError(f"Required source artifact not found: {path}")
    raw = path.read_bytes()
    return raw, hashlib.sha256(raw).hexdigest()


def _classify_measurement_group(group_name: str, group_data: dict, reference_status: str) -> dict:
    if not isinstance(group_data, dict):
        raise ValueError(f"hardware_reference.{group_name} must be a JSON object")
    non_owner_map = NON_OWNER_REFERENCE_FIELDS.get(group_name, {})
    fields = {}
    missing_keys = []
    reference_only_keys = []
    measured_keys = []

    for field in HARDWARE_MEASUREMENT_FIELDS[group_name]:
        if field not in group_data:
            raise KeyError(f"hardware_reference.{group_name}.{field} missing from source file")
        value = group_data[field]
        if value is None:
            status = "missing"
            missing_keys.append(field)
        elif field in non_owner_map or reference_status == "reference_only_unmeasured":
            status = non_owner_map.get(field, "reference_only_unmeasured")
            reference_only_keys.append(field)
        else:
            status = "measured"
            measured_keys.append(field)
        fields[field] = {
            "value": value,
            "status": status,
        }

    total = len(HARDWARE_MEASUREMENT_FIELDS[group_name])
    if measured_keys and not missing_keys and not reference_only_keys:
        group_status = "measured"
    elif missing_keys and not measured_keys:
        group_status = "missing_owner_measurements"
    else:
        group_status = "partially_measured"

    return {
        "group_status": group_status,
        "total_fields": total,
        "missing_count": len(missing_keys),
        "reference_only_count": len(reference_only_keys),
        "measured_count": len(measured_keys),
        "missing_fields": missing_keys,
        "reference_only_fields": reference_only_keys,
        "measured_fields": measured_keys,
        "fields": fields,
    }


def build_readiness_packet(root: Path = ROOT, expected_pins: dict[str, str] | None = None) -> dict:
    """Build a deterministic readiness packet from repository config and concept files."""
    root = Path(root).resolve()
    raw_by_key: dict[str, bytes] = {}
    pins: dict[str, dict] = {}

    for key, rel_path in SOURCE_ARTIFACTS.items():
        path = root / rel_path
        raw, digest = _sha256_file(path)
        raw_by_key[key] = raw
        entry = {
            "artifact": rel_path,
            "sha256": digest,
            "bytes": len(raw),
        }
        if expected_pins and key in expected_pins:
            expected = expected_pins[key]
            if digest != expected:
                raise ValueError(
                    f"SHA-256 mismatch for {rel_path}: expected {expected}, got {digest}"
                )
            entry["expected_sha256"] = expected
            entry["pin_verified"] = True
        pins[key] = entry

    pocket_pal = json.loads(raw_by_key["pocket_pal_config"].decode("utf-8"))
    hardware_ref = json.loads(raw_by_key["hardware_reference"].decode("utf-8"))
    lab_ops = json.loads(raw_by_key["lab_ops_storyboard"].decode("utf-8"))
    field_story = json.loads(raw_by_key["field_inventory_storyboard"].decode("utf-8"))
    variant_fixture = json.loads(raw_by_key["variant_comparison_fixture"].decode("utf-8"))

    if hardware_ref.get("manufacturing_release") is not False:
        raise ValueError("hardware_reference.json must keep manufacturing_release false")
    if lab_ops.get("physical_readiness", {}).get("manufacturing_release") is not False:
        raise ValueError("lab-ops-task.json must keep manufacturing_release false")
    if field_story.get("physical_readiness", {}).get("manufacturing_release") is not False:
        raise ValueError("field-inventory-handoff.json must keep manufacturing_release false")
    if variant_fixture.get("physical_readiness", {}).get("manufacturing_release") is not False:
        raise ValueError("variant-comparison-inert-transfer.json must keep manufacturing_release false")

    ref_status = str(hardware_ref.get("status", "reference_only_unmeasured"))
    blender_group = _classify_measurement_group("blender", hardware_ref["blender"], ref_status)
    powder_group = _classify_measurement_group("powder", hardware_ref["powder"], ref_status)

    lab_checked_poses = int(lab_ops.get("path_sampling", {}).get("total_checked_poses", 0))
    variant_checked_poses = int(variant_fixture.get("evidence", {}).get("checked_poses", 0))
    if lab_checked_poses != 0 or variant_checked_poses != 0:
        raise ValueError("concept lab/variant storyboards must keep checked poses at 0")

    nominal_envelope = {
        "units": {"length": "mm", "volume": "mL", "torque": "N m"},
        "body_width_mm": pocket_pal["body_width_mm"],
        "body_depth_mm": pocket_pal["body_depth_mm"],
        "body_height_mm": pocket_pal["body_height_mm"],
        "arm_upper_mm": pocket_pal["arm_upper_mm"],
        "arm_lower_mm": pocket_pal["arm_lower_mm"],
        "shoulder_span_mm": pocket_pal["shoulder_span_mm"],
        "tool_offset_mm": pocket_pal["tool_offset_mm"],
        "gripper_max_opening_mm": pocket_pal["gripper_max_opening_mm"],
        "bench_height_mm": pocket_pal["bench_height_mm"],
        "cap_target_torque_nm": pocket_pal["cap_target_torque_nm"],
        "cap_damage_limit_nm": pocket_pal["cap_damage_limit_nm"],
        "provenance": "nominal_cad_design_inputs_not_measured_hardware",
    }

    missing_total = blender_group["missing_count"] + powder_group["missing_count"]
    measured_total = blender_group["measured_count"] + powder_group["measured_count"]
    reference_only_total = (
        blender_group["reference_only_count"] + powder_group["reference_only_count"]
    )

    return {
        "schema": SCHEMA,
        "robot_id": "pocket-pal",
        "source_project": "machine-cad-agent",
        "concept_only": True,
        "cad_export_purpose": "digital_design_studies",
        "source_pins": {
            "pocket_pal_json": pins["pocket_pal_config"],
            "hardware_reference_json": pins["hardware_reference"],
            "lab_ops_task_json": pins["lab_ops_storyboard"],
            "field_inventory_handoff_json": pins["field_inventory_storyboard"],
            "variant_comparison_inert_transfer_json": pins["variant_comparison_fixture"],
        },
        "nominal_cad_envelope": nominal_envelope,
        "hardware_reference_status": {
            "profile_id": hardware_ref["profile_id"],
            "status": ref_status,
            "owner_variant_confirmed": bool(hardware_ref["powder"].get("owner_variant_confirmed", False)),
            "summary": {
                "missing_count": missing_total,
                "reference_only_count": reference_only_total,
                "measured_count": measured_total,
                "total_tracked_fields": missing_total + reference_only_total + measured_total,
            },
            "groups": {
                "blender": blender_group,
                "powder": powder_group,
            },
            "declared_missing_measurements": list(hardware_ref.get("missing_measurements", [])),
        },
        "subsystem_readiness": {
            "cad_nominal_geometry": "digital_study_only",
            "owned_product_fit": "missing",
            "actuator_torque_thermal_backlash": "missing",
            "structural_fea_fastener_tolerances": "missing",
            "whole_body_balance_and_contact_sim": "missing",
            "protective_functions_and_stopping": "missing",
            "independent_drawing_review": "missing",
        },
        "stage_1_to_3_blockers": list(STAGE_1_TO_3_BLOCKERS),
        "oce_humanoid_concept_links": list(OCE_HUMANOID_CONCEPT_LINKS),
        "gates": {
            "manufacturing_release": False,
            "physical_operation_authorized": False,
            "checked_poses_field_and_lab": 0,
        },
        "manufacturing_release": False,
        "physical_operation_authorized": False,
        "checked_poses_field_and_lab": 0,
    }


def _parse_pin_args(pin_specs: list[str] | None) -> dict[str, str]:
    parsed: dict[str, str] = {}
    if not pin_specs:
        return parsed
    valid_keys = set(SOURCE_ARTIFACTS.keys())
    for spec in pin_specs:
        if "=" not in spec:
            raise ValueError(f"Expected KEY=SHA256 for --expect-pin, got: {spec}")
        key, digest = spec.split("=", 1)
        if key not in valid_keys:
            raise ValueError(f"Unknown pin key '{key}'; expected one of {sorted(valid_keys)}")
        parsed[key] = digest.strip().lower()
    return parsed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="Path to the machine-cad-agent repository root (default: repo containing this script).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional file path to write the JSON packet instead of stdout.",
    )
    parser.add_argument(
        "--expect-pin",
        action="append",
        default=[],
        metavar="KEY=SHA256",
        help="Optional SHA-256 verification pin for a source artifact key.",
    )
    args = parser.parse_args()
    try:
        expected = _parse_pin_args(args.expect_pin)
        packet = build_readiness_packet(root=args.root, expected_pins=expected)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Failed to export readiness packet: {exc}\n")

    rendered = json.dumps(packet, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
