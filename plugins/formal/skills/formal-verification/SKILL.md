---
name: formal-verification
description: >
  Formal property verification (FPV) and logical equivalence checking (LEC).
  Use when proving design properties exhaustively, checking RTL vs gate-level
  netlist equivalence, verifying CDC crossings formally, or closing verification
  coverage gaps that simulation cannot efficiently reach.
version: 1.0.0
author: chuanseng-ng
license: MIT
allowed-tools: Read, Write, Bash
---

# Skill: Formal Verification (FPV + LEC)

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

When this skill is loaded and a user presents a formal verification task, **do not
execute stages directly**. Immediately spawn the
`chip-design-formal:formal-orchestrator` agent and pass the full user
request and any available context to it. The orchestrator enforces the stage
sequence, loop-back rules, and sign-off criteria defined below.

Use the domain rules in this file only when the orchestrator reads this skill
mid-flow for stage-specific guidance, or when the user asks a targeted reference
question rather than requesting a full flow execution.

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

1. `<MEM>/formal/knowledge.md` — known failure patterns, successful tool flags, PDK/tool quirks.
   Incorporate its guidance into every stage decision. If absent, proceed without it.
2. `<MEM>/formal/run_state.md` — current run identity (`run_id`, `design_name`, `tool`,
   `last_stage`). Use this to resume correctly after interruption. If absent, a new run
   is starting; the orchestrator will create this file before the first stage.

This pre-run read applies whether this skill is loaded by a user or called by the
orchestrator mid-flow. It ensures the fix database is consulted before any diagnosis step.

## Purpose
Exhaustively prove design properties and equivalence using formal methods.
Complements simulation-based verification for correctness proofs, protocol
compliance, and equivalence checking between RTL and gate-level netlists.

---

## Supported EDA Tools

### Open-Source
- **SymbiYosys** (`sby`) — formal property verification front-end for open-source solvers
- **Yosys** (`yosys`) — synthesis and equivalence checking back-end
- **Boolector** — SMT solver for bit-vector arithmetic
- **Z3** — general-purpose SMT solver from Microsoft Research
- **ABC** — logic synthesis and verification framework (sequential equivalence)
- **Tabby CAD Suite** — commercial bundle of sby + solvers (from YosysHQ)

### Proprietary
- **Cadence JasperGold** (`jg`, dialect `cadence`) — industry-standard FPV, CDC, DFT formal
- **Synopsys VC Formal** (`vcf`, dialect `synopsys`) — property checking and equivalence verification
- **Siemens Questa Formal** (`qformal`, dialect `siemens`) — FPV and coverage closure
- **Synopsys Formality** (`fm_shell`, dialect `synopsys`) — RTL↔netlist and netlist↔netlist
  equivalence (LEC); wrapper `wrap-fm.sh`
- **Cadence Conformal LEC** (`lec`, dialect `cadence`) — RTL↔netlist and netlist↔netlist
  equivalence (LEC); wrapper `wrap-lec.sh`

---

## Stage: property_planning

### Property Categories
1. **Safety**: "something bad never happens"
   `assert property (@(posedge clk) !(error && valid));`
2. **Liveness**: "something good eventually happens" (always bound the interval)
   `assert property (@(posedge clk) req |-> ##[1:MAX] ack);`
3. **Stability**: "output is stable while condition holds"
   `assert property (@(posedge clk) valid |-> $stable(data));`
4. **Reachability**: "a state is reachable" (use cover, not assert)
   `cover property (@(posedge clk) state == DONE);`

### Domain Rules
1. Every spec feature: at least one property or cover point
2. All properties: include descriptive name and failure message
3. Liveness properties: always bound with ##[1:BOUND]
4. Use `$past()`, `$rose()`, `$fell()` over manual delay logic
5. `disable iff`: use for reset gating
6. Take the RTL hand-off as an input: every entry in `design_state.rtl.unverified[]` (claims
   the RTL flow concluded without a tool run) gets a property, a cover, or a written reason it
   is not formally tractable and who checks it instead. If `rtl.unverified` is absent the RTL
   flow did not report — say so in the property plan and derive the targets below from the RTL
   yourself; do not read "absent" as "nothing to prove"
7. Prove at boundary parameter values, not only the default: a proof holds for one
   parameterisation. Re-run at `WIDTH=1`, `DEPTH=1` and `2`, `N=1`, and any non-power-of-two
   value the module accepts. A guarded `initial`/`$fatal` parameter assertion in the RTL sits
   inside `synthesis translate_off` and may be invisible to the formal front-end, so restate
   the legal parameter range in the environment

### Property Targets Lint Cannot Prove
A clean lint run says nothing about these. Each applies wherever the structure exists:

| Structure | Properties |
|-----------|-----------|
| Ready/valid interface | Transfer only on `valid && ready`; `valid` not retracted before acceptance; payload stable while `valid && !ready`; `valid` and `ready` low in reset |
| FSM | Every state reachable (cover); every state has an exit (bounded liveness); from any illegal encoding the machine reaches a legal state — mandatory for an FSM using `unique case` without `default`, where this assertion is the only recovery check |
| Arbiter | Grant is one-hot or zero; a continuously asserting requester is granted within N grants; rotation advances only on a consumed grant |
| FIFO | No write when full, no read when empty; `empty` is 1 and `full` is 0 out of reset; occupancy never exceeds depth |
| Arithmetic | Every `+`, `-`, `*` and accumulator stays within its result width, or wraps only where the spec says so |
| Reset | Every control flop has its specified value in the first cycle out of reset |
| Deadlock | No wait-for cycle: bounded liveness on every request/acknowledge and every credit return |

### QoR Metrics to Evaluate
- All spec features mapped to property or cover
- Every `rtl.unverified[]` entry mapped to a property, a cover, or a stated reason
- Cover points: key states are reachable

### Output Required
- Property plan (feature → property mapping)
- SVA property file (.sva)
- SVA assumption file

---

## Stage: environment_setup

### Domain Rules
1. Constrain all primary inputs to legal values only
2. Protocol assumptions: model upstream block behaviour
3. Reset assumption: force correct reset sequence at time 0
4. **Over-constraining → vacuous proof** (nothing can be proven wrong) — always run vacuity check
5. **Under-constraining → false CEX** (environment bug, not DUT) — check all CEX carefully
6. Vacuity check: disable each assume — property should NOT hold without it
7. Document every assumption with justification

### Common Assumption Templates
```systemverilog
// Reset sequence
assume property (@(posedge clk) $rose(rst_n) |-> ##[1:5] rst_n);

// AXI valid stability
assume property (@(posedge clk)
  (s_axi_awvalid && !s_axi_awready) |=> $stable(s_axi_awaddr));
```

### QoR Metrics to Evaluate
- Vacuity check: PASS for all properties
- No over-constraining: formal tool reports reasonable state space
- Environment signed off by verification lead

### Output Required
- Formal environment file (constraints/assumptions)
- Vacuity check report
- Environment review record

---

## Stage: fpv_run

### Result Classifications
| Result | Meaning | Action |
|--------|---------|--------|
| PROVEN | Holds for all reachable states | Log and continue |
| CEX | Counterexample found | Analyse in `cex_analysis`; hand an RTL bug to the RTL flow, or fix the assumption |
| VACUOUS | Antecedent never fires | Fix assumption or property at `environment_setup` — an environment/property defect (`functional`), not a tool error |
| INCONCLUSIVE | Bound too small or state space too large | Increase bound / abstract |
| UNREACHABLE | Cover never reachable | Verify or waive |

### Strategies for Inconclusive
1. Increase BMC bound (k-induction)
2. Apply abstractions (data abstraction, counter abstraction)
3. Decompose: prove sub-properties; compose to main property
4. If intractable, record the property as `UNVERIFIED` with the bound reached and the
   justification. A bounded proof is not PROVEN and an assumed-correct property is not a
   result — neither counts toward the PROVEN total, and a P0 property left `UNVERIFIED`
   blocks sign-off

### QoR Metrics to Evaluate
- Target: 100% PROVEN or UNREACHABLE (no unanalysed CEX)
- All INCONCLUSIVE: documented with justification and bound used

### Output Required
- FPV run report (per property: result, CEX trace if applicable)
- CEX waveform descriptions for failures

---

## Stage: cex_analysis

### Domain Rules
1. Every CEX: determine if it is a real DUT bug or an assumption/environment bug
2. Real DUT bug: do not edit the RTL from this flow. Write a `fix_request` entry to
   `design_state.fix_requests[]` (`failure_class=formal_cex`, CEX trace path, the property that
   failed) and stop; the RTL flow applies the fix under its own lint rules and FPV is re-run on
   the result. Counts as an RTL bug, not a formal bug
3. Assumption bug: correct the assumption at `environment_setup` (orchestrator loop-back,
   `functional`) → re-run vacuity check → re-run `fpv_run`
4. False CEX from under-constraining: document clearly before adding assumption
5. Never waive a CEX without root cause
6. A CEX must not be cleared by narrowing the environment. Before adding or tightening an
   assumption, confirm the excluded behaviour is illegal per the spec or the upstream block's
   contract; an assumption that removes legal stimulus hides the bug instead of fixing it.
   Likewise never weaken or delete the failing property to get a pass
7. State what located the bug: set `suspected_rtl.basis` to `traced` when the CEX trace shows
   the faulty signal and cycle, `hypothesis` when the location is inferred

### Output Required
- CEX analysis report (bug or false alarm, root cause, fix applied)

---

## Stage: lec_run

### LEC Flow
1. Read golden: RTL or pre-ECO netlist
2. Read revised: post-synthesis netlist or post-ECO netlist
3. Map points: match sequential/combinational key points
4. Verify all points: compare cone-of-influence
5. Report: EQUIVALENT / NON-EQUIVALENT / ABORTED / UNMATCHED, each counted separately

### Reading the verdict: three counts, three causes
An equivalence run passes only when **all three** of these are zero; report each separately:

| Count | What it means | Where it goes |
|---|---|---|
| **Non-equivalent** (`FAILED` points in Formality, `Non-equivalent` in Conformal, a SAT counterexample in Yosys) | The revised design computes something the golden does not — a real mismatch | The producer of the revised netlist (synthesis, or PD for a post-route compare), or the RTL when the golden is stale |
| **Aborted / inconclusive** (`INCONCLUSIVE`, `Abort`) | The tool gave up on those points; nothing is known about them | Re-run with more effort, partitioning or a hierarchical compare; never counted as equivalent |
| **Unmatched** compare points | The tool could not pair the points: a mapping or setup problem, not evidence about the logic | The LEC setup — synthesis guidance (SVF, `write_do_lec` / guide files), name-mapping rules, the black-box list. Re-synthesising does not fix it |

Unmatched points are root-caused before the compare is trusted: points that are unmatched
only because a setup input is missing leave their cones unchecked. An unmatched point that
remains after root cause is waived only by name, with the reason and the approver recorded.

Tool summary (measured detail in *Tool Notes: Formality and Conformal LEC* below):
- **Formality** (`fm_shell -f lec.tcl`, through `wrap-fm.sh`): `read_db` the libraries,
  `read_sverilog -r` / `read_verilog -r` + `set_top r:/WORK/<top>` for the reference,
  `read_verilog -i` + `set_top i:/WORK/<top>` for the implementation, an SVF from the
  synthesis run (`set_svf`) when there is one, then `match` and `verify`. The verdict is
  `Verification SUCCEEDED`; `FAILED` and `INCONCLUSIVE` are not equivalence
- **Conformal** (`lec -xl -nogui -dofile lec.do`, through `wrap-lec.sh`): `read library`,
  `read design -golden` and `read design -revised`, `set system mode lec`, `add compare point
  -all`, `compare`, `report verification`. Read the compare summary: any `Non-equivalent` or
  `Abort` point is not equivalence
- **Yosys** (`equiv_make` / `equiv_simple` / `equiv_induct`, or a miter + SAT) for the open
  flow

### Tool Notes: Formality and Conformal LEC (measured)

Measured with **Formality X-2025.06** (`fm_shell -f <lec.tcl>`) and **Conformal LEC 24.10-p100**
(`lec -nogui -xl -dofile <lec.do>`) on a Sky130 CPU macro (about 6k compare points, 10 SRAM
black boxes): RTL vs synthesis netlist and RTL vs post-route netlist for DC→ICC2 and
Genus→Innovus, 2 cores, 30-120 s wall and 0.3-0.6 GB peak RSS per compare. Every EQUIVALENT
below was accepted only after its negative controls failed.

**Formality.**
- Order matters: `set_svf <dc.svf>`, `read_db -container r -technology_library <macro.db>`,
  `read_sverilog -container r -libname WORK -define <defines> <files>`, `set_top r:/WORK/<top>`,
  **then** `read_db -container i -technology_library` for the cell and macro `.db`,
  `read_verilog -container i -libname WORK -netlist <netlist>`, `set_top i:/WORK/<top>`,
  `match`, `verify`. Reading the implementation `.db` before the reference `set_top` gave
  FM-236 and unlinked cells. `set_app_var hdlin_unresolved_modules error` makes a missing module
  fail instead of black-boxing silently. Refuse to read an SRAM behavioural stub: the macro
  `.db` must black-box it identically on both sides
- **A DC netlist needs DC's SVF.** Without it 143 reference registers stayed unmatched (DC's
  constant registers and merged flops), all of which the SVF explained (1177/1177 SVF
  operations accepted). The SVF is checked, not trusted: an RTL mutant that falsified an SVF
  merge claim gave 32 failing points and one that falsified a constant claim gave 1,112
- `report_*` with a shell `>` redirect errors; use `redirect -file <f> { report_... }`.
  `report_unmatched_points` has no `-unread`
- Post-route netlists carry antenna and port-protection `diode_2` cells, which Formality treats
  as functionless black boxes: 115-760 implementation-only unmatched points that do not fail
  `verify`. Run a diode-stripped copy alongside and require 0 unmatched there

**Conformal.**
- Genus's `write_do_lec` do-file did not run as written: it calls `analyze_extended_mapping`,
  which needs the Conformal_Ultra licence (**`lec -xl`**; plain `lec` aborts), it reads
  `LEC_VERSION` from the environment, and it hard-codes the log path and `-threads 1,4`. Derive a
  copy with asserted substitutions rather than editing Genus's output
- The do-file's first line must stay `tclmode`; a comment above it aborts the run. `exit -f` is
  invalid in tclmode: switch with `vpxmode` first. Use bash, not csh, for the driver (a csh glob
  with no match aborted a step)
- Confirm the Genus-guided result with a **direct** compare that drops
  `read_implementation_information`/`set_verification_information` (Genus's constant, merge and
  unreachable claims) and a **flat** compare; all three agreed (5,597 equivalent points)
- Conformal models `diode_2` as a black box with only an input: diodes show up as unreachable
  revised black boxes. Strip them in a copy for a 0-unmatched count; derive the expected diode
  count from the netlist rather than hard-coding it (it changed every layout)

**Negative controls on flat netlists.**
- Each compare was repeated on mutants: one flop's D inverted, and two inputs of one gate
  swapped in a known cone (a forwarding mux, an ALU bit), each required to give at least one
  failing point against every golden. Both tools caught every mutant
- **Anchor mutants on structure, not on literal names.** A flat MCMM netlist had none of the
  hierarchical names the earlier mutator used, a re-route renamed nets (`FE_OFN18145_n_265` →
  `n_265`), and the optimiser resized the anchored cell (`a211o_1` → `a211o_2`). The mutator
  must find its anchor by pattern (cell family, `[12]` drive suffix, net role), fail loudly when
  it finds none, and be checked by byte-comparing its output against a previous mutant

### Domain Rules
1. Combinational equivalence does not read an SDC. Constants and modes come from the compare
   setup (`set_constant`, test-mode pin constraints, the black-box list), set identically on
   both sides; clocks and timing exceptions play no part
2. Scan mode: flatten scan chains or use scan-unaware mode
3. Black boxes: handle consistently in both netlists
4. Unmatched points: must be root-caused — not waived without RTL team approval
5. Post-ECO: run LEC after every ECO, not just at sign-off
6. **Negative control before trusting EQUIVALENT.** Run the same script once on a deliberately
   mutated revised netlist (invert one gate output, swap two inputs of an AND/OR, or tie one
   flop's D) and require the tool to report it non-equivalent. A setup that cannot catch the
   mutant — black-boxed modules, a wrong `set_top`, constant-propagated cones, an SVF that
   explains the mutation away — proves nothing on the real netlist. Record the mutant and the
   verdict next to the real result
7. Unmatched or unread design objects (black boxes, unlinked cells, unread `.db`) are listed
   by name; an EQUIVALENT verdict over a black-boxed module covers nothing inside it

### Common LEC Failures
| Failure | Fix |
|---------|-----|
| Optimizer removed logic | Verify with report_removal; add set_dont_touch if needed |
| Unmatched points after synthesis | Read the synthesis guidance (SVF, Genus `write_do_lec` / guide files) and matching name rules; do not re-synthesise |
| Mode or constant mismatch | Apply the same `set_constant` / test-mode pin constraints to golden and revised |
| Scan chain reordering | Use scan-unaware LEC mode |
| Black box mismatch | Align black box list in both netlists |

### QoR Metrics to Evaluate
- 0 NON-EQUIVALENT points
- 0 ABORTED points
- 0 UNMATCHED points (after root cause; any remaining waiver named with its reason)
- Negative control recorded (rule 6)

### Output Required
- LEC run report
- Unmatched point analysis (if any)
- EQUIVALENT sign-off record

---

## Stage: formal_signoff

### Sign-off Checklist
- [ ] All P0 properties: PROVEN
- [ ] No unanalysed CEX
- [ ] No vacuous proofs
- [ ] LEC: 0 non-equivalent, 0 aborted, 0 unmatched (waivers named), negative control failed as expected
- [ ] All INCONCLUSIVE: documented with justification and recorded as `UNVERIFIED`, not PROVEN
- [ ] Every `rtl.unverified[]` entry: proven, covered, or dispositioned with a reason
- [ ] Additional coverage closed vs simulation baseline

### Output Required
- Formal sign-off report
- Final property status table
- LEC clean record

---

## Constraint Validation

See `plugins/meta/skills/pipeline-orchestration/SKILL.md` §Constraints Schema for the authoritative schema and stage-entry validation rule.

**No required keys** for formal verification — all constraints in this domain are optional.

There are no numeric coverage thresholds unique to formal; this domain shares coverage targets
with the functional-verification domain (`coverage.*`) and timing targets with the STA domain
(`timing.wns_ns_target`). When evaluating LEC equivalence or FPV property results, tag
`constraint_ref` in history entries with the relevant dot-path key if a constraint value was
consulted (e.g. `"coverage.functional_pct"` when reporting coverage contribution).

---

## Memory

### Write on stage completion
After each stage completes (regardless of whether an orchestrator session is active),
write or overwrite one JSON record in `<MEM>/formal/experiences.jsonl` keyed by
`run_id`. This ensures data is persisted even if the flow is interrupted or called
without full orchestrator context.

Use `run_id` = `formal_<YYYYMMDD>_<HHMMSS>` (set once at flow start; reuse on each
stage update). Every JSON record written must include a top-level `"run_id"` field
whose value matches this key — stage writes must upsert/overwrite by matching this
persisted `run_id`. Set `signoff_achieved: false` until the final sign-off stage
completes.
### Run state (write before first stage, update after each stage)
Write `<MEM>/formal/run_state.md` as the **first action** before launching any tool:
```markdown
run_id:       formal_<YYYYMMDD>_<HHMMSS>
design_name:  <design>
tool:         <primary tool>
start_time:   <ISO-8601>
last_stage:   null
current_stage: <first stage name>
```
Update `current_stage` when a stage starts, and set `last_stage` to the completed stage
name only after successful completion (then clear `current_stage`). This file lets
wakeup-loop prompts and resumed sessions identify the correct run and distinguish
completed vs in-flight work. Create the file and parent directories if they do not exist.

### Optional: claude-mem index
If `mcp__plugin_ecc_memory__add_observations` is available in this session, emit each
applied fix as an observation to entity `chip-design-formal-fixes` after writing to
`experiences.jsonl`. Skip silently if the tool is absent — JSONL is the canonical record.
