"""Exercise private staging with synthetic, non-executable packages only."""
from io import BytesIO
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import prepare


TERMS = b"Sample Windows conditions.\n"
AGREEMENT = "First obligation.\n\nSecond obligation."


def encode(value):
    return json.dumps(value).encode()


def sums(files):
    return "".join(f"{prepare.sha(data)}  {name}\n" for name, data in files.items()).encode()


def archive(files, prefix=""):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(prefix + name, data)
        z.writestr(prefix + "SHA256SUMS.txt", sums(files))
    return buf.getvalue()


def sample(terms=TERMS, agreement=AGREEMENT, platform=None):
    releases, files = {}, {}
    for arch in ("x64", "x86"):
        prefix = f"agreements/{arch}/final/"
        kit, records = {}, {}
        text = f"## Agreement\n\n{agreement}\n\n"
        for product, base in prepare.APPS.items():
            label = "Limdex " + product
            exe = product + ".exe"
            name = f"{base}-windows-{arch}.zip"
            commit = prepare.sha(label.encode())[:40]
            release = releases.setdefault("limdex-" + product.lower(),
                                          dict(commit=commit, version="1.2.3", executable=exe))
            release["filename" if arch == "x64" else "filename_x86"] = name
            meta = dict(product=label, commit=commit, version="1.2.3", executable=exe,
                        tree="a" * 40, platform=platform or "Windows " + arch)
            docs = {"LICENSE.txt": b"license", "ATTRIBUTION.txt": label.encode(),
                    "THIRD_PARTY_NOTICES.txt": b"notices\n" + terms}
            contents = {"BUILD.json": encode(meta), exe: b"placeholder", **docs}
            contents["LICENSE"] = contents.pop("LICENSE.txt")
            package = files["release-windows/" + name] = archive(contents)
            digest = prepare.sha(package)
            first = "\n".join((f"{label} for Windows {arch}", name, digest,
                               prepare.sha(docs["THIRD_PARTY_NOTICES.txt"]), commit))
            path = f"notices/Limdex-{product}-Windows-notices.zip"
            packet = kit[path] = archive({**docs, "WINDOWS-CONDITIONS.txt": terms,
                                          "READ-FIRST.txt": first.encode()})
            records[product] = dict(
                product=label, source_commit=commit, tree=meta["tree"], package=name,
                package_sha256=digest, files=len(contents) + 1, packet=path,
                packet_sha256=prepare.sha(packet), windows_conditions_sha256=prepare.sha(terms),
                documents={key: prepare.sha(data) for key, data in docs.items()})
            text += (f"## {label}\n\nI agree to the Windows component conditions for {label} and "
                     "the obligations that apply if I redistribute the covered Microsoft code.\n\n"
                     f"- File `{name}`\n- SHA-256 `{digest}`\n- Commit `{commit}`\n"
                     f"- [Complete notices]({path}) with SHA-256 `{prepare.sha(packet)}`\n\n")
        text += f"## Full Windows conditions\n\n```text\n{terms.decode()}```\n"
        kit["AGREEMENT.md"] = text.encode()
        packed = files[prefix + "Windows-agreements.zip"] = archive(kit, "Windows-agreements/")
        files[prefix + "verification.json"] = encode(dict(
            tests=dict(errors=[]), published=False, kit_sha256=prepare.sha(packed),
            package_records=records))
        kit["SHA256SUMS.txt"] = sums(kit)
        files.update({prefix + "Windows-agreements/" + k: v for k, v in kit.items()})
    return releases, files


class TestStaging(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.review, self.out = base / "review", base / "staged"
        root = base / "repo"
        (root / "site").mkdir(parents=True)
        self.enterContext(patch.multiple(prepare, ROOT=root,
                                         CONDITIONS_SHA=prepare.sha(TERMS),
                                         AGREEMENT_SHA=prepare.sha(AGREEMENT.encode())))

    def write(self, releases, files):
        (prepare.ROOT / "site/releases.json").write_bytes(encode(releases))
        for name, data in files.items():
            path = self.review / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (self.review / "SHA256SUMS.txt").write_bytes(sums(files))

    def rejected(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            prepare.prepare(self.review, self.out)
        self.assertFalse(self.out.exists())
        self.assertEqual(list(self.out.parent.glob("limdex-stage-*")), [])

    def test_private_objects_and_no_overwrite(self):
        self.write(*sample())
        manifest = prepare.prepare(self.review, self.out)
        self.assertEqual(manifest, json.loads((self.out / "manifest.json").read_bytes()))
        self.assertEqual(manifest["schema"], 1)
        self.assertEqual(set(manifest["builds"]),
                         {"market-x64", "market-x86", "trades-x64", "trades-x86"})
        objects = self.out / "objects"
        self.assertEqual(len(list(objects.iterdir())), 8)
        for build in manifest["builds"].values():
            for key, size in (("sha256", "size"), ("noticesSha256", "noticesSize")):
                data = (objects / (build[key] + ".zip")).read_bytes()
                self.assertEqual(prepare.sha(data), build[key])
                self.assertEqual(len(data), build[size])
        with self.assertRaisesRegex(ValueError, "new output"):
            prepare.prepare(self.review, self.out)

    def test_migrated_repository_keeps_the_verified_binary_revision(self):
        releases, files = sample()
        ref = releases["limdex-trades"]
        ref["windows_commit"] = ref["commit"]
        ref["commit"] = "b" * 40
        self.write(releases, files)
        result = prepare.prepare(self.review, self.out)
        for arch in ("x64", "x86"):
            self.assertEqual(result["builds"]["trades-" + arch]["commit"], ref["windows_commit"])

    def test_wrong_binary_revision_fails_even_if_public_source_matches(self):
        releases, files = sample()
        releases["limdex-trades"]["windows_commit"] = "e" * 40
        self.write(releases, files)
        self.rejected("release metadata")

    def test_changed_files_roll_back_after_first_three_builds(self):
        self.write(*sample())
        (self.review / "release-windows/trade-bot-ecosystem-windows-x86.zip").write_bytes(b"bad")
        self.rejected("differs from the release review")

    def test_requires_successful_review_and_checksum(self):
        releases, files = sample()
        name = "agreements/x86/final/verification.json"
        report = json.loads(files[name])
        for change in (dict(published=True), dict(tests=dict(errors=["failed"]))):
            with self.subTest(change=change):
                self.write(releases, {**files, name: encode({**report, **change})})
                self.rejected("Unverified agreement kit")
        self.write(releases, files)
        del files[name]
        (self.review / "SHA256SUMS.txt").write_bytes(sums(files))
        self.rejected("differs from the release review")

    def test_rehashing_cannot_change_terms_or_platform(self):
        for change, reason in ((dict(terms=b"other\n"), "Windows conditions"),
                               (dict(agreement="other"), "Agreement is missing"),
                               (dict(platform="Windows x64"), "Wrong Windows build")):
            with self.subTest(change=change):
                self.write(*sample(**change))
                self.rejected(reason)

    def test_release_metadata_must_match(self):
        for key in ("commit", "filename_x86", "executable", "version"):
            with self.subTest(key=key):
                releases, files = sample()
                releases["limdex-trades"][key] = {"commit": "a" * 40, "version": "2.0.0"}.get(key, "x")
                self.write(releases, files)
                self.rejected("release metadata|Wrong Windows build")

    def test_replaced_packet_and_inconsistent_kit(self):
        releases, files = sample()
        prefix = "agreements/x64/final/Windows-agreements/"
        packet = "notices/Limdex-Trades-Windows-notices.zip"
        files[prefix + packet] = files[prefix + packet.replace("Trades", "Market")]
        self.write(releases, files)
        self.rejected("Wrong packet")
        original = files[prefix + "SHA256SUMS.txt"]
        files[prefix + "SHA256SUMS.txt"] = original + sums({"unreviewed": b"extra"})
        self.write(releases, files)
        self.rejected("kit differs")

    def test_no_staging_in_review_or_repository(self):
        self.write(*sample())
        nested = self.out.parent / "elsewhere"
        (nested / ".git").mkdir(parents=True)
        (nested / ".git/HEAD").write_bytes(b"ref: refs/heads/main")
        for folder in (self.review, prepare.ROOT, nested):
            with self.subTest(folder=folder), self.assertRaisesRegex(ValueError, "outside"):
                prepare.prepare(self.review, folder / "staged")

    def test_reject_linked_parent_directories(self):
        self.write(*sample())
        # Creating real Windows symlinks can require administrator privileges.
        lstat = Path.lstat
        for mode, flags in ((stat.S_IFLNK, 0), (stat.S_IFDIR, stat.FILE_ATTRIBUTE_REPARSE_POINT)):
            def info(path):
                if path == self.review / "agreements":
                    return SimpleNamespace(st_mode=mode, st_file_attributes=flags)
                return lstat(path)
            with self.subTest(mode=mode), patch.object(Path, "lstat", info):
                self.rejected("Linked inputs")

    def test_duplicate_fields_and_unsafe_zip_names(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prepare.load(b'{"x": 1, "x": 2}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prepare.checksums(sums({"x": b"text"}) * 2)
        for name in ("../outside", "/absolute", "nested./file", "file:stream", "ONE"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "archive member"):
                prepare.inventory(archive({"one": b"plain", name: b"text"}), 4096)
