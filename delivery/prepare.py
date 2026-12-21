"""Stage four approved Windows downloads outside the checkout. Never uploads files.

Pass an independently trusted review directory and a new private output path.
The review checksum list detects changes to the reviewed files. It cannot
authenticate the publisher. No private scripts in the review are executed.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
# Reviewed Windows conditions and the two recipient obligations, version 1.
# Any wording change needs a new review, even with a fresh package checksum.
CONDITIONS_SHA = "c10e7bdc0c0b3cec84e8527a4ca5871063d02f423619b71336a0b9140bc47b89"
AGREEMENT_SHA = "26c510bb33764c0ea3cae37c7b4df3c52bc826baee2df9cf99ceb42ac553f7a0"
APPS = {"Market": "rolimons-app", "Trades": "trade-bot-ecosystem"}
DOCS = ("LICENSE.txt", "ATTRIBUTION.txt", "THIRD_PARTY_NOTICES.txt")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def unique(items):
    fields = {}
    for key, value in items:
        require(key not in fields, "Duplicate field or checksum")
        fields[key] = value
    return fields


def load(data):
    return json.loads(data, object_pairs_hook=unique)


def checksums(data):
    pairs = []
    for row in data.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", row)
        require(match, "Malformed checksum list")
        pairs.append((match[2], match[1]))
    return unique(pairs)


def plain(path):
    """Reject links and junctions including in parent directories."""
    path = path.absolute()
    for part in reversed((path, *path.parents)):
        info = part.lstat()
        require(not stat.S_ISLNK(info.st_mode) and
                not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "Linked inputs and outputs are not supported")
    return path.resolve(strict=True)


def read(path, limit=4 << 20):
    file = plain(path)
    require(file.is_file() and file.stat().st_size <= limit, "Unexpected input type or size")
    return file.read_bytes()


def inventory(blob, limit, prefix=""):
    """Validate every ZIP member in memory. Never extract or run an input."""
    with ZipFile(BytesIO(blob)) as archive:
        entries = archive.infolist()
        require(1 < len(entries) < 5000 and sum(i.file_size for i in entries) <= limit,
                "Unexpected archive size")
        names = set()
        for item in entries:
            key = item.filename.casefold()
            require(key not in names and key == item.orig_filename.casefold()
                    and not any(c in key for c in ":\\")
                    and all(part and not part.endswith((" ", ".")) for part in key.split("/"))
                    and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG),
                    "Unexpected archive member")
            names.add(key)
        expected = checksums(archive.read(prefix + "SHA256SUMS.txt"))
        require(set(archive.namelist()) == {prefix + name for name in (*expected, "SHA256SUMS.txt")}
                and "SHA256SUMS.txt" not in expected, "Incomplete member list")
        for name, digest in expected.items():
            require(sha(archive.read(prefix + name)) == digest, "Invalid archive checksum")
    return expected


def build(product, arch, release, record, agreement_md, package, packet):
    filename = f"{APPS[product]}-windows-{arch}.zip"
    label = "Limdex " + product
    # A repository migration can change the public revision after the ZIP is built.
    commit = release.get("windows_commit", release["commit"])
    version = release["version"]
    packet_name = f"notices/Limdex-{product}-Windows-notices.zip"
    require(re.fullmatch(r"[0-9a-f]{40}", commit) and re.fullmatch(r"\d+\.\d+\.\d+", version)
            and release["filename" if arch == "x64" else "filename_x86"] == filename
            and record["source_commit"] == commit and record["product"] == label
            and record["package"] == filename and record["package_sha256"] == sha(package)
            and record["packet"] == packet_name and record["packet_sha256"] == sha(packet),
            "Package, notices or release metadata do not match")

    package_files = inventory(package, 350 << 20)
    packet_files = inventory(packet, 4 << 20)
    require(set(packet_files) == {*DOCS, "WINDOWS-CONDITIONS.txt", "READ-FIRST.txt"},
            "Unexpected notice packet contents")
    with ZipFile(BytesIO(package)) as app, ZipFile(BytesIO(packet)) as notices:
        meta = load(app.read("BUILD.json"))
        require(meta["product"] == label and meta["commit"] == commit and meta["version"] == version
                and meta["tree"] == record["tree"] and meta["platform"] == "Windows " + arch
                and meta["executable"] == release["executable"] in package_files
                and len(package_files) + 1 == record["files"], "Wrong Windows build")
        for doc in DOCS:
            name = "LICENSE" if doc == "LICENSE.txt" else doc
            require(package_files[name] == packet_files[doc] == record["documents"][doc],
                    "Notices differ from packaged documents")
        conditions = notices.read("WINDOWS-CONDITIONS.txt")
        require(sha(conditions) == record["windows_conditions_sha256"] == CONDITIONS_SHA
                and conditions in app.read("THIRD_PARTY_NOTICES.txt").replace(b"\r\n", b"\n"),
                "Windows conditions differ from the reviewed package")
        first = notices.read("READ-FIRST.txt").decode("utf-8").splitlines()
        require(all(value in first for value in (label + " for Windows " + arch, filename,
                record["package_sha256"], packet_files["THIRD_PARTY_NOTICES.txt"], commit)),
                "Incorrect build in notice packet")

    agreement = "\n\n".join(agreement_md.partition("## Agreement\n\n")[2].split("\n\n")[:2])
    statement = (f"I agree to the Windows component conditions for {label} and the obligations "
                 "that apply if I redistribute the covered Microsoft code.")
    section = (f"## {label}\n\n{statement}\n\n- File `{filename}`\n"
               f"- SHA-256 `{record['package_sha256']}`\n- Commit `{commit}`\n"
               f"- [Complete notices]({packet_name}) with SHA-256 `{record['packet_sha256']}`\n")
    require(sha(agreement.encode()) == AGREEMENT_SHA and agreement_md.count(section) == 1
            and agreement_md.endswith("## Full Windows conditions\n\n" + "```" + "text\n"
                                      + conditions.decode("utf-8") + "```" + "\n"),
            "Agreement is missing or has changed")
    return dict(product=label, arch=arch, version=version, commit=commit, filename=filename,
                sha256=record["package_sha256"], size=len(package), noticesSize=len(packet),
                noticesSha256=record["packet_sha256"], conditionsSha256=CONDITIONS_SHA,
                conditions=conditions.decode("utf-8"), agreement=agreement, statement=statement)


def prepare(review, out):
    review = plain(review)
    require(out.name not in ("", ".", "..") and not os.path.lexists(out),
            "Choose a new output directory")
    parent = plain(out.parent)
    require(not parent.is_relative_to(ROOT) and not parent.is_relative_to(review)
            and not any((p / ".git").is_file() or (p / ".git/HEAD").is_file()
                        for p in (parent, *parent.parents)),
            "Keep staging outside the review and all repositories")
    releases = load(read(ROOT / "site/releases.json"))
    sums = checksums(read(review / "SHA256SUMS.txt"))

    def verified(name, limit=4 << 20):
        data = read(review / name, limit)
        require(sha(data) == sums.get(name), "File differs from the release review")
        return data

    builds = {}
    with TemporaryDirectory(prefix="limdex-stage-", dir=parent) as temp:
        stage = Path(temp)
        objects = stage / "objects"
        objects.mkdir(mode=0o700)
        for arch in ("x64", "x86"):
            prefix = f"agreements/{arch}/final/"
            report = load(verified(prefix + "verification.json"))
            require(report["tests"]["errors"] == [] and report["published"] is False
                    and set(report["package_records"]) == set(APPS), "Unverified agreement kit")
            kit = verified(prefix + "Windows-agreements.zip")
            require(sha(kit) == report["kit_sha256"], "Unrecognized agreement kit")
            prefix += "Windows-agreements/"
            kit_sums = checksums(verified(prefix + "SHA256SUMS.txt"))
            require(inventory(kit, 8 << 20, "Windows-agreements/") == kit_sums,
                    "Agreement kit differs from the reviewed files")
            text = verified(prefix + "AGREEMENT.md")
            require(sha(text) == kit_sums["AGREEMENT.md"], "Wrong agreement")
            for product, base in APPS.items():
                package = verified(f"release-windows/{base}-windows-{arch}.zip", 100 << 20)
                name = f"notices/Limdex-{product}-Windows-notices.zip"
                packet = verified(prefix + name)
                require(sha(packet) == kit_sums[name], "Wrong packet")
                slug = product.lower()
                item = build(product, arch, releases["limdex-" + slug],
                             report["package_records"][product], text.decode("utf-8"), package, packet)
                builds[slug + "-" + arch] = item
                for key, data in (("sha256", package), ("noticesSha256", packet)):
                    with (objects / (item[key] + ".zip")).open("xb") as stream:
                        stream.write(data)
        manifest = {"schema": 1, "builds": builds}
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                             encoding="utf-8", newline="\n")
        stage.rename(parent / out.name)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        prepare(args.review, args.out)
    except (OSError, KeyError, ValueError, TypeError, BadZipFile) as error:
        raise SystemExit(f"Staging failed: {error}") from None
    print("Staged four Windows builds and four notice packets. No files uploaded.")
