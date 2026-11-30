# Research-lab operations concept

Status: documentation-only concept storyboard, 2026-11-29. Personal hobby and
learning project developed with AI assistance.

This page connects the Pocket Pal digital humanoid concept to research-lab
manipulation ideas. It is **concept-only**. It adds no hardware, no generated
poses, no verified trajectories, no collision evidence and no fabrication
release. The existing protein-shake storyboard remains the only built task.

## What the concept proposes

A static, symbolic frame sequence in
[`docs/assets/lab-ops-task.json`](assets/lab-ops-task.json) sketches two
research-lab tasks for the existing digital humanoid:

| Phase | Concept task | Symbolic actions |
| --- | --- | --- |
| `approach_bench` | Move to a nominal lab transfer bench | Kinematic body offset and resting arms |
| `sample_handoff` | Hand a capped sample vessel from a bench transfer pad to a rack slot | Right-hand approach, five-digit grasp, lift, carry, lower, release, withdraw |
| `tip_box_transfer` | Move a nominal pipette-tip box from the bench to a shelf | Left-hand approach, side-lip grasp, lift, carry, place, release, withdraw |
| `review_handoff` | Stop for human review | Both arms return to rest; no operation is authorized |

The frame sequence follows the existing storyboard conventions: labelled
phases, per-frame dialogue, discrete grasp/release events and an explicit held
object. Instead of Cartesian tool targets it uses **joint-space waypoints**
(shoulder yaw, shoulder pitch, elbow pitch, tool Euler angles and grip
opening) marked `CONCEPT/UNVERIFIED`. The values are hand-authored
illustrations, not inverse-kinematics output.

## Why these tasks fit the existing concept envelope

The tasks were chosen to look plausible inside the nominal dimensions already
recorded in the repository:

- Two-link arms: 180 mm upper plus 180 mm lower, with a 75 mm nominal tool
  offset.
- Five-digit hands with a 130 mm maximum commanded aperture; the concept uses
  55 mm and 80 mm grasp openings for the vessel and tip box.
- A 180 mm bench height and a 220 mm shoulder span.
- Symbolic body offsets of 0 mm and 40 mm, not a walking or balance plan.

These are **nominal design inputs**, not measured hardware. The owner's
measurement remains the geometry authority. Nothing here establishes that a
real arm can reach these points, that a real hand can grip these objects, or
that any route is collision-free.

## Explicitly not done in this change

- No IK or FK solve was run for the lab concept.
- No key poses, intermediate samples, trajectories or motion assets for the
  lab concept were generated or verified.
- No collision sampling, clearance claim or all-pairs check was performed for
  the lab concept.
- No MuJoCo, physics, contact, force, torque or slip result is reported for
  the lab concept.
- No hardware is connected, commanded or proposed as ready.
- No finger force or torque capability is claimed.
- No walking, balance or whole-body dynamics claim is made.
- No manufacturing release exists. The concept JSON keeps
  `manufacturing_release: false` and lists its blockers.
- No pinned build output was regenerated or altered.

## Static concept data

[`docs/assets/lab-ops-task.json`](assets/lab-ops-task.json) is modelled on the
existing `docs/assets/task.json` field conventions where they apply:

- `build_id`, `source_sha256` and `duration_seconds` are `null` because no
  build or timeline was generated.
- `status` is `concept_unverified`, `concept_only` is `true` and every entry
  under `verification` is `false`.
- `path_sampling.status` is `not_generated`, with zero sampled poses and
  `failed_segments: null`.
- `physical_readiness.manufacturing_release` is `false`; the blocker list
  covers measurement, simulation, risk, review, hardware safety and measured
  limits.
- Each frame carries `concept_status: CONCEPT/UNVERIFIED`, an explicit
  `held_object` (or `null`) and a joint-space `waypoint` with the same
  provenance label.

The file is a static description only. It is not read by the build pipeline,
does not change `configs/pocket_pal.json`, and cannot expose fabrication
exports.

## Cross-links (link-only)

These links point to related concept material in sibling repositories. Their
content is not copied or adapted here.

- **Open Construction Equipment, BUNKER-01 robot interface register.** The
  humanoid-concept rows RI-015, RI-019 and RI-020 cover future inspection
  carry, tool handoff and confined-space valve operation. They remain
  concept/TBD and their background gates are unresolved. See
  [robot-interface-register.csv](https://github.com/dylanstechmann/open-construction-equipment/blob/main/projects/bunker01/construction/robot-interface-register.csv).
- **uniStemCourseSimulators robotics course.** The course at
  `content/courses/robotics/` covers frames, kinematics, dynamics, planning
  and evidence boundaries. A parallel wave is adding a humanoid-operations
  lesson. See the
  [uniStemCourseSimulators repository](https://github.com/dylanstechmann/uniStemCourseSimulators).
- **Organoid and bioprinting lab-automation theme.** The
  [bioprinting-workbench](https://github.com/dylanstechmann/bioprinting-workbench)
  and [organoid-oxygen-lab](https://github.com/dylanstechmann/organoid-oxygen-lab)
  repositories explore research-stage tissue-model and lab-automation ideas.
  They do not establish a robot task, a lab protocol or a validated workflow.

## Required before any real operations

None of the following exists today:

1. **Owner-measured geometry** for Pocket Pal, the sample vessel, the tip box,
   the rack and the bench interface.
2. **Verified simulation** covering reach, joint limits, collision checking,
   grasp behaviour, contact and failure cases.
3. **Risk assessment** for the laboratory environment, sample handling,
   contamination, pinch points, dropped objects and emergency response.
4. **Qualified review** by robotics and laboratory-safety specialists, with
   documented acceptance criteria.
5. **Hardware safety case** including emergency stop, guarded motion, force
   and torque limits, fault handling and supervised operation.

A future real operation would also need measured grip and payload limits,
calibrated sensors, validated lab protocols and applicable approvals. A passing
digital check would still not authorize physical operation.

## Verification in this change

- The JSON parses and matches the concept schema.
- A static unittest checks the concept/unverified flags, the false
  manufacturing release, the joint-space frame structure and the absence of
  fabrication-export references.
- The documentation test checks the boundary statements and the link-only
  cross-links.
- The safe geometry module ran read-only: 13 of 14 tests passed, with one
  pre-existing part-count assertion failure (59 expected versus 141 reported)
  unrelated to this documentation change.
- No project build, simulation, render or fabrication-export command was run.
  The MCP test was skipped because it writes build artifacts under ignored
  `builds/` and Docker is unavailable.

## Boundaries

- Digital humanoid concept only: torso, two-link arms, five-digit hands and
  legs/feet. No hardware.
- No fabrication: no parts, drawings or manufacturing release are produced.
- No walking balance and no whole-body dynamics.
- No finger force or torque claim.
- Units are mm, mL and N m.
- Failed or stale builds must not expose fabrication exports.
- `manufacturing_release` remains `false`.
- Geometry authority is owner measurement.
- Pinned files and existing uncommitted work are preserved.
- Repository text uses LF endings.

## Checking symbolic custody

The two storyboard replays print each object's grasp and release frame, its
declared arm, the closing human-review frame and the SHA-256 of the source.
The field example reuses the lab's event vocabulary for an inert farm tote
label and an equipment asset tag at a mock transfer bench.

```sh
python3 scripts/audit_handoffs.py lab
python3 scripts/audit_handoffs.py field
```

The check replays the held-object state through each frame and rejects
unexplained pickups, drops, overlapping grasps and a review while an object
is held. These are checks of the authored event sequence. Reach, grip and
physical transfer remain unverified.

## Comparing task variants and exporting a readiness packet

`examples/variant-comparison-inert-transfer.json` (`pocket-pal-variant-comparison-concept/1`)
compares the same inert transfer (`farm_tote_label` and `inert_lab_carrier`)
across `manual_fixture`, `stationary_arm`, and `pocket_pal_humanoid` using
synthetic duration, energy, footprint, and supervisor-intervention assumptions
with `checked_poses: 0`, `physics_validated: false`, and
`manufacturing_release: false`.

```sh
python3 scripts/audit_handoffs.py variants
python3 scripts/export_readiness_packet.py
```

`audit_handoffs.py variants` (alias `compare-variants`) replays all three
variants under the same grasp/release/human-review custody rules and emits a
deterministic `pocket-pal-variant-scorecard/1` summary while keeping `lab` and
`field` outputs unchanged. `export_readiness_packet.py` reads
`configs/pocket_pal.json`, `configs/hardware_reference.json`, and the concept
storyboards with the Python standard library only and emits a deterministic
`pocket-pal-readiness-packet/1` payload with source SHA-256 pins, explicit
`missing` status for every `null` hardware-reference field, Stage 1-3 blockers,
concept-only OCE links (`RI-015`, `RI-019`, `RI-020`), and fail-closed
`manufacturing_release: false` and `physical_operation_authorized: false` gates.

## Sweeping inert-transfer parameters

`examples/inert-transfer-sweep.json` (`pocket-pal-inert-transfer-sweep-concept/1`)
defines a deterministic grid sweep over payload mass (2, 4, 6, 8 kg) and arm
reach (0.4, 0.6, 0.8 m) for the same three variant classes. Baseline duration
and energy are the synthetic assumptions declared by the variant comparison
fixture and re-validated through `audit_handoffs.py`; the sweep refuses to run
if they diverge. Grid cells apply explicit unitless gains to those baselines,
so the reference cell (4 kg, 0.6 m) reproduces the declared baselines exactly.

```sh
python3 scripts/sweep_inert_transfer.py
python3 scripts/sweep_inert_transfer.py --output sweep.json --expect-pin sweep_fixture=<sha256>
```

The script uses the Python standard library only and emits a deterministic
`pocket-pal-inert-transfer-sweep/1` payload with `symbolic_model_only: true`,
`checked_poses: 0`, `physics_validated: false`, `measured_capability: false`,
`manufacturing_release: false`, per-variant descriptive min/max across the
grid, and SHA-256 pins for both source fixtures. Pin mismatches, unknown pin
keys, and malformed or tampered fixtures exit 1. No IK/FK solve, physics
simulation, collision check, hardware trial or capability claim is performed.
