"""Build a per-user WiX MSI installer from a verified Limdex desktop release ZIP."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
WXS = HERE / "setup.wxs"
DEFAULT_WIX_DLL = Path(os.environ.get("LOCALAPPDATA", "")) / "Limdex" / "Tools" / "wix-5.0.2" / "wix.dll"

TARGETS = {
    "market-x64": ("Limdex Market", "Market-x64", "Rolimons Ecosystem", "RolimonsApp.exe", "x64", "A19BADEB-9853-4365-9E65-9CB7BCE04168"),
    "market-x86": ("Limdex Market", "Market-x86", "Rolimons Ecosystem", "RolimonsApp.exe", "x86", "24AE95FE-B234-4672-8AB1-72EE28F47B6F"),
    "trades-x64": ("Limdex Trades", "Trades-x64", "Trade Bot Ecosystem", "UnifiedApp.exe", "x64", "108D0CC0-94A9-4A4E-850A-684075C16522"),
    "trades-x86": ("Limdex Trades", "Trades-x86", "Trade Bot Ecosystem", "UnifiedApp.exe", "x86", "3E3CB4AA-EF87-46BD-A318-C726A6B03F48"),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def wix_command(wix_dll: Path | None) -> list[str]:
    if wix_dll is not None:
        if not wix_dll.is_file():
            raise FileNotFoundError(f"WiX DLL not found: {wix_dll}")
        return ["dotnet", str(wix_dll)]
    on_path = shutil.which("wix")
    if on_path:
        return [on_path]
    if DEFAULT_WIX_DLL.is_file():
        return ["dotnet", str(DEFAULT_WIX_DLL)]
    raise FileNotFoundError(f"WiX not found on PATH or at {DEFAULT_WIX_DLL}")


def build_msi(key: str, archive_zip: Path, icon_path: Path, out_dir: Path, wix_dll: Path | None = None) -> Path:
    if key not in TARGETS:
        raise ValueError(f"Unknown target {key!r}; expected one of {sorted(TARGETS)}")
    product_name, product_key, app_folder, exe_name, arch, upgrade_code = TARGETS[key]
    archive_zip = archive_zip.resolve()
    icon_path = icon_path.resolve()
    out_dir = out_dir.resolve()
    if not archive_zip.is_file():
        raise FileNotFoundError(f"Archive not found: {archive_zip}")
    if not icon_path.is_file():
        raise FileNotFoundError(f"Icon not found: {icon_path}")

    checksum_file = archive_zip.with_name(archive_zip.name + ".sha256")
    if checksum_file.is_file():
        expected_sha = checksum_file.read_text(encoding="ascii").strip().split()[0]
        actual_sha = sha256_file(archive_zip)
        if actual_sha != expected_sha:
            raise ValueError(f"Archive SHA-256 mismatch for {archive_zip.name}")

    with zipfile.ZipFile(archive_zip) as z:
        meta = json.loads(z.read("BUILD.json").decode("utf-8"))
        version = meta["version"]
        commit = meta["commit"]
        if meta.get("platform") != f"Windows {arch}" or meta.get("executable") != exe_name:
            raise ValueError(f"Archive metadata mismatch: {meta}")

    out_dir.mkdir(parents=True, exist_ok=True)
    msi_path = out_dir / f"limdex-{key}-setup.msi"
    main_component_guid = str(uuid.uuid5(uuid.UUID(upgrade_code), "main-executable")).upper()
    wix_cmd = wix_command(wix_dll)

    with TemporaryDirectory(prefix="lx-msi-") as tmp:
        stage = Path(tmp) / "stage"
        stage.mkdir()
        with zipfile.ZipFile(archive_zip) as z:
            z.extractall(stage)
        if not (stage / exe_name).is_file():
            raise FileNotFoundError(f"Missing {exe_name} inside {archive_zip.name}")

        cmd = [
            *wix_cmd,
            "build",
            "-arch", arch,
            "-o", str(msi_path),
            "-d", f"ProductName={product_name}",
            "-d", f"ProductKey={product_key}",
            "-d", f"ProductVersion={version}.0",
            "-d", f"UpgradeCode={upgrade_code}",
            "-d", f"MainComponentGuid={main_component_guid}",
            "-d", f"AppFolder={app_folder}",
            "-d", f"ExeName={exe_name}",
            "-d", f"Arch={arch}",
            "-d", f"StageDir={stage}",
            "-d", f"IconPath={icon_path}",
            str(WXS),
        ]
        subprocess.run(cmd, cwd=tmp, check=True)

    digest = sha256_file(msi_path)
    msi_path.with_name(msi_path.name + ".sha256").write_text(f"{digest}  {msi_path.name}\n", encoding="ascii")
    print(f"Created {msi_path} ({msi_path.stat().st_size:,} bytes) version={version} commit={commit[:12]}")
    print(f"SHA-256 {digest}")
    return msi_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=sorted(TARGETS))
    parser.add_argument("archive_zip", type=Path)
    parser.add_argument("icon_path", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--wix-dll", type=Path, default=None)
    args = parser.parse_args()
    build_msi(args.key, args.archive_zip, args.icon_path, args.out_dir, args.wix_dll)


if __name__ == "__main__":
    main()
