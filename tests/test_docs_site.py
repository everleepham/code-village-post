"""The documentation website builds, and every link in it leads somewhere."""

import html
import os
import re
import shutil
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:
    import markdown  # noqa: F401
    HAVE_MARKDOWN = True
except ImportError:
    HAVE_MARKDOWN = False


@unittest.skipUnless(HAVE_MARKDOWN, "pip install markdown to build the docs")
class DocsSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(ROOT, "site"))
        import build_docs
        cls.build_docs = build_docs
        cls.out = tempfile.mkdtemp(prefix="cvp-docs-")
        cls.pages = build_docs.build(cls.out)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.out, True)

    def read(self, page):
        with open(os.path.join(self.out, page), encoding="utf-8") as f:
            return f.read()

    def test_every_docs_page_is_built_and_listed(self):
        sources = {s for _, _, s, _ in self.build_docs.FLAT}
        on_disk = {"docs/" + f for f in os.listdir(os.path.join(ROOT, "docs")) if f.endswith(".md") and f != "GUIDE.md"}
        self.assertEqual(on_disk - sources, set(), "a Markdown page in docs/ is missing from the website menu")
        self.assertEqual(len(self.pages), len(self.build_docs.FLAT))

    def test_every_internal_link_and_anchor_exists(self):
        ids = {p: set(re.findall(r'\bid="([^"]+)"', self.read(p))) for p in self.pages}
        broken = []
        for page in self.pages:
            for attr, url in re.findall(r'(href|src)="([^"]+)"', self.read(page)):
                url = html.unescape(url)
                parts = urlsplit(url)
                if parts.scheme or url.startswith("../"):
                    continue
                target = parts.path.split("?")[0] or page
                if not os.path.exists(os.path.join(self.out, target)):
                    broken.append(f"{page}: {url} (no such file)")
                elif parts.fragment and target.endswith(".html") and parts.fragment not in ids.get(target, set()):
                    broken.append(f"{page}: {url} (no such section)")
        self.assertEqual(broken, [])

    def test_repo_links_point_to_files_that_exist(self):
        base = self.build_docs.REPO_URL + "/"
        for page in self.pages:
            for url in re.findall(r'href="(' + re.escape(base) + r'(?:blob|tree)/main/[^"#]+)', self.read(page)):
                rel = url.split("/main/", 1)[1]
                self.assertTrue(os.path.exists(os.path.join(ROOT, rel)), f"{page}: {url}")

    def test_search_index_covers_every_page(self):
        import json
        with open(os.path.join(self.out, "search.json"), encoding="utf-8") as f:
            index = json.load(f)
        self.assertEqual({e["page"] for e in index}, set(self.pages))
        self.assertFalse([e for e in index if e["section"].endswith("#")], "permalink signs leak into section names")

    def test_the_home_page_links_to_the_docs(self):
        with open(os.path.join(ROOT, "site", "index.html"), encoding="utf-8") as f:
            home = f.read()
        self.assertIn('href="docs/"', home)
        self.assertIn("It takes a village to understand a codebase", home)
        for src in re.findall(r'src="docs/(img/[^"]+)"', home):  # pictures the docs build copies next to the pages
            self.assertTrue(os.path.exists(os.path.join(self.out, src)), src)
        for gone in ("vendor/three.min.js", "/village:start", "snow globe"):
            self.assertNotIn(gone, home)


if __name__ == "__main__":
    unittest.main()
