# AMS Integration Domain Knowledge

Curated lessons learned from analog IP view qualification, RNM/Verilog-A behavioral modeling, mixed-signal co-simulation, and peripheral bring-up handoffs.
Updated by `/chip-design-infrastructure:memory-keeper --domain ams`.

## Tool Notes
- **Mixed-signal co-simulation (Xcelium AMS / VCS AMS / Questa ADMS):** Always run a negative control (disconnect one analog enable/supply or invert calibration polarity) to prove the behavioral/analog view is bound and not shadowed by an empty black-box stub.
- **Open-source fallback (`ngspice` / `xyce` + Verilator):** When commercial AMS co-sim or SPICE correlation tools are unavailable, record unchecked items explicitly as `not checked` and withhold `ams.signoff=true`.

## Recurring Patterns & Fixes
- **Connect-module threshold mismatch:** Bind connect-module `vsup`/`vthi`/`vtlo` explicitly to each domain's nominal voltage rail (`design_state.power_intent`) so low-voltage analog blocks do not drive spurious `X` into digital logic.
- **Instantaneous PLL lock in behavioral models:** Model realistic lock-counter / settling time from datasheet or SPICE waveforms so digital reset-release and firmware polling loops are genuinely exercised.
- **Verilog-A convergence stalls:** Wrap discontinuous transitions with `transition()` / `slew()` and add small shunt conductance on floating high-impedance nodes.
