"""Exercise the actual resolver CLI in disposable directories, never user memory."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
RESOLVER = REPO_ROOT / "plugins/infrastructure/skills/memory-keeper/memory_root.py"


@pytest.fixture
def scope(tmp_path, monkeypatch):
    # The same executable bytes in a disposable source layout: even a broken
    # --init regression may not seed or migrate data from the actual checkout.
    replica = tmp_path / "source" / RESOLVER.relative_to(REPO_ROOT)
    replica.parent.mkdir(parents=True)
    shutil.copyfile(RESOLVER, replica)
    seed = tmp_path / "source" / "memory" / "rtl-design"
    seed.mkdir(parents=True)
    (seed / "knowledge.md").write_text("seed", encoding="utf-8")
    (seed / "run_state.md").write_text("sentinel", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "RESOLVER", replica)
    root = tmp_path / "scope with spaces \u03a9"
    root.mkdir()
    root = root.resolve(strict=True)
    env = {**os.environ, "CHIP_DESIGN_MEMORY_STRICT": "1",
           "CHIP_DESIGN_MEMORY_ROOT": str(root), "PYTHONUTF8": "1",
           "CHIP_DESIGN_SOURCE_ROOT": str(replica.resolve(strict=True).parents[4]),
           "PYTHONDONTWRITEBYTECODE": "1",
           "XDG_DATA_HOME": str(tmp_path / "global"),
           "LOCALAPPDATA": str(tmp_path / "global")}
    return root, env


def run(cwd, env, *args):
    return subprocess.run([sys.executable, str(RESOLVER), *args], cwd=cwd,
                          env=env, capture_output=True, encoding="utf-8", timeout=10)


def test_strict_root_is_inherited_from_any_cwd(tmp_path, scope):
    root, env = scope
    child = tmp_path / "child"
    child.mkdir()
    for cwd in (tmp_path, child):
        for args in ((), ("--memory-root", str(root))):
            result = run(cwd, env, *args)
            assert result.returncode == 0, result.stderr
            assert Path(result.stdout.strip()) == root
    assert list(root.iterdir()) == []  # no implicit seed or migration
    assert not (tmp_path / "global").exists()


@pytest.mark.parametrize("case", ["missing-env", "relative-env", "relative-explicit",
                                  "other-explicit", "missing-root", "file-root", "init",
                                  "invalid-mode", "source-overlap", "dotdot"])
def test_strict_rejects_bad_configuration(tmp_path, scope, case):
    root, env = scope
    args = ()
    outside = tmp_path / "outside"
    if case == "missing-env":
        env.pop("CHIP_DESIGN_MEMORY_ROOT")
    elif case == "relative-env":
        env["CHIP_DESIGN_MEMORY_ROOT"] = root.name
    elif case == "relative-explicit":
        args = ("--memory-root", root.name)
    elif case == "other-explicit":
        args = ("--memory-root", str(outside))
    elif case == "missing-root":
        env["CHIP_DESIGN_MEMORY_ROOT"] = str(outside)
    elif case == "file-root":
        outside.write_text("sentinel", encoding="utf-8")
        env["CHIP_DESIGN_MEMORY_ROOT"] = str(outside)
    elif case == "invalid-mode":
        env["CHIP_DESIGN_MEMORY_STRICT"] = "typo"
    elif case == "source-overlap":
        env["CHIP_DESIGN_MEMORY_ROOT"] = str((tmp_path / "source" / "memory").resolve())
    elif case == "dotdot":
        env["CHIP_DESIGN_MEMORY_ROOT"] = str(root / ".." / root.name)
    else:
        args = ("--init",)
    result = run(tmp_path, env, *args)
    assert result.returncode != 0, result.stdout
    assert not result.stdout.strip()
    assert not (tmp_path / "global").exists()
    if case == "file-root":
        assert outside.read_text(encoding="utf-8") == "sentinel"
    else:
        assert not outside.exists()
    assert list(root.iterdir()) == []
    assert (tmp_path / "source/memory/rtl-design/run_state.md").read_text(
        encoding="utf-8") == "sentinel"


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "junction"])
def test_strict_rejects_linked_state(tmp_path, scope, kind):
    root, env = scope
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "knowledge.md"
    sentinel.write_text("sentinel", encoding="utf-8")
    if kind == "junction":
        if os.name != "nt":
            pytest.skip("Windows junction control")
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J",
                        str(root / "rtl-design"), str(outside)], check=True,
                       capture_output=True, timeout=10)
    elif kind == "symlink":
        try:
            (root / "rtl-design").symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            pytest.skip(f"symlink unavailable: {exc}")
    else:
        os.link(sentinel, root / "knowledge.md")
    result = run(tmp_path, env)
    assert result.returncode != 0, result.stdout
    assert sentinel.read_text(encoding="utf-8") == "sentinel"
    assert not (tmp_path / "global").exists()


def test_non_strict_explicit_is_absolute_without_creation(tmp_path, scope):
    _, env = scope
    env.pop("CHIP_DESIGN_MEMORY_STRICT")
    env.pop("CHIP_DESIGN_SOURCE_ROOT")
    result = run(tmp_path, env, "--memory-root", "missing")
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()) == (tmp_path / "missing").resolve()
    assert not (tmp_path / "missing").exists()


def test_non_strict_configured_root_never_falls_back(tmp_path, scope):
    _, env = scope
    env.pop("CHIP_DESIGN_MEMORY_STRICT")
    env.pop("CHIP_DESIGN_SOURCE_ROOT")
    target = tmp_path / "file"
    target.write_text("sentinel", encoding="utf-8")
    env["CHIP_DESIGN_MEMORY_ROOT"] = str(target)
    result = run(tmp_path, env)
    assert result.returncode != 0, result.stdout
    assert not result.stdout.strip()
    assert target.read_text(encoding="utf-8") == "sentinel"


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission control")
def test_strict_real_write_failure(tmp_path, scope):
    root, env = scope
    root.chmod(0o500)
    try:
        if os.access(root, os.W_OK):
            pytest.skip("test account can bypass directory mode")
        result = run(tmp_path, env)
        assert result.returncode != 0, result.stdout
        assert not result.stdout.strip()
        assert list(root.iterdir()) == []
        assert not (tmp_path / "global").exists()
    finally:
        root.chmod(0o700)


@pytest.mark.parametrize("relative, args", [
    ("tools/qor_trends.py", ("--design", "demo_cpu")),
    ("tools/experience_search.py", ("--domain", "rtl-design", "--query", "test")),
    ("tools/experience_search.py", ("--domain", "rtl-design", "--reindex")),
    ("plugins/infrastructure/skills/memory-keeper/distill.py", ("rtl-design",)),
])
def test_readers_reject_outside_scope(tmp_path, scope, relative, args):
    _, env = scope
    env["CHIP_DESIGN_SOURCE_ROOT"] = str(REPO_ROOT)
    outside = tmp_path / "outside"
    outside.mkdir()
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / relative), *args,
         "--require-strict", "--memory-root", str(outside)], env=env, cwd=tmp_path,
        capture_output=True, encoding="utf-8", timeout=10)
    assert result.returncode != 0
    assert "Explicit memory root differs from strict scope" in result.stderr
    assert not result.stdout.strip()
    assert not (tmp_path / "global").exists()
    assert list(outside.iterdir()) == []


def test_qor_reader_requires_original_resolver(tmp_path, scope):
    root, env = scope
    isolated = tmp_path / "partial/tools/qor_trends.py"
    isolated.parent.mkdir(parents=True)
    shutil.copyfile(REPO_ROOT / "tools/qor_trends.py", isolated)
    env["CHIP_DESIGN_SOURCE_ROOT"] = str(isolated.parents[1].resolve())
    result = subprocess.run(
        [sys.executable, str(isolated), "--design", "demo_cpu",
         "--memory-root", str(root)], env=env, cwd=tmp_path,
        capture_output=True, encoding="utf-8", timeout=10)
    assert result.returncode == 2
    assert "Memory resolver not found" in result.stderr
    assert not result.stdout.strip()


@pytest.mark.parametrize("outside", [False, True])
def test_mcp_memory_scope_is_enforced_before_protocol_and_tool_call(tmp_path, scope, outside):
    root, env = scope
    env["CHIP_DESIGN_SOURCE_ROOT"] = str(REPO_ROOT)
    target = tmp_path / "outside" if outside else root
    target.mkdir(exist_ok=True)
    domain = target / "rtl-design"
    domain.mkdir()
    record = {"run_id": "rtl_synthetic", "timestamp": "2026-01-01T00:00:00Z",
              "design_name": "demo", "issues_encountered": ["synthetic sentinel"],
              "fixes_applied": ["synthetic repair"]}
    (domain / "experiences.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "query_experiences",
                          "arguments": {"domain": "rtl-design", "query": "synthetic",
                                        "backend": "keyword"}}}
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "plugins/infrastructure/tools/mcp-memory.py"),
         "--require-strict", "--memory-root", str(target)], input=json.dumps(request) + "\n",
        cwd=tmp_path, env=env, capture_output=True, encoding="utf-8", timeout=10)
    if outside:
        assert result.returncode != 0, result.stdout
        assert "Explicit memory root differs from strict scope" in result.stderr
        assert not result.stdout.strip()
    else:
        assert result.returncode == 0, result.stderr
        response = json.loads(result.stdout)["result"]
        payload = json.loads(response["content"][0]["text"])
        assert response["isError"] is False
        assert payload["results"][0]["run_id"] == "rtl_synthetic"
    assert not (tmp_path / "global").exists()
