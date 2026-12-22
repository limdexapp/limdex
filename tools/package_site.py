"""Package the static site and tracked site sources from a clean local revision."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import re
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
ARTIFACTS = ROOT / "build"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def verify_notices(source, static, attribution_text):
    if not {"LICENSE", "site/assets/OFL.txt", "docs/attribution.md"} <= source.keys():
        raise ValueError("Source license or attribution missing")
    # Compare against the Git blob, independently of what the builder read from disk.
    notice = attribution_text(source["docs/attribution.md"].decode("utf8"))
    if not notice.strip() or static.get("ATTRIBUTION.txt") != (notice + "\n").encode("utf8"):
        raise ValueError("Static attribution does not match the tracked notice")


def package(name, files, commit):
    output = ARTIFACTS / (name + ".zip")
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path, data in sorted(files.items()):
            # Keep ZIP metadata independent of the build clock and local OS.
            info = ZipInfo(path)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(files)
    digest = sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n", encoding="utf8", newline="\n")
    manifest = {"commit": commit, "archive": output.name, "sha256": digest,
                "files": {path: sha256(data).hexdigest() for path, data in sorted(files.items())}}
    output.with_suffix(".zip.build.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8", newline="\n")
    print(output.name, digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adurite-zip", type=Path)
    parser.add_argument("--guides-dir", type=Path)
    parser.add_argument("--catalog-setup-zip", type=Path)
    parser.add_argument("--catalog-setup-sha256")
    parser.add_argument("--credential-setup-zip", type=Path)
    parser.add_argument("--credential-setup-sha256")
    args = parser.parse_args()
    if git("status", "--porcelain", "--untracked-files=all").strip():
        raise SystemExit("Package from a clean checkout without local changes")
    commit = git("rev-parse", "HEAD").decode().strip()
    ARTIFACTS.mkdir(exist_ok=True)
    spec = spec_from_file_location("site_build", SITE / "build.py")
    site = module_from_spec(spec)
    spec.loader.exec_module(site)
    site.build(args.adurite_zip, args.guides_dir, args.catalog_setup_zip, args.catalog_setup_sha256,
               credential_setup_zip=args.credential_setup_zip, credential_setup_sha256=args.credential_setup_sha256)
    top = {"index.html", "downloads.html", "trades.html", "market.html", "_redirects", "trade-bot.html", "rolimons.html", "catalog.html",
           "docs.html", "style.css", "theme.js", "main.js", "search.js", "LICENSE.txt", "ATTRIBUTION.txt", "_headers"}
    guides = json.loads((SITE / "guides.json").read_text(encoding="utf8"))
    top.update(site.document(guide) for guide in guides)
    top.add("extensions.html")
    features = json.loads((SITE / "features.json").read_text(encoding="utf8"))
    folders = {"rolimons": "market", "trade-bot": "trades"}
    top.update(f'{folders[f["product"]]}/{slug}/index.html' for slug, f in features.items())
    if args.adurite_zip:
        top.add("downloads/adurite-helper.zip")
    if args.catalog_setup_zip:
        top.add("downloads/catalog-setup.zip")
    if args.credential_setup_zip:
        top.add(site.CREDENTIAL_SETUP_DOWNLOAD)
    for stem in site.reviewed_videos(args.guides_dir):
        top.update(f"guides/{stem}.{ext}" for ext in ("mp4", "vtt", "txt", "jpg"))
    tracked = git("ls-tree", "-r", "--name-only", "-z", commit, "--", "LICENSE", "site", "delivery",
                  "docs/attribution.md",
                  "tools/prepare_helper.py", "tools/package_site.py", "tools/sync_brand.py", "tools/check_browser.py").decode().strip("\0").split("\0")
    source = {name: git("show", f"{commit}:{name}") for name in tracked}
    static = {file.relative_to(SITE / "dist").as_posix(): file.read_bytes()
              for file in (SITE / "dist").rglob("*") if file.is_file()}
    # Derive the exact asset set from generated pages, not from the wider source archive.
    pages = "\n".join(data.decode("utf8") for name, data in static.items() if name.endswith(".html"))
    assets = {"assets/" + name for name in re.findall(
        r'(?:href|src|srcset|data-light-href)="(?:\.\./\.\./)?assets/([a-z0-9.-]+)"', pages)}
    assets.update(re.findall(r'property="og:image" content="https://limdex\.app/(assets/[a-z0-9-]+\.png)"', pages))
    expected = top | assets | {"assets/OFL.txt"}
    if set(static) != expected:
        raise ValueError(f"Static file set mismatch: missing {sorted(expected - set(static))}; extra {sorted(set(static) - expected)}")
    for asset in assets | {"assets/OFL.txt"}:
        if "site/" + asset not in source or static[asset] != source["site/" + asset]:
            raise ValueError(f"Static asset differs from tracked source: {asset}")
    verify_notices(source, static, site.attribution_text)
    if args.adurite_zip:
        expected = json.loads(source["site/releases.json"])["limdex-market"]["helper_sha256"]
        if sha256(static["downloads/adurite-helper.zip"]).hexdigest() != expected:
            raise ValueError("Unexpected Adurite Helper ZIP")
    package("limdex-site", static, commit)
    package("limdex-site-source", source, commit)


if __name__ == "__main__":
    main()
