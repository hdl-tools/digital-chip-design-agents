#!/usr/bin/env python3
"""Single source of truth for memory-root resolution (digital flavor).

Resolution order (highest priority first):
  1. an explicit path argument (e.g. the caller's ``--memory-root``)
  2. the ``$CHIP_DESIGN_MEMORY_ROOT`` environment variable
  3. the central default ``<xdg_data>/chip-design-agents/<FLAVOR>/memory``
  4. the in-repo ``memory/`` seed as a last resort (only if the central
     location cannot be created; never for a configured root)

The in-repo ``memory/`` tree is the version-controlled SEED. On first
resolution the central root is created and each ``<domain>/knowledge.md`` is
copied in if absent (never overwriting accumulated data). Runtime artifacts
(``experiences.jsonl`` / ``run_state.md``) are never seeded or overwritten.

Strict mode (``CHIP_DESIGN_MEMORY_STRICT=1``) requires an existing absolute
``CHIP_DESIGN_MEMORY_ROOT`` and the matching absolute ``CHIP_DESIGN_SOURCE_ROOT``.
It rejects conflicting explicit paths and linked state, and never seeds, migrates
or falls back. It is a preflight, not an OS sandbox.

Both ``distill.py`` and ``tools/qor_trends.py`` import this module so writers
(orchestrators) and readers (analysis tools) resolve the same root.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

FLAVOR = "digital"  # "analog" in the analog repo

# plugins/infrastructure/skills/memory-keeper/memory_root.py -> repo root is parents[4]
REPO_ROOT = Path(__file__).resolve().parents[4]
SEED_ROOT = REPO_ROOT / "memory"


def _xdg_data_home() -> Path:
    """Base data dir, honoring XDG_DATA_HOME and platform conventions."""
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
        return Path(base)
    # macOS uses the same XDG rule for cross-platform parity; honor XDG_DATA_HOME if set.
    xdg = os.environ.get("XDG_DATA_HOME")
    return Path(xdg) if xdg else Path.home() / ".local" / "share"


def central_root() -> Path:
    """The central, machine-level memory root for this flavor."""
    return _xdg_data_home() / "chip-design-agents" / FLAVOR / "memory"


def seed_if_absent(seed_root: Path, dest_root: Path) -> list[str]:
    """Copy each ``<domain>/knowledge.md`` seed into ``dest_root`` only when absent.

    Never touches ``experiences.jsonl`` / ``run_state.md`` and never overwrites an
    existing ``knowledge.md``. Returns the list of domains seeded.
    """
    seeded: list[str] = []
    if not seed_root.is_dir() or seed_root.resolve() == dest_root.resolve():
        return seeded
    for know in sorted(seed_root.glob("*/knowledge.md")):
        target = dest_root / know.parent.name / "knowledge.md"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(know, target)
            seeded.append(know.parent.name)
    return seeded


def migrate_repo_local(seed_root: Path, dest_root: Path) -> list[str]:
    """One-time move of repo-local runtime data into the central root.

    Moves ``<domain>/experiences.jsonl`` and ``run_state.md`` from the in-repo
    seed tree to ``dest_root`` only when the destination does not already exist.
    Never merges. Returns a list of ``"<domain>/<file>"`` entries moved.
    """
    moved: list[str] = []
    if not seed_root.is_dir() or seed_root.resolve() == dest_root.resolve():
        return moved
    for name in ("experiences.jsonl", "run_state.md"):
        for src in sorted(seed_root.glob(f"*/{name}")):
            target = dest_root / src.parent.name / name
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(target))
                moved.append(f"{src.parent.name}/{name}")
    return moved


def strict_mode(*, required: bool = False) -> bool:
    value = os.environ.get("CHIP_DESIGN_MEMORY_STRICT", "0")
    if value not in ("0", "1"):
        raise ValueError("CHIP_DESIGN_MEMORY_STRICT must be 0 or 1")
    if (required or "CHIP_DESIGN_SOURCE_ROOT" in os.environ) and value != "1":
        raise ValueError("Strict binding requires CHIP_DESIGN_MEMORY_STRICT=1")
    return value == "1"


def _check_entry(path: Path, *, directory: bool = False) -> None:
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"Linked memory path: {path}")
    if stat.S_ISDIR(info.st_mode):
        return
    if directory or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"Unexpected memory path: {path}")


def _require_source_root() -> None:
    raw = os.environ.get("CHIP_DESIGN_SOURCE_ROOT")
    if not raw:
        raise ValueError("Strict mode requires CHIP_DESIGN_SOURCE_ROOT")
    root = Path(raw)
    if not root.is_absolute() or ".." in root.parts or root != REPO_ROOT:
        raise ValueError("CHIP_DESIGN_SOURCE_ROOT differs from the original resolver source")


def _strict_root(explicit: str | None, env: str | None, *, create: bool) -> Path:
    _require_source_root()
    if not env:
        raise ValueError("Strict mode requires CHIP_DESIGN_MEMORY_ROOT")
    root = Path(env)
    if not root.is_absolute() or ".." in root.parts or root == root.parent:
        raise ValueError("Strict memory root must be an absolute directory path")
    if explicit is not None and Path(explicit) != root:
        raise ValueError("Explicit memory root differs from strict scope")
    # Check ancestors top-down before accessing any descendant of a link.
    for path in (*reversed(root.parents), root):
        _check_entry(path, directory=True)
    if root.resolve(strict=True) != root:
        raise ValueError("Strict memory root must be canonical")
    if root.is_relative_to(REPO_ROOT) or REPO_ROOT.is_relative_to(root):
        raise ValueError("Strict memory root must not overlap the source tree")

    def fail(error: OSError) -> None:
        raise error

    for directory, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        parent = Path(directory)
        for name in dirs:
            _check_entry(parent / name, directory=True)
        for name in names:
            _check_entry(parent / name)
    if create:
        with tempfile.NamedTemporaryFile(dir=root, prefix=".dcda-probe-") as probe:
            probe.write(b"1")
            probe.flush()
            os.fsync(probe.fileno())
    return root


def resolve_memory_root(explicit: str | None = None, *, create: bool = True,
                        seed: bool = True, require_strict: bool = False) -> Path:
    """Resolve the active memory root following the documented order."""
    env = os.environ.get("CHIP_DESIGN_MEMORY_ROOT")
    if strict_mode(required=require_strict):
        if require_strict and explicit is None:
            raise ValueError("Strict-required invocation needs an explicit memory root")
        return _strict_root(explicit, env, create=create)
    if explicit:
        # Preserve the non-creating explicit contract, but return an absolute path.
        return Path(explicit).expanduser().resolve()
    root = (Path(env).expanduser() if env else central_root()).resolve()
    if create:
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError:
            if env:
                raise  # A configured scope must never fall back to the source tree.
            return SEED_ROOT
        if seed:
            seed_if_absent(SEED_ROOT, root)
    return root


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Resolve (and optionally seed) the chip-design memory root.")
    ap.add_argument("--memory-root", default=None,
                    help="Explicit memory root (highest precedence).")
    ap.add_argument("--require-strict", action="store_true",
                    help="Require strict binding independently of the environment.")
    ap.add_argument("--no-seed", action="store_true",
                    help="Do not copy seed knowledge.md files into the resolved root.")
    action = ap.add_mutually_exclusive_group()
    action.add_argument("--init", action="store_true",
                        help="Seed knowledge.md and migrate any repo-local runtime data, then report.")
    action.add_argument("--context", action="store_true",
                        help="Print strict source, memory and Python context as JSON.")
    args = ap.parse_args(argv)

    try:
        strict = strict_mode(required=args.require_strict)
        if args.context and not strict:
            raise ValueError("--context requires CHIP_DESIGN_MEMORY_STRICT=1")
        if args.init and strict:
            raise ValueError("--init is not allowed in strict mode")
        root = resolve_memory_root(args.memory_root, create=True, seed=not args.no_seed,
                                   require_strict=args.require_strict)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))

    if args.context:
        print(json.dumps({"source_root": str(REPO_ROOT), "memory_root": str(root),
                          "python": sys.executable, "strict": True}))
    elif args.init:
        seeded = seed_if_absent(SEED_ROOT, root)
        moved = migrate_repo_local(SEED_ROOT, root)
        print(f"memory root: {root}")
        print(f"flavor:      {FLAVOR}")
        print(f"seeded:      {', '.join(seeded) if seeded else '(none — all present)'}")
        print(f"migrated:    {', '.join(moved) if moved else '(none)'}")
    else:
        print(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
