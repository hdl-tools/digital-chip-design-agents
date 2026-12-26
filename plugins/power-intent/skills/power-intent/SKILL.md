---
name: power-intent
description: >
  IEEE 1801 UPF power intent design — power architecture, PST definition,
  UPF 2.1/3.0 authoring (domains, supply sets, isolation, level shifters,
  retention, power switches), static low-power verification, power-aware
  simulation, and UPF sign-off handoff.
version: 1.11.0
author: chuanseng-ng
license: MIT
allowed-tools: Read, Write, Bash
---

# Skill: Power Intent / UPF Design

## Invocation
```
/chip-design-power-intent:power-intent
```
Or invoke the orchestrator directly:
`chip-design-power-intent:power-intent-orchestrator`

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

1. `<MEM>/power-intent/knowledge.md` — known UPF failure patterns, tool flags, and LP/PA quirks.
   Incorporate its guidance into every stage decision. If absent, proceed without it.
2. `<MEM>/power-intent/run_state.md` — current run identity (`run_id`, `design_name`, `tool`,
   `last_stage`). Use this to resume correctly after interruption. If absent, a new run
   is starting; the orchestrator will create this file before the first stage.

This pre-run read applies whether this skill is loaded by a user or called by the
orchestrator mid-flow. It ensures the fix database is consulted before any diagnosis step.

## Purpose
Guides end-to-end IEEE 1801 (UPF 2.1 / 3.0) power intent authoring and verification for multi-voltage and power-gated digital chips — from power architecture and Power State Table (PST) definition through UPF authoring, static structural low-power checks, power-aware dynamic simulation, and sign-off handoff to Synthesis, PD, STA, and DFT.

### Scope boundary — what this domain does NOT do
- **Logic synthesis cell mapping** (mapping isolation/level-shifter/retention strategies to standard-cell library cells) belongs to `chip-design-synthesis`.
- **Physical power-grid / switch-ring placement and IR-drop sign-off** belong to `chip-design-pd`.
- **Multi-voltage static timing sign-off** belongs to `chip-design-sta`.
- **Scan chain and MBIST insertion across power domains** belongs to `chip-design-dft`.

## Supported EDA Tools

### Open-Source
- Tcl syntax & UPF structural linter (`tclsh`, custom UPF parser/checker scripts) — syntax and strategy-coverage audit only; cannot replace commercial static LP engines or power-aware simulators.
- Verilator / Icarus Verilog (`verilator`, `iverilog`) — functional RTL simulation only (no native IEEE 1801 power-down corruption).

### Proprietary
- **Static LP checks:** Synopsys VC LP (`vc_static_shell`, dialect `synopsys`), Cadence Conformal Low Power (`lec -lp`, dialect `cadence`), Siemens Questa Power-Aware / SpyGlass LP (`qverify`, `sg_shell`, dialect `siemens`/`synopsys`).
- **Power-aware simulation:** Synopsys VCS NLP (`vcs -upf`, dialect `synopsys`), Cadence Xcelium PA (`xrun -lps_upf`, dialect `cadence`), Siemens Questa PA (`vsim -pa`, dialect `siemens`), Synopsys MVSIM (`mvsim`).

> **Honest tool-fallback rule:** When commercial static LP or power-aware simulation tools are unavailable, record unchecked structural/dynamic LP checks explicitly as `not checked` with the reason — **never** report them as clean or passing.

---

## Stage: power_architecture

### Domain Rules
1. Define every power domain (`PD_AON`, switchable domains, multi-voltage domains), nominal voltage rails, and supply sets from `design_state.constraints.pvt_corners` and `design_state.architecture`.
2. Author a complete Power State Table (PST) enumerating all legal power-state combinations (ON, OFF, RETENTION, DVFS levels) and marking illegal combinations explicitly.
3. Identify every domain boundary crossing (power-gated → always-on, low-V → high-V, high-V → low-V) and assign required boundary cells: isolation (clamp `0` / `1` / `latch`), level shifters, and retention registers.
4. Define power-sequencing order (isolation assert → clock stop → retention save → power-switch off; reverse on wake-up) and verify always-on control signals (`iso_en`, `ret_save`, `ret_restore`, `pwr_sw_en`) are driven from an always-on domain or always-on buffers.
5. **Optional PPA objective tie-breaker (`design_state.constraints.objective`):** read-only optional field; never triggers `constraint_gap` when absent. Hard safety and legal-PST requirements are non-negotiable. When multiple power-gating or retention architectures satisfy leakage/area/wake-up budgets, break ties using `constraints.objective` (`low_power` favors finer-grained power gating and selective retention; `low_area` avoids unnecessary retention flops and extra isolation rails; `high_perf` avoids inserting level shifters on critical paths).

### QoR Metrics to Evaluate
- `power_domains`: count of defined power domains (≥ 1)
- `pst_legal_states`: count of legal PST states documented (≥ 1)
- `unclassified_crossings`: 0 (every inter-domain signal has an explicit isolation/level-shifter plan)
- `power_budget_mw`: meets `design_state.constraints.power.power_mw`

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Missing always-on domain for power controller | Move power-management unit (PMU) and control-signal drivers into `PD_AON` |
| Unbounded wake-up rush current | Stagger power-switch daisy-chain enable (`ack` handshaking) in PST/sequencing spec |
| Level shifter placed on timing-critical bus | Co-locate tightly coupled blocks in the same voltage domain or budget LS delay with STA |

### Output Required
- Power architecture specification (`power_arch.md` / `pst.json`)
- Domain crossing matrix (source domain, sink domain, voltage delta, isolation/LS/retention policy)

---

## Stage: upf_authoring

### Domain Rules
1. Author clean IEEE 1801 (UPF 2.1 or 3.0) files (`upf_version 2.1` or `3.0`) strictly separated from RTL — never embed tool-specific pragmas or supply pins inside synthesizable RTL.
2. Declare `create_power_domain`, `create_supply_set` (with primary `power`/`ground` functions), `create_power_switch`, `set_isolation`, `set_level_shifter`, `set_retention`, and `add_power_state` / `create_pst` consistently.
3. Explicitly specify `-location` (`parent` | `self` | `fanout`) and `-clamp_value` (`0` | `1` | `latch`) on every `set_isolation`, and `-rule` (`low_to_high` | `high_to_low` | `both`) on every `set_level_shifter`.
4. Ensure every isolation control signal (`-isolation_signal`) and retention control (`-save_signal` / `-restore_signal`) originates in a supply set that remains ON whenever the controlled boundary is active.
5. Run UPF syntax and Tcl lint validation on every authored or revised UPF file before proceeding to `static_lp_checks`.

### QoR Metrics to Evaluate
- `upf_syntax_errors`: 0
- `upf_version`: `"2.1"` or `"3.0"` (explicitly declared)
- `strategy_coverage_pct`: 100% of planned domain crossings covered by named UPF strategies

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Isolation clamp conflicts with active-low reset | Set `-clamp_value 1` for active-low resets/enables (`rst_n`, `cs_n`) and `0` for active-high |
| Missing `-applies_to` or wildcard mismatch | Verify hierarchical instance/port names against elaboration netlist; avoid overly broad wildcards |
| Conflicting UPF 1.0 and 2.1 commands | Standardize on UPF 2.1+ `create_supply_set` / `add_power_state` throughout |

### Output Required
- Top-level and block-level UPF file(s) (`<design>.upf`)
- UPF syntax/lint log

---

## Stage: static_lp_checks

### Domain Rules
1. Run static low-power structural verification (VC LP, Conformal Low Power, Questa PA, or SpyGlass LP) on elaborated RTL + UPF (and again on post-synthesis/post-PD netlist when invoked in sign-off or fix-request mode).
2. Verify zero missing isolation cells (`ISO_MISSING`), zero missing level shifters (`LS_MISSING`), zero redundant/conflicting strategies, zero illegal power-state transitions, and zero floating supply nets or unbuffered always-on paths through switched domains.
3. Classify every reported violation by root cause: UPF strategy bug (fix in `upf_authoring`), RTL connectivity/control bug (escalate `connectivity` upstream to RTL), or waiver requiring user sign-off.
4. Never waive a missing isolation or missing level-shifter error without documented electrical/architectural proof and explicit user approval.
5. If no commercial static LP tool is installed, run open-source UPF syntax/structural checks and record commercial structural checks (`ISO_MISSING`, `LS_MISSING`, `AON_FEEDTHROUGH`) as `not checked` with reason `tool_missing` — never as 0 errors.

### QoR Metrics to Evaluate
- `static_lp_errors`: 0
- `missing_iso_count`: 0
- `missing_ls_count`: 0
- `illegal_pst_transitions`: 0

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| `ISO_MISSING` on switched-to-AON output | Add `set_isolation` strategy with explicit `-clamp_value` and AON isolation supply |
| `LS_MISSING` across DVFS voltage rails | Add `set_level_shifter -rule both` (or directional rule) with valid `-location` |
| Always-on signal routed through switchable domain | Buffer via always-on supply or re-route signal in `PD_AON` |

### Output Required
- Static LP verification report (error/warning counts by rule category)
- Waiver register (if any, with justification)

---

## Stage: power_aware_sim

### Domain Rules
1. Run power-aware dynamic simulation (VCS NLP, Xcelium PA, Questa PA, or MVSIM) with UPF corruption semantics enabled on directed power-sequence tests (power-down, isolation assert/deassert, retention save/restore, power-up reset).
2. Verify that powered-down registers and outputs corrupt to `X` and that isolation cells clamp boundary outputs cleanly before power-off and hold until power-on completes.
3. Run a **negative control**: temporarily disable one isolation or retention rule (or inject a sequencing violation) and confirm the power-aware test fails; without a passing negative control, a green PA simulation is unverified (UPF may not have been active).
4. Verify no `X`-propagation leaks from powered-down domains into always-on logic or retention restore paths.
5. If no power-aware simulator is available (e.g., only Verilator/Icarus), record `power_aware_sim` as `not checked` with the reason — never claim PA simulation passed on a non-UPF simulator.

### QoR Metrics to Evaluate
- `pa_sim_pass_rate_pct`: 100% of power-sequence tests passing
- `negative_control_verified`: true
- `x_propagation_leaks`: 0

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| `X` leaks into AON domain during power-down | Assert `iso_en` at least 1 cycle before `pwr_sw_en` deasserts in PMU sequence |
| Retention state lost on wake-up | Verify `ret_save` pulses before power-off and `ret_restore` completes before clock ungate |
| PA sim passes even when UPF is broken | Confirm `-upf` / `-pa` simulator flags are active and negative control fails as expected |

### Output Required
- Power-aware simulation log & pass/fail summary
- Negative-control verification evidence

---

## Stage: power_intent_signoff

### Domain Rules
1. Confirm all sign-off criteria: `upf_syntax_errors == 0`, `static_lp_errors == 0` (or documented `not checked` with user sign-off), `missing_iso_count == 0`, `missing_ls_count == 0`, `pa_sim_pass_rate_pct == 100%` (or documented `not checked`), and PST/strategy handoff complete.
2. Package handoff artifacts for downstream domains: golden `<design>.upf`, PST summary, power-domain-to-corner mapping for `chip-design-sta`, isolation/LS/retention strategy summary for `chip-design-synthesis` and `chip-design-pd`, and retention/isolation scan-control list for `chip-design-dft`.
3. Record UPF file path, domain count, and checksum (`md5`) in `design_state.power_intent` so Synthesis, PD, and STA verify they consume the identical UPF file.

### QoR Metrics to Evaluate
- `upf_syntax_errors`: 0
- `static_lp_errors`: 0
- `missing_iso_count`: 0
- `missing_ls_count`: 0
- `pa_sim_pass_rate_pct`: 100% (or explicitly `not checked` with reason)

### Common Issues & Fixes
| Issue | Fix |
|---|---|
| Downstream tool consumes stale UPF | Record `upf_md5` in `design_state.power_intent` and verify match at synthesis/PD/STA entry |
| Retention flops lack DFT scan-bypass hooks | Document `save`/`restore` test-mode overrides in DFT handoff note |

### Output Required
- Golden `<design>.upf` + `upf_md5`
- Power Intent sign-off report and downstream handoff package (`design_state.power_intent`)
