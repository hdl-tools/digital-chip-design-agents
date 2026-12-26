"""Static contract checks on the orchestrator agent and skill markdown.

These guard wording that orchestrators copy verbatim into the records they write,
so a defect in the template becomes a defect in every run's output.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

AGENT_FILES = sorted(REPO_ROOT.glob("plugins/*/agents/*.md"))
SKILL_FILES = sorted(REPO_ROOT.glob("plugins/*/skills/*/SKILL.md"))
MEMORY_README = REPO_ROOT / "memory" / "README.md"

# A JSON example that hardcodes success. Prose such as `signoff_achieved: true`
# (no JSON quotes) is how the rules describe the success case and is allowed.
HARDCODED_SIGNOFF = re.compile(r'"signoff_achieved"\s*:\s*true')


JSON_FENCE = re.compile(r"```json\r?\n(.*?)```", re.DOTALL)


def _rel(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_agent_files_discovered():
    assert AGENT_FILES, "no agent files found under plugins/*/agents/"


@pytest.mark.parametrize(
    "path", AGENT_FILES + SKILL_FILES + [MEMORY_README], ids=_rel
)
def test_signoff_achieved_not_hardcoded_true(path):
    """distill.py counts sign-off with ``is True``; a template defaulting to true
    records escalated and abandoned runs as successes."""
    lines = [
        f"{_rel(path)}:{n}"
        for n, line in enumerate(_read(path).splitlines(), 1)
        if HARDCODED_SIGNOFF.search(line)
    ]
    assert not lines, f"template hardcodes signoff_achieved true: {lines}"


@pytest.mark.parametrize("path", AGENT_FILES + SKILL_FILES, ids=_rel)
def test_experience_records_are_not_append_only(path):
    """Records are upserted by run_id (memory/README.md). An append per stage or
    per re-run gives one run several records, and distill.py does not dedup."""
    text = _read(path)
    for phrase in ("append one JSON line", "always append"):
        assert phrase not in text, f"{_rel(path)}: append-only wording: {phrase!r}"


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_experience_template_carries_run_id(path):
    templates = [
        block
        for block in JSON_FENCE.findall(_read(path))
        if '"signoff_achieved"' in block
    ]
    for block in templates:
        assert '"run_id"' in block, (
            f"{_rel(path)}: experience template has no run_id to upsert by"
        )


DECISION_ENUM = re.compile(r'"decision"\s*:\s*"([^"]*\|[^"]*)"')


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_decision_enum_lists_every_value_the_agent_writes(path):
    """The checkpoint gate writes decision "await_approval"; the history-entry
    enum the agent copies from must offer it."""
    text = _read(path)
    if 'decision: "await_approval"' not in text:
        pytest.skip("agent has no checkpoint gate")
    enums = DECISION_ENUM.findall(text)
    assert enums, f"{_rel(path)}: no history decision enum found"
    for enum in enums:
        values = [v.strip() for v in enum.split("|")]
        assert "await_approval" in values, (
            f"{_rel(path)}: decision enum {values} omits await_approval"
        )


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_decision_enum_lists_loop_back_for_agents_with_loop_back_rules(path):
    """A FAIL/WARN that a Loop-Back Rules row sends to another stage is recorded as
    decision "loop_back" (see tools/agent_shared_sections.md), not "proceed" — the
    enum every such agent copies from must offer it. Unlike await_approval, this
    condition doesn't depend on the agent declaring the literal value anywhere, since
    the previous gap (#94) was exactly that nothing declared it."""
    text = _read(path)
    if path.parent.parent.name == "meta":
        pytest.skip(
            "pipeline-orchestrator writes history only at signoff_or_escalate's "
            "two terminal branches, never per internal loop-back"
        )
    if "## Loop-Back Rules" not in text:
        pytest.skip("agent has no Loop-Back Rules section")
    enums = DECISION_ENUM.findall(text)
    assert enums, f"{_rel(path)}: no history decision enum found"
    for enum in enums:
        values = [v.strip() for v in enum.split("|")]
        assert "loop_back" in values, (
            f"{_rel(path)}: decision enum {values} omits loop_back"
        )


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_escalation_guidance_goes_in_history_reason(path):
    """Domain orchestrators set pending_approval only at their gates; type
    "escalation" belongs to the pipeline-orchestrator. A rule that puts every
    escalation's guidance in pending_approval.reason implies otherwise."""
    assert "When escalating, `pending_approval.reason` must state" not in _read(path)


SHARED_SECTIONS = REPO_ROOT / "tools" / "agent_shared_sections.md"
PIPELINE_SKILL = (
    REPO_ROOT / "plugins" / "meta" / "skills" / "pipeline-orchestration" / "SKILL.md"
)

FAILURE_CLASSES = frozenset({
    "none", "functional", "timing", "power_area", "coverage_gap",
    "connectivity", "drc_lvs", "tool_error", "input_setup", "tool_missing", "spec_gap",
    "resource_limit",
})
MAPPING_ROW = re.compile(r"^\|\s*`(\w+)`\s*\|\s*`(\w+)`\s*\|", re.M)
MAPPING_HEADING = "Failure Classification & Retry Strategy"


def _retry_mapping(path: Path) -> dict[str, str]:
    return {
        cls: strategy
        for cls, strategy in MAPPING_ROW.findall(_read(path))
        if cls in FAILURE_CLASSES
    }


def test_retry_strategy_mapping_matches_the_authoritative_table():
    """Agents carry the mapping as a shared section so they need not load the
    whole pipeline-orchestration skill (issue #85). That leaves two copies, and
    ``sync_agent_sections.py --check`` compares agents against the shared file,
    never the shared file against the skill that owns the table."""
    skill = _retry_mapping(PIPELINE_SKILL)
    shared = _retry_mapping(SHARED_SECTIONS)
    assert len(skill) == len(FAILURE_CLASSES), (
        f"pipeline-orchestration maps {sorted(skill)}; expected all of {sorted(FAILURE_CLASSES)}"
    )
    assert shared == skill, (
        "shared section has drifted from the authoritative mapping: "
        f"{sorted(set(shared.items()) ^ set(skill.items()))}"
    )


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_retry_strategy_mapping_is_reachable_by_the_agent(path):
    """An agent told to derive ``retry_strategy`` from a mapping must be able to
    reach one: either it carries the table, or it declares the skill holding it.
    Before issue #85, 15 of 16 did neither and inferred the values."""
    text = _read(path)
    if "retry_strategy" not in text:
        pytest.skip("agent does not write retry_strategy")
    carries_table = MAPPING_HEADING in text and len(_retry_mapping(path)) == len(FAILURE_CLASSES)
    frontmatter = text.split("---", 2)[1] if text.startswith("---") else ""
    declares_skill = "pipeline-orchestration" in frontmatter
    assert carries_table or declares_skill, (
        f"{_rel(path)}: derives retry_strategy from a mapping it cannot reach "
        "- it neither carries the table nor declares the pipeline-orchestration skill"
    )
    # Pointing at a skill it does not declare is the defect itself: an agent that
    # carries the table can still send a reader to an unreachable file.
    if not declares_skill:
        assert "pipeline-orchestration skill" not in text, (
            f"{_rel(path)}: refers to the pipeline-orchestration skill without declaring it"
        )


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_long_running_jobs_guidance_present(path):
    """Issue #76: an agent with no guidance for jobs outliving a turn busy-waited on
    its own background build for ~250k tokens and never finished. Every orchestrator
    must carry the shared block's load-bearing clauses, not just its heading."""
    text = _read(path)
    assert "## Long-Running Jobs" in text, (
        f"{_rel(path)}: missing the Long-Running Jobs section"
    )
    for clause in (
        "never busy-poll it",
        "A quiet log is not a hung job",
        "stop and hand it over",
    ):
        assert clause in text, (
            f"{_rel(path)}: Long-Running Jobs section is missing clause {clause!r}"
        )

@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_progress_guard_present_in_stage_gating(path):
    """A loop-back cap bounds how many retries a failure gets, not whether they
    converge: a retry that made things worse, changed nothing, or passed by relaxing
    the constraint or check that failed was stopped only when the cap ran out, and
    three rows are marked `unlimited`. Every orchestrator that carries Stage Gating
    must carry item 7's load-bearing clauses; the pipeline-orchestrator has its own
    divergence check and carries neither."""
    text = _read(path)
    if "## Stage Gating and Escalation" not in text:
        assert path.parent.parent.name == "meta", (
            f"{_rel(path)}: missing the Stage Gating and Escalation section"
        )
        return
    # The block is hard-wrapped; compare with whitespace collapsed so re-wrapping the
    # canonical text does not read as a missing clause.
    flat = " ".join(text.split())
    for clause in (
        "not a number that must be spent",
        "two consecutive iterations",
        "A pass obtained by changing the target is not a pass",
        "`resource_limit` — the cap was not reached",
    ):
        assert clause in flat, (
            f"{_rel(path)}: Stage Gating item 7 is missing clause {clause!r}"
        )


INFRA_SKILL = REPO_ROOT / "plugins" / "infrastructure" / "skills" / "infrastructure" / "SKILL.md"

# A proprietary table data row: | Tool | Command (alt) | `role` | `dialect` | probe |
# Not vendor-anchored -- the table also carries Xilinx/Intel/Microchip/Arm/SEGGER/
# Lauterbach rows, which a Synopsys|Cadence|Mentor|Siemens anchor cannot see.
TABLE_ROW = re.compile(r"^\|(.*)\|\s*$", re.M)

# A domain skill's flat Proprietary bullet, with or without a command:
# "- **Cadence Genus** (`genus`, dialect `cadence`) -- ..." or
# "- **Siemens Aprisa** (dialect `siemens`) -- ...". The parenthetical right after
# the bold name is captured whole; command backticks are pulled out of the part
# before ", dialect" so the dialect value's own backticks are never mistaken for
# a command.
DOMAIN_PROPRIETARY_BULLET = re.compile(r"^- \*\*[^*]+\*\* \(([^)]*)\)", re.M)


def _proprietary_rows(text: str) -> list[list[str]]:
    """Data rows of the infra skill's Proprietary table, as stripped columns.

    Slices from the section heading to the next ``---`` (the same idiom
    ``_module_system_enum``/``_stage_sections`` use for other sections), then
    drops the header and separator row so only `Tool | Command (alt) | role |
    dialect | probe` rows remain.
    """
    section = text.split("### Proprietary (detect only", 1)[1].split("\n---", 1)[0]
    lines = [m.group(1) for m in TABLE_ROW.finditer(section)]
    data_lines = lines[2:]  # drop header + `|---|---|...` separator
    return [[c.strip() for c in line.split("|")] for line in data_lines]


def _domain_proprietary_commands() -> set[str]:
    """Every backticked command a domain skill's Proprietary list names.

    Commandless bullets (no backtick before ", dialect") contribute nothing --
    by decision, a product with no documented command gets no table row.
    """
    commands: set[str] = set()
    for path in SKILL_FILES:
        if path == INFRA_SKILL:
            continue
        text = _read(path)
        if "### Proprietary" not in text:
            continue
        section = text.split("### Proprietary", 1)[1].split("\n### ", 1)[0]
        for paren in DOMAIN_PROPRIETARY_BULLET.findall(section):
            if paren.startswith("dialect"):
                continue  # commandless bullet: "(dialect `synopsys`)", no comma to split on
            before_dialect = paren.split(", dialect", 1)[0]
            commands.update(re.findall(r"`([^`]+)`", before_dialect))
    return commands


def test_proprietary_tools_carry_role_and_dialect():
    """A proprietary tool with no role/dialect is modelled as substitutable with
    every other tool of its kind (issue #82): a command line built for one vendor
    then looks portable to another whose option vocabulary is disjoint. Issue #84
    is the follow-up: 27 of the 34 tools domain skills actually tell agents to use
    had no row at all, so the WARN could never fire for them."""
    text = _read(INFRA_SKILL)
    rows = _proprietary_rows(text)
    assert rows, "no proprietary rows found -- section heading or `---` fence moved"

    all_commands: set[str] = set()
    for cols in rows:
        tool, command_col, role, dialect, probe = cols[:5]
        assert role and role != "-", f"{tool}: proprietary row has no role"
        assert dialect and dialect != "-", f"{tool}: proprietary row has no dialect"
        # Every row states its probe or says UNVERIFIED -- never blank, and never a
        # flag with no provenance, which is how a guessed flag that grabs a license
        # or opens an interactive shell would get in.
        if "UNVERIFIED" in probe:
            assert not probe.startswith("`"), (
                f"{tool}: row is both UNVERIFIED and carries a command"
            )
        else:
            assert probe.startswith("`"), (
                f"{tool}: probe must be a command in backticks, or say UNVERIFIED"
            )
        all_commands.update(re.findall(r"`([^`]+)`", command_col))

    # vcs, xrun and genus were verified first and must never regress to UNVERIFIED.
    for cols in rows:
        command_col, probe = cols[1], cols[4]
        if any(f"`{c}`" in command_col for c in ("vcs", "xrun", "genus")):
            assert "UNVERIFIED" not in probe, f"{command_col}: verified probe expected"

    # Criterion (a): every tool a domain skill tells an agent to use is detectable
    # here, as a primary or an alternate command. This makes the row count
    # self-deriving -- naming a new proprietary tool in a domain skill and
    # forgetting the infra table row fails here instead of drifting unnoticed.
    missing = _domain_proprietary_commands() - all_commands
    assert not missing, (
        f"domain skills name these proprietary commands with no infra table row: {missing}"
    )

    # The schema downstream stages read must carry both fields, or the table above
    # is documentation with no recorded output.
    schema = text.split("## Stage: tool_discovery", 1)[1].split("## Stage: module_discovery", 1)[0]
    for field in ('"role"', '"dialect"'):
        assert field in schema, f"tool_discovery output schema omits {field}"


INFRA_AGENT = (
    REPO_ROOT / "plugins" / "infrastructure" / "agents" / "infrastructure-orchestrator.md"
)

WRAPPER_COUNT = re.compile(
    r"all (\d+) wrappers?\b|(\d+) executable wrapper scripts|"
    r"wrapper scripts with executable bit set \(target: (\d+)\)|"
    r'"wrappers": \{ "expected": (\d+)',
    re.I,
)


def test_stated_wrapper_count_matches_the_tools_directory():
    """The wrapper count is written out in six places across the infrastructure
    skill and agent, and `environment_validation` checks against it. Adding
    `wrap-verilator-lint.sh` (issue #112) without them would have every install
    report one wrapper more than the stage expects."""
    on_disk = len(list((REPO_ROOT / "plugins" / "infrastructure" / "tools").glob("wrap-*.sh")))
    stated = []
    for path in (INFRA_SKILL, INFRA_AGENT):
        for match in WRAPPER_COUNT.finditer(_read(path)):
            stated.append((_rel(path), int(next(g for g in match.groups() if g))))
    assert len(stated) >= 6, f"expected the count in at least 6 places, found {stated}"
    wrong = [s for s in stated if s[1] != on_disk]
    assert not wrong, f"{on_disk} wrap-*.sh on disk, but these say otherwise: {wrong}"


def test_smoke_test_rule_covers_the_wrapper_that_takes_a_binary():
    """Issue #95: `wrapper_deployment` rule 4 assumes `--version` reaches a tool.
    `wrap-verilator-sim.sh` takes a simulation binary instead, so the rule has to
    say what that wrapper returns - a rule that is silent lets the same FAIL mean
    either "broken" or "mis-invoked"."""
    stage = (
        _read(INFRA_SKILL)
        .split("## Stage: wrapper_deployment", 1)[1]
        .split("\n## Stage: ", 1)[0]
    )
    flat = " ".join(stage.split())
    assert "`wrap-verilator-sim.sh` takes a simulation binary" in flat
    assert "never a mis-invocation" in flat


INFRA_TOOLS = REPO_ROOT / "plugins" / "infrastructure" / "tools"
MCP_DIR = REPO_ROOT / "plugins" / "infrastructure" / "mcp"
MCP_CONFIGS = sorted(MCP_DIR.glob("mcp-*.json"))
MCP_SERVER_SCRIPTS = frozenset({"mcp-adapter.py", "mcp-session-adapter.py", "mcp-memory.py"})
# The memory server is optional and is not one of the tool servers the stage counts.
OPTIONAL_MCP_CONFIGS = frozenset({"mcp-memory.json"})
MCP_COUNT = re.compile(
    r"(\d+) tool-server|(\d+) tool servers|"
    r"tool-server snippet files written \(target: (\d+)|"
    r'"snippets_expected": (\d+)|"mcp_target": (\d+)',
    re.I,
)


def _mcp_stage() -> str:
    return (
        _read(INFRA_SKILL)
        .split("## Stage: mcp_configuration", 1)[1]
        .split("\n## Stage: ", 1)[0]
    )


def _mcp_servers():
    """(source, server name, server object) for every MCP server the infrastructure
    skill shows as a template and every config on disk."""
    sources = [
        (f"{_rel(INFRA_SKILL)} json block {n}", json.loads(block))
        for n, block in enumerate(JSON_FENCE.findall(_read(INFRA_SKILL)), 1)
        if '"mcpServers"' in block
    ]
    assert sources, "no mcpServers template found in the infrastructure skill"
    sources += [(_rel(p), json.loads(_read(p))) for p in MCP_CONFIGS]
    for source, doc in sources:
        for name, server in doc["mcpServers"].items():
            yield source, name, server


def test_mcp_configs_run_a_server_script_not_a_wrapper():
    """Issue #117: the `mcp_configuration` template set `command` to `wrap-<tool>.sh`,
    contradicting rule 2 directly above it. A wrapper prints one JSON object and
    exits; it does not speak MCP, so a config copied from the template never
    completes `initialize` - and rule 6 writes it over the working config."""
    for source, name, server in _mcp_servers():
        command = server["command"]
        assert not command.endswith(".sh"), f"{source} {name}: command is a wrapper: {command}"
        assert command == "python3", f"{source} {name}: command is {command!r}, not python3"
        script = server["args"][0].rsplit("/", 1)[-1]
        assert script in MCP_SERVER_SCRIPTS, f"{source} {name}: args[0] runs {script!r}"
        assert (INFRA_TOOLS / script).is_file(), f"{source} {name}: {script} not in tools/"


def test_no_mcp_config_credits_an_installer():
    """Issue #117: `mcp-openroad.json` said `install.sh` copies and path-substitutes
    the template. No installer ever has; the user is left with `/absolute/path/to/`."""
    for path in MCP_CONFIGS:
        for name in ("install.sh", "install.ps1", "install.mjs"):
            assert name not in _read(path), f"{_rel(path)} credits {name} with MCP setup"


def test_stated_mcp_count_matches_the_mcp_directory():
    """Issue #117: `mcp-memory.json` was the eleventh file in `mcp/` while the stage
    named ten, so its path was never resolved and every "10" read as wrong.
    Every config on disk must be named in the stage, and each stated count must
    count the tool servers - the files on disk minus the optional ones."""
    stage = _mcp_stage()
    unnamed = [p.name for p in MCP_CONFIGS if p.name not in stage]
    assert not unnamed, f"mcp_configuration does not name {unnamed}"

    tool_servers = len([p for p in MCP_CONFIGS if p.name not in OPTIONAL_MCP_CONFIGS])
    stated = []
    for path in (INFRA_SKILL, INFRA_AGENT):
        for match in MCP_COUNT.finditer(_read(path)):
            stated.append((_rel(path), int(next(g for g in match.groups() if g))))
    assert len(stated) >= 5, f"expected the count in at least 5 places, found {stated}"
    wrong = [s for s in stated if s[1] != tool_servers]
    assert not wrong, f"{tool_servers} tool-server configs on disk, but these say otherwise: {wrong}"
    # No bare "N MCP config" count may survive that could mean all files on disk.
    for path in (INFRA_SKILL, INFRA_AGENT):
        bare = re.findall(r"\ball (\d+) (?:MCP|snippets)", _read(path))
        assert not bare, f"{_rel(path)}: ambiguous MCP count(s) {bare}"


# A metric bullet under `### QoR Metrics to Evaluate`: "- `name`: ...".
QOR_BULLET = re.compile(r"^- `(\w+)`", re.M)


def _agent_qor_keys(text: str) -> set[str]:
    block = text.split("## Stage Agent Output Format", 1)[1]
    return set(json.loads(JSON_FENCE.search(block).group(1))["qor"])


def test_every_infrastructure_qor_key_is_declared_by_the_stage_that_computes_it():
    """Issue #104: two stages had no QoR section, so `install_scripts_generated` was
    declared nowhere, and `dialect_conflicts` was declared by `tool_discovery`
    although only `environment_validation` rule 7 computes it."""
    stages = _stage_sections(_read(INFRA_SKILL))
    declared: dict[str, str] = {}
    for stage, body in stages.items():
        section = _subsection(body, "### QoR Metrics to Evaluate")
        assert section, f"infrastructure stage {stage} has no QoR Metrics to Evaluate"
        for key in QOR_BULLET.findall(section):
            assert key not in declared, f"{key} declared by both {declared[key]} and {stage}"
            declared[key] = stage

    assert declared["dialect_conflicts"] == "environment_validation"
    assert declared["install_scripts_generated"] == "tool_installation"
    assert _agent_qor_keys(_read(INFRA_AGENT)) == set(declared), (
        "the agent's qor block and the stages' declared metrics differ"
    )
    # A stage returns only the metrics it owns, so none is obliged to invent a value.
    assert "omit" in _flat(_read(INFRA_AGENT).split("## Stage Agent Output Format", 1)[1].split("\n## ", 1)[0])


TOOL_COMMANDS = re.compile(r"^\| `([^`]+)` \|", re.M)
ROOT_VAR_ROW = re.compile(r"^\s+- `([^`]+)` \([^)]*\) → `([A-Z_]+)`", re.M)


def test_modulefile_root_vars_are_keyed_by_command():
    """Issue #103: the table was keyed by product name, so the `LLVM` row could never
    match the `llvm-config` entry and a generated LLVM modulefile omitted LLVM_DIR."""
    stage = _stage_sections(_read(INFRA_SKILL))["tool_installation"]
    commands = set(TOOL_COMMANDS.findall(_subsection(stage, "### Package Name Mapping Table")))
    rows = dict(ROOT_VAR_ROW.findall(stage))
    assert len(rows) >= 4, f"expected the root-var rows keyed by command, found {rows}"
    unknown = set(rows) - commands
    assert not unknown, f"root-var rows keyed by something other than a command: {unknown}"
    assert rows["llvm-config"] == "LLVM_DIR"
    assert "`cocotb-config`" in stage.split("Tool-specific root vars", 1)[1].split("###", 1)[0]


def test_custom_module_system_is_warned_about_tcl_modulefiles():
    """Issue #99: both warnings tested `module_system == "none"` only, so a `custom`
    wrapper - the case least likely to read a TCL-classic modulefile - got none, and
    the `$MODULEPATH` registration was presented as universal."""
    flat = _flat(_stage_sections(_read(INFRA_SKILL))["tool_installation"])
    assert flat.count('module_system == "custom"') >= 2, "both guards must name custom"
    assert "TCL classic" in flat and "module_system_detail" in flat
    assert "site's own documentation" in flat, "custom registration must not reuse $MODULEPATH"


MODULE_SYSTEM_ENUM = frozenset({"tclmod", "custom", "none"})
# Only the enum form matches: `"module_system": null` in the run-state object has no quotes,
# and `module_system: "none"` in prose does not quote the key.
MODULE_SYSTEM_FIELD = re.compile(r'"module_system"\s*:\s*"([^"]*\|[^"]*)"')


def _module_system_enum(path: Path, text: str) -> set[str]:
    enums = MODULE_SYSTEM_FIELD.findall(text)
    assert len(enums) == 1, (
        f"{_rel(path)}: expected exactly one module_system enum, found {enums}"
    )
    return {value.strip() for value in enums[0].split("|")}


def test_module_system_records_a_custom_wrapper_and_a_listing_status():
    """A two-value `tclmod | none` enum forced every site whose `module` is a custom
    shell wrapper to be recorded as classic Environment Modules (issue #87), and an
    empty `tools_via_modules` could not be told apart from a listing that never ran -
    which silently lost the seven tools that host provided only via modules."""
    stage = (
        _read(INFRA_SKILL)
        .split("## Stage: module_discovery", 1)[1]
        .split("## Stage: tool_installation", 1)[0]
    )

    assert _module_system_enum(INFRA_SKILL, stage) == set(MODULE_SYSTEM_ENUM), (
        "module-status.json cannot record a module system that is neither Environment "
        "Modules nor absent"
    )

    # The memory record carries its own copy of the enum and nothing cross-checks it.
    assert _module_system_enum(INFRA_AGENT, _read(INFRA_AGENT)) == set(MODULE_SYSTEM_ENUM), (
        "the orchestrator's memory template has drifted from the skill's enum"
    )

    # Trustworthiness of the listing has to be recorded separately from what is installed,
    # or an unreachable `module` is indistinguishable from a host with no modules.
    assert '"module_listing"' in stage, (
        "module-status.json schema omits module_listing - an empty tools_via_modules is "
        "then unreadable"
    )
    assert "because the listing failed" in stage, (
        "module_discovery no longer states that an empty tools_via_modules may mean the "
        "listing failed rather than that no modules exist"
    )


CRITICAL_PATH_COMMANDS = ("yosys", "verilator", "openroad", "sta")

# "critical-path tool (...)" / "critical tool (...)" -- the parenthesised set a rule enumerates.
CRITICAL_SET = re.compile(r"critical(?:-path)? tools? \(([^)]*)\)")
PRODUCT_NAMES = re.compile(r"Yosys|Verilator|OpenROAD|OpenSTA")

# Open-Source list entries: - **Verilator** (`verilator`) -- ...
OPEN_SOURCE_ENTRY = re.compile(r"^- \*\*[^*]+\*\* \(`([^`]+)`\)", re.M)

# Proprietary table: | Synopsys Formality | `fm_shell` (`formality`) | lec | synopsys | probe |
PRIMARY_COMMAND = re.compile(r"^`([^`]+)`")
MAPPING_KEY = re.compile(r"^\|\s*`([^`]+)`\s*\|", re.M)


def _loop_back_rows(text: str) -> list[str]:
    block = text.split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    return [line for line in block.splitlines() if line.startswith("- ")]


def test_critical_path_tools_are_keyed_by_command():
    """`tool-status.json` keys entries by command, and OpenSTA's command is `sta`
    (issue #92). A rule naming the product matches no entry and concludes the tool
    is absent from the table, not that it is missing -- a silent pass on a FAIL
    gate. Issue #86 is the companion: the loop-back that gate used could never
    change a tool's status, because `tool_installation` never runs installs."""
    skill = _read(INFRA_SKILL)
    agent = _read(INFRA_AGENT)

    # 1. No enumerated critical-path set may name a product. This is the assertion
    #    that would have caught the third site, added by the #87 fix.
    for found in CRITICAL_SET.findall(skill):
        assert not PRODUCT_NAMES.search(found), (
            f"critical-path set names a product rather than a command: ({found}) -- "
            "tool-status.json has no entry keyed 'OpenSTA'"
        )

    # 2. The commands are grounded in the authoritative Open-Source list, so the set
    #    cannot drift from the table it is supposed to key against.
    listed = set(OPEN_SOURCE_ENTRY.findall(skill))
    for command in CRITICAL_PATH_COMMANDS:
        assert command in listed, (
            f"critical-path command {command!r} is not listed as a command in the "
            "Open-Source tool table"
        )

    # 3. No loop-back row may route a missing critical tool back to tool_installation:
    #    that stage only generates install scripts and never executes them, so the
    #    condition cannot change and the cap is spent on identical checks (issue #86).
    #    Matched on the closing paren so MISSING_LOAD_MODULE rows are not caught, and
    #    on the row's target rather than its prose -- an escalation row may legitimately
    #    name the stage while explaining why looping back to it cannot work.
    for row in _loop_back_rows(agent):
        if "critical tool MISSING)" in row and "\u2192" in row:
            target = row.split("\u2192", 1)[1].strip()
            assert not target.startswith("tool_installation"), (
                "loop-back routes a missing critical tool to tool_installation, which "
                f"never installs anything, so the loop cannot succeed: {row.strip()!r}"
            )

    # 4. Every proprietary tool's module-mapping row is keyed on its primary command.
    #    Formality's was keyed on the legacy `formality` while #82 made `fm_shell`
    #    primary, so the module upgrade silently skipped it on a modern install.
    stage = skill.split("## Stage: module_discovery", 1)[1].split(
        "## Stage: tool_installation", 1
    )[0]
    table = stage.split("#### Module-to-tool mapping table", 1)[1].split("#### Rules", 1)[0]
    mapping_keys = set(MAPPING_KEY.findall(table))
    for cols in _proprietary_rows(skill):
        primary_match = PRIMARY_COMMAND.match(cols[1])
        if not primary_match:
            continue  # UNVERIFIED, commandless row -- nothing to key a mapping on
        primary = primary_match.group(1)
        assert primary in mapping_keys, (
            f"proprietary primary command {primary!r} has no module-mapping row keyed "
            "on it, so module_discovery cannot upgrade its tool-status entry"
        )


FORMAL_AGENT = REPO_ROOT / "plugins" / "formal" / "agents" / "formal-orchestrator.md"


def test_lec_mismatch_escalates_instead_of_looping_back_to_lec_run():
    """lec_run compares an RTL/golden model against a netlist produced by synthesis,
    a stage it never invokes. Looping an unmatched-points mismatch back to lec_run
    (issue #102, the same unwinnable-loop-back defect as #86) re-runs the same
    comparison against the same unchanged netlist and reproduces the mismatch
    deterministically, burning the cap before escalating. The row must escalate
    immediately instead."""
    agent = _read(FORMAL_AGENT)
    for row in _loop_back_rows(agent):
        if "lec_run: unmatched points" in row:
            assert "escalate" in row, (
                f"lec_run unmatched-points row does not escalate: {row.strip()!r}"
            )
            target = row.split("→", 1)[1].strip() if "→" in row else ""
            assert not target.startswith("lec_run"), (
                "lec_run unmatched-points row loops back to lec_run, which cannot "
                f"regenerate the netlist: {row.strip()!r}"
            )
            return
    pytest.fail("lec_run: unmatched points row not found in Loop-Back Rules")


KNOWLEDGE_FILES = sorted(REPO_ROOT.glob("memory/*/knowledge.md"))
RTL_SKILL = REPO_ROOT / "plugins" / "rtl-design" / "skills" / "rtl-design" / "SKILL.md"

# A backticked command line that invokes slang, e.g. `slang -Weverything top.sv`.
# Prose that names a flag on its own (`--lint-only`) is how the rules forbid it and
# is allowed; only a slang command carrying the flag is a recommendation to run it.
SLANG_COMMAND = re.compile(r"`(slang\s[^`]*)`")
SLANG_BAD_FLAGS = ("--lint-only", "-Wall")

# Orchestrators that write, modify or generate synthesisable RTL (issue #107).
RTL_AUTHORING_AGENTS = frozenset({"rtl-design", "fpga", "soc", "memory-ip", "hls"})


@pytest.mark.parametrize(
    "path",
    AGENT_FILES + SKILL_FILES + KNOWLEDGE_FILES + [SHARED_SECTIONS],
    ids=_rel,
)
def test_slang_is_never_invoked_with_lint_only_or_wall(path):
    """Issue #107: `slang --lint-only` skips elaboration and silently drops
    inferred-latch and multiple-driver diagnostics, both ERROR level in lint_check,
    so a latch reports as clean. `-Wall` is not a slang option at all. Neither may
    appear in a slang command an agent could copy."""
    offenders = [
        f"{_rel(path)}:{n}: {cmd}"
        for n, line in enumerate(_read(path).splitlines(), 1)
        for cmd in SLANG_COMMAND.findall(line)
        if any(flag in cmd.split() for flag in SLANG_BAD_FLAGS)
    ]
    assert not offenders, f"slang command uses a flag that hides errors: {offenders}"


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_rtl_lint_gate_present_in_rtl_authoring_agents(path):
    """Issue #107: only rtl-design loads the rtl-design skill, so the other
    orchestrators that touch RTL had no lint rules of their own. Each must carry the
    shared gate's load-bearing clauses, not just its heading; orchestrators that
    author no RTL must not carry it."""
    text = _read(path)
    domain = path.parent.parent.name
    if domain not in RTL_AUTHORING_AGENTS:
        assert "## RTL Lint Gate" not in text, (
            f"{_rel(path)}: carries the RTL Lint Gate but authors no RTL"
        )
        return
    assert "## RTL Lint Gate" in text, f"{_rel(path)}: missing the RTL Lint Gate section"
    for clause in (
        "slang -Weverything --ignore-unknown-modules",
        "Never pass `--lint-only`",
        "`UNVERIFIED`",
        "intent drift",
    ):
        assert clause in text, (
            f"{_rel(path)}: RTL Lint Gate section is missing clause {clause!r}"
        )


def test_rtl_design_rules_do_not_contradict_safe_fsm_recovery():
    """Issue #107: Synthesis Safety told agents to use `unique case` in place of
    casez/casex, which cannot coexist with the `default` recovery arm an FSM needs
    (slang -Wcase-redundant-default), and forbade every `initial` block, including
    the guarded parameter assertion that stops an illegal configuration from
    elaborating. The amended rules must not regress to either."""
    text = _read(RTL_SKILL)
    assert "Use `unique case` with explicit don't-cares" not in text, (
        "rtl-design mandates `unique case` again"
    )
    assert "2. No initial blocks in ASIC RTL" not in text, (
        "rtl-design forbids every `initial` block again, including guarded "
        "parameter assertions"
    )
    for clause in ("-Wcase-redundant-default", "synthesis translate_off", "$fatal"):
        assert clause in text, f"rtl-design Synthesis Safety is missing {clause!r}"


FORMAL_SKILL = (
    REPO_ROOT / "plugins" / "formal" / "skills" / "formal-verification" / "SKILL.md"
)
RTL_AGENT = REPO_ROOT / "plugins" / "rtl-design" / "agents" / "rtl-design-orchestrator.md"
DFT_AGENT = REPO_ROOT / "plugins" / "dft" / "agents" / "dft-orchestrator.md"
VERIFICATION_AGENT = (
    REPO_ROOT / "plugins" / "verification" / "agents" / "verification-orchestrator.md"
)


def test_formal_skill_hands_rtl_bugs_to_the_rtl_flow():
    """The formal agent writes a fix_request for an RTL bug and never edits RTL, but
    the skill told the reader to "fix RTL → re-run FPV". An IDE that loads skills
    without agents (Copilot, Codex) got only the skill, so formal edited RTL itself
    with none of the RTL lint rules behind it."""
    text = _read(FORMAL_SKILL)
    for phrase in ("fix RTL → re-run FPV", "fix RTL or assumption"):
        assert phrase not in text, (
            f"formal skill tells the formal flow to edit RTL itself: {phrase!r}"
        )
    assert "fix_request" in text, "formal skill does not name the fix_request hand-off"


def test_scan_drc_design_fault_escalates_instead_of_retrying_insertion():
    """A Scan DRC error caused by the incoming design (generated clock, uncontrollable
    async reset, latch, combinational loop) is not changed by re-running scan
    insertion. The single `DRC errors > 0 → scan_insertion (max 3×)` row spent three
    insertion runs on it before escalating — the unwinnable loop-back of #86/#102."""
    rows = _loop_back_rows(_read(DFT_AGENT))
    design_rows = [r for r in rows if "caused by the design" in r]
    assert design_rows, "no Loop-Back Rules row for a Scan DRC error caused by the design"
    for row in design_rows:
        target = row.split("→", 1)[1].strip() if "→" in row else ""
        assert target.startswith("escalate"), (
            f"design-caused Scan DRC row does not escalate: {row.strip()!r}"
        )
    for row in rows:
        if row.startswith("- scan_insertion FAIL") and "→" in row:
            target = row.split("→", 1)[1].strip()
            if target.startswith("scan_insertion"):
                assert "repairable by insertion" in row, (
                    "a scan_insertion retry row is not limited to errors insertion "
                    f"can repair: {row.strip()!r}"
                )


def test_rtl_unverified_handoff_has_a_producer_and_consumers():
    """rtl-design labels conclusions no tool proved `UNVERIFIED`. Unless the list is
    written to design_state and read downstream, the label is where the claim stops:
    formal and verification never learn which claims were left for them."""
    assert "Unverified-claims list" in _read(RTL_SKILL), (
        "rtl-design rtl_signoff no longer outputs the unverified-claims list"
    )
    assert '"unverified"' in _read(RTL_AGENT), (
        "rtl-design-orchestrator does not write rtl.unverified to design_state"
    )
    for agent in (FORMAL_AGENT, VERIFICATION_AGENT):
        assert "rtl.unverified[]" in _read(agent), (
            f"{_rel(agent)}: does not read the RTL unverified-claims hand-off"
        )


@pytest.mark.parametrize("path", AGENT_FILES + SKILL_FILES, ids=_rel)
def test_suspected_rtl_schema_carries_basis(path):
    """A fix_request's `suspected_rtl` is routed to directly by the RTL orchestrator.
    Without `basis`, a location guessed from a symptom is indistinguishable from one
    traced in a waveform, and a misdiagnosed location is the usual cause of a loop
    that reaches the iteration cap."""
    for block in JSON_FENCE.findall(_read(path)):
        if '"suspected_rtl": {' in block:
            assert '"basis"' in block, (
                f"{_rel(path)}: fix_request schema shows suspected_rtl without basis"
            )


def test_rtl_design_scopes_out_testbenches():
    """The Copilot adapter applies rtl-design to every `**/*.sv`, testbenches
    included. The exemption lived only in the agents' shared RTL Lint Gate, so an
    IDE loading the skill alone applied the synthesis rules to testbench code."""
    text = _read(RTL_SKILL)
    assert "Testbenches (`*_tb.sv`, `tb_*.sv`" in text, (
        "rtl-design skill does not scope testbenches out of the RTL rules"
    )


# --- issue #83: a lint failure caused by the input set is not an RTL defect ----
# A stale generated header tree listed first on the include path produced
# duplicate-declaration and undeclared-identifier fatals. The single
# `lint_check FAIL -> rtl_coding` row sent that to the stage that edits RTL, where
# the plausible "fix" deletes a real port.

SCHEMA = REPO_ROOT / "docs" / "design_state.schema.json"
RTL_FLOW_DOC = REPO_ROOT / "docs" / "RTL_Design_Flow.md"
RTL_KNOWLEDGE = REPO_ROOT / "memory" / "rtl-design" / "knowledge.md"
ENUM_LINE = re.compile(r'"failure_class": "(none \|[^"]*)"')


def _flat(text: str) -> str:
    return " ".join(text.split())


def _stage_sequence(text: str) -> list[str]:
    line = text.split("## Stage Sequence", 1)[1].strip().splitlines()[0]
    return [stage.strip() for stage in line.split("→")]


def test_input_setup_always_escalates():
    """A wrong input set reproduces verbatim on a retry, and the artifact was never
    evaluated: the class must map to escalate everywhere the mapping is written,
    and the schema must reject any other pairing."""
    import json

    assert _retry_mapping(PIPELINE_SKILL)["input_setup"] == "escalate"
    assert _retry_mapping(SHARED_SECTIONS)["input_setup"] == "escalate"

    schema = json.loads(_read(SCHEMA))
    assert "input_setup" in schema["$defs"]["historyFailureClass"]["enum"]
    rows = {
        rule["if"]["properties"]["failure_class"]["const"]:
            rule["then"]["properties"]["retry_strategy"]["const"]
        for rule in schema["$defs"]["historyEntry"]["allOf"]
    }
    assert rows["input_setup"] == "escalate"
    assert set(rows) == set(FAILURE_CLASSES), "schema map and FAILURE_CLASSES differ"

    decision_table = _read(PIPELINE_SKILL).split(
        "### Programmatic branching on standardized history[] fields", 1
    )[1]
    row = next(
        (line for line in decision_table.splitlines() if "`input_setup`" in line), ""
    )
    assert "never re-dispatch" in row and "never open a `fix_request`" in row, (
        "pipeline decision table has no input_setup row that forbids a retry"
    )


def test_no_loop_back_row_overrides_input_setup():
    """The shared section says a Loop-Back Rules row with iterations left is not
    overridden by a mapped `escalate`. Left unqualified, that sentence sends
    `input_setup` straight back down the row it was created to bypass."""
    flat = _flat(_read(SHARED_SECTIONS))
    assert "`input_setup` and `tool_missing` are the classes that do the same: no Loop-Back Rules row overrides them" in flat
    assert "the tool ran correctly on the wrong inputs" in flat


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_failure_class_enum_lists_input_setup(path):
    """The enum strings are hand-written in every agent, outside the synced blocks.
    An agent copies its `failure_class` from them, so a value missing here is a value
    that agent cannot record."""
    enums = ENUM_LINE.findall(_read(path))
    assert enums, f"{_rel(path)}: no failure_class enum found"
    for enum in enums:
        values = {v.strip() for v in enum.split("|")}
        assert values == set(FAILURE_CLASSES), (
            f"{_rel(path)}: failure_class enum differs from the mapping table: "
            f"{sorted(values ^ set(FAILURE_CLASSES))}"
        )


_CLASS_ALTERNATION = "|".join(sorted(FAILURE_CLASSES - {"none"}, key=len, reverse=True))
ROW_NAMES_A_CLASS = re.compile(
    r"`(?:" + _CLASS_ALTERNATION + r")`|\"(?:" + _CLASS_ALTERNATION + r"):"
)


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_every_fail_or_warn_loop_back_row_names_a_failure_class(path):
    """Issue #93: a Loop-Back Rules row sends a FAIL/WARN to another stage, but
    only 3 of 88 rows across the agents named the `failure_class` the resulting
    `history[]` entry must carry -- every other row left it to be inferred from
    the condition prose at record time. Skip `meta` (no Loop-Back Rules section,
    per test_decision_enum_lists_loop_back_for_agents_with_loop_back_rules) and any
    row whose target is `proceed`: those WARNs never block sign-off and produce no
    escalation to classify."""
    text = _read(path)
    if path.parent.parent.name == "meta":
        pytest.skip("pipeline-orchestrator has no Loop-Back Rules section")
    if "## Loop-Back Rules" not in text:
        pytest.skip("agent has no Loop-Back Rules section")
    for row in _loop_back_rows(text):
        condition = row.split("→", 1)[0] if "→" in row else row
        if "FAIL" not in condition and "WARN" not in condition:
            continue
        target = row.split("→", 1)[1].strip() if "→" in row else ""
        if target.startswith("proceed"):
            continue
        assert ROW_NAMES_A_CLASS.search(row), (
            f"{_rel(path)}: FAIL/WARN row names no failure_class: {row.strip()!r}"
        )


def test_rtl_design_checks_its_inputs_before_linting_them():
    text = _read(RTL_AGENT)
    stages = _stage_sequence(text)
    assert stages.index("rtl_coding") + 1 == stages.index("design_input_check")
    assert stages.index("design_input_check") + 1 == stages.index("lint_check")

    rows = _loop_back_rows(text)
    input_rows = [r for r in rows if r.startswith("- design_input_check FAIL")]
    assert input_rows, "no Loop-Back Rules row for design_input_check FAIL"
    # Issue #127: a module this run added but did not register in a tool's source
    # list is the run's own omission. Its fix is a list edit, never an RTL edit.
    registration = [r for r in input_rows if "registration only" in r]
    assert len(registration) == 1, "no design_input_check row for an unregistered module"
    assert "edit no RTL" in registration[0] and "max 1×" in registration[0]
    for row in (r for r in input_rows if r not in registration):
        target = row.split("→", 1)[1].strip()
        assert target.startswith("escalate") and "input_setup" in target, (
            f"design_input_check FAIL does not escalate as input_setup: {row.strip()!r}"
        )

    # A lint run whose rule check did not complete is not evidence about the RTL. It
    # reaches rtl_coding only as a parse error in RTL this run wrote, with the input
    # set already checked, and never as `functional`.
    aborted = [r for r in rows if r.startswith("- lint_check FAIL") and "did not complete" in r]
    assert len(aborted) == 2, f"expected two aborted-lint rows, found {aborted}"
    for row in aborted:
        condition, target = (part.strip() for part in row.split("→", 1))
        if target.startswith("rtl_coding"):
            assert "RTL this run wrote" in condition and "design_input_check PASS" in condition
            assert "never `functional`" in target
        else:
            assert target.startswith("escalate") and "input_setup" in target

    completed = [
        r for r in rows
        if r.startswith("- lint_check FAIL")
        and "did not complete" not in r
        and "front-end check" not in r
    ]
    assert len(completed) == 1 and "rule check completed" in completed[0], (
        "the plain lint_check row must say it applies to a completed rule check"
    )

    flat = _flat(text)
    assert "edit no `.v`/`.sv` file" in flat
    assert "Never delete a port, signal or declaration" in flat


def test_rtl_skill_defines_the_input_check_and_aborted_run_rules():
    text = _read(RTL_SKILL)
    stage = text.split("## Stage: design_input_check", 1)[1].split("\n## Stage: ", 1)[0]
    assert text.index("## Stage: rtl_coding") < text.index("## Stage: design_input_check") \
        < text.index("## Stage: lint_check")
    flat = _flat(stage)
    for clause in (
        "first-match-wins",
        "is an **ERROR**, not a warning",
        "check_design_inputs.py",
        '"input_setup"',
        "Never loop back to `rtl_coding`",
    ):
        assert clause in flat, f"design_input_check stage is missing clause {clause!r}"
    for heading in ("### Domain Rules", "### QoR Metrics to Evaluate", "### Output Required"):
        assert heading in stage, f"design_input_check stage has no {heading!r}"

    lint = _flat(text.split("## Stage: lint_check", 1)[1].split("\n## Stage: ", 1)[0])
    for clause in (
        "ran **zero** rules",
        "never `0`",
        "not evidence about the RTL",
        "never classified `functional`",
        "duplicate-declaration **and** undeclared-identifier",
        'non-zero exit is not "lint failed"',
    ):
        assert clause in lint, f"lint_check is missing clause {clause!r}"

    script = RTL_SKILL.parent / "check_design_inputs.py"
    assert script.is_file(), "the skill names check_design_inputs.py but does not ship it"


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_rtl_lint_gate_covers_an_aborted_run(path):
    """soc, fpga, hls and memory-ip lint RTL without loading the rtl-design skill, so
    the aborted-run rule has to reach them through the shared gate."""
    if path.parent.parent.name not in RTL_AUTHORING_AGENTS:
        return
    flat = _flat(_read(path))
    for clause in (
        "An aborted run is not a lint result",
        "zero rules ran",
        "first-match-wins",
        "Record `input_setup`, edit no RTL",
    ):
        assert clause in flat, f"{_rel(path)}: RTL Lint Gate is missing clause {clause!r}"


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_rtl_lint_gate_reaches_the_converted_file_and_every_source_list(path):
    """Issues #126 and #127. Verilator, slang and the simulator all read the
    SystemVerilog; none reads sv2v output or the PD source list. A part-select on a
    function-call result and a module missing from one list both pass every gate the
    agent ran and break the netlist. And the stub carve-out pre-labelled the second
    one's only lint symptom as informational."""
    if path.parent.parent.name not in RTL_AUTHORING_AGENTS:
        return
    flat = _flat(_read(path))
    for clause in (
        "Lint does not prove the downstream front-end accepts the RTL",
        "hierarchy -check",
        "`f(x)[N-1:0]`",
        "never in the converted file",
        "A new module is not integrated until every tool's source list can see it",
        "--rtl-dir",
        "A stub is benign only if you can name that",
        "is not a stub: it is a missing filelist entry",
    ):
        assert clause in flat, f"{_rel(path)}: RTL Lint Gate is missing clause {clause!r}"


IDE_GUARD_FILES = [
    REPO_ROOT / "ides" / "codex" / "AGENTS.md",
    REPO_ROOT / "ides" / "gemini" / "gemini-header.md",
    REPO_ROOT / "ides" / "copilot" / ".github" / "copilot-instructions.md",
]


@pytest.mark.parametrize("path", AGENT_FILES + IDE_GUARD_FILES, ids=_rel)
def test_reporting_obliges_the_gates_a_change_triggers(path):
    """Issue #128: item 1 bound only "every gate named in the task", so fixing the
    one CI step that failed and pushing was compliant, and the next step failed on
    the next run. A file that lands in a path-filtered job's directory is covered by
    that job whether or not the task named it."""
    flat = _flat(_read(path))
    if path in IDE_GUARD_FILES:
        clauses = ("workflow path filters", "not only the step that last failed")
    else:
        clauses = (
            "Run the gates your change triggers, not only the gates you were asked about",
            "path filters, do not guess",
            "run every step of each locally",
            "even if the task never named that job",
        )
    for clause in clauses:
        assert clause in flat, f"{_rel(path)}: missing triggered-gates clause {clause!r}"


@pytest.mark.parametrize("path", AGENT_FILES + IDE_GUARD_FILES, ids=_rel)
def test_hand_off_is_written_whatever_the_outcome(path):
    """Issue #129: the hand-off was produced only by the sign-off stage, so a run
    that honestly withheld signoff handed downstream nothing, and the next domain
    read the absent key as "not reported"."""
    flat = _flat(_read(path))
    if path in IDE_GUARD_FILES:
        clauses = ("Whenever you stop, with or without signoff",)
    else:
        clauses = (
            "Hand off what you established, whatever the outcome",
            "On every termination path",
            "never carried over from an earlier run as if measured",
            "Build a hand-off list in the stage that produces each entry",
            "Withholding signoff (item 7) never means withholding the hand-off",
        )
    for clause in clauses:
        assert clause in flat, f"{_rel(path)}: missing hand-off clause {clause!r}"


def test_rtl_unverified_claims_accumulate_before_signoff():
    """Issue #129: `rtl.unverified[]` was an Output Required of `rtl_signoff` only.
    Each stage that reaches a conclusion without a tool run now appends to it, and a
    CDC stage with no tool turns every reasoned crossing into a claim."""
    skill = _read(RTL_SKILL)
    for stage in ("rtl_coding", "lint_check", "cdc_rdc_analysis"):
        body = skill.split(f"## Stage: {stage}", 1)[1].split("\n## Stage: ", 1)[0]
        assert "Unverified-claims entries" in body, f"{stage} does not append unverified claims"
    cdc = _flat(skill.split("## Stage: cdc_rdc_analysis", 1)[1].split("\n## Stage: ", 1)[0])
    assert "No CDC tool available: the stage is NOT RUN, not PASS" in cdc
    assert "handed off on every termination path" in _flat(skill)

    agent = _flat(_read(RTL_AGENT))
    for clause in (
        "Write it on every termination path",
        "`rtl.files[]` is the block's complete current file set",
        "`true` only when measured clean in this run",
    ):
        assert clause in agent, f"rtl-design-orchestrator is missing {clause!r}"


def test_fix_request_gate_covers_every_gate_the_edit_affects():
    """Issue #128: Behaviour Rule 10 closed a fix_request on `lint_check` alone, so a
    repair that broke a synchroniser or a timed path was marked fixed."""
    rule = next(
        line for line in _read(RTL_AGENT).splitlines() if line.startswith("10. Fix-request gate")
    )
    for clause in (
        "every gate the edit could affect",
        "re-run `cdc_rdc_analysis`",
        "`synth_check`",
        "front-end check",
        "reported NOT RUN with the reason",
    ):
        assert clause in rule, f"Behaviour Rule 10 is missing {clause!r}"


def test_frontend_and_black_box_failures_have_a_route():
    """Issue #126: a yosys syntax error in synth_check had no Loop-Back row, so it had
    no classified route back to the stage that wrote the construct. Issue #127:
    synthesis checked for black boxes but had no row for one either."""
    rtl_rows = _loop_back_rows(_read(RTL_AGENT))
    parse = [r for r in rtl_rows if r.startswith("- synth_check FAIL (parse")]
    assert parse and parse[0].split("→", 1)[1].strip().startswith("rtl_coding")
    assert any(r.startswith("- lint_check FAIL (front-end check") for r in rtl_rows)

    synth_agent = REPO_ROOT / "plugins" / "synthesis" / "agents" / "synthesis-orchestrator.md"
    black_box = [r for r in _loop_back_rows(_read(synth_agent)) if "black box" in r]
    assert len(black_box) == 2, "synthesis needs a first-party and a missing-view black-box row"
    for row in black_box:
        assert row.split("→", 1)[1].strip().startswith("escalate") and "input_setup" in row

    knowledge = _flat(_read(RTL_KNOWLEDGE))
    assert "iverilog -Wall out.v" not in knowledge, "knowledge still parses sv2v output with iverilog"
    assert "a Surelog-fronted synth_check passes RTL that breaks PD" in knowledge


def test_rtl_flow_doc_and_knowledge_follow_the_agent():
    """The flow doc's shared-state object names the new stage (its stage sequence is
    checked for every flow doc below), and the knowledge file is read before the
    first stage - the cheapest place to stop the misroute."""
    assert '"design_input_check"' in _read(RTL_FLOW_DOC)

    knowledge = _flat(_read(RTL_KNOWLEDGE))
    for clause in ("first-match-wins", "zero rules ran", "user-override"):
        assert clause in knowledge, f"rtl-design knowledge.md is missing {clause!r}"


# --- issue #118: flow docs point at the agent instead of restating its rules ----
# Each docs/*Flow*.md restated its orchestrator's loop-back rules in a table and a
# system-prompt block. The agents were corrected (#86, #102, #113, #83) and the
# docs were not, so 8 of 13 disagreed - three describing loop-backs the agent
# escalates instead. The agent file is the one copy; the docs link to it.

FLOW_DOCS = {
    "Architecture_Evaluation_Flow.md": "architecture/agents/architecture-orchestrator.md",
    "Compiler_Toolchain_Flow.md": "compiler/agents/compiler-orchestrator.md",
    "DFT_Flow.md": "dft/agents/dft-orchestrator.md",
    "Embedded_Firmware_Flow.md": "firmware/agents/firmware-orchestrator.md",
    "Formal_Verification_Flow.md": "formal/agents/formal-orchestrator.md",
    "FPGA_Emulation_Flow.md": "fpga/agents/fpga-orchestrator.md",
    "Functional_Verification_Flow.md": "verification/agents/verification-orchestrator.md",
    "HLS_Flow.md": "hls/agents/hls-orchestrator.md",
    "Infrastructure_Setup_Flow.md": "infrastructure/agents/infrastructure-orchestrator.md",
    "Logic_Synthesis_Flow.md": "synthesis/agents/synthesis-orchestrator.md",
    "Memory_IP_Design_Flow.md": "memory-ip/agents/memory-ip-orchestrator.md",
    "PD_Flow_Architecture.md": "pd/agents/physical-design-orchestrator.md",
    "RTL_Design_Flow.md": "rtl-design/agents/rtl-design-orchestrator.md",
    "SoC_IP_Integration_Flow.md": "soc/agents/soc-integration-orchestrator.md",
    "STA_Flow.md": "sta/agents/sta-orchestrator.md",
}
# A restated rule, in any of the forms the docs used.
RESTATED_RULES = re.compile(
    r"LOOP-BACK RULES:|^#+ .*Loop-Back Rules|\|\s*Loops? back to\s*\||"
    r"^## Failure Escalation|loop back to|→ back to",
    re.I | re.M,
)


def test_every_flow_doc_is_mapped_to_its_agent():
    on_disk = {p.name for p in (REPO_ROOT / "docs").glob("*Flow*.md")}
    assert on_disk == set(FLOW_DOCS), f"unmapped or missing flow docs: {on_disk ^ set(FLOW_DOCS)}"


@pytest.mark.parametrize("doc", sorted(FLOW_DOCS))
def test_flow_docs_do_not_restate_loop_back_rules(doc):
    text = _read(REPO_ROOT / "docs" / doc)
    restated = [m.group(0) for m in RESTATED_RULES.finditer(text)]
    assert not restated, f"docs/{doc} restates loop-back rules: {restated}"

    agent = REPO_ROOT / "plugins" / FLOW_DOCS[doc]
    assert f"](../plugins/{FLOW_DOCS[doc]})" in text, f"docs/{doc} does not link to {_rel(agent)}"
    assert "## Loop-Back Rules" in _read(agent), f"{_rel(agent)} has no Loop-Back Rules"


@pytest.mark.parametrize("doc", sorted(FLOW_DOCS))
def test_flow_doc_stage_sequence_matches_the_agent(doc):
    text = _read(REPO_ROOT / "docs" / doc)
    section = re.split(r"^#+ (?:\d+\. )?Stage Sequence\s*$", text, maxsplit=1, flags=re.M)
    assert len(section) == 2, f"docs/{doc} has no Stage Sequence heading"
    line = next(l for l in section[1].splitlines() if "→" in l)
    doc_stages = [stage.strip() for stage in line.split("→")]
    agent = _read(REPO_ROOT / "plugins" / FLOW_DOCS[doc])
    assert doc_stages == _stage_sequence(agent)


# A `.json` artifact a stage promises to produce.
JSON_ARTIFACT = re.compile(r"`([A-Za-z0-9_.-]+\.json)`")
# Per-tool fields that live in tool-status.json; a second artifact restating them
# becomes a second source of truth for the same facts.
TOOL_STATUS_FIELDS = ('"status"', '"version"', '"command"', '"module_names"', '"versions_available"')


def _stage_sections(text: str) -> dict[str, str]:
    """Map stage name -> that stage's body."""
    parts = re.split(r"^## Stage: (\w+)\s*$", text, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def _subsection(body: str, heading: str) -> str:
    if heading not in body:
        return ""
    return re.split(r"^#{3,4} ", body.split(heading, 1)[1], maxsplit=1, flags=re.M)[0]


def _promised_artifacts(body: str) -> set[str]:
    """.json artifacts on the Output Required bullet list -- not every artifact its
    explanatory prose happens to name."""
    bullets = [
        line for line in _subsection(body, "### Output Required").splitlines()
        if line.startswith("- ")
    ]
    return set(JSON_ARTIFACT.findall("\n".join(bullets)))


def test_environment_validation_artifacts_are_defined():
    """`tool-manifest.json` was specified once and the spec was deleted (issue #91),
    leaving five references to a file with no schema and no creator -- so independent
    runs invented incompatible shapes. Rule 2 also compared against it, which is that
    same stage's output, and re-detected Python packages by a method `tool_discovery`
    does not use (issue #90)."""
    skill = _read(INFRA_SKILL)
    stages = _stage_sections(skill)
    assert "environment_validation" in stages, "stage headings changed"

    # 1. Every .json artifact a stage promises must have a definition in the skill, and
    #    that definition must be followed by a schema. This is what f1124c5 broke.
    for stage, body in stages.items():
        for artifact in _promised_artifacts(body):
            markers = [f"`{artifact}` schema", f"`{artifact}` is a"]
            found = [m for m in markers if m in skill]
            assert found, (
                f"{stage} promises {artifact} but the skill never defines it -- a reference "
                "can outlive its spec, which is how two runs invented two shapes"
            )
            after = skill.split(found[0], 1)[1].split("\n## ", 1)[0]
            assert "```json" in after, f"{artifact} is named as defined but carries no schema"

    # 2. No rule may compare against an artifact its own stage produces: on any run there
    #    is nothing to compare against. A line that forbids it is not a violation.
    for stage, body in stages.items():
        produced = _promised_artifacts(body)
        # Collapse newlines: the rules wrap, so a negation can sit on the line above
        # the match. A sentence forbidding the comparison is not a violation of it.
        rules = " ".join(_subsection(body, "### Domain Rules").split())
        for artifact in produced:
            needle = f"against `{artifact}`"
            for match in re.finditer(re.escape(needle), rules):
                preceding = rules[max(0, match.start() - 40):match.start()].lower()
                if "never" in preceding or "not " in preceding:
                    continue
                raise AssertionError(
                    f"{stage} rule compares against its own output {artifact}: "
                    f"...{rules[max(0, match.start() - 60):match.end() + 40]}..."
                )

    # 3. environment_validation rule 2 may not forbid a fallback that tool_discovery
    #    rule 3 performs -- two stages detecting one tool by different methods disagree
    #    on real installs, silently.
    rule_2 = re.split(
        r"^3\. ", _subsection(stages["environment_validation"], "### Domain Rules")
        .split("2. Re-run tool presence checks", 1)[1], maxsplit=1, flags=re.M
    )[0]
    assert "fall back to" in stages["tool_discovery"], "tool_discovery lost its fallback chain"
    assert "do not fall back" not in rule_2.lower(), (
        "rule 2 forbids a PATH fallback that tool_discovery rule 3 performs"
    )

    # 4. The manifest must not restate per-tool state. Duplicating tool-status.json is
    #    what produced two incompatible invented shapes.
    receipt = skill.split("`tool-manifest.json` is a", 1)[1].split("\n## ", 1)[0]
    schema = JSON_FENCE.search(receipt)
    assert schema, "tool-manifest.json has no JSON schema block"
    for field in TOOL_STATUS_FIELDS:
        assert field not in schema.group(1), (
            f"tool-manifest.json restates the tool-status.json field {field} -- it should "
            "reference that file, not copy it"
        )


VERSION_SELECTION_HEADING = "#### Module version selection"
NON_RELEASE_MARKERS = ("dev", "test", "debug", "rc", "alpha", "beta", "snapshot", "nightly")


def test_module_version_selection_is_specified():
    """Two rules picked a module version by sorting version strings as text (issue
    #98). On a 13-version Python tree the lexicographic maximum is the fourth-oldest,
    and `tool_discovery` Step A loads its pick for the whole run -- so the stage
    replaced a newer PATH interpreter with an older module one."""
    skill = _read(INFRA_SKILL)

    # 1. Neither call site may sort text. The phrase may survive only inside the rule
    #    itself, which cites it to say it is wrong.
    rule_start = skill.index(VERSION_SELECTION_HEADING)
    rule = skill[rule_start:].split("\n#### ", 1)[0]
    outside = skill[:rule_start] + skill[rule_start + len(rule):]
    assert "lexicographic" not in outside, (
        "a call site still selects a version lexicographically; the only permitted "
        "mention is inside the selection rule, which cites it as the defect"
    )

    # 2. The rule exists once and both call sites defer to it, so it cannot be
    #    restated per site and drift -- which is how two copies came to exist.
    assert skill.count(VERSION_SELECTION_HEADING) == 1, "selection rule is duplicated"
    stages = _stage_sections(skill)
    for stage in ("tool_discovery", "module_discovery"):
        assert "Module version selection" in stages[stage], (
            f"{stage} chooses a version without deferring to the selection rule"
        )

    # 3. The site default outranks any computed maximum, and non-release builds are
    #    excluded -- both measured hazards: the trees carry _test/-debug/-dev builds,
    #    and the annotated default differs from the newest build.
    # Scope to the numbered list: the surrounding prose also says "default", so
    # searching the whole rule cannot see the list itself being reordered.
    assert "**Selection order.**" in rule, "the rule states no selection order"
    order = rule.split("**Selection order.**", 1)[1].split("\n\n**", 1)[0]
    ranked = [line for line in order.splitlines() if re.match(r"^\d+\. ", line)]
    assert len(ranked) >= 2, f"selection order has {len(ranked)} ranked entries"
    assert "default" in ranked[0].lower(), (
        f"the site default is not first in the selection order: {ranked[0].strip()!r}"
    )
    assert any("release" in line for line in ranked[1:]), (
        "the selection order never falls back to a release maximum"
    )
    for marker in NON_RELEASE_MARKERS:
        assert f"`{marker}`" in rule, f"non-release marker {marker!r} is not excluded"

    # 4. The choice must be recorded, or a wrong pick is invisible in the artifact.
    stage = stages["module_discovery"]
    for field in ('"selected"', '"selected_basis"', '"candidates"'):
        assert field in stage, f"module-status.json does not record {field}"


ARCH_AGENT = REPO_ROOT / "plugins" / "architecture" / "agents" / "architecture-orchestrator.md"
REFINEMENT_REQUESTERS = {
    "synthesis": REPO_ROOT / "plugins" / "synthesis" / "agents" / "synthesis-orchestrator.md",
    "pd": REPO_ROOT / "plugins" / "pd" / "agents" / "physical-design-orchestrator.md",
    "sta": REPO_ROOT / "plugins" / "sta" / "agents" / "sta-orchestrator.md",
}
REFINEMENT_HEADING = "## Architecture Refinement Request"
PIPELINE_AGENT = REPO_ROOT / "plugins" / "meta" / "agents" / "pipeline-orchestrator.md"


def test_architecture_persists_candidates_and_resumes_from_them():
    """Issue #35: candidates lived only in session context, so a downstream failure
    restarted exploration from nothing. The orchestrator must persist every candidate
    and, when flagged, re-enter at perf_modelling from them."""
    text = _read(ARCH_AGENT)
    rule = text.split("10. Candidate persistence and refinement mode:", 1)
    assert len(rule) == 2, "architecture orchestrator lost Behaviour Rule 10"
    rule = rule[1].split("\n<!-- BEGIN SHARED", 1)[0]

    assert "`design_state.architecture.candidates[]`" in rule
    assert "rejected" in rule and "never clear the array" in rule, (
        "rejected candidates must persist, and the array is upserted, not rewritten"
    )
    assert "start at `perf_modelling`" in rule, "refinement mode does not enter at perf_modelling"
    assert "candidates[]` is empty" in rule, "no fallback for a state with no persisted candidates"
    assert "refinement_history[]" in rule, "a serviced request is not archived"
    # The flag is cleared only on sign-off; an escalated refinement run must leave it set.
    assert "only when `arch_signoff` passes" in rule

    read = text.split("## Design State", 1)[1].split("### Write", 1)[0]
    assert "`architecture`" in read, "the session-start read does not extract architecture"

    after_merge = text.split("Domain fields to merge:", 1)[1]
    merge = JSON_FENCE.findall(after_merge)[0]
    for field in ('"candidates"', '"rejection_reason"'):
        assert field in merge, f"design_state merge block lacks {field}"
    # #155: the template must not reset another domain's open request on every write.
    for field in ('"refinement_needed"', '"refinement_request"', '"refinement_history"'):
        assert field not in merge, (
            f"merge template writes {field}; only Behaviour Rule 10's closing path may change it"
        )
    note = after_merge.split("History entry to append", 1)[0]
    assert "carry them over unchanged" in note, "the write does not say to preserve the refinement keys"
    assert "never replace a value already in the file" in note, (
        "the constraints template's nulls can wipe values the user supplied"
    )

    record = JSON_FENCE.findall(text.split("### Write (session end)", 1)[1])[0]
    for field in ("candidates_evaluated", "winning_candidate_profile", "refinement_of"):
        assert field in record, f"experience record lacks key_metrics.{field}"


@pytest.mark.parametrize("domain", sorted(REFINEMENT_REQUESTERS))
def test_downstream_refinement_request_is_narrow(domain):
    """The refinement request is the one place a downstream domain writes architecture
    state. It must be limited to the flag and the request, and never overwrite an open one."""
    text = _read(REFINEMENT_REQUESTERS[domain])
    assert text.count(REFINEMENT_HEADING) == 1, f"{domain} lacks the refinement section"
    section = text.split(REFINEMENT_HEADING, 1)[1].split("\n## ", 1)[0]
    assert "set only these two keys" in section
    # Collapse newlines: the forbidden list wraps across lines.
    forbid = " ".join(section.split()).split("never touch", 1)[1].split(" field", 1)[0]
    for field in ("`candidates[]`", "`selected_candidate`", "`signoff`"):
        assert field in forbid, f"{domain} section does not forbid touching {field}"
    assert "Do not overwrite an open request" in section
    # Re-entry belongs to the pipeline-orchestrator (#135), never to the requester.
    flat_section = " ".join(section.split())
    assert "Re-entry is not yours" in flat_section, "the requester is told to re-run architecture"
    assert "the pipeline-orchestrator" in flat_section and "dispatches the architecture orchestrator" in flat_section
    assert '"status": "open"' in section, "a new request must be written as open"

    read = text.split("## Design State", 1)[1].split("### Write", 1)[0]
    assert "`architecture`" in read, f"{domain} never reads architecture.selected_candidate"


def test_only_designated_domains_request_refinement():
    """Any other domain writing refinement_needed would be an unreviewed cross-domain write.
    The pipeline-orchestrator reads the flag (#135) but writes only the request's status."""
    allowed = {ARCH_AGENT, PIPELINE_AGENT, *REFINEMENT_REQUESTERS.values()}
    offenders = [
        _rel(path) for path in AGENT_FILES
        if path not in allowed and "refinement_needed" in _read(path)
    ]
    assert not offenders, f"refinement_needed referenced outside the designated agents: {offenders}"


PYTHON_ENV_TYPE = re.compile(r'"type": "(module \| system \| custom[^"]*)"')


def test_python_env_type_enum_covers_venv_and_never_selects_bundled():
    """On the reference host the first python3 on PATH was Siemens Calibre's bundled
    3.8.16. A selection rule that takes `which python3` installs cocotb into a vendor
    tree. The type enum must offer `venv` everywhere it is written, and `bundled` only
    as a rejected candidate, never as the selected interpreter's type."""
    skill = _read(INFRA_SKILL)
    candidates_enum = "module | system | custom | bundled"
    assert f'"type": "{candidates_enum}"' in skill, "candidates[] lacks bundled"
    enums = [e for e in PYTHON_ENV_TYPE.findall(skill) if e != candidates_enum]
    assert len(enums) >= 2, f"python_env type enum not found in both schemas: {enums}"
    for enum in enums:
        values = {v.strip() for v in enum.split("|")}
        assert "venv" in values, f"python_env type enum lacks venv: {values}"
        assert "bundled" not in values, f"bundled offered as a selectable type: {values}"
    flat = _flat(skill)
    assert "is never selected as `PYTHON_EXEC`" in flat
    assert "never fall back to a `bundled` one" in flat
    assert "python3.N" in flat, "Step B does not enumerate versioned interpreters"


VERIF_AGENT = REPO_ROOT / "plugins" / "verification" / "agents" / "verification-orchestrator.md"
VERIF_SKILL = (
    REPO_ROOT / "plugins" / "verification" / "skills" / "functional-verification" / "SKILL.md"
)


def test_verification_port_mode_is_a_defined_stage():
    """An existing testbench moved to a new simulator had no path: every stage assumed a
    UVM testbench built from scratch. Port mode enters at `simulator_portability`, which
    must be a real stage with the standard sections and the rules that make a port
    measurable."""
    agent = _read(VERIF_AGENT)
    port_line = next(l for l in agent.split("## Stage Sequence", 1)[1].splitlines()
                     if l.startswith("simulator_portability →"))
    stages = _stage_sections(_read(VERIF_SKILL))
    for stage in (s.strip() for s in port_line.split("→")):
        assert stage in stages, f"port-mode stage {stage} has no skill section"
    body = stages["simulator_portability"]
    for heading in ("### QoR Metrics to Evaluate", "### Common Issues & Fixes", "### Output Required"):
        assert heading in body, f"simulator_portability lacks {heading}"
    flat = _flat(body)
    for clause in ("cmp -s", "-pvalue+", "-defparam", "never from `make`'s exit code",
                   "Negative control", "Skips must match the reference", "fix_request",
                   "BDDSTR", "Never set `EXTRA_ARGS` on the `make` command line",
                   "-y <dir> +libext+.sv+.v", "9.2.2.4", "make -n -i", "COCOTB_RESULTS_FILE",
                   "never count them as passed", "UTF-8"):
        assert clause in flat, f"simulator_portability lacks {clause!r}"


def test_verification_report_only_coverage_suppresses_loop_backs():
    agent = _flat(_read(VERIF_AGENT))
    assert "report_only" in agent
    assert "none of the `coverage_analysis` loop-backs" in agent
    cov = _flat(_stage_sections(_read(VERIF_SKILL))["coverage_analysis"])
    for clause in ("Report-only mode", "-cm_name", "-covtest", "overwrite silently",
                   "wrap-urg.sh", "wrap-imc.sh", "verilator_coverage",
                   "-flex_merge modules", "+filelist", "every metric is `--`",
                   "generate-loop iteration"):
        assert clause in cov, f"coverage_analysis lacks {clause!r}"


# Orchestrators whose Behaviour Rules carry the per-run experience-record rule. meta and
# infrastructure phrase their record rule differently and are not covered here.
EXPERIENCE_RULE_AGENTS = [
    p for p in AGENT_FILES
    if p.parent.parent.name not in {"meta", "infrastructure"}
]


@pytest.mark.parametrize("path", EXPERIENCE_RULE_AGENTS, ids=_rel)
def test_orchestrator_records_experience_for_every_task_invocation(path):
    """Agents read "whenever the flow terminates" as excluding scoped single-stage
    tasks and skipped the record."""
    text = _read(path)
    flat = _flat(text)
    assert "whenever the flow terminates" not in flat
    assert "at the end of **every task invocation**" in flat
    assert "scoped single-stage task" in flat
    assert '"supersedes": null' in text


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_rtl_lint_gate_runs_the_ci_tool_version_on_what_ci_lints(path):
    """A comment named Verilator 5.036; CI ran 5.048, whose new PROCASSINIT failed the -Wall
    lint of a behavioural SRAM model the gate had exempted as simulation-only."""
    if path.parent.parent.name not in RTL_AUTHORING_AGENTS:
        return
    flat = _flat(_read(path))
    for clause in (
        "Lint with the tool version CI runs, on everything CI lints",
        "not from a comment or README that names a version",
        "a CI lint target compiles is gated like RTL",
        "report the gate NOT RUN with the version you could not run",
    ):
        assert clause in flat, f"{_rel(path)}: RTL Lint Gate lacks {clause!r}"


DFT_SKILL = REPO_ROOT / "plugins" / "dft" / "skills" / "dft" / "SKILL.md"


def test_cdc_stage_proves_the_crossing_rules_ran():
    """SpyGlass cdc_verify_struct exited 0 with a clean-looking report while every crossing
    rule was skipped for a missing licence feature (cdc_adv_checker); only a negative-control
    design exposed it. String/real parameters also black-boxed the SoC top silently."""
    flat = _flat(_read(RTL_SKILL))
    for clause in (
        "Prove the crossing rules ran",
        "If the control is not flagged, the stage is NOT RUN",
        "Negative control flagged (rule 7): must be true",
        "request a licence feature other than the product names the licence server lists",
        "A module the tool black-boxed got zero rules",
        "`string`-typed or `real` parameter",
        "Never edit the RTL to satisfy the lint tool",
    ):
        assert clause in flat, f"rtl-design skill lacks {clause!r}"


def test_dft_skill_carries_tessent_flow_and_fail_capable_checks():
    """A Tessent scan/ATPG run and a Tessent MBIST run each had to rediscover the tool flow;
    the legacy scan path inserted nothing while exiting clean, and the skill's chain-count
    rule contradicted the project's architecture doc."""
    flat = _flat(_read(DFT_SKILL))
    for clause in (
        "## Tool Notes: Siemens Tessent",
        "set_context dft -scan -no_rtl -design_id gate",
        "set_context patterns -scan",
        "import_scan_mode",
        "< /dev/null",
        "LibComp",
        "dft_cell_selection",
        "create_dft_specification",
        "reduced_address_count",
        "a chain count the project's DFT architecture fixes",
        "Prove the pattern testbench can fail",
        "Prove detection per fault class, not by a passing run",
        "Demoting a Scan DRC rule from error to warning",
    ):
        assert clause in flat, f"dft skill lacks {clause!r}"
    agent = _flat(_read(DFT_AGENT))
    assert "A DFT check passes only once it has been shown able to fail" in agent


@pytest.mark.parametrize(
    "path",
    [p for p in AGENT_FILES if p.name.endswith("-orchestrator.md")
     and p.parent.parent.name != "infrastructure"],
    ids=_rel,
)
def test_absent_knowledge_file_is_reported_not_silently_skipped(path):
    """With CHIP_DESIGN_MEMORY_ROOT pointing at a project memory/ the resolver never ran, so
    dft/knowledge.md was never seeded and the agent proceeded without the curated knowledge,
    saying nothing."""
    flat = _flat(_read(path))
    assert "say so in the experience record's `notes`" in flat, _rel(path)
    assert "memory_root.py --init" in flat, _rel(path)


PD_SKILL = REPO_ROOT / "plugins" / "pd" / "skills" / "physical-design" / "SKILL.md"
PD_AGENT = REPO_ROOT / "plugins" / "pd" / "agents" / "physical-design-orchestrator.md"


def test_pd_flow_carries_extraction_ir_and_commercial_enablement():
    """Commercial RTL->GDS flows on an open PDK had no extraction or IR stage, no way to
    build the views the PDK does not ship, and sign-off criteria in the agent that
    omitted the IR drop the skill required."""
    stages = _stage_sequence(_read(PD_AGENT))
    assert stages.index("routing") < stages.index("extraction") < stages.index("signoff")
    assert "ir_em" in stages and stages.index("ir_em") < stages.index("signoff")
    skill = _flat(_read(PD_SKILL))
    for clause in (
        "## Stage: extraction",
        "## Stage: ir_em",
        "## PDK Enablement",
        "## Tool Notes: Cadence Innovus",
        "## Tool Notes: Synopsys ICC2 / Fusion Compiler",
        "including every macro's `.lib`",
        "`grdgenxo` → `nxtgrd`",
        "`Techgen` → `qrcTech`",
        "Correlate",
        "`indicative`",
        "Magic and KLayout for DRC, Netgen for LVS",
        "`pd.spef` (a list",
    ):
        assert clause.lower() in skill.lower(), f"pd skill lacks {clause!r}"
    assert "`memory/pd/" not in _read(PD_SKILL)
    agent = _flat(_read(PD_AGENT))
    for clause in ("ir_drop_pct:", "em_violations: 0", "power_mw:", '"spef": [',
                   "comparison run, no target"):
        assert clause in agent, f"pd agent lacks {clause!r}"


STA_SKILL = REPO_ROOT / "plugins" / "sta" / "skills" / "sta" / "SKILL.md"
STA_AGENT = REPO_ROOT / "plugins" / "sta" / "agents" / "sta-orchestrator.md"


def test_sta_carries_fair_cross_tool_comparison_and_annotation_gate():
    """Comparing implementation tools by their own reports measures the judges, not the
    implementations; and a run on unannotated parasitics reports falsely clean slack."""
    skill = _flat(_read(STA_SKILL))
    for clause in (
        "## Fair Cross-Tool Comparison",
        "Same SDC.", "md5", "Same extractor and tech.", "Same STA engine.",
        "Same activity assumptions", "labelled `native`",
        "## Tool Notes: Synopsys PrimeTime (multi-corner) and PrimePower",
        "`read_parasitics`", "`report_qor`", "`report_global_timing`",
        "**Annotation gate.**", "Tempus may be absent",
    ):
        assert clause in skill, f"sta skill lacks {clause!r}"
    assert "`memory/sta/" not in _read(STA_SKILL)
    agent = _flat(_read(STA_AGENT))
    assert "**Fair Cross-Tool Comparison**" in agent
    assert any("unannotated" in r and "`input_setup`" in r for r in _loop_back_rows(_read(STA_AGENT)))


FORMAL_SKILL = REPO_ROOT / "plugins" / "formal" / "skills" / "formal-verification" / "SKILL.md"


def test_formal_lec_names_commercial_tools_and_requires_a_negative_control():
    skill = _flat(_read(FORMAL_SKILL))
    for clause in ("(`fm_shell`, dialect `synopsys`)", "(`lec`, dialect `cadence`)",
                   "Negative control before trusting EQUIVALENT", "`Verification SUCCEEDED`"):
        assert clause in skill, f"formal skill lacks {clause!r}"
    knowledge = _read(REPO_ROOT / "memory" / "formal" / "knowledge.md")
    # depth/multiclock are .sby [options], not sby command-line flags.
    assert not re.search(r"`sby [^`]*--(?:depth|vacuity|multiclock)", knowledge)
    assert "`jg -allow_empty_cex`" not in knowledge.replace("recommended `jg -allow_empty_cex`", "")


SYNTH_SKILL = REPO_ROOT / "plugins" / "synthesis" / "skills" / "logic-synthesis" / "SKILL.md"
SYNTH_AGENT = REPO_ROOT / "plugins" / "synthesis" / "agents" / "synthesis-orchestrator.md"


def test_synthesis_outlines_commercial_tools_and_allows_comparison_runs():
    skill = _flat(_read(SYNTH_SKILL))
    for clause in ("dc_shell -topographical_mode", "compile_ultra", "-spg", "read_mmmc",
                   "read_physical", "syn_generic", "syn_map", "syn_opt", "compile_fusion",
                   "comparison run, no target"):
        assert clause in skill, f"synthesis skill lacks {clause!r}"
    assert "`memory/synthesis/" not in _read(SYNTH_SKILL)
    assert "comparison run, no target" in _flat(_read(SYNTH_AGENT))
    knowledge = _read(REPO_ROOT / "memory" / "synthesis" / "knowledge.md")
    # compile_ultra is Design Compiler's; Genus maps with syn_*, Fusion Compiler with compile_fusion.
    assert "In Cadence Genus, `set_max_area 0`" not in knowledge
    assert "causes Fusion Compiler to re-optimize" not in knowledge


def _section(text: str, heading: str) -> str:
    """The body under `heading` up to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    start = re.search(r"^" + re.escape(heading) + r"\s*$", text, re.M).start()
    nxt = re.compile(r"^#{1,%d} " % level, re.M)
    m = nxt.search(text, start + len(heading))
    return text[start:m.start() if m else len(text)]


def test_synthesis_tool_notes_carry_measured_dc_and_genus_flow():
    """A DC-topo and a Genus run on an open PDK each had to rediscover the flow: plain
    dc_shell topo cannot read NDM, a tt-only area-recovered compile built a ripple adder
    that lost 10.5 ns at ss, and Genus iSpatial failed without a qrcTechFile."""
    notes = _flat(_section(_read(SYNTH_SKILL), "### Tool Notes: commercial synthesis (measured)"))
    for clause in (
        "X-2025.06-SP3", "23.14-s090_1",
        "dcnxt_shell -topographical_mode", "Milkyway",
        "set_tlu_plus_files", "check_tlu_plus_files", "`read_parasitic_tech` does not exist",
        "extract_physical_constraints", "set_cell_location -fixed",
        "`set_svf <file>` **before** `analyze`",
        "compile_ultra -spg", "ripple-carry", "-10.5 ns at ss", "MCMM", "set_fix_hold",
        "create_timing_condition", "TCLCMD-992",
        "syn_generic -physical", "PHYS-1015", "SDC-200", "write_do_lec",
        "read_def -incremental", "peak RSS",
    ):
        assert clause in notes, f"synthesis Tool Notes lack {clause!r}"
    assert "measured notes pending" not in _read(SYNTH_SKILL)


def test_pd_pdk_enablement_carries_the_measured_sky130_recipe():
    """Building commercial views of Sky130 took a .tf derived from the tech LEF, a
    multi-pane NDM, an lc_shell exit-crash workaround and an li1->met0 ICT rename before
    any tool could load them."""
    pdk = _flat(_section(_read(PD_SKILL), "## PDK Enablement"))
    for clause in (
        "### Measured on Sky130",
        "segfaults at process exit", "LIB-007", "gapless", "DPUI-924",
        "one pane per corner", "check_workspace -allow_missing", "PVT-030",
        "UID-109", "grdgenxo", "-itf2TLUPlus", "LBMISC-215479",
        "IMPEXT-6091", "IMPEXT-3548", "`li1` → `met0`",
        "COUPLING_ABS_THRESHOLD: 0.1", "`.calibre`",
        "TEC-011", "create_timing_condition", "TRACKS-only DEF", "SVR-4",
    ):
        assert clause in pdk, f"PDK Enablement lacks {clause!r}"
    assert "recipes for each tool on Sky130 are pending" not in pdk


def test_pd_tool_notes_carry_measured_innovus_and_icc2_gotchas():
    """Each item cost a run: a view without -latency_file dropped the I/O clock latency,
    create_inst and editAddRoute did nothing, the ICC2 li1 ban was soft, met4 fat-table
    spacing to straps was not enforced, tt-only hold built weak delay chains."""
    skill = _read(PD_SKILL)
    inn = _flat(_section(skill, "## Tool Notes: Cadence Innovus"))
    for clause in (
        "23.14-s088_1", "-latency_file", "update_constraint_mode",
        "set_ccopt_property update_io_latency false", "virtual ideal I/O clock",
        "TCLCMD-997", "setOptMode -holdTargetSlack 0.2", "0.17 ns optimistic",
        "activity 0.2", "set_default_switching_activity",
        "`create_inst` returned without placing anything", "addInst", "-physical",
        "`create_shape` does not exist", "`editAddRoute` did nothing", "add_shape",
        "`refinePlace` before `ecoRoute`", "check_antennas", "Taps at the source",
        "npc.2", "IMPCCOPT-2440", "IMPOPT-7027", "PIN",
    ):
        assert clause in inn, f"Innovus Tool Notes lack {clause!r}"
    icc2 = _flat(_section(skill, "## Tool Notes: Synopsys ICC2 / Fusion Compiler"))
    for clause in (
        "X-2025.06-SP1", "30-65 min", "global_min_layer_mode", "`hard`",
        "set_pg_via_master_rule", "set_process_number", "set_voltage", "set_temperature",
        "-object_list", "CHF-002", "-scenarios",
        "weak `ZBUF`/`ZINV`", "set_lib_cell_purpose -include hold",
        "`add_buffer` drops the new cell off the row grid",
        "fat_table", "0.1 um met4 routing blockages", "m4.5ab",
        "set_routing_rule -min_routing_layer met3 -min_layer_mode allow_pin_connection",
        "diode_mode 1", "drive the antenna ECO from the OpenROAD list",
        "-case_insensitive", "write_verilog -exclude supply_statements",
        "-merge_gds_top_cell", "copy_block",
    ):
        assert clause in icc2, f"ICC2 Tool Notes lack {clause!r}"
    assert "Outline — measured notes pending" not in skill
    assert "outline — measured notes pending" not in skill


def test_pd_tool_notes_carry_measured_starrc_redhawk_and_magic():
    """StarRC opened 33k nets on ICC2 via names; RedHawk silently ignored a singular
    INSTANCE_POWER_FILE; PEAK-mode EM against DC limits flagged hundreds of false
    violations; Magic DRC was killed by a 9 GiB watchdog."""
    skill = _read(PD_SKILL)
    star = _flat(_section(skill, "## Tool Notes: Synopsys StarRC"))
    for clause in ("X-2025.06-SP1", "TOP_DEF_FILE", "SX-0271", "SX-1907", "SX-2064",
                   "COUPLING_REL_THRESHOLD: 0", "LEF_USE_OBS: NO", "SHORTS_LIMIT"):
        assert clause in star, f"StarRC Tool Notes lack {clause!r}"
    rh = _flat(_section(skill, "## Tool Notes: Ansys RedHawk"))
    for clause in ("2025 R2.2", "`INSTANCE_POWER_FILES` must be plural",
                   "accepted silently and ignored", "escape-free", "ipfMissing",
                   "write_rh_file -filetype irdrop", "IGNORE_DEF_ERROR 1", "ITG-016",
                   "`.ploc`", "ENABLE_AUTO_EM 1", "**not a valid pass/fail**",
                   "perform emcheck -mode AVG", "DECAP_CELL", "depend on decap"):
        assert clause in rh, f"RedHawk Tool Notes lack {clause!r}"
    mg = _flat(_section(skill, "## Tool Notes: Magic, KLayout and Netgen on a commercial GDS"))
    for clause in ("8.3.489", "1.5.278", "0.29.4", "11 GiB", "**alone**",
                   "inside the SRAM footprints", "`nwell.4`", "port make"):
        assert clause in mg, f"Magic/KLayout/Netgen Tool Notes lack {clause!r}"


def test_sta_primetime_notes_are_measured_and_gate_the_sdc_read():
    """PrimeTime read_sdc stopped at the first unsupported command of an Innovus-exported
    SDC and dropped the rest, producing plausible but invalid slack; PrimePower and
    OpenSTA differ 15 % on register-output activity."""
    skill = _read(STA_SKILL)
    pt = _flat(_section(skill, "## Tool Notes: Synopsys PrimeTime (multi-corner) and PrimePower"))
    for clause in (
        "X-2025.06", "one `pt_shell` per (library corner, RC corner)", "read_parasitics -format spef",
        "SDC md5", "virtual** clock ignores its network latency", "-pin_to_pin_nets",
        "parasitics_command.log", "PARA-124", "report_default_significant_digits 4",
        "No setup violations found.", "non-empty setup and hold WNS",
        "`read_sdc` stops at the first unsupported command",
        "Innovus-exported SDC is not PT-readable", "set_clock_latency 1.77814",
        "power_default_toggle_rate 0.1", "15 % difference",
        "[all_registers -output_pins]", "extrapolate",
    ):
        assert clause in pt, f"PrimeTime Tool Notes lack {clause!r}"
    fair = _flat(_section(skill, "## Fair Cross-Tool Comparison"))
    assert "Prove each judged run used the inputs it claims" in fair
    assert "Close the implementation in the corners you judge in" in fair
    assert "Outline — measured notes pending" not in skill


def test_formal_lec_tool_notes_are_measured_with_structural_mutant_anchors():
    """Formality needed DC's SVF and a reference-first read order; Genus's Conformal
    do-file needed -xl; mutant anchors broke on flat netlists, re-routes and resizing."""
    skill = _read(FORMAL_SKILL)
    notes = _flat(_section(skill, "### Tool Notes: Formality and Conformal LEC (measured)"))
    for clause in (
        "Formality X-2025.06", "Conformal LEC 24.10-p100", "lec -nogui -xl -dofile",
        "FM-236", "hdlin_unresolved_modules error", "A DC netlist needs DC's SVF",
        "143 reference registers", "redirect -file", "diode-stripped",
        "Conformal_Ultra", "`tclmode`", "vpxmode", "**direct** compare",
        "Anchor mutants on structure, not on literal names", "`a211o_1` → `a211o_2`",
        "fail loudly",
    ):
        assert clause in notes, f"formal LEC Tool Notes lack {clause!r}"
    assert "measured notes pending" not in skill


def test_infrastructure_carries_measured_licensed_tool_host_rules():
    """On a 15 GB VM shared by several agents, pgrep gates raced, bare timeouts left
    licence-holding children, and ICC2 took up to an hour to start."""
    notes = _flat(_section(_read(INFRA_SKILL), "### Licensed tools on a small shared host (measured)"))
    for clause in (
        "One heavy tool at a time, enforced by a lock", "flock -x 9", "licensed_lock.sh",
        "pgrep -x", "safe_run.sh", "MemAvailable", "MemoryMax", "**2 or fewer**",
        "**process group**", "30-65 min", "done-marker", "`pkill -f`",
        "result line", "ckout_test",
    ):
        assert clause in notes, f"infrastructure host rules lack {clause!r}"


@pytest.mark.parametrize(
    "path", [p for p in SKILL_FILES if p.parent.parent.parent.name != "infrastructure"], ids=_rel
)
def test_domain_skills_use_the_resolved_memory_root(path):
    """A skill that names the literal `memory/<domain>/` sends the agent to the in-repo seed
    while the orchestrator writes to the resolved root (CHIP_DESIGN_MEMORY_ROOT or the
    central default), so curated knowledge is silently never read."""
    text = _read(path)
    assert not re.search(r"`memory/[a-z-]+/", text), _rel(path)
    if "`<MEM>/" in text and "## Pre-run Context" in text:
        assert "`<MEM>` below is the resolved memory root" in text, _rel(path)


def test_knowledge_seeds_carry_the_measured_commercial_corrections():
    """The seeded knowledge recommended plain dc_shell for scripted DC runs; NDM
    topographical synthesis needs dcnxt_shell, and DC needs the SVF for Formality."""
    synth = _read(REPO_ROOT / "memory" / "synthesis" / "knowledge.md")
    assert "dcnxt_shell -topographical_mode" in synth
    assert "In Cadence Genus, `set_max_area 0`" not in synth
    pd = _read(REPO_ROOT / "memory" / "pd" / "knowledge.md")
    for clause in ("global_min_layer_mode", "-latency_file", "INSTANCE_POWER_FILES"):
        assert clause in pd, f"pd knowledge lacks {clause!r}"
    sta = _read(REPO_ROOT / "memory" / "sta" / "knowledge.md")
    assert "read_sdc" in sta and "md5" in sta
    formal = _read(REPO_ROOT / "memory" / "formal" / "knowledge.md")
    assert "SVF" in formal and "anchor" in formal
    infra = _read(REPO_ROOT / "memory" / "infrastructure" / "knowledge.md")
    assert "flock" in infra


# ── issue #136: the resolver path must work in a consumer project ────────────

ORCHESTRATORS = [p for p in AGENT_FILES if p.name.endswith("-orchestrator.md")]
MEMORY_ROOT_PARA = re.compile(r"\*\*Memory root \(`<MEM>`\)\.\*\*.*?section\.\n", re.DOTALL)


def _memory_root_paragraph(path: Path) -> str:
    match = MEMORY_ROOT_PARA.search(_read(path))
    assert match, f"{_rel(path)} has no Memory root paragraph"
    return match.group(0)


def test_memory_root_paragraph_is_identical_in_every_orchestrator():
    """The paragraph is not a synced shared block, so pin the copies together here."""
    assert len(ORCHESTRATORS) == 19
    paragraphs = {_rel(p): _memory_root_paragraph(p) for p in ORCHESTRATORS}
    assert len(set(paragraphs.values())) == 1, sorted(paragraphs)


def test_memory_root_paragraph_finds_the_installed_resolver_and_never_guesses():
    """#136: `python3 plugins/infrastructure/...` does not exist in a consumer project; agents
    got an empty path and guessed the XDG default, orphaning the project's memory."""
    flat = _flat(_memory_root_paragraph(ORCHESTRATORS[0]))
    for clause in (
        "plugins/cache/*/chip-design-infrastructure/*/skills/memory-keeper/memory_root.py",
        "chip-design-agents/digital/bin/memory_root.py",
        "Do not discard stderr",
        "domains due for the memory-keeper skill",
        "STOP and report that the memory root could not be resolved",
        "Never guess a path",
        "Repeat what it prints there in your report",
    ):
        assert clause in flat, clause
    assert "2>/dev/null | tail -1" not in flat


def _resolver_snippet() -> str:
    para = _memory_root_paragraph(ORCHESTRATORS[0])
    return re.search(r"```bash\n(.*?)```", para, re.DOTALL).group(1)


def _snippet_env(tmp_path: Path, config: Path) -> dict[str, str]:
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(config),
           "XDG_DATA_HOME": str(tmp_path / "xdg")}
    for name in ("CHIP_DESIGN_MEMORY_ROOT", "LOCALAPPDATA"):
        env.pop(name, None)
    return env


def _install_fake_cache(config: Path, version: str) -> Path:
    dest = (config / "plugins/cache/digital-chip-design-agents/chip-design-infrastructure"
            / version / "skills/memory-keeper")
    dest.mkdir(parents=True)
    src = REPO_ROOT / "plugins/infrastructure/skills/memory-keeper/memory_root.py"
    text = src.read_text(encoding="utf-8")
    # Tag each copy so the test can tell which version ran.
    (dest / "memory_root.py").write_text(
        text.replace('FLAVOR = "digital"', f'FLAVOR = "digital-{version}"'), encoding="utf-8")
    return dest


@pytest.mark.skipif(shutil.which("bash") is None or shutil.which("sort") is None,
                    reason="needs bash and sort")
def test_memory_root_snippet_resolves_from_the_plugin_cache(tmp_path):
    config, project = tmp_path / "claude", tmp_path / "project"
    project.mkdir()
    for version in ("1.4.0", "1.10.0", "1.9.2"):
        _install_fake_cache(config, version)
    env = _snippet_env(tmp_path, config)
    proc = subprocess.run(["bash", "-c", _resolver_snippet()], cwd=project, env=env,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    # The highest version wins (version sort, not lexical: 1.10.0 > 1.9.2).
    assert proc.stdout.strip() == str(tmp_path / "xdg/chip-design-agents/digital-1.10.0/memory")


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_memory_root_snippet_fails_without_a_resolver(tmp_path):
    env = _snippet_env(tmp_path, tmp_path / "empty")
    proc = subprocess.run(["bash", "-c", _resolver_snippet()], cwd=tmp_path, env=env,
                          capture_output=True, text=True)
    assert proc.returncode != 0
    assert proc.stdout == ""


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_memory_root_snippet_finds_the_copy_installed_for_any_ide(tmp_path):
    """Copilot/Gemini/Codex/OpenCode installs have no plugin cache; `--init` installs the
    resolver in the data directory and the snippet must find it there."""
    env = _snippet_env(tmp_path, tmp_path / "no-claude")
    resolver = REPO_ROOT / "plugins/infrastructure/skills/memory-keeper/memory_root.py"
    subprocess.run([sys.executable, str(resolver), "--init"], cwd=tmp_path, env=env,
                   check=True, capture_output=True)
    project = tmp_path / "project"
    project.mkdir()
    proc = subprocess.run(["bash", "-c", _resolver_snippet()], cwd=project, env=env,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == str(tmp_path / "xdg/chip-design-agents/digital/memory")


DOMAIN_SKILLS_WITH_MEM = [p for p in SKILL_FILES if "## Pre-run Context" in _read(p)]


def test_domain_skills_carry_the_same_resolver_lookup_as_the_orchestrators():
    """Non-Claude installs inline only the skills, so each must carry the lookup itself."""
    assert len(DOMAIN_SKILLS_WITH_MEM) == 17
    snippet = _resolver_snippet()
    rules = _flat(_memory_root_paragraph(ORCHESTRATORS[0]))
    rules = rules[rules.index("`<MEM>` is the single line on stdout"):rules.index(" See the")]
    for path in DOMAIN_SKILLS_WITH_MEM:
        text = _read(path)
        assert f"```bash\n{snippet}```" in text, _rel(path)
        assert rules in _flat(text), _rel(path)


def test_skills_do_not_name_the_repo_relative_resolver_as_the_way_to_resolve():
    for path in SKILL_FILES:
        if path.parent.name == "memory-keeper":
            continue
        assert "python3 plugins/infrastructure/skills/memory-keeper/memory_root.py" \
            not in _read(path), _rel(path)


def test_every_installer_runs_the_resolver_init_for_every_target():
    """The resolver copy must exist for non-Claude IDEs too, so --init cannot live
    inside the Claude-only block."""
    sh = _read(REPO_ROOT / "install.sh")
    assert sh.rindex("memory_root.py\" --init") > sh.rindex("fi  # end Codex block")
    ps1 = _read(REPO_ROOT / "install.ps1")
    assert "memory_root.py\") --init" in ps1
    assert ps1.rindex("--init") > ps1.rindex('$Sel.ContainsKey("codex")')
    mjs = _read(REPO_ROOT / "bin" / "install.mjs")
    assert '[resolver, "--init"]' in mjs


# ── issue #135 Phase 1: the pipeline dispatches architecture refinement ──────

EXAMPLES = REPO_ROOT / "plugins" / "meta" / "skills" / "pipeline-orchestration" / "examples"
INVALIDATED_KEYS = ("rtl", "verification_status", "synthesis", "dft", "sta", "pd")


def _pipeline_stage(name: str) -> str:
    text = _read(PIPELINE_AGENT)
    return text.split(f"### {name}\n", 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]


def test_pipeline_has_a_refinement_branch_after_the_fix_loop():
    text = _read(PIPELINE_AGENT)
    stages = text.split("## Stage Sequence", 1)[1].split("## Stage Descriptions", 1)[0]
    assert ("detect_open_fix_requests → claim_refinement → dispatch_architecture → "
            "invalidate_downstream → refinement_handoff") in stages
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    assert "Open `fix_requests[]` are serviced first" in detect
    assert "absent means `open`" in detect
    assert "within the last 10 minutes" in detect
    # A long architecture run must not lose its claim to a second pipeline invocation.
    assert "newest `history[]` entry from `architecture-orchestrator`" in detect
    # An old unclosed claim is never silently re-dispatched.
    assert "Do not re-dispatch" in detect and "abandoned" in detect


def test_pipeline_claims_before_dispatching_architecture():
    claim = _flat(_pipeline_stage("claim_refinement"))
    assert '`architecture.refinement_request.status = "claimed"`' in claim
    assert "claimed_at" in claim and "Touch no other `architecture` key" in claim
    dispatch = _flat(_pipeline_stage("dispatch_architecture"))
    assert "chip-design-architecture:architecture-orchestrator" in dispatch
    assert "Block until it finishes" in dispatch
    # Success is read from state, not trusted from the child's report.
    assert "refinement_history[]" in dispatch and "serviced_by_run" in dispatch
    assert '`refinement_request.status = "abandoned"`' in dispatch
    assert 'Release the claim' in dispatch and '`refinement_request.status = "open"`' in dispatch


def test_pipeline_invalidates_every_downstream_signoff_and_nothing_else():
    inv = _flat(_pipeline_stage("invalidate_downstream"))
    for key in INVALIDATED_KEYS:
        assert f"`{key}`" in inv, key
    for field in ("`signoff` to `false`", "`sim_signoff`", "`formal_signoff`", "`stale_reason`"):
        assert field in inv, field
    assert "Touch no other key" in inv and "never touch `architecture`" in inv
    assert "An absent key means that domain never ran" in inv


def test_pipeline_hands_the_replay_to_the_user():
    handoff = _pipeline_stage("refinement_handoff")
    assert "No replay runs unattended" in handoff
    block = json.loads(JSON_FENCE.findall(handoff)[0])
    assert block["type"] == "refinement_replay" and block["requires_user"] is True
    for key in ("replay_domains", "selected_candidate", "constraint_ref", "measured"):
        assert key in block, key
    flat = _flat(handoff)
    assert ("`rtl-design` (`rtl`), `verification`" in flat
            and "`synthesis`, `dft`, `sta`, `pd`" in flat), "replay order is not fixed"
    assert "Always include the domain that requested the refinement" in flat
    assert 'decision: "await_approval"' in flat


def test_pipeline_ownership_exception_is_narrow():
    rule = _flat(_read(PIPELINE_AGENT).split("4. Never modify", 1)[1].split("\n5. ", 1)[0])
    assert "`architecture.refinement_request.status` and `claimed_at`" in rule
    assert "nothing else under `architecture` or another domain's key" in rule


def test_pipeline_detects_the_refinement_replay_approval():
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    assert '`type: "refinement_replay"`' in detect
    skill = _flat(_read(PIPELINE_SKILL))
    assert '`type: "refinement_replay"`' in skill
    assert "### Architecture refinement dispatch (#135 Phase 1)" in _read(PIPELINE_SKILL)
    assert "does not yet dispatch the architecture orchestrator" not in skill


def test_architecture_honours_the_request_status():
    rule = _flat(_read(ARCH_AGENT))
    assert "whose `status` is `open`, `claimed` or absent" in rule
    assert "Do not refine an `abandoned` request" in rule
    assert '"status": "serviced"' in rule
    assert "Never change `status` or `claimed_at` yourself" in rule


STALE_TARGETS = [p for p in AGENT_FILES if p.name.endswith("-orchestrator.md")
                 and p.parent.parent.name not in ("meta", "architecture")]


@pytest.mark.parametrize("path", STALE_TARGETS, ids=_rel)
def test_orchestrators_treat_a_stale_signoff_as_not_signed_off(path):
    text = _read(path)
    assert text.count("## Stale Sign-off") == 1, _rel(path)
    section = _flat(text.split("## Stale Sign-off", 1)[1].split("\n## ", 1)[0])
    assert "A non-null `stale_reason` means *not signed off*" in section
    assert "Never consume it as a signed-off input" in section
    assert "in the same atomic write that sets your `signoff` to `true`, and only then" in section
    assert "never overwrite or clear it" in section


def test_meta_experience_record_carries_refinement_metrics():
    record = JSON_FENCE.findall(_read(PIPELINE_AGENT).split("### Write (session end)", 1)[1])[0]
    for key in ("arch_refinement_count", "time_to_refinement_close", "invalidated_domains"):
        assert key in record, key
    assert "refinement_handed_off" in record


def _validator():
    jsonschema = pytest.importorskip("jsonschema")
    return jsonschema.Draft202012Validator(json.loads(_read(SCHEMA)))


@pytest.mark.parametrize("name", [
    "design_state.arch_refinement.json",
    "design_state.arch_refinement_claimed.json",
    "design_state.arch_refinement_replay.json",
])
def test_refinement_examples_validate(name):
    errors = list(_validator().iter_errors(json.loads(_read(EXAMPLES / name))))
    assert not errors, [e.message for e in errors]


@pytest.mark.parametrize("name,needle", [
    ("design_state.bad_refinement_status.json", "pending"),
    ("design_state.claimed_refinement_without_claimed_at.json", "claimed_at"),
    ("design_state.stale_signoff_true.json", "False was expected"),
])
def test_refinement_negative_examples_fail_for_the_stated_reason(name, needle):
    errors = list(_validator().iter_errors(json.loads(_read(EXAMPLES / "invalid" / name))))
    assert errors, f"{name} validated clean"
    def messages(errs):
        for e in errs:
            yield e.message
            yield from messages(e.context)  # oneOf/anyOf branches hold the precise reason
    text = " ".join(messages(errors))
    assert needle in text, f"{name} was rejected for another reason: {text[:300]}"


def test_replay_example_matches_the_handoff_contract():
    state = json.loads(_read(EXAMPLES / "design_state.arch_refinement_replay.json"))
    pa = state["pending_approval"]
    assert pa["type"] == "refinement_replay"
    invalidated = [k for k in INVALIDATED_KEYS if k in state]
    assert all(state[k]["signoff"] is False and state[k]["stale_reason"] for k in invalidated)
    assert state["architecture"]["refinement_history"][-1]["status"] == "serviced"
    assert state["architecture"]["refinement_needed"] is False


# ── issue #150 (#135 Phase 2): the approved refinement replay chain ─────────

RTL_AGENT = REPO_ROOT / "plugins" / "rtl-design" / "agents" / "rtl-design-orchestrator.md"
REPLAY_EXAMPLES = (
    "design_state.arch_refinement_replay_halted.json",
    "design_state.arch_refinement_replay_converged.json",
    "design_state.arch_refinement_replay_diverged.json",
)
REPLAY_STAGES = ("start_replay", "preflight_tools", "dispatch_replay_domain",
                 "check_replay_domain", "check_convergence", "replay_close")


def _chain_problems(state: dict) -> list[str]:
    """Cross-field invariants of a replay chain that JSON Schema cannot express."""
    chain = state.get("refinement_replay")
    if not chain:
        return []
    problems = []
    domains, done = chain["replay_domains"], chain["completed_domains"]
    if done != domains[:len(done)]:
        problems.append("completed_domains is not a prefix of replay_domains")
    expected = domains[len(done)] if len(done) < len(domains) else None
    if chain["current_domain"] != expected:
        problems.append(f"current_domain {chain['current_domain']!r} is not {expected!r}")
    cap = state.get("pipeline_config", {}).get("max_arch_refinement_iterations", 1)
    count = state.get("arch_refinement_iteration_count") or 0
    if count > cap:
        problems.append(f"arch_refinement_iteration_count {count} exceeds the cap {cap}")
    if chain["status"] == "converged" and count != 0:
        problems.append("a converged chain did not reset arch_refinement_iteration_count")
    serviced = [e["requested_at"] for e in state["architecture"].get("refinement_history", [])
                if e.get("status") == "serviced"]
    if chain["refinement_id"] not in serviced:
        problems.append("refinement_id names no serviced refinement")
    approvals = [a for a in state.get("approved_checkpoints", [])
                 if a.get("stage") == "refinement_replay"]
    if chain["refinement_id"] not in [a.get("refinement_id") for a in approvals]:
        problems.append("no refinement_replay approval names this refinement_id")
    for domain in done:
        key = {"rtl-design": "rtl", "verification": "verification_status",
               "formal": "verification_status"}.get(domain, domain)
        if state.get(key, {}).get("stale_reason"):
            problems.append(f"completed domain {domain} still carries a stale_reason")
    return problems


def test_pipeline_has_a_replay_chain():
    text = _read(PIPELINE_AGENT)
    assert ("detect_open_fix_requests → start_replay → preflight_tools → dispatch_replay_domain"
            " → check_replay_domain → check_convergence → replay_close") in text
    for stage in REPLAY_STAGES:
        assert f"\n### {stage}\n" in text, stage
    # The fix loop's stage sequence stays the first line (it is what _stage_sequence reads).
    assert _stage_sequence(text)[-1] == "signoff_or_escalate"


def test_replay_starts_only_on_an_approval_naming_the_refinement():
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    assert '`stage: "refinement_replay"` and that `refinement_id`' in detect
    assert "An entry naming another refinement id approves nothing" in detect
    assert "Never treat silence, a cleared `pending_approval`" in detect
    start = _flat(_pipeline_stage("start_replay"))
    assert "Entered only with the approval" in start
    assert "Set `pending_approval` to null" in start
    block = json.loads(JSON_FENCE.findall(_pipeline_stage("start_replay"))[0])
    assert block["status"] == "running" and block["completed_domains"] == []


def test_replay_runs_one_domain_at_a_time_and_resumes():
    dispatch = _pipeline_stage("dispatch_replay_domain")
    for agent in ("chip-design-rtl:rtl-design-orchestrator",
                  "chip-design-verification:verification-orchestrator",
                  "chip-design-formal:formal-orchestrator",
                  "chip-design-synthesis:synthesis-orchestrator",
                  "chip-design-dft:dft-orchestrator",
                  "chip-design-sta:sta-orchestrator",
                  "chip-design-pd:physical-design-orchestrator"):
        assert f"`{agent}`" in dispatch, agent
    flat = _flat(dispatch)
    assert "`refinement_id: <refinement_id>`" in flat, "RTL is not put in rework mode"
    assert "Do not wait on that job yourself or poll it in a loop" in flat
    check = _flat(_pipeline_stage("check_replay_domain"))
    for halt in ("**A checkpoint**", "**A job handed over**", "**Anything else**"):
        assert halt in check, halt
    assert '`status: "halted"`' in check
    assert "run the fix loop" in check
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    assert "resume at `dispatch_replay_domain` for `current_domain`" in detect
    assert "never re-dispatch a domain in `completed_domains`" in _flat(_read(PIPELINE_AGENT))
    assert "Never run two replay domains in parallel" in _flat(_read(PIPELINE_AGENT))


def test_replay_preflights_tools_before_any_domain_runs():
    pre = _flat(_pipeline_stage("preflight_tools"))
    assert "chip-design-infrastructure:infrastructure-orchestrator" in pre
    assert "report-only `tool_discovery`" in pre and "it installs nothing" in pre
    assert "start nothing" in pre


def test_convergence_check_escalates_divergence_without_another_refinement():
    conv = _flat(_pipeline_stage("check_convergence"))
    assert "**Closed**" in conv and "`constraint_closed: true`" in conv
    assert "**Diverged**" in conv and "Do not claim the new request, whatever the cap allows" in conv
    assert "**Superseded**" in conv
    close = _flat(_pipeline_stage("replay_close"))
    assert "reset `arch_refinement_iteration_count` to 0" in close


def test_architecture_refinements_are_capped():
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    assert "`pipeline_config.max_arch_refinement_iterations` (default 1)" in detect
    assert "`failure_class: \"resource_limit\"`" in detect
    claim = _flat(_pipeline_stage("claim_refinement"))
    assert "increment `arch_refinement_iteration_count`" in claim
    assert "before the dispatch, never after" in claim
    rule4 = _flat(_read(PIPELINE_AGENT).split("4. Never modify", 1)[1].split("\n5. ", 1)[0])
    assert "You own `arch_refinement_iteration_count` and `refinement_replay`" in rule4
    assert "Never set a domain's `signoff` to `true` or clear its `stale_reason`" in rule4


def test_only_the_pipeline_writes_the_replay_chain():
    """Domain orchestrators read refinement_replay (Stale Sign-off item 4) but never write it."""
    for path in AGENT_FILES:
        if path == PIPELINE_AGENT:
            continue
        text = _flat(_read(path))
        if "refinement_replay`" in text and "arch_refinement_iteration_count" in text:
            assert "Never write `refinement_replay` or `arch_refinement_iteration_count`" in text, _rel(path)


@pytest.mark.parametrize("path", STALE_TARGETS, ids=_rel)
def test_domains_know_how_to_act_inside_a_replay_chain(path):
    section = _flat(_read(path).split("## Stale Sign-off", 1)[1].split("\n## ", 1)[0])
    assert "**Inside a replay chain.**" in section
    assert "Run your full flow to sign-off" in section
    assert "Never write `refinement_replay` or `arch_refinement_iteration_count`" in section


def test_rtl_has_a_rework_mode():
    text = _read(RTL_AGENT)
    rule = _flat(text.split("12. Rework mode (#150):", 1)[1].split("\n<!--", 1)[0])
    assert "the prompt passes a `refinement_id`" in rule
    assert "its `status` is not `serviced`, edit nothing and escalate `spec_gap`" in rule
    assert "**Plan from the difference, not from scratch**" in rule
    assert "Record the plan in `rtl.rework`" in rule
    assert "no gate may be judged unaffected and skipped" in rule
    assert "never raise a refinement request yourself" in rule
    assert "`rtl.stale_reason: null` in the same atomic write" in rule
    assert "Do not claim, close or edit any `fix_requests[]` entry in rework mode" in rule
    fields = JSON_FENCE.findall(text.split("Domain fields to merge:", 1)[1])[0]
    for key in ('"rework"', '"modules_changed"', '"modules_added"', '"modules_removed"',
                '"modules_unchanged"'):
        assert key in fields, key
    assert "module_planning FAIL in rework mode" in text


def test_meta_experience_record_carries_replay_metrics():
    record = JSON_FENCE.findall(_read(PIPELINE_AGENT).split("### Write (session end)", 1)[1])[0]
    for key in ("replay_domains_completed", "replay_constraint_closed", "time_to_replay_converge",
                "replay_halted", "replay_converged", "replay_diverged", "replay_superseded"):
        assert key in record, key


@pytest.mark.parametrize("name", REPLAY_EXAMPLES)
def test_replay_chain_examples_validate_and_hold_their_invariants(name):
    state = json.loads(_read(EXAMPLES / name))
    errors = list(_validator().iter_errors(state))
    assert not errors, [e.message for e in errors]
    assert _chain_problems(state) == []


@pytest.mark.parametrize("mutate,needle", [
    (lambda s: s["refinement_replay"].update(completed_domains=["verification"]), "prefix"),
    (lambda s: s["refinement_replay"].update(current_domain="synthesis"), "current_domain"),
    (lambda s: s.update(arch_refinement_iteration_count=2), "exceeds the cap"),
    (lambda s: s["refinement_replay"].update(refinement_id="2026-01-01T00:00:00Z"), "serviced"),
    (lambda s: s.update(approved_checkpoints=[]), "approval"),
    (lambda s: s["rtl"].update(stale_reason="old"), "stale_reason"),
])
def test_replay_chain_invariants_catch_a_broken_state(mutate, needle):
    state = json.loads(_read(EXAMPLES / "design_state.arch_refinement_replay_halted.json"))
    mutate(state)
    assert any(needle in p for p in _chain_problems(state)), _chain_problems(state)


def test_converged_chain_resets_the_counter():
    state = json.loads(_read(EXAMPLES / "design_state.arch_refinement_replay_converged.json"))
    state["arch_refinement_iteration_count"] = 1
    assert any("reset" in p for p in _chain_problems(state))


@pytest.mark.parametrize("name,needle", [
    ("design_state.replay_converged_with_current_domain.json", "'synthesis' is not of type 'null'"),
    ("design_state.replay_approval_without_refinement_id.json", "refinement_id"),
    ("design_state.replay_halted_without_reason.json", "is not of type 'string'"),
    ("design_state.replay_bad_domain.json", "layout"),
    ("design_state.replay_idle_minutes_zero.json", "less than the minimum of 1"),
])
def test_replay_negative_examples_fail_for_the_stated_reason(name, needle):
    errors = list(_validator().iter_errors(json.loads(_read(EXAMPLES / "invalid" / name))))
    assert errors, f"{name} validated clean"
    def messages(errs):
        for e in errs:
            yield e.message
            yield from messages(e.context)
    text = " ".join(messages(errors))
    assert needle in text, f"{name} was rejected for another reason: {text[:300]}"


def test_handoff_names_the_refinement_id():
    block = json.loads(JSON_FENCE.findall(_pipeline_stage("refinement_handoff"))[0])
    assert "refinement_id" in block
    state = json.loads(_read(EXAMPLES / "design_state.arch_refinement_replay.json"))
    assert (state["pending_approval"]["refinement_id"]
            == state["architecture"]["refinement_history"][-1]["requested_at"])


def test_replay_chain_is_documented():
    skill = _read(PIPELINE_SKILL)
    assert "### Architecture refinement replay chain (#150)" in skill
    assert "Architecture refinement **replay** (#135 Phase 2)" not in skill
    for doc in (MEMORY_README, REPO_ROOT / "FUTURE_WORK.md", REPO_ROOT / "CHANGELOG.md"):
        assert "#150" in _read(doc), _rel(doc)


def test_replay_idle_window_is_configurable():
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    assert "`pipeline_config.replay_idle_minutes` (default 10 when absent)" in detect
    chain_part = detect.split("check the replay chain", 1)[1].split("check the architecture refinement flag", 1)[0]
    assert "10 minutes" not in chain_part, "the chain guard still hard-codes 10 minutes"
    schema = json.loads(_read(SCHEMA))
    idle = schema["properties"]["pipeline_config"]["properties"]["replay_idle_minutes"]
    assert idle["type"] == "integer" and idle["minimum"] == 1
    assert "`pipeline_config.replay_idle_minutes` (default 10)" in _flat(_read(PIPELINE_SKILL))


# ── issue #152: a dedicated failure class for a missing or unusable tool ────

INFRA_ORCH = REPO_ROOT / "plugins" / "infrastructure" / "agents" / "infrastructure-orchestrator.md"
VERIF_ORCH = REPO_ROOT / "plugins" / "verification" / "agents" / "verification-orchestrator.md"


def test_tool_missing_always_escalates():
    """A tool that is not there cannot be retried into existence: every copy of the
    map sends it to escalate, and the schema rejects any other pairing."""
    assert _retry_mapping(PIPELINE_SKILL)["tool_missing"] == "escalate"
    assert _retry_mapping(SHARED_SECTIONS)["tool_missing"] == "escalate"
    schema = json.loads(_read(SCHEMA))
    assert "tool_missing" in schema["$defs"]["historyFailureClass"]["enum"]
    rows = {
        rule["if"]["properties"]["failure_class"]["const"]:
            rule["then"]["properties"]["retry_strategy"]["const"]
        for rule in schema["$defs"]["historyEntry"]["allOf"]
    }
    assert rows["tool_missing"] == "escalate"
    decision_table = _read(PIPELINE_SKILL).split(
        "### Programmatic branching on standardized history[] fields", 1)[1]
    row = next((line for line in decision_table.splitlines() if "`tool_missing`" in line), "")
    assert "never re-dispatch" in row and "never open a `fix_request`" in row, row


def test_tool_missing_is_defined_against_its_neighbours():
    flat = _flat(_read(SHARED_SECTIONS))
    assert "`tool_missing` means the tool did not run at all" in flat
    for neighbour in ("It is not `tool_error`", "not `input_setup`", "and not `resource_limit`"):
        assert neighbour in flat, neighbour
    for part in ("naming the tool", "where it was looked for", "the version or license required",
                 "report every gate the tool would have run as NOT RUN"):
        assert part in flat, part
    skill = _flat(_read(PIPELINE_SKILL))
    assert "a 12-value enum" in skill
    assert "- `tool_missing` → \"tool_missing: " in skill


def test_pipeline_escalates_tool_missing_and_preflight_uses_it():
    cap = _flat(_pipeline_stage("check_iteration_cap"))
    assert "carries `failure_class=tool_missing`: escalate immediately" in cap
    pre = _flat(_pipeline_stage("preflight_tools"))
    assert '`failure_class: "tool_missing"`' in pre
    assert "input_setup" not in pre


def test_missing_tool_rows_use_tool_missing():
    infra = _read(INFRA_ORCH)
    rows = [line for line in infra.split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0].splitlines()
            if "MISSING" in line or "python3 missing" in line or "module not loaded" in line
            or "cocotb floor" in line or "module unloaded" in line]
    assert rows
    for line in rows:
        if "module_listing" in line:  # the listing failed: availability is unknown, not missing
            continue
        assert "tool_missing" in line and "resource_limit" not in line, line
    verif = next(line for line in _read(VERIF_ORCH).splitlines() if "license checkout smoke" in line)
    assert "`tool_missing`" in verif


def test_tool_missing_negative_example_is_rejected():
    state = json.loads(_read(EXAMPLES / "invalid" / "design_state.tool_missing_retry.json"))
    errors = list(_validator().iter_errors(state))
    assert errors and any("'escalate' was expected" in e.message for e in errors)


def test_tool_missing_example_validates_and_holds_chain_invariants():
    state = json.loads(_read(EXAMPLES / "design_state.tool_missing.json"))
    assert not list(_validator().iter_errors(state))
    assert _chain_problems(state) == []
    assert state["history"][-1]["failure_class"] == "tool_missing"
    assert state["refinement_replay"]["completed_domains"] == []


# --- Issue #160: verification triage and coverage, formal routes, other sign-offs, turns ---

FPGA_AGENT = REPO_ROOT / "plugins" / "fpga" / "agents" / "fpga-orchestrator.md"
FPGA_SKILL = REPO_ROOT / "plugins" / "fpga" / "skills" / "fpga-emulation" / "SKILL.md"


def _signoff_block(text: str) -> str:
    return text.split("## Sign-off Criteria", 1)[1].split("\n## ", 1)[0]


def _max_turns(path: Path) -> int:
    return int(re.search(r"^maxTurns:\s*(\d+)", _read(path), re.M).group(1))


def test_regression_failure_is_triaged_not_reseeded():
    """A failing regression test is a bug. Looping it back to constrained_random
    (issue #160) answers a bug with more seeds."""
    agent = _read(VERIF_AGENT)
    rows = [r for r in agent.split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0].splitlines()
            if r.strip()]
    for row in rows:
        if row.startswith("- regression_signoff FAIL (failure rate"):
            target = row.split("→", 1)[1]
            assert not target.strip().startswith("constrained_random"), row
    triaged = [r for r in rows if r.startswith("- regression_signoff FAIL (failure rate > 0%, ")]
    assert len(triaged) == 3, "DUT bug, testbench bug and not-reproducible routes"
    flat = _flat(agent)
    assert "uvm_tb_build (max 3×) `functional`" in flat
    assert "15. Regression triage" in flat and "never answered with more random seeds" in flat
    skill = _flat(_stage_sections(_read(VERIF_SKILL))["regression_signoff"])
    assert "Triage every failure before any re-run" in skill
    assert "Failure triage log" in skill


def test_verification_signoff_covers_every_skill_coverage_target():
    """The agent signed off on functional coverage alone while the skill also
    requires line, branch, toggle, FSM and assertion coverage (issue #160)."""
    signoff = _signoff_block(_read(VERIF_AGENT))
    for key, constraint in (("functional_coverage_pct", "functional_pct"),
                            ("line_coverage_pct", "line_pct"),
                            ("branch_coverage_pct", "branch_pct"),
                            ("toggle_coverage_pct", "toggle_pct"),
                            ("fsm_state_coverage_pct", "fsm_state_pct"),
                            ("fsm_transition_coverage_pct", "fsm_transition_pct"),
                            ("assertion_coverage_pct", "assertion_pct")):
        assert f"- {key}: >= design_state.constraints.coverage.{constraint}" in signoff, key
        assert f"constraints.coverage.{constraint}" in _read(VERIF_SKILL), constraint


def test_every_coverage_metric_has_a_loop_back_route():
    rows = _loop_back_rows(_read(VERIF_AGENT))
    cov = [r for r in rows if r.startswith("- coverage_analysis:")]
    for metric in ("functional_pct", "line_pct", "branch_pct", "toggle_pct",
                   "fsm_state_pct", "fsm_transition_pct", "assertion_pct"):
        hit = [r for r in cov if f"coverage.{metric}" in r]
        assert hit, f"no coverage_analysis loop-back for coverage.{metric}"
        assert all("`coverage_gap`" in r for r in hit)
    fsm = next(r for r in cov if "fsm_state_pct" in r)
    assert fsm.split("→", 1)[1].strip().startswith("directed_tests")


def test_formal_assumption_cex_routes_to_environment_setup():
    rows = _loop_back_rows(_read(FORMAL_AGENT))
    assert any(r.startswith("- fpv_run: CEX found") and "→ cex_analysis" in r for r in rows)
    assumption = [r for r in rows if r.startswith("- cex_analysis:") and "assumption" in r]
    assert assumption, "no cex_analysis row for an assumption-caused CEX"
    assert "→ environment_setup" in assumption[0]
    assert "`tool_error`" not in assumption[0]
    rtl = [r for r in rows if r.startswith("- cex_analysis: CEX is an RTL bug")]
    assert rtl and "fix_request" in rtl[0] and "formal_cex" in rtl[0]


def test_vacuous_proof_is_an_environment_defect_not_a_tool_error():
    rows = _loop_back_rows(_read(FORMAL_AGENT))
    vac = [r for r in rows if "vacuous" in r]
    assert vac
    for row in vac:
        assert "`tool_error`" not in row, row
        assert "`functional`" in row, row
    assert "never `tool_error`" in _read(FORMAL_AGENT)


def test_synthesis_signoff_matches_the_skill_checklist():
    signoff = _signoff_block(_read(SYNTH_AGENT))
    for key in ("wns_ns:", "tns_ns: >= design_state.constraints.timing.tns_ns_target",
                "area_um2: <= design_state.constraints.area.area_um2",
                "power_mw: <= design_state.constraints.power.power_mw",
                "black_boxes: 0", "combinational_loops: 0", "unmapped_cells: 0"):
        assert key in signoff, key
    rows = _loop_back_rows(_read(SYNTH_AGENT))
    assert any("combinational loop" in r and "escalate" in r for r in rows)
    assert any("power > budget" in r for r in rows)
    assert any("TNS < target" in r for r in rows)


def test_fpga_signoff_requires_timing_closure_at_prototype_clock():
    signoff = _signoff_block(_read(FPGA_AGENT))
    assert "timing_met: true" in signoff and "prototype frequency" in signoff
    proto = _flat(_stage_sections(_read(FPGA_SKILL))["proto_signoff"])
    assert "Timing met" in proto
    rows = _loop_back_rows(_read(FPGA_AGENT))
    synth = [r for r in rows if r.startswith("- fpga_synthesis FAIL (WNS")]
    assert synth and "wns_ns_target" in synth[0], "WNS between the target and -0.5 ns had no route"


def test_questa_cdc_runs_under_qverify():
    for path in (RTL_AGENT, RTL_SKILL):
        text = _read(path)
        line = next(l for l in text.splitlines() if "Questa CDC" in l)
        assert "`qverify`" in line and "(`vsim`," not in line, _rel(path)


@pytest.mark.parametrize("plugin,agent,floor", [
    ("sta", "sta-orchestrator.md", 120),
    ("formal", "formal-orchestrator.md", 80),
])
def test_turn_budget_fits_the_loops_described(plugin, agent, floor):
    assert _max_turns(REPO_ROOT / "plugins" / plugin / "agents" / agent) >= floor
# ---------------------------------------------------------------------------
# #159: DFT order and sign-off
# ---------------------------------------------------------------------------

DFT_AGENT = REPO_ROOT / "plugins/dft/agents/dft-orchestrator.md"
DFT_SKILL = REPO_ROOT / "plugins/dft/skills/dft/SKILL.md"
DFT_ORDER = ["dft_architecture", "bist_insertion", "jtag_setup", "scan_insertion", "atpg", "dft_signoff"]


def test_dft_inserts_bist_and_jtag_before_scan_and_atpg():
    assert _stage_sequence(_read(DFT_AGENT)) == DFT_ORDER
    assert " → ".join(DFT_ORDER) in _read(REPO_ROOT / "docs/DFT_Flow.md")
    skill = _read(DFT_SKILL)
    positions = [skill.index(f"## Stage: {s}\n") for s in DFT_ORDER]
    assert positions == sorted(positions), "skill stage sections are out of order"


def test_dft_reruns_atpg_after_any_later_netlist_change():
    rules = _read(DFT_AGENT).split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    assert "Any netlist change after `atpg`" in rules
    assert "re-runs `scan_insertion` and `atpg`" in rules
    assert "transition coverage < target" in rules


def test_dft_signoff_matches_the_skill():
    criteria = _read(DFT_AGENT).split("## Sign-off Criteria", 1)[1].split("\n## ", 1)[0]
    assert ">= 99.0" not in criteria
    for needle in ("constraints.dft.saf_coverage_pct", "constraints.dft.transition_coverage_pct",
                   "good_machine_sim_failures: 0", "lec_vs_pre_dft", "patterns_on_final_netlist",
                   "constraints.dft.mbist_coverage_pct"):
        assert needle in criteria, needle


def test_dft_keeps_csrs_on_chains_and_one_compression_rule():
    skill = _read(DFT_SKILL)
    assert "Exclude from scan: memory-mapped registers" not in skill
    assert "> 1M FFs" not in skill
    assert "Control and status registers (memory-mapped registers) are ordinary flops" in skill
# #157: equivalence checking
# ---------------------------------------------------------------------------

LEC_AGENTS = {
    "synthesis": REPO_ROOT / "plugins/synthesis/agents/synthesis-orchestrator.md",
    "formal": REPO_ROOT / "plugins/formal/agents/formal-orchestrator.md",
}
FORMAL_SKILL = REPO_ROOT / "plugins/formal/skills/formal-verification/SKILL.md"


@pytest.mark.parametrize("domain", sorted(LEC_AGENTS))
def test_lec_signoff_counts_all_three_verdicts(domain):
    criteria = _read(LEC_AGENTS[domain]).split("## Sign-off Criteria", 1)[1].split("\n## ", 1)[0]
    for key in ("lec_non_equivalent_points: 0", "lec_aborted_points: 0", "lec_unmatched_points: 0"):
        assert key in criteria, key


@pytest.mark.parametrize("domain", sorted(LEC_AGENTS))
def test_unmatched_is_a_setup_problem_not_a_recompile(domain):
    rules = _read(LEC_AGENTS[domain]).split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    unmatched = [l for l in rules.splitlines() if "unmatched" in l.lower()]
    assert unmatched, "no rule for unmatched compare points"
    for line in unmatched:
        assert "input_setup" in line, line
        assert "→ compile_final" not in line, line
    assert any("non-equivalent" in l for l in rules.splitlines())
    assert any("aborted" in l.lower() and "tool_error" in l for l in rules.splitlines())


def test_formal_skill_has_no_sdc_guidance_for_lec():
    lec = _read(FORMAL_SKILL).split("## Stage: lec_run", 1)[1].split("\n## Stage", 1)[0]
    assert "Use same SDC" not in lec and "SDC mismatch" not in lec
    assert "does not read an SDC" in lec
    assert "**Non-equivalent**" in lec and "**Aborted / inconclusive**" in lec and "**Unmatched**" in lec
    assert "100% EQUIVALENT" not in _read(FORMAL_SKILL)


def test_pd_signoff_runs_post_route_lec():
    pd_agent = _read(REPO_ROOT / "plugins/pd/agents/physical-design-orchestrator.md")
    criteria = pd_agent.split("## Sign-off Criteria", 1)[1].split("\n## ", 1)[0]
    assert "post_route_lec: 0 non-equivalent, 0 aborted, 0 unmatched" in criteria
    rules = pd_agent.split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    assert "post-route LEC non-equivalent" in rules and "post-route LEC unmatched" in rules
    skill = _read(REPO_ROOT / "plugins/pd/skills/physical-design/SKILL.md")
    assert "| Post-route LEC |" in skill
    power = skill.split("## Stage: power_optimization", 1)[1].split("\n## Stage", 1)[0]
    assert "1. Dynamic: clock gating insertion, operand isolation" not in power
    assert "requires a post-change equivalence check" in power
# #158: timing sign-off rules
# ---------------------------------------------------------------------------

STA_AGENT = REPO_ROOT / "plugins/sta/agents/sta-orchestrator.md"
STA_SKILL = REPO_ROOT / "plugins/sta/skills/sta/SKILL.md"
PD_AGENT = REPO_ROOT / "plugins/pd/agents/physical-design-orchestrator.md"
PD_SKILL = REPO_ROOT / "plugins/pd/skills/physical-design/SKILL.md"
SYN_SKILL = REPO_ROOT / "plugins/synthesis/skills/logic-synthesis/SKILL.md"
TIMING_DOCS = (STA_SKILL, SYN_SKILL, REPO_ROOT / "docs/STA_Flow.md",
               REPO_ROOT / "docs/Logic_Synthesis_Flow.md")


@pytest.mark.parametrize("path", TIMING_DOCS, ids=_rel)
def test_multicycle_hold_companion_is_n_minus_1(path):
    for line in _read(path).splitlines():
        if "-hold 1" in line or "–hold 1" in line:
            assert "N = 2" in line or "N ≥ 3" in line, f"prescribes -hold 1: {line.strip()}"
    assert "-hold N-1" in _read(path)


@pytest.mark.parametrize("path", TIMING_DOCS, ids=_rel)
def test_false_path_never_on_reset_release_or_cdc_data(path):
    text = _read(path)
    for bad in ("multi-clock crossings, test modes, async resets",
                "multi-cycle paths, test modes, async resets",
                "correct false_path or max_delay applied"):
        assert bad not in text, bad


def test_hold_targets_are_their_own_constraint_keys():
    for path in (STA_AGENT, STA_SKILL, PD_AGENT, PD_SKILL):
        text = _read(path)
        assert "hold_ps_target" not in text
        assert "hold_wns_ns_target" in text and "hold_tns_ns_target" in text, _rel(path)
        for line in text.splitlines():
            if line.lstrip("-| ").lower().startswith(("hold wns", "hold tns", "hold_wns", "hold_tns")):
                assert "hold_wns_ns_target" in line or "hold_tns_ns_target" in line, line
    defaults = _read(PIPELINE_SKILL)
    assert '"hold_wns_ns_target": 0' in defaults and '"hold_tns_ns_target": 0' in defaults
    arch = _read(REPO_ROOT / "plugins/architecture/agents/architecture-orchestrator.md")
    assert '"hold_wns_ns_target": 0' in arch


@pytest.mark.parametrize("path", (STA_AGENT, PD_AGENT), ids=_rel)
def test_signoff_gates_on_electrical_and_other_timing_checks(path):
    criteria = _read(path).split("## Sign-off Criteria", 1)[1].split("\n## ", 1)[0].lower()
    for needle in ("max transition", "capacitance", "fanout", "crosstalk", "noise",
                   "min pulse width", "clock-gating", "recovery", "test-mode", "not checked"):
        assert needle in criteria.replace("_", " ").replace("clock gating", "clock-gating"), needle


def test_sta_hands_ecos_to_pd_and_revalidates_revised_sdc():
    rules = _read(STA_AGENT).split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    assert "ECO applied                  → multi_corner_analysis" not in rules
    assert "invalid exceptions       → constraint_validation" in rules
    assert "hand to PD" in rules and "re-extracted SPEF" in rules
    eco = _read(STA_SKILL).split("## Stage: eco_guidance", 1)[1].split("\n## Stage", 1)[0]
    assert "STA guides, PD implements" in eco
    assert "→ Retime / add pipeline stage" not in eco
    pd_rules = _read(PD_AGENT).split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    assert "ECO list handed over by the STA orchestrator" in pd_rules


def test_pd_thresholds_scale_with_the_clock_and_cover_cts_and_congestion():
    rules = _read(PD_AGENT).split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    assert "WNS < −0.5 ns" not in rules
    assert "of the clock period" in rules
    assert "- cts FAIL (hold slack < 0" in rules
    assert "congestion overflow" in rules
    placement = _read(PD_SKILL).split("## Stage: placement", 1)[1].split("\n## Stage", 1)[0]
    assert "> −0.3 ns" not in placement and "of the clock period" in placement
# #155: shared design_state contract between orchestrators
# ---------------------------------------------------------------------------

DOMAIN_AGENTS = [p for p in AGENT_FILES if p.parent.parent.name != "meta"]
OWN_DOMAIN_KEY = {
    "ams": "ams", "architecture": "architecture", "compiler": "compiler", "dft": "dft",
    "firmware": "firmware", "formal": "verification_status", "fpga": "fpga",
    "hls": "hls", "infrastructure": "environment", "memory-ip": "memory_ip",
    "pd": "pd", "power-intent": "power_intent", "rtl-design": "rtl",
    "silicon-val": "silicon_val", "soc": "soc", "sta": "sta",
    "synthesis": "synthesis", "verification": "verification_status",
}
CHECKPOINT_GATE = re.compile(
    r"Checkpoint gate \(at `(?P<stage>[a-z_]+)` only.*?If `\"(?P<listed>[a-z_]+)\"` is in "
    r"`checkpoints` and has no matching entry in `approved_checkpoints\[\]` for the active scope "
    r"\(Stage Gating and Escalation, item 5\):.*?\"stage\": \"(?P<pending>[a-z_]+)\""
    r".*?On re-invocation: if `\"(?P<approved>[a-z_]+)\"` now has a matching entry in "
    r"`approved_checkpoints\[\]` for the active scope,(?P<resume>[^\n]*)",
)


def test_every_domain_agent_has_an_own_domain_key():
    assert sorted(p.parent.parent.name for p in DOMAIN_AGENTS) == sorted(OWN_DOMAIN_KEY)


@pytest.mark.parametrize("path", DOMAIN_AGENTS, ids=_rel)
def test_checkpoint_gate_names_one_stage(path):
    """The gate's stage, the checkpoint it looks up, the pending entry and the approval it
    waits for must all be the same name, or an approval can never release the gate."""
    m = CHECKPOINT_GATE.search(_read(path))
    assert m, "checkpoint gate not found in its expected form"
    names = {m["stage"], m["listed"], m["pending"], m["approved"]}
    assert len(names) == 1, f"checkpoint gate uses several stage names: {sorted(names)}"


@pytest.mark.parametrize("path", DOMAIN_AGENTS, ids=_rel)
def test_gates_never_overwrite_or_clear_another_entry(path):
    text = _read(path)
    assert "atomic RMW — set `pending_approval = {" not in text, (
        "a gate sets pending_approval unconditionally and can overwrite another entry"
    )
    assert "clear `pending_approval` (set null) and proceed" not in text, (
        "a gate clears pending_approval unconditionally on re-invocation"
    )
    resume = CHECKPOINT_GATE.search(text)["resume"]
    assert "this gate's own entry" in resume and "leave any other entry in place" in resume


def test_shared_ownership_rule_for_pending_approval():
    block = _flat(_read(SHARED_SECTIONS).split("<!-- BLOCK stage-gating", 1)[1].split("<!-- END BLOCK", 1)[0])
    for needle in (
        "only your own gate's entry is yours",
        "Write your entry only when it is `null` or already holds your gate's own entry",
        "set `pending_approval` to `null` only if it still holds your gate's own entry",
        "Never write or clear `refinement_replay`",
    ):
        assert needle in block, needle


@pytest.mark.parametrize("path", DOMAIN_AGENTS, ids=_rel)
def test_read_list_covers_the_gate_inputs(path):
    text = _read(path)
    read = text.split("## Design State", 1)[1].split("### Write", 1)[0]
    for key in ("pending_approval", "refinement_replay", "approved_checkpoints",
                OWN_DOMAIN_KEY[path.parent.parent.name]):
        assert f"`{key}`" in read, f"session-start read does not extract {key}"


def test_shared_verification_status_stale_reason_can_be_cleared():
    block = _flat(_read(SHARED_SECTIONS).split("<!-- BLOCK stale-signoff", 1)[1])
    assert "`verification_status` is shared by the verification and formal orchestrators" in block
    assert "only if every sign-off flag present under `verification_status` is then `true`" in block
    formal = _flat(_read(REPO_ROOT / "plugins/formal/agents/formal-orchestrator.md"))
    assert "Merge only `verification_status.formal_signoff` and, when this write sets it to `true`, `verification_status.stale_reason`" in formal


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_design_state_writes_use_the_locked_protocol(path):
    text = _read(path)
    assert "design_state.tmp" not in text, "fixed temp-file name races between orchestrators"
    write = text.split("## Design State", 1)[1]
    assert "design_state.<pid>.<uuid>.tmp" in write
    assert "lock" in write
    assert "per-stage `history[]` appends, gates) takes the same lock" in _flat(write)


@pytest.mark.parametrize("path", AGENT_FILES + SKILL_FILES, ids=_rel)
def test_constraint_ref_is_never_a_fix_request_id(path):
    text = _read(path)
    assert "constraint_ref=<fix_request.id>" not in text
    assert "<last fix_request.id processed>" not in text
    assert "<fix_request.id when escalating" not in text


def test_divergence_check_leaves_the_write_to_the_escalation_branch():
    step = _read(PIPELINE_AGENT).split("2a. Divergence check:", 1)[1].split("\n", 1)[0]
    assert "do not write `design_state.json` here" in step
    assert '`type: "escalation"`' in step and "single `decision=escalate` history entry" in step


def test_memory_ip_claims_only_a_dispatched_fix_request():
    text = _flat(_read(REPO_ROOT / "plugins/memory-ip/agents/memory-ip-orchestrator.md"))
    assert "created_by ∈ {dft-orchestrator" not in text, "dead auto-claim path is back"
    assert "Fix-request-servicing mode is user-initiated only" in text
    assert "Never claim an entry by scanning `fix_requests[]`" in text
# ── issue #154: replay-chain counter lifecycle, resume and divergence routing ──

def test_refinement_counter_falls_back_when_a_claim_ends_unserviced():
    dispatch = _flat(_pipeline_stage("dispatch_architecture"))
    checkpoint = dispatch.split("**Halted at a checkpoint**", 1)[1].split("**Otherwise**", 1)[0]
    assert "decrement `arch_refinement_iteration_count`" in checkpoint
    otherwise = dispatch.split("**Otherwise**", 1)[1].split("**Counter lifecycle.**", 1)[0]
    assert "decrement `arch_refinement_iteration_count`" in otherwise
    assert "for a stale claim" in otherwise
    life = dispatch.split("**Counter lifecycle.**", 1)[1]
    for part in ("counts refinements serviced in the current episode", "`replay_close`",
                 "replayed by hand", "It stays up after `diverged` and `superseded`",
                 "The user may also reset it to 0"):
        assert part in life, part


def test_cap_check_closes_a_hand_replayed_episode_first():
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    assert "**Close a finished episode first.**" in detect
    assert "the user replayed it by hand" in detect and "reset the count to 0" in detect
    assert "reset arch_refinement_iteration_count to 0 to treat this as a new problem" in detect


def test_interrupted_chain_resumes_at_the_convergence_check():
    detect = _flat(_pipeline_stage("detect_open_fix_requests"))
    pending = detect.split("**Convergence pending**", 1)[1].split("\n- ", 1)[0]
    assert "`current_domain` is null" in pending and "`constraint_closed` is null" in pending
    assert "go to `check_convergence`" in pending
    assert "Never set `halted` with a null `current_domain`" in pending
    state = json.loads(_read(EXAMPLES / "design_state.arch_refinement_replay_convergence_pending.json"))
    assert not list(_validator().iter_errors(state))
    chain = state["refinement_replay"]
    assert chain["current_domain"] is None and chain["constraint_closed"] is None
    assert chain["status"] == "running" and _chain_problems(state) == []


def test_requester_missing_its_constraint_reaches_divergence():
    check = _flat(_pipeline_stage("check_replay_domain"))
    step = check.split("2. **The requester missed the chain's constraint**", 1)[1].split("3. **Signed off**", 1)[0]
    assert "`check_convergence`" in step and "whether or not it filed a new request" in step
    assert check.index("**The requester missed") < check.index("**Anything else**")
    assert "(step 3 above)" in _flat(_pipeline_stage("check_convergence"))


def test_checkpoint_released_example_allows_the_retry():
    state = json.loads(_read(EXAMPLES / "design_state.arch_refinement_checkpoint_released.json"))
    assert not list(_validator().iter_errors(state))
    cap = state["pipeline_config"]["max_arch_refinement_iterations"]
    assert state["arch_refinement_iteration_count"] < cap
    assert state["architecture"]["refinement_request"]["status"] == "open"
    assert state["pending_approval"]["stage"] == "arch_signoff"
# ── issue #156: references are namespaced by plugin name, not marketplace name ──

NAMESPACED_REF = re.compile(r"\b((?:digital-)?chip-design-[a-z-]+):([a-z][a-z0-9-]*)")


def _plugin_components() -> tuple[str, dict[str, set[str]]]:
    market = json.loads(_read(REPO_ROOT / ".claude-plugin" / "marketplace.json"))
    components: dict[str, set[str]] = {}
    for plugin_dir in sorted((REPO_ROOT / "plugins").iterdir()):
        manifest = plugin_dir / ".claude-plugin" / "plugin.json"
        if not manifest.exists():
            continue
        name = json.loads(_read(manifest))["name"]
        names = {p.stem for p in (plugin_dir / "agents").glob("*.md")}
        names |= {p.parent.name for p in (plugin_dir / "skills").glob("*/SKILL.md")}
        components[name] = names
    return market["name"], components


def test_namespaced_references_resolve():
    """Claude Code names a plugin component `<plugin>:<name>`. A reference under the
    marketplace name, or to a component the plugin does not ship, resolves to nothing:
    a `skills:` preload is skipped silently and a spawn names an agent that does not exist."""
    marketplace, components = _plugin_components()
    files = AGENT_FILES + SKILL_FILES + [REPO_ROOT / "CONTRIBUTING.md", REPO_ROOT / "README.md",
                                         SHARED_SECTIONS] + sorted((REPO_ROOT / "docs").glob("*.md"))
    bad = []
    for path in files:
        for line_no, line in enumerate(_read(path).splitlines(), 1):
            for ns, name in NAMESPACED_REF.findall(line):
                if ns == marketplace:
                    bad.append(f"{_rel(path)}:{line_no}: {ns}:{name} uses the marketplace name")
                elif ns in components and name not in components[ns] and "<" not in line:
                    bad.append(f"{_rel(path)}:{line_no}: {ns}:{name} is not shipped by {ns}")
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("path", AGENT_FILES, ids=_rel)
def test_agent_preloads_its_own_plugins_skill(path):
    _, components = _plugin_components()
    plugin = json.loads(_read(path.parents[1] / ".claude-plugin" / "plugin.json"))["name"]
    front = _read(path).split("---", 2)[1]
    skills = re.findall(r"^\s+-\s+(\S+)$", front.split("skills:", 1)[1], re.M) if "skills:" in front else []
    assert skills, f"{_rel(path)} preloads no skill"
    for ref in skills:
        ns, _, name = ref.partition(":")
        assert ns == plugin and name in components[plugin], f"{_rel(path)}: {ref}"


# docs/PIPELINE.md lists every domain orchestrator's stage sequence in one table. It drifted
# before (the PD example missed extraction and ir_em), so hold it to the agent files.
PIPELINE_DOC = REPO_ROOT / "docs" / "PIPELINE.md"


def _stage_line(agent: Path) -> str:
    return _read(agent).split("## Stage Sequence", 1)[1].strip().splitlines()[0].strip()


def test_pipeline_doc_stage_table_matches_agents():
    rows = {
        cells[2].strip()
        for line in _read(PIPELINE_DOC).splitlines()
        if line.startswith("| ") and "→" in line
        for cells in [line.split("|")]
    }
    domain_agents = [a for a in AGENT_FILES if a.parent.parent.name != "meta"]
    assert len(domain_agents) == 18
    missing = [_rel(a) for a in domain_agents if _stage_line(a) not in rows]
    assert not missing, f"docs/PIPELINE.md stage table is out of date for: {missing}"
    assert len(rows) == len(domain_agents), "docs/PIPELINE.md lists a stage sequence no agent has"


# Claude Code offers a plugin update only when its plugin.json version changes. The release
# workflow once stamped the tag into plugin.json only inside the npm package and the release
# archive, so marketplace installs read 1.2.2 / 1.4.0 / ... from master long after 1.10.0.
SET_VERSION = REPO_ROOT / "tools" / "set_version.py"


def test_every_manifest_carries_the_package_version():
    result = subprocess.run(
        [sys.executable, str(SET_VERSION), "--check"], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout + result.stderr
    package = json.loads((REPO_ROOT / "package.json").read_text())["version"]
    plugins = sorted(REPO_ROOT.glob("plugins/*/.claude-plugin/plugin.json"))
    assert len(plugins) == 19
    assert {json.loads(p.read_text())["version"] for p in plugins} == {package}


def test_set_version_rewrites_only_the_version(tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / ".claude-plugin", repo / ".claude-plugin")
    shutil.copy(REPO_ROOT / "package.json", repo / "package.json")
    for manifest in REPO_ROOT.glob("plugins/*/.claude-plugin/plugin.json"):
        dest = repo / manifest.relative_to(REPO_ROOT)
        dest.parent.mkdir(parents=True)
        shutil.copy(manifest, dest)
    (repo / "tools").mkdir()
    shutil.copy(SET_VERSION, repo / "tools" / "set_version.py")
    before = {p: p.read_text() for p in repo.rglob("*.json")}

    run = lambda *args: subprocess.run(
        [sys.executable, str(repo / "tools" / "set_version.py"), *args], capture_output=True, text=True
    )
    assert run("9.8.7").returncode == 0
    for path, old in before.items():
        new = path.read_text()
        assert json.loads(new).get("version", json.loads(new).get("metadata", {}).get("version")) == "9.8.7"
        changed = [(a, b) for a, b in zip(old.splitlines(), new.splitlines()) if a != b]
        assert len(changed) == 1 and '"version"' in changed[0][1], f"{path}: {changed}"
    assert run("--check").returncode == 0
    assert run("not-a-version").returncode == 2

    (repo / "plugins" / "pd" / ".claude-plugin" / "plugin.json").write_text(
        before[repo / "plugins" / "pd" / ".claude-plugin" / "plugin.json"]
    )
    drift = run("--check")
    assert drift.returncode == 1 and "plugins/pd/.claude-plugin/plugin.json" in drift.stdout


def test_stage_gating_ppa_multi_metric_progress_rules():
    """Shared Stage Gating item 7 must define deterministic multi-metric PPA retry
    semantics via `tools/ppa_score.py --compare-prev` for `pareto`/`weighted` modes,
    always revert hard-gate regressions, preserve single-metric `satisfice` default,
    and keep No progress and Moved target strictly enforced."""
    block = _flat(
        _read(SHARED_SECTIONS)
        .split("<!-- BLOCK stage-gating", 1)[1]
        .split("<!-- END BLOCK", 1)[0]
    )
    item7 = block.split("7. **A retry must make measurable progress toward the same target.**", 1)[1]
    for needle in (
        '"satisfice"',
        "`constraints.objective.mode`",
        '"pareto"',
        '"weighted"',
        "`tools/ppa_score.py --compare-prev`",
        "`verified: false`",
        "feasible → infeasible",
        "always revert",
        '"improved"',
        '"pareto_tradeoff"',
        '"regressed"',
        '"no_progress"',
        '"infeasible"',
        "**No progress** — two consecutive iterations leave the result where it was.",
        "**Moved target**",
        "A pass obtained by changing the target is not a pass.",
    ):
        assert needle in item7, f"stage-gating item 7 missing {needle!r}"


@pytest.mark.parametrize("path", DOMAIN_AGENTS, ids=_rel)
def test_stage_gating_ppa_synced_to_domain_orchestrators(path):
    """Every domain orchestrator must carry the synced multi-metric PPA progress rules
    in its Stage Gating and Escalation section."""
    flat = _flat(_read(path))
    for needle in (
        "`tools/ppa_score.py --compare-prev`",
        "`verified: false`",
        "feasible → infeasible",
        '"improved"',
        '"pareto_tradeoff"',
        '"regressed"',
        '"no_progress"',
        '"infeasible"',
    ):
        assert needle in flat, f"{_rel(path)}: Stage Gating item 7 missing {needle!r}"


ARCH_SKILL = REPO_ROOT / "plugins" / "architecture" / "skills" / "architecture" / "SKILL.md"
_SHARED_BLOCK_RE = re.compile(
    r"<!-- BEGIN SHARED:[^>]+-->.*?<!-- END SHARED:[^>]+-->", re.DOTALL
)


def _without_shared(text: str) -> str:
    return _SHARED_BLOCK_RE.sub("", text)


def test_ppa_objective_primary_domains_architecture():
    """Architecture orchestrator and skill must optionally extract constraints.objective
    (never triggering constraint_gap), score candidates via ppa_score.py --domain architecture,
    record optional ppa_score/pareto_optimal/fidelity, warn about uncalibrated 20-43% proxy
    error / ranking inversion (authoritative: false), and include optional objective in the
    Design State template."""
    agent_raw = _read(ARCH_AGENT)
    agent_own = _flat(_without_shared(agent_raw))
    skill = _flat(_read(ARCH_SKILL))

    for label, text in (("architecture-orchestrator.md", agent_own), ("architecture/SKILL.md", skill)):
        assert "constraints.objective" in text, f"{label}: missing constraints.objective"
        assert "constraint_gap" in text and "never" in text.lower(), (
            f"{label}: must explicitly state constraints.objective never triggers constraint_gap"
        )
        assert "ppa_score.py" in text and "--domain architecture" in text, (
            f"{label}: missing ppa_score.py --domain architecture"
        )
        for field in ("ppa_score", "pareto_optimal", "fidelity"):
            assert field in text, f"{label}: missing candidate field {field!r}"
        assert "authoritative: false" in text or '"authoritative": false' in text, (
            f"{label}: missing indicative/uncalibrated authoritative: false warning"
        )
        assert "20–43%" in text or "20-43%" in text, (
            f"{label}: missing 20-43% uncalibrated proxy error warning"
        )

    # Verify Design State merge template in architecture-orchestrator.md stays valid JSON
    # and carries optional objective + candidate scoring fields.
    after_merge = agent_raw.split("Domain fields to merge:", 1)[1]
    merge_json = json.loads(JSON_FENCE.findall(after_merge)[0])
    assert merge_json["constraints"]["objective"] == {"mode": "satisfice"}, (
        "architecture-orchestrator Design State template must show optional constraints.objective"
    )
    cand = merge_json["architecture"]["candidates"][0]
    for field in ("ppa_score", "pareto_optimal", "fidelity"):
        assert field in cand, f"architecture-orchestrator candidate template missing {field!r}"


def test_ppa_objective_primary_domains_synthesis():
    """Synthesis orchestrator and skill must read optional constraints.objective at
    constraint_setup, evaluate compile iterations with ppa_score.py --compare-prev
    at floorplan_proxy fidelity, warn about post-synth power optimism and post-route
    area inflation, and verify textbook knobs by measurement."""
    agent_own = _flat(_without_shared(_read(SYNTH_AGENT)))
    skill = _flat(_read(SYNTH_SKILL))

    for label, text in (("synthesis-orchestrator.md", agent_own), ("logic-synthesis/SKILL.md", skill)):
        assert "constraints.objective" in text, f"{label}: missing constraints.objective"
        assert "constraint_gap" in text, f"{label}: must clarify constraints.objective is optional (no constraint_gap)"
        assert "ppa_score.py" in text and "--compare-prev" in text, (
            f"{label}: missing ppa_score.py --compare-prev"
        )
        assert "floorplan_proxy" in text, f"{label}: missing floorplan_proxy fidelity reference"
        assert ("35%" in text and "43%" in text) or "optimistic" in text, (
            f"{label}: missing post-synth power underestimate caution"
        )
        assert "inflation" in text or "upsizing" in text, (
            f"{label}: missing post-route timing-repair area inflation caution"
        )
        assert "ABC_AREA=1" in text and "measurement" in text, (
            f"{label}: missing guidance to verify textbook knobs (ABC_AREA=1) by measurement"
        )


def test_ppa_objective_primary_domains_pd():
    """PD orchestrator and skill must read optional constraints.objective at floorplan,
    codify two-fidelity screening at post-CTS (4_1_cts.json / cts_proxy) before promoting
    feasible Pareto winners to full detailed route (signoff), consume power_mw and
    hold_wns_ns from wrap-openroad.sh, and score optimization retries via ppa_score.py."""
    agent_own = _flat(_without_shared(_read(PD_AGENT)))
    skill = _flat(_read(PD_SKILL))

    for label, text in (("physical-design-orchestrator.md", agent_own), ("physical-design/SKILL.md", skill)):
        assert "constraints.objective" in text, f"{label}: missing constraints.objective"
        assert "4_1_cts.json" in text and "cts_proxy" in text, (
            f"{label}: missing post-CTS screening (4_1_cts.json / cts_proxy)"
        )
        assert "Pareto" in text and "signoff" in text, (
            f"{label}: missing two-fidelity promotion of feasible Pareto winners to signoff"
        )
        assert "wrap-openroad.sh" in text, f"{label}: missing wrap-openroad.sh reference"
        assert "power_mw" in text and "hold_wns_ns" in text, (
            f"{label}: missing wrap-openroad.sh power_mw / hold_wns_ns telemetry fields"
        )
        assert "ppa_score.py" in text and "--compare-prev" in text, (
            f"{label}: missing ppa_score.py --compare-prev for optimization iterations"
        )


HLS_AGENT = REPO_ROOT / "plugins" / "hls" / "agents" / "hls-orchestrator.md"
HLS_SKILL = REPO_ROOT / "plugins" / "hls" / "skills" / "hls" / "SKILL.md"
MEMORY_IP_SKILL = (
    REPO_ROOT / "plugins" / "memory-ip" / "skills" / "memory-ip-design" / "SKILL.md"
)
NON_PPA_DOMAINS = ("verification", "formal", "dft", "soc", "compiler", "firmware")


def test_ppa_objective_supporting_or_untouched_sta():
    """STA orchestrator and skill must read optional constraints.objective for ECO
    tie-breaking under hard setup/hold/DRV gates and consume wrap-opensta.sh
    power_mw and hold_wns_ns summary fields."""
    agent_own = _flat(_without_shared(_read(STA_AGENT)))
    skill = _flat(_read(STA_SKILL))

    for label, text in (("sta-orchestrator.md", agent_own), ("sta/SKILL.md", skill)):
        assert "constraints.objective" in text, f"{label}: missing constraints.objective"
        assert "constraint_gap" in text, (
            f"{label}: must clarify constraints.objective is optional (no constraint_gap)"
        )
        assert "ECO" in text and "low_power" in text and "low_area" in text, (
            f"{label}: missing ECO tie-breaking guidance for low_power / low_area"
        )
        assert "DRV" in text and "hold" in text.lower(), (
            f"{label}: must hold setup/hold WNS/TNS and DRV as hard feasibility gates"
        )
        assert "wrap-opensta.sh" in text, f"{label}: missing wrap-opensta.sh reference"
        assert "power_mw" in text and "hold_wns_ns" in text, (
            f"{label}: missing wrap-opensta.sh power_mw / hold_wns_ns summary fields"
        )


def test_ppa_objective_supporting_or_untouched_hls():
    """HLS orchestrator and skill must read optional constraints.objective at
    algorithm_analysis and track (latency_cycles, ii_cycles, area/dsp_count) via
    ppa_score.py --domain hls under hard cosim_match and latch_count gates."""
    agent_own = _flat(_without_shared(_read(HLS_AGENT)))
    skill = _flat(_read(HLS_SKILL))

    for label, text in (("hls-orchestrator.md", agent_own), ("hls/SKILL.md", skill)):
        assert "constraints.objective" in text, f"{label}: missing constraints.objective"
        assert "constraint_gap" in text, (
            f"{label}: must clarify constraints.objective is optional (no constraint_gap)"
        )
        assert "ppa_score.py" in text and "--domain hls" in text, (
            f"{label}: missing ppa_score.py --domain hls invocation"
        )
        assert "--design-state design_state.json" in text and "--json" in text, (
            f"{label}: ppa_score.py command must be runnable verbatim with --design-state design_state.json and --json"
        )
        assert "cosim_match" in text and "latch_count" in text, (
            f"{label}: missing hard cosim_match / latch_count gates"
        )
        assert "latency_cycles" in text and "ii_cycles" in text and "dsp_count" in text, (
            f"{label}: missing (latency_cycles, ii_cycles, area/dsp_count) tracking"
        )


def test_ppa_objective_supporting_or_untouched_light_domains():
    """rtl-design, fpga, and memory-ip skills must reference constraints.objective
    as optional read-only context/tie-breaker without adding mandatory gates."""
    rtl = _flat(_read(RTL_SKILL))
    assert "constraints.objective" in rtl and "constraints.objective.profile" in rtl, (
        "rtl-design/SKILL.md: missing constraints.objective.profile read-only context"
    )
    assert "read-only" in rtl.lower() and "constraint_gap" in rtl, (
        "rtl-design/SKILL.md: must mark constraints.objective as optional read-only (no constraint_gap)"
    )
    assert "datapath" in rtl.lower() and "pipelining" in rtl.lower(), (
        "rtl-design/SKILL.md: missing datapath/pipelining style context"
    )

    fpga = _flat(_read(FPGA_SKILL))
    assert "constraints.objective" in fpga, "fpga-emulation/SKILL.md: missing constraints.objective"
    assert "read-only" in fpga.lower() and "tie-breaker" in fpga.lower() and "constraint_gap" in fpga, (
        "fpga-emulation/SKILL.md: must mark constraints.objective as optional read-only tie-breaker"
    )
    assert "Fmax" in fpga and "LUT" in fpga and "BRAM" in fpga and "DSP" in fpga, (
        "fpga-emulation/SKILL.md: missing Fmax vs LUT/BRAM/DSP tie-breaker context"
    )

    mem = _flat(_read(MEMORY_IP_SKILL))
    assert "constraints.objective" in mem, "memory-ip-design/SKILL.md: missing constraints.objective"
    assert "read-only" in mem.lower() and "tie-breaker" in mem.lower() and "constraint_gap" in mem, (
        "memory-ip-design/SKILL.md: must mark constraints.objective as optional read-only tie-breaker"
    )
    for term in ("area", "access", "power", "yield", "Vmin", "ECC"):
        assert term.lower() in mem.lower(), (
            f"memory-ip-design/SKILL.md: missing {term!r} tie-breaker/hard-gate context"
        )


@pytest.mark.parametrize("domain", NON_PPA_DOMAINS)
def test_ppa_objective_supporting_or_untouched_non_ppa_skills(domain):
    """Negative boundary: non-PPA plugins must remain strictly untouched — none of
    their SKILL.md files may mention ppa_score.py or constraints.objective."""
    skills = sorted((REPO_ROOT / "plugins" / domain / "skills").glob("*/SKILL.md"))
    assert skills, f"no SKILL.md found for non-PPA domain {domain!r}"
    for path in skills:
        text = _read(path)
        assert "ppa_score.py" not in text, (
            f"{_rel(path)}: non-PPA skill unexpectedly mentions ppa_score.py"
        )
        assert "constraints.objective" not in text, (
            f"{_rel(path)}: non-PPA skill unexpectedly mentions constraints.objective"
        )


# ── Item 14: Multi-Servicer Fix Dispatch (route_to) ──────────────────────────

def test_fix_request_route_to_schema_contract():
    """$defs.fixRequest constrains route_to to implemented servicers, accepts timing/power/drc
    failure classes, defines servicer_response, and stays backward-compatible with legacy RTL
    fix_requests that omit route_to and servicer_response."""
    schema = json.loads(_read(SCHEMA))
    fr = schema["$defs"]["fixRequest"]
    props = fr["properties"]
    assert props["route_to"].get("enum") == ["rtl-design", "synthesis", "pd", "power-intent"]
    assert {"timing", "power_area", "drc_lvs"}.issubset(set(props["failure_class"]["enum"]))
    assert "servicer_response" in props
    legacy = json.loads(_read(EXAMPLES / "design_state.fix_request.json"))
    assert not list(_validator().iter_errors(legacy)), "legacy fix_request fixture must remain valid"


@pytest.mark.parametrize("name", [
    "design_state.route_to_pd.json",
    "design_state.route_to_synthesis.json",
    "design_state.route_to_power_intent.json",
])
def test_route_to_positive_examples_validate(name):
    state = json.loads(_read(EXAMPLES / name))
    errors = list(_validator().iter_errors(state))
    assert not errors, f"{name}: {[e.message for e in errors]}"


@pytest.mark.parametrize("name,expected_substr", [
    ("design_state.bad_route_to.json", "unknown-domain"),
    ("design_state.fixed_non_rtl_without_servicer_response.json", "is not of type 'object'"),
])
def test_route_to_negative_examples_rejected(name, expected_substr):
    state = json.loads(_read(EXAMPLES / "invalid" / name))
    errors = list(_validator().iter_errors(state))
    assert errors, f"{name}: expected schema rejection but validated cleanly"
    assert any(expected_substr in e.message for e in errors), (
        f"{name}: expected {expected_substr!r} in {[e.message for e in errors]}"
    )


def test_pipeline_orchestrator_multi_servicer_route_to():
    """pipeline-orchestrator dispatches servicers by route_to, checks servicer_response for
    non-RTL servicers, re-verifies sta-orchestrator, and SKILL.md documents active dispatch."""
    dispatch = _flat(_pipeline_stage("dispatch_to_producer"))
    assert "route_to" in dispatch and "rtl-design" in dispatch
    assert "chip-design-rtl:rtl-design-orchestrator" in dispatch
    assert "chip-design-synthesis:synthesis-orchestrator" in dispatch
    assert "chip-design-pd:physical-design-orchestrator" in dispatch
    assert "chip-design-power-intent:power-intent-orchestrator" in dispatch
    assert "route_to" in dispatch and "summary" in dispatch and "divergence" in dispatch.lower()

    await_c = _flat(_pipeline_stage("await_completion"))
    assert "rtl_response" in await_c and "servicer_response" in await_c

    re_verify = _flat(_pipeline_stage("re_verify"))
    assert "sta-orchestrator" in re_verify
    assert "chip-design-sta:sta-orchestrator" in re_verify

    cap = _flat(_pipeline_stage("check_iteration_cap"))
    assert "sta.signoff=true" in cap
    assert "sta-orchestrator" in cap

    pipeline_text = _read(REPO_ROOT / "plugins" / "meta" / "agents" / "pipeline-orchestrator.md")
    assert "sta_escalation" in pipeline_text

    skill_text = _read(REPO_ROOT / "plugins" / "meta" / "skills" / "pipeline-orchestration" / "SKILL.md")
    assert "servicer_response" in skill_text
    assert "chip-design-pd:physical-design-orchestrator" in skill_text
    assert "chip-design-synthesis:synthesis-orchestrator" in skill_text
    assert "chip-design-power-intent:power-intent-orchestrator" in skill_text
    assert "forward-compatible scaffolding only" not in skill_text
    assert "NOT yet implemented" not in skill_text


def test_sta_pd_synthesis_route_to_handoff():
    """STA emits fix_requests for PD ECOs (route_to: pd) and synthesis/SDC fixes
    (route_to: synthesis) and supports re-verification; PD and Synthesis implement
    fix-request-servicing mode closing via servicer_response."""
    sta = _read(REPO_ROOT / "plugins" / "sta" / "agents" / "sta-orchestrator.md")
    assert 'route_to: "pd"' in sta or '"route_to": "pd"' in sta
    assert 'route_to: "synthesis"' in sta or '"route_to": "synthesis"' in sta
    assert "fix_requests" in sta.split("## Design State", 1)[1]
    assert "refinement_request" in sta

    pd = _read(REPO_ROOT / "plugins" / "pd" / "agents" / "physical-design-orchestrator.md")
    assert 'route_to: "pd"' in pd or '"route_to": "pd"' in pd
    assert "servicer_response" in pd
    assert "fix_requests" in pd.split("## Design State", 1)[1]
    assert "claimed" in pd.split("## Behaviour Rules", 1)[1].split("<!-- BEGIN SHARED", 1)[0]

    synth = _read(REPO_ROOT / "plugins" / "synthesis" / "agents" / "synthesis-orchestrator.md")
    assert 'route_to: "synthesis"' in synth or '"route_to": "synthesis"' in synth
    assert "servicer_response" in synth
    assert "fix_requests" in synth.split("## Design State", 1)[1]
    assert "claimed" in synth.split("## Behaviour Rules", 1)[1].split("<!-- BEGIN SHARED", 1)[0]


# ── Item 12: Power Intent / UPF Plugin (chip-design-power-intent) ────────────

def test_power_intent_plugin_contract():
    """chip-design-power-intent ships plugin.json, 5-stage UPF SKILL.md, and
    power-intent-orchestrator.md with route_to: power-intent servicing mode."""
    manifest = json.loads(_read(REPO_ROOT / "plugins" / "power-intent" / ".claude-plugin" / "plugin.json"))
    assert manifest["name"] == "chip-design-power-intent"
    assert manifest["version"] == json.loads(_read(REPO_ROOT / "package.json"))["version"]

    skill = _read(REPO_ROOT / "plugins" / "power-intent" / "skills" / "power-intent" / "SKILL.md")
    for heading in (
        "## Purpose",
        "## Stage: power_architecture",
        "## Stage: upf_authoring",
        "## Stage: static_lp_checks",
        "## Stage: power_aware_sim",
        "## Stage: power_intent_signoff",
        "### Domain Rules",
        "### QoR Metrics to Evaluate",
        "### Common Issues & Fixes",
        "### Output Required",
    ):
        assert heading in skill, f"power-intent SKILL.md missing {heading}"
    assert "constraints.objective" in skill and "constraint_gap" in skill
    assert "not checked" in skill.lower()

    orch = _read(REPO_ROOT / "plugins" / "power-intent" / "agents" / "power-intent-orchestrator.md")
    assert "chip-design-power-intent:power-intent" in orch
    assert (
        "power_architecture → upf_authoring → static_lp_checks → power_aware_sim → power_intent_signoff"
        in orch
    )
    assert 'route_to: "power-intent"' in orch or '"route_to": "power-intent"' in orch
    assert "servicer_response" in orch
    assert '"power_intent"' in orch


def test_power_intent_review_fixes():
    """Verify Important final-review findings:
    (1) power-intent is a route_to servicer, not an unwired fix_request producer;
    (2) docs/MASTER_INDEX.md includes chip-design-power-intent and 17 Orchestrators / 18 Skill Files."""
    orch = _read(REPO_ROOT / "plugins" / "power-intent" / "agents" / "power-intent-orchestrator.md")
    assert 'route_to: "rtl-design"' not in orch
    assert "open `fix_request`" not in orch

    skill = _read(REPO_ROOT / "plugins" / "power-intent" / "skills" / "power-intent" / "SKILL.md")
    assert "open RTL fix" not in skill

    master_index = _read(REPO_ROOT / "docs" / "MASTER_INDEX.md")
    assert "chip-design-power-intent" in master_index
    assert "chip-design-silicon-val" in master_index
    assert "chip-design-ams" in master_index
    assert "19 Orchestrators" in master_index
    assert "20 Skill Files" in master_index


# ── Item 12: Silicon Validation / Debug Plugin (chip-design-silicon-val) ─────

def test_silicon_val_plugin_contract():
    """chip-design-silicon-val ships plugin.json, 5-stage silicon-validation SKILL.md,
    and silicon-val-orchestrator.md with honest lab/ATE fallback and no unwired fix_request."""
    manifest = json.loads(_read(REPO_ROOT / "plugins" / "silicon-val" / ".claude-plugin" / "plugin.json"))
    assert manifest["name"] == "chip-design-silicon-val"
    assert manifest["version"] == json.loads(_read(REPO_ROOT / "package.json"))["version"]

    skill = _read(REPO_ROOT / "plugins" / "silicon-val" / "skills" / "silicon-validation" / "SKILL.md")
    for heading in (
        "## Purpose",
        "## Stage: bringup_prep",
        "## Stage: ate_pattern_bringup",
        "## Stage: silicon_characterization",
        "## Stage: failure_triage",
        "## Stage: silicon_signoff",
        "### Domain Rules",
        "### QoR Metrics to Evaluate",
        "### Common Issues & Fixes",
        "### Output Required",
    ):
        assert heading in skill, f"silicon-validation SKILL.md missing {heading}"
    assert "constraints.objective" in skill and "constraint_gap" in skill
    assert "not checked" in skill.lower()

    orch = _read(REPO_ROOT / "plugins" / "silicon-val" / "agents" / "silicon-val-orchestrator.md")
    assert "chip-design-silicon-val:silicon-validation" in orch
    assert (
        "bringup_prep → ate_pattern_bringup → silicon_characterization → failure_triage → silicon_signoff"
        in orch
    )
    assert '"silicon_val"' in orch
    assert '"supersedes": null' in orch
    assert "open `fix_request`" not in orch


def test_silicon_val_review_fixes():
    """Verify Important final-review findings:
    (1) silicon-val-orchestrator Loop-Back Rules never loop back on `input_setup` (only escalate);
    (2) README.md header/At a Glance/pipeline counts match 19 plugins / 20 skills / 17 domains."""
    orch = _read(REPO_ROOT / "plugins" / "silicon-val" / "agents" / "silicon-val-orchestrator.md")
    loop_back = orch.split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    for line in loop_back.splitlines():
        if "`input_setup`" in line:
            assert "escalate" in line, f"input_setup must escalate, not loop back: {line}"

    readme = _read(REPO_ROOT / "README.md")
    assert "19 plugins · 20 skill files · 17 chip-design domains" in readme
    assert "**19** plugins | **19** orchestrator agents | **20** skills" in readme
    assert "**17** chip-design domains" in readme
    assert "The 17 design domains" in readme


# ── Item 12: AMS Integration Plugin (chip-design-ams) ────────────────────────

def test_ams_plugin_contract():
    """chip-design-ams ships plugin.json, 5-stage ams-integration SKILL.md, and
    ams-orchestrator.md with honest AMS fallback, escalate-only input_setup, and no unwired fix_request."""
    manifest = json.loads(_read(REPO_ROOT / "plugins" / "ams" / ".claude-plugin" / "plugin.json"))
    assert manifest["name"] == "chip-design-ams"
    assert manifest["version"] == json.loads(_read(REPO_ROOT / "package.json"))["version"]

    skill = _read(REPO_ROOT / "plugins" / "ams" / "skills" / "ams-integration" / "SKILL.md")
    for heading in (
        "## Purpose",
        "## Stage: analog_ip_qualification",
        "## Stage: behavioral_modeling",
        "## Stage: mixed_signal_cosim",
        "## Stage: peripheral_fw_handoff",
        "## Stage: ams_signoff",
        "### Domain Rules",
        "### QoR Metrics to Evaluate",
        "### Common Issues & Fixes",
        "### Output Required",
    ):
        assert heading in skill, f"ams-integration SKILL.md missing {heading}"
    assert "constraints.objective" in skill and "constraint_gap" in skill
    assert "not checked" in skill.lower()

    orch = _read(REPO_ROOT / "plugins" / "ams" / "agents" / "ams-orchestrator.md")
    assert "chip-design-ams:ams-integration" in orch
    assert (
        "analog_ip_qualification → behavioral_modeling → mixed_signal_cosim → peripheral_fw_handoff → ams_signoff"
        in orch
    )
    assert '"ams"' in orch
    assert '"supersedes": null' in orch
    assert "open `fix_request`" not in orch
    loop_back = orch.split("## Loop-Back Rules", 1)[1].split("\n## ", 1)[0]
    for line in loop_back.splitlines():
        if "`input_setup`" in line or "`tool_missing`" in line:
            assert "escalate" in line, f"must escalate, not loop back: {line}"


# ── Issue #165: Scoped Checkpoint Approvals ──────────────────────────────────

def test_scoped_checkpoint_approval_contract():
    """#165: approved_checkpoints[] matching is scoped by refinement_id (replay/refinement)
    or scope (standalone), never blindly global on stage alone."""
    stage_gating = _flat(
        _read(SHARED_SECTIONS).split("<!-- BLOCK stage-gating", 1)[1].split("<!-- END BLOCK", 1)[0]
    )
    for needle in (
        "Scoped approval matching (`approved_checkpoints[]`)",
        "refinement_id == refinement_replay.refinement_id",
        "Unscoped legacy entries (no `refinement_id`)",
        "refinement_id == architecture.refinement_request.requested_at",
        "an entry carrying `refinement_id` never matches a standalone run",
        "an entry carrying `scope` matches only when",
    ):
        assert needle in stage_gating, needle

    stale = _flat(
        _read(SHARED_SECTIONS).split("<!-- BLOCK stale-signoff", 1)[1].split("<!-- END BLOCK", 1)[0]
    )
    assert "whose `refinement_id` equals `refinement_replay.refinement_id`" in stale
    assert "an unscoped pre-refinement approval does not match" in stale

    skill = _flat(_read(REPO_ROOT / "plugins" / "meta" / "skills" / "pipeline-orchestration" / "SKILL.md"))
    assert "Scoped approval matching (#165)" in skill
    assert "refinement_id == refinement_replay.refinement_id" in skill

    mem_readme = _flat(_read(REPO_ROOT / "memory" / "README.md"))
    assert "scoped matching #165" in mem_readme
    assert "unscoped pre-refinement entries do not match" in mem_readme

    pipeline = _flat(_read(PIPELINE_AGENT))
    assert "pending_approval.refinement_id" in pipeline
    assert "an unscoped pre-refinement approval does not match" in pipeline


def test_replay_examples_use_scoped_checkpoint_approvals():
    """#165: halted replay example shows a pre-refinement unscoped approval not bypassing
    the replay gate; converged replay example scopes regression_signoff to refinement_id."""
    halted = json.loads(_read(EXAMPLES / "design_state.arch_refinement_replay_halted.json"))
    ref_id = halted["refinement_replay"]["refinement_id"]
    assert halted["pending_approval"]["type"] == "checkpoint"
    assert halted["pending_approval"]["refinement_id"] == ref_id
    unscoped_prior = [
        a for a in halted["approved_checkpoints"]
        if a["stage"] == "regression_signoff" and "refinement_id" not in a
    ]
    assert len(unscoped_prior) == 1, "halted example should demonstrate unscoped prior approval did not bypass replay gate"

    converged = json.loads(_read(EXAMPLES / "design_state.arch_refinement_replay_converged.json"))
    conv_ref_id = converged["refinement_replay"]["refinement_id"]
    reg_approvals = [a for a in converged["approved_checkpoints"] if a["stage"] == "regression_signoff"]
    assert len(reg_approvals) == 1
    assert reg_approvals[0].get("refinement_id") == conv_ref_id, (
        "converged example must scope regression_signoff approval to refinement_id"
    )


