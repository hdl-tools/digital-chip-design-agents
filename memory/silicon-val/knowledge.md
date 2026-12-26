# Silicon Validation / Debug Domain Knowledge

Curated lessons learned from post-silicon bring-up, ATE pattern correlation, shmoo characterization, and failure triage.
Updated by `/chip-design-infrastructure:memory-keeper --domain silicon-val`.

## Tool Notes
- **ATE platforms (Teradyne UltraFLEX / Advantest V93000):** Always run a negative control (invert one strobe bit) during pattern bring-up; a 100% pass with compare strobes accidentally masked gives false confidence.
- **Scan diagnosis (Tessent / TetraMAX / Modus):** Collect failing cycles across multiple voltage/frequency points before diagnosing; hold failures persist at slow clock while setup/IR-drop failures clear as clock slows.
- **Lab bench / offline fallback:** When ATE hardware or live silicon is unavailable, record unchecked measurements explicitly as `not checked` and withhold `silicon_val.signoff=true`.

## Recurring Patterns & Fixes
- **Vertical wall in voltage-frequency shmoo:** Indicates a hold violation or clock-gating glitch rather than setup; verify by lowering clock frequency — hold walls do not move with F.
- **Mid-voltage shmoo hole:** Often caused by simultaneous switching noise (SSN) / dynamic IR drop on socket or package; correlate with `chip-design-pd` IR-drop hotspots.
- **Single-die vs. systematic failure:** Screen at least 10 dies across wafer/lot splits before filing a silicon erratum or escalating for metal ECO / RTL respin.
