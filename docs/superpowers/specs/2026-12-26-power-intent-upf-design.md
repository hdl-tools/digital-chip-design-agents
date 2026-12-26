# Power Intent / UPF Plugin (`chip-design-power-intent`) — Design Spec

**Date:** 2026-12-26
**Status:** Approved (Approach A)
**Tracks:** `FUTURE_WORK.md` Item 12 (first adjacent domain — 17th plugin)

## Intent & Why

Multi-voltage and low-power digital designs (mobile, IoT, SoC subsystems) require IEEE 1801 UPF (Unified Power Format) authoring, power-state table (PST) verification, isolation/level-shifter/retention/power-switch strategies, and power-aware simulation. None of the existing 16 plugins owns UPF end-to-end: RTL, Synthesis, PD, STA, and DFT each consume UPF downstream without an authoritative producer.

Adding `chip-design-power-intent` as the 17th plugin fills the highest-priority gap in `FUTURE_WORK.md` Item 12 and integrates directly with `1.11.0`'s PPA objective scoring and Item 14's `fix_request.route_to` multi-servicer dispatch.

## Goals, Non-Goals, Anti-Goals

- **Goals:**
  - Ship `plugins/power-intent/` (`chip-design-power-intent`) with `plugin.json`, 5-stage `SKILL.md`, and `power-intent-orchestrator.md` synced via `tools/agent_shared_sections.md`.
  - Own the 5-stage power intent flow: `power_architecture → upf_authoring → static_lp_checks → power_aware_sim → power_intent_signoff`.
  - Register `"power-intent"` in `docs/design_state.schema.json` (`fixRequest.route_to` enum) and `pipeline-orchestrator.md` (`dispatch_to_producer` routing table) with fix-request-servicing mode in `power-intent-orchestrator.md` closing via `servicer_response`.
  - Integrate with `memory/power-intent/`, `memory-keeper` (`distill.py`, `memory_root.py`, `SKILL.md`), `tools/qor_trends.py`, all IDE installers (`install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`), `.claude-plugin/marketplace.json`, `.github/workflows/validate.yml` (16 → 17), `docs/PIPELINE.md`, `README.md`, and `FUTURE_WORK.md`.
- **Non-Goals:**
  - Owning gate-level synthesis cell mapping (`synthesis`), physical power-grid/switch placement & IR drop (`pd`), multi-voltage timing (`sta`), or scan/retention DFT wiring (`dft`).
  - Adding a new Python CLI or external dependency; all tooling remains stdlib-only and CI remains Docker-free.
  - Bumping manifest versions inside this feature PR (stays at `1.11.0`; `v1.12.0` release PR bumps all 19 manifests together via `tools/set_version.py 1.12.0`).
- **Anti-Goals:**
  - Breaking existing 16 plugins, shared sections, or `format_version: "1.5"` fixtures.
  - Letting `power-intent-orchestrator` skip static LP checks or falsely report power-aware simulation clean when only behavioral RTL sim ran without UPF corruption semantics.

## Constraints

- `format_version` remains `"1.5"`.
- Manifest version stays `"1.11.0"` in this PR (`python3 tools/set_version.py --check` must pass with 19 manifests at `1.11.0`).
- Shared sections stay in sync (`python3 tools/sync_agent_sections.py --check` → 20 targets).
- All namespaced `chip-design-<plugin>:<component>` references resolve (`test_namespaced_references_resolve`).
- `test_pipeline_doc_stage_table_matches_agents` and `test_every_domain_agent_has_an_own_domain_key` pass.

## Approaches Considered

1. **Approach A (Selected): Full 17th plugin (`chip-design-power-intent`) + `route_to: "power-intent"` integration.**
   - Mirrors `chip-design-memory-ip` across all installers, memory, CI, and docs, and plugs directly into Item 14's `route_to` dispatch loop.
2. **Approach B (Standalone 17th plugin without `route_to`):**
   - Rejected because it misses immediate synergy with Item 14 for ~20 lines of wiring.
3. **Approach C (Embed UPF skill inside `synthesis` or `pd`):**
   - Rejected because UPF spans RTL, verification, synthesis, PD, and STA; embedding it violates clean domain ownership.

## Design Summary

### 1. Plugin & Orchestrator (`plugins/power-intent/`)
- **`plugin.json`:** `name: "chip-design-power-intent"`, `version: "1.11.0"`, `skills: ["./skills/power-intent"]`, `agents: ["./agents/power-intent-orchestrator.md"]`, canonical author/homepage/repository/license.
- **`SKILL.md` (`name: power-intent`):** 5 stages with Domain Rules, QoR Metrics to Evaluate, Common Issues & Fixes, and Output Required:
  1. `power_architecture` — Power domains, supply sets/voltages, Power State Table (PST), always-on boundaries, retention/isolation/level-shifter budget, optional `constraints.objective` read-only tie-breaker (e.g. `low_power` favors deeper power-gating/retention; `low_area` avoids unnecessary retention flops; never triggers `constraint_gap`).
  2. `upf_authoring` — IEEE 1801 (UPF 2.1/3.0) authoring (`create_power_domain`, `create_supply_set`, `set_isolation`, `set_level_shifter`, `set_retention`, `create_power_switch`, `add_power_state` / PST), clean RTL/UPF separation, lint/syntax check.
  3. `static_lp_checks` — Static structural low-power verification (Synopsys VC LP, Cadence Conformal Low Power, Siemens Questa PA / SpyGlass LP; open-source UPF syntax/Tcl structural audit when proprietary LP tools are absent — explicitly tagged `not checked` for missing checks, never reported clean). Zero missing isolation, missing level shifter, illegal domain crossing, or floating supply errors.
  4. `power_aware_sim` — Power-aware dynamic simulation (VCS NLP, Xcelium PA, Questa PA, MVSIM): power-down corruption, isolation clamp verification, retention save/restore sequences, power-up sequencing, and negative control (disable one isolation rule to prove PA corruption is active).
  5. `power_intent_signoff` — Final UPF handoff package for Synthesis, PD, STA, and DFT (`upf_file`, PST summary, static LP report, PA sim pass/not-run status, `power_intent.signoff=true`).
- **`power-intent-orchestrator.md`:**
  - `name: power-intent-orchestrator`, `model: sonnet`, `effort: high`, `maxTurns: 60`, `skills: [chip-design-power-intent:power-intent]`.
  - Stage sequence: `power_architecture → upf_authoring → static_lp_checks → power_aware_sim → power_intent_signoff`.
  - Loop-Back Rules with failure classes (`power_area`, `connectivity`, `functional`, `input_setup`, `tool_missing`, `spec_gap`).
  - Behaviour Rules: checkpoint gate at `power_intent_signoff`, constraint validation at `power_architecture` (required: `power.power_mw`, `pvt_corners`; optional `constraints.objective`), fix-request-servicing mode for `route_to: "power-intent"` closing via `servicer_response`, memory read/write (`<MEM>/power-intent/`), Design State read/write (`design_state.power_intent`).
  - Synced shared sections via `python3 tools/sync_agent_sections.py`.

### 2. Schema & Multi-Servicer `route_to` Integration
- `docs/design_state.schema.json`: extend `$defs.fixRequest.properties.route_to.enum` and the `allOf` non-RTL `servicer_response` guard to include `"power-intent"` (`["rtl-design", "synthesis", "pd", "power-intent"]`).
- `plugins/meta/agents/pipeline-orchestrator.md` & `SKILL.md`: add `power-intent` → `chip-design-power-intent:power-intent-orchestrator` in `dispatch_to_producer`, `await_completion`, `check_iteration_cap`, and Ownership Rules.
- Add positive fixture `design_state.route_to_power_intent.json`.

### 3. Memory, Distill, QoR Trends, Installers, CI & Docs
- `memory/power-intent/knowledge.md` (seeded starter knowledge), `memory/README.md`.
- `plugins/infrastructure/skills/memory-keeper/`: add `"power-intent"` to `VALID_DOMAINS` + `METRIC_FIELDS` (`power_domains`, `static_lp_errors`, `missing_iso_count`, `missing_ls_count`, `pa_sim_pass_rate_pct`) in `distill.py`, `memory_root.py`, and `SKILL.md`.
- `tools/qor_trends.py`: add `"power-intent"` to `DOMAINS` + `DOMAIN_METRICS`.
- Installers & IDE maps: `install.sh`, `install.ps1`, `bin/install.mjs`, `ides/copilot/applyto-map.json` (`*.upf`, `**/upf/**`, `**/power-intent/**`, etc.), `ides/codex/AGENTS.md`, `ides/gemini/gemini-header.md`.
- `.github/workflows/validate.yml`: update plugin/agent/applyto count assertions from `16` to `17`.
- `tests/test_agent_contract.py`: add `"power-intent": "power_intent"` to `OWN_DOMAIN_KEY`, update `test_fix_request_route_to_schema_contract` and add `power-intent` contract/fixture tests.
- Docs: `docs/PIPELINE.md` (add `power-intent` row to Stage Sequence table + Cross-Domain Loops), `docs/MASTER_INDEX.md`, `README.md`, `FUTURE_WORK.md` (mark Power Intent/UPF implemented under Item 12).
