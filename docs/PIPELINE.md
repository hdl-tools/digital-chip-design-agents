# Orchestrator Flows & End-to-End Pipeline

This page describes how the domain orchestrators sequence their stages and how
the 14 design domains connect into a full chip design pipeline. For the complete
per-domain flow detail, see [`MASTER_INDEX.md`](MASTER_INDEX.md).

## Orchestrator Flows

Each orchestrator enforces a strict stage sequence with loop-back rules. Each flow's
authoritative stage sequence, sign-off criteria and loop-back rules are in its agent file,
`plugins/<domain>/agents/*-orchestrator.md`; this page does not restate the rules.

**Physical Design** (example):
```
floorplan → placement → cts → routing → extraction →
timing_optimization → power_optimization → area_optimization → ir_em → signoff
```

When a stage fails, the orchestrator classifies the failure, then follows the loop-back rule
for that stage and failure: it loops back to a named earlier stage, retries the stage, or
escalates. Every loop-back rule has an iteration cap. A loop that reaches its cap escalates to
you with the full state and a recommendation.

```mermaid
flowchart LR
    S[Stage runs] --> R{Result}
    R -- PASS --> N[Next stage]
    R -- "FAIL / WARN" --> C[failure_class]
    C -- "refine / regenerate,<br/>iterations left" --> L[Loop back or retry]
    L --> S
    C -- "escalate class,<br/>or cap reached" --> E[/Escalate to you/]
```

All 14 domain orchestrators follow the same pattern with domain-specific stages
and criteria. `tests/test_agent_contract.py` checks this table against the agent files.

| Domain | Stage sequence |
|---|---|
| Architecture | spec_analysis → arch_exploration → perf_modelling → power_area_estimation → risk_assessment → arch_signoff |
| RTL design | module_planning → rtl_coding → design_input_check → lint_check → cdc_rdc_analysis → synth_check → rtl_signoff |
| HLS | algorithm_analysis → directive_planning → hls_synthesis → rtl_qc → cosimulation → hls_signoff |
| Functional verification | tb_architecture → test_planning → uvm_tb_build → directed_tests → constrained_random → coverage_analysis → formal_assist → regression_signoff |
| Formal | property_planning → environment_setup → fpv_run → cex_analysis → lec_run → formal_signoff |
| Logic synthesis | constraint_setup → compile_explore → compile_final → netlist_qc → synthesis_signoff |
| DFT | dft_architecture → bist_insertion → jtag_setup → scan_insertion → atpg → dft_signoff |
| Physical design | floorplan → placement → cts → routing → extraction → timing_optimization → power_optimization → area_optimization → ir_em → signoff |
| STA | constraint_validation → multi_corner_analysis → path_analysis → exception_review → eco_guidance → sta_signoff |
| SoC integration | ip_procurement → ip_configuration → bus_fabric_setup → top_integration → chip_level_sim → integration_signoff |
| Memory IP | memory_requirements → macro_selection → array_architecture → redundancy_repair → view_generation → integration_prep → memory_signoff |
| Power intent / UPF | power_architecture → upf_authoring → static_lp_checks → power_aware_sim → power_intent_signoff |
| Silicon validation | bringup_prep → ate_pattern_bringup → silicon_characterization → failure_triage → silicon_signoff |
| AMS integration | analog_ip_qualification → behavioral_modeling → mixed_signal_cosim → peripheral_fw_handoff → ams_signoff |
| Compiler toolchain | isa_analysis → backend_dev → assembler_dev → linker_config → runtime_libs → toolchain_validation → toolchain_signoff |
| Embedded firmware | bsp_development → peripheral_drivers → rtos_integration → driver_validation → system_integration → firmware_signoff |
| FPGA emulation | rtl_adaptation → partitioning → fpga_synthesis → bring_up → sw_validation → proto_signoff |
| Infrastructure | tool_discovery → module_discovery → tool_installation → wrapper_deployment → mcp_configuration → environment_validation |

## End-to-End Pipeline

The 17 design domains (+ infrastructure and the meta pipeline orchestrator) map to a complete chip
design pipeline:

```mermaid
flowchart TD
    SPEC([Specification]) --> ARCH[1. Architecture Evaluation]
    ARCH --> RTL[2. RTL Design]
    ARCH --> HLS[3. HLS] --> RTL
    RTL --> VER[4. Functional Verification]
    RTL --> FOR[5. Formal Verification]
    VER & FOR --> SYN[6. Logic Synthesis]
    SYN --> DFT[7. DFT] --> PD[8. Physical Design]
    PD <--> STA[9. STA]
    PD --> TO([Tape-out]) --> SVAL[16. Silicon Validation / Debug]
    ARCH --> SOC[10. SoC IP Integration]
    ARCH --> MEM[11. Memory IP Design]
    MEM -- "macros + views" --> DFT & PD & STA
    ARCH --> UPF[12. Power Intent / UPF]
    UPF -- "UPF + PST" --> SYN & PD & STA & DFT
    ARCH --> AMS[17. AMS Integration]
    AMS -- "AMS models + signoff" --> SOC & VER & PD & FW
    ARCH --> CC[13. Compiler Toolchain] --> FW[14. Embedded Firmware]
    ARCH --> FPGA[15. FPGA Emulation]
    META{{Meta / Pipeline Orchestrator}}
    VER & FOR -. "fix_request" .-> META
    META -. "fix, then re-verify" .-> RTL
    SYN & PD & STA -. "refinement_needed" .-> META
    META -. "refine, then approved replay" .-> ARCH
```

The same map in plain text:

```
[Specification]
      │
      ▼
[1. Architecture Evaluation] ──► microarch doc
      │
      ├──► [2. RTL Design]  ◄── [3. HLS] (algorithm blocks)
      │           │
      │           ├──► [4. Functional Verification] ──┐
      │           └──► [5. Formal Verification]    ───┤ fix_request (DUT bug)
      │                       │                       ▼
      │                       │              [Meta / Pipeline Orch.] ──► RTL fix, re-verify
      │                       ▼                       ▲
      │              [6. Logic Synthesis] ────────────┤ refinement_needed
      │                       │                       │ (synthesis, PD, STA)
      │                       ▼                       │
      │                  [7. DFT]                     │
      │                       │                       │
      │                       ▼                       │
      │              [8. Physical Design] ◄──► [9. STA]
      │                       │
      │                   [Tape-out] ──► [16. Silicon Validation / Debug]
      │
      ├──► [10. SoC IP Integration]  (if SoC-level work)
      ├──► [11. Memory IP Design]    ──► macros + views ──► DFT / PD / STA
      ├──► [12. Power Intent / UPF]  ──► UPF + PST ──► Synthesis / PD / STA / DFT
      ├──► [13. Compiler Toolchain]  (if custom CPU)
      ├──► [14. Embedded Firmware]
      ├──► [15. FPGA Emulation]      (pre-silicon SW dev)
      └──► [17. AMS Integration]     ──► AMS models + signoff ──► SoC / Verification / PD / FW
```

## Cross-Domain Loops

The pipeline orchestrator (`chip-design-meta`) runs these loops between domains. Its agent
file, `plugins/meta/agents/pipeline-orchestrator.md`, holds the rules.

- **Fix loop (multi-servicer via `route_to`).** Verification or formal files a `fix_request`
  for a DUT bug (`route_to: "rtl-design"`, default when absent); STA files a `fix_request`
  with `route_to: "pd"` (ECO batch ≤ 2% cells), `route_to: "synthesis"` (synthesis/SDC
  timing/power fix), or `route_to: "power-intent"` (missing UPF isolation/level-shifter
  strategy). The pipeline orchestrator dispatches the routed servicer (`rtl-design`,
  `synthesis`, `pd`, or `power-intent`), verifies closure (`rtl_response` or
  `servicer_response`), and re-runs the originating detector (`created_by`), up to
  `pipeline_config.max_cross_domain_iterations` times (default 3) before it escalates.
- **Architecture refinement.** Synthesis, PD or STA set `architecture.refinement_needed` when a
  constraint cannot be met at their level. When no `fix_request` is open, the pipeline
  orchestrator re-runs architecture in refinement mode, marks the downstream sign-offs it
  obsoletes as stale, and stops at a `refinement_replay` approval.
- **Replay chain.** After you approve the replay, it re-runs the stale domains one at a time
  (RTL rework, verification/formal, synthesis, DFT, STA, PD), records its progress after each
  domain so an interrupted run resumes, and checks that the requester's constraint closed.

Open `fix_request`s are always serviced before a refinement.
