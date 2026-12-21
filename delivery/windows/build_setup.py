"""Compile each setup from the verified private archive during assembly."""
import hashlib
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def build_setup(key, item, objects):
    product, arch = key.split("-")
    if product not in ("market", "trades") or arch not in ("x64", "x86") or item["arch"] != arch:
        raise ValueError("Unexpected setup target")
    archive = objects / (item["sha256"] + ".zip")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != item["sha256"]:
        raise ValueError("Setup input changed")
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
    filename = f"limdex-{key}-setup.exe"
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "Package.cs").write_text(
            'internal static class Package { internal const string Digest = "' + digest + '"; }\n',
            encoding="ascii")
        args = [compiler, "/nologo", "/target:winexe", "/platform:anycpu", "/optimize+",
                "/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
                "/resource:" + str(archive.resolve()) + ",app.zip", "/out:" + filename,
                "/define:" + product.upper() + (";WIN64" if arch == "x64" else ""),
                HERE / "Setup.cs", "Package.cs"]
        subprocess.run(args, cwd=work, check=True)
        data = (work / filename).read_bytes()
    checksum = hashlib.sha256(data).hexdigest()
    with (objects / (checksum + ".exe")).open("xb") as output:
        output.write(data)
    return {"filename": filename, "size": len(data), "sha256": checksum, "archive": digest}
