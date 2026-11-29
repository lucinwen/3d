"""Simulate deterministic, budget-bound planning on a synthetic asset DAG."""
import argparse
from dataclasses import dataclass, replace
from graphlib import CycleError, TopologicalSorter
import json
from pathlib import Path


@dataclass(frozen=True)
class Task:
    task_id: str
    deps: tuple[str, ...]
    minutes: int
    cost: int
    pool: str = "cpu"
    required: bool = True
    external: bool = False


FIXTURE = (
    Task("freeze", (), 1, 1),
    Task("check_mesh", ("freeze",), 4, 3),
    Task("render_views", ("freeze",), 3, 4, pool="gpu"),
    Task("license_note", ("freeze",), 2, 1),
    Task("compare_views", ("render_views",), 3, 2),
    Task("bundle", ("check_mesh", "license_note", "compare_views"), 2, 2),
    Task("publish", ("bundle",), 1, 1, external=True),
    Task("thumbnail", ("render_views",), 2, 2, required=False),
)


def compile_graph(tasks, pools):
    graph = {task.task_id: task for task in tasks}
    if not graph or len(graph) != len(tasks):
        raise ValueError("expected a nonempty graph with unique task IDs")
    if not pools or any(type(size) is not int or size <= 0 for size in pools.values()):
        raise ValueError("pool capacities must be positive integers")
    children = {key: [] for key in graph}
    for task in tasks:
        if type(task.minutes) is not int or task.minutes <= 0:
            raise ValueError(f"{task.task_id}: minutes must be a positive integer")
        if type(task.cost) is not int or task.cost < 0 or task.pool not in pools:
            raise ValueError(f"{task.task_id}: invalid cost or resource pool")
        if len(set(task.deps)) != len(task.deps):
            raise ValueError(f"{task.task_id}: duplicate dependency")
        for dep in task.deps:
            if dep not in graph:
                raise ValueError(f"{task.task_id}: unknown dependency {dep}")
            if task.required and not graph[dep].required:
                raise ValueError(f"{task.task_id}: required task depends on optional {dep}")
            children[dep].append(task.task_id)

    order = tuple(TopologicalSorter({key: task.deps for key, task in graph.items()}).static_order())
    required_tail = {}
    for key in reversed(order):
        followers = (child for child in children[key] if graph[child].required)
        required_tail[key] = graph[key].minutes + max(
            (required_tail[child] for child in followers), default=0
        )
    return graph, required_tail


def simulate(tasks, *, pools, budget, deadline, approval="pending", fail=()):
    if any(type(value) is not int or value < 0 for value in (budget, deadline)):
        raise ValueError("budget and deadline must be nonnegative integers")
    if approval not in {"pending", "granted", "denied"}:
        raise ValueError("unknown approval status")
    graph, tail = compile_graph(tasks, pools)
    if set(fail) - graph.keys():
        raise ValueError("unknown injected failure")

    states = dict.fromkeys(graph, "PENDING")
    running = {}
    available = dict(pools)
    required = {key for key, task in graph.items() if task.required}
    events = []
    now = spent = held = peak_active = 0
    fatal = False

    def log(event, task_id, **details):
        events.append({
            "minute": now, "event": event, "task_id": task_id,
            "spent": spent, "held": held, **details,
        })

    def ready(key):
        return all(states[dep] == "SUCCEEDED" for dep in graph[key].deps)

    def blockers(key):
        task = graph[key]
        reasons = []
        if task.external and approval != "granted":
            reasons.append("APPROVAL_PENDING" if approval == "pending" else "APPROVAL_DENIED")
        if now + task.minutes > deadline:
            reasons.append("DEADLINE")
        # Reserve the remaining required cost before admitting optional work.
        protected = sum(
            graph[pending].cost for pending in required if states[pending] == "PENDING"
        ) if not task.required else 0
        if spent + held + task.cost + protected > budget:
            reasons.append("BUDGET")
        if available[task.pool] == 0:
            reasons.append("POOL_FULL")
        return reasons

    while True:
        for key in sorted(key for key, end in running.items() if end == now):
            task = graph[key]
            del running[key]
            available[task.pool] += 1
            held -= task.cost
            spent += task.cost
            states[key] = "FAILED" if key in fail else "SUCCEEDED"
            fatal = fatal or (key in fail and task.required)
            log(states[key], key)

        if not fatal:
            ready_keys = (key for key in graph if states[key] == "PENDING" and ready(key))
            for key in sorted(ready_keys, key=lambda key: (not graph[key].required, -tail[key], key)):
                if blockers(key):
                    continue
                task = graph[key]
                available[task.pool] -= 1
                held += task.cost
                running[key] = now + task.minutes
                states[key] = "RUNNING"
                peak_active = max(peak_active, len(running))
                log("START", key, pool=task.pool, end_minute=running[key])

        if not running:
            break
        now = min(running.values())

    # Preserve every frontier reason even when the summary picks a primary state.
    frontier = {
        key: blockers(key) for key in sorted(graph)
        if not fatal and states[key] == "PENDING" and ready(key)
    }
    required_reasons = {reason for key in required & frontier.keys() for reason in frontier[key]}
    if fatal:
        status = "STOP_FAILED"
    elif all(states[key] == "SUCCEEDED" for key in required):
        status = "COMPLETE"
    else:
        status = next(
            (status for reason, status in (
                ("APPROVAL_DENIED", "BLOCKED_POLICY"),
                ("APPROVAL_PENDING", "NEEDS_HUMAN"),
                ("DEADLINE", "STOP_DEADLINE"),
                ("BUDGET", "STOP_BUDGET"),
            ) if reason in required_reasons),
            "BLOCKED_DEPENDENCY",
        )
    for key, reasons in frontier.items():
        log("WAIT", key, reasons=reasons)

    return {
        "status": status,
        "budget": budget,
        "deadline_minutes": deadline,
        "pool_capacity": dict(pools),
        "approval_fixture": approval,
        "last_event_minute": now,
        "spent": spent,
        "held": held,
        "peak_active": peak_active,
        "required_critical_path_minutes": max((tail[key] for key in required), default=0),
        "required_task_ids": sorted(required),
        "task_states": states,
        "frontier_blockers": frontier,
        "events": events,
    }


def build_report():
    settings = {"pools": {"cpu": 2, "gpu": 1}, "budget": 14, "deadline": 12}
    return {
        "schema_version": "lesson47-planner-simulation/1",
        "fixture": "synthetic asset metadata planning only",
        "scenarios": {
            "pending_approval": simulate(FIXTURE, **settings),
            "granted_fixture": simulate(FIXTURE, **(settings | {"budget": 16, "approval": "granted"})),
            "denied_fixture": simulate(FIXTURE, **(settings | {"approval": "denied"})),
            "budget_stop": simulate(FIXTURE, **(settings | {"budget": 10, "approval": "granted"})),
            "deadline_stop": simulate(FIXTURE, **(settings | {"deadline": 7, "approval": "granted"})),
            "required_failure": simulate(FIXTURE, **settings, fail=("render_views",)),
        },
    }


def self_test(report):
    settings = {"pools": {"cpu": 2, "gpu": 1}, "budget": 14, "deadline": 12}
    scenarios = report["scenarios"]
    expected = {
        "pending_approval": "NEEDS_HUMAN", "granted_fixture": "COMPLETE",
        "denied_fixture": "BLOCKED_POLICY", "budget_stop": "STOP_BUDGET",
        "deadline_stop": "STOP_DEADLINE", "required_failure": "STOP_FAILED",
    }
    assert {name: case["status"] for name, case in scenarios.items()} == expected
    checked = 1
    nodes = {task.task_id: task for task in FIXTURE}

    for case in scenarios.values():
        running = {}
        succeeded = set()
        for event in case["events"]:
            key = event["task_id"]
            assert event["spent"] + event["held"] <= case["budget"]
            if event["event"] == "START":
                assert set(nodes[key].deps) <= succeeded
                assert event["end_minute"] <= case["deadline_minutes"]
                running[key] = event["pool"]
                assert sum(pool == event["pool"] for pool in running.values()) <= case["pool_capacity"][event["pool"]]
                assert key != "publish" or case["approval_fixture"] == "granted"
            if event["event"] in {"SUCCEEDED", "FAILED"}:
                del running[key]
            if event["event"] == "SUCCEEDED":
                succeeded.add(key)
        assert not running and case["held"] == 0
    checked += 1

    pending = scenarios["pending_approval"]
    assert pending["frontier_blockers"] == {"publish": ["APPROVAL_PENDING"], "thumbnail": ["BUDGET"]}
    assert pending["spent"] == 13 and pending["last_event_minute"] == 9
    assert pending["peak_active"] == 3 and pending["required_critical_path_minutes"] == 10
    checked += 1

    granted = scenarios["granted_fixture"]
    assert granted["spent"] == 16 and granted["last_event_minute"] == 10
    assert granted["task_states"]["thumbnail"] == "SUCCEEDED"
    checked += 1

    failed = scenarios["required_failure"]
    assert failed["task_states"]["check_mesh"] == "SUCCEEDED" and failed["spent"] == 9
    assert failed["task_states"]["compare_views"] == "PENDING"
    checked += 1

    priority_tasks = (
        Task("a_short", (), 1, 0), Task("z_long", (), 3, 0),
        Task("a_tail", ("a_short",), 1, 0), Task("z_tail", ("z_long",), 1, 0),
    )
    ordered = simulate(priority_tasks, pools={"cpu": 1}, budget=0, deadline=6)
    assert ordered["events"][0]["task_id"] == "z_long"
    ties = simulate((Task("z", (), 1, 0), Task("a", (), 1, 0)), pools={"cpu": 1}, budget=0, deadline=2)
    assert ties["events"][0]["task_id"] == "a"
    checked += 1

    for invalid, error in (
        ((replace(FIXTURE[0], deps=("bundle",)), *FIXTURE[1:]), CycleError),
        ((replace(FIXTURE[0], deps=("typo",)), *FIXTURE[1:]), ValueError),
        ((replace(FIXTURE[0], required=False), *FIXTURE[1:]), ValueError),
    ):
        try:
            simulate(invalid, **settings)
        except error:
            pass
        else:
            raise AssertionError(f"expected {error.__name__}")
    checked += 1

    assert report == build_report()
    return checked + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = build_report()
    if args.self_test:
        print(f"{self_test(report)} check groups passed")
    payload = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_bytes(payload.encode("utf-8"))
    elif not args.self_test:
        print(payload, end="")


if __name__ == "__main__":
    main()
