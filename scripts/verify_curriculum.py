"""Check source shape, provenance, and local lesson experiments."""

import argparse
import hashlib
import json
import re
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SECTIONS = ("概念", "原理", "数据结构", "算法", "工程", "指标", "案例", "面试", "小测")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def locate_sections(body):
    headings = re.findall(r"^#{2,3}\s+(.+)$", body, re.MULTILINE)
    found = []
    after = 0
    for section in SECTIONS:
        for index in range(after, len(headings)):
            if section in headings[index]:
                found.append(headings[index])
                after = index + 1
                break
    return found


def command_candidates(verification, example_root):
    command = verification.get("command")
    if isinstance(command, str):
        yield command
    for command in verification.get("commands", []):
        if isinstance(command, str):
            yield command
        elif isinstance(command, dict) and isinstance(command.get("command"), str):
            yield command["command"]
    guide = (example_root / "README.md").read_text(encoding="utf-8-sig")
    yield from re.findall(r"^python(?:3)? .+$", guide, re.MULTILINE)


def run_replay(verification, example_root, directory):
    seen = set()
    runs = []
    retained = load_json(example_root / "example-report.json")
    for candidate in command_candidates(verification, example_root):
        if "<" in candidate or ">" in candidate:
            continue
        try:
            args = shlex.split(candidate.replace("\\", "/"))
        except ValueError:
            continue
        if not args or args[0] not in ("python", "python3", "py"):
            continue
        args.pop(0)
        if args[:1] == ["-B"]:
            args.pop(0)
        if not args or any(token in ("|", "&&", ";", ">") for token in args):
            continue
        if args[:2] == ["-m", "unittest"]:
            if not any(arg.startswith("examples/") and (ROOT / arg).resolve().is_relative_to(example_root)
                       for arg in args[2:]):
                continue
        else:
            entry = (ROOT / args[0]).resolve()
            if not entry.is_relative_to(example_root) or entry.suffix != ".py" or not entry.is_file():
                continue
        outputs = []
        for index, token in enumerate(args):
            if token in ("--output", "--report", "--out") and index + 1 < len(args):
                file = directory / Path(args[index + 1]).name
                args[index + 1] = str(file)
                outputs.append(file)
            elif token.startswith(("--output=", "--report=", "--out=")):
                flag, name = token.split("=", 1)
                file = directory / Path(name).name
                args[index] = flag + "=" + str(file)
                outputs.append(file)
        key = tuple(args)
        if key in seen:
            continue
        seen.add(key)
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", *args], cwd=ROOT, text=True, encoding="utf-8", errors="replace",
            capture_output=True, timeout=65, check=False,
        )
        runs.append({
            "command": candidate, "exit_code": result.returncode,
            "stderr_excerpt": result.stderr[-1300:],
            "stdout_sha256": hashlib.sha256(result.stdout.encode("utf-8")).hexdigest(),
            "stdout_excerpt": result.stdout[:300],
        })
        if result.returncode == 0:
            contents = [file.read_text(encoding="utf-8-sig") for file in outputs if file.is_file()]
            contents.append(result.stdout)
            for text in contents:
                try:
                    observed = json.loads(text)
                except json.JSONDecodeError:
                    continue
                if observed == retained:
                    runs[-1]["matches_retained_json"] = True
                    break
    return runs


def audit_lesson(number, rerun, temp_root):
    result = {"lesson": number, "findings": []}
    fail = result["findings"].append
    slug = f"{number:02d}"
    paths = list((ROOT / "lessons").glob(f"lesson-{slug}-*.md"))
    if len(paths) != 1:
        fail(f"Expected one lesson Markdown source, found {len(paths)}")
        return result
    lesson = paths[0]
    archive = ROOT / "archive" / "lessons" / slug
    example = ROOT / "examples" / f"lesson{slug}"
    result["source"] = lesson.relative_to(ROOT).as_posix()
    result["source_sha256"] = sha256(lesson)
    body = lesson.read_text(encoding="utf-8-sig")
    result["sections"] = locate_sections(body)
    if len(result["sections"]) != len(SECTIONS):
        fail("Nine ordered teaching sections not found")
    if len(set(re.findall(r"https://[^\s<>)]+", body))) < 2:
        fail("Expected primary source URLs in the lesson")
    transcript = archive / "transcript.md"
    if not transcript.is_file() or transcript.read_bytes() != lesson.read_bytes():
        fail("Complete authored transcript missing or not byte-identical")
    if not list(archive.rglob("*.mmd")):
        fail("No original Mermaid flowchart source")
    if not (example / "README.md").is_file() or not list(example.glob("*.py")):
        fail("No runnable lab or guide")
    if not (example / "example-report.json").is_file():
        fail("No retained lab report")
    source_manifest = archive / "source-manifest.json"
    evidence = archive / "execution-verification.json"
    if not source_manifest.is_file() or not evidence.is_file():
        fail("Missing execution or source provenance")
        return result
    manifest = load_json(source_manifest)
    for relative, digest in manifest.get("file_sha256", {}).items():
        file = (ROOT / relative).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file() or digest != sha256(file):
            fail("Manifest digest mismatch: " + relative)
    if rerun and not result["findings"]:
        with tempfile.TemporaryDirectory(prefix=f"academy-{slug}-", dir=temp_root) as work:
            runs = run_replay(load_json(evidence), example, Path(work))
        result["replays"] = runs
        if not runs:
            fail("No independently replayable lesson command")
        elif any(run["exit_code"] for run in runs):
            fail("At least one replay command failed")
        elif not any(run.get("matches_retained_json") for run in runs):
            fail("No replay reproduced the retained JSON report")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", type=int, default=26)
    parser.add_argument("--last", type=int, default=51)
    parser.add_argument("--rerun", action="store_true", help="Replay the lesson-local Python commands")
    parser.add_argument("--temp-root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.first <= args.last <= 51:
        parser.error("expected 1 <= first <= last <= 51")
    rows = [audit_lesson(number, args.rerun, args.temp_root) for number in range(args.first, args.last + 1)]
    failures = [row for row in rows if row["findings"]]
    report = {"scope": [args.first, args.last], "replayed": args.rerun,
              "lessons": rows, "failed": [row["lesson"] for row in failures]}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"checked": len(rows), "failed": failures}))
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
