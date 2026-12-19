#!/usr/bin/env python3
"""Single source of truth for memory-root resolution (digital flavor).

Resolution order (highest priority first):
  1. an explicit path argument (e.g. the caller's ``--memory-root``)
  2. the ``$CHIP_DESIGN_MEMORY_ROOT`` environment variable
  3. the central default ``<xdg_data>/chip-design-agents/<FLAVOR>/memory``
  4. the in-repo ``memory/`` seed as a last resort (only if the central
     location cannot be created)

The in-repo ``memory/`` tree is the version-controlled SEED. On first
resolution the central root is created and each ``<domain>/knowledge.md`` is
copied in if absent (never overwriting accumulated data). Runtime artifacts
(``experiences.jsonl`` / ``run_state.md``) are never seeded or overwritten.

Releases before 1.9 wrote memory to a literal ``memory/`` directory in the
consumer project. When neither an explicit root nor ``$CHIP_DESIGN_MEMORY_ROOT``
is given and such a project tree exists (in the working directory or at the
git top level), the resolver still returns the documented root but prints a
warning on stderr naming both paths and the fix, so that history is never
orphaned silently. ``--merge-from`` copies records from another root into the
resolved one without overwriting anything.

``--init`` also installs a copy of this script at ``resolver_install_path()``
(``<data>/chip-design-agents/<FLAVOR>/bin/memory_root.py``), one fixed place per
user. Every installer runs ``--init``, so agents installed for any IDE can find
the resolver there when neither a repository checkout nor the Claude Code plugin
cache holds it.

``--init`` run from a checkout (or the npm package) also installs the runtime tree at
``runtime_install_path()`` (``<data>/chip-design-agents/<FLAVOR>/runtime``): the EDA
wrappers, MCP servers and configs, this resolver, ``distill.py`` and the analysis tools
``tools/experience_search.py`` and ``tools/qor_trends.py``, laid out as in the repository
so their repo-relative imports keep working. Agents look for wrappers there after a
checkout and the plugin cache; ``mcp-*.json`` configs point at it.

Printing the root also reminds, on stderr, which domains have
``DISTILL_EVERY`` or more experience records since memory-keeper last distilled
them (``distill.py <domain> --mark-distilled`` records that point).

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
from datetime import datetime, timezone
from pathlib import Path

FLAVOR = "digital"  # "analog" in the analog repo

# plugins/infrastructure/skills/memory-keeper/memory_root.py -> repo root is parents[4]
REPO_ROOT = Path(__file__).resolve().parents[4]
SEED_ROOT = REPO_ROOT / "memory"

# Domain directories under a memory root (orchestrator domains plus the meta
# pipeline). Used to recognise a project-local memory/ tree, so an unrelated
# memory/ directory in a design project is not mistaken for agent memory.
DOMAINS = (
    "architecture", "compiler", "dft", "firmware", "formal", "fpga", "hls",
    "infrastructure", "memory-ip", "meta", "pd", "rtl-design", "soc", "sta",
    "synthesis", "verification",
)
RUNTIME_FILES = ("experiences.jsonl", "run_state.md")

DISTILL_STATE = ".distill_state.json"  # per domain, written by distill.py --mark-distilled
DISTILL_EVERY = 10  # records since the last distillation that trigger the reminder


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


def resolver_install_path() -> Path:
    """Fixed per-user location of an installed copy of this script.

    Independent of ``$CHIP_DESIGN_MEMORY_ROOT`` so agents can always find it.
    """
    return _xdg_data_home() / "chip-design-agents" / FLAVOR / "bin" / "memory_root.py"


def install_resolver() -> Path | None:
    """Copy this script to ``resolver_install_path()``; return the path, or None if unchanged."""
    src = Path(__file__).resolve()
    dest = resolver_install_path()
    if _same_path(src, dest):
        return None
    if dest.is_file() and dest.read_bytes() == src.read_bytes():
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.tmp")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dest)
    return dest


# Repo-relative paths copied into the runtime tree, in the repository's own layout.
RUNTIME_ENTRIES = (
    "plugins/infrastructure/tools",
    "plugins/infrastructure/mcp",
    "plugins/infrastructure/skills/memory-keeper/memory_root.py",
    "plugins/infrastructure/skills/memory-keeper/distill.py",
    "tools/experience_search.py",
    "tools/qor_trends.py",
)


def runtime_install_path() -> Path:
    """Fixed per-user directory holding the runtime tree (see the module docstring)."""
    return _xdg_data_home() / "chip-design-agents" / FLAVOR / "runtime"


def install_runtime(src_root: Path = REPO_ROOT) -> list[str]:
    """Copy RUNTIME_ENTRIES from ``src_root`` into ``runtime_install_path()``.

    Each entry is replaced whole (a directory is staged next to its destination and
    swapped in), so files removed upstream do not linger. Entries absent from
    ``src_root`` are skipped. Returns the entries installed.
    """
    dest_root = runtime_install_path()
    if _same_path(src_root, dest_root):
        return []
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    done = []
    for rel in RUNTIME_ENTRIES:
        src, dest = src_root / rel, dest_root / rel
        if not src.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f".{dest.name}.tmp")
        if tmp.is_dir():
            shutil.rmtree(tmp)
        if src.is_dir():
            shutil.copytree(src, tmp, ignore=ignore)
            if dest.is_dir():
                shutil.rmtree(dest)
        else:
            shutil.copy2(src, tmp)
        os.replace(tmp, dest)
        done.append(rel)
    _fill_mcp_paths(dest_root)
    _make_executable(dest_root / "plugins" / "infrastructure" / "tools")
    return done


def _make_executable(tools: Path) -> None:
    """mcp-adapter.py runs each wrapper directly, so it needs its execute bit even when
    the source (an npm tarball, a Windows checkout) did not carry it."""
    if not tools.is_dir():
        return
    for script in [*tools.glob("*.sh"), *tools.glob("*.py")]:
        script.chmod(script.stat().st_mode | 0o111)


MCP_PLACEHOLDER = "/absolute/path/to"


def _fill_mcp_paths(root: Path) -> None:
    """Point the runtime copy of every ``mcp-*.json`` at the runtime tree itself, so a
    server entry can be registered (``.mcp.json`` / ``claude mcp add-json``) unedited."""
    for cfg in sorted((root / "plugins" / "infrastructure" / "mcp").glob("mcp-*.json")):
        text = cfg.read_text(encoding="utf-8")
        if MCP_PLACEHOLDER in text:
            # JSON-escape the path (a Windows path in POSIX form needs none, but be safe).
            path = json.dumps(root.as_posix())[1:-1]
            cfg.write_text(text.replace(MCP_PLACEHOLDER, path), encoding="utf-8")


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


def _same_path(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def _git_toplevel(start: Path) -> Path | None:
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def has_runtime_data(root: Path) -> bool:
    """True if ``root`` holds an orchestrator-written experience record or run state."""
    return any((root / domain / name).is_file()
               for domain in DOMAINS for name in RUNTIME_FILES)


def find_project_memory(start: Path | None = None) -> Path | None:
    """Return a per-project ``memory/`` tree left by an earlier release, if any.

    Looks at ``<start>/memory`` and ``<git top level>/memory`` (``start``
    defaults to the working directory). Only a tree that holds runtime data
    (``<domain>/experiences.jsonl`` or ``run_state.md``) counts, and the
    plugin's own seed tree is ignored.
    """
    try:
        start = (start or Path.cwd()).resolve()
    except OSError:
        return None
    candidates = [start / "memory"]
    top = _git_toplevel(start)
    if top is not None:
        candidates.append(top / "memory")
    for candidate in candidates:
        if _same_path(candidate, SEED_ROOT):
            continue
        if candidate.is_dir() and has_runtime_data(candidate):
            return candidate
    return None


def project_memory_warning(project: Path, root: Path) -> str:
    script = Path(__file__).resolve()
    return (
        f"memory_root: WARNING: {project} holds memory written by an earlier release, "
        f"but the active memory root is {root}, so nothing in {project} is read or "
        f"updated.\n"
        f"  To keep using the project's memory, set CHIP_DESIGN_MEMORY_ROOT={project} "
        f"and copy in any records written to {root} since:\n"
        f'    CHIP_DESIGN_MEMORY_ROOT="{project}" python3 "{script}" --merge-from "{root}"\n'
        f"  To keep using {root}, copy the project's records into it instead:\n"
        f'    python3 "{script}" --merge-from "{project}"\n'
        f"  Setting CHIP_DESIGN_MEMORY_ROOT silences this warning."
    )


def strict_mode(*, required: bool = False) -> bool:
    value = os.environ.get("CHIP_DESIGN_MEMORY_STRICT", "0")
    if value not in ("0", "1"):
        raise ValueError("CHIP_DESIGN_MEMORY_STRICT must be 0 or 1")
    if (required or "CHIP_DESIGN_SOURCE_ROOT" in os.environ) and value != "1":
        raise ValueError("Strict binding requires CHIP_DESIGN_MEMORY_STRICT=1")
    return value == "1"


def _check_entry(path: Path, *, directory: bool = False) -> None:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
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
    for path in (*reversed(root.parents), root):
        _check_entry(path, directory=True)
    if root.resolve(strict=True) != root:
        raise ValueError("Strict memory root must be canonical")
    if root.is_relative_to(REPO_ROOT) or REPO_ROOT.is_relative_to(root):
        raise ValueError("Strict memory root must not overlap the source tree")
    for directory, dirs, names in os.walk(root, followlinks=False):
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
                        seed: bool = True, warn: bool = True, require_strict: bool = False) -> Path:
    """Resolve the active memory root following the documented order.

    With ``warn`` (the default), print a warning on stderr when a project-local
    ``memory/`` tree from an earlier release exists but is not the root in use.
    """
    env = os.environ.get("CHIP_DESIGN_MEMORY_ROOT")
    if strict_mode(required=require_strict):
        if require_strict and explicit is None:
            raise ValueError("Strict-required invocation needs an explicit memory root")
        return _strict_root(explicit, env, create=create)
    if explicit:
        # Explicit paths stay unseeded, including missing paths.
        return Path(explicit).expanduser().resolve()
    root = Path(env).expanduser() if env else central_root()
    if create:
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError:
            if env:
                raise
            # Central location unwritable: fall back to the in-repo seed tree.
            root = SEED_ROOT
        else:
            if seed:
                seed_if_absent(SEED_ROOT, root)
    if warn and not env:
        project = find_project_memory()
        if project is not None and not _same_path(project, root):
            print(project_memory_warning(project, root), file=sys.stderr)
    return root


def _read_jsonl(path: Path) -> tuple[list[str], int]:
    """Return the valid JSON-object lines of ``path`` and the count of other lines."""
    lines: list[str] = []
    bad = 0
    if not path.is_file():
        return lines, bad
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            bad += 1
            continue
        if isinstance(obj, dict):
            lines.append(raw.strip())
        else:
            bad += 1
    return lines, bad


def _record_key(line: str) -> str:
    run_id = json.loads(line).get("run_id")
    return f"run_id:{run_id}" if run_id else f"line:{line}"


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def count_records(root: Path, domain: str) -> int:
    """Number of valid experience records for ``domain`` under ``root``."""
    return len(_read_jsonl(root / domain / "experiences.jsonl")[0])


def mark_distilled(root: Path, domain: str, records: int | None = None) -> int:
    """Record that ``domain`` was distilled at its current record count; return the count."""
    if records is None:
        records = count_records(root, domain)
    state = {"records": records,
             "distilled_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (root / domain).mkdir(parents=True, exist_ok=True)
    _atomic_write(root / domain / DISTILL_STATE, json.dumps(state) + "\n")
    return records


def undistilled(root: Path, every: int = DISTILL_EVERY) -> list[tuple[str, int]]:
    """Domains with at least ``every`` records since their last distillation."""
    due: list[tuple[str, int]] = []
    for domain in DOMAINS:
        jsonl = root / domain / "experiences.jsonl"
        if not jsonl.is_file():
            continue
        total = count_records(root, domain)
        baseline = 0
        try:
            baseline = int(json.loads((root / domain / DISTILL_STATE)
                                      .read_text(encoding="utf-8"))["records"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        new = total - baseline if total >= baseline else total
        if new >= every:
            due.append((domain, new))
    return due


def distill_reminder(due: list[tuple[str, int]]) -> str:
    listed = ", ".join(f"{domain} ({n})" for domain, n in due)
    return (f"memory_root: NOTE: new experience records since the last memory-keeper "
            f"distillation: {listed}. Run the memory-keeper skill for "
            f"{'that domain' if len(due) == 1 else 'those domains'} so knowledge.md "
            f"reflects them.")


def merge_memory(src_root: Path, dest_root: Path) -> dict[str, list[str]]:
    """Copy memory from ``src_root`` into ``dest_root`` without overwriting anything.

    Per domain: experience records whose ``run_id`` is not yet in the destination
    are appended (the destination's copy wins on a clash; malformed source lines
    are skipped); ``run_state.md`` and ``knowledge.md`` are copied only when the
    destination has none. ``src_root`` is left unchanged. Returns a report of
    what was copied and what was kept.
    """
    if _same_path(src_root, dest_root):
        raise ValueError(f"source and destination are the same: {dest_root}")
    if not src_root.is_dir():
        raise ValueError(f"source memory root not found: {src_root}")
    report: dict[str, list[str]] = {"records": [], "copied": [], "kept": [], "skipped": []}
    for domain in DOMAINS:
        src_dir = src_root / domain
        if not src_dir.is_dir():
            continue
        dest_dir = dest_root / domain
        src_lines, bad = _read_jsonl(src_dir / "experiences.jsonl")
        if bad:
            report["skipped"].append(f"{domain}/experiences.jsonl: {bad} malformed line(s)")
        if src_lines:
            dest_jsonl = dest_dir / "experiences.jsonl"
            dest_lines, dest_bad = _read_jsonl(dest_jsonl)
            if dest_bad:
                raise ValueError(f"{dest_jsonl} has {dest_bad} malformed line(s); "
                                 f"fix it before merging")
            seen = {_record_key(line) for line in dest_lines}
            new = []
            for line in src_lines:
                key = _record_key(line)
                if key not in seen:
                    seen.add(key)
                    new.append(line)
            if new:
                dest_dir.mkdir(parents=True, exist_ok=True)
                _atomic_write(dest_jsonl, "".join(f"{x}\n" for x in dest_lines + new))
                report["records"].append(f"{domain}: {len(new)}")
        for name in ("run_state.md", "knowledge.md"):
            src = src_dir / name
            if not src.is_file():
                continue
            dest = dest_dir / name
            if dest.exists():
                if src.read_bytes() != dest.read_bytes():
                    report["kept"].append(f"{domain}/{name}")
                continue
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            report["copied"].append(f"{domain}/{name}")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Resolve (and optionally seed) the chip-design memory root.")
    ap.add_argument("--memory-root", default=None,
                    help="Explicit memory root (highest precedence).")
    ap.add_argument("--require-strict", action="store_true",
                    help="Require strict binding independently of the environment.")
    ap.add_argument("--context", action="store_true",
                    help="Print strict source, memory and Python context as JSON.")
    ap.add_argument("--no-seed", action="store_true",
                    help="Do not copy seed knowledge.md files into the resolved root.")
    ap.add_argument("--init", action="store_true",
                    help="Seed knowledge.md and migrate any repo-local runtime data, then report.")
    ap.add_argument("--merge-from", metavar="PATH", default=None,
                    help="Copy experience records, run_state.md and knowledge.md from another "
                         "memory root into the resolved one, never overwriting, then report.")
    args = ap.parse_args(argv)
    try:
        strict = strict_mode(required=args.require_strict)
        if args.context and not strict:
            raise ValueError("--context requires CHIP_DESIGN_MEMORY_STRICT=1")
        if args.init and strict:
            raise ValueError("--init is not allowed in strict mode")
        if args.merge_from is not None and strict:
            raise ValueError("--merge-from is not allowed in strict mode")
    except ValueError as exc:
        ap.error(str(exc))

    # --init seeds below so that it can report what it seeded; seeding here first would
    # leave it nothing to report ("seeded: (none — all present)" on a fresh root).
    root = resolve_memory_root(args.memory_root, create=True,
                               seed=not args.no_seed and not args.init,
                               warn=args.merge_from is None, require_strict=args.require_strict)

    if args.context:
        print(json.dumps({"source_root": str(REPO_ROOT), "memory_root": str(root),
                          "python": sys.executable, "strict": True}))
    elif args.merge_from is not None:
        try:
            report = merge_memory(Path(args.merge_from).expanduser(), root)
        except (OSError, ValueError) as exc:
            print(f"memory_root: error: {exc}", file=sys.stderr)
            return 2
        none = "(none)"
        print(f"memory root: {root}")
        print(f"merged from: {Path(args.merge_from).expanduser()}")
        print(f"records:     {', '.join(report['records']) or none}")
        print(f"copied:      {', '.join(report['copied']) or none}")
        print(f"kept:        {', '.join(report['kept']) or none}"
              + ("  (destination differs; fold in by hand or with memory-keeper)"
                 if report["kept"] else ""))
        if report["skipped"]:
            print(f"skipped:     {', '.join(report['skipped'])}")
    elif args.init:
        seeded = [] if args.no_seed else seed_if_absent(SEED_ROOT, root)
        moved = migrate_repo_local(SEED_ROOT, root)
        try:
            resolver_status = ("installed" if install_resolver() else "up to date")
        except OSError as exc:
            resolver_status = f"NOT installed: {exc}"
        try:
            installed = install_runtime()
            runtime_status = (f"{len(installed)} entries installed" if installed
                              else "skipped: not run from a checkout")
        except OSError as exc:
            runtime_status = f"NOT installed: {exc}"
        print(f"memory root: {root}")
        print(f"flavor:      {FLAVOR}")
        print(f"seeded:      {', '.join(seeded) if seeded else ('(skipped: --no-seed)' if args.no_seed else '(none — all present)')}")
        print(f"migrated:    {', '.join(moved) if moved else '(none)'}")
        print(f"resolver:    {resolver_install_path()} ({resolver_status})")
        print(f"runtime:     {runtime_install_path()} ({runtime_status})")
    else:
        print(root)
        due = undistilled(root)
        if due:
            print(distill_reminder(due), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
