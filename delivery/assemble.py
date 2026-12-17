"""Build an isolated Worker directory, static site and private package store offline."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from prepare import ROOT, plain, prepare, read, require

LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
AUD = r"[a-f0-9]{64}"
DB_ID = r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"


def config(origin, issuer, aud, database_id, bucket):
    require(re.fullmatch(rf"https://(?:{LABEL}\.)+[a-z]{{2,63}}", origin)
            and len(origin) <= 261, "Use a dedicated HTTPS origin with no path or slash")
    require(re.fullmatch(rf"https://{LABEL}\.cloudflareaccess\.com", issuer)
            and re.fullmatch(AUD, aud), "Invalid Access issuer or audience")
    require(re.fullmatch(DB_ID, database_id) and re.fullmatch(LABEL, bucket)
            and len(bucket) >= 3, "Invalid D1 database ID or R2 bucket name")
    return {
        "name": "limdex-downloads", "main": "entry.mjs", "compatibility_date": "2026-06-01",
        "workers_dev": False, "preview_urls": False, "observability": {"enabled": False},
        "routes": [{"pattern": origin.removeprefix("https://"), "custom_domain": True}],
        "assets": {"directory": "./public", "binding": "ASSETS", "run_worker_first": True,
                   "html_handling": "auto-trailing-slash"},
        "vars": {"SITE_ORIGIN": origin, "ACCESS_ISSUER": issuer, "ACCESS_AUD": aud,
                 "ENABLED": "false"},
        "r2_buckets": [{"binding": "PACKAGES", "bucket_name": bucket}],
        "d1_databases": [{"binding": "RECEIPTS", "database_id": database_id}],
        "triggers": {"crons": ["17 3 * * *"]},
    }


def assemble(review, out, settings, catalog_zip=None, adurite_zip=None):
    require(out.name not in ("", ".", "..") and not os.path.lexists(out),
            "Choose a new private output directory")
    parent = plain(out.parent)
    # Build into a new directory, never copy a previous dist tree or a user's web root.
    with TemporaryDirectory(prefix="limdex-assemble-", dir=parent) as tmp:
        stage = Path(tmp) / "stage"
        prepare(review, stage)
        worker = stage / "worker"
        worker.mkdir()
        (stage / "manifest.json").rename(worker / "manifest.json")
        for name in ("worker.mjs", "pages.mjs", "access.mjs", "entry.mjs", "schema.sql"):
            (worker / name).write_bytes(read(ROOT / "delivery" / name))
        (worker / "wrangler.json").write_text(json.dumps(settings, indent=2) + "\n",
                                              encoding="utf8", newline="\n")
        spec = spec_from_file_location("site_build", ROOT / "site" / "build.py")
        site = module_from_spec(spec)
        spec.loader.exec_module(site)
        site.OUTPUT = worker / "public"
        site.build(catalog_zip, adurite_zip)
        stage.rename(parent / out.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("review", "out", "catalog-zip", "adurite-zip"):
        parser.add_argument("--" + name, type=Path, required=name in ("review", "out"))
    for name in ("origin", "issuer", "aud", "database-id", "bucket"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        configuration = config(args.origin, args.issuer, args.aud, args.database_id, args.bucket)
        assemble(args.review, args.out, configuration, args.catalog_zip, args.adurite_zip)
    except (OSError, KeyError, ValueError, TypeError, BadZipFile) as error:
        raise SystemExit(f"Assembly failed: {error}") from None
    print("Built private objects and a Worker with Windows delivery disabled. Nothing deployed.")
