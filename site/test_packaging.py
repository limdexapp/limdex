"""Keep the website and source archive notices in sync."""
import sys
import unittest
from unittest.mock import patch

import build

with patch.object(sys, "path", [str(build.ROOT.parent), *sys.path]):
    from tools import package_site


class AttributionTests(unittest.TestCase):
    def setUp(self):
        self.source = {"LICENSE": b"MIT", "site/assets/OFL.txt": b"OFL",
                       "docs/attribution.md": "# Credits\n\nRolimon’s artwork\n[MIT License](../LICENSE)\n".encode("utf8")}
        self.static = {"ATTRIBUTION.txt": "Credits\n\nRolimon’s artwork\nMIT License (LICENSE.txt)\n".encode("utf8")}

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
        for value in (None, b"Old credits\n", notice[:-1], notice + b"\n"):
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
