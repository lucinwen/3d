"""Compare projected spring tips under different render schedules (Python 3.10+)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path

Vec2 = tuple[float, float]
TICKS_PER_SECOND = 360
STEP_TICKS = 3
SECONDS = 4
SEGMENTS_M = (0.26, 0.28)
TIP_RADIUS_M = 0.035
BODY_RADIUS_M = 0.17
BODY_OFFSET_M = (-0.15, -0.37)
STIFFNESS_PER_MASS = 125.0
DAMPING_PER_SECOND = 8.0
GRAVITY = (0.0, -3.0)
OVERLAP_TOLERANCE_M = 0.000001


def add(a: Vec2, b: Vec2) -> Vec2:
    return a[0] + b[0], a[1] + b[1]


def sub(a: Vec2, b: Vec2) -> Vec2:
    return a[0] - b[0], a[1] - b[1]


def mul(a: Vec2, scalar: float) -> Vec2:
    return a[0] * scalar, a[1] * scalar


def length(a: Vec2) -> float:
    return math.hypot(*a)


def direction(a: Vec2, fallback: Vec2) -> Vec2:
    magnitude = length(a)
    return mul(a, 1.0 / magnitude) if magnitude > 1e-12 else fallback


REST_DIRECTION = direction((0.18, -1.0), (0.0, -1.0))


def root_location(tick: int) -> Vec2:
    t = tick / TICKS_PER_SECOND
    return 0.32 * math.sin(math.tau * 1.35 * t), 0.03 * math.sin(math.tau * 2.7 * t)


def project_length(point: Vec2, anchor: Vec2, rest_length: float) -> Vec2:
    return add(anchor, mul(direction(sub(point, anchor), REST_DIRECTION), rest_length))


def penetration(point: Vec2, collider: Vec2, combined_radius: float) -> float:
    return max(0.0, combined_radius - length(sub(point, collider)))


def push_out(point: Vec2, collider: Vec2, combined_radius: float) -> Vec2:
    offset = sub(point, collider)
    if length(offset) >= combined_radius:
        return point
    normal = direction(offset, (1.0, 0.0))
    return add(collider, mul(normal, combined_radius))


@dataclass
class Particle:
    position: Vec2
    velocity: Vec2 = (0.0, 0.0)


def rest_pose(root: Vec2) -> list[Particle]:
    points = []
    for rest_length in SEGMENTS_M:
        root = add(root, mul(REST_DIRECTION, rest_length))
        points.append(Particle(root))
    return points


@dataclass
class Observations:
    steps: int = 0
    max_steps_per_frame: int = 0
    dropped_steps: int = 0
    resets: int = 0
    collision_queries: int = 0
    max_before_m: float = 0.0
    max_after_m: float = 0.0
    overlap_tip_steps: int = 0
    max_length_residual_m: float = 0.0
    max_tip_speed_mps: float = 0.0


def step(
    particles: list[Particle],
    tick: int,
    step_ticks: int,
    collision_passes: int,
    metrics: Observations,
) -> tuple[Vec2, ...]:
    h = step_ticks / TICKS_PER_SECOND
    anchor = root_location(tick)
    collider = add(anchor, BODY_OFFSET_M)
    radius = TIP_RADIUS_M + BODY_RADIUS_M
    decay = math.exp(-DAMPING_PER_SECOND * h)

    for particle, rest_length in zip(particles, SEGMENTS_M):
        rest_tip = add(anchor, mul(REST_DIRECTION, rest_length))
        acceleration = add(mul(sub(rest_tip, particle.position), STIFFNESS_PER_MASS), GRAVITY)
        velocity = add(mul(particle.velocity, decay), mul(acceleration, h))
        candidate = project_length(add(particle.position, mul(velocity, h)), anchor, rest_length)
        metrics.max_before_m = max(metrics.max_before_m, penetration(candidate, collider, radius))

        for _ in range(collision_passes):
            candidate = push_out(candidate, collider, radius)
            candidate = project_length(candidate, anchor, rest_length)
            metrics.collision_queries += 1

        residual = penetration(candidate, collider, radius)
        metrics.max_after_m = max(metrics.max_after_m, residual)
        metrics.overlap_tip_steps += int(residual > OVERLAP_TOLERANCE_M)
        length_error = abs(length(sub(candidate, anchor)) - rest_length)
        metrics.max_length_residual_m = max(metrics.max_length_residual_m, length_error)
        particle.velocity = mul(sub(candidate, particle.position), 1.0 / h)
        particle.position = candidate
        metrics.max_tip_speed_mps = max(metrics.max_tip_speed_mps, length(particle.velocity))
        anchor = candidate

    metrics.steps += 1
    return tuple(particle.position for particle in particles)


def schedule(fps: int) -> list[int]:
    frame_ticks = TICKS_PER_SECOND // fps
    return [frame_ticks] * (fps * SECONDS)


def simulate(
    frames: list[int],
    collision_passes: int,
    *,
    fixed: bool = True,
    cap: int | None = None,
) -> tuple[dict, dict[int, tuple[Vec2, ...]]]:
    particles = rest_pose(root_location(0))
    metrics = Observations()
    samples = {}
    pending = 0
    tick = 0
    for frame_ticks in frames:
        if fixed:
            pending += frame_ticks
            steps_due, pending = divmod(pending, STEP_TICKS)
            if cap is not None and steps_due > cap:
                discarded = steps_due - cap
                metrics.dropped_steps += discarded
                tick += discarded * STEP_TICKS
                particles = rest_pose(root_location(tick))
                metrics.resets += 1
                steps_due = cap
            step_ticks = STEP_TICKS
        else:
            steps_due = 1
            step_ticks = frame_ticks

        metrics.max_steps_per_frame = max(metrics.max_steps_per_frame, steps_due)
        for _ in range(steps_due):
            tick += step_ticks
            samples[tick] = step(particles, tick, step_ticks, collision_passes, metrics)

    summary = {
        "render_frames": len(frames),
        "end_input_time_s": sum(frames) / TICKS_PER_SECOND,
        "covered_solver_time_s": (tick - metrics.dropped_steps * STEP_TICKS) / TICKS_PER_SECOND,
        "unconsumed_fractional_frame_time_s": pending / TICKS_PER_SECOND,
        "executed_steps": metrics.steps,
        "max_steps_per_render_frame": metrics.max_steps_per_frame,
        "dropped_steps": metrics.dropped_steps,
        "reset_count": metrics.resets,
        "solver_collision_queries": metrics.collision_queries,
        "max_pre_contact_penetration_m": round(metrics.max_before_m, 12),
        "max_post_solve_penetration_m": round(metrics.max_after_m, 12),
        "penetrating_tip_samples_over_tolerance": metrics.overlap_tip_steps,
        "max_link_length_residual_m": metrics.max_length_residual_m,
        "max_tip_speed_mps": round(metrics.max_tip_speed_mps, 12),
    }
    return summary, samples


def position_difference(a: dict, b: dict) -> dict:
    common_ticks = a.keys() & b.keys()
    difference = max(
        length(sub(point_a, point_b))
        for tick in common_ticks
        for point_a, point_b in zip(a[tick], b[tick])
    )
    return {"common_solver_times": len(common_ticks), "max_tip_difference_m": round(difference, 12)}


def oscillator(h: float) -> dict:
    """Unconstrained, undamped scalar spring, separate from projected tips."""
    omega = 30.0
    x, v = 0.01, 0.0
    step_count = round(1.0 / h)
    peak = abs(x)
    for _ in range(step_count):
        v -= h * omega**2 * x
        x += h * v
        peak = max(peak, abs(x))
    return {"step_s": h, "omega_h": omega * h, "updates": step_count, "peak_abs_x_m": peak}


def build_report() -> dict:
    normal_frames = schedule(60)
    hitch_frames = normal_frames[:48] + [8 * normal_frames[0]] + normal_frames[56:]
    coarse, coarse_samples = simulate(schedule(30), 4)
    reference, reference_samples = simulate(normal_frames, 4)
    fast, fast_samples = simulate(schedule(90), 4)
    no_collision, _ = simulate(normal_frames, 0)
    one_pass, _ = simulate(normal_frames, 1)
    unlimited, unlimited_samples = simulate(hitch_frames, 4)
    capped, capped_samples = simulate(hitch_frames, 4, cap=4)
    variable, variable_samples = simulate(hitch_frames, 4, fixed=False)
    return {
        "schema_version": "spring-bone-lab/1",
        "fixture": "synthetic 2D two-link chain and one moving circle",
        "duration_s": SECONDS,
        "position_unit": "m",
        "fixed_step_s": STEP_TICKS / TICKS_PER_SECOND,
        "hitch_duration_s": hitch_frames[48] / TICKS_PER_SECOND,
        "penetration_tolerance_m": OVERLAP_TOLERANCE_M,
        "scenarios": {
            "fixed_30fps": coarse,
            "fixed_60fps": reference,
            "fixed_90fps": fast,
            "fixed_60fps_collision_off": no_collision,
            "fixed_60fps_one_collision_pass": one_pass,
            "fixed_hitch_unlimited": unlimited,
            "fixed_hitch_cap_4_reset": capped,
            "variable_hitch_one_step_per_frame": variable,
        },
        "matched_time_comparisons": {
            "30fps_vs_60fps": position_difference(coarse_samples, reference_samples),
            "90fps_vs_60fps": position_difference(fast_samples, reference_samples),
            "unlimited_hitch_vs_60fps": position_difference(unlimited_samples, reference_samples),
            "capped_hitch_vs_60fps": position_difference(capped_samples, reference_samples),
            "variable_hitch_vs_60fps": position_difference(variable_samples, reference_samples),
        },
        "separate_scalar_oscillator": {"short_step": oscillator(1 / 120), "long_step": oscillator(0.1)},
    }


def self_test(report: dict) -> None:
    cases = report["scenarios"]
    comparisons = report["matched_time_comparisons"]
    oscillator_results = report["separate_scalar_oscillator"]
    checks = {
        "zero-distance contact fallback is finite and on surface": push_out((0.0, 0.0), (0.0, 0.0), 2.0)
        == (2.0, 0.0),
        "normal render schedules run all 480 identical steps": all(
            comparisons[key] == {"common_solver_times": 480, "max_tip_difference_m": 0.0}
            for key in ("30fps_vs_60fps", "90fps_vs_60fps")
        ),
        "unlimited catch-up matches all nominal samples": comparisons["unlimited_hitch_vs_60fps"]
        == {"common_solver_times": 480, "max_tip_difference_m": 0.0}
        and cases["fixed_hitch_unlimited"]["max_steps_per_render_frame"] == 16,
        "cap bounds work and records missing coverage": cases["fixed_hitch_cap_4_reset"]["max_steps_per_render_frame"] == 4
        and cases["fixed_hitch_cap_4_reset"]["dropped_steps"] == 12
        and cases["fixed_hitch_cap_4_reset"]["reset_count"] == 1
        and comparisons["capped_hitch_vs_60fps"]["common_solver_times"] == 468,
        "projection preserves length in all scenarios": all(
            case["max_link_length_residual_m"] < 1e-12 for case in cases.values()
        ),
        "four contact passes improve residual over one or zero": cases["fixed_60fps"]["max_post_solve_penetration_m"]
        < cases["fixed_60fps_one_collision_pass"]["max_post_solve_penetration_m"]
        < cases["fixed_60fps_collision_off"]["max_post_solve_penetration_m"],
        "query count matches per-step work model": cases["fixed_60fps"]["solver_collision_queries"] == 480 * 2 * 4
        and cases["fixed_60fps_one_collision_pass"]["solver_collision_queries"] == 480 * 2
        and cases["fixed_60fps_collision_off"]["solver_collision_queries"] == 0,
        "variable solve covers only its own frame endpoints": (
            comparisons["variable_hitch_vs_60fps"]["common_solver_times"] == 233
            and comparisons["variable_hitch_vs_60fps"]["max_tip_difference_m"] > 0.0
        ),
        "long step makes the scalar oscillator grow": oscillator_results["long_step"]["peak_abs_x_m"] > 100.0
        and oscillator_results["short_step"]["peak_abs_x_m"] < 0.02,
    }
    for name, passed in checks.items():
        if not passed:
            raise AssertionError(name)
    print(f"PASS: {len(checks)} assertions")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = build_report()
    if args.self_test:
        self_test(report)
    if args.output or not args.self_test:
        body = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(body, encoding="utf-8", newline="\n")
        else:
            print(body, end="")


if __name__ == "__main__":
    main()
