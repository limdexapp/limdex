"""Keep the website and source archive notices in sync."""
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile
import unittest
from unittest.mock import patch

import build

with patch.object(sys, "path", [str(build.ROOT.parent), *sys.path]):
    from tools import package_site


class ArchiveAssetsTests(unittest.TestCase):
    def test_archive_has_exact_expected_local_assets(self):
        expected = {
            "assets/palette.css", "assets/mark.svg", "assets/chrome.svg", "assets/OFL.txt", "assets/limdex-share.png",
            *{f"assets/{task}-{theme}.{ext}" for entries in build.WALKS.values()
              for task, _, _ in entries for theme in ("light", "dark") for ext in ("webm", "webp")},
            "assets/review.webp", "assets/review-light.webp",
            "assets/trades-inventory.webp", "assets/trades-inventory-light.webp",
            "assets/ad-poster.webp", "assets/ad-poster-light.webp",
            "assets/market-wanted.webp", "assets/market-wanted-light.webp",
            "assets/popup.webp", "assets/popup-light.webp",
            "assets/store-export.webp", "assets/store-export-light.webp",
            *{f"assets/roblox-{step}.webp" for step in ("security", "manual", "verify", "key-example", "trades")},
            *{f"assets/setup-{step}.webp" for step in ("wizard", "toolbar", "found", "check")},
            *{f"assets/sync-{step}.webp" for step in ("status", "stop", "options", "selection", "result")},
            *(["assets/firefox.webp"] if build.FIREFOX_VERSION else []),
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(build, "OUTPUT", root / "dist"):
                build.build()
            files = {path.relative_to(root / "dist").as_posix(): path.read_bytes()
                     for path in (root / "dist").rglob("*") if path.is_file()}
            self.assertEqual({name for name in files if name.startswith("assets/")}, expected)
            self.assertFalse(any(name.startswith("guides/") for name in files))
            with patch.object(package_site, "ARTIFACTS", root):
                package_site.package("site-test", files, "test-revision")
            with ZipFile(root / "site-test.zip") as archive:
                self.assertEqual(set(archive.namelist()), set(files))
                for name in expected:
                    self.assertEqual(archive.read(name), files[name])



class AttributionTests(unittest.TestCase):
    def setUp(self):
        self.source = {"LICENSE": b"MIT", "site/assets/OFL.txt": b"OFL",
                       "docs/attribution.md": "# License notice\n\nThird-party artwork\n[MIT License](../LICENSE)\n".encode("utf8")}
        self.static = {"ATTRIBUTION.txt": "License notice\n\nThird-party artwork\nMIT License (LICENSE.txt)\n".encode("utf8")}

    def verify(self):
        package_site.verify_notices(self.source, self.static, build.attribution_text)

    def test_static_notice_matches_source_with_one_final_lf(self):
        self.verify()

    def test_all_source_notices_are_required(self):
        for name in self.source:
            with self.subTest(name=name), patch.dict(self.source):
                del self.source[name]
                with self.assertRaisesRegex(ValueError, "Source license or attribution missing"):
                    self.verify()

    def test_reject_missing_stale_or_truncated_static_notice(self):
        notice = self.static["ATTRIBUTION.txt"]
        for value in (None, b"Old notice\n", notice[:-1], notice + b"\n"):
            with self.subTest(value=value), patch.dict(self.static):
                if value is None:
                    self.static.clear()
                else:
                    self.static["ATTRIBUTION.txt"] = value
                with self.assertRaisesRegex(ValueError, "Static attribution"):
                    self.verify()

    def test_blank_source_cannot_validate_blank_static_notice(self):
        self.source["docs/attribution.md"] = b"\n"
        self.static["ATTRIBUTION.txt"] = b"\n"
        with self.assertRaisesRegex(ValueError, "Static attribution"):
            self.verify()
