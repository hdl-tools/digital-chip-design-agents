#!/usr/bin/env python3
"""Keep every version number in the repository on the release version.

Claude Code decides whether an installed plugin has an update by comparing the
``version`` in its ``plugin.json``. Those files must therefore carry the release
version in the repository itself, not only in the npm package and the release
archive that ``release.yml`` builds.

The release version lives in ``package.json``. This script writes it, unchanged,
into ``.claude-plugin/marketplace.json`` (``metadata.version``) and every
``plugins/*/.claude-plugin/plugin.json``, editing only the version value so the
files keep their hand formatting.

Usage:
    python3 tools/set_version.py 1.11.0     # release PR: set every manifest
    python3 tools/set_version.py --check    # CI: exit 1 if any manifest differs

Exit codes: 0 consistent / written, 1 mismatch (--check), 2 usage error.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE = REPO_ROOT / "package.json"
MARKETPLACE = REPO_ROOT / ".claude-plugin" / "marketplace.json"
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
VERSION_KEY = re.compile(r'("version"\s*:\s*")([^"]*)(")')


def manifests() -> list[Path]:
    return [PACKAGE, MARKETPLACE, *sorted(REPO_ROOT.glob("plugins/*/.claude-plugin/plugin.json"))]


def read_version(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    if path == MARKETPLACE:
        return data["metadata"]["version"]
    return data["version"]


def write_version(path: Path, version: str) -> bool:
    text = path.read_text(encoding="utf-8")
    matches = VERSION_KEY.findall(text)
    if len(matches) != 1:
        raise SystemExit(f"{path.relative_to(REPO_ROOT)}: expected one \"version\" key, found {len(matches)}")
    new = VERSION_KEY.sub(lambda m: m.group(1) + version + m.group(3), text)
    if new == text:
        return False
    path.write_text(new, encoding="utf-8")
    if read_version(path) != version:  # the one key must be the one read back
        raise SystemExit(f"{path.relative_to(REPO_ROOT)}: version key is not where it is read from")
    return True


def check() -> int:
    expected = read_version(PACKAGE)
    wrong = [
        f"  {p.relative_to(REPO_ROOT)}: {read_version(p)}"
        for p in manifests()[1:]
        if read_version(p) != expected
    ]
    if wrong:
        print(f"Versions differ from package.json ({expected}):\n" + "\n".join(wrong))
        print(f"Fix: python3 tools/set_version.py {expected}")
        return 1
    print(f"All {len(manifests())} manifests at version {expected}")
    return 0


def main(argv: list[str]) -> int:
    if argv == ["--check"]:
        return check()
    if len(argv) != 1 or not SEMVER.match(argv[0]):
        print(__doc__.split("Usage:", 1)[1].split("Exit codes", 1)[0].rstrip(), file=sys.stderr)
        return 2
    version = argv[0]
    changed = [p for p in manifests() if write_version(p, version)]
    print(f"Set version {version} in {len(changed)} of {len(manifests())} manifests")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
