"""Real entrypoint controls in disposable source replicas; never use user state."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
RESOLVER = "plugins/infrastructure/skills/memory-keeper/memory_root.py"
DISTILL = "plugins/infrastructure/skills/memory-keeper/distill.py"
SEARCH = "tools/experience_search.py"
QOR = "tools/qor_trends.py"
MCP = "plugins/infrastructure/tools/mcp-memory.py"
ENTRYPOINTS = [
    (RESOLVER, ()),
    (RESOLVER, ("--init",)),
    (DISTILL, ("rtl-design", "--min-records", "1")),
    (SEARCH, ("--domain", "rtl-design", "--query", "sentinel", "--backend", "keyword")),
    (SEARCH, ("--domain", "rtl-design", "--reindex")),
    (QOR, ("--design", "demo")),
    (MCP, ()),
]
BINDING = ("CHIP_DESIGN_MEMORY_STRICT", "CHIP_DESIGN_SOURCE_ROOT",
           "CHIP_DESIGN_MEMORY_ROOT")


@pytest.fixture
def lab(tmp_path):
    source = tmp_path / "source with spaces \u03a9"
    for relative in {RESOLVER, DISTILL, SEARCH, QOR, MCP}:
        target = source / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / relative, target)
    seed = source / "memory" / "rtl-design"
    seed.mkdir(parents=True)
    (seed / "knowledge.md").write_bytes(b"seed sentinel")
    (seed / "run_state.md").write_bytes(b"source sentinel")
    memory = tmp_path / "memory"
    memory.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    env = {**os.environ, "CHIP_DESIGN_MEMORY_STRICT": "1",
           "CHIP_DESIGN_SOURCE_ROOT": str(source.resolve()),
           "CHIP_DESIGN_MEMORY_ROOT": str(memory.resolve()),
           "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "XDG_DATA_HOME": str(tmp_path / "global"),
           "LOCALAPPDATA": str(tmp_path / "global")}
    return source.resolve(), memory.resolve(), outside.resolve(), env


def run(source, relative, args, env, cwd):
    return subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(source / relative), *args],
        cwd=cwd, env=env, input="", capture_output=True, encoding="utf-8", timeout=10)


@pytest.mark.parametrize("relative,args", ENTRYPOINTS)
@pytest.mark.parametrize("loss", [*BINDING, "all", "flag-zero"])
def test_explicit_strict_intent_survives_env_loss(tmp_path, lab, relative, args, loss):
    source, memory, outside, env = lab
    if loss == "all":
        for key in BINDING:
            env.pop(key)
    elif loss == "flag-zero":
        env["CHIP_DESIGN_MEMORY_STRICT"] = "0"
    else:
        env.pop(loss)
    result = run(source, relative, (*args, "--require-strict", "--memory-root", str(memory)),
                 env, tmp_path)
    assert result.returncode != 0, result.stdout
    assert "strict" in result.stderr.lower(), result.stderr
    assert not result.stdout.strip()
    assert not (tmp_path / "global").exists()
    assert list(memory.iterdir()) == []
    assert list(outside.iterdir()) == []
    assert (source / "memory/rtl-design/run_state.md").read_bytes() == b"source sentinel"


@pytest.mark.parametrize("relative,args", ENTRYPOINTS)
def test_partial_binding_never_downgrades_without_flag(tmp_path, lab, relative, args):
    source, memory, outside, env = lab
    env.pop("CHIP_DESIGN_MEMORY_STRICT")
    result = run(source, relative, (*args, "--memory-root", str(outside)), env, tmp_path)
    assert result.returncode != 0, result.stdout
    assert "Strict binding requires" in result.stderr
    assert not result.stdout.strip()
    assert list(memory.iterdir()) == []
    assert list(outside.iterdir()) == []
    assert not (tmp_path / "global").exists()


@pytest.mark.parametrize("relative,args", [x for x in ENTRYPOINTS if x[0] != RESOLVER])
def test_wrong_source_rejected_before_dependency_execution(tmp_path, lab, relative, args):
    source, memory, outside, env = lab
    cache = tmp_path / "wrong-cache"
    shutil.copytree(source, cache)
    marker = tmp_path / "import-ran"
    # If a wrong-cache entrypoint imports any of these dependencies, leave evidence.
    for dependency in (RESOLVER, DISTILL, SEARCH):
        if dependency != relative:
            target = cache / dependency
            target.write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).touch()\n",
                encoding="utf-8")
    result = run(cache, relative, (*args, "--require-strict", "--memory-root", str(memory)),
                 env, tmp_path)
    assert result.returncode != 0, result.stdout
    assert "differs from the original tool source" in result.stderr
    assert not marker.exists()
    assert not result.stdout.strip()
    assert not (tmp_path / "global").exists()


def test_explicit_strict_resolver_and_legacy_are_distinct(tmp_path, lab):
    source, memory, _, env = lab
    result = run(source, RESOLVER, ("--require-strict", "--memory-root", str(memory)),
                 env, tmp_path)
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()) == memory
    for key in BINDING:
        env.pop(key)
    result = run(source, RESOLVER, ("--memory-root", "legacy"), env, tmp_path)
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()) == (tmp_path / "legacy").resolve()
    assert not (tmp_path / "legacy").exists()


@pytest.mark.parametrize("relative,args", [x for x in ENTRYPOINTS if "--init" not in x[1]])
@pytest.mark.parametrize("target", ["absent-argument", "relative", "outside"])
def test_strict_required_rejects_missing_or_conflicting_explicit_root(
        tmp_path, lab, relative, args, target):
    source, memory, outside, env = lab
    explicit = (() if target == "absent-argument"
                else ("--memory-root", memory.name if target == "relative" else str(outside)))
    result = run(source, relative, (*args, "--require-strict", *explicit), env, tmp_path)
    assert result.returncode != 0, result.stdout
    assert "explicit memory root" in result.stderr.lower(), result.stderr
    assert not result.stdout.strip()
    assert list(memory.iterdir()) == []
    assert list(outside.iterdir()) == []
    assert not (tmp_path / "global").exists()
