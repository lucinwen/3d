"""Check the published static tree and compare legacy reading paths to the workbench."""
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import subprocess
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "website"
BASE = "11354b06057a0a91c008ab170d6830f094536816"
CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text("utf-8"))
BUILD = json.loads((SITE / "supplements/build-report.json").read_text("utf-8"))


class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.ids = Counter()
        self.refs = set()
        self.asset_refs = set()
        self.links = set()
        self.downloads = set()
        self.feed(raw)

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if data.get("id"):
            self.ids[data["id"]] += 1
        for attr in ("href", "src", "poster"):
            u = data.get(attr)
            if u is None:
                continue
            if not (tag == "a" and attr == "href"):
                self.asset_refs.add(u)
            else:
                self.links.add(u)
                if "download" in data:
                    self.downloads.add(u)
            self.refs.add(u)


pages = {p.relative_to(SITE).as_posix(): Page(p.read_text("utf-8")) for p in SITE.rglob("*.html")}
report = {"topic_count": 0, "rendered_formulas": 0, "lesson_count": 0,
          "checked_local_links": 0, "unique_lab_archives": 0, "legacy_missing_refs": [], "legacy_math_routes": [],
          "all_lab_archives_byte_identical": True, "topics": []}


def local_target(page, url):
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc:
        return None
    p = unquote(parsed.path)
    target = SITE / page if not p else (SITE / page).parent / p
    target = target.resolve()
    assert target.is_relative_to(SITE), (page, url)
    if target.is_dir():
        target /= "index.html"
    key = target.relative_to(SITE).as_posix()
    return target, key, unquote(parsed.fragment)


bad = []
for name, page in sorted(pages.items()):
    base_refs = set()
    if not name.startswith(("supplements/", "papers/")) and name != "learning-library.html":
        old = subprocess.check_output(["git", "show", BASE + ":website/" + name], cwd=ROOT).decode()
        old_page = Page(old)
        base_refs = old_page.refs
        assert base_refs <= page.refs, ("removed legacy links", name, base_refs - page.refs)
        assert old_page.ids <= page.ids, ("removed legacy anchors", name, old_page.ids - page.ids)
    for u in sorted(page.refs):
        resolved = local_target(name, u)
        if resolved is None:
            continue
        target, key, fragment = resolved
        report["checked_local_links"] += 1
        # Math Lab's JS resolves path-<group>--<topic> to an existing topic.
        route = re.fullmatch(r"path-[a-z]+--([a-z0-9-]+)", fragment)
        if key == "math-lab.html" and route and route[1] in pages[key].ids and u in base_refs:
            report["legacy_math_routes"].append(u)
            continue
        if not target.is_file() or (fragment and key in pages and fragment not in pages[key].ids):
            (report["legacy_missing_refs"] if u in base_refs else bad).append([name, u])
assert not bad, bad

for group in ("index.html", "role-map.html", "learning-gaps.html", "hairdeck.html"):
    assert "supplements/index.html" in pages[group].links, group
hub = pages["supplements/index.html"]
topic_ids = {x["id"] for x in CATALOG}
assert len(topic_ids) == 13
for item, built in zip(CATALOG, BUILD["topics"], strict=True):
    number = item["id"]
    file = number + "-" + item["slug"] + ".html"
    name = "supplements/" + file
    assert built["file"] == file and built["id"] == number
    page = pages[name]
    raw = (SITE / name).read_text("utf-8")
    assert file in hub.links
    assert "supplements/" + file in pages["learning-gaps.html"].links
    assert "../learning-gaps.html#learning-gaps-" + str(item["gap"]) in page.links
    assert max(page.ids.values()) == 1, name
    assert built["formulas"] == raw.count('class="katex"') > 0, name
    assert built["headings"] >= 4 and built["localFigure"], name
    assert all(urlsplit(r).scheme in ("", "data") and not urlsplit(r).netloc for r in page.asset_refs), name
    assert not re.search(r'<script\b|(?:chatgpt\.com/c/)|(?:<audio\b|<video\b)', raw, re.I), name
    download = "downloads/" + built["source"]
    assert download in page.downloads
    data = (SITE / "supplements" / download).read_bytes()
    assert data == (Path(__file__).with_name("topics") / built["source"]).read_bytes()
    assert sha256(data).hexdigest() == built["sha256"], name
    for n in item["lessons"]:
        target = f"lesson-{n:02}.html"
        assert "../" + target in page.links
        assert name in pages[target].links
    report["rendered_formulas"] += built["formulas"]
    report["topic_count"] += 1
    report["topics"].append(dict(id=number, page=name, anchors=len(page.ids),
                                 formulas=built["formulas"], related_lessons=len(item["lessons"])))

for n in range(1, 52):
    name = f"lesson-{n:02}.html"
    assert name in pages and name in pages["index.html"].links
    report["lesson_count"] += 1
    if n >= 26:
        archive = f"downloads/examples/lesson{n:02}.zip"
        assert archive in pages[name].links
        contents = (SITE / archive).read_bytes()
        original = subprocess.check_output(["git", "show", BASE + ":website/" + archive], cwd=ROOT)
        assert contents == original
        with ZipFile(SITE / archive) as zf:
            assert zf.namelist() and zf.testzip() is None
        report["unique_lab_archives"] += 1

for sheet in ("assets/katex/katex.min.css", "assets/role-workbench/workbench.css", "supplements/supplement.css"):
    css = (SITE / sheet).read_text("utf-8")
    for match in re.findall(r"url\([\"']?([^\"')]+)[\"']?\)", css):
        if match.startswith("data:"):
            continue
        result = local_target(sheet, match)
        assert result and result[0].is_file(), (sheet, match)

print(json.dumps(report, ensure_ascii=False, indent=2))
