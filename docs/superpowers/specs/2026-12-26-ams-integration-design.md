# AMS Integration Plugin (`chip-design-ams`) — Design Spec

**Date:** 2026-12-26
**Status:** Approved (Approach A)
**Tracks:** `FUTURE_WORK.md` Item 12 (third adjacent domain — 19th plugin)

## Intent & Why

Digital SoCs routinely integrate analog IP macros (PLLs, ADCs, DACs, LDOs, POR, SerDes) that require collateral qualification, behavioral Real-Number Models (RNM) or Verilog-A models for digital-top co-simulation, mixed-signal co-simulation verification, and analog peripheral calibration/bring-up handoffs to Firmware and PD. Scoped strictly as an *integration* agent (deferring transistor-level circuit design and waveform sign-off to `analog-chip-design-agents`), `chip-design-ams` bridges digital SoC flows with analog IP as the 19th plugin.

## Goals, Non-Goals, Anti-Goals

- **Goals:**
  - Ship `plugins/ams/` (`chip-design-ams`) with `plugin.json` (at `1.12.0`), 5-stage `SKILL.md` (`ams-integration`), and `ams-orchestrator.md` synced via `tools/agent_shared_sections.md`.
  - Own the 5-stage integration flow: `analog_ip_qualification → behavioral_modeling → mixed_signal_cosim → peripheral_fw_handoff → ams_signoff`.
  - Wire across `memory/ams/`, `memory-keeper` (`distill.py`, `memory_root.py`, `SKILL.md`), `tools/qor_trends.py`, `.claude-plugin/marketplace.json`, all IDE installers (`install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`), `.github/workflows/validate.yml` (`18` → `19`), `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, and `FUTURE_WORK.md`.
- **Non-Goals:**
  - Owning transistor-level schematic design, analog layout, or SPICE waveform closure (`analog-chip-design-agents`).
  - Owning SoC bus fabric/address-map assembly (`soc`), physical macro placement/routing (`pd`), or BSP driver coding (`firmware`).
  - Adding `ams` to `fix_request.route_to` (analog IP defects escalate upstream via `history[]` + report per Stage Gating item 4).
  - Bumping manifest versions inside this feature PR (stays at `1.12.0`; `v1.13.0` release PR bumps all 21 manifests together).
- **Anti-Goals:**
  - Reporting mixed-signal co-simulation clean when only digital-only RTL sim ran without analog/RNM models (must record `not checked` with reason and withhold `ams.signoff=true` unless explicitly user-waived).

## Constraints

- `format_version` remains `"1.5"`.
- Manifest versions stay `"1.12.0"` (`python3 tools/set_version.py --check` → All 21 manifests at `1.12.0`).
- Shared sections stay in sync (`python3 tools/sync_agent_sections.py --check` → 22 targets).
- All namespaced references resolve (`test_namespaced_references_resolve`).
- `input_setup` and `tool_missing` only escalate (never loop back).
- Zero new runtime dependencies; all tests fast and Docker-free.

## Approaches Considered

1. **Approach A (Selected): Full 19th plugin (`chip-design-ams`) mirroring `chip-design-silicon-val` / `chip-design-power-intent`.**
   - Clean integration boundary, independent memory/trending/installers, honest AMS tool fallback.
2. **Approach B (Extend `chip-design-soc` with an AMS skill):**
   - Rejected because RNM/Verilog-A behavioral modeling and mixed-signal co-simulation are distinct from digital bus-fabric integration.

## Design Summary

### 1. Plugin & Orchestrator (`plugins/ams/`)
- **`plugin.json`:** `name: "chip-design-ams"`, `version: "1.12.0"`, `skills: ["./skills/ams-integration"]`, `agents: ["./agents/ams-orchestrator.md"]`.
- **`SKILL.md` (`name: ams-integration`):** Canonical Pre-run Context (resolved `<MEM>`), scope boundary, honest tool-fallback rule, and 5 stages:
  1. `analog_ip_qualification` — Qualify analog IP view sets (`.lib`/CCS, LEF, GDS, CDL/SPICE netlist, pin/supply/ground tables, PVT corners, datasheet jitter/ENOB/settling/PSRR specs); check pin-name & supply consistency with `design_state.power_intent` and `design_state.soc`.
  2. `behavioral_modeling` — Generate or qualify SystemVerilog RNM (`real`/`wreal`) and Verilog-A behavioral models matching pinout, electrical ranges, power-down behavior, and latency/settling; correlate behavioral model output against SPICE reference waveforms (flag correlation error > 5%). Optional read-only `design_state.constraints.objective` guides modeling fidelity vs. sim-speed trade-offs (never triggers `constraint_gap`).
  3. `mixed_signal_cosim` — Run mixed-signal co-simulation (Cadence Xcelium AMS, Synopsys VCS AMS, Siemens Questa ADMS, or open-source `ngspice`/`xyce` + Verilator/cocotb) covering PLL lock, ADC/DAC conversion, LDO/POR power-up, and calibration loops, with a mandatory **negative control** (break one analog bias/enable or supply to prove co-sim fails). Record `not checked` with reason when no AMS engine is available.
  4. `peripheral_fw_handoff` — Deliver register programming / calibration / trim sequences, settling-delay budgets, and error/status polling contracts for `chip-design-firmware`, plus macro keepout, guard-ring, and analog supply isolation constraints for `chip-design-pd` and `chip-design-power-intent`.
  5. `ams_signoff` — Final AMS integration sign-off package (qualified view checklist, behavioral-vs-SPICE correlation summary, co-sim pass rate, FW/PD handoff docs; set `ams.signoff=true` only when measured-PASS or explicitly user-waived).
- **`ams-orchestrator.md`:**
  - `name: ams-orchestrator`, `model: sonnet`, `effort: high`, `maxTurns: 60`, `skills: [chip-design-ams:ams-integration]`.
  - Stage sequence: `analog_ip_qualification → behavioral_modeling → mixed_signal_cosim → peripheral_fw_handoff → ams_signoff`.
  - Checkpoint gate at `ams_signoff`; constraint validation at `analog_ip_qualification` (required: `pvt_corners`; optional `constraints.objective`).
  - Canonical `## Memory` section (`<MEM>/ams/`, `supersedes: null`, absent-knowledge note) and `## Design State` (`design_state.ams`, extracting `refinement_replay`, `pending_approval`, `approved_checkpoints`, `ams`, `soc`, `power_intent`, `pd`, `firmware`, `constraints`, `pipeline_config`).
  - Synced shared sections via `python3 tools/sync_agent_sections.py`.

### 2. Memory, QoR Trends, Installers, CI & Docs
- `memory/ams/knowledge.md`, `memory/README.md`, `memory-keeper` (`distill.py`, `memory_root.py`, `SKILL.md`), `tools/qor_trends.py` with metrics: `["analog_blocks_qualified", "view_qa_errors", "model_correlation_err_pct", "cosim_pass_rate_pct", "open_ams_issues"]` (`analog_blocks_qualified`, `cosim_pass_rate_pct` in `HIGHER_IS_BETTER`).
- Installers: `install.sh`, `install.ps1`, `bin/install.mjs`, `ides/copilot/applyto-map.json` (`*.va`, `*.vams`, `*.scs`, `*.sp`, `*.spice`, `**/ams/**`, `**/analog/**`, `plugins/ams/**`), `ides/codex/AGENTS.md`, `ides/gemini/gemini-header.md`.
- CI & tests: `.github/workflows/validate.yml` (`18` → `19`), `tests/test_agent_contract.py` (`OWN_DOMAIN_KEY` + count assertions), `tests/test_distill.py` (`18` → `19`), `tests/test_qor_trends.py`.
- Docs: `docs/PIPELINE.md`, `docs/MASTER_INDEX.md` (`19 Orchestrators | 15 Flow Documents | 20 Skill Files`), `README.md` (`19 plugins · 20 skill files · 17 chip-design domains`), `FUTURE_WORK.md`.
