"""Build an isolated Worker directory, static site and private package store offline."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import time
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from prepare import ROOT, plain, prepare, read, require, sha

LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
DB_ID = r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"


def config(origin, database_id, bucket):
    require(re.fullmatch(rf"https://(?:{LABEL}\.)+[a-z]{{2,63}}", origin)
            and len(origin) <= 261, "Use a dedicated HTTPS origin with no path or slash")
    require(re.fullmatch(DB_ID, database_id) and re.fullmatch(LABEL, bucket)
            and len(bucket) >= 3, "Invalid D1 database ID or R2 bucket name")
    return {
        "name": "limdex-downloads", "main": "entry.mjs", "compatibility_date": "2026-06-01",
        "workers_dev": False, "preview_urls": False, "observability": {"enabled": False},
        "routes": [{"pattern": origin.removeprefix("https://"), "custom_domain": True}],
        "assets": {"directory": "./public", "binding": "ASSETS", "run_worker_first": True,
                   "html_handling": "auto-trailing-slash"},
        "vars": {"SITE_ORIGIN": origin, "ENABLED": "false"},
        "ratelimits": [{"name": "WINDOWS_LIMIT", "namespace_id": "15201",
                        "simple": {"limit": 30, "period": 60}}],
        "r2_buckets": [{"binding": "PACKAGES", "bucket_name": bucket}],
        "d1_databases": [{"binding": "RECEIPTS", "database_id": database_id}],
        "triggers": {"crons": ["17 3 * * *"]},
    }


def assemble(review, out, settings, adurite_zip=None, windows_setup=False, *,
             guides_dir=None, catalog_setup_zip=None, catalog_setup_sha256=None,
             credential_setup_zip=None, credential_setup_sha256=None):
    require(out.name not in ("", ".", "..") and not os.path.lexists(out),
            "Choose a new private output directory")
    parent = plain(out.parent)
    # Build into a new directory, never copy a previous dist tree or a user's web root.
    with TemporaryDirectory(prefix="limdex-assemble-", dir=parent) as tmp:
        stage = Path(tmp) / "stage"
        manifest = prepare(review, stage)
        worker = stage / "worker"
        worker.mkdir()
        for name in ("worker.mjs", "pages.mjs", "entry.mjs", "index.mjs", "schema.sql"):
            (worker / name).write_bytes(read(ROOT / "delivery" / name))
        (worker / "wrangler.json").write_text(json.dumps(settings, indent=2) + "\n",
                                              encoding="utf8", newline="\n")
        spec = spec_from_file_location("site_build", ROOT / "site" / "build.py")
        site = module_from_spec(spec)
        spec.loader.exec_module(site)
        site.OUTPUT = worker / "public"
        site.build(adurite_zip, guides_dir, catalog_setup_zip, catalog_setup_sha256,
                   credential_setup_zip=credential_setup_zip, credential_setup_sha256=credential_setup_sha256)
        # Preserve the reviewed Windows statement and bind assent to this exact site release.
        terms = sha((site.OUTPUT / "docs-terms.html").read_bytes())
        for key, item in manifest["builds"].items():
            if windows_setup:
                from windows.build_setup import build_setup
                item["setup"] = build_setup(key, item, stage / "objects")
            item["siteTermsSha256"] = terms
            item["statement"] += " I also agree to the Limdex Terms of Use."
        (worker / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                              encoding="utf8", newline="\n")
        (stage / "manifest.json").unlink()
        # On Windows the scanner can briefly hold a newly compiled EXE open.
        for attempt in range(31):
            try:
                stage.rename(parent / out.name)
                break
            except PermissionError:
                if os.name != "nt" or attempt == 30 or os.path.lexists(out):
                    raise
                time.sleep(0.5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("review", "out", "adurite-zip", "guides-dir", "catalog-setup-zip", "credential-setup-zip"):
        parser.add_argument("--" + name, type=Path, required=name in ("review", "out"))
    for name in ("origin", "database-id", "bucket"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--catalog-setup-sha256")
    parser.add_argument("--credential-setup-sha256")
    parser.add_argument("--windows-setup", action="store_true", help="Build prerequisite installers on Windows")
    args = parser.parse_args()
    try:
        configuration = config(args.origin, args.database_id, args.bucket)
        assemble(args.review, args.out, configuration, args.adurite_zip, args.windows_setup,
                 guides_dir=args.guides_dir, catalog_setup_zip=args.catalog_setup_zip,
                 catalog_setup_sha256=args.catalog_setup_sha256, credential_setup_zip=args.credential_setup_zip,
                 credential_setup_sha256=args.credential_setup_sha256)
    except (OSError, KeyError, ValueError, TypeError, BadZipFile) as error:
        raise SystemExit(f"Assembly failed: {error}") from None
    print("Built private objects and a Worker with Windows delivery disabled. Nothing deployed.")
