"""Independent ground truth for the synthetic arm and rejected rig inputs."""
import copy
import json
from pathlib import Path
import unittest

from examples.lesson34.rigging_lab import evaluate


FIXTURE = Path(__file__).with_name("rig-fixture.json")


class RiggingLabTest(unittest.TestCase):
    def setUp(self):
        self.rig = json.loads(FIXTURE.read_bytes())
        self.joints = {joint["joint_id"]: joint for joint in self.rig["joints"]}

    def test_shuffled_hierarchy_and_hand_origins(self):
        report = evaluate(self.rig)
        self.assertEqual(report["joint_order"], ["j-root", "j-upper", "j-forearm", "j-hand", "j-socket"])
        self.assertEqual(report["joint_origins_m"]["j-hand"], {
            "rest": [1.9, 1.0, 0.0], "bind": [1.0, 1.9, 0.0], "pose": [1.5, 1.4, 0.0]
        })
        self.assertEqual(report["joint_origins_m"]["j-socket"], report["joint_origins_m"]["j-hand"])

    def test_bind_identity_and_quaternion_sign(self):
        report = evaluate(self.rig)
        self.assertLess(report["bind_identity_max_position_error_m"], 1e-12)
        self.assertLess(report["bind_identity_max_basis_component_error"], 1e-12)
        rotation = self.joints["j-upper"]["bind_local"]["rotation_xyzw"]
        self.joints["j-upper"]["bind_local"]["rotation_xyzw"] = [-value for value in rotation]
        self.assertEqual(evaluate(self.rig), report)

    def test_disconnected_cycle(self):
        self.joints["j-upper"]["parent_id"] = "j-forearm"
        with self.assertRaisesRegex(ValueError, "cycle in joint hierarchy"):
            evaluate(self.rig)

    def test_unknown_parent(self):
        self.joints["j-upper"]["parent_id"] = "j-absent"
        with self.assertRaisesRegex(ValueError, "unknown parent"):
            evaluate(self.rig)

    def test_unapproved_root_and_parent(self):
        self.joints["j-hand"]["parent_id"] = None
        with self.assertRaisesRegex(ValueError, "exactly one root"):
            evaluate(self.rig)
        self.joints["j-hand"]["parent_id"] = "j-upper"
        with self.assertRaisesRegex(ValueError, "requires parent forearm_l"):
            evaluate(self.rig)

    def test_duplicate_ids_and_names(self):
        duplicate = copy.deepcopy(self.joints["j-hand"])
        self.rig["joints"].append(duplicate)
        with self.assertRaisesRegex(ValueError, "duplicate joint_id"):
            evaluate(self.rig)
        duplicate["joint_id"] = "j-other"
        with self.assertRaisesRegex(ValueError, "duplicate name"):
            evaluate(self.rig)

    def test_invalid_rotation_and_nonfinite_translation(self):
        local = self.joints["j-root"]["rest_local"]
        local["rotation_xyzw"] = [0, 0, 0, 0]
        with self.assertRaisesRegex(ValueError, "unit length"):
            evaluate(self.rig)
        local["rotation_xyzw"] = [0, 0, 0, 1]
        local["translation_m"] = [float("inf"), 0, 0]
        with self.assertRaisesRegex(ValueError, "must be finite"):
            evaluate(self.rig)

    def test_profile_and_unsupported_transform(self):
        self.rig["coordinates"]["length_unit"] = "cm"
        with self.assertRaisesRegex(ValueError, "coordinate convention"):
            evaluate(self.rig)
        self.rig["coordinates"]["length_unit"] = "m"
        self.joints["j-root"]["bind_local"]["scale"] = [2, 1, 1]
        with self.assertRaisesRegex(ValueError, "scale and shear"):
            evaluate(self.rig)

    def test_unknown_pose_joint(self):
        self.rig["pose_local_overrides"]["j-absent"] = self.joints["j-hand"]["rest_local"]
        with self.assertRaisesRegex(ValueError, "unknown pose joint"):
            evaluate(self.rig)


if __name__ == "__main__":
    unittest.main()
