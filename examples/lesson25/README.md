# Lesson 25 Engineering Lab

## Purpose
A tiny standard-library-only pipeline contract exercise: schema validation, coordinate/unit canonicalization, basic geometry/index checks, license gating, dependency gating, release manifest hashing and publish-after-validation.

## Requirements
- Python 3.10+
- Standard library only
- No Blender, NumPy, PyTorch, database, GPU or external assets

## Run
From repository root:

~~~bash
python examples/lesson25/pipeline_lab.py --output examples/lesson25/example-report.json
~~~

## Fixture conventions
- Right-handed Z-up canonical coordinates
- Length unit: metres
- Toy mesh with 4 points and 2 triangles per normal fixture
- Fixture-specific Y-up to Z-up mapping: (x,y,z) -> (x,-z,y), then source-unit conversion

## Checks
- Required schema fields and supported fixture format
- Unit and axis canonicalization
- Finite point coordinates and face index range
- Unknown license quarantined
- Invalid coordinates rejected
- Missing required dependency quarantined
- Invalid face index rejected
- Release contains accepted records only
- Current pointer written after candidate validation

## Evidence and limitations
The retained report records a local Python 3.13.5 execution. This is not an OBJ/FBX/GLB/USD parser, production topology/UV/material validator, distributed scheduler, durable object store, human annotation service or model benchmark. The split assignment is illustrative only.
