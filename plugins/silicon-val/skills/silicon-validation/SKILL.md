---
name: silicon-validation
description: >
  Post-silicon validation and debug — lab and ATE bring-up, STIL/WGL pattern
  correlation, PVT shmoo characterization (Vmin/Fmax/power), scan-dump failure
  triage, and production silicon sign-off.
version: 1.12.0
author: chuanseng-ng
license: MIT
allowed-tools: Read, Write, Bash
---

# Skill: Silicon Validation / Debug

## Invocation
```
/chip-design-silicon-val:silicon-validation
```
Or invoke the orchestrator directly:
`chip-design-silicon-val:silicon-val-orchestrator`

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

1. `<MEM>/silicon-val/knowledge.md` — known bring-up pitfalls, ATE timing-set quirks, and silicon debug patterns.
   Incorporate its guidance into every stage decision. If absent, proceed without it.
2. `<MEM>/silicon-val/run_state.md` — current run identity (`run_id`, `design_name`, `tool`,
   `last_stage`). Use this to resume correctly after interruption. If absent, a new run
   is starting; the orchestrator will create this file before the first stage.

This pre-run read applies whether this skill is loaded by a user or called by the
orchestrator mid-flow. It ensures the fix database is consulted before any diagnosis step.

## Purpose
Guides post-silicon validation and debug from first-silicon bring-up preparation through ATE pattern bring-up, PVT shmoo characterization, scan-dump and failing-vector triage, and production silicon sign-off.

### Scope boundary — what this domain does NOT do
- **Pre-silicon ATPG, scan chain, and MBIST generation** belong to `chip-design-dft`.
- **Board support packages, peripheral drivers, and RTOS porting** belong to `chip-design-firmware`.
- **Pre-silicon FPGA prototyping** belongs to `chip-design-fpga`.
- **RTL fixes and physical ECO implementation** belong to `chip-design-rtl`, `chip-design-pd`, and `chip-design-sta`.

## Supported EDA Tools

### Open-Source
- Lab bench automation & debug (`openocd`, `pyvisa`, Python STIL/WGL/CSV shmoo parsers, `sigrok`) — bench smoke checks and offline log/shmoo analysis.

### Proprietary
- **ATE platforms:** Teradyne UltraFLEX (`igxl`), Advantest V93000 (`smartest`), Cohu Diamondx.
- **Scan diagnosis:** Siemens Tessent Diagnosis (`tessent`), Synopsys TetraMAX Diagnosis (`tmax`), Cadence Modus Diagnostics (`modus`).

> **Honest tool-fallback rule:** When ATE testers or lab silicon hardware are unavailable in the current environment, record unchecked silicon/ATE measurements explicitly as `not checked` with the reason — **never** report them as clean or passing, and withhold `silicon_val.signoff=true` unless explicitly waived by the user.

---

## Stage: bringup_prep

### Domain Rules
1. Verify board/load-board readiness before powering silicon: power-rail ramp sequence, per-rail current limits (compliance caps), decoupling, reset/boot-mode straps, and reference clock presence.
2. Define the first-power-on smoke checklist: continuity/shorts check, idle supply current (IDD) within expected bounds, JTAG/SWD TAP IDCODE readback, PLL lock status, and minimal UART/SWD heartbeat.
3. Gather pre-silicon correlation baselines from `design_state.json`: `sta` (sign-off Fmax/corners), `pd` (power/IR drop), `dft` (STIL/WGL pattern inventory and scan chain lengths), and `power_intent` (power-up sequencing and PST).
4. Record all required test equipment, fixture revisions, and safety limits before energizing any die.

### QoR Metrics to Evaluate
- `bringup_checklist_complete`: true
- `jtag_idcode_verified`: true (or explicitly `not checked` when hardware is absent)
- `pll_lock_verified`: true (or explicitly `not checked` when hardware is absent)

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| High initial current draw on power-up | Power down immediately; verify rail ramp order against UPF PST and check load-board shorts |
| JTAG IDCODE returns all-0s or all-1s | Verify `TRST_N` / `TCK` pull-ups, I/O bank voltage rail, and TAP mux strap pins |
| PLL fails to lock | Measure reference clock amplitude/jitter on scope and confirm divider strap defaults |

### Output Required
- Bring-up checklist and power-sequencing procedure (`bringup_plan.md`)
- Smoke-test log (IDD, IDCODE, PLL lock)

---

## Stage: ate_pattern_bringup

### Domain Rules
1. Bring up ATE patterns in strict order: DC continuity / opens-shorts → leakage / IDDQ → JTAG / TAP bypass & IDCODE → scan chain flush (shift-only) → stuck-at ATPG → transition/at-speed ATPG → MBIST.
2. Calibrate tester timing sets (strobe placement, drive edges, bidirectional turnaround) and pin-level VIL/VIH/VOL/VOH against the datasheet and load-board trace skew.
3. Run a **negative control**: deliberately invert one expected strobe bit (or mask a known-good cycle) and confirm the ATE program flags a fail; a 100% pass without a verified negative control is unverified.
4. Separate tester/load-board setup errors (pin map mismatch, strobe edge too early, supply droop on socket) from true silicon defects before logging failures to `failure_triage`.
5. If no ATE hardware or captured ATE datalog is present, record `ate_pattern_bringup` as `not checked` with the reason (`tool_missing` / no hardware) — never claim patterns passed.

### QoR Metrics to Evaluate
- `ate_pattern_pass_pct`: 100% on nominal good-die pattern suite
- `scan_chain_flush_pass`: true
- `negative_control_verified`: true

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Scan chain flush fails with shifted bit offset | Check scan-enable timing edge and tester capture strobe vs. scan clock skew |
| At-speed ATPG fails while stuck-at passes | Inspect capture-clock PLL/OCC programming and socket supply droop during launch-capture |
| All patterns pass even with broken vector | Confirm tester compare-strobe mask is not globally disabled (negative control) |

### Output Required
- ATE pattern bring-up report (per-pattern pass/fail table, timing-set calibration notes)
- Negative-control verification evidence

---

## Stage: silicon_characterization

### Domain Rules
1. Run 2D PVT shmoo sweeps (supply voltage vs. clock frequency) across slow/typical/fast silicon splits and temperature corners (`design_state.constraints.pvt_corners`) to measure true `Vmin` and `Fmax`.
2. Measure active dynamic power and static leakage power across operating modes and compare against pre-silicon `design_state.sta` and `design_state.pd` sign-off predictions; flag silicon-to-model deltas exceeding 10%.
3. **Optional PPA objective tie-breaker (`design_state.constraints.objective`):** read-only optional field; never triggers `constraint_gap` when absent. Use `constraints.objective` to prioritize characterization depth (e.g., `low_power` prioritizes sub-nominal Vmin and retention-mode leakage sweeps; `high_perf` prioritizes high-voltage Fmax ceiling and thermal throttling corners; `low_area` verifies dense-macro margin).
4. Identify shmoo anomalies (walls, holes, reverse-temperature dependence, voltage-droop cliffs) and pass any failing corner or margin shortfall to `failure_triage`.
5. If silicon/bench measurements are unavailable, record characterization metrics as `not checked` with reason — never fabricate or copy pre-silicon STA numbers into silicon results.

### QoR Metrics to Evaluate
- `vmin_v`: measured minimum operating voltage at target `clk_mhz` (≤ nominal corner voltage with margin)
- `fmax_mhz`: measured maximum operating frequency at nominal voltage (≥ `design_state.constraints.clock.clk_mhz`)
- `silicon_power_mw`: measured silicon power (≤ `design_state.constraints.power.power_mw`)
- `sta_correlation_delta_pct`: |measured − predicted| / predicted (flag > 10%)

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Vertical wall in voltage-frequency shmoo | Suspect hold violation or clock-gating glitch; confirm by slowing clock (hold persists at low F) |
| Shmoo hole at mid-voltage/high-frequency | Suspect dynamic IR drop / simultaneous switching noise; correlate with PD IR-drop hotspots |
| Fmax > 15% below STA sign-off | Check on-die process monitor (ring oscillators), PLL jitter, and unmodelled package/board droop |

### Output Required
- PVT shmoo plots and Vmin/Fmax/power summary table
- Silicon-vs-pre-silicon correlation report

---

## Stage: failure_triage

### Domain Rules
1. Isolate every reproducible silicon failure to a minimal failing vector, failing cycle, clock domain, and operating corner (V, T, F).
2. Capture scan dumps / ATPG fail logs and run scan diagnosis (Tessent / TetraMAX / Modus) to localize candidate failing nets/cells, then correlate against pre-silicon simulation waveforms and STA critical paths.
3. Classify every confirmed failure into one of four actionable buckets:
   - **Test-program / board setup bug** → fix in `ate_pattern_bringup` or `bringup_prep`
   - **Functional / timing silicon bug with SW/FW workaround** → document erratum + workaround for `chip-design-firmware`
   - **Silicon bug requiring metal-only ECO** → escalate upstream with localized net/cell evidence for `chip-design-pd` / `chip-design-sta`
   - **Silicon bug requiring full-mask / RTL respin** → escalate upstream with reproducer for `chip-design-rtl` / `chip-design-verification`
4. Track every open bug in an errata log with severity, reproducer conditions, and closure status.

### QoR Metrics to Evaluate
- `open_errata_count`: count of unresolved critical/blocker silicon failures (0 for production sign-off)
- `triage_root_cause_pct`: 100% of blocker failures root-caused and classified

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Intermittent failure disappears at slower clock | Re-run shmoo with targeted toggle-rate patterns to separate dynamic IR drop from setup path |
| Scan diagnosis points to clock tree or reset | Check power-up reset synchronization and clock-gating hold margin across corners |
| Failure reproduces on 1 die only | Screen lot sample (≥ 10 dies) to separate single-die manufacturing defect from systematic design bug |

### Output Required
- Failure triage & scan-diagnosis report
- Silicon errata register (root cause, workaround or ECO/respin classification)

---

## Stage: silicon_signoff

### Domain Rules
1. Confirm all production silicon sign-off criteria: bring-up smoke checks passed, `ate_pattern_pass_pct == 100%` (with negative control verified), Vmin/Fmax/power meet datasheet specs across PVT corners, and `open_errata_count == 0` for blocker/critical errata (or explicitly waived with documented firmware workarounds).
2. Per Reporting Contract item 7, set `silicon_val.signoff=true` **only** when every Sign-off Criteria item is measured-PASS (never when hardware/ATE checks were `not checked`, unless explicitly waived by the user).
3. Package the production qualification report (characterization summary, ATE coverage/yield, errata & workarounds) and record final metrics in `design_state.silicon_val`.

### QoR Metrics to Evaluate
- `ate_pattern_pass_pct`: 100%
- `vmin_v`: meets corner margin
- `fmax_mhz`: ≥ target `clock.clk_mhz`
- `silicon_power_mw`: ≤ target `power.power_mw`
- `open_errata_count`: 0 (critical/blocker)

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Minor non-blocking erratum remains open | Document erratum ID, trigger conditions, and verified firmware workaround; obtain user waiver |
| Incomplete corner characterization | Complete missing temperature/voltage splits or withhold `signoff: true` until measured |

### Output Required
- Production silicon qualification & sign-off report
- Updated `design_state.silicon_val`
