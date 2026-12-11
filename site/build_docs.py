#!/usr/bin/env python3
"""Build the documentation pages of the website from the Markdown in docs/.

    python3 site/build_docs.py [--out site/docs]

The Markdown stays the single source: it reads well on GitHub, and this script
renders it into site/docs/*.html with a menu, a table of contents per page,
previous/next links and a small search. Links between docs pages become links
between HTML pages; links to other files of the repo point to GitHub; images
are copied next to the pages. Needs the `markdown` package (pip install markdown).
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys

import markdown

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_URL = "https://github.com/everleepham/code-village-post"

# (group, [(page, source, menu title)]), in reading order
PAGES = [
    ("Get started", [
        ("index", "docs/README.md", "Introduction"),
        ("install", "docs/install.md", "Install and update"),
        ("quick-start", "docs/quick-start.md", "Quick start"),
    ]),
    ("Using Village", [
        ("ways-of-working", "docs/ways-of-working.md", "Ways of working"),
        ("writing-code", "docs/writing-code.md", "Writing code"),
        ("letters", "docs/letters.md", "Letters and your answers"),
        ("explain", "docs/explain.md", "Explain only"),
        ("dashboard", "docs/dashboard.md", "The dashboard"),
        ("several-repos", "docs/several-repos.md", "Several repos"),
    ]),
    ("Reference", [
        ("commands", "docs/commands.md", "Commands"),
        ("configuration", "docs/configuration.md", "Configuration"),
        ("records", "docs/records.md", "Records"),
        ("safety", "docs/safety.md", "Safety rules"),
        ("how-it-works", "docs/how-it-works.md", "How it works"),
    ]),
    ("Help", [
        ("troubleshooting", "docs/troubleshooting.md", "Troubleshooting"),
        ("changelog", "CHANGELOG.md", "Changelog"),
        ("acceptance-test", "docs/TESTING.md", "Acceptance test"),
    ]),
]
FLAT = [(group, page, source, title) for group, pages in PAGES for page, source, title in pages]
BY_SOURCE = {source: page for _, page, source, _ in FLAT}
IMAGE = re.compile(r"\.(png|jpe?g|gif|svg|webp)$", re.I)


def _version() -> str:
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as handle:
        return json.load(handle).get("version", "")


def _render(text: str):
    md = markdown.Markdown(extensions=["extra", "toc", "sane_lists"],
                           extension_configs={"toc": {"permalink": "#", "permalink_title": "Link to this section", "toc_depth": "2-3"}})
    body = md.convert(text)
    return body, md.toc_tokens


def _rewrite(body: str, source: str, out: str, images: set) -> str:
    """Docs links → pages, repo files → GitHub, images → copied next to the pages."""
    base = os.path.dirname(source)

    def target(url: str, attr: str) -> str:
        if re.match(r"^([a-z]+:|#|/)", url):
            return url
        path, _, anchor = url.partition("#")
        rel = os.path.normpath(os.path.join(base, path)).replace(os.sep, "/")
        if attr == "src" or IMAGE.search(rel):
            name = os.path.basename(rel)
            shutil.copyfile(os.path.join(ROOT, rel), os.path.join(out, "img", name))
            images.add(name)
            return "img/" + name
        if rel in BY_SOURCE:
            return BY_SOURCE[rel] + ".html" + ("#" + anchor if anchor else "")
        kind = "tree" if os.path.isdir(os.path.join(ROOT, rel)) else "blob"
        if not os.path.exists(os.path.join(ROOT, rel)):
            raise SystemExit(f"{source}: link to a missing file: {url}")
        return f"{REPO_URL}/{kind}/main/{rel}" + ("#" + anchor if anchor else "")

    return re.sub(r'(href|src)="([^"]+)"', lambda m: f'{m.group(1)}="{html.escape(target(html.unescape(m.group(2)), m.group(1)), quote=True)}"', body)


def _toc(tokens, depth: int = 3) -> str:
    items = []
    for t in tokens:
        if t["level"] == 1:
            items += [_toc_item(c, depth) for c in t.get("children", [])]
        else:
            items.append(_toc_item(t, depth))
    return "".join(items)


def _toc_item(t, depth: int) -> str:
    kids = "".join(f'<li><a href="#{c["id"]}">{c["name"]}</a></li>' for c in t.get("children", [])) if depth >= 3 else ""
    return f'<li><a href="#{t["id"]}">{t["name"]}</a>{f"<ul>{kids}</ul>" if kids else ""}</li>'


def _sections(body: str):
    """Text per heading, for the search."""
    parts = re.split(r'(<h[1-3] id="[^"]+">.*?</h[1-3]>)', body)
    current, anchor, out = "", "", []
    for part in parts:
        head = re.match(r'<h[1-3] id="([^"]+)">(.*?)</h[1-3]>', part)
        if head:
            anchor, current = head.group(1), re.sub(r"#$", "", re.sub(r"<[^>]+>", "", head.group(2)).strip()).strip()
            continue
        # block tags become spaces, inline tags vanish, so "explains</strong>." stays "explains."
        plain = re.sub(r"<[^>]+>", "", re.sub(r"</?(p|li|h\d|tr|td|th|pre|ul|ol|blockquote|div|br|table)\b[^>]*>", " ", part))
        text = re.sub(r"\s+", " ", html.unescape(plain)).strip()
        if text:
            out.append({"section": current, "anchor": anchor, "text": text[:1200]})
    return out


def _menu(current: str) -> str:
    out = []
    for group, pages in PAGES:
        here = ' aria-current="page"'
        links = "".join(f'<li><a href="{page}.html"{here if page == current else ""}>{html.escape(title)}</a></li>'
                        for page, _, title in pages)
        out.append(f'<p class="grp">{html.escape(group)}</p><ul>{links}</ul>')
    return "".join(out)


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Village docs</title>
<meta name="description" content="{description}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@500;600&family=Nunito:wght@400;600;700&family=Courier+Prime:wght@400;700&family=JetBrains+Mono:wght@400;600&display=swap">
<link rel="stylesheet" href="docs.css?v={version}">
<script>try{{if(localStorage.getItem("village-theme")==="dark")document.documentElement.dataset.theme="dark"}}catch(e){{}}</script>
</head>
<body>
<a class="skip" href="#main">Skip to the page</a>
<header class="top"><div class="wrap">
<button class="menu" id="menuBtn" aria-expanded="false" aria-controls="side">Menu</button>
<a class="brand" href="../"><span class="env" aria-hidden="true"></span><b>Village</b><span class="tag">docs</span></a>
<nav class="links" aria-label="Site"><a href="../">Home</a><a href="index.html"{docs_current}>Docs</a><a href="changelog.html">v{version}</a></nav>
<button class="theme" id="theme" aria-pressed="false" aria-label="Dark mode" title="Dark mode">☾</button>
<a class="gh" href="{repo}">GitHub</a>
</div></header>
<div class="layout">
<aside class="side" id="side" aria-label="Documentation">
<div class="search"><label class="sr" for="q">Search the docs</label><input id="q" type="search" placeholder="Search the docs" autocomplete="off"><ol id="hits" hidden></ol></div>
<nav>{menu}</nav>
</aside>
<main id="main">
<p class="crumb">{group}</p>
<article class="doc">
{body}
</article>
<p class="edit"><a href="{repo}/blob/main/{source}">Edit this page on GitHub</a></p>
<nav class="pn" aria-label="Previous and next page">{prev}{next}</nav>
</main>
<aside class="otp" aria-label="On this page">{toc}</aside>
</div>
<footer><div class="wrap"><span>Village {version} · MIT licensed · nothing is pushed without you</span><a href="{repo}">github.com/everleepham/code-village-post</a></div></footer>
<script src="docs.js?v={version}"></script>
</body>
</html>
"""


def build(out: str) -> list:
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "img"))
    here = os.path.dirname(os.path.abspath(__file__))
    for asset in ("docs.css", "docs.js"):
        shutil.copyfile(os.path.join(here, "docs-assets", asset), os.path.join(out, asset))
    version, images, index, written = _version(), set(), [], []
    for i, (group, page, source, title) in enumerate(FLAT):
        with open(os.path.join(ROOT, source), encoding="utf-8") as handle:
            text = handle.read()
        body, tokens = _render(text)
        body = _rewrite(body, source, out, images)
        first = re.search(r"<p>(.*?)</p>", body, re.S)
        description = html.escape(re.sub(r"<[^>]+>", "", first.group(1)).strip()[:180], quote=True) if first else title
        toc = _toc(tokens, 2 if page == "changelog" else 3)  # versions only: every one has Added/Fixed
        prev = (f'<a class="prev" href="{FLAT[i - 1][1]}.html"><span>Previous</span>{html.escape(FLAT[i - 1][3])}</a>' if i else "<span></span>")
        nxt = (f'<a class="next" href="{FLAT[i + 1][1]}.html"><span>Next</span>{html.escape(FLAT[i + 1][3])}</a>' if i + 1 < len(FLAT) else "")
        page_html = PAGE.format(title=html.escape(title), description=description, version=version, repo=REPO_URL,
                                menu=_menu(page), group=html.escape(group), body=body, source=source, prev=prev, next=nxt,
                                toc=f'<p>On this page</p><ul>{toc}</ul>' if toc else "", docs_current=' aria-current="page"' if page == "index" else "")
        with open(os.path.join(out, page + ".html"), "w", encoding="utf-8") as handle:
            handle.write(page_html)
        written.append(page + ".html")
        for s in _sections(body):
            index.append({"page": page + ".html", "title": title, **s})
    with open(os.path.join(out, "search.json"), "w", encoding="utf-8") as handle:
        json.dump(index, handle, ensure_ascii=False, separators=(",", ":"))
    return written


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", default=os.path.join(ROOT, "site", "docs"))
    a = parser.parse_args(argv)
    pages = build(a.out)
    print(f"built {len(pages)} pages into {os.path.relpath(a.out, ROOT)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
