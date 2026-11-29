import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONCEPT_PATH = ROOT / "docs" / "assets" / "lab-ops-task.json"
DOC_PATH = ROOT / "docs" / "lab-operations-concept.md"
INDEX_PATH = ROOT / "docs" / "index.html"


def walk(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item)
    elif isinstance(value, str):
        yield value


class LabOpsConceptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = CONCEPT_PATH.read_bytes()
        cls.data = json.loads(cls.raw.decode("utf-8"))
        cls.doc = DOC_PATH.read_text(encoding="utf-8")
        cls.index = INDEX_PATH.read_text(encoding="utf-8")

    def test_json_parses_and_uses_lf(self):
        self.assertNotIn(b"\r\n", self.raw)
        self.assertIsInstance(self.data, dict)

    def test_concept_and_verification_flags(self):
        data = self.data
        self.assertEqual(data["schema"], "pocket-pal-lab-ops-concept/1")
        self.assertIsNone(data["build_id"])
        self.assertTrue(data["concept_only"])
        self.assertEqual(data["verification_status"], "unverified")
        self.assertIn("concept", data["status"])
        flags = data["verification"]
        self.assertTrue(flags)
        self.assertTrue(all(value is False for value in flags.values()))
        self.assertEqual(data["path_sampling"]["status"], "not_generated")
        self.assertEqual(data["path_sampling"]["total_checked_poses"], 0)
        self.assertIsNone(data["path_sampling"]["failed_segments"])
        self.assertIsNone(data["duration_seconds"])
        self.assertIsNone(data["source_sha256"])

    def test_manufacturing_release_false_and_blockers(self):
        readiness = self.data["physical_readiness"]
        self.assertIs(readiness["manufacturing_release"], False)
        self.assertGreater(readiness["blocker_count"], 0)
        self.assertEqual(len(readiness["blockers"]), readiness["blocker_count"])

    def test_frames_are_symbolic_concept_waypoints(self):
        frames = self.data["frames"]
        self.assertGreaterEqual(len(frames), 8)
        phases = set()
        held = set()
        events = set()
        for index, frame in enumerate(frames):
            self.assertEqual(frame["index"], index)
            self.assertTrue(frame["label"])
            self.assertTrue(frame["phase"])
            self.assertIn("dialogue", frame)
            self.assertEqual(frame["concept_status"], "CONCEPT/UNVERIFIED")
            self.assertIn("held_object", frame)
            self.assertIn("event", frame)
            waypoint = frame["waypoint"]
            self.assertEqual(waypoint["provenance"], "CONCEPT/UNVERIFIED")
            for side in ("left_arm", "right_arm"):
                arm = waypoint[side]
                self.assertGreaterEqual(arm["grip_opening_mm"], 0.0)
                self.assertLessEqual(arm["grip_opening_mm"], 130.0)
                self.assertGreaterEqual(arm["shoulder_yaw_deg"], -180.0)
                self.assertLessEqual(arm["shoulder_yaw_deg"], 180.0)
                self.assertGreaterEqual(arm["shoulder_pitch_deg"], -90.0)
                self.assertLessEqual(arm["shoulder_pitch_deg"], 90.0)
                self.assertGreaterEqual(arm["elbow_pitch_deg"], -180.0)
                self.assertLessEqual(arm["elbow_pitch_deg"], 0.0)
                self.assertEqual(len(arm["tool_euler_deg"]), 3)
            phases.add(frame["phase"])
            if frame["held_object"]:
                held.add(frame["held_object"])
            if frame["event"]:
                events.add(frame["event"])
        self.assertIn("sample_handoff", phases)
        self.assertIn("tip_box_transfer", phases)
        self.assertEqual(held, {"sample_vessel", "pipette_tip_box"})
        self.assertTrue({"grasp", "release", "human_review_required"} <= events)
        self.assertEqual(frames[-1]["event"], "human_review_required")

    def test_no_fabrication_export_references(self):
        keys = set()
        strings = []
        for item in walk(self.data):
            if isinstance(item, str):
                strings.append(item)
            else:
                keys.add(item)
        self.assertNotIn("export_files", keys)
        self.assertNotIn("fabrication_exports", keys)
        joined = "\n".join(strings).lower()
        for token in (".step", ".stl", "assembly.step", "parts/", "export_files"):
            self.assertNotIn(token, joined)

    def test_documentation_boundaries_and_cross_links(self):
        doc = self.doc
        lower = doc.lower()
        for phrase in (
            "concept-only",
            "no hardware",
            "no fabrication",
            "manufacturing release",
            "protein-shake",
            "generated or verified",
            "owner-measured geometry",
            "risk assessment",
            "qualified review",
            "hardware safety case",
        ):
            self.assertIn(phrase, lower)
        self.assertIn("protein-shake storyboard remains the only built task", lower)
        self.assertIn("manufacturing_release: false", doc)
        self.assertIn("CONCEPT/UNVERIFIED", doc)
        for link in (
            "https://github.com/dylanstechmann/open-construction-equipment/blob/main/projects/bunker01/construction/robot-interface-register.csv",
            "https://github.com/dylanstechmann/uniStemCourseSimulators",
            "https://github.com/dylanstechmann/bioprinting-workbench",
            "https://github.com/dylanstechmann/organoid-oxygen-lab",
        ):
            self.assertIn(link, doc)
        self.assertNotIn(b"\r\n", DOC_PATH.read_bytes())

    def test_index_links_the_concept_page(self):
        self.assertIn('href="lab-operations-concept.md"', self.index)


if __name__ == "__main__":
    unittest.main()
