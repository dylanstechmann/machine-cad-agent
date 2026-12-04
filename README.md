# Machine CAD Agent

Open source mechanical CAD that an LLM can edit, rebuild, measure, inspect with a
VLM, and export through Python and MCP. A personal hobby and learning project,
developed with AI assistance.

## Meet Pocket Pal

The example is an original **Game Boy Color inspired humanoid robot**. Its
console shell is the torso and expressive face. It has pinned shoulders and
elbows, two-link arms, five-digit curling hands, hip and knee joints, and feet
with five individually modeled toes. The source produces solid CAD and a
complete kinematic storyboard for preparing a vegan protein shake:

1. Walk to a low preparation station and introduce itself.
2. Unscrew the protein container cap and park it.
3. Open a portable battery-powered blender and pour an initial water portion.
4. Measure and transfer **two or three scoops** with an angled dip and bowl-centered tip.
5. Top up water while reserving headspace.
6. Retrieve the blender cap, follow a nominal helical thread path, and apply a
   proposed torque feedback policy.
7. Leave the power button to an independent human, who blends, drinks and
   thanks Pocket Pal. Optional browser speech supplies the robot's voice.

![Generated Pocket Pal CAD view](docs/preview.png)

**This is a running digital concept.** No physical robot, motor controller,
fluid simulation or calibrated purchased blender is connected. Walking remains
a leg-kinematic storyboard; balance and whole-body dynamics remain to be
developed. Finger curl follows the task's grasp-aperture command as a geometric
pose, without finger-joint torque, force or slip simulation. Held objects move
with explicit transforms, and arm reach is solved numerically. The cap profiles
and torque limits are nominal inputs. They do not establish that a real cap
will be tight, undamaged or easy to reopen.

[Humanoid engineering references and the initial hardware plan](docs/HUMANOID_DESIGN_REFERENCES.md)
compares published skeletons, arms, dexterous hands, soft pads and simulation
assets, with direct CAD/BOM links, reuse terms and an under-$1,000 first stage.

The [research-lab operations concept](docs/lab-operations-concept.md) is a
static, unverified storyboard connecting Pocket Pal to sample-vessel handoff,
pipette-tip box transfer and construction-interface ideas, plus a symbolic
inert-transfer parameter sweep. These add no generated poses, collision
evidence or capability claims.

## Run it

Prerequisite: Docker with Compose v2 running. The pinned CadQuery runtime uses
Open CASCADE for solid modeling. No paid CAD application or host Python is needed.

```powershell
.\run.ps1
```

On macOS/Linux, use `./run.sh`. This builds the runtime, generates a
`pass / fail / pass` example, and starts **http://127.0.0.1:8765**.
The fault intentionally requests 700 mL in a roughly 658 mL cup. Its report and
previews remain available, while STEP/STL exports are withheld. This is a
deterministic pipeline exercise, not an autonomous engineering benchmark.

The viewer provides an orbitable scene, play/pause and a pose slider, recipe
state, optional voice, a simulated human handoff, diagnostic revisions and
downloads. A public, static version of Pocket Pal's animated scene is published
at [dylanstechmann.github.io/machine-cad-agent](https://dylanstechmann.github.io/machine-cad-agent/).
It includes a replay-delay control and browser-only handoff. Neither viewer
controls hardware.

The Pages workflow packages the generated key poses into one animated GLB after
the CAD demo passes. To regenerate the static assets from a local successful
build, run `python scripts/build_github_pages_demo.py`; generated site assets are
checked in under `docs/assets/` so the published demo is inspectable and
downloadable from the repository.

```powershell
.\run.ps1 test          # Geometry, STEP and real stdio MCP checks
.\run.ps1 build         # Canonical robot build
.\run.ps1 parameters    # Defaults and strict override schema
.\run.ps1 stop          # Stop the local viewer
```

Source and config are mounted into the container. Python edits take effect on
the next build. Rebuild the image after changing dependencies. Generated files
belong in ignored `builds/`.

## Give the AI a large role

### Physics and reinforcement learning

The project now includes a MuJoCo/Gymnasium environment and CPU PPO training
for a supported arm's local wrist reach under gravity and finite motor torque.
It records held-out results against motors-off, powered hold, random-command
and analytic-IK setpoint baselines, plus effort/contact diagnostics and replay.

```powershell
.\run.ps1 sim-train --steps 65536 --seed 7 --evaluation-episodes 24
.\run.ps1 sim-inspect
```

Open **Physics & learning** in the local viewer. The owned NIJ blender's advertised
78 mm diameter / 254.8 mm height forms an exterior obstacle. Orgain Vanilla Bean
is the baseline, chocolate the alternative. Actual fill, cap interfaces and
scoop calibration remain unmeasured; the earlier CAD storyboard uses nominal
vessels. STEP/STL files are design studies, with manufacturing release pending.

[Simulation, hardware evidence and fabrication plan](docs/SIMULATION.md) explains
the implemented scope and the next grasp/cap/transfer/walking curricula.

### CAD agent tools

The CAD source is the editable design. The agent can change part geometry,
dimensions, poses and check logic, then obtain numerical and visual feedback.
MCP exposes the same reproducible operations used by the CLI and CI.

```powershell
.\scripts\register-codex.ps1
```

Start a fresh Codex session in this trusted project to load `machine_cad_agent`.
The script registers this checkout's Docker stdio server and supplies 30-second
startup and 180-second tool timeouts when unset. The server needs no API key;
the client supplies the LLM/VLM. Other MCP clients can launch:

```text
docker compose --project-directory /absolute/path/to/machine-cad-agent -f /absolute/path/to/machine-cad-agent/compose.yaml run --rm -T dev python -m machine_cad.mcp_server
```

| Tool | Feedback |
| --- | --- |
| `get_parameters` | Defaults and permitted overrides: mm, mL, N m |
| `check_model` | Solid, kinematic, recipe and selected collision checks |
| `build_model` | Rebuild CAD, motion scenes, views, reports and gated exports |
| `inspect_model` | Full report, scope, source/input provenance and file hashes |
| `measure_part` | Actual solid bounds, volume and placement |
| `render_views` | Native PNG images for VLM inspection |
| `get_sequence` | Paged tool poses, held objects, fill states and cap paths |
| `get_motion_report` | Paged interval checks, sampling policy, spacing and failures |
| `render_motion_failure` | Native PNG of a failing intermediate sample, when reachable |
| `export_files` | STEP/STL/BOM paths for a fresh passing build |
| `get_hardware_reference` | Product facts, unknown measurements and manufacturing blockers |
| `train_reach_policy` | Bounded CPU PPO physics experiment with held-out baselines |
| `get_simulation_report` | Results, domain assumptions, diagnostics and run freshness |
| `render_simulation` | Native PNG of the physics scene or final evaluated policy pose |

Example agent task:

> Make a trial using two scoops. Read the recipe and motion report, inspect the
> robot front and scoop-transfer images, and list exports if the digital checks
> pass. Leave the canonical configuration unchanged until the trial is reviewed.

Use `get_motion_report` to inspect the intermediate route. When an interval
fails, its report names the source/destination poses, sample fraction and
overlapping parts. `render_motion_failure` supplies a native diagnostic image.
Both paged tools return a next-page index to keep agent feedback manageable.

Overrides affect only that build. Persistent edits go in `configs/pocket_pal.json`
or Python. A source/config change makes previous outputs stale. Follow
[AGENTS.md](AGENTS.md) for revision discipline.

## What is implemented

- Named, separate humanoid hand and foot components, joints, task fixtures and
  volume illustrations; the full part list is recorded in each build BOM.
- Hollow shell, faceplate, screen, controls and speaker/battery packaging.
- Two-link arms with analytic IK/FK, explicit world tool orientation, pinned
  shoulder/elbow housings, and five two-phalanx fingers per hand. Grasp-aperture
  commands curl the digits for storyboard poses; finger forces and independent
  motor control are not simulated. Wrist orientation represents a future
  three-axis gimbal; motor selection and detailed transmission are outstanding.
- Two-link sagittal leg poses with pinned hip/knee housings, ankle bearings,
  planted/swing feet and five visible toe segments per foot. Toe flexion,
  balance and walking dynamics remain future simulation work.
- Intermediate geometric sampling, with fresh IK/FK at each sample. Thread yaw
  retains its winding, a tipped scoop keeps its bowl over the cup, and grasp,
  release and recipe events remain discrete.
- Protein jar, measured hemispherical scoop, water carafe, portable-blender
  envelopes, cap parking pads and fixture packaging.
- Default recipe: 200 mL initial water, 3 × 30 mL nominal scoop volume, 210 mL
  top-up, 500 mL fill and about 158 mL geometric headspace. Powder displacement
  is a conservative recipe input, not a mass or dissolution measurement.
- Each water pour records requested and delivered millilitres from the carafe.
  The storyboard holds the handoff when starting water exceeds its capacity or the pours run short.
- Nominal cap rotation coupled to axial thread pitch. A pure feedback function
  stops at the proposed seated torque target, or faults at the hard stop,
  excessive axial error or invalid feedback. It drives no actuator.
- Six PNG/SVG views, a GLB per key pose, assembly and individual STEP files,
  printable/fixture-study STL files, CSV BOM and JSON recipe/motion/report data.
- A separate `trajectory.json` records interval counts, observed spacing,
  collision evidence, sampling limits and build/source provenance. Up to four
  failing intermediate poses receive diagnostic PNG/GLB previews.
- Digital checks and a failure export gate, exercised through real MCP stdio.

STEP files can be edited or inspected in open source FreeCAD or another CAD
application. CadQuery is the primary automation layer; Blender remains useful
for presentation. The character uses original geometry without copied games
or brand artwork.

## Source and evidence

| File | Role |
| --- | --- |
| `model.py` | Named solid geometry and rigid placements |
| `kinematics.py` | Arm IK/FK, leg solving and tool transforms |
| `sequence.py` | Task states, recipe accounting, cap path and torque policy |
| `trajectory.py` | Interpolation, discrete ownership/events and sample subdivision |
| `collisions.py` | Conservative box pruning and cached exact intersection volumes |
| `validation.py` | Bounded digital checks and explicit failure details |
| `pipeline.py` | Export gate, previews and build provenance |
| `mcp_server.py` | Agent tools with structured results and native images |
| `web/` | Local artifact viewer and browser handoff simulation |
| `tests/` | Digital geometry and protocol checks |

Passing means the **listed checks** passed. Key poses and sampled intermediate
poses check limbs against the body/station/objects, objects against the
body/station/other objects, and the body against the worktop. Foot clearance,
held transforms and recipe bounds are also checked. Internal robot
self-collisions and intentional mounting interfaces are excluded. Individual
finger and toe solids are checked at task key poses; intended finger contact
with the currently held object is allowed. Intermediate route samples check
the wrist/palm and main limb/foot envelopes, not every digit separately.
Finite sampling does not certify continuous or all-pairs collision freedom.
Purchased fit, clamping forces,
strength, food-contact materials, dosing, spill handling, sensors, motor drive,
walking balance and physical cap torque require further engineering.

[Validation record](docs/VALIDATION.md) distinguishes agent-run evidence from
physical development. GitHub CI builds the pinned runtime, runs the tests and
the overfill demo, and retains artifacts for seven days. Build IDs identify
effective parameters, source and dependency versions; serialization timestamps
are not promised to be byte-identical.

CI derives its runtime Dockerfile through the
[Docker Official Images mirror on ECR Public](https://aws.amazon.com/blogs/containers/docker-official-images-now-available-on-amazon-elastic-container-registry-public/),
preserving the canonical pinned base digest. This avoids shared runner Docker
Hub pull limits; local Compose uses the canonical Dockerfile.

The sampling policy uses at least four subdivisions per interval, with more
for translation, rotation and jaw travel. Its 20 mm translation allowance,
15 degree angle target and 5 mm jaw target guide subdivision; the report also
gives observed tool spacing. These are not bounds on all IK link sweeps. If
the 4,096-interior-sample budget is exhausted or an ownership transition is
undefined, the report is incomplete and fabrication exports are withheld.
Source changes during inspection/generation also prevent publication of a
passing revision. Direct viewer STEP/STL URLs enforce freshness and passing
status, alongside the MCP export gate.

## Credits

[CadQuery](https://cadquery.readthedocs.io/en/stable/) and Open CASCADE,
[MCP Python SDK](https://py.sdk.modelcontextprotocol.io/),
[CairoSVG](https://cairosvg.org/), Google's
[model-viewer](https://modelviewer.dev/) and
[Codex MCP documentation](https://developers.openai.com/codex/mcp/).
The viewer's bundled license and source metadata are in `web/vendor/`.
Project source is MIT licensed; dependencies retain their licenses.
