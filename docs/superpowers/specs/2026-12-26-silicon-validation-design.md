# Silicon Validation / Debug Plugin (`chip-design-silicon-val`) — Design Spec

**Date:** 2026-12-26
**Status:** Approved (Approach A)
**Tracks:** `FUTURE_WORK.md` Item 12 (second adjacent domain — 18th plugin)

## Intent & Why

Post-silicon validation and debug — lab/ATE bring-up, STIL/WGL pattern correlation, PVT shmoo characterization (Vmin/Fmax/power vs. pre-silicon predictions), scan-dump failure triage, and production silicon sign-off — is currently uncovered across the 17-plugin suite. Adding `chip-design-silicon-val` as the 18th plugin closes the post-tape-out lifecycle after DFT, PD, STA, and Firmware.

## Goals, Non-Goals, Anti-Goals

- **Goals:**
  - Ship `plugins/silicon-val/` (`chip-design-silicon-val`) with `plugin.json` (at `1.12.0`), 5-stage `SKILL.md` (`silicon-validation`), and `silicon-val-orchestrator.md` synced via `tools/agent_shared_sections.md`.
  - Own the 5-stage post-silicon flow: `bringup_prep → ate_pattern_bringup → silicon_characterization → failure_triage → silicon_signoff`.
  - Wire across `memory/silicon-val/`, `memory-keeper` (`distill.py`, `memory_root.py`, `SKILL.md`), `tools/qor_trends.py`, `.claude-plugin/marketplace.json`, all IDE installers (`install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`), `.github/workflows/validate.yml` (`17` → `18`), `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, and `FUTURE_WORK.md`.
- **Non-Goals:**
  - Owning pre-silicon ATPG/scan/MBIST generation (`dft`), board BSP/RTOS firmware drivers (`firmware`), pre-silicon FPGA prototyping (`fpga`), or RTL/ECO implementation (`rtl-design`/`pd`/`sta`).
  - Adding `silicon-val` to `fix_request.route_to` (post-silicon validation does not service pre-silicon RTL/STA `fix_requests`; silicon bugs escalate via `history[]` + triage report per Stage Gating item 4).
  - Bumping manifest versions inside this feature PR (stays at `1.12.0`).
- **Anti-Goals:**
  - Reporting ATE/shmoo/silicon measurements as clean when hardware/ATE is unavailable (must record `not checked` with reason and withhold `signoff: true` unless waived).

## Constraints

- `format_version` remains `"1.5"`.
- Manifest versions stay `"1.12.0"` (`python3 tools/set_version.py --check` → All 20 manifests at `1.12.0`).
- Shared sections stay in sync (`python3 tools/sync_agent_sections.py --check` → 21 targets).
- All namespaced references resolve (`test_namespaced_references_resolve`).
- Zero new runtime dependencies; all tests fast and Docker-free.

## Approaches Considered

1. **Approach A (Selected): Full 18th plugin (`chip-design-silicon-val`) mirroring `chip-design-power-intent` / `chip-design-memory-ip`.**
   - Clean domain boundary, independent memory/trending/installers, honest lab/ATE fallback rules.
2. **Approach B (Embed bring-up skill inside `firmware` or `dft`):**
   - Rejected because ATE pattern bring-up, PVT shmoo characterization, and scan-dump failure analysis are a distinct discipline from embedded SW or pre-silicon DFT.

## Design Summary

### 1. Plugin & Orchestrator (`plugins/silicon-val/`)
- **`plugin.json`:** `name: "chip-design-silicon-val"`, `version: "1.12.0"`, `skills: ["./skills/silicon-validation"]`, `agents: ["./agents/silicon-val-orchestrator.md"]`.
- **`SKILL.md` (`name: silicon-validation`):** Canonical Pre-run Context (resolved `<MEM>`), scope boundary, honest tool-fallback rule, and 5 stages:
  1. `bringup_prep` — Bring-up checklist (power-rail ramp order, current limits, JTAG/SWD IDCODE smoke test, clock/PLL lock verification, boot-mode straps, board/load-board readiness).
  2. `ate_pattern_bringup` — STIL/WGL/ATPG/MBIST vector bring-up on ATE (Teradyne UltraFLEX, Advantest V93000) or lab bench (OpenOCD, PyVISA, Python STIL/CSV parsers); timing-set calibration, continuity/IDDQ/scan-chain flush, negative control (invert one vector bit to prove fail detection).
  3. `silicon_characterization` — PVT shmoo sweeps (voltage vs. frequency Vmin/Fmax), leakage & active power measurement, comparison against pre-silicon STA/PPA predictions (`design_state.sta`, `design_state.pd`, optional read-only `design_state.constraints.objective` to prioritize characterization focus without triggering `constraint_gap`).
  4. `failure_triage` — Failing-vector isolation, scan-dump diagnosis, silicon-vs-simulation correlation, root-cause classification (design bug → metal ECO/respin vs. firmware workaround vs. test-program/load-board setup issue).
  5. `silicon_signoff` — Production-release readiness report (Vmin/Fmax margins, ATE yield/pattern pass rate, closed errata/workarounds, `silicon_val.signoff=true` only when measured-PASS or explicitly user-waived).
- **`silicon-val-orchestrator.md`:**
  - `name: silicon-val-orchestrator`, `model: sonnet`, `effort: high`, `maxTurns: 60`, `skills: [chip-design-silicon-val:silicon-validation]`.
  - Stage sequence: `bringup_prep → ate_pattern_bringup → silicon_characterization → failure_triage → silicon_signoff`.
  - Checkpoint gate at `silicon_signoff`; constraint validation at `bringup_prep` (required: `clock.clk_mhz`, `pvt_corners`; optional `constraints.objective`).
  - Canonical `## Memory` section (`<MEM>/silicon-val/`, `supersedes: null`, absent-knowledge note) and `## Design State` (`design_state.silicon_val`).
  - Synced shared sections via `python3 tools/sync_agent_sections.py`.

### 2. Memory, QoR Trends, Installers, CI & Docs
- `memory/silicon-val/knowledge.md`, `memory/README.md`, `memory-keeper` (`distill.py`, `memory_root.py`, `SKILL.md`), `tools/qor_trends.py` with metrics: `["ate_pattern_pass_pct", "vmin_v", "fmax_mhz", "silicon_power_mw", "open_errata_count"]` (`ate_pattern_pass_pct`, `fmax_mhz` in `HIGHER_IS_BETTER`).
- Installers: `install.sh`, `install.ps1`, `bin/install.mjs`, `ides/copilot/applyto-map.json` (`*.stil`, `*.wgl`, `**/ate/**`, `**/shmoo/**`, `**/bringup/**`, `**/silicon-val/**`, `plugins/silicon-val/**`), `ides/codex/AGENTS.md`, `ides/gemini/gemini-header.md`.
- CI & tests: `.github/workflows/validate.yml` (`17` → `18`), `tests/test_agent_contract.py` (`OWN_DOMAIN_KEY` + count assertions), `tests/test_distill.py` (`17` → `18`), `tests/test_qor_trends.py`.
- Docs: `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, `FUTURE_WORK.md`.
