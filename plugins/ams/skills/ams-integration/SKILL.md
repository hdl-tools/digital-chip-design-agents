---
name: ams-integration
description: >
  Analog/mixed-signal (AMS) IP integration for digital SoCs — analog IP view
  qualification (PLLs, ADCs, LDOs, SerDes), SystemVerilog RNM / Verilog-A
  behavioral modeling, mixed-signal co-simulation, and peripheral firmware/PD
  handoff.
version: 1.12.0
author: chuanseng-ng
license: MIT
allowed-tools: Read, Write, Bash
---

# Skill: AMS Integration

## Invocation
```
/chip-design-ams:ams-integration
```
Or invoke the orchestrator directly:
`chip-design-ams:ams-orchestrator`

## Pre-run Context

`<MEM>` below is the resolved memory root, never the literal `memory/` directory: an
explicit `--memory-root`, else `$CHIP_DESIGN_MEMORY_ROOT`, else the central default, else
the in-repo seed. Resolve it first with the resolver, `memory_root.py` (where the
orchestrator is loaded, its `## Memory` section is authoritative and says the same):

```bash
R=plugins/infrastructure/skills/memory-keeper/memory_root.py
[ -f "$R" ] || R=$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/chip-design-infrastructure/*/skills/memory-keeper/memory_root.py 2>/dev/null | sort -V | tail -1)
[ -n "$R" ] || R="${LOCALAPPDATA:-${XDG_DATA_HOME:-$HOME/.local/share}}/chip-design-agents/digital/bin/memory_root.py"
[ -f "$R" ] && python3 "$R"
```

`<MEM>` is the single line on stdout. Do not discard stderr: the resolver reports there a
project `memory/` tree from an earlier release that is not the root in use, and domains due for
the memory-keeper skill. Repeat what it prints there in your report (a project-memory warning
also in the experience record's `notes`); do not switch roots on your own. If no resolver is
found or it exits non-zero, use `$CHIP_DESIGN_MEMORY_ROOT` if it is set; otherwise STOP and
report that the memory root could not be resolved, naming the paths tried and the fix (re-run
the installer, which installs the resolver, or set `CHIP_DESIGN_MEMORY_ROOT`). Never guess a
path or fall back to a literal `memory/` directory.

Before executing or advising on **any** stage, read the following files if they exist:

1. `<MEM>/ams/knowledge.md` — known analog IP view QA pitfalls, RNM/Verilog-A modeling quirks, and co-sim tips.
   Incorporate its guidance into every stage decision. If absent, proceed without it.
2. `<MEM>/ams/run_state.md` — current run identity (`run_id`, `design_name`, `tool`,
   `last_stage`). Use this to resume correctly after interruption. If absent, a new run
   is starting; the orchestrator will create this file before the first stage.

This pre-run read applies whether this skill is loaded by a user or called by the
orchestrator mid-flow. It ensures the fix database is consulted before any diagnosis step.

## Purpose
Guides analog/mixed-signal (AMS) IP integration into digital SoCs — qualifying analog macro views (PLLs, ADCs, DACs, LDOs, POR, SerDes), generating and correlating SystemVerilog RNM / Verilog-A behavioral models, running mixed-signal co-simulation, and delivering calibration/bring-up handoffs to Firmware, PD, and Power Intent.

### Scope boundary — what this domain does NOT do
- **Transistor-level analog circuit design, schematic capture, analog layout, and SPICE waveform closure** belong to `analog-chip-design-agents` (and human analog engineers).
- **Digital SoC bus fabric and address-map integration** belong to `chip-design-soc`.
- **Chip-level macro placement, routing, and IR-drop sign-off** belong to `chip-design-pd`.
- **BSP driver implementation and RTOS integration** belong to `chip-design-firmware`.

## Supported EDA Tools

### Open-Source
- `ngspice` / `xyce` — SPICE behavioral/netlist sanity and open-source co-simulation with Verilator / cocotb
- `xschem` — schematic inspection only
- `verilator` / `iverilog` — digital-side simulation and SystemVerilog RNM (`real`) verification

### Proprietary
- **Mixed-signal co-simulation:** Cadence Xcelium AMS (`xrun -ams`, dialect `cadence`), Synopsys VCS AMS / FineSim (`vcs -ad`, dialect `synopsys`), Siemens Questa ADMS (`vsim -ams`, dialect `siemens`).
- **Behavioral model correlation:** Cadence Spectre (`spectre`), Synopsys HSPICE / PrimeSim (`hspice`).

> **Honest tool-fallback rule:** When commercial AMS co-simulation or SPICE engines are unavailable, record unchecked mixed-signal/SPICE correlation checks explicitly as `not checked` with the reason — **never** report them as clean or passing, and withhold `ams.signoff=true` unless explicitly waived by the user.

---

## Stage: analog_ip_qualification

### Domain Rules
1. Audit every analog IP macro's collateral package: timing `.lib` (or CCS/ECSM), physical `LEF`/`GDS`, LVS `CDL`/SPICE netlist, pin/supply table, and datasheet electrical specs (PLL lock time & jitter, ADC ENOB/INL/DNL, LDO dropout/PSRR, POR threshold).
2. Verify pin-name, bus-order, direction, and supply-rail consistency across `.lib`, `LEF`, `CDL`, RTL black-box stub, and `design_state.power_intent` (analog rails `AVDD`/`AVSS` vs. digital `DVDD`/`DVSS`).
3. Verify PVT corner coverage in the analog `.lib` matches `design_state.constraints.pvt_corners`; flag missing slow/fast/temperature corners immediately.
4. Classify missing or inconsistent collateral as a vendor/analog-team defect (escalate upstream; never invent missing `.lib` arcs or alter vendor GDS).

### QoR Metrics to Evaluate
- `analog_blocks_qualified`: count of analog IP macros with complete, consistent view sets
- `view_qa_errors`: 0 (pin, supply, or corner mismatches across views)

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Analog supply pin (`AVDD`) missing from `.lib` `pg_pin` | Escalate to analog IP provider for corrected `.lib` before synthesis/PD |
| Pin order mismatch between CDL and LEF | Reconcile against golden schematic symbol and request updated CDL/LEF |
| Missing cold/hot PVT corner in `.lib` | Escalate `spec_gap` to analog IP team; do not extrapolate analog timing |

### Output Required
- Analog IP view QA checklist and pin/supply audit report (`ams_ip_qa.md`)

---

## Stage: behavioral_modeling

### Domain Rules
1. Author or qualify SystemVerilog Real-Number Models (RNM: `real` / `wreal` / `nettype`) or Verilog-A models matching exact macro pinout, supply-rail enable/power-down behavior (`X`/0 when `AVDD` or `en` is off), and nominal electrical transfer functions (PLL VCO/divider lock, ADC quantization + latency, LDO ramp/PG, POR pulse).
2. Correlate behavioral model outputs against SPICE reference waveforms (or datasheet curves when SPICE is absent, explicitly flagged) across nominal and corner conditions; target correlation error ≤ 5% on lock time, conversion transfer, and ramp timing.
3. **Optional PPA objective tie-breaker (`design_state.constraints.objective`):** read-only optional field; never triggers `constraint_gap` when absent. Use `constraints.objective` to balance behavioral-model fidelity vs. simulation speed (e.g., `low_power` prioritizes power-down/leakage-state accuracy in RNM models; `high_perf` prioritizes jitter/phase-error modeling on PLL/SerDes links).
4. Keep behavioral models strictly separated from synthesizable RTL (`ifdef SYNTHESIS` black-box stub only).

### QoR Metrics to Evaluate
- `model_correlation_err_pct`: ≤ 5.0% vs. SPICE reference (or explicitly `not checked` if SPICE reference is unavailable)
- `rnm_models_complete`: 100% of qualified analog macros covered

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Behavioral PLL locks instantaneously in sim | Model realistic lock-counter / loop-filter settling time from datasheet/SPICE |
| RNM model ignores `AVDD` power-down | Gate model outputs on supply-valid predicate so UPF/power-down tests catch unisolated crossings |
| Verilog-A convergence stall in co-sim | Bound discontinuities with `transition()` / `slew()` and add small shunt conductance |

### Output Required
- Qualified SystemVerilog RNM / Verilog-A behavioral models (`models/*.sv`, `models/*.va`)
- Behavioral-vs-SPICE correlation report

---

## Stage: mixed_signal_cosim

### Domain Rules
1. Run mixed-signal co-simulation (Xcelium AMS / VCS AMS / Questa ADMS, or open-source `ngspice`/`xyce` + Verilator/cocotb) exercising digital-control ↔ analog-macro closed loops: POR/LDO power-up, PLL lock + clock switch, ADC/DAC conversion & DMA readback, and calibration/trim loops.
2. Verify connect-module / interface-element thresholds (`vsup`, `vthi`, `vtlo`, `tr`, `tf`) match the analog and digital supply voltages from `design_state.power_intent` / `design_state.constraints.pvt_corners`.
3. Run a **negative control**: intentionally break one analog enable, bias, or supply connection (or invert a calibration polarity) and verify the co-simulation test fails; a green co-sim without a passing negative control is unverified.
4. If no AMS co-simulation tool is available, run digital-only RNM sanity where possible and record true analog/SPICE co-simulation explicitly as `not checked` with reason (`tool_missing`) — never report mixed-signal co-sim as passed.

### QoR Metrics to Evaluate
- `cosim_pass_rate_pct`: 100% of mixed-signal integration tests passing
- `negative_control_verified`: true
- `open_ams_issues`: 0

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Connect-module threshold mismatch causes false `X` | Bind connect rules explicitly to each power domain's nominal voltage rail |
| Digital reset releases before PLL/LDO settles | Add hardware lock/power-good synchronizer and verify wait loop in co-sim |
| Co-sim passes even with disconnected analog pin | Verify negative control fails; check that black-box stub did not shadow the RNM/AMS view |

### Output Required
- Mixed-signal co-simulation log & pass/fail summary
- Negative-control verification evidence

---

## Stage: peripheral_fw_handoff

### Domain Rules
1. Produce an explicit analog peripheral bring-up and calibration specification for `chip-design-firmware`: power-up enable order, trim/calibration register write sequences, polling bits (`PLL_LOCK`, `LDO_PG`, `ADC_CAL_DONE`), minimum settling delays (in µs/cycles), and fault-recovery steps.
2. Produce physical/power integration constraints for `chip-design-pd` and `chip-design-power-intent`: analog macro keepout/guard-ring requirements, sensitive-net shielding, substrate/well isolation, and `AVDD`/`AVSS` routing/isolation rules.
3. Cross-check every register address and bitfield in the calibration sequence against the RTL/SoC register map (`design_state.soc`).

### QoR Metrics to Evaluate
- `fw_handoff_complete`: true (every analog block has documented bring-up/calibration sequence)
- `pd_constraints_complete`: true (keepout, shielding, supply isolation documented)

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Firmware polls PLL lock without timeout | Specify max lock timeout + fallback clock recovery in FW handoff doc |
| Missing analog keepout causes digital switching noise | Document guard-ring halo and metal-layer keepouts for `chip-design-pd` |

### Output Required
- Analog peripheral bring-up & calibration guide (`ams_fw_handoff.md`)
- Analog physical/power integration constraints (`ams_pd_constraints.md`)

---

## Stage: ams_signoff

### Domain Rules
1. Confirm all AMS integration sign-off criteria: `view_qa_errors == 0`, behavioral models correlated (≤ 5% error), `cosim_pass_rate_pct == 100%` with negative control verified, `open_ams_issues == 0`, and FW/PD handoffs complete.
2. Per Reporting Contract item 7, set `ams.signoff=true` **only** when every Sign-off Criteria item is measured-PASS (never when AMS co-sim or SPICE correlation was `not checked`, unless explicitly waived by the user).
3. Record final metrics and handoff artifact paths in `design_state.ams`.

### QoR Metrics to Evaluate
- `view_qa_errors`: 0
- `model_correlation_err_pct`: ≤ 5.0%
- `cosim_pass_rate_pct`: 100%
- `open_ams_issues`: 0

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Unverified SPICE correlation on one macro | Complete SPICE correlation run or withhold `ams.signoff=true` until measured/waived |
| Register map drift after SoC update | Re-check calibration register offsets against final `design_state.soc` map |

### Output Required
- AMS integration sign-off report (`ams_signoff.md`)
- Updated `design_state.ams`
