#!/usr/bin/env python3
"""Static checks for the GREC showcase, test record, references and measured data."""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
RECORD = ROOT / "test-record.html"
EMBED_DIR = ROOT / "embeds"
ISSUES: list[str] = []
CHECKS = 0
_HTML_IDS: dict[Path, set[str]] = {}


def fail(message: str) -> None:
    ISSUES.append(message)


def xp_class(root, class_name: str):
    return root.xpath(
        f'.//*[contains(concat(" ", normalize-space(@class), " "), " {class_name} ")]'
    )


def text_of(element) -> str:
    return " ".join("".join(element.itertext()).split())


def html_ids(path: Path) -> set[str]:
    path = path.resolve()
    if path not in _HTML_IDS:
        _HTML_IDS[path] = set(html.fromstring(path.read_text(encoding="utf-8")).xpath("//*[@id]/@id"))
    return _HTML_IDS[path]


def check_local_reference(reference: str, base_dir: Path, source: str, ids: set[str]) -> None:
    global CHECKS
    CHECKS += 1
    if not reference:
        fail(f"{source}: empty reference")
        return
    reference = reference.strip()
    if reference.startswith(("http://", "https://", "//", "mailto:", "tel:", "data:", "javascript:")):
        return
    path_part, _, fragment = reference.partition("#")
    if not path_part:
        if fragment and unquote(fragment) not in ids:
            fail(f"{source}: missing fragment target #{fragment}")
        return
    path_part = path_part.split("?", 1)[0]
    target = (base_dir / unquote(path_part)).resolve()
    if not target.exists():
        fail(f"{source}: missing local target {reference}")
        return
    if fragment and target.suffix.lower() in {".html", ".htm"}:
        if unquote(fragment) not in html_ids(target):
            fail(f"{source}: missing cross-page fragment {reference}")


def check_external_resources(tree, source: str) -> None:
    global CHECKS
    for element in tree.xpath("//*[@src]"):
        value = element.get("src") or ""
        CHECKS += 1
        if value.startswith(("http://", "https://", "//")):
            fail(f"{source}: external src is not allowed ({element.tag}: {value[:90]})")
    for element in tree.xpath("//link[@href]"):
        value = element.get("href") or ""
        CHECKS += 1
        if value.startswith(("http://", "https://", "//")):
            fail(f"{source}: external link resource ({element.get('rel')}: {value[:90]})")
    for element in tree.xpath("//iframe[@src or @data-src]"):
        value = element.get("src") or element.get("data-src") or ""
        CHECKS += 1
        if value.startswith(("http://", "https://", "//")):
            fail(f"{source}: external iframe ({value[:90]})")


def check_page(tree, source: str, base_dir: Path) -> None:
    global CHECKS
    ids = [e.get("id") for e in tree.xpath("//*[@id]")]
    for value in sorted({x for x in ids if ids.count(x) > 1}):
        fail(f"{source}: duplicate id {value}")
    id_set = set(ids)
    # Local content references
    for element in tree.xpath("//a[@href]"):
        check_local_reference(element.get("href"), base_dir, source, id_set)
    for element in tree.xpath("//img[@src]"):
        check_local_reference(element.get("src"), base_dir, source, id_set)
    for element in tree.xpath("//iframe[@src or @data-src]"):
        value = element.get("src") or element.get("data-src")
        check_local_reference(value, base_dir, source, id_set)
        if not (element.get("title") or "").strip():
            fail(f"{source}: iframe without a title")
    for element in tree.xpath("//use[@href]"):
        target = (element.get("href") or "").lstrip("#")
        if target and target not in id_set:
            fail(f"{source}: missing SVG symbol {target}")
    # Images and controls
    for element in tree.xpath("//img"):
        if "alt" not in element.attrib:
            fail(f"{source}: image without alt ({(element.get('src') or '')[:80]})")
    for element in tree.xpath("//button"):
        if not element.get("type"):
            fail(f"{source}: button without type ({text_of(element)[:40]})")
    # External anchors opened in new tabs should be isolated.
    for element in tree.xpath('//a[@target="_blank"]'):
        rel = (element.get("rel") or "").split()
        if "noopener" not in rel:
            fail(f"{source}: target=_blank without noopener ({text_of(element)[:60]})")
    check_external_resources(tree, source)


def check_headings(tree, source: str) -> None:
    levels = []
    for element in tree.xpath("//h1|//h2|//h3|//h4|//h5|//h6"):
        levels.append(int(element.tag[1]))
    if not levels or levels[0] != 1:
        fail(f"{source}: the first heading should be h1")
    previous = levels[0] if levels else 0
    for level in levels[1:]:
        if level > previous + 1:
            fail(f"{source}: heading level skipped ({previous} -> {level})")
        previous = level
    if levels.count(1) != 1:
        fail(f"{source}: expected exactly one h1, found {levels.count(1)}")


def check_data() -> None:
    global CHECKS
    data = json.loads((ROOT / "data" / "recommendations.json").read_text(encoding="utf-8"))
    screens = json.loads((ROOT / "data" / "screenshots-manifest.json").read_text(encoding="utf-8"))
    tree = html.fromstring(INDEX.read_text(encoding="utf-8"))

    tabs = tree.xpath('//button[@role="tab"]')
    CHECKS += 1
    if len(tabs) != 6:
        fail(f"index.html: expected 6 sample tabs, found {len(tabs)}")
    tab_ids = {tab.get("id") for tab in tabs}
    for tab in tabs:
        controls = tab.get("aria-controls")
        if controls not in {el.get("id") for el in tree.xpath("//*[@role='tabpanel']")}:
            fail(f"index.html: tab {tab.get('id')} controls missing panel {controls}")

    for index, category in enumerate(data["categories"]):
        slug = category["slug"]
        CHECKS += 1
        panel = tree.xpath(f'//*[@id="panel-{slug}"]')
        if not panel:
            fail(f"index.html: missing panel-{slug}")
            continue
        panel = panel[0]
        if index == 0 and panel.get("hidden") is not None:
            fail("index.html: the first panel should be visible")
        top = xp_class(panel, "top-result")
        if len(top) != 5:
            fail(f"index.html: panel-{slug} has {len(top)} top results, expected 5")
        else:
            for rank, (row, rec) in enumerate(zip(top, category["recommend"]["response"]["recommendations"][:5]), start=1):
                names = xp_class(row, "top-name")
                if not names or names[0].text_content().strip() != rec["name"]:
                    fail(f"index.html: panel-{slug} top result {rank} name differs from JSON")
                href = names[0].get("href") if names else ""
                if f"/app/{rec['appid']}/" not in (href or ""):
                    fail(f"index.html: panel-{slug} top result {rank} appid link differs from JSON")
        inputs = xp_class(panel, "input-name")
        rendered_inputs = sorted(el.text_content().strip() for el in inputs)
        expected_inputs = sorted(game["name"] for game in category["inputs"])
        if rendered_inputs != expected_inputs:
            fail(f"index.html: panel-{slug} input names differ from JSON")
        iframe = panel.xpath(".//iframe")
        if not iframe:
            fail(f"index.html: panel-{slug} has no iframe")
        else:
            target = iframe[0].get("src") or iframe[0].get("data-src")
            if target != f"embeds/{slug}.html":
                fail(f"index.html: panel-{slug} iframe target {target}")
            if (iframe[0].get("src") is not None) != (index == 0):
                fail(f"index.html: panel-{slug} initial src state is wrong")
        embed_file = EMBED_DIR / f"{slug}.html"
        if not embed_file.exists():
            fail(f"missing {embed_file}")
            continue
        embed = html.fromstring(embed_file.read_text(encoding="utf-8"))
        cards = xp_class(embed, "game-card")
        if len(cards) != 12:
            fail(f"embeds/{slug}.html: {len(cards)} cards, expected 12")
        if not embed.xpath("//div[contains(@class,'static-snapshot-banner')]"):
            fail(f"embeds/{slug}.html: missing static snapshot banner")
        if embed.xpath("//script"):
            fail(f"embeds/{slug}.html: script tags remain in a static snapshot")
        for img in embed.xpath("//img"):
            src = img.get("src") or ""
            if not src.startswith("../assets/img/games/") or not (ROOT / "embeds" / src).resolve().exists():
                fail(f"embeds/{slug}.html: non-local game cover {src[:90]}")
        check_page(embed, f"embeds/{slug}.html", EMBED_DIR)
        check_headings(embed, f"embeds/{slug}.html")

    # Gallery data
    gallery = xp_class(tree, "shot-card")
    CHECKS += 1
    if len(gallery) != 10:
        fail(f"index.html: {len(gallery)} gallery cards, expected 10")
    seen = set()
    for card in gallery:
        link = card.xpath(".//a[@data-full]")
        if not link:
            fail("index.html: gallery card without a data-full link")
            continue
        link = link[0]
        full = link.get("data-full")
        if full in seen:
            fail(f"index.html: duplicate gallery image {full}")
        seen.add(full)
        if local_path(full, ROOT) is None or not local_path(full, ROOT).exists():
            fail(f"index.html: missing gallery image {full}")
        if not link.get("data-title") or not link.get("data-caption"):
            fail(f"index.html: gallery image {full} lacks a title or caption")
    for item in screens["items"]:
        for key in ("thumb", "full"):
            path = ROOT / item[key]
            if not path.exists():
                fail(f"screenshots-manifest: missing {path}")
        source_png = ROOT / item.get("source_png", "")
        if item.get("source_png") and not source_png.exists():
            fail(f"screenshots-manifest: missing raw source {item['source_png']}")

    # Legacy records are merged into one rendered page.
    legacy_hrefs = tree.xpath(
        '//a[contains(@href,"docs/data-test-notes.md") or contains(@href,"docs/additional-api-tests.md") or contains(@href,"docs/site-qa.md")]'
    )
    CHECKS += 1
    if legacy_hrefs:
        fail("index.html: legacy Markdown test-record links remain")
    if not tree.xpath('//nav[contains(@class,"section-nav")]//a[@href="test-record.html"]'):
        fail('index.html: missing navigation link to test-record.html')
    if not (ROOT / "test-record.html").exists():
        fail("missing test-record.html")

    # Merged test record page.
    record_tree = html.fromstring(RECORD.read_text(encoding="utf-8"))
    check_page(record_tree, "test-record.html", ROOT)
    check_headings(record_tree, "test-record.html")
    required_record_ids = {
        "summary", "environment", "api-first", "api-supplement", "page-display", "findings", "reproduce"
    }
    CHECKS += 1
    missing_ids = sorted(required_record_ids - set(record_tree.xpath("//*[@id]/@id")))
    if missing_ids:
        fail(f"test-record.html: missing section ids {missing_ids}")
    for label in ("首轮接口实测", "补充接口实测", "页面展示测试"):
        CHECKS += 1
        if label not in record_tree.text_content():
            fail(f"test-record.html: missing section title {label}")
    record_legacy = record_tree.xpath(
        '//a[contains(@href,"data-test-notes.md") or contains(@href,"additional-api-tests.md") or contains(@href,"site-qa.md")]'
    )
    CHECKS += 1
    if record_legacy:
        fail("test-record.html: legacy Markdown link remains")

    for relative in ("data/recommendations.json", "data/additional-tests.json", "scripts/verify_deployment.py"):
        if not (ROOT / relative).exists():
            fail(f"missing test artifact {relative}")


def local_path(reference: str, base_dir: Path) -> Path | None:
    if not reference:
        return None
    reference = reference.strip()
    if reference.startswith(("#", "http://", "https://", "//", "mailto:", "tel:", "data:", "javascript:")):
        return None
    reference = reference.split("#", 1)[0].split("?", 1)[0]
    if not reference:
        return None
    return (base_dir / unquote(reference)).resolve()


def check_css_fonts() -> None:
    global CHECKS
    for css_path in sorted((ROOT / "assets" / "css").glob("*.css")):
        css = css_path.read_text(encoding="utf-8")
        for match in re.finditer(r"url\((['\"]?)([^)'\"]+)\1\)", css):
            reference = match.group(2)
            CHECKS += 1
            if reference.startswith(("data:", "http://", "https://", "//")):
                fail(f"assets/css/{css_path.name}: external or embedded URL {reference[:90]}")
                continue
            path = (css_path.parent / reference).resolve()
            if not path.exists():
                fail(f"assets/css/{css_path.name}: missing referenced file {reference}")
        if "@import" in css:
            fail(f"assets/css/{css_path.name}: unexpected @import")


def main() -> None:
    for html_path, source, base_dir in (
        (INDEX, "index.html", ROOT),
        (RECORD, "test-record.html", ROOT),
    ):
        if not html_path.exists():
            fail(f"missing {source}")
            continue
        text = html_path.read_text(encoding="utf-8")
        if re.search(r"\{\{[A-Z_]+\}\}", text):
            fail(f"{source}: unresolved template placeholder")
        if re.search(r"CHECK_COUNT_PLACEHOLDER", text):
            fail(f"{source}: unresolved check-count placeholder")
        tree = html.fromstring(text)
        check_page(tree, source, base_dir)
        check_headings(tree, source)

    check_css_fonts()
    check_data()

    if ISSUES:
        print(f"FAILED: {len(ISSUES)} issue(s) across {CHECKS} checks")
        for issue in ISSUES:
            print(f"  - {issue}")
        raise SystemExit(1)
    print(f"OK: {CHECKS} checks passed; local references, cross-page anchors, structure, alt text, headings and data are consistent.")


if __name__ == "__main__":
    main()
