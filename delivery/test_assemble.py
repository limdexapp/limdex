"""Check configuration and the private/static boundary without deployment tools."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import assemble


class TestAssembly(unittest.TestCase):
    params = dict(origin="https://download.example.test",
                  database_id="01234567-89ab-cdef-0123-456789abcdef", bucket="sample-private")

    def test_default_is_off_and_one_origin_only(self):
        config = assemble.config(**self.params)
        self.assertEqual(config["vars"]["ENABLED"], "false")
        self.assertEqual(set(config["vars"]), {"ENABLED", "SITE_ORIGIN"})
        self.assertEqual(config["ratelimits"][0]["name"], "WINDOWS_LIMIT")
        self.assertEqual(config["ratelimits"][0]["simple"]["period"], 60)
        self.assertFalse(config["workers_dev"])
        self.assertFalse(config["preview_urls"])
        self.assertFalse(config["observability"]["enabled"])
        self.assertEqual(config["routes"], [{"pattern": "download.example.test", "custom_domain": True}])
        self.assertTrue(config["assets"]["run_worker_first"])
        self.assertEqual(config["triggers"]["crons"], ["17 3 * * *"])

    def test_invalid_configuration(self):
        for name, value in (("origin", "http://example.test"), ("origin", "https://*.example.test"),
                            ("origin", "https://example.test/"), ("origin", "https://a@b.test"),
                            ("database_id", "sample"), ("bucket", "../public")):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                assemble.config(**(self.params | {name: value}))

    @staticmethod
    def fake_objects(review, stage):
        (stage / "objects").mkdir(parents=True)
        (stage / "objects/test.zip").write_bytes(b"private contents")
        manifest = {"schema": 1, "builds": {"test": {"statement": "I agree."}}}
        (stage / "manifest.json").write_text(json.dumps(manifest))
        return manifest

    @patch.object(assemble, "prepare", fake_objects)
    def test_public_tree_excludes_objects_and_configuration(self):
        with TemporaryDirectory() as temp:
            out = Path(temp) / "kit"
            settings = assemble.config(**self.params)
            assemble.assemble(None, out, settings)
            worker = out / "worker"
            public = worker / settings["assets"]["directory"]
            self.assertTrue((out / "objects/test.zip").is_file())
            self.assertEqual(json.loads((worker / "wrangler.json").read_bytes()), settings)
            self.assertFalse((out / "manifest.json").exists())
            manifest = json.loads((worker / "manifest.json").read_bytes())
            self.assertEqual(manifest["schema"], 1)
            self.assertEqual(manifest["builds"]["test"], {
                "statement": "I agree. I also agree to the Limdex Terms of Use.",
                "siteTermsSha256": assemble.sha((public / "docs-terms.html").read_bytes()),
            })
            downloads = (public / "downloads.html").read_text(encoding="utf8")
            for product in ("trade-bot", "rolimons"):
                section = downloads.split(f'<section id="{product}"', 1)[1].split("</section>", 1)[0]
                self.assertIn("Show Windows build steps", section)
                self.assertIn("data-build", section)
                for architecture in ("x64", "x86"):
                    self.assertIn(f'value="{architecture}"', section)
            self.assertNotIn('data-package=', downloads)
            for file in public.rglob("*"):
                self.assertNotIn(file.suffix, {".zip", ".exe", ".msi", ".sql", ".json", ".mjs"})
            with self.assertRaises(ValueError):
                assemble.assemble(None, out, settings)
            with self.assertRaises(ValueError):
                assemble.assemble(None, out.parent / "failed", settings, adurite_zip=out / "wrong.zip")
            self.assertFalse((out.parent / "failed").exists())
