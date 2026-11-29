"""Replay declared object custody in an inert task storyboard."""

import argparse
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = {
    "lab": ROOT / "docs/assets/lab-ops-task.json",
    "field": ROOT / "examples/field-inventory-handoff.json",
}
VARIANT_COMPARISON_FIXTURE = ROOT / "examples/variant-comparison-inert-transfer.json"
VARIANT_MODES = ("variants", "compare-variants")
REQUIRED_VARIANTS = ("manual_fixture", "stationary_arm", "pocket_pal_humanoid")


def audit_custody(story: dict) -> dict:
    if not isinstance(story, dict):
        raise ValueError("expected a storyboard object")
    readiness = story.get("physical_readiness")
    if (story.get("concept_only") is not True or not isinstance(readiness, dict)
            or readiness.get("manufacturing_release") is not False):
        raise ValueError("expected a concept-only storyboard with manufacturing release false")
    objects = {}
    for item in story["task"]["objects"]:
        name, arm = item["name"], item["intended_arm"]
        if not isinstance(name, str) or not name or name in objects or arm not in (None, "left_arm", "right_arm"):
            raise ValueError("invalid or duplicate object declaration")
        objects[name] = arm
    frames = story["frames"]
    if not frames or frames[-1]["event"] != "human_review_required":
        raise ValueError("storyboard must end at a human review event")

    transfers = []
    held = None
    grasp_frame = None
    for index, frame in enumerate(frames):
        if type(frame["index"]) is not int or frame["index"] != index:
            raise ValueError(f"expected frame index {index}")
        event = frame["event"]
        declared = frame["held_object"]
        if event == "grasp":
            if held is not None or declared not in objects or objects[declared] is None:
                raise ValueError(f"invalid grasp at frame {index}")
            held = declared
            grasp_frame = index
        elif event == "release":
            if held is None:
                raise ValueError(f"release without custody at frame {index}")
            transfers.append({
                "object": held, "intended_arm": objects[held],
                "grasp_frame": grasp_frame, "release_frame": index,
            })
            held = None
        elif event == "human_review_required":
            if held is not None or index != len(frames) - 1:
                raise ValueError(f"unexpected review event at frame {index}")
        elif event is not None:
            raise ValueError(f"unknown event at frame {index}")
        if declared != held:
            raise ValueError(f"held_object disagrees with the event history at frame {index}")
    return {
        "schema": "pocket-pal-symbolic-custody/1",
        "frame_count": len(frames),
        "transfers": transfers,
        "human_review_frame": len(frames) - 1,
        "evidence": "storyboard declarations only",
        "manufacturing_release": False,
    }


def _nonneg_number(value, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    result = float(value)
    if not math.isfinite(result) or result < 0.0:
        raise ValueError(f"{field} must be finite and non-negative")
    return result


def _nonneg_int(value, field: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def audit_variant_comparison(bundle: dict) -> dict:
    """Audit manual, fixed-arm and humanoid variants on the same inert transfer."""
    if not isinstance(bundle, dict):
        raise ValueError("expected a variant comparison object")
    if bundle.get("schema") != "pocket-pal-variant-comparison-concept/1":
        raise ValueError("expected schema pocket-pal-variant-comparison-concept/1")
    readiness = bundle.get("physical_readiness")
    if (bundle.get("concept_only") is not True or not isinstance(readiness, dict)
            or readiness.get("manufacturing_release") is not False):
        raise ValueError("expected a concept-only comparison with manufacturing release false")
    top_evidence = bundle.get("evidence")
    if (not isinstance(top_evidence, dict)
            or top_evidence.get("checked_poses") != 0
            or top_evidence.get("physics_validated") is not False
            or top_evidence.get("measured_capability") is not False):
        raise ValueError("comparison evidence must keep checked_poses=0 and unvalidated flags false")

    shared = bundle.get("shared_task")
    if not isinstance(shared, dict) or not isinstance(shared.get("objects"), list) or not shared["objects"]:
        raise ValueError("shared_task must declare non-empty inert objects")
    shared_names = []
    for item in shared["objects"]:
        if not isinstance(item, dict) or item.get("inert") is not True:
            raise ValueError("all shared_task objects must be inert")
        name = item.get("name")
        if not isinstance(name, str) or not name or name in shared_names:
            raise ValueError("invalid or duplicate shared_task object name")
        shared_names.append(name)
    expected_object_set = set(shared_names)

    raw_variants = bundle.get("variants")
    if not isinstance(raw_variants, list) or not raw_variants:
        raise ValueError("variants must be a non-empty list")

    seen_ids = set()
    variant_rows = []
    for variant in raw_variants:
        if not isinstance(variant, dict):
            raise ValueError("variant entry must be an object")
        variant_id = variant.get("variant_id")
        if not isinstance(variant_id, str) or not variant_id or variant_id in seen_ids:
            raise ValueError("invalid or duplicate variant_id")
        seen_ids.add(variant_id)

        morphology = variant.get("morphology")
        footprint = variant.get("workspace_footprint_class")
        if not isinstance(morphology, str) or not morphology:
            raise ValueError(f"{variant_id}: missing morphology")
        if not isinstance(footprint, str) or not footprint:
            raise ValueError(f"{variant_id}: missing workspace_footprint_class")

        assumptions = variant.get("assumptions")
        if not isinstance(assumptions, dict) or assumptions.get("synthetic_only") is not True:
            raise ValueError(f"{variant_id}: assumptions must mark synthetic_only true")
        assumed_duration = _nonneg_number(
            assumptions.get("assumed_duration_minutes"), f"{variant_id}.assumed_duration_minutes"
        )
        assumed_energy = _nonneg_number(
            assumptions.get("assumed_energy_kwh"), f"{variant_id}.assumed_energy_kwh"
        )
        interventions = _nonneg_int(
            assumptions.get("required_supervisor_interventions"),
            f"{variant_id}.required_supervisor_interventions",
        )

        ev = variant.get("evidence")
        if (not isinstance(ev, dict)
                or type(ev.get("checked_poses")) is not int
                or ev.get("checked_poses") != 0
                or ev.get("physics_validated") is not False
                or ev.get("measured_capability") is not False):
            raise ValueError(f"{variant_id}: evidence must stay unvalidated with checked_poses=0")

        custody = audit_custody(variant)
        transferred_objects = [t["object"] for t in custody["transfers"]]
        missing_objects = [name for name in shared_names if name not in transferred_objects]
        unexpected_objects = [name for name in transferred_objects if name not in expected_object_set]
        if unexpected_objects:
            raise ValueError(f"{variant_id}: transferred undeclared shared object(s): {unexpected_objects}")
        missing_receipts = len(missing_objects)

        variant_rows.append({
            "variant_id": variant_id,
            "morphology": morphology,
            "workspace_footprint_class": footprint,
            "custody_valid": True,
            "frame_count": custody["frame_count"],
            "human_review_frame": custody["human_review_frame"],
            "completed_handoffs": len(custody["transfers"]),
            "missing_receipts": missing_receipts,
            "missing_objects": missing_objects,
            "transfers": custody["transfers"],
            "supervisor_interventions": interventions,
            "assumed_duration_minutes": assumed_duration,
            "assumed_energy_kwh": assumed_energy,
            "checked_poses": ev["checked_poses"],
            "physics_validated": False,
            "measured_capability": False,
            "manufacturing_release": False,
        })

    if set(REQUIRED_VARIANTS) - seen_ids:
        missing_variants = sorted(set(REQUIRED_VARIANTS) - seen_ids)
        raise ValueError(f"missing required comparison variant(s): {missing_variants}")

    all_valid = all(row["custody_valid"] and row["missing_receipts"] == 0 for row in variant_rows)
    return {
        "schema": "pocket-pal-variant-scorecard/1",
        "concept_only": True,
        "shared_task_id": shared.get("task_id"),
        "shared_objects": shared_names,
        "variant_count": len(variant_rows),
        "all_custody_valid": all_valid,
        "checked_poses": 0,
        "physics_validated": False,
        "measured_capability": False,
        "evidence": "storyboard declarations and synthetic comparison assumptions only",
        "manufacturing_release": False,
        "physical_operation_authorized": False,
        "summary": {
            "completed_handoffs": sum(row["completed_handoffs"] for row in variant_rows),
            "missing_receipts": sum(row["missing_receipts"] for row in variant_rows),
            "supervisor_interventions": sum(row["supervisor_interventions"] for row in variant_rows),
            "custody_valid": all_valid,
            "checked_poses": 0,
            "manufacturing_release": False,
        },
        "variants": variant_rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", choices=[*FIXTURES.keys(), *VARIANT_MODES])
    args = parser.parse_args()
    try:
        if args.fixture in VARIANT_MODES:
            raw = VARIANT_COMPARISON_FIXTURE.read_bytes()
            report = audit_variant_comparison(json.loads(raw))
            report["fixture"] = args.fixture
            report["source_artifact"] = VARIANT_COMPARISON_FIXTURE.relative_to(ROOT).as_posix()
            report["source_sha256"] = hashlib.sha256(raw).hexdigest()
        else:
            raw = FIXTURES[args.fixture].read_bytes()
            report = audit_custody(json.loads(raw))
            report["fixture"] = args.fixture
            report["source_sha256"] = hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        parser.exit(1, f"Invalid custody storyboard: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
