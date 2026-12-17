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
