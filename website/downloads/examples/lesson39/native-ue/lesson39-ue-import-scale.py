"""UE editor commandlet probe for the unit-scale branch of the P04 example."""

import json
from math import isclose
from pathlib import Path

import unreal


def write_box(path, dimensions):
    x, y, z = dimensions
    vertices = [(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0),
                (0, 0, z), (x, 0, z), (x, y, z), (0, y, z)]
    faces = [(1, 3, 2), (1, 4, 3), (5, 6, 7), (5, 7, 8),
             (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6),
             (3, 4, 8), (3, 8, 7), (4, 1, 5), (4, 5, 8)]
    lines = ["o " + path.stem]
    lines.extend(f"v {a} {b} {c}" for a, b, c in vertices)
    lines.extend(f"f {a} {b} {c}" for a, b, c in faces)
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def import_box(path):
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = "/Game/Teaching/Lesson39"
    task.destination_name = path.stem
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    items = [item for item in task.get_objects() if isinstance(item, unreal.StaticMesh)]
    if len(items) != 1:
        raise RuntimeError(f"{path.name}: expected one static mesh, got {len(items)}")
    return items[0]


def read_dimensions(mesh):
    box = mesh.get_bounding_box()
    side = box.max - box.min
    return sorted(round(float(value), 6) for value in (side.x, side.y, side.z))


def main():
    root = (Path(unreal.Paths.project_saved_dir()) / "Lecture39Scale").resolve()
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, numbers in (("P04_MeterNumbers", (0.60, 0.40, 0.40)),
                          ("P04_CentimeterNumbers", (60.0, 40.0, 40.0))):
        source = root / (name + ".obj")
        write_box(source, numbers)
        imported = import_box(source)
        dimensions = read_dimensions(imported)
        if not all(isclose(a, b, abs_tol=0.001) for a, b in zip(dimensions, sorted(numbers))):
            raise RuntimeError(f"{name}: observed extents {dimensions}, units match expectation only with this import path")
        rows.append({"source": source.name, "asset": imported.get_path_name(),
                     "source_numeric_extents": sorted(numbers), "imported_extents_cm": dimensions})
    ratio = [round(right / left, 4) for left, right in zip(
        rows[0]["imported_extents_cm"], rows[1]["imported_extents_cm"])]
    if ratio != [100.0, 100.0, 100.0]:
        raise RuntimeError(f"Unexpected extent ratio: {ratio}")
    report = {"engine": str(unreal.SystemLibrary.get_engine_version()),
              "scope": "headless editor OBJ import and StaticMesh bounding box; no runtime, FBX, collision, or performance check",
              "assets": rows, "corrected_scale_ratio": ratio}
    output = root / "ue-import-scale-report.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("LESSON39_SCALE_REPORT " + str(output))


if __name__ == "__main__":
    main()
