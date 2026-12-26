# Power Intent / UPF Plugin (`chip-design-power-intent`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `chip-design-power-intent` as the 17th plugin covering IEEE 1801 UPF authoring, static LP checks, power-aware simulation, and `route_to: "power-intent"` fix dispatch, wired across memory, QoR trends, IDE installers, CI validation, and docs.

**Architecture:** Mirror `plugins/memory-ip/` (`plugin.json`, 5-stage `SKILL.md`, `power-intent-orchestrator.md` synced via `tools/agent_shared_sections.md`), register `"power-intent"` in `docs/design_state.schema.json` and `pipeline-orchestrator.md` `route_to` dispatch, and register the 17th domain across `memory-keeper`, `qor_trends.py`, installers, `validate.yml`, tests, and docs.

**Tech Stack:** Markdown agent/skill specifications, JSON Schema (Draft 2020-12), Bash/PowerShell/Node installers, stdlib Python (`distill.py`, `qor_trends.py`, `sync_agent_sections.py`, `set_version.py`), `pytest` + `jsonschema`.

**Spec:** `docs/superpowers/specs/2026-12-26-power-intent-upf-design.md`

## Global Constraints

- `format_version` MUST remain `"1.5"`.
- Manifest versions MUST stay `"1.11.0"` in this PR (`python3 tools/set_version.py --check` → All 19 manifests at `1.11.0`).
- Shared agent sections MUST stay in sync (`python3 tools/sync_agent_sections.py --check` → 20 targets).
- All namespaced references MUST resolve (`pytest tests/test_agent_contract.py -k test_namespaced_references_resolve`).
- Zero new runtime dependencies; all tests MUST remain fast and Docker-free.

## Review Focus

1. **Plugin count parity across CI & installers:** `.github/workflows/validate.yml` asserts `agent_count == mp_count == 17` and `len(applyto) == 17`, and `tests/test_installers.py` verifies `install.sh`, `install.ps1`, and `bin/install.mjs` stay in parity. Missing `power-intent` in any one installer or `applyto-map.json` will fail CI. (Pinned in Task 4.)
2. **Shared section sync & `OWN_DOMAIN_KEY`:** `power-intent-orchestrator.md` MUST contain all synced shared blocks (via `tools/sync_agent_sections.py`), its checkpoint gate MUST match `CHECKPOINT_GATE` regex (`power_intent_signoff`), and `OWN_DOMAIN_KEY` in `tests/test_agent_contract.py` MUST map `"power-intent": "power_intent"`. (Pinned in Tasks 1 & 4.)
3. **Open-source tool fallback honesty:** When commercial LP tools (VC LP / Conformal LP / VCS NLP) are absent, `static_lp_checks` and `power_aware_sim` MUST report unchecked items as `not checked` with the reason — never as clean. (Pinned in Task 1.)
4. **`route_to: "power-intent"` schema & `servicer_response` enforcement:** `route_to: "power-intent"` with `status: "fixed"` MUST require non-null `servicer_response` (just like `synthesis` and `pd`), while `open`/`claimed` with `servicer_response: null` MUST pass. (Pinned in Task 2.)
5. **`docs/PIPELINE.md` stage table parity:** `test_pipeline_doc_stage_table_matches_agents` checks every domain orchestrator's `## Stage Sequence` against `docs/PIPELINE.md`. Missing or mismatched stage names in `docs/PIPELINE.md` will fail `pytest`. (Pinned in Task 5.)

---

### Task 1: Core Plugin Scaffold (`plugins/power-intent/` & `.claude-plugin/marketplace.json`)

**Files:**
- Create: `plugins/power-intent/.claude-plugin/plugin.json`
- Create: `plugins/power-intent/skills/power-intent/SKILL.md`
- Create: `plugins/power-intent/agents/power-intent-orchestrator.md`
- Modify: `.claude-plugin/marketplace.json`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Produces:
  - Plugin `chip-design-power-intent` at version `"1.11.0"`
  - Skill `chip-design-power-intent:power-intent` with 5 stages (`power_architecture`, `upf_authoring`, `static_lp_checks`, `power_aware_sim`, `power_intent_signoff`)
  - Orchestrator `chip-design-power-intent:power-intent-orchestrator` with `design_state.power_intent`, checkpoint gate at `power_intent_signoff`, constraint validation at `power_architecture`, fix-request-servicing mode (`route_to: "power-intent"`), and synced shared sections.

- [ ] **Step 1: Write failing contract test `test_power_intent_plugin_contract()` in `tests/test_agent_contract.py`**

Assert:
- `plugins/power-intent/.claude-plugin/plugin.json` has `name == "chip-design-power-intent"` and `version == "1.11.0"`.
- `plugins/power-intent/skills/power-intent/SKILL.md` has required sections (`## Purpose`, `## Stage: power_architecture`, `## Stage: upf_authoring`, `## Stage: static_lp_checks`, `## Stage: power_aware_sim`, `## Stage: power_intent_signoff`, `### Domain Rules`, `### QoR Metrics to Evaluate`, `### Common Issues & Fixes`, `### Output Required`), references `constraints.objective` as optional read-only tie-breaker, and requires `not checked` reporting when commercial LP tools are unavailable.
- `plugins/power-intent/agents/power-intent-orchestrator.md` has `skills: [chip-design-power-intent:power-intent]`, exact 5-stage `## Stage Sequence`, fix-request-servicing mode (`route_to: "power-intent"` + `servicer_response`), and `power_intent` domain state block.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent_contract.py::test_power_intent_plugin_contract -v`
Expected: FAIL (`FileNotFoundError`).

- [ ] **Step 3: Create `plugin.json`, `SKILL.md`, `power-intent-orchestrator.md`, register in `.claude-plugin/marketplace.json`, and run `tools/sync_agent_sections.py`**

Create the three plugin files following `CONTRIBUTING.md` and `plugins/memory-ip/` conventions, add `chip-design-power-intent` to `.claude-plugin/marketplace.json`, then run `python3 tools/sync_agent_sections.py` so all shared blocks (`wrapper-location`, `failure-classification`, `stage-gating`, `long-running-jobs`, `memory-root`, `experience-record`, etc.) are inserted cleanly.

- [ ] **Step 4: Run verification tests**

Run: `python3 tools/sync_agent_sections.py --check && python3 tools/set_version.py --check && pytest tests/test_agent_contract.py::test_power_intent_plugin_contract -v`
Expected: `20 target(s) in sync`, `All 19 manifests at version 1.11.0`, `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add plugins/power-intent/ .claude-plugin/marketplace.json tests/test_agent_contract.py
git commit -m "feat(power-intent): add chip-design-power-intent plugin, 5-stage UPF skill, and orchestrator"
```

---

### Task 2: Schema & Pipeline `route_to: "power-intent"` Integration

**Files:**
- Modify: `docs/design_state.schema.json`
- Modify: `plugins/meta/agents/pipeline-orchestrator.md`
- Modify: `plugins/meta/skills/pipeline-orchestration/SKILL.md`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/design_state.route_to_power_intent.json`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `chip-design-power-intent:power-intent-orchestrator` from Task 1.
- Produces:
  - `$defs.fixRequest.properties.route_to.enum`: `["rtl-design", "synthesis", "pd", "power-intent"]`
  - `allOf` guard requiring non-null `servicer_response` for `route_to ∈ {"synthesis", "pd", "power-intent"}` when `status == "fixed"`
  - `pipeline-orchestrator.md` `dispatch_to_producer` mapping `power-intent` → `chip-design-power-intent:power-intent-orchestrator`.

- [ ] **Step 1: Add `design_state.route_to_power_intent.json` and update `route_to` tests in `tests/test_agent_contract.py`**

Update `test_fix_request_route_to_schema_contract()` to assert `route_to.enum == ["rtl-design", "synthesis", "pd", "power-intent"]`, add `design_state.route_to_power_intent.json` to `test_route_to_positive_examples_validate`, and assert `"chip-design-power-intent:power-intent-orchestrator"` in `test_pipeline_orchestrator_multi_servicer_route_to()`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `PY_SP=$(python3 -c 'import jsonschema, os; print(os.path.dirname(os.path.dirname(jsonschema.__file__)))') && PYTHONPATH="$PY_SP" pytest tests/test_agent_contract.py -k "route_to" -v`
Expected: FAIL.

- [ ] **Step 3: Update `docs/design_state.schema.json`, `pipeline-orchestrator.md`, and `pipeline-orchestration/SKILL.md`**

Add `"power-intent"` to `route_to.enum` and the `allOf` conditional in `docs/design_state.schema.json`; add `power-intent` → `chip-design-power-intent:power-intent-orchestrator` in `pipeline-orchestrator.md` (`dispatch_to_producer`, `await_completion`, `check_iteration_cap`, Behaviour Rules 4 & 6) and `pipeline-orchestration/SKILL.md`.

- [ ] **Step 4: Run verification tests**

Run: `PY_SP=$(python3 -c 'import jsonschema, os; print(os.path.dirname(os.path.dirname(jsonschema.__file__)))') && PYTHONPATH="$PY_SP" pytest tests/test_agent_contract.py -k "route_to or namespaced_references" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/design_state.schema.json plugins/meta/ tests/test_agent_contract.py
git commit -m "feat(meta): add power-intent servicer to fix_request.route_to schema and dispatch"
```

---

### Task 3: Memory, Distill, and QoR Trends Integration

**Files:**
- Create: `memory/power-intent/knowledge.md`
- Modify: `memory/README.md`
- Modify: `plugins/infrastructure/skills/memory-keeper/distill.py`
- Modify: `plugins/infrastructure/skills/memory-keeper/memory_root.py`
- Modify: `plugins/infrastructure/skills/memory-keeper/SKILL.md`
- Modify: `tools/qor_trends.py`
- Test: `tests/test_distill.py`, `tests/test_qor_trends.py`

**Interfaces:**
- Produces:
  - `memory/power-intent/knowledge.md`
  - `"power-intent"` registered in `distill.VALID_DOMAINS`, `distill.METRIC_FIELDS`, `memory_root.KNOWN_DOMAINS`, and `qor_trends.DOMAINS`/`DOMAIN_METRICS`.

- [ ] **Step 1: Add failing tests in `tests/test_distill.py` and `tests/test_qor_trends.py`**

Assert `"power-intent"` is in `distill.VALID_DOMAINS` and `distill.METRIC_FIELDS`, and in `qor_trends.DOMAINS` and `qor_trends.DOMAIN_METRICS`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_distill.py tests/test_qor_trends.py -k "power_intent" -v`
Expected: FAIL.

- [ ] **Step 3: Create `memory/power-intent/knowledge.md` and update `memory/README.md`, `distill.py`, `memory_root.py`, `memory-keeper/SKILL.md`, and `tools/qor_trends.py`**

Add `"power-intent"` with metrics `["power_domains", "static_lp_errors", "missing_iso_count", "missing_ls_count", "pa_sim_pass_rate_pct"]` to `distill.py` and `qor_trends.py`, add `"power-intent"` to `memory_root.py`, `memory-keeper/SKILL.md`, and `memory/README.md`.

- [ ] **Step 4: Run memory and QoR trends test suites**

Run: `pytest tests/test_distill.py tests/test_qor_trends.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add memory/ plugins/infrastructure/skills/memory-keeper/ tools/qor_trends.py tests/test_distill.py tests/test_qor_trends.py
git commit -m "feat(memory): register power-intent domain in memory-keeper and qor_trends"
```

---

### Task 4: IDE Installers, `validate.yml` (16 → 17), and Contract Parity

**Files:**
- Modify: `install.sh`
- Modify: `install.ps1`
- Modify: `bin/install.mjs`
- Modify: `ides/copilot/applyto-map.json`
- Modify: `ides/codex/AGENTS.md`
- Modify: `ides/gemini/gemini-header.md`
- Modify: `.github/workflows/validate.yml`
- Modify: `tests/test_agent_contract.py` (`OWN_DOMAIN_KEY`)

**Interfaces:**
- Consumes: `plugins/power-intent/` from Task 1.
- Produces: full installer parity (`install.sh`, `install.ps1`, `bin/install.mjs`, Copilot/Codex/Gemini) and CI `validate.yml` asserting 17 agents/marketplace entries/applyto domains.

- [ ] **Step 1: Run `tests/test_installers.py` and `test_every_domain_agent_has_an_own_domain_key` to confirm current failures**

Run: `pytest tests/test_installers.py tests/test_agent_contract.py -k "own_domain_key or installer" -v`
Expected: FAIL (`power-intent` missing from `OWN_DOMAIN_KEY` and/or installers).

- [ ] **Step 2: Update `install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`, `.github/workflows/validate.yml`, and `tests/test_agent_contract.py`**

- Add `chip-design-power-intent` / `power-intent` (`chip-power-intent`, `Power Intent / UPF`) to `install.sh`, `install.ps1`, `bin/install.mjs`.
- Add `"power-intent": "**/*.upf,**/upf/**,**/*power_intent*,**/power-intent/**,**/power_intent/**,plugins/power-intent/**"` to `ides/copilot/applyto-map.json`.
- Add `power-intent` to `ides/codex/AGENTS.md` and `ides/gemini/gemini-header.md`.
- Update `.github/workflows/validate.yml` count checks from `16` to `17`.
- Add `"power-intent": "power_intent"` to `OWN_DOMAIN_KEY` in `tests/test_agent_contract.py`.

- [ ] **Step 3: Run installer and contract tests**

Run: `pytest tests/test_installers.py tests/test_agent_contract.py -k "own_domain_key or checkpoint_gate or installer" -v`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add install.sh install.ps1 bin/install.mjs ides/ .github/workflows/validate.yml tests/test_agent_contract.py
git commit -m "feat(installers): register chip-design-power-intent across IDEs and update CI counts to 17"
```

---

### Task 5: Docs (`PIPELINE.md`, `MASTER_INDEX.md`, `README.md`, `FUTURE_WORK.md`) & Full Verification

**Files:**
- Modify: `docs/PIPELINE.md`
- Modify: `docs/MASTER_INDEX.md`
- Modify: `README.md`
- Modify: `FUTURE_WORK.md`

**Interfaces:**
- Consumes: completed plugin and stage sequence from Tasks 1–4.
- Produces: accurate documentation and passing `test_pipeline_doc_stage_table_matches_agents` + full CI parity.

- [ ] **Step 1: Update `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, and `FUTURE_WORK.md`**

- Add `power-intent` row (`power_architecture → upf_authoring → static_lp_checks → power_aware_sim → power_intent_signoff`) to `docs/PIPELINE.md` stage sequence table and mention `route_to: "power-intent"` in Cross-Domain Loops.
- Add `chip-design-power-intent` to `docs/MASTER_INDEX.md` and `README.md`.
- Note *Power Intent / UPF* as implemented (`chip-design-power-intent`, 17th plugin) in `FUTURE_WORK.md` Item 12 (mirroring the Memory IP note).

- [ ] **Step 2: Run full repository verification gates (including `validate.yml` count check)**

Run:
```bash
python3 tools/sync_agent_sections.py --check
python3 tools/set_version.py --check
PY_SP=$(python3 -c 'import jsonschema, os; print(os.path.dirname(os.path.dirname(jsonschema.__file__)))')
PYTHONPATH="$PY_SP" pytest tests/ -q
```
Expected:
- `20 target(s) in sync with tools/agent_shared_sections.md`
- `All 19 manifests at version 1.11.0`
- All tests pass (0 failures).

- [ ] **Step 3: Commit**

```bash
git add docs/PIPELINE.md docs/MASTER_INDEX.md README.md FUTURE_WORK.md
git commit -m "docs: document chip-design-power-intent in PIPELINE, MASTER_INDEX, README, and FUTURE_WORK"
```
