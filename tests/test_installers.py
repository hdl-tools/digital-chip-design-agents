"""End-to-end checks of the installers' Copilot and Codex outputs (#162).

Each test runs a real installer against a throw-away HOME and project directory.
install.ps1 cannot run here without PowerShell, so its embedded Python is extracted
and run directly: that is the code that writes the files.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(REPO_ROOT.glob("plugins/*/skills/*/SKILL.md"))
BEGIN = "<!-- BEGIN digital-chip-design-agents -->"
END = "<!-- END digital-chip-design-agents -->"


def _env(home: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if k not in ("CHIP_DESIGN_MEMORY_ROOT", "CODEX_HOME")}
    env.update(HOME=str(home), XDG_DATA_HOME=str(home / ".local/share"),
               LOCALAPPDATA=str(home / ".local/share"))
    return env


def _ps1_python(name: str) -> str:
    text = (REPO_ROOT / "install.ps1").read_text(encoding="utf-8")
    start = text.index(f"${name} = @'") + len(f"${name} = @'") + 1
    return text[start:text.index("'@", start)]


def _install(impl: str, ide: str, home: Path, *extra: str) -> None:
    if impl == "sh":
        cmd = ["bash", str(REPO_ROOT / "install.sh"), "--ide", ide, "--yes", *extra]
    elif impl == "mjs":
        if shutil.which("node") is None:
            pytest.skip("node is not installed")
        cmd = ["node", str(REPO_ROOT / "bin" / "install.mjs"), "--ide", ide, "--yes", *extra]
    else:
        target = (home / ".codex" / "AGENTS.md") if ide == "codex" else home
        script = _ps1_python("CodexPy" if ide == "codex" else "CopilotPy")
        cmd = [sys.executable, "-c", script, str(REPO_ROOT), str(target)]
    subprocess.run(cmd, cwd=home, env=_env(home), check=True, capture_output=True, text=True)


@pytest.mark.parametrize("impl", ["sh", "mjs", "ps1"])
def test_copilot_writes_one_instruction_file_per_skill(impl, tmp_path):
    """A plugin with two skills used to write both to <plugin>.instructions.md, so the
    infrastructure skill was lost behind memory-keeper."""
    _install(impl, "copilot", tmp_path)
    files = sorted((tmp_path / ".github" / "instructions").glob("*.instructions.md"))
    assert len(files) == len(SKILLS)
    infra = (tmp_path / ".github/instructions/infrastructure.instructions.md").read_text()
    keeper = (tmp_path / ".github/instructions/memory-keeper.instructions.md").read_text()
    assert "# Skill: Infrastructure Setup" in infra
    assert "# Skill: Memory Keeper" in keeper


@pytest.mark.parametrize("impl", ["sh", "mjs", "ps1"])
def test_codex_global_keeps_the_users_agents_md(impl, tmp_path):
    """Codex reads $CODEX_HOME/AGENTS.md, which may hold the user's own rules: the
    installer writes only its marked block and is idempotent."""
    agents = tmp_path / ".codex" / "AGENTS.md"
    agents.parent.mkdir()
    agents.write_text("# My rules\n\nAlways use tabs.\n")
    for _ in range(2):
        _install(impl, "codex", tmp_path, "--global")
    text = agents.read_text()
    assert text.startswith("# My rules\n\nAlways use tabs.\n")
    assert text.count(BEGIN) == 1 and text.count(END) == 1
    assert "## Domain Knowledge" in text.split(BEGIN, 1)[1]
    assert not (tmp_path / ".codex" / "instructions.md").exists()


def test_codex_global_replaces_a_file_an_earlier_installer_wrote(tmp_path):
    agents = tmp_path / ".codex" / "AGENTS.md"
    agents.parent.mkdir()
    agents.write_text("# Digital Chip Design Agents — Codex CLI Context\nold body\n")
    _install("sh", "codex", tmp_path, "--global")
    text = agents.read_text()
    assert "old body" not in text and text.startswith(BEGIN)


def test_no_installer_targets_the_old_codex_file():
    for rel in ("install.sh", "install.ps1", "bin/install.mjs", "bin/detect.mjs", "docs/INSTALL.md"):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        for line in text.splitlines():
            if "instructions.md" in line and "codex" in line.lower():
                assert "does not read" in line or "earlier release" in line, f"{rel}: {line}"


def test_selective_install_lists_infrastructure_first():
    """#161: without chip-design-infrastructure no orchestrator can resolve its memory."""
    text = (REPO_ROOT / "docs" / "INSTALL.md").read_text(encoding="utf-8")
    option_c = text.split("## Option C", 1)[1].split("\n## ", 1)[0]
    assert "/plugin install chip-design-infrastructure@" in option_c
    assert "/plugin install chip-design-meta@" in option_c
    assert option_c.index("chip-design-infrastructure@") < option_c.index("chip-design-architecture@")


# --- #161: a real install lands everything an agent needs outside a checkout -------------

MARKETPLACE = "digital-chip-design-agents"
INFRA = REPO_ROOT / "plugins" / "infrastructure"
WRAPPERS = sorted(p.name for p in (INFRA / "tools").glob("wrap-*.sh"))
MCP_SCRIPTS = sorted(p.name for p in (INFRA / "tools").glob("mcp-*.py"))
MCP_CONFIGS = sorted(p.name for p in (INFRA / "mcp").glob("mcp-*.json"))


def _plugins() -> list[tuple[str, Path]]:
    import json
    doc = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text())
    return [(p["name"], (REPO_ROOT / p["source"]).resolve()) for p in doc["plugins"]]


def _cache_dir(home: Path, name: str) -> Path:
    versions = sorted((home / ".claude" / "plugins" / "cache" / MARKETPLACE / name).iterdir())
    assert len(versions) == 1, f"{name}: expected one cached version, found {versions}"
    return versions[0]


@pytest.mark.parametrize("impl", ["sh", "mjs"])
def test_install_all_lands_every_agent_skill_wrapper_and_mcp_config(impl, tmp_path):
    """#161: the installers copied only agents/, skills/ and .claude-plugin/, so the
    installed infrastructure plugin had no wrappers or MCP servers, and nothing an
    agent could run existed outside a checkout."""
    (tmp_path / ".claude").mkdir()
    _install(impl, "all", tmp_path)

    for name, src in _plugins():
        dest = _cache_dir(tmp_path, name)
        for sub in ("agents", "skills"):
            want = sorted(p.relative_to(src).as_posix() for p in (src / sub).rglob("*.md"))
            got = sorted(p.relative_to(dest).as_posix() for p in (dest / sub).rglob("*.md"))
            assert got == want, f"{name}/{sub}"
        assert not list(dest.rglob("__pycache__")), f"{name}: bytecode cache shipped"

    infra = _cache_dir(tmp_path, "chip-design-infrastructure")
    for wrapper in WRAPPERS:
        path = infra / "tools" / wrapper
        assert path.is_file() and os.access(path, os.X_OK), f"cache: {wrapper}"
    assert sorted(p.name for p in (infra / "tools").glob("mcp-*.py")) == MCP_SCRIPTS
    assert sorted(p.name for p in (infra / "mcp").glob("mcp-*.json")) == MCP_CONFIGS
    _assert_runtime_tree(tmp_path)


def _runtime(home: Path) -> Path:
    return home / ".local" / "share" / "chip-design-agents" / "digital" / "runtime"


def _assert_runtime_tree(home: Path) -> None:
    import json
    rt = _runtime(home)
    for wrapper in WRAPPERS:
        path = rt / "plugins/infrastructure/tools" / wrapper
        assert path.is_file() and os.access(path, os.X_OK), f"runtime: {wrapper}"
    for rel in ("tools/experience_search.py", "tools/qor_trends.py", "tools/ppa_score.py",
                "plugins/infrastructure/skills/memory-keeper/memory_root.py",
                "plugins/infrastructure/skills/memory-keeper/distill.py"):
        assert (rt / rel).is_file(), f"runtime: {rel}"
    configs = sorted((rt / "plugins/infrastructure/mcp").glob("mcp-*.json"))
    assert [p.name for p in configs] == MCP_CONFIGS
    for cfg in configs:
        text = cfg.read_text()
        assert "/absolute/path/to" not in text, f"{cfg.name}: placeholder left"
        for server in json.loads(text)["mcpServers"].values():
            script = Path(server["args"][0])
            assert script.is_file(), f"{cfg.name}: {script} does not exist"
            if "--wrapper" in server["args"]:
                assert Path(server["args"][server["args"].index("--wrapper") + 1]).is_file()


@pytest.mark.parametrize("impl", ["sh", "mjs"])
def test_memory_mcp_server_starts_from_the_plugin_cache(impl, tmp_path):
    """#161: mcp-memory.py loaded <repo>/tools/experience_search.py, which no plugin
    or cache holds, so the server died with FileNotFoundError outside a checkout."""
    (tmp_path / ".claude").mkdir()
    _install(impl, "claude", tmp_path)
    server = _cache_dir(tmp_path, "chip-design-infrastructure") / "tools" / "mcp-memory.py"
    req = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n'
    out = subprocess.run([sys.executable, str(server)], input=req, cwd=tmp_path,
                         env=_env(tmp_path), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert "query_experiences" in out.stdout, out.stdout + out.stderr


def test_runtime_install_is_idempotent_and_drops_removed_files(tmp_path):
    env = _env(tmp_path)
    resolver = INFRA / "skills" / "memory-keeper" / "memory_root.py"
    run = lambda: subprocess.run([sys.executable, str(resolver), "--init"], env=env,
                                 cwd=tmp_path, check=True, capture_output=True, text=True)
    run()
    stale = _runtime(tmp_path) / "plugins/infrastructure/tools/wrap-retired.sh"
    stale.write_text("#!/bin/sh\n")
    out = run()
    assert "runtime:" in out.stdout and "entries installed" in out.stdout
    assert not stale.exists(), "a wrapper removed upstream lingers in the runtime tree"
    _assert_runtime_tree(tmp_path)


def test_ps1_ships_tools_and_mcp_into_the_cache():
    """install.ps1 cannot run here; check it copies the same directories."""
    text = (REPO_ROOT / "install.ps1").read_text(encoding="utf-8")
    assert 'foreach ($Sub in @("tools", "mcp"))' in text
    assert "memory_root.py\") --init" in text


def test_tool_scripts_are_executable_in_git():
    """mcp-adapter.py runs a wrapper directly, so a wrapper committed without its
    execute bit fails every MCP call with 'permission denied' from a fresh clone."""
    out = subprocess.run(["git", "ls-files", "-s", "plugins/infrastructure/tools"],
                         cwd=REPO_ROOT, capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout:
        pytest.skip("not a git checkout")
    modes = {line.split()[3]: line.split()[0] for line in out.stdout.splitlines()}
    bad = [p for p, m in modes.items() if p.endswith((".sh", ".py")) and m != "100755"]
    assert not bad, f"committed without the execute bit: {bad}"


def test_no_mcp_instruction_names_settings_json():
    """Claude Code reads MCP servers from .mcp.json or `claude mcp add`; a server
    pasted into .claude/settings.json never starts (#161)."""
    paths = [*REPO_ROOT.glob("plugins/*/agents/*.md"), *REPO_ROOT.glob("plugins/*/skills/*/SKILL.md"),
             *(INFRA / "mcp").glob("*.json"), REPO_ROOT / "docs" / "Infrastructure_Setup_Flow.md"]
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            if "settings.json" in line and "mcp" in line.lower():
                assert "does not read" in line or "not from" in line or "never from" in line, \
                    f"{path.relative_to(REPO_ROOT)}: {line.strip()}"


def test_tool_using_agents_resolve_wrappers_outside_a_checkout():
    for path in REPO_ROOT.glob("plugins/*/agents/*.md"):
        text = path.read_text(encoding="utf-8")
        if "wrap-" not in text or path.parent.parent.name in ("compiler", "firmware"):
            continue
        assert "### Wrapper and MCP Location" in text, path.name
        assert "chip-design-agents/digital/runtime/plugins/infrastructure/tools" in text, path.name
