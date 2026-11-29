"""Validate synthetic UE import metadata against the lesson's project contract."""

import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re


DEFAULT_INPUT = Path(__file__).with_name("synthetic-imports.json")
UE_AXES = ("left", "+X", "+Z")
SUPPORTED_BLEND = {"opaque", "masked"}
COLLISION_MODES = {"simple_and_complex", "simple_as_complex", "complex_as_simple"}


def string_list(value):
    return isinstance(value, list) and all(isinstance(item, str) and item for item in value)


def positive_number(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def size_vector(value):
    return isinstance(value, list) and len(value) == 3 and all(map(positive_number, value))


def string_mapping(value):
    return isinstance(value, dict) and all(
        key.strip() and isinstance(item, str) and item.strip() for key, item in value.items()
    )


def validate_asset(asset, profiles, abs_tol_cm, rel_tol):
    findings = []

    def check(condition, rule, field, expected, observed):
        if not condition:
            status = "missing" if observed is None else "mismatch"
            findings.append(dict(rule=rule, field=field, status=status,
                                 expected=expected, observed=observed))

    kind = asset["kind"]
    render_name = asset["render_name"]
    axes = asset.get("imported_axes")
    check(axes == list(UE_AXES), "AXIS_FRAME", "imported_axes", list(UE_AXES), axes)
    expected = asset["expected_dimensions_cm"]
    actual = asset.get("imported_dimensions_cm")
    allowed = [max(abs_tol_cm, rel_tol * side) for side in expected]
    within_tolerance = size_vector(actual) and all(
        abs(got - want) <= tolerance
        for want, got, tolerance in zip(expected, actual, allowed)
    )
    check(within_tolerance, "DIMENSIONS_CM", "imported_dimensions_cm",
          {"dimensions_cm": expected, "allowed_delta_cm": allowed}, actual)

    for slot, material in sorted(asset["expected_materials"].items()):
        observed = asset["imported_materials"].get(slot)
        check(observed == material, "MATERIAL_SLOT", f"imported_materials.{slot}", material, observed)
    for usage, color_space in sorted(asset["expected_texture_spaces"].items()):
        observed = asset["imported_texture_spaces"].get(usage)
        check(observed == color_space, "TEXTURE_SPACE", f"imported_texture_spaces.{usage}",
              color_space, observed)

    targets = asset["targets"]
    nanite = asset.get("nanite_requested")
    check(isinstance(nanite, bool), "NANITE_REQUEST", "nanite_requested", "Boolean", nanite)
    blend = asset.get("blend_modes")
    if nanite is True:
        check(bool(blend) and string_list(blend) and set(blend) <= SUPPORTED_BLEND,
              "NANITE_BLEND", "blend_modes", sorted(SUPPORTED_BLEND), blend)
        if kind == "skeletal":
            morphs = asset["required_morph_targets"]
            check(not morphs, "NANITE_MORPH", "required_morph_targets", [], morphs)

    lod_required = nanite is False or any(
        not profiles[target]["allow_nanite"] for target in targets
    )
    if lod_required:
        lods = asset.get("classic_lod_triangles")
        valid_lods = (
            isinstance(lods, list) and len(lods) >= 2
            and all(type(n) is int and n > 0 for n in lods)
            and all(near > far for near, far in zip(lods, lods[1:]))
        )
        check(valid_lods, "CLASSIC_LOD_CHAIN", "classic_lod_triangles",
              "at least two strictly decreasing positive counts", lods)

    for target, target_usage in sorted(targets.items()):
        profile = profiles[target]
        if nanite is True and not profile["allow_nanite"]:
            fallback = target_usage.get("approved_fallback_ref")
            check(isinstance(fallback, str) and bool(fallback.strip()), "NANITE_FALLBACK_REF",
                  f"targets.{target}.approved_fallback_ref", "nonempty project asset reference", fallback)
        lumen = target_usage.get("lumen_requested")
        check(isinstance(lumen, bool), "LUMEN_REQUEST", f"targets.{target}.lumen_requested",
              "Boolean", lumen)
        if lumen is True:
            check(profile["allow_lumen"], "LUMEN_PROFILE", f"targets.{target}.lumen_requested",
                  False, lumen)

    if kind == "skeletal":
        skeleton = asset.get("imported_skeleton")
        check(skeleton == asset["expected_skeleton"], "SKELETON_REF", "imported_skeleton",
              asset["expected_skeleton"], skeleton)
        imported_morphs = asset.get("imported_morph_targets")
        required_morphs = asset["required_morph_targets"]
        check(string_list(imported_morphs) and set(required_morphs) <= set(imported_morphs),
              "MORPH_TARGET_NAMES", "imported_morph_targets", required_morphs, imported_morphs)
        if asset["requires_body_collision"]:
            physics_asset = asset.get("physics_asset_ref")
            check(isinstance(physics_asset, str) and bool(physics_asset.strip()), "PHYSICS_ASSET_REF",
                  "physics_asset_ref", "nonempty project asset reference", physics_asset)
    else:
        mode = asset.get("collision_mode")
        check(isinstance(mode, str) and mode in COLLISION_MODES, "COLLISION_MODE", "collision_mode",
              sorted(COLLISION_MODES), mode)
        if asset["requires_simulation"]:
            check(mode != "complex_as_simple" and mode is not None, "SIMULATED_COLLISION_MODE",
                  "collision_mode", "a mode supporting simple simulation shapes", mode)
        if asset["requires_custom_collision"]:
            hulls = asset.get("source_convex_names")
            name_pattern = re.compile(r"UCX_" + re.escape(render_name) + r"(?:_[0-9]{2})?")
            valid_names = bool(hulls) and string_list(hulls) and len(set(hulls)) == len(hulls)
            check(valid_names and all(map(name_pattern.fullmatch, hulls)), "UCX_NAMES",
                  "source_convex_names", name_pattern.pattern, hulls)
            imported_count = asset.get("imported_simple_shape_count")
            # This fixture uses One Convex Hull Per UCX and disables autogenerated shapes.
            if string_list(hulls):
                check(type(imported_count) is int and imported_count == len(hulls) and imported_count > 0,
                      "SIMPLE_SHAPE_COUNT", "imported_simple_shape_count", len(hulls), imported_count)

    return {"asset_id": asset["asset_id"], "kind": kind, "targets": sorted(targets),
            "import_contract": "blocked" if findings else "pass", "findings": findings,
            "runtime_validation": "not_run"}


def validate_contract(data, input_sha256):
    if data.get("schema_version") != "lesson39-import-contract/1" or data.get("ue_documentation") != "5.8":
        raise ValueError("expected schema lesson39-import-contract/1 and UE documentation 5.8")
    recipe = data["import_recipe"]
    if recipe.get("importer") != "legacy_fbx" or not string_mapping(recipe) or not recipe.get("revision"):
        raise ValueError("expected a revisioned legacy_fbx import recipe")
    tolerances = data["tolerances"]
    absolute = tolerances["dimension_absolute_cm"]
    relative = tolerances["dimension_relative"]
    if not positive_number(absolute) or not positive_number(relative):
        raise ValueError("expected positive finite dimension tolerances")
    profiles = data["profiles"]
    if not isinstance(profiles, dict) or not profiles:
        raise ValueError("expected a nonempty profiles object")
    for profile in profiles.values():
        if not all(type(profile[name]) is bool for name in ("allow_nanite", "allow_lumen")):
            raise ValueError("expected Boolean target capabilities")

    if not isinstance(data["assets"], list) or not data["assets"]:
        raise ValueError("expected a nonempty assets list")
    asset_ids = set()
    results = []
    for asset in data["assets"]:
        asset_id = asset["asset_id"]
        if not isinstance(asset_id, str) or not asset_id.strip() or asset_id in asset_ids:
            raise ValueError("expected unique nonempty asset IDs")
        asset_ids.add(asset_id)
        if asset["kind"] not in ("static", "skeletal") or not size_vector(asset["expected_dimensions_cm"]):
            raise ValueError(f"invalid expected asset kind or dimensions: {asset_id}")
        if not isinstance(asset["render_name"], str) or not asset["render_name"].strip():
            raise ValueError(f"invalid render mesh name: {asset_id}")
        targets = asset["targets"]
        if not isinstance(targets, dict) or not targets or set(targets) - profiles.keys():
            raise ValueError(f"expected known target profiles: {asset_id}")
        for field in ("expected_materials", "imported_materials", "expected_texture_spaces", "imported_texture_spaces"):
            if not string_mapping(asset[field]):
                raise ValueError(f"expected string mapping {field}: {asset_id}")
        if not asset["expected_materials"]:
            raise ValueError(f"expected at least one material slot contract: {asset_id}")
        if asset["kind"] == "skeletal":
            expected_skeleton = asset["expected_skeleton"]
            if not isinstance(expected_skeleton, str) or not expected_skeleton.strip():
                raise ValueError(f"invalid skeleton reference: {asset_id}")
            if not string_list(asset["required_morph_targets"]):
                raise ValueError(f"invalid skeletal contract: {asset_id}")
            if type(asset["requires_body_collision"]) is not bool:
                raise ValueError(f"expected Boolean body collision requirement: {asset_id}")
        elif not all(type(asset[name]) is bool for name in ("requires_simulation", "requires_custom_collision")):
            raise ValueError(f"expected Boolean collision requirements: {asset_id}")
        results.append(validate_asset(asset, profiles, absolute, relative))

    results.sort(key=lambda result: result["asset_id"])
    statuses = Counter(result["import_contract"] for result in results)
    findings = Counter(issue["rule"] for result in results for issue in result["findings"])
    return {"schema_version": "lesson39-import-report/1", "input_kind": "synthetic_metadata",
            "input_sha256": input_sha256, "ue_documentation": data["ue_documentation"],
            "import_recipe": recipe, "tolerances": tolerances, "asset_count": len(results),
            "import_contract_counts": {"pass": statuses["pass"], "blocked": statuses["blocked"]},
            "findings_by_rule": dict(sorted(findings.items())), "real_ue_runs": 0,
            "assets": results}


def self_test():
    raw = DEFAULT_INPUT.read_bytes()
    data = json.loads(raw)
    digest = sha256(raw).hexdigest()
    report = validate_contract(data, digest)
    by_id = {item["asset_id"]: item for item in report["assets"]}
    rules = {asset_id: {issue["rule"] for issue in item["findings"]} for asset_id, item in by_id.items()}
    missing = {issue["rule"] for issue in by_id["R08"]["findings"] if issue["status"] == "missing"}

    reversed_data = deepcopy(data)
    reversed_data["assets"].reverse()
    duplicate_data = deepcopy(data)
    duplicate_data["assets"].append(deepcopy(data["assets"][0]))
    try:
        validate_contract(duplicate_data, digest)
    except ValueError as error:
        duplicate_rejected = "unique" in str(error)
    else:
        duplicate_rejected = False

    checks = {
        "expected_pass_and_blocked_counts": report["import_contract_counts"] == {"pass": 2, "blocked": 3},
        "scale_slots_texture_lod_and_collision_findings": rules["P04"] == {
            "AXIS_FRAME", "DIMENSIONS_CM", "MATERIAL_SLOT", "TEXTURE_SPACE", "CLASSIC_LOD_CHAIN",
            "SIMULATED_COLLISION_MODE", "UCX_NAMES", "SIMPLE_SHAPE_COUNT"},
        "nanite_material_morph_fallback_and_lumen_findings": rules["R06"] == {
            "NANITE_BLEND", "NANITE_MORPH", "CLASSIC_LOD_CHAIN", "NANITE_FALLBACK_REF", "LUMEN_PROFILE"},
        "missing_skeletal_evidence_is_explicit": missing == {
            "SKELETON_REF", "MORPH_TARGET_NAMES", "PHYSICS_ASSET_REF"} and rules["R08"] == missing,
        "runtime_not_run_even_for_contract_pass": report["real_ue_runs"] == 0 and all(
            item["runtime_validation"] == "not_run" for item in report["assets"]),
        "result_order_independent_for_fixed_digest": validate_contract(reversed_data, digest) == report,
        "duplicate_asset_id_rejected": duplicate_rejected,
    }
    failures = [label for label, ok in checks.items() if not ok]
    if failures:
        raise RuntimeError("self-test failures: " + ", ".join(failures))
    return list(checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true", help="test the bundled fixtures before reporting")
    args = parser.parse_args()
    try:
        raw = args.input.read_bytes()
        report = validate_contract(json.loads(raw), sha256(raw).hexdigest())
        if args.self_test:
            report["self_tests"] = self_test()
        output = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        if args.output:
            args.output.write_bytes(output.encode("utf-8"))
        else:
            print(output, end="")
    except (AttributeError, KeyError, OSError, TypeError, ValueError, OverflowError, RuntimeError) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    main()
