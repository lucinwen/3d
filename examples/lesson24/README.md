# Lesson 24 Engineering Lab

## Purpose
A tiny standard-library-only exercise for checking selected geometry/label invariants under rigid transforms, uniform scaling, reflection, point dropout, and simple procedural asset generation.

## Requirements
- Python 3.10+
- Standard library only
- No Blender, NumPy, PyTorch, GPU, or external assets

## Run
From repository root:

~~~bash
python examples/lesson24/synthetic_data_augmentation_lab.py --output examples/lesson24/example-report.json
~~~

The command prints JSON and optionally writes the same JSON to the selected output path.

## Fixture conventions
- Right-handed Z-up coordinates.
- Length unit: metres.
- Points use 3D tuples; normals are unit vectors.
- Semantic point labels: seat, left_leg, right_leg, back.
- The toy mesh contains 10 points and 6 triangles.

## Checks
- Rigid rotation + translation preserves selected pairwise distances.
- Uniform scaling scales pairwise distances by the scale factor.
- X reflection remaps left/right labels and reverses triangle winding.
- Point dropout keeps point/label/normal arrays aligned and explicitly discards faces, changing the representation to point cloud.
- A minimal parameterized chair receives a distinct generated asset ID.

## Evidence and limitations
The retained example report records a local Python 3.13.5 run. This fixture is not a production mesh validator, does not test self-intersection/manifoldness/UV/physics/rendering, and does not train a model. It provides no evidence of Sim2Real transfer or downstream model improvement.
