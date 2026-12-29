"""Offline Markdown link, anchor, and drift checker for Limdex documentation."""
import argparse
from pathlib import Path
import re
import sys

HUB = Path(__file__).resolve().parents[1]
SIBLINGS = ("limdex-site", "limdex-trades", "limdex-market", "limdex-catalog", "limdexapp-profile")

FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
HTML_ATTR_RE = re.compile(r"""<(?:img|source)\b[^>]*?\b(?:src|srcset)=["']([^"']+)["']""", re.I)
HTML_ID_RE = re.compile(r"""\bid=["']([^"']+)["']""", re.I)
HEADING_RE = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")

BANNED_PATTERNS = [
    ("dead Credential Sync repo link", re.compile(r"limdex-trades/tree/main/extension"), "all"),
    ("dead relative extension/README.md link", re.compile(r"\(extension/README\.md(?:#[^)]*)?\)"), "all"),
    ("raw site/guides.json link", re.compile(r"\]\([^)]*site/guides\.json[^)]*\)"), "all"),
    ("legacy downloads#trade-bot anchor", re.compile(r"limdex\.app/downloads#trade-bot\b"), "all"),
    ("legacy downloads#rolimons anchor", re.compile(r"limdex\.app/downloads#rolimons\b"), "all"),
    ("stale Credential Sync 1.2.2 reference", re.compile(r"Credential Sync 1\.2\.2\b"), "all"),
    ("UTF-8 mojibake", re.compile(r"(?:â€™|â€“|â€”|â†’|Â·)"), "all"),
    ("hardcoded commit SHA link in README", re.compile(r"github\.com/limdexapp/[^/\s)]+/(?:tree|blob)/[0-9a-f]{40}\b", re.I), "readme"),
    ("attribution/preview clutter in README", re.compile(r"(?:Data from RoUtility|Offline UI preview)"), "readme"),
]
HTML_DOCS_RE = re.compile(r"https://limdex\.app/docs-[a-z0-9-]+\.html\b", re.I)


def strip_code(text: str) -> list[tuple[int, str]]:
    lines = []
    fence = None
    for idx, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if m:
            marker = m.group(1)
            if fence is None:
                fence = marker[0]
            elif line.lstrip().startswith(fence * 3):
                fence = None
            continue
        if fence is None:
            lines.append((idx, line))
    return lines


def slugify(heading: str) -> str:
    clean = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
    clean = re.sub(r"[`*_~]", "", clean)
    clean = clean.strip().lower()
    clean = re.sub(r"[^\w\s-]", "", clean)
    return re.sub(r"\s", "-", clean)


def anchors_for(path: Path, cache: dict[Path, set[str]]) -> set[str]:
    if path in cache:
        return cache[path]
    found: set[str] = set()
    counts: dict[str, int] = {}
    text = path.read_text(encoding="utf8")
    for _, line in strip_code(text):
        for m in HTML_ID_RE.finditer(line):
            found.add(m.group(1).lower())
        hm = HEADING_RE.match(line)
        if hm:
            base = slugify(hm.group(1))
            if base:
                n = counts.get(base, 0)
                counts[base] = n + 1
                found.add(base if n == 0 else f"{base}-{n}")
    cache[path] = found
    return found


def doc_files(repo: Path) -> list[Path]:
    files = []
    for name in ("README.md", "SECURITY.md", "adurite-extension/README.md"):
        p = repo / name
        if p.is_file():
            files.append(p)
    docs_dir = repo / "docs"
    if docs_dir.is_dir():
        files.extend(sorted(docs_dir.rglob("*.md")))
    return sorted(dict.fromkeys(files))


def extract_targets(line: str) -> list[str]:
    scrubbed = INLINE_CODE_RE.sub("", line)
    targets = [m.group(1) for m in MD_LINK_RE.finditer(scrubbed)]
    for m in HTML_ATTR_RE.finditer(scrubbed):
        raw = m.group(1).strip()
        for part in raw.split(","):
            url = part.strip().split()[0]
            if url:
                targets.append(url)
    return targets


def check_repo(repo: Path) -> tuple[int, list[str]]:
    errors = []
    cache: dict[Path, set[str]] = {}
    files = doc_files(repo)
    repo_resolved = repo.resolve()
    for md in files:
        rel = md.relative_to(repo).as_posix()
        is_readme = rel.endswith("README.md")
        is_root_readme = rel == "README.md"
        is_store_privacy = rel == "docs/store-privacy.md"
        text = md.read_text(encoding="utf8")
        for lineno, line in strip_code(text):
            for label, pat, scope in BANNED_PATTERNS:
                if scope == "readme" and not is_root_readme:
                    continue
                if pat.search(line):
                    errors.append(f"{repo.name}/{rel}:{lineno}: {label}")
            # store-privacy.md stays aligned with published store-privacy-reference.md / test_guides.py.
            if not is_store_privacy and HTML_DOCS_RE.search(line):
                errors.append(f"{repo.name}/{rel}:{lineno}: .html limdex.app doc link (use extensionless URL)")
            for target in extract_targets(line):
                if target.startswith(("http://", "https://", "mailto:", "tel:", "data:")):
                    continue
                path_part, sep, anchor = target.partition("#")
                dest = md if not path_part else (md.parent / path_part)
                resolved = dest.resolve()
                if not resolved.is_relative_to(repo_resolved):
                    errors.append(f"{repo.name}/{rel}:{lineno}: path escapes repo: {target}")
                    continue
                if not resolved.exists():
                    errors.append(f"{repo.name}/{rel}:{lineno}: missing path: {target}")
                    continue
                if sep and anchor and resolved.suffix.lower() == ".md":
                    if anchor.lower() not in anchors_for(resolved, cache):
                        errors.append(f"{repo.name}/{rel}:{lineno}: missing anchor #{anchor} in {resolved.relative_to(repo).as_posix()}")
        if is_readme and is_root_readme:
            pass
    return len(files), errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HUB, help="Single repo root to check")
    parser.add_argument("--all-siblings", action="store_true", help="Check all Limdex sibling repos and profile")
    args = parser.parse_args(argv)

    repos = [HUB.parent / name for name in SIBLINGS] if args.all_siblings else [args.root]
    total_files = 0
    all_errors = []
    for repo in repos:
        if not repo.is_dir():
            all_errors.append(f"Missing repo directory: {repo}")
            continue
        count, errs = check_repo(repo)
        total_files += count
        print(f"Checked {repo.name}: {count} files, {len(errs)} errors")
        all_errors.extend(errs)
    for err in all_errors:
        print(f"ERROR: {err}", file=sys.stderr)
    print(f"Total: {total_files} files, {len(all_errors)} errors.")
    return 1 if all_errors else 0


if __name__ == "__main__":
    sys.exit(main())
