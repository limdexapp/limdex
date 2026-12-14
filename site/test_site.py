"""Offline link and release checks. Run from the site folder."""
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import build


class Document(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.ids = []
        self.links = []
        self.headings = []
        self.feed(file.read_text(encoding="utf8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "h1":
            self.headings.append(tag)
        if tag == "img" and not {"alt", "height", "width"}.issubset(attrs):
            raise ValueError("Image needs a description and dimensions")
        for key in ("src", "href"):
            if key in attrs:
                self.links.append(urlsplit(attrs[key]))


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.dist = Path(temp.name)
        with patch.object(build, "OUTPUT", cls.dist):
            build.build()
        cls.pages = {f.name: Document(f) for f in cls.dist.glob("*.html")}

    def test_distribution_includes_license_notices(self):
        for source, destination in [
            (build.ROOT.parent / "LICENSE", "LICENSE.txt"),
            (build.ROOT / "assets/OFL.txt", "assets/OFL.txt"),
        ]:
            self.assertEqual((self.dist / destination).read_bytes(), source.read_bytes())

    def test_local_links_and_anchors(self):
        for name, page in self.pages.items():
            self.assertEqual(len(page.ids), len(set(page.ids)), name)
            self.assertEqual(len(page.headings), 1, name)
            for link in page.links:
                if link.scheme:
                    self.assertTrue(link.geturl().startswith(build.GITHUB))
                    continue
                file = link.path or name
                self.assertTrue((self.dist / file).is_file(), (name, link))
                if link.fragment:
                    self.assertIn(link.fragment, self.pages[file].ids, (name, file))

    def test_every_page_is_reachable(self):
        seen = set()
        queue = ["index.html"]
        while queue:
            name = queue.pop()
            if name in seen:
                continue
            seen.add(name)
            queue.extend(link.path for link in self.pages[name].links if link.path in self.pages)
        self.assertEqual(seen, set(self.pages))

    def test_product_and_release_pairing(self):
        self.assertEqual({p["repo"] for p in build.PRODUCTS}, set(build.RELEASES))
        for product in build.PRODUCTS:
            self.assertIn(product["id"] + ".html", self.pages)
            release = build.RELEASES[product["repo"]]
            self.assertTrue(re.fullmatch(r"[a-f0-9]{64}", release["sha256"]))
            self.assertRegex(release["version"], r"^v\d+\.\d+\.\d+$")
            self.assertTrue(release["filename"].endswith(".zip"))
            href = build.GITHUB + product["repo"] + "/releases/tag/" + release["version"]
            self.assertIn(href, [link.geturl() for link in self.pages["downloads.html"].links])


if __name__ == "__main__":
    unittest.main()
