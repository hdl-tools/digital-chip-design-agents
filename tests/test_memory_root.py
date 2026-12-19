"""Tests for the memory-root resolver: project-memory warning and --merge-from (#136)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO_ROOT, _load

RESOLVER = REPO_ROOT / "plugins/infrastructure/skills/memory-keeper/memory_root.py"


@pytest.fixture
def mr():
    return _load("memory_root", "plugins/infrastructure/skills/memory-keeper/memory_root.py")


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Isolate the central root under tmp_path and run from an empty project dir."""
    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg))
    monkeypatch.setenv("LOCALAPPDATA", str(xdg))
    monkeypatch.delenv("CHIP_DESIGN_MEMORY_ROOT", raising=False)
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)
    return project


def _base_env(tmp_path: Path) -> dict[str, str]:
    base = {k: v for k, v in os.environ.items() if k != "CHIP_DESIGN_MEMORY_ROOT"}
    base["XDG_DATA_HOME"] = str(tmp_path / "xdg")
    base["LOCALAPPDATA"] = str(tmp_path / "xdg")
    return base


def _records(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def _write_records(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records))


# ── Project memory detection ─────────────────────────────────────────────────

def test_domains_cover_distill_domains_and_meta(mr, distill):
    # #162: meta is written by the pipeline orchestrator, so it must be distillable too.
    assert "meta" in distill.VALID_DOMAINS
    assert set(distill.VALID_DOMAINS) == set(mr.DOMAINS)


def test_project_memory_found_in_cwd(mr, env):
    _write_records(env / "memory/pd/experiences.jsonl", [{"run_id": "a"}])
    assert mr.find_project_memory() == (env / "memory").resolve()


def test_project_memory_found_at_git_toplevel(mr, env, monkeypatch):
    (env / ".git").mkdir()
    (env / "memory/sta").mkdir(parents=True)
    (env / "memory/sta/run_state.md").write_text("run_id: x\n")
    sub = env / "rtl/core"
    sub.mkdir(parents=True)
    monkeypatch.chdir(sub)
    assert mr.find_project_memory() == (env / "memory").resolve()


def test_unrelated_memory_dir_is_ignored(mr, env):
    # A design project's own memory/ (SRAM macros, knowledge only) is not agent memory.
    (env / "memory/sram").mkdir(parents=True)
    (env / "memory/sram/experiences.jsonl").write_text("{}\n")
    (env / "memory/pd").mkdir()
    (env / "memory/pd/knowledge.md").write_text("# notes\n")
    assert mr.find_project_memory() is None


def test_plugin_seed_tree_is_ignored(mr, monkeypatch, tmp_path):
    seed = tmp_path / "plugin/memory"
    _write_records(seed / "pd/experiences.jsonl", [{"run_id": "a"}])
    monkeypatch.setattr(mr, "SEED_ROOT", seed)
    assert mr.find_project_memory(seed.parent) is None


# ── Warning ──────────────────────────────────────────────────────────────────

def test_warns_when_project_memory_is_not_used(mr, env, capsys):
    _write_records(env / "memory/pd/experiences.jsonl", [{"run_id": "a"}])
    root = mr.resolve_memory_root()
    err = capsys.readouterr().err
    assert root == mr.central_root()
    assert "WARNING" in err
    assert str((env / "memory").resolve()) in err
    assert str(root) in err
    assert "CHIP_DESIGN_MEMORY_ROOT=" in err
    assert "--merge-from" in err


def test_no_warning_without_project_memory(mr, env, capsys):
    mr.resolve_memory_root()
    assert capsys.readouterr().err == ""


def test_no_warning_when_env_var_is_set(mr, env, monkeypatch, capsys, tmp_path):
    _write_records(env / "memory/pd/experiences.jsonl", [{"run_id": "a"}])
    monkeypatch.setenv("CHIP_DESIGN_MEMORY_ROOT", str(tmp_path / "elsewhere"))
    mr.resolve_memory_root()
    assert capsys.readouterr().err == ""


def test_no_warning_for_explicit_root_or_when_disabled(mr, env, capsys, tmp_path):
    _write_records(env / "memory/pd/experiences.jsonl", [{"run_id": "a"}])
    mr.resolve_memory_root(str(tmp_path / "explicit"))
    mr.resolve_memory_root(warn=False)
    assert capsys.readouterr().err == ""


def test_cli_prints_root_on_stdout_and_warning_on_stderr(env, tmp_path):
    _write_records(env / "memory/pd/experiences.jsonl", [{"run_id": "a"}])
    proc = subprocess.run([sys.executable, str(RESOLVER)], cwd=env, capture_output=True,
                          text=True, check=True, env=_base_env(tmp_path))
    out = proc.stdout.strip().splitlines()
    assert out == [str(tmp_path / "xdg/chip-design-agents/digital/memory")]
    assert "WARNING" in proc.stderr


# ── merge_memory ─────────────────────────────────────────────────────────────

def test_merge_appends_new_records_and_keeps_destination_on_clash(mr, tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    _write_records(src / "pd/experiences.jsonl",
                   [{"run_id": "a", "v": "src"}, {"run_id": "b", "v": "src"}])
    _write_records(dest / "pd/experiences.jsonl", [{"run_id": "a", "v": "dest"}])
    report = mr.merge_memory(src, dest)
    recs = _records(dest / "pd/experiences.jsonl")
    assert recs == [{"run_id": "a", "v": "dest"}, {"run_id": "b", "v": "src"}]
    assert report["records"] == ["pd: 1"]
    assert len(_records(src / "pd/experiences.jsonl")) == 2  # source untouched


def test_merge_is_idempotent(mr, tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    _write_records(src / "sta/experiences.jsonl", [{"run_id": "a"}, {"run_id": "b"}])
    mr.merge_memory(src, dest)
    report = mr.merge_memory(src, dest)
    assert report["records"] == []
    assert len(_records(dest / "sta/experiences.jsonl")) == 2


def test_merge_copies_missing_files_and_keeps_existing(mr, tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    (src / "pd").mkdir(parents=True)
    (src / "pd/knowledge.md").write_text("project knowledge\n")
    (src / "pd/run_state.md").write_text("run_id: p\n")
    (dest / "pd").mkdir(parents=True)
    (dest / "pd/knowledge.md").write_text("generic seed\n")
    report = mr.merge_memory(src, dest)
    assert (dest / "pd/knowledge.md").read_text() == "generic seed\n"
    assert (dest / "pd/run_state.md").read_text() == "run_id: p\n"
    assert report["kept"] == ["pd/knowledge.md"]
    assert report["copied"] == ["pd/run_state.md"]


def test_merge_skips_malformed_source_lines(mr, tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    (src / "pd").mkdir(parents=True)
    (src / "pd/experiences.jsonl").write_text('{"run_id": "a"}\nnot json\n[1]\n')
    report = mr.merge_memory(src, dest)
    assert _records(dest / "pd/experiences.jsonl") == [{"run_id": "a"}]
    assert report["skipped"] == ["pd/experiences.jsonl: 2 malformed line(s)"]


def test_merge_refuses_malformed_destination(mr, tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    _write_records(src / "pd/experiences.jsonl", [{"run_id": "a"}])
    (dest / "pd").mkdir(parents=True)
    (dest / "pd/experiences.jsonl").write_text("broken\n")
    with pytest.raises(ValueError, match="malformed"):
        mr.merge_memory(src, dest)
    assert (dest / "pd/experiences.jsonl").read_text() == "broken\n"


def test_merge_rejects_same_or_missing_source(mr, tmp_path):
    with pytest.raises(ValueError, match="same"):
        mr.merge_memory(tmp_path, tmp_path)
    with pytest.raises(ValueError, match="not found"):
        mr.merge_memory(tmp_path / "missing", tmp_path)


def test_cli_merge_into_project_memory(env, tmp_path):
    """The #136 recovery: point at the project tree, pull in the central records."""
    central = tmp_path / "xdg/chip-design-agents/digital/memory"
    _write_records(central / "pd/experiences.jsonl", [{"run_id": "new"}])
    project_mem = env / "memory"
    _write_records(project_mem / "pd/experiences.jsonl", [{"run_id": "old"}])
    proc = subprocess.run(
        [sys.executable, str(RESOLVER), "--merge-from", str(central)],
        cwd=env, capture_output=True, text=True, check=True,
        env={**_base_env(tmp_path), "CHIP_DESIGN_MEMORY_ROOT": str(project_mem)})
    assert "records:     pd: 1" in proc.stdout
    assert proc.stderr == ""
    assert [r["run_id"] for r in _records(project_mem / "pd/experiences.jsonl")] == ["old", "new"]


def test_cli_merge_error_exits_2(env, tmp_path):
    proc = subprocess.run(
        [sys.executable, str(RESOLVER), "--merge-from", str(tmp_path / "missing")],
        cwd=env, capture_output=True, text=True, env=_base_env(tmp_path))
    assert proc.returncode == 2
    assert "not found" in proc.stderr


# ── Installed resolver copy (agents of every IDE) ────────────────────────────

def test_resolver_install_path_is_independent_of_the_memory_root(mr, env, monkeypatch, tmp_path):
    expected = mr.central_root().parent / "bin" / "memory_root.py"
    assert mr.resolver_install_path() == expected
    monkeypatch.setenv("CHIP_DESIGN_MEMORY_ROOT", str(tmp_path / "project-memory"))
    assert mr.resolver_install_path() == expected


def test_init_installs_a_working_resolver_copy(env, tmp_path):
    proc = subprocess.run([sys.executable, str(RESOLVER), "--init"], cwd=env,
                          capture_output=True, text=True, check=True, env=_base_env(tmp_path))
    installed = tmp_path / "xdg/chip-design-agents/digital/bin/memory_root.py"
    assert installed.read_bytes() == RESOLVER.read_bytes()
    assert f"resolver:    {installed} (installed)" in proc.stdout
    again = subprocess.run([sys.executable, str(RESOLVER), "--init"], cwd=env,
                           capture_output=True, text=True, check=True, env=_base_env(tmp_path))
    assert "(up to date)" in again.stdout
    # The copy resolves the same root from outside any checkout.
    run = subprocess.run([sys.executable, str(installed)], cwd=env, capture_output=True,
                         text=True, check=True, env=_base_env(tmp_path))
    assert run.stdout.strip() == str(tmp_path / "xdg/chip-design-agents/digital/memory")


def test_init_reports_what_it_seeded_on_a_fresh_root(env, tmp_path):
    """#162: --init used to seed while resolving the root, then report nothing seeded."""
    first = subprocess.run([sys.executable, str(RESOLVER), "--init"], cwd=env,
                           capture_output=True, text=True, check=True, env=_base_env(tmp_path))
    line = next(x for x in first.stdout.splitlines() if x.startswith("seeded:"))
    assert "none" not in line and "synthesis" in line, line
    again = subprocess.run([sys.executable, str(RESOLVER), "--init"], cwd=env,
                           capture_output=True, text=True, check=True, env=_base_env(tmp_path))
    assert "seeded:      (none — all present)" in again.stdout


def test_init_from_the_installed_copy_does_not_copy_onto_itself(env, tmp_path):
    subprocess.run([sys.executable, str(RESOLVER), "--init"], cwd=env, check=True,
                   capture_output=True, env=_base_env(tmp_path))
    installed = tmp_path / "xdg/chip-design-agents/digital/bin/memory_root.py"
    proc = subprocess.run([sys.executable, str(installed), "--init"], cwd=env,
                          capture_output=True, text=True, check=True, env=_base_env(tmp_path))
    assert "(up to date)" in proc.stdout


# ── Distillation reminder ────────────────────────────────────────────────────

def test_undistilled_counts_from_zero_and_from_the_mark(mr, tmp_path):
    _write_records(tmp_path / "pd/experiences.jsonl", [{"run_id": str(i)} for i in range(12)])
    _write_records(tmp_path / "sta/experiences.jsonl", [{"run_id": str(i)} for i in range(9)])
    assert mr.undistilled(tmp_path) == [("pd", 12)]
    assert mr.mark_distilled(tmp_path, "pd") == 12
    assert mr.undistilled(tmp_path) == []
    _write_records(tmp_path / "pd/experiences.jsonl", [{"run_id": str(i)} for i in range(22)])
    assert mr.undistilled(tmp_path) == [("pd", 10)]


def test_undistilled_tolerates_a_bad_state_file_and_a_shrunk_log(mr, tmp_path):
    _write_records(tmp_path / "pd/experiences.jsonl", [{"run_id": str(i)} for i in range(10)])
    (tmp_path / "pd" / mr.DISTILL_STATE).write_text("not json")
    assert mr.undistilled(tmp_path) == [("pd", 10)]
    (tmp_path / "pd" / mr.DISTILL_STATE).write_text('{"records": 50}')
    assert mr.undistilled(tmp_path) == [("pd", 10)]


def test_cli_reminds_on_stderr_only(env, tmp_path):
    central = tmp_path / "xdg/chip-design-agents/digital/memory"
    _write_records(central / "pd/experiences.jsonl", [{"run_id": str(i)} for i in range(10)])
    proc = subprocess.run([sys.executable, str(RESOLVER)], cwd=env, capture_output=True,
                          text=True, check=True, env=_base_env(tmp_path))
    assert proc.stdout.strip() == str(central)
    assert "memory-keeper" in proc.stderr and "pd (10)" in proc.stderr


def test_distill_mark_distilled_resets_the_reminder(env, tmp_path):
    central = tmp_path / "xdg/chip-design-agents/digital/memory"
    _write_records(central / "pd/experiences.jsonl", [{"run_id": str(i)} for i in range(10)])
    distill = RESOLVER.with_name("distill.py")
    mark = subprocess.run([sys.executable, str(distill), "pd", "--mark-distilled"], cwd=env,
                          capture_output=True, text=True, check=True, env=_base_env(tmp_path))
    assert json.loads(mark.stdout) == {"domain": "pd", "marked_records": 10}
    proc = subprocess.run([sys.executable, str(RESOLVER)], cwd=env, capture_output=True,
                          text=True, check=True, env=_base_env(tmp_path))
    assert proc.stderr == ""


# Strict resolver coexistence coverage from the accepted fail-closed fork.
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


def test_strict_rejects_merge_from(tmp_path, scope):
    root, env = scope
    source = tmp_path / "other"
    source.mkdir()
    result = subprocess.run([sys.executable, str(RESOLVER), "--require-strict",
                             "--memory-root", str(root), "--merge-from", str(source)],
                            cwd=tmp_path, env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "merge-from" in result.stderr
    assert not result.stdout.strip()
    assert list(root.iterdir()) == []
