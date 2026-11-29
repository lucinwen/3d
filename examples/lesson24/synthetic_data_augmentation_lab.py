#!/usr/bin/env python3
"""Lesson 24: synthetic point/mesh augmentation invariants. Python 3.10+, stdlib only."""
from __future__ import annotations
import argparse, json, math, platform
from pathlib import Path

LABELS = {0: "seat", 1: "left_leg", 2: "right_leg", 3: "back"}
MIRROR_LABEL = {0: 0, 1: 2, 2: 1, 3: 3}

def dot(a, b): return sum(x*y for x, y in zip(a, b))
def norm(v): return math.sqrt(dot(v, v))
def normalize(v):
    n = norm(v)
    if n < 1e-12: raise ValueError("zero_normal")
    return tuple(x/n for x in v)
def add(a, b): return tuple(x+y for x, y in zip(a, b))
def sub(a, b): return tuple(x-y for x, y in zip(a, b))
def scale(v, s): return tuple(x*s for x in v)
def dist(a, b): return norm(sub(a, b))
def rot_z(v, theta):
    c, s = math.cos(theta), math.sin(theta)
    x, y, z = v
    return (c*x-s*y, s*x+c*y, z)

def make_chair():
    # Tiny synthetic point sample; right-handed Z-up; metres.
    points = [(-.25,-.22,.45),(.25,-.22,.45),(-.25,.22,.45),(.25,.22,.45),
              (-.25,-.22,0),(.25,-.22,0),(-.25,.22,0),(.25,.22,0),
              (-.25,.22,.9),(.25,.22,.9)]
    labels = [0,0,0,0,1,2,1,2,3,3]
    normals = [(0,0,1)]*4 + [(0,0,-1)]*4 + [(0,1,0)]*2
    faces = [(0,1,2),(1,3,2),(4,5,0),(5,1,0),(6,7,2),(7,3,2)]
    return {"points":points,"labels":labels,"normals":normals,"faces":faces,
            "label_names":LABELS.copy(),"unit":"m","coordinate_system":"right-handed Z-up"}

def transform(data, theta=0.0, translation=(0,0,0), uniform_scale=1.0):
    if uniform_scale <= 0: raise ValueError("scale_must_be_positive")
    out = {**data}
    out["points"] = [add(scale(rot_z(p,theta),uniform_scale),translation) for p in data["points"]]
    out["normals"] = [normalize(rot_z(n,theta)) for n in data["normals"]]
    return out

def mirror_x(data):
    out = {**data}
    out["points"] = [(-p[0],p[1],p[2]) for p in data["points"]]
    out["normals"] = [normalize((-n[0],n[1],n[2])) for n in data["normals"]]
    out["labels"] = [MIRROR_LABEL[x] for x in data["labels"]]
    # Reflection determinant is negative: reverse triangle winding.
    out["faces"] = [tuple(reversed(face)) for face in data["faces"]]
    return out

def dropout(data, keep_indices):
    out = {**data}
    out["points"] = [data["points"][i] for i in keep_indices]
    out["labels"] = [data["labels"][i] for i in keep_indices]
    out["normals"] = [data["normals"][i] for i in keep_indices]
    # Arbitrary point removal invalidates original mesh faces: explicitly output a point cloud.
    out["faces"] = []
    out["representation"] = "point_cloud"
    return out

def procedural_chair(seed, width, depth, seat_height, back_height):
    # New parameterized asset, not a transformed copy of the source asset.
    w,d,h,b = width,depth,seat_height,back_height
    points = [(-w/2,-d/2,h),(w/2,-d/2,h),(-w/2,d/2,h),(w/2,d/2,h),
              (-w/2,-d/2,0),(w/2,-d/2,0),(-w/2,d/2,0),(w/2,d/2,0),
              (-w/2,d/2,h+b),(w/2,d/2,h+b)]
    labels = [0,0,0,0,1,2,1,2,3,3]
    normals = [(0,0,1)]*4 + [(0,0,-1)]*4 + [(0,1,0)]*2
    faces = [(0,1,2),(1,3,2),(4,5,0),(5,1,0),(6,7,2),(7,3,2)]
    return {"asset_id":f"procedural-chair-{seed}","points":points,"labels":labels,
            "normals":normals,"faces":faces,"label_names":LABELS.copy(),"unit":"m",
            "coordinate_system":"right-handed Z-up",
            "parameters":{"width":w,"depth":d,"seat_height":h,"back_height":b}}

def assert_aligned(data):
    n = len(data["points"])
    if len(data["labels"]) != n or len(data["normals"]) != n:
        raise ValueError("point_label_normal_alignment_failed")
    if any(label not in data["label_names"] for label in data["labels"]):
        raise ValueError("unknown_semantic_label")
    if any(abs(norm(normal)-1)>1e-6 for normal in data["normals"]):
        raise ValueError("normal_not_unit")
    if any(min(face)<0 or max(face)>=n for face in data["faces"]):
        raise ValueError("face_index_out_of_range")

def run():
    source = make_chair()
    assert_aligned(source)
    rigid = transform(source,theta=math.pi/2,translation=(1.0,2.0,.5))
    pairs = [(0,1),(0,4),(2,8),(5,9)]
    rigid_error = max(abs(dist(source["points"][i],source["points"][j]) -
                           dist(rigid["points"][i],rigid["points"][j])) for i,j in pairs)
    assert rigid_error < 1e-9
    scaled = transform(source,uniform_scale=1.2)
    scale_error = max(abs(dist(scaled["points"][i],scaled["points"][j]) -
                           1.2*dist(source["points"][i],source["points"][j])) for i,j in pairs)
    assert scale_error < 1e-9
    mirrored = mirror_x(source)
    assert_aligned(mirrored)
    mirror_counts = {LABELS[k]:mirrored["labels"].count(k) for k in LABELS}
    assert mirror_counts["left_leg"] == source["labels"].count(2)
    assert mirror_counts["right_leg"] == source["labels"].count(1)
    partial = dropout(source,[0,1,4,5,8])
    assert_aligned(partial) and partial["faces"] == []
    generated = procedural_chair(2401,.62,.58,.47,.52)
    assert_aligned(generated)
    label_hist = {LABELS[k]:source["labels"].count(k) for k in sorted(LABELS)}
    bounds = {axis:[min(p[i] for p in source["points"]),max(p[i] for p in source["points"])]
              for i,axis in enumerate("xyz")}
    checks = {
        "rigid_transform_preserves_pairwise_distances": rigid_error < 1e-9,
        "uniform_scale_scales_distances": scale_error < 1e-9,
        "mirror_remaps_left_right_semantics": True,
        "mirror_reverses_face_winding": all(tuple(reversed(new)) == old
                                             for old,new in zip(source["faces"],mirrored["faces"])),
        "dropout_keeps_point_label_normal_alignment":
            len(partial["points"]) == len(partial["labels"]) == len(partial["normals"]),
        "dropout_does_not_claim_original_mesh_topology": partial["faces"] == [],
        "procedural_asset_has_distinct_asset_identity":
            generated["asset_id"] != "source-chair-001"
    }
    assert all(checks.values())
    return {
        "experiment":"synthetic geometry/label invariants; no real dataset or model training",
        "python_version":platform.python_version(),
        "coordinate_system":"right-handed Z-up","unit":"metres",
        "source_asset":{"asset_id":"source-chair-001","point_count":len(source["points"]),
            "face_count":len(source["faces"]),"label_histogram":label_hist,"bounds":bounds},
        "augmentation_cases":{
            "rigid":{"theta_rad":math.pi/2,"translation_m":[1,2,.5],
                     "pairwise_distance_max_abs_error_m":rigid_error},
            "uniform_scale":{"factor":1.2,"pairwise_distance_max_abs_error_m":scale_error},
            "mirror_x":{"label_histogram":mirror_counts,"face_winding_reversed":True},
            "point_dropout":{"kept_indices":[0,1,4,5,8],"output_point_count":len(partial["points"]),
                             "topology_output":"discarded; point-cloud representation"}},
        "procedural_generation":{"asset_id":generated["asset_id"],
            "parameters":generated["parameters"],"point_count":len(generated["points"])},
        "checks":checks,
        "limits":[
            "tiny hand-authored point/triangle fixture only; not a production mesh augmentation library",
            "no self-intersection, manifoldness, collision, texture UV or physics validation",
            "dropout invalidates mesh faces; output is explicitly a point-cloud representation",
            "procedural generator is a minimal parameterized chair, not a realistic CAD/asset generator",
            "no neural training, sim-to-real evaluation or measured generalization improvement"
        ]
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = json.dumps(run(),ensure_ascii=False,indent=2,allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(output,encoding="utf-8")
    print(output,end="")
