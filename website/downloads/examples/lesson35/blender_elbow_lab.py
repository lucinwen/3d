"""Build and measure the Lesson 35 Blender armature fixture."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def make_armature():
    rig_data = bpy.data.armatures.new("ElbowRig")
    rig = bpy.data.objects.new("ElbowRig", rig_data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    rig.show_in_front = True
    bpy.ops.object.mode_set(mode="EDIT")
    upper = rig_data.edit_bones.new("upper")
    upper.head, upper.tail = (0, 0, 0), (0, 1, 0)
    fore = rig_data.edit_bones.new("fore")
    fore.head, fore.tail = (0, 1, 0), (0, 2, 0)
    fore.parent = upper
    fore.use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def make_sleeve(rig, name, z_offset, fore_weights, deform_volume=False):
    corners = ((0.25, 0.10), (-0.25, 0.10), (-0.25, -0.10), (0.25, -0.10))
    heights = (0, 0.5, 1, 1.5, 2)
    vertices = [(x, y, z + z_offset) for y in heights for x, z in corners]
    faces = [(0, 1, 2, 3), (19, 18, 17, 16)]
    for ring in range(len(heights) - 1):
        for i in range(4):
            a, b = 4 * ring + i, 4 * ring + (i + 1) % 4
            faces.append((a + 4, b + 4, b, a))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    color = (0.12, 0.57, 0.93, 1) if deform_volume else (0.9, 0.34, 0.13, 1)
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    mesh.materials.append(material)
    upper = obj.vertex_groups.new(name="upper")
    fore = obj.vertex_groups.new(name="fore")
    for ring, weight in enumerate(fore_weights):
        ring_ids = list(range(ring * 4, ring * 4 + 4))
        if weight < 1:
            upper.add(ring_ids, 1 - weight, "REPLACE")
        if weight > 0:
            fore.add(ring_ids, weight, "REPLACE")
    mod = obj.modifiers.new("Elbow deform", "ARMATURE")
    mod.object = rig
    mod.use_bone_envelopes = False
    mod.use_vertex_groups = True
    mod.use_deform_preserve_volume = deform_volume
    return obj


def edge_at_elbow(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return mesh.data.vertices[8].co.copy(), mesh.data.vertices[9].co.copy()


def rounded(values):
    return [round(float(value), 6) for value in values]


def measure_rotation(scene, cases):
    samples = []
    for frame, degrees in ((1, 0), (25, 90), (49, 150)):
        scene.frame_set(frame)
        row = {"frame": frame, "elbow_deg": degrees}
        for obj in cases:
            first, second = edge_at_elbow(obj)
            row[obj.name] = {
                "vertex_8_m": rounded(first),
                "elbow_edge_width_m": round((first - second).length, 6),
            }
        angle = math.radians(degrees)
        pivot = Vector((0, 1, 0.1))
        original = Vector((0.25, 0, 0))
        rotated = Vector((0.25 * math.cos(angle), 0.25 * math.sin(angle), 0))
        expected = pivot + 0.5 * (original + rotated)
        if (edge_at_elbow(cases[0])[0] - expected).length > 1e-6:
            raise AssertionError(f"Skinning position disagrees with LBS derivation at frame {frame}")
        expected_width = 0.5 * math.cos(angle / 2)
        if abs(row["LBS"]["elbow_edge_width_m"] - expected_width) > 1e-6:
            raise AssertionError(f"LBS edge width differs at frame {frame}")
        if abs(row["PreserveVolume"]["elbow_edge_width_m"] - 0.5) > 1e-6:
            raise AssertionError(f"Preserve Volume should retain width in this fixture at frame {frame}")
        if abs(row["HardSplit"]["elbow_edge_width_m"] - 0.5) > 1e-6:
            raise AssertionError(f"The hard-split seam rides rigidly at frame {frame}")
        samples.append(row)
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.frame_end = 49
    rig = make_armature()
    smooth = (0, 0, 0.5, 1, 1)
    cases = (
        make_sleeve(rig, "LBS", 0.0, smooth),
        make_sleeve(rig, "PreserveVolume", 0.5, smooth, deform_volume=True),
        make_sleeve(rig, "HardSplit", -0.5, (0, 0, 0, 1, 1)),
    )
    fore = rig.pose.bones["fore"]
    fore.rotation_mode = "XYZ"
    for frame, degrees in ((1, 0), (25, 90), (49, 150)):
        fore.rotation_euler.z = math.radians(degrees)
        fore.keyframe_insert("rotation_euler", frame=frame)
    samples = measure_rotation(scene, cases)
    scene.frame_set(25)
    for space in (area.spaces.active for screen in bpy.data.screens for area in screen.areas if area.type == "VIEW_3D"):
        space.shading.color_type = "MATERIAL"
        space.region_3d.view_location = (0, 0.85, 0)
        space.region_3d.view_distance = 3.6
        space.region_3d.view_rotation = (1, 0, 0, 0)

    report = {
        "blender_version": bpy.app.version_string,
        "units": "m",
        "bone_pivot_xy": [0, 1],
        "probe_vertex_indices": [8, 9],
        "samples": samples,
        "interpretation": "Hinge cross-section only. Hard split can still kink between rings.",
    }
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve() / "elbow-skinning.blend"))
    (args.output / "blender-elbow-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
