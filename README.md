# digital-chip-design-agents

> Claude Code marketplace plugin — full digital chip design pipeline.  
> 19 plugins · 20 skill files · 17 chip-design domains + infrastructure + pipeline orchestrator · closed-loop multi-servicer feedback.

[![Validate](https://github.com/hdl-tools/digital-chip-design-agents/actions/workflows/validate.yml/badge.svg)](https://github.com/hdl-tools/digital-chip-design-agents/actions/workflows/validate.yml)

---

## At a Glance

| | | |
|:---:|:---:|:---:|
| **19** plugins | **19** orchestrator agents | **20** skills |
| **17** chip-design domains | **12** failure classes | **3** recovery strategies |
| **1** shared `design_state.json` | **2**-tier persistent memory | **5** supported AI assistants |

```mermaid
pie showData
    title Plugins by pipeline phase
    "Front end (architecture, RTL, HLS, verification, formal)" : 5
    "Implementation (synthesis, DFT, STA, PD, power-intent)" : 5
    "Integration, memory IP and AMS (SoC, memory-ip, ams)" : 3
    "Software, prototyping and silicon val (compiler, firmware, FPGA, silicon-val)" : 4
    "Support (infrastructure, pipeline meta)" : 2
```

---

## Quick Start

With Node.js (≥18), install everything with one command — no clone, no Python:

```bash
npx digital-chip-design-agents      # detects your AI agents and installs after a confirm
```

Then just describe your task in natural language:

```
Run the RTL design flow for my AXI DMA controller block
Analyse timing violations on this routed DEF and suggest ECOs
Build a UVM testbench for my FIFO block
```

Claude automatically loads the correct skill before executing.

For the install script, selective marketplace install, other AI assistants
(Copilot / Gemini / OpenCode / Codex), and all flags, see
**[docs/INSTALL.md](docs/INSTALL.md)**.

---

## The Pipeline

The 17 design domains connect into one spec→tape-out→post-silicon pipeline. Infrastructure prepares the
tools first. The pipeline orchestrator closes the loops between domains: verification, formal, and STA
back to RTL/synthesis/PD/power-intent, and timing or area problems back to architecture.

```mermaid
flowchart TD
    INFRA["0 · Infrastructure<br/>tool discovery, wrappers, MCP"]:::support
    SPEC([Product specification])
    ARCH["1 · Architecture<br/>microarch, PPA, risk"]:::front
    RTL["2 · RTL design<br/>SV, lint, CDC, synth check"]:::front
    HLS["3 · HLS<br/>C/C++ to RTL"]:::front
    VER["4 · Functional verification<br/>UVM, coverage, regression"]:::front
    FOR["5 · Formal<br/>FPV + LEC"]:::front
    SYN["6 · Logic synthesis<br/>SDC, netlist, LEC"]:::impl
    DFT["7 · DFT<br/>BIST, JTAG, scan, ATPG"]:::impl
    PD["8 · Physical design<br/>floorplan to sign-off"]:::impl
    STA["9 · STA<br/>multi-corner, ECO"]:::impl
    GDS([Tape-out / GDS II])
    SOC["10 · SoC integration"]:::integ
    MEM["11 · Memory IP<br/>macros, ECC, repair, views"]:::integ
    UPF["12 · Power intent / UPF<br/>domains, PST, ISO/LS, LP"]:::impl
    CC["13 · Compiler toolchain"]:::sw
    FW["14 · Embedded firmware"]:::sw
    FPGA["15 · FPGA emulation"]:::sw
    SVAL["16 · Silicon validation<br/>bring-up, ATE, PVT shmoo"]:::sw
    AMS["17 · AMS integration<br/>analog IP, Verilog-A/RNM, co-sim"]:::integ
    META{{"Pipeline orchestrator<br/>fix_request loop · refinement replay"}}:::support

    INFRA -.-> SPEC --> ARCH
    ARCH --> RTL & HLS & SOC & MEM & UPF & AMS & CC & FPGA
    HLS --> RTL
    RTL --> VER & FOR
    VER & FOR --> SYN
    SYN --> DFT --> PD
    PD <--> STA
    MEM --> DFT & PD & STA
    UPF --> SYN & PD & STA & DFT
    AMS --> SOC & VER & PD & FW
    PD --> GDS --> FW & SVAL
    CC --> FW

    VER & FOR -. "DUT bug: fix_request" .-> META
    STA -. "ECO / SDC / UPF: fix_request" .-> META
    META -. "fix, then re-verify" .-> RTL & SYN & PD & UPF
    SYN & PD & STA -. "refinement_needed" .-> META
    META -. "refine, then replay" .-> ARCH

    classDef front fill:#dbeafe,stroke:#1d4ed8,color:#0f172a
    classDef impl fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef integ fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef sw fill:#f3e8ff,stroke:#7e22ce,color:#0f172a
    classDef support fill:#e5e7eb,stroke:#374151,color:#0f172a
```

See **[docs/PIPELINE.md](docs/PIPELINE.md)** for the pipeline in detail and
[docs/MASTER_INDEX.md](docs/MASTER_INDEX.md) for the per-domain flow documents and handoff
packages.

---

## Available Plugins

| Plugin Name | Domain | Invoke When You Want To... |
|-------------|--------|---------------------------|
| `chip-design-architecture` | Architecture Evaluation | Explore microarch candidates, estimate PPA, assess risk |
| `chip-design-rtl` | RTL Design (SystemVerilog) | Write, lint, CDC-check, or synthesis-check RTL |
| `chip-design-verification` | Functional Verification (UVM) | Build testbench, write tests, close coverage, triage and run regression |
| `chip-design-formal` | Formal Verification (FPV/LEC) | Prove properties, analyse counterexamples, check equivalence |
| `chip-design-synthesis` | Logic Synthesis | Set up SDC, run synthesis, QC the netlist |
| `chip-design-dft` | Design for Test | Plan DFT, insert BIST and JTAG, insert scan, run ATPG |
| `chip-design-sta` | Static Timing Analysis | Analyse timing, guide ECO closure, sign off timing |
| `chip-design-hls` | High-Level Synthesis | Convert C/C++ to RTL, optimise directives, co-simulate |
| `chip-design-pd` | Physical Design | Full PD flow: floorplan → placement → CTS → routing → extraction → IR/EM → sign-off |
| `chip-design-soc` | SoC IP Integration | Qualify IPs, configure bus fabric, run chip-level sim |
| `chip-design-memory-ip` | Memory IP Design | Select SRAM/RF/ROM macros, architect banking & ECC, allocate repair, qualify views |
| `chip-design-power-intent` | Power Intent / UPF | Author IEEE 1801 UPF domains, PST, isolation/level-shifter/retention strategies, static LP checks & PA sim |
| `chip-design-silicon-val` | Silicon Validation / Debug | Lab/ATE bring-up, STIL/WGL pattern correlation, PVT shmoo characterization, scan-dump triage & sign-off |
| `chip-design-ams` | AMS Integration | Qualify analog IP blocks (PLL/ADC/LDO/SerDes), generate behavioral/Verilog-A/RNM models, run mixed-signal co-sim & peripheral firmware handoff |
| `chip-design-compiler` | Compiler Toolchain | Build LLVM/GCC backend, assembler, linker, runtime for custom ISA |
| `chip-design-firmware` | Embedded Firmware | BSP, HAL drivers, RTOS integration, firmware validation |
| `chip-design-fpga` | FPGA Emulation | Port ASIC to FPGA, bring up hardware, validate SW on prototype |
| `chip-design-infrastructure` | Infrastructure & Memory | Detect EDA tools, deploy wrappers, configure MCP servers, distil domain memory |
| `chip-design-meta` | Pipeline Orchestration | Drive closed-loop verification↔RTL feedback, service architecture refinements, run approved replays |

**Optional companion:** [`hdl-rtl-skill`](https://github.com/hdl-tools/hdl-rtl-skill) adds a
slang-backed per-write lint hook, golden RTL templates and an anti-pattern catalogue (Claude
Code only). The RTL-authoring plugins here (`rtl`, `fpga`, `soc`, `memory-ip`, `hls`) use it
when it is installed and carry the same lint rules themselves when it is not.

---

## How It Works

Each plugin installs two things:

1. **A Skill** (`plugins/<domain>/skills/<domain>/SKILL.md`) — domain knowledge Claude reads
   before executing. Contains stage-by-stage rules, QoR metrics, common fixes, and output
   requirements.

2. **An Orchestrator Agent** (`plugins/<domain>/agents/<domain>-orchestrator.md`) — a subagent
   that manages the full multi-stage flow. It sequences stages, enforces pass/fail criteria,
   applies loop-back rules when a stage fails, and escalates clearly when human input is needed.

Skills are loaded autonomously by Claude when you describe a task. Orchestrators are
invoked explicitly when you want to run a complete flow end-to-end.

### Inside an orchestrator

Every orchestrator runs the same loop. Its stages, sign-off criteria and loop-back rules
differ, and its agent file is the authority for them.

```mermaid
flowchart TD
    START([Invoke]) --> MEMR[Read memory:<br/>knowledge.md + past runs]
    MEMR --> GATE{Required<br/>constraints present?}
    GATE -- no --> GAP[/pending_approval: constraint_gap/]
    GATE -- yes --> STAGE[Run the next stage<br/>with its skill]
    STAGE --> EVAL{Stage result}
    EVAL -- "FAIL / WARN" --> RULE{Loop-back rule with<br/>iterations left?}
    RULE -- "yes: loop back or retry" --> STAGE
    RULE -- "no, or an escalate class" --> ESC[/Escalate with<br/>state + recommendation/]
    EVAL -- PASS --> MORE{More stages?}
    MORE -- yes --> STAGE
    MORE -- no --> CP{Checkpoint configured<br/>and not yet approved?}
    CP -- yes --> WAIT[/pending_approval: checkpoint/]
    CP -- no --> SIGN([Sign off + hand off])
    GAP & ESC & WAIT & SIGN --> MEMW[(Upsert experience<br/>record by run_id)]
```

Every stage appends one `history[]` entry to `design_state.json`, the state file all
orchestrators share. Each orchestrator writes only its own part of that file.

### Failure classes and recovery

Each failed stage gets one of 12 failure classes. The class decides the recovery strategy:
the orchestrator derives it from a fixed table and does not choose it.

```mermaid
flowchart LR
    C1["functional · timing · power_area<br/>coverage_gap · connectivity"]:::refine --> S1["<b>refine</b><br/>keep the artifact,<br/>fix the named defect"]:::refine --> A1(["loop_back_to: stage<br/>with the defect as feedback"])
    C2["drc_lvs · tool_error"]:::regen --> S2["<b>regenerate</b><br/>discard and re-run<br/>the generating stage"]:::regen --> A2(["retry_stage or<br/>loop_back_to: generator"])
    C3["input_setup · tool_missing<br/>spec_gap · resource_limit"]:::esc --> S3["<b>escalate</b><br/>stop; a person<br/>decides"]:::esc --> A3(["escalate, saying<br/>what to supply"])

    classDef refine fill:#dcfce7,stroke:#15803d,color:#0f172a
    classDef regen fill:#fef3c7,stroke:#b45309,color:#0f172a
    classDef esc fill:#fee2e2,stroke:#b91c1c,color:#0f172a
```

`input_setup` (the tool ran correctly on the wrong inputs) and `tool_missing` (the tool never
ran) always escalate: a retry would reproduce them.

### The closed verification↔RTL loop

When verification or formal finds a DUT bug, it files a `fix_request` and escalates. The
pipeline orchestrator routes the fix to RTL and re-runs the check that found the bug, up to
`pipeline_config.max_cross_domain_iterations` times (default 3).

```mermaid
sequenceDiagram
    autonumber
    participant V as Verification / Formal
    participant S as design_state.json
    participant P as Pipeline orchestrator
    participant R as RTL orchestrator
    V->>S: fix_request (status: open)
    V-->>P: exit: decision = escalate
    P->>S: read open fix_requests
    loop until resolved or the iteration cap
        P->>R: dispatch with fix_request.id
        R->>S: apply fix, update fix_request
        P->>V: re-verify (originating check)
        V->>S: pass, or a new fix_request
    end
    alt every fix_request resolved
        P->>S: archive, sign off
    else cap reached
        P->>S: pending_approval: escalation
    end
```

### Architecture refinement and replay

When synthesis, PD or STA find that a timing, power or area target cannot be met at their
level, they flag `architecture.refinement_needed`. The pipeline orchestrator re-runs
architecture, marks the downstream sign-offs that refinement obsoletes as stale, and stops.
After you approve, it replays the stale domains one at a time and checks that the original
constraint closed.

```mermaid
flowchart TD
    REQ["Synthesis / PD / STA<br/>refinement_needed"] --> ARCH[Architecture<br/>refinement mode]
    ARCH --> INV[Mark obsoleted<br/>sign-offs stale]
    INV --> APP{{"You approve<br/>refinement_replay"}}
    APP --> CHAIN
    subgraph CHAIN["Replay chain — one domain at a time, resumable"]
        direction LR
        R1[RTL rework] --> R2[Verification / formal] --> R3[Synthesis] --> R4[DFT] --> R5[STA] --> R6[PD]
    end
    CHAIN --> CONV{Constraint<br/>closed?}
    CONV -- yes --> DONE([Replay closed])
    CONV -- no --> ESC[/Escalate/]
```

The replay chain records its progress after each domain, so an interrupted run resumes where
it stopped. Open `fix_request`s are always serviced before a refinement.

---

## Memory System

Each domain orchestrator reads from and writes to a two-tier persistent memory store in one
central, per-user root, so every project on the machine shares what earlier runs learned:
`${XDG_DATA_HOME:-~/.local/share}/chip-design-agents/digital/memory` (Windows:
`%LOCALAPPDATA%\chip-design-agents\digital\memory`). Set `CHIP_DESIGN_MEMORY_ROOT` to keep a
project's memory separate. The repository's own `memory/` tree only seeds the central root
with its `knowledge.md` files.

```mermaid
flowchart LR
    subgraph ROOT["Central memory root (per user)"]
        K[("&lt;domain&gt;/knowledge.md<br/>distilled patterns")]
        X[("&lt;domain&gt;/experiences.jsonl<br/>one record per run")]
    end
    SEED["repo memory/<br/>seed knowledge"] -. "first run, if absent" .-> K
    O[Domain orchestrator] -- "session start: read" --> K
    O -- "every termination: upsert" --> X
    X -- "memory-keeper skill: distil" --> K
    X -- "qor_trends.py" --> T[QoR trends +<br/>regression flags]
    X -- "query_experiences (MCP)" --> P[Ranked prior fixes]
```

- **`<root>/<domain>/knowledge.md`** — distilled summaries (failure patterns, tool flags, PDK
  quirks) read by every orchestrator at session start.
- **`<root>/<domain>/experiences.jsonl`** — one record per run, upserted by `run_id`, written on
  every termination path (signoff, escalation, or abandon).

Distil accumulated records back into `knowledge.md` with the `memory-keeper` skill, and track
QoR metrics across runs with `tools/qor_trends.py` (outside a checkout, the installers put it
in `<data>/chip-design-agents/digital/runtime/tools/`; see
[docs/INSTALL.md](docs/INSTALL.md#wrappers-mcp-servers-and-analysis-tools)). See **[memory/README.md](memory/README.md)**
for the full schema, distilling workflow, and QoR trend examples.

---

## Repo Structure

```
digital-chip-design-agents/
├── .claude-plugin/marketplace.json   ← Marketplace registry (all 19 plugins)
├── plugins/                          ← One isolated directory per plugin (skill + orchestrator)
├── ides/                             ← IDE-specific config files (Copilot / Gemini / OpenCode / Codex)
├── memory/                           ← Seed knowledge for the central memory root (see memory/README.md)
├── docs/                             ← Install guide, pipeline map, per-domain flow docs, state schema
├── tools/                            ← qor_trends.py, experience_search.py, shared agent sections + sync
├── tests/                            ← Contract tests for agents, skills, schema and installers
└── .github/workflows/                ← CI (validate.yml) and release (release.yml)
```

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). PRs welcome for:
- Improved domain rules or QoR metrics in any SKILL.md
- New loop-back rules in orchestrators
- New skill domains (e.g., package/chiplet, hardware security)

CI validates all files on every PR — the validate workflow must pass before merge.

---

## License

MIT — see [LICENSE](LICENSE).
