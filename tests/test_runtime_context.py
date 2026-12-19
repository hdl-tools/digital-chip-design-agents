import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RESOLVER = (Path(__file__).resolve().parents[1]
            / "plugins/infrastructure/skills/memory-keeper/memory_root.py")


@pytest.fixture
def context(tmp_path):
    source = tmp_path / "source with spaces \u03a9"
    resolver = source / "plugins/infrastructure/skills/memory-keeper/memory_root.py"
    resolver.parent.mkdir(parents=True)
    shutil.copyfile(RESOLVER, resolver)
    memory = tmp_path / "memory with spaces \u03a9"
    memory.mkdir()
    source = source.resolve(strict=True)
    memory = memory.resolve(strict=True)
    env = {**os.environ, "CHIP_DESIGN_SOURCE_ROOT": str(source),
           "CHIP_DESIGN_MEMORY_ROOT": str(memory), "CHIP_DESIGN_MEMORY_STRICT": "1",
           "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "LOCALAPPDATA": str(tmp_path / "global"), "XDG_DATA_HOME": str(tmp_path / "global")}
    return source, memory, resolver, env


def run(resolver, cwd, env, *args):
    return subprocess.run([sys.executable, str(resolver), *args], cwd=cwd,
                          env=env, capture_output=True, encoding="utf-8", timeout=10)


def test_runtime_context_survives_nested_child_and_cwd(tmp_path, context):
    source, memory, resolver, env = context
    work = tmp_path / "project"
    work.mkdir()
    result = run(resolver, tmp_path, env, "--context")
    assert result.returncode == 0, result.stderr
    expected = {"source_root": str(source), "memory_root": str(memory),
                "python": sys.executable, "strict": True}
    assert json.loads(result.stdout) == expected
    # The next interpreter inherits the same environment and invokes the original resolver.
    nested = subprocess.run([sys.executable, "-c",
        "import subprocess, sys; subprocess.run([sys.executable, sys.argv[1], '--context'], check=True)",
        str(resolver)], cwd=work, env=env, capture_output=True, encoding="utf-8", timeout=10)
    assert nested.returncode == 0, nested.stderr
    assert json.loads(nested.stdout) == expected
    assert list(memory.iterdir()) == []
    assert not (tmp_path / "global").exists()


@pytest.mark.parametrize("case", ["missing-source", "relative-source", "wrong-source", "wrong-cache", "lost-strict"])
def test_context_rejects_lost_or_wrong_binding(tmp_path, context, case):
    source, memory, resolver, env = context
    if case == "missing-source":
        env.pop("CHIP_DESIGN_SOURCE_ROOT")
    elif case == "relative-source":
        env["CHIP_DESIGN_SOURCE_ROOT"] = source.name
    elif case == "wrong-source":
        env["CHIP_DESIGN_SOURCE_ROOT"] = str(tmp_path / "outside")
    elif case == "wrong-cache":
        cache = tmp_path / "cache" / resolver.relative_to(source)
        cache.parent.mkdir(parents=True)
        shutil.copyfile(resolver, cache)
        resolver = cache
    else:
        env.pop("CHIP_DESIGN_MEMORY_STRICT")
        env.pop("CHIP_DESIGN_MEMORY_ROOT")
    result = run(resolver, tmp_path, env, "--context")
    assert result.returncode != 0, result.stdout
    message = ("Strict binding requires CHIP_DESIGN_MEMORY_STRICT=1" if case == "lost-strict"
               else "Strict mode requires CHIP_DESIGN_SOURCE_ROOT" if case == "missing-source"
               else "CHIP_DESIGN_SOURCE_ROOT differs from the original resolver source")
    assert message in result.stderr
    assert not result.stdout.strip()
    assert list(memory.iterdir()) == []
    assert not (tmp_path / "global").exists()


def test_plain_strict_resolver_rejects_other_source(tmp_path, context):
    _, memory, resolver, env = context
    env["CHIP_DESIGN_SOURCE_ROOT"] = str(tmp_path / "outside")
    result = run(resolver, tmp_path, env)
    assert result.returncode != 0, result.stdout
    assert "CHIP_DESIGN_SOURCE_ROOT differs from the original resolver source" in result.stderr
    assert not result.stdout.strip()
    assert list(memory.iterdir()) == []


def test_synthetic_verification_shard_resume_uses_resolved_root(tmp_path, context):
    """Reference path expansion only; this does not execute a native role."""
    _, memory, resolver, env = context
    work = tmp_path / "project"
    shadow = work / "memory" / "verification" / "run_state.md"
    shadow.parent.mkdir(parents=True)
    shadow.write_bytes(b"project sentinel")
    result = run(resolver, work, env, "--require-strict", "--context",
                 "--memory-root", str(memory))
    assert result.returncode == 0, result.stderr
    resolved = Path(json.loads(result.stdout)["memory_root"])
    state = resolved / "verification" / "run_state.md"
    state.parent.mkdir()
    state.write_text("shard-1: pending", encoding="utf-8")
    resumed = run(resolver, work, env, "--require-strict", "--context",
                  "--memory-root", str(memory))
    assert resumed.returncode == 0, resumed.stderr
    checkpoint = Path(json.loads(resumed.stdout)["memory_root"]) / "verification" / "run_state.md"
    assert checkpoint.read_text(encoding="utf-8") == "shard-1: pending"
    checkpoint.write_text("shard-1: complete", encoding="utf-8")
    assert state.read_text(encoding="utf-8") == "shard-1: complete"
    assert shadow.read_bytes() == b"project sentinel"
    assert not (tmp_path / "global").exists()
