---
name: hls
description: >
  High-Level Synthesis — C/C++ algorithm analysis, HLS directive optimisation,
  synthesis execution, and co-simulation verification. Use when converting C/C++
  to synthesisable RTL, optimising for latency/throughput/area targets using
  pragmas, or verifying that generated RTL matches the golden C model.
version: 1.0.0
author: chuanseng-ng
license: MIT
allowed-tools: Read, Write, Bash
---

# Skill: High-Level Synthesis (HLS)

<!-- BEGIN SHARED:runtime-path-handoff (synced from tools/agent_shared_sections.md - edit there, then run tools/sync_agent_sections.py) -->
## Runtime Path Handoff (strict tasks)
For a task explicitly scoped to strict operation by the host, apply this even
if the environment has been lost or altered. Use the independent
`--require-strict` flag on every supported memory entrypoint. Apply this
contract **before any stage, delegation, memory access or tool execution**,
including on resume. It takes precedence over legacy default-path examples
below. A read-only reference request does not activate a workflow.

1. The host supplies the exact absolute original checkout (`<SRC>`), the
   existing task-owned memory directory (`<MEM>`), the trusted Python
   executable (`<PY>`) and the absolute task workspace (`<WORK>`). Preserve
   `CHIP_DESIGN_SOURCE_ROOT=<SRC>`, `CHIP_DESIGN_MEMORY_ROOT=<MEM>` and
   `CHIP_DESIGN_MEMORY_STRICT=1` in the tool environment.
2. Execute the following argument vector (substitute actual values; preserve
   spaces and Unicode, do not concatenate unquoted shell paths):
   `["<PY>", "-I", "-B", "-X", "utf8", "<SRC>/plugins/infrastructure/skills/memory-keeper/memory_root.py", "--require-strict", "--context", "--memory-root", "<MEM>"]`.
   Require exit 0 and parse the JSON; compare `source_root`, `memory_root`,
   `python` and `strict: true` to the supplied context. Missing configuration,
   mismatches, missing original files or a failed resolver mean STOP, not
   global/seed fallback. Do not initialize, migrate or seed memory implicitly.
3. All repository references (`plugins/`, `tools/`, `docs/` and seed
   documentation) resolve under `<SRC>`, never the domain plugin cache or
   current working directory. Use absolute original script paths and the
   verified interpreter; never change into the source tree to make a
   relative memory path work. Use `<MEM>` for every live memory read/write,
   and `<WORK>` for project state (including `design_state.json`). Keep
   original sources read-only and use only approved task output locations.
4. Pass the verified absolute context and task workspace to every delegated
   agent (including both meta-pipeline dispatch directions), and propagate
   the same environment to each subprocess. Each child independently repeats
   the context check before acting; a prompt alone does not establish
   environment inheritance. For memory_root.py, distill.py, experience_search.py,
   qor_trends.py and mcp-memory.py, invoke the verified interpreter with
   `-I -B -X utf8` and absolute script path, then pass both
   `--require-strict --memory-root <MEM>` independently of the environment.
   If the harness cannot supply or preserve this binding, STOP.
   Do not launch an extra lifecycle to obtain dependencies.
5. Optional memory MCP is allowed only with separately verified source and
   scoped memory binding. The bundled MCP template is legacy-only unless
   configured with the exact absolute interpreter, source script, strict flag,
   explicit memory root and the three environment bindings above. Do not
   register an unbound server or allow external/global memory writes in strict tasks.
   The host must enforce isolation and ownership; this check is not a
   filesystem sandbox. A stage requiring unapproved installation, source
   mutation or global state is BLOCKED in this route.

Non-strict upstream operation remains available under its original resolver
contract; these strict task checks do not enable or change the default flow.
<!-- END SHARED:runtime-path-handoff -->

## Invocation

- **If invoked by a user** presenting an HLS task: immediately spawn the
  `chip-design-hls:hls-orchestrator` agent and pass the full user
  request and any available context. Do not execute stages directly.
- **If invoked by the `hls-orchestrator` mid-flow**: do not spawn a new agent.
  Treat this file as read-only — return the requested stage rules, sign-off
  criteria, or loop-back guidance to the calling orchestrator.

Spawning the orchestrator from within an active orchestrator run causes recursive
delegation and must never happen.

## Pre-run Context

`<MEM>` below is the resolved memory root, never the literal `memory/` directory.
For strict tasks use Runtime Path Handoff. In non-strict mode: an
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

1. `<MEM>/hls/knowledge.md` — known failure patterns, successful tool flags, PDK/tool quirks.
   Incorporate its guidance into every stage decision. If absent, proceed without it.
2. `<MEM>/hls/run_state.md` — current run identity (`run_id`, `design_name`, `tool`,
   `last_stage`). Use this to resume correctly after interruption. If absent, a new run
   is starting; the orchestrator will create this file before the first stage.

This pre-run read applies whether this skill is loaded by a user or called by the
orchestrator mid-flow. It ensures the fix database is consulted before any diagnosis step.

## Purpose
Convert C/C++/SystemC algorithmic descriptions to synthesisable RTL.
Covers algorithm analysis for HLS compatibility, pragma/directive optimisation,
and co-simulation to verify RTL matches the golden C model.

---

## Supported EDA Tools

### Open-Source
- **Bambu HLS** (`bambu`) — open-source HLS from Politecnico di Milano
- **LegUp HLS** — FPGA-targeted HLS built on LLVM
- **Calyx / Futil** — infrastructure for HLS compilers (academic)
- **MLIR/CIRCT** (`circt-opt`) — compiler infrastructure for hardware design

### Proprietary
- **Xilinx Vitis HLS** (`vitis_hls`, dialect `xilinx`) — C/C++ to RTL for AMD/Xilinx devices
- **Cadence Stratus** (`stratus`, dialect `cadence`) — SystemC/C++ HLS for ASIC and FPGA
- **Siemens Catapult** (`catapult`, dialect `siemens`) — algorithmic synthesis from C++/SystemC

---

## Stage: algorithm_analysis

### HLS-Hostile Patterns (must fix before synthesis)
1. Dynamic memory (malloc/new) → replace with fixed-size static arrays
2. Recursive functions → convert to iterative with explicit stack
3. Pointer aliasing → use `restrict` keyword or restructure accesses
4. System calls (printf, file I/O) → wrap in `#ifndef __SYNTHESIS__`
5. Function pointers → replace with switch/case dispatch
6. Data-dependent loop bounds → add maximum bound + early-exit flag
7. Floating-point → evaluate fixed-point (`ap_fixed<W,I>` for Vitis HLS)

### Analysis Steps
1. Identify innermost critical loop — the performance bottleneck
2. Analyse loop-carried dependencies — limit achievable II
3. Classify memory access: sequential (burst-able) vs random (expensive)
4. Calculate theoretical minimum latency: trip_count × body_latency

### QoR Metrics to Evaluate
- All HLS-hostile patterns resolved
- Critical loop identified with dependency graph
- Theoretical II lower bound computed

### Output Required
- Algorithm analysis report
- Fixed-point type recommendations (if applicable)
- Critical loop dependency graph

---

## Stage: directive_planning

### Pipelining and Throughput
```cpp
#pragma HLS PIPELINE II=1          // Pipeline loop, target II=1
#pragma HLS DATAFLOW                // Task-level pipelining
#pragma HLS LOOP_FLATTEN            // Flatten nested loops
#pragma HLS LOOP_MERGE              // Merge sequential loops
```

### Latency and Unrolling
```cpp
#pragma HLS UNROLL factor=4        // Partial unroll (4 parallel copies)
#pragma HLS UNROLL                  // Full unroll (small trip counts only)
```

### Memory and Interfaces
```cpp
#pragma HLS ARRAY_PARTITION variable=buf cyclic factor=4
#pragma HLS INTERFACE mode=axis port=data       // AXI4-Stream
#pragma HLS INTERFACE mode=m_axi port=mem       // AXI4 master
#pragma HLS INTERFACE mode=s_axilite port=ctrl  // AXI4-Lite registers
```

### Resource Binding
```cpp
#pragma HLS BIND_OP op=mul impl=dsp      // Force multiply to DSP
#pragma HLS ALLOCATION operation=mul limit=4   // Cap DSP count
```

### Strategy by Target
| Target | Primary Directives |
|--------|--------------------|
| Low latency | UNROLL + PIPELINE II=1 |
| High throughput | PIPELINE + DATAFLOW + ARRAY_PARTITION |
| Low area | ALLOCATION limits + no UNROLL |
| Balanced | PIPELINE II=1 inner loop + ARRAY_PARTITION |

### QoR Metrics to Evaluate
- Achieved II: ≤ `design_state.constraints.hls.target_ii` (one of target_ii or target_latency_cycles must be set; prefer target_ii if both — see Constraint Validation section)
- Latency: ≤ `design_state.constraints.hls.target_latency_cycles` cycles (one of target_ii or target_latency_cycles must be set)
- Area: within budget
- No directive synthesis errors

### Output Required
- Annotated source with all directives and justifications
- Directive justification table

---

## Stage: hls_synthesis

### Domain Rules
1. Synthesise at target clock period
2. Check HLS report: latency, II, resource usage
3. Compare achieved vs target — loop back to directives if miss
4. Flag any warnings: unresolved dependencies, failed II, inferred latches
5. Verify interface protocols match system integration requirements

### QoR Metrics to Evaluate
- II: matches or beats `design_state.constraints.hls.target_ii` (one of target_ii or target_latency_cycles must be set; prefer target_ii if both)
- Latency: within `design_state.constraints.hls.target_latency_cycles` cycles (one of target_ii or target_latency_cycles must be set)
- Area: within budget
- No latch inference warnings

### Output Required
- HLS synthesis report (latency, II, resource summary)
- Generated RTL files
- Unresolved warnings with justification

---

## Stage: rtl_qc

### Domain Rules
1. Run lint on HLS-generated RTL using the rtl-design skill's `lint_check` ERROR and WARNING
   levels. Generated RTL is linted for correctness — latches, multiple drivers, undriven
   outputs, width truncation — not for the rtl-design naming and style rules, which a
   generator will not follow; do not hand-edit generated RTL to satisfy them
2. Verify no latches in generated RTL. With slang this requires full elaboration
   (`slang -Weverything --ignore-unknown-modules <files>`); `--lint-only` skips elaboration and
   reports zero latches on any input, so it can never fail this check
3. Verify interface signal names match integration requirements
4. Check all registers reset correctly

### QoR Metrics to Evaluate
- Lint: 0 errors
- No latches inferred
- Interface ports match integration spec

### Output Required
- Lint report on HLS-generated RTL

---

## Stage: cosimulation

### Domain Rules
1. C testbench drives RTL through HLS wrapper
2. RTL outputs compared against C golden model automatically
3. Measure actual latency and II — must match HLS report ±5%
4. Exercise all code paths; test boundary conditions

### Common Failures
| Failure | Fix |
|---------|-----|
| Output mismatch | Check fixed-point overflow; increase bit widths |
| AXI handshake error | Fix INTERFACE pragma configuration |
| Latency differs | Verify loop bounds are static |
| X propagation | Initialise all variables in C source |

### QoR Metrics to Evaluate
- Co-simulation: 100% output match with C golden model
- Latency measured: within `design_state.constraints.hls.cosim_tolerance_pct`% of HLS report (default: 5%)
- II measured: matches HLS report exactly
- No simulation errors or X propagation

### Output Required
- Co-simulation pass/fail report
- Latency and II measurement log

---

## Stage: hls_signoff

### Sign-off Checklist
- [ ] All HLS-hostile patterns resolved
- [ ] Achieved II ≤ `design_state.constraints.hls.target_ii` (one of target_ii or target_latency_cycles must be set; prefer target_ii if both)
- [ ] Latency ≤ `design_state.constraints.hls.target_latency_cycles` cycles (one of target_ii or target_latency_cycles must be set)
- [ ] Area within budget
- [ ] RTL QC: lint clean, no latches
- [ ] Co-simulation: 100% output match; latency within `design_state.constraints.hls.cosim_tolerance_pct`% (default: 5%)
- [ ] Interface ports match system integration spec

### Output Required
- HLS RTL package (generated .v/.sv files)
- Co-simulation pass report
- HLS QoR report (latency, II, area)
- Interface documentation

---

## Constraint Validation

See `plugins/meta/skills/pipeline-orchestration/SKILL.md` §Constraints Schema for the authoritative schema and stage-entry validation rule.

**Required at entry (`algorithm_analysis`) — at least one must be non-null:**
- `constraints.hls.target_ii` — target initiation interval (one of target_ii or target_latency_cycles must be set; prefer target_ii if both)
- `constraints.hls.target_latency_cycles` — target latency in clock cycles (one of target_ii or target_latency_cycles must be set)

**Optional (schema defaults apply when absent):**
- `constraints.hls.cosim_tolerance_pct` (default: 5) — acceptable co-simulation latency deviation %
- `constraints.clock.clk_mhz` — target clock for synthesis (used if set; otherwise tool default)

---

## Memory

### Write on stage completion
After each stage completes (regardless of whether an orchestrator session is active),
write or overwrite one JSON record in `<MEM>/hls/experiences.jsonl` keyed by
`run_id`. This ensures data is persisted even if the flow is interrupted or called
without full orchestrator context.

Use `run_id` = `hls_<YYYYMMDD>_<HHMMSS>` (set once at flow start; reuse on each
stage update). Every JSON record written must include a top-level `"run_id"` field
whose value matches this key — this is what makes overwrites unambiguous. Set
`signoff_achieved: false` until the final sign-off stage completes.
### Run state (write before first stage, update after each stage)
Write `<MEM>/hls/run_state.md` as the **first action** before launching any tool:
```markdown
run_id:      hls_<YYYYMMDD>_<HHMMSS>
design_name: <design>
tool:        <primary tool>
start_time:  <ISO-8601>
last_stage:  <first stage name>
```
Update `last_stage` after each stage completes. This file lets wakeup-loop prompts
and resumed sessions identify the correct run without relying on in-memory state.
Create the file and parent directories if they do not exist.

### Optional: claude-mem index
If `mcp__plugin_ecc_memory__add_observations` is available in this session, emit each
applied fix as an observation to entity `chip-design-hls-fixes` after writing to
`experiences.jsonl`. Skip silently if the tool is absent — JSONL is the canonical record.
