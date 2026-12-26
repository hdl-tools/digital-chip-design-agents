# AMS Integration Plugin (`chip-design-ams`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `chip-design-ams` as the 19th plugin covering analog IP view qualification, RNM/Verilog-A behavioral modeling, mixed-signal co-simulation, analog peripheral firmware/PD handoff, and AMS integration sign-off, wired across memory, QoR trends, IDE installers, CI validation, and docs.

**Architecture:** Mirror `plugins/silicon-val/` (`plugin.json` at `1.12.0`, 5-stage `SKILL.md` with canonical Pre-run Context, `ams-orchestrator.md` with canonical Memory section, `refinement_replay` in Design State Read, `input_setup` escalate-only, and synced shared sections), then register `"ams"` across `memory-keeper`, `qor_trends.py`, installers, `validate.yml` (`18` → `19`), tests, and docs.

**Tech Stack:** Markdown agent/skill specifications, Bash/PowerShell/Node installers, stdlib Python (`distill.py`, `qor_trends.py`, `sync_agent_sections.py`, `set_version.py`), `pytest`.

**Spec:** `docs/superpowers/specs/2026-12-26-ams-integration-design.md`

## Global Constraints

- `format_version` MUST remain `"1.5"`.
- Manifest versions MUST stay `"1.12.0"` in this PR (`python3 tools/set_version.py --check` → All 21 manifests at `1.12.0`).
- Shared agent sections MUST stay in sync (`python3 tools/sync_agent_sections.py --check` → 22 targets).
- All namespaced references MUST resolve (`test_namespaced_references_resolve`).
- `input_setup` and `tool_missing` MUST only escalate (never loop back).
- Zero new runtime dependencies; all tests MUST remain fast and Docker-free.

## Review Focus

1. **Plugin count parity across CI, installers, docs, and contract tests:** `.github/workflows/validate.yml` (`19`), `tests/test_distill.py` (`19`), `tests/test_agent_contract.py` (`ORCHESTRATORS == 19`, `DOMAIN_SKILLS_WITH_MEM == 17`, `domain_agents == 18`, `plugins == 19`, `OWN_DOMAIN_KEY`), `README.md` (`19 plugins · 20 skill files · 17 chip-design domains`), `docs/MASTER_INDEX.md` (`19 Orchestrators | 15 Flow Documents | 20 Skill Files`), `install.sh`, `install.ps1`, `bin/install.mjs`, and `applyto-map.json` MUST all agree. (Pinned in Tasks 2–4.)
2. **Canonical Memory, Pre-run Context, and Design State Read:** `ams-orchestrator.md` MUST use the exact canonical `## Memory` block (`supersedes: null`, absent-knowledge note) and extract `pending_approval`, `refinement_replay`, `approved_checkpoints`, `ams`; `SKILL.md` MUST use the exact canonical `## Pre-run Context` lookup block. (Pinned in Task 1.)
3. **Honest AMS co-sim fallback & sign-off integrity:** When AMS co-sim engines are unavailable, `mixed_signal_cosim` MUST report unchecked items as `not checked` with reason and withhold `ams.signoff=true` unless explicitly user-waived. (Pinned in Task 1.)
4. **Failure classification consistency:** `ams-orchestrator.md` Loop-Back Rules MUST never pair `input_setup` or `tool_missing` with a loop-back arrow (only `→ escalate`), and MUST NOT claim an unwired `fix_request` producer path. (Pinned in Task 1.)
5. **`docs/PIPELINE.md` stage table parity:** `docs/PIPELINE.md` MUST list the exact 5-stage sequence (`analog_ip_qualification → behavioral_modeling → mixed_signal_cosim → peripheral_fw_handoff → ams_signoff`). (Pinned in Task 4.)

---

### Task 1: Core Plugin Scaffold (`plugins/ams/` & `.claude-plugin/marketplace.json`)

**Files:**
- Create: `plugins/ams/.claude-plugin/plugin.json`
- Create: `plugins/ams/skills/ams-integration/SKILL.md`
- Create: `plugins/ams/agents/ams-orchestrator.md`
- Modify: `.claude-plugin/marketplace.json`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Produces:
  - Plugin `chip-design-ams` at version `"1.12.0"`
  - Skill `chip-design-ams:ams-integration` with 5 stages (`analog_ip_qualification`, `behavioral_modeling`, `mixed_signal_cosim`, `peripheral_fw_handoff`, `ams_signoff`)
  - Orchestrator `chip-design-ams:ams-orchestrator` with `design_state.ams`, checkpoint gate at `ams_signoff`, constraint validation at `analog_ip_qualification`, canonical `## Memory` section, `refinement_replay` in Design State Read, escalate-only `input_setup`/`tool_missing`, and synced shared sections.

- [ ] **Step 1: Write failing contract test `test_ams_plugin_contract()` in `tests/test_agent_contract.py`**
- [ ] **Step 2: Run test to verify it fails (`FileNotFoundError`)**
- [ ] **Step 3: Create `plugin.json`, `SKILL.md`, `ams-orchestrator.md`, update `.claude-plugin/marketplace.json`, and run `python3 tools/sync_agent_sections.py`**
- [ ] **Step 4: Verify `22 target(s) in sync`, `All 21 manifests at version 1.12.0`, and `test_ams_plugin_contract` PASS**
- [ ] **Step 5: Commit `feat(ams): add chip-design-ams plugin, 5-stage skill, and orchestrator`**

---

### Task 2: Memory, Distill, and QoR Trends Integration

**Files:**
- Create: `memory/ams/knowledge.md`
- Modify: `memory/README.md`
- Modify: `plugins/infrastructure/skills/memory-keeper/distill.py`
- Modify: `plugins/infrastructure/skills/memory-keeper/memory_root.py`
- Modify: `plugins/infrastructure/skills/memory-keeper/SKILL.md`
- Modify: `tools/qor_trends.py`
- Test: `tests/test_distill.py`, `tests/test_qor_trends.py`

**Interfaces:**
- Produces: `"ams"` registered in `distill.VALID_DOMAINS`/`METRIC_FIELDS`, `memory_root.DOMAINS`, `qor_trends.VALID_DOMAINS`/`NUMERIC_METRICS`/`HIGHER_IS_BETTER` (`analog_blocks_qualified`, `view_qa_errors`, `model_correlation_err_pct`, `cosim_pass_rate_pct`, `open_ams_issues`).

- [ ] **Step 1: Add failing tests in `tests/test_distill.py` (count `18` → `19`) and `tests/test_qor_trends.py`**
- [ ] **Step 2: Run tests to verify they fail**
- [ ] **Step 3: Create `memory/ams/knowledge.md` and update `memory/README.md`, `distill.py`, `memory_root.py`, `memory-keeper/SKILL.md`, and `tools/qor_trends.py`**
- [ ] **Step 4: Run `pytest tests/test_distill.py tests/test_qor_trends.py -q` and verify PASS**
- [ ] **Step 5: Commit `feat(memory): register ams domain in memory-keeper and qor_trends`**

---

### Task 3: IDE Installers, `validate.yml` (`18` → `19`), and Contract Parity

**Files:**
- Modify: `install.sh`, `install.ps1`, `bin/install.mjs`
- Modify: `ides/copilot/applyto-map.json`, `ides/codex/AGENTS.md`, `ides/gemini/gemini-header.md`
- Modify: `.github/workflows/validate.yml`
- Modify: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `plugins/ams/` from Task 1.
- Produces: full installer parity, `validate.yml` asserting 19 plugins/agents/applyto, and updated contract test counts (`OWN_DOMAIN_KEY`, `ORCHESTRATORS == 19`, `DOMAIN_SKILLS_WITH_MEM == 17`, `domain_agents == 18`, `plugins == 19`).

- [ ] **Step 1: Verify `test_every_domain_agent_has_an_own_domain_key` fails before update**
- [ ] **Step 2: Update `install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`, `.github/workflows/validate.yml`, and `tests/test_agent_contract.py`**
- [ ] **Step 3: Run installer & contract tests and verify PASS**
- [ ] **Step 4: Commit `feat(installers): register chip-design-ams across IDEs and update CI counts to 19`**

---

### Task 4: Docs (`PIPELINE.md`, `MASTER_INDEX.md`, `README.md`, `FUTURE_WORK.md`) & Full Verification

**Files:**
- Modify: `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, `FUTURE_WORK.md`

**Interfaces:**
- Consumes: completed plugin and stage sequence from Tasks 1–3.
- Produces: accurate documentation (all 19-plugin / 20-skill / 17-domain counts updated) and full green test suite.

- [ ] **Step 1: Update `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, and `FUTURE_WORK.md`**
- [ ] **Step 2: Run full verification (`sync_agent_sections.py --check`, `set_version.py --check`, `PYTHONPATH="$PY_SP" pytest tests/ -q`) and verify 0 failures**
- [ ] **Step 3: Commit `docs: document chip-design-ams in PIPELINE, MASTER_INDEX, README, and FUTURE_WORK`**
