"""Refresh only the setup notes in the reviewed Adurite Helper release."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE_SHA256 = "48c1b32c755736b546f0b6f5851ef3017d73684707057f990f8eb67b6335be06"

SETUP = """## Set up in Chrome

Adurite is for adults only. Check the ZIP against the published SHA-256 before extracting it.

1. Extract the ZIP to a folder you can keep. Chrome needs this folder while the extension is installed.
2. Open chrome://extensions, turn on **Developer mode** and choose **Load unpacked**.
3. Choose the folder containing manifest.json.
4. In Market, open **Settings → Extensions**. Allow about a minute for **Adurite Helper** to show **Connected**.
5. Open **View on Adurite** from a new alert in that Chrome profile. Existing alerts keep their original links.

"""


def prepare(data):
    if sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected the original reviewed Adurite Helper ZIP")
    with ZipFile(BytesIO(data)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    notes = files["README.md"].decode()
    notes = notes[:notes.index("## ")] + SETUP + notes[notes.index("## Check a match"):]
    files["README.md"] = notes.replace(" and older userscript parameters", "").encode()
    meta = json.loads(files["BUILD.json"])
    meta["files"]["README.md"] = sha256(files["README.md"]).hexdigest()
    meta["source_sha256"] = SOURCE_SHA256
    meta["changes"] = ["README.md"]
    files["BUILD.json"] = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode()
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, content in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED)
    return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    data = prepare(args.original.read_bytes())
    record = Path(__file__).resolve().parents[1] / "site" / "releases.json"
    if sha256(data).hexdigest() != json.loads(record.read_text())["limdex-market"]["helper_sha256"]:
        raise SystemExit("Prepared ZIP does not match the release digest")
    if args.destination.resolve() == args.original.resolve():
        raise SystemExit("Choose a different output folder")
    args.destination.parent.mkdir(exist_ok=True, parents=True)
    args.destination.write_bytes(data)
