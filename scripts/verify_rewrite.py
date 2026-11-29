"""Verify the continuation manuscript rewrite against a specified git baseline."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import unicodedata


ROOT = Path(__file__).resolve().parents[1]
CHAPTER_NUMERALS = "一二三四五六七八九"
NUMBERED_CHAPTER = re.compile(r"^## ([一二三四五六七八九1-9])[、．. ]")
FORMULA = re.compile(r"\$\$|\\\[")
FENCE = re.compile(r"^\s*([~]{3,}|\x60{3,})")


def manuscript_chapters(source):
    chapters = {}
    current = None
    open_fence = None
    for line in source.splitlines():
        fence = FENCE.match(line)
        if open_fence is not None:
            if fence and fence[1][0] == open_fence:
                open_fence = None
            continue
        if fence:
            open_fence = fence[1][0]
            continue

        heading = NUMBERED_CHAPTER.match(line)
        if heading:
            number = heading[1]
            current = CHAPTER_NUMERALS[int(number) - 1] if number.isdigit() else number
            if current in chapters:
                raise ValueError(f"Duplicate chapter {current}")
            chapters[current] = []
        elif current and not line.startswith(("#", "<")):
            chapters[current].append(line)
    return {name: "\n".join(lines) for name, lines in chapters.items()}


def substantial_paragraphs(body):
    for paragraph in re.split(r"\n\s*\n", body):
        normalized = unicodedata.normalize("NFKC", re.sub(r"\s+", "", paragraph))
        if len(normalized) >= 60:
            yield normalized


def audit_lesson(number, baseline):
    lesson, = (ROOT / "lessons").glob(f"lesson-{number}-*.md")
    relative = lesson.relative_to(ROOT).as_posix()
    original = subprocess.check_output(["git", "show", f"{baseline}:{relative}"], cwd=ROOT).decode("utf-8")
    data = lesson.read_bytes()
    source = data.decode("utf-8")
    current = manuscript_chapters(source)
    before = manuscript_chapters(original)
    if len(current) != 9 or current.keys() != before.keys():
        raise ValueError(f"Lesson {number} does not retain nine chapter identities")
    entry = source.index("### 入门导览 ·")
    example = source.index("### 跟算示例 ·")
    check = source.index("### 检查点 ·")
    next_chapter = source.index("\n## ", example)
    started = source.index("<details>", example, next_chapter)
    answered = source.index("</details>", started, next_chapter)
    derivation = FORMULA.search(source, entry, next_chapter)
    if not entry < example < started < answered < check or derivation and derivation.start() < started:
        raise ValueError(f"Lesson {number} does not give a guided case before its formal derivation")

    archive = ROOT / "archive" / "lessons" / str(number)
    digest = hashlib.sha256(data).hexdigest()
    manifest = json.loads((archive / "source-manifest.json").read_text(encoding="utf-8"))
    checksums = manifest.get("file_sha256") or manifest.get("sha256")
    if checksums is None:
        checksums = {record["path"]: record["sha256"] for record in manifest["files"]}
    transcript = archive / "transcript.md"
    if data != transcript.read_bytes() or any(checksums[p] != digest for p in (
        relative, transcript.relative_to(ROOT).as_posix()
    )):
        raise ValueError(f"Lesson {number} transcript or manifest mismatch")

    chapter_results = []
    for chapter, revised in current.items():
        previous = set(substantial_paragraphs(before[chapter]))
        paragraphs = list(substantial_paragraphs(revised))
        introduced = sum(paragraph not in previous for paragraph in paragraphs)
        if introduced == 0:
            raise ValueError(f"Lesson {number} chapter {chapter} has no new substantive paragraph")
        chapter_results.append({
            "chapter": chapter,
            "substantial_paragraphs": len(paragraphs),
            "new_substantial_paragraphs": introduced,
        })

    return {
        "lesson": number,
        "source": relative,
        "source_sha256": digest,
        "previous_source_characters": len(original),
        "source_characters": len(source),
        "guided_case_before_first_display": True,
        "chapter_results": chapter_results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, help="Git revision holding the previous manuscripts")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    baseline = subprocess.check_output(["git", "rev-parse", args.baseline], cwd=ROOT, text=True).strip()
    lessons = [audit_lesson(number, baseline) for number in range(26, 52)]
    report = {
        "result": "passed",
        "baseline": baseline,
        "scope": "Chapter identity, evidence of changed prose, guided case order and exact authored transcript copies.",
        "limitation": "This checks manuscript and reading structure. It does not measure learner comprehension or topic equivalence.",
        "lessons": lessons,
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"lessons": len(lessons), "chapters": sum(len(lesson["chapter_results"]) for lesson in lessons)}))


if __name__ == "__main__":
    main()
