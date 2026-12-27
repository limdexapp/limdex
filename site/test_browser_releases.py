"""Store approvals can arrive in either order. Exercise the generated pages for each case."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import build


class BrowserReleases(unittest.TestCase):
    def test_independent_store_rollout(self):
        read_text = Path.read_text
        for chrome, firefox, connected in (
            ("1.3.1", None, ""),
            ("1.4.0", None, "Chrome"),
            ("1.3.1", "1.4.0", "Firefox"),
            ("1.4.0", "1.4.0", "Chrome and Firefox"),
        ):
            with self.subTest(chrome=chrome, firefox=firefox), tempfile.TemporaryDirectory() as tmp:
                def read(path, *args, **kwargs):
                    text = read_text(path, *args, **kwargs)
                    if path.name != "releases.json":
                        return text
                    data = json.loads(text)
                    data["limdex-catalog"].update(version=chrome, firefox_version=firefox,
                                                   filename=f"limdex-catalog-chrome-{chrome}.zip")
                    return json.dumps(data)

                with patch.object(Path, "read_text", read):
                    module = runpy.run_path(str(build.ROOT / "build.py"))
                out = Path(tmp) / "dist"
                generate = module["build"]
                with patch.dict(generate.__globals__, OUTPUT=out):
                    generate()
                helper_ff = bool(module["RELEASES"]["limdex-market"].get("helper_firefox_version"))
                self.assertEqual((out / "assets/firefox.webp").is_file(), bool(firefox or helper_ff))
                for name in ("downloads", "extensions", "docs-catalog"):
                    page = (out / (name + ".html")).read_text(encoding="utf8")
                    self.assertIn(build.CHROME_STORE, page)
                    self.assertEqual(build.FIREFOX_STORE in page, bool(firefox))
                self.assertEqual("Add to Firefox" in (out / "docs-catalog.html").read_text(encoding="utf8"), bool(firefox))
                guide = (out / "docs-catalog.html").read_text(encoding="utf8")
                availability = "Available with Catalog 1.4 for " + connected if connected else "Coming in Catalog 1.4"
                self.assertIn(availability, guide)
                download = (out / "downloads.html").read_text(encoding="utf8")
                self.assertIn('href="#catalog-setup"', download)
                product = (out / "catalog.html").read_text(encoding="utf8")
                self.assertEqual("catalog-market-dark.webm" in product, bool(connected))
