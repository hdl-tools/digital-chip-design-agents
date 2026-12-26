# Silicon Validation / Debug Plugin (`chip-design-silicon-val`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `chip-design-silicon-val` as the 18th plugin covering post-silicon bring-up, ATE pattern bring-up, PVT shmoo characterization, scan-dump failure triage, and production silicon sign-off, wired across memory, QoR trends, IDE installers, CI validation, and docs.

**Architecture:** Mirror `plugins/power-intent/` (`plugin.json` at `1.12.0`, 5-stage `SKILL.md` with canonical Pre-run Context, `silicon-val-orchestrator.md` with canonical Memory section and synced shared sections), then register `"silicon-val"` across `memory-keeper`, `qor_trends.py`, installers, `validate.yml` (`17` → `18`), tests, and docs.

**Tech Stack:** Markdown agent/skill specifications, Bash/PowerShell/Node installers, stdlib Python (`distill.py`, `qor_trends.py`, `sync_agent_sections.py`, `set_version.py`), `pytest`.

**Spec:** `docs/superpowers/specs/2026-12-26-silicon-validation-design.md`

## Global Constraints

- `format_version` MUST remain `"1.5"`.
- Manifest versions MUST stay `"1.12.0"` in this PR (`python3 tools/set_version.py --check` → All 20 manifests at `1.12.0`).
- Shared agent sections MUST stay in sync (`python3 tools/sync_agent_sections.py --check` → 21 targets).
- All namespaced references MUST resolve (`test_namespaced_references_resolve`).
- Zero new runtime dependencies; all tests MUST remain fast and Docker-free.

## Review Focus

1. **Plugin count parity across CI, installers, and contract tests:** `.github/workflows/validate.yml` (`18`), `tests/test_distill.py` (`18`), `tests/test_agent_contract.py` (`ORCHESTRATORS == 18`, `DOMAIN_SKILLS_WITH_MEM == 16`, `domain_agents == 17`, `plugins == 18`, `OWN_DOMAIN_KEY`), `install.sh`, `install.ps1`, `bin/install.mjs`, and `applyto-map.json` MUST all agree on 18 plugins. (Pinned in Tasks 2–4.)
2. **Canonical Memory & Pre-run Context blocks:** `silicon-val-orchestrator.md` MUST use the exact canonical `## Memory` paragraph (`supersedes: null`, absent-knowledge note) and `SKILL.md` MUST use the exact canonical `## Pre-run Context` lookup block. (Pinned in Task 1.)
3. **Honest hardware/ATE fallback & sign-off integrity:** When ATE/lab hardware is unavailable, `ate_pattern_bringup` and `silicon_characterization` MUST report unchecked items as `not checked` with reason and withhold `silicon_val.signoff=true` unless explicitly user-waived. (Pinned in Task 1.)
4. **No unwired `fix_request` producer claim:** `silicon-val-orchestrator.md` MUST escalate silicon bugs via `history[]` + triage report per Stage Gating item 4 — never instruct itself to open an unwired `fix_request`. (Pinned in Task 1.)
5. **`docs/PIPELINE.md` & `docs/MASTER_INDEX.md` parity:** `docs/PIPELINE.md` MUST list the exact 5-stage sequence (`bringup_prep → ate_pattern_bringup → silicon_characterization → failure_triage → silicon_signoff`) and `docs/MASTER_INDEX.md` MUST include `chip-design-silicon-val` and `18 Orchestrators | 15 Flow Documents | 19 Skill Files`. (Pinned in Task 4.)

---

### Task 1: Core Plugin Scaffold (`plugins/silicon-val/` & `.claude-plugin/marketplace.json`)

**Files:**
- Create: `plugins/silicon-val/.claude-plugin/plugin.json`
- Create: `plugins/silicon-val/skills/silicon-validation/SKILL.md`
- Create: `plugins/silicon-val/agents/silicon-val-orchestrator.md`
- Modify: `.claude-plugin/marketplace.json`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Produces:
  - Plugin `chip-design-silicon-val` at version `"1.12.0"`
  - Skill `chip-design-silicon-val:silicon-validation` with 5 stages (`bringup_prep`, `ate_pattern_bringup`, `silicon_characterization`, `failure_triage`, `silicon_signoff`)
  - Orchestrator `chip-design-silicon-val:silicon-val-orchestrator` with `design_state.silicon_val`, checkpoint gate at `silicon_signoff`, constraint validation at `bringup_prep`, canonical `## Memory` section, and synced shared sections.

- [ ] **Step 1: Write failing contract test `test_silicon_val_plugin_contract()` in `tests/test_agent_contract.py`**

Assert manifest name/version, all 5 stage headings + required sections in `SKILL.md`, `not checked` honest fallback rule, `constraints.objective` read-only tie-breaker, exact 5-stage sequence in `silicon-val-orchestrator.md`, `"silicon_val"` domain state block, `"supersedes": null`, and absence of unwired `open \`fix_request\``.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent_contract.py::test_silicon_val_plugin_contract -v`
Expected: FAIL (`FileNotFoundError`).

- [ ] **Step 3: Create `plugin.json`, `SKILL.md`, `silicon-val-orchestrator.md`, update `.claude-plugin/marketplace.json`, and run `tools/sync_agent_sections.py`**

Follow `plugins/power-intent/` canonical structure (including exact Pre-run Context and `## Memory` blocks) and run `python3 tools/sync_agent_sections.py`.

- [ ] **Step 4: Run verification tests**

Run: `python3 tools/sync_agent_sections.py --check && python3 tools/set_version.py --check && pytest tests/test_agent_contract.py::test_silicon_val_plugin_contract -v`
Expected: `21 target(s) in sync`, `All 20 manifests at version 1.12.0`, `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add plugins/silicon-val/ .claude-plugin/marketplace.json tests/test_agent_contract.py
git commit -m "feat(silicon-val): add chip-design-silicon-val plugin, 5-stage skill, and orchestrator"
```

---

### Task 2: Memory, Distill, and QoR Trends Integration

**Files:**
- Create: `memory/silicon-val/knowledge.md`
- Modify: `memory/README.md`
- Modify: `plugins/infrastructure/skills/memory-keeper/distill.py`
- Modify: `plugins/infrastructure/skills/memory-keeper/memory_root.py`
- Modify: `plugins/infrastructure/skills/memory-keeper/SKILL.md`
- Modify: `tools/qor_trends.py`
- Test: `tests/test_distill.py`, `tests/test_qor_trends.py`

**Interfaces:**
- Produces: `"silicon-val"` registered in `distill.VALID_DOMAINS`/`METRIC_FIELDS`, `memory_root.DOMAINS`, `qor_trends.VALID_DOMAINS`/`NUMERIC_METRICS`/`HIGHER_IS_BETTER`.

- [ ] **Step 1: Add failing tests in `tests/test_distill.py` (including count `17` → `18`) and `tests/test_qor_trends.py`**

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_distill.py tests/test_qor_trends.py -k "silicon_val" -v`
Expected: FAIL.

- [ ] **Step 3: Create `memory/silicon-val/knowledge.md` and update `memory/README.md`, `distill.py`, `memory_root.py`, `memory-keeper/SKILL.md`, and `tools/qor_trends.py`**

Register `"silicon-val"` with metrics `["ate_pattern_pass_pct", "vmin_v", "fmax_mhz", "silicon_power_mw", "open_errata_count"]` (`ate_pattern_pass_pct` and `fmax_mhz` in `HIGHER_IS_BETTER`).

- [ ] **Step 4: Run memory and QoR trends test suites**

Run: `pytest tests/test_distill.py tests/test_qor_trends.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add memory/ plugins/infrastructure/skills/memory-keeper/ tools/qor_trends.py tests/test_distill.py tests/test_qor_trends.py
git commit -m "feat(memory): register silicon-val domain in memory-keeper and qor_trends"
```

---

### Task 3: IDE Installers, `validate.yml` (`17` → `18`), and Contract Parity

**Files:**
- Modify: `install.sh`
- Modify: `install.ps1`
- Modify: `bin/install.mjs`
- Modify: `ides/copilot/applyto-map.json`
- Modify: `ides/codex/AGENTS.md`
- Modify: `ides/gemini/gemini-header.md`
- Modify: `.github/workflows/validate.yml`
- Modify: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `plugins/silicon-val/` from Task 1.
- Produces: full installer parity (`install.sh`, `install.ps1`, `bin/install.mjs`, Copilot/Codex/Gemini), `validate.yml` asserting 18 plugins/agents/applyto, and updated contract test counts (`OWN_DOMAIN_KEY`, `ORCHESTRATORS == 18`, `DOMAIN_SKILLS_WITH_MEM == 16`, `domain_agents == 17`, `plugins == 18`).

- [ ] **Step 1: Verify `test_every_domain_agent_has_an_own_domain_key` fails before update**

Run: `pytest tests/test_agent_contract.py -k "own_domain_key" -v`
Expected: FAIL.

- [ ] **Step 2: Update `install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`, `.github/workflows/validate.yml`, and `tests/test_agent_contract.py`**

- [ ] **Step 3: Run installer and contract tests**

Run: `pytest tests/test_installers.py tests/test_agent_contract.py -k "own_domain_key or checkpoint_gate or memory_root_paragraph or resolver_lookup or every_manifest_carries" -v`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add install.sh install.ps1 bin/install.mjs ides/ .github/workflows/validate.yml tests/test_agent_contract.py
git commit -m "feat(installers): register chip-design-silicon-val across IDEs and update CI counts to 18"
```

---

### Task 4: Docs (`PIPELINE.md`, `MASTER_INDEX.md`, `README.md`, `FUTURE_WORK.md`) & Full Verification

**Files:**
- Modify: `docs/PIPELINE.md`
- Modify: `docs/MASTER_INDEX.md`
- Modify: `README.md`
- Modify: `FUTURE_WORK.md`

**Interfaces:**
- Consumes: completed plugin and stage sequence from Tasks 1–3.
- Produces: accurate documentation and full green test suite.

- [ ] **Step 1: Update `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, and `FUTURE_WORK.md`**

- Add `Silicon validation` row (`bringup_prep → ate_pattern_bringup → silicon_characterization → failure_triage → silicon_signoff`) to `docs/PIPELINE.md`.
- Add `chip-design-silicon-val` to `docs/MASTER_INDEX.md` and update totals to `18 Orchestrators | 15 Flow Documents | 19 Skill Files`.
- Add `chip-design-silicon-val` to `README.md` (updating header/registry counts to 18 plugins / 19 skill files / 16 chip-design domains).
- Mark *Silicon Validation / Debug* implemented (`chip-design-silicon-val`, 18th plugin) in `FUTURE_WORK.md` Item 12.

- [ ] **Step 2: Run full repository verification gates**

Run:
```bash
python3 tools/sync_agent_sections.py --check
python3 tools/set_version.py --check
PY_SP=$(python3 -c 'import jsonschema, os; print(os.path.dirname(os.path.dirname(jsonschema.__file__)))')
PYTHONPATH="$PY_SP" pytest tests/ -q
```
Expected:
- `21 target(s) in sync with tools/agent_shared_sections.md`
- `All 20 manifests at version 1.12.0`
- All tests pass (0 failures).

- [ ] **Step 3: Commit**

```bash
git add docs/PIPELINE.md docs/MASTER_INDEX.md README.md FUTURE_WORK.md
git commit -m "docs: document chip-design-silicon-val in PIPELINE, MASTER_INDEX, README, and FUTURE_WORK"
```
