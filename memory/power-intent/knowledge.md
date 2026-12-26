# Power Intent / UPF Domain Knowledge

Curated lessons learned from multi-voltage and low-power IEEE 1801 UPF flows.
Updated by `/chip-design-infrastructure:memory-keeper --domain power-intent`.

## Tool Notes
- **Synopsys VC LP / Cadence Conformal LP:** Always run static LP checks on both RTL+UPF and post-synthesis/post-PD netlists; isolation/level-shifter mapping errors frequently appear after synthesis boundary optimization.
- **Power-Aware Simulation (VCS NLP / Xcelium PA / Questa PA):** Run a negative control (disable one isolation rule) to prove UPF corruption semantics are active; a green simulation without UPF flags active gives false confidence.
- **Open-source fallback:** Tcl syntax linting catches structural UPF mistakes but cannot verify `ISO_MISSING`, `LS_MISSING`, or dynamic `X`-corruption — record unchecked items explicitly as `not checked`.

## Recurring Patterns & Fixes
- **Active-low resets across switched boundaries:** Default isolation `-clamp_value 0` corrupts active-low resets (`rst_n`); explicitly set `-clamp_value 1`.
- **Always-on control signals:** `iso_en`, `ret_save`, `ret_restore`, and `pwr_sw_en` must originate from `PD_AON` (or always-on buffered paths) so they remain valid while switched domains are off.
- **Level shifters on timing-critical paths:** Avoid unnecessary voltage-domain crossings inside tight pipelines; when unavoidable, coordinate level-shifter delay budgets with `chip-design-sta`.
