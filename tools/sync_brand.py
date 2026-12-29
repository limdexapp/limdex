"""Sync design assets across independent local checkouts. No app imports or network."""
import argparse
import io
from pathlib import Path

HUB = Path(__file__).resolve().parents[1]
ASSETS = HUB / "site" / "assets"
SIZES = (16, 32, 48, 128)
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def rasterize(mark):
    """Run only for artwork updates. Use the development environment's Chromium and Pillow."""
    from PIL import Image
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1024, "height": 1024})
        page.route("**/*", lambda route: route.abort())
        page.set_content('<style>body{margin:0}svg{display:block;width:100%}</style>' + mark)
        image = Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA")
        browser.close()
    # Resampling premultiplied RGB can brighten even opaque edge pixels.
    # For flat artwork, scale only the coverage and preserve the original ink.
    colors = {rgba[:3] for _, rgba in image.getcolors(1024) or [] if rgba[3] == 255}
    alpha = image.getchannel("A")
    frames = {}
    for size in ICO_SIZES:
        if len(colors) == 1:
            frame = Image.new("RGBA", (size, size), next(iter(colors)))
            frame.putalpha(alpha.resize(frame.size, Image.Resampling.LANCZOS))
        else:
            frame = image.resize((size, size), Image.Resampling.LANCZOS)
        frames[size] = frame
    for size in SIZES:
        buf = io.BytesIO()
        frames[size].save(buf, "PNG")
        yield f"icon{size}.png", buf.getvalue()
    buf = io.BytesIO()
    image.save(buf, "ICO", sizes=[f.size for f in frames.values()], append_images=list(frames.values()))
    yield "ecosystem.ico", buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Update the sibling checkouts")
    parser.add_argument("--render", action="store_true", help="Also regenerate PNG and ICO artwork")
    parser.add_argument("--root", type=Path, default=HUB.parent, help="Parent folder of the three product repos")
    args = parser.parse_args()
    if args.render and not args.write:
        parser.error("--render requires --write")
    def sibling(slug, native_name):
        checkout = args.root / slug
        return checkout if checkout.is_dir() else args.root / native_name

    bot = sibling("limdex-trades", "Trade Bot Ecosystem")
    app = sibling("limdex-market", "Rolimons Ecosystem")
    desktops = [r / "webui" / "static" for r in (bot, app)]
    extensions = [sibling("limdex-catalog", "Rolimons Extension")]
    credential_ext = args.root / "credential-sync" / "extension"
    if credential_ext.is_dir():
        extensions.append(credential_ext)
    for folder in desktops + extensions:
        if not folder.is_dir():
            parser.error(f"Missing checkout or folder {folder}")
    palette = (ASSETS / "palette.css").read_text(encoding="utf8")
    mark = (ASSETS / "mark.svg").read_text(encoding="utf8")
    # Extensions use the system preference. Apps and sites have their own toggle.
    dark, light = palette.split('[data-theme="light"]')
    automatic = dark + "@media (prefers-color-scheme: light) {\n:root" + light.rstrip() + "\n}\n"
    files = {}
    for folder in desktops:
        files[folder / "palette.css"] = palette
        files[folder / "ecosystem.svg"] = mark
    for folder in extensions:
        files[folder / "palette.css"] = automatic
    if args.render:
        for name, data in rasterize(mark):
            for folder in (desktops if name.endswith(".ico") else extensions):
                files[folder / name] = data
    mismatches = []
    for path, data in files.items():
        binary = isinstance(data, bytes)
        if args.write:
            if binary:
                path.write_bytes(data)
            else:
                path.write_text(data, encoding="utf8", newline="\n")
        if not path.exists() or (path.read_bytes() if binary else path.read_text(encoding="utf8")) != data:
            mismatches.append(str(path))
    groups = [(desktops, ["ecosystem.ico"])]
    if len(extensions) > 1:
        groups.append((extensions, [f"icon{s}.png" for s in SIZES]))
    for pair, names in groups:
        for name in names:
            if (pair[0] / name).read_bytes() != (pair[1] / name).read_bytes():
                mismatches.append(name)
    if mismatches:
        raise SystemExit("Brand assets differ\n" + "\n".join(mismatches))
    print("Desktop and extension branding matches.")


if __name__ == "__main__":
    main()
