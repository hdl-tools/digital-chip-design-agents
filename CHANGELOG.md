# Changelog

## [Unreleased]

## [1.13.0] — 2026-12-26

Two new adjacent domain plugins from `FUTURE_WORK.md` Item 12 — **Silicon Validation / Debug**
(`chip-design-silicon-val`, 18th plugin, #183) and **AMS Integration** (`chip-design-ams`, 19th
plugin, #184). Highlights:

- **New 18th plugin: Silicon Validation / Debug (`chip-design-silicon-val`, #183).**
  - Added `plugins/silicon-val/` (`plugin.json`, 5-stage `silicon-validation` `SKILL.md`:
    `bringup_prep → ate_pattern_bringup → silicon_characterization → failure_triage →
    silicon_signoff`, and `silicon-val-orchestrator.md` synced via
    `tools/agent_shared_sections.md`).
  - Covers lab/ATE bring-up plans, STIL/WGL pattern correlation, PVT shmoo characterization,
    scan-dump failure triage, and production silicon sign-off with honest offline/no-ATE fallback
    (`not checked` reporting; `silicon_val.signoff=true` withheld without measured pass or
    explicit user waiver).
  - Registered `silicon-val` across `memory/silicon-val/`, `memory-keeper` (`distill.py`,
    `memory_root.py`, `SKILL.md`), `tools/qor_trends.py`, `.claude-plugin/marketplace.json`,
    all IDE installers (`install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`),
    `.github/workflows/validate.yml`, `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`,
    and `FUTURE_WORK.md`.
- **New 19th plugin: AMS Integration (`chip-design-ams`, #184).**
  - Added `plugins/ams/` (`plugin.json`, 5-stage `ams-integration` `SKILL.md`:
    `analog_ip_qualification → behavioral_modeling → mixed_signal_cosim →
    peripheral_fw_handoff → ams_signoff`, and `ams-orchestrator.md` synced via
    `tools/agent_shared_sections.md`).
  - Covers analog IP qualification (PLLs, ADCs, LDOs, SerDes), Verilog-A / SystemVerilog-RNM
    behavioral modeling, mixed-signal co-simulation, analog peripheral firmware handoff, and
    AMS sign-off with honest SPICE/AMS-simulator fallback (`not checked` reporting;
    `ams.signoff=true` withheld without measured pass or explicit user waiver).
  - Registered `ams` across `memory/ams/`, `memory-keeper` (`distill.py`, `memory_root.py`,
    `SKILL.md`), `tools/qor_trends.py`, `.claude-plugin/marketplace.json`, all IDE installers
    (`install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`), `.github/workflows/validate.yml`
    (19 plugins/agents/applyto), `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `README.md`, and
    `FUTURE_WORK.md`.

## [1.12.0] — 2026-12-26

Multi-servicer cross-domain fix dispatch (`route_to`, #180) and the 17th plugin — **Power
Intent / UPF** (`chip-design-power-intent`, #181). Highlights:

- **Multi-servicer fix dispatch (`route_to`, #180).**
  - Constrained `$defs.fixRequest.route_to` in `docs/design_state.schema.json` to an explicit
    enum (`rtl-design | synthesis | pd | power-intent`; absent defaults to `rtl-design`),
    extended `failure_class` with `timing | power_area | drc_lvs`, and added optional
    `servicer_response` (required non-null when `status == "fixed"` for non-RTL servicers;
    backward-compatible with `format_version: "1.5"`).
  - Updated `plugins/meta/agents/pipeline-orchestrator.md` (`dispatch_to_producer`,
    `await_completion`, `re_verify`, `check_iteration_cap`) and
    `plugins/meta/skills/pipeline-orchestration/SKILL.md` to route fixes by `route_to`,
    validate `rtl_response` / `servicer_response`, and re-verify `sta-orchestrator`.
  - Wired live `sta → pd` (ECO batches ≤ 2% cells) and `sta → synthesis` (SDC/synthesis-level
    timing/power fixes) loops across `sta-orchestrator`, `physical-design-orchestrator`, and
    `synthesis-orchestrator`, with positive/negative fixtures and contract tests.
- **New 17th plugin: Power Intent / UPF (`chip-design-power-intent`, #181).**
  - Added `plugins/power-intent/` (`plugin.json`, 5-stage IEEE 1801 UPF `SKILL.md`:
    `power_architecture → upf_authoring → static_lp_checks → power_aware_sim →
    power_intent_signoff`, and `power-intent-orchestrator.md` synced via
    `tools/agent_shared_sections.md`).
  - Integrated `route_to: "power-intent"` into `docs/design_state.schema.json` and
    `pipeline-orchestrator.md` with fix-request-servicing mode closing via `servicer_response`.
  - Registered `power-intent` across `memory/power-intent/`, `memory-keeper` (`distill.py`,
    `memory_root.py`, `SKILL.md`), `tools/qor_trends.py`, `.claude-plugin/marketplace.json`,
    all IDE installers (`install.sh`, `install.ps1`, `bin/install.mjs`, `ides/`),
    `.github/workflows/validate.yml` (17 plugins/agents/applyto), `docs/PIPELINE.md`,
    `docs/MASTER_INDEX.md`, `README.md`, and `FUTURE_WORK.md`.

## [1.11.0] — 2026-12-26

Feasibility-first PPA objective scoring, outcome-weighted memory and QoR trending, opt-in
Sky130 reference benchmark (#178), and unified plugin versioning (#175). Highlights:

- **Feasibility-first PPA objective & deterministic scoring (#178).**
  - Optional `constraints.objective` (`mode: satisfice | pareto | weighted`, `profile`,
    `weights`, `min_fidelity`) and `fidelityLevel` (`analytical_est < mcpat_est <
    floorplan_proxy < cts_proxy < signoff`) added to `docs/design_state.schema.json`
    (backward-compatible with `format_version: "1.5"`; absent `objective` defaults to
    `satisfice`).
  - New stdlib-only `tools/ppa_score.py` (packaged in `install.sh`, `package.json`, and
    `docs/INSTALL.md`) enforcing hard feasibility gates (verification, setup/hold timing,
    DRC/LVS/LEC, hard area/power ceilings) before Pareto dominance, budget-anchored margin
    utility, EDAP, ORFS stage JSON ingestion, and the 12-row `--compare-prev` / `--curr`
    retry verdict table.
  - `wrap-openroad.sh` and `wrap-opensta.sh` extract `power_mw` (internal/switching/leakage),
    `hold_wns_ns`, and `stdcell_area_um2`.
  - Shared Stage Gating rules (`tools/agent_shared_sections.md`, synced across all 15 domain
    orchestrators) and PPA-bearing domain plugins (`architecture`, `synthesis`, `pd`, `sta`,
    `hls`, `rtl-design`, `fpga`, `memory-ip`) adopt objective-aware retry gating and the
    two-fidelity (`cts_proxy` screen → `signoff` confirm) workflow.
- **Outcome-weighted memory & QoR trending (#178).**
  - `memory-keeper/distill.py` summarizes PPA outcome stats and proxy-vs-signoff calibration
    errors.
  - `tools/experience_search.py` and `mcp-memory` apply outcome-weighted ranking.
  - `tools/qor_trends.py` tracks `ppa_score` / `edap` and distinguishes valid multi-metric
    trade-offs from dominated regressions.
- **Opt-in Sky130 reference benchmark (#178).**
  - `benchmarks/mac16/` ships a verified 5-candidate `sky130hd` MAC suite
    (`baseline_sky130hd.json`, RTL/TB, `run_bench.py`, `README.md`) with a fast Docker-free
    regression test in `tests/test_ppa_score.py`.
- **Plugin versions follow the release (#175).**
  - All 16 `plugin.json` files now stay in sync with `package.json` and `marketplace.json`
    via `tools/set_version.py` (`--check` enforced in CI and `release.yml`).
- **CI maintenance (#177).**
  - Bumped `softprops/action-gh-release` in `.github/workflows/release.yml`.

### Plugin versions follow the release, so marketplace installs see updates

- All 16 `plugin.json` files moved to match the repository release version. Previously they
  still read 1.2.2 to 1.5.0 on master after the 1.10.0 release, because `release.yml` stamped
  the tag only into the npm package and the release archive. Claude Code compares these
  versions to offer an update, so marketplace installs would not have been offered 1.10.0.
- New `tools/set_version.py`: `X.Y.Z` sets `package.json`, `marketplace.json` and every
  `plugin.json` (only the version value changes); `--check` fails if any differs from
  `package.json`. CI runs `--check`; the release workflow refuses a tag that does not match
  `package.json`.
- Plugins now share one version. `CONTRIBUTING.md` documents the release step.

## [1.10.0] — 2026-12-17

Closed-loop architecture refinement, commercial sign-off flows, and the fixes from an
independent review of the suite (#154–#162). Highlights:

- **Architecture refinement, end to end.** Synthesis, PD or STA can send architecture back to
  refine its candidate (#35). The pipeline orchestrator dispatches the refinement, marks the
  sign-offs it obsoletes as stale (#135), and after your approval replays the stale domains
  one at a time, resumable across interruptions, checking that the original constraint closed
  (#150). The replay chain's counter, resume and divergence paths were fixed in #154.
- **Commercial RTL→GDS.** PD gains `extraction` and `ir_em` stages, plus PD and sign-off
  wrappers, a fair three-flow comparison and measured Tool Notes from Sky130 runs. SpyGlass
  and Tessent runs must prove they ran. Verification can port an existing testbench to
  VCS or Xcelium.
- **A 12th failure class, `tool_missing`.** A tool that is not installed, not on PATH, not
  licensed or too old now always escalates; it is never retried or looped back (#152).
- **Sign-off correctness.**
  - Timing sign-off checks TNS and hold and runs electrical checks (#158).
  - Equivalence checking counts every verdict, including a post-route LEC (#157).
  - DFT inserts BIST and JTAG before scan and ATPG (#159).
  - Verification triages regression failures and closes its coverage routes; formal routes
    counterexamples to RTL or to its environment (#160).
- **State and references.** Each orchestrator writes only its own part of
  `design_state.json` (#155). Agents and skills name each other by plugin name (#156).
- **Install and runtime.**
  - The memory root resolves in any consumer project, for every IDE (#136).
  - Wrappers, MCP servers and the analysis tools work outside a checkout (#161).
  - Installer, memory-tool and docs fixes (#162).
- **Docs.** README diagrams, and a docs pass after #154–#162.

### Docs: diagrams and a documentation pass after #154–#162

- `README.md` gains an "At a Glance" panel and Mermaid diagrams: the end-to-end pipeline, the
  loop every orchestrator runs, failure-class routing, the verification↔RTL `fix_request`
  loop, architecture refinement and replay, and the memory system. Plugin descriptions now
  name DFT's BIST/JTAG-before-scan order, PD's extraction and IR/EM stages, regression triage
  and the refinement replay.
- `docs/PIPELINE.md`: the Physical Design example had lost `extraction` and `ir_em` and
  restated loop-back caps; it now shows the current sequence, a stage-sequence table for all
  15 domain orchestrators, a Mermaid pipeline map and a "Cross-Domain Loops" section. A new
  test, `test_pipeline_doc_stage_table_matches_agents`, holds the table to the agent files.
- `docs/MASTER_INDEX.md`: DFT listed in its new order; the agent-configuration block no
  longer names a retired model or fixed token settings (each agent's frontmatter sets them);
  15 flow documents, not 14; links the cross-domain loops.
- `docs/PD_Flow_Architecture.md`: 10 stages, not 8; the model is the agent's `sonnet`.

### issue #160: verification and formal routes, other domains' sign-off, turn budgets

#### Fixed

- **Verification: a failing regression test is triaged, not re-seeded.** `regression_signoff`
  failures no longer loop to `constrained_random`. Each failing test is reproduced with its
  recorded seed and classified: DUT bug → `fix_request` and escalate; testbench bug →
  `uvm_tb_build` (max 3×) and re-run with the same seed; not reproducible → one re-run, then
  escalate `input_setup`. New Behaviour Rule 15 and skill `regression_signoff` rule 6; the
  regression report gains a failure triage log.
- **Verification sign-off matches the skill's coverage targets.** Sign-off Criteria now require
  functional, line, branch, toggle, FSM state, FSM transition and assertion coverage, each
  against `design_state.constraints.coverage.*`. Every metric has a `coverage_analysis`
  loop-back (FSM, branch and assertion holes → `directed_tests`; toggle → `constrained_random`).
  A metric the simulator cannot collect (Verilator has no FSM or branch metric) is closed with
  coverpoints or SVA covers, or reported NOT RUN.
- **Formal: an assumption-caused counterexample has a route.** `fpv_run` hands every CEX to
  `cex_analysis`; an RTL bug writes the `fix_request`, a wrong or missing assumption loops to
  `environment_setup` (max 3×, then `spec_gap`).
- **Formal: a vacuous proof is `functional`, not `tool_error`.** It is an over-constrained
  environment or a never-firing antecedent; re-running reproduces it.
- **Synthesis sign-off** adds TNS, area, power, black-box and combinational-loop criteria from
  the skill checklist, with loop-backs for TNS and power and an escalation for a
  combinational loop (it is in the RTL).
- **FPGA `proto_signoff`** requires timing met at the recorded prototype clock on the bitstream
  the tests ran on. WNS between the target and −0.5 ns now has a route: lower the prototype
  clock first, then pipeline in `rtl_adaptation`.
- **Questa CDC runs under `qverify`**, not `vsim` (the simulator). The infrastructure tool table
  gains a `qverify` row (`lint_cdc`/`siemens`) and module-mapping row; 47 proprietary tools.
- **Turn budgets**: STA `maxTurns` 60 → 120, formal 50 → 80, to fit the loops they describe.
### issue #159: DFT inserts BIST and JTAG before scan, and signs off what its skill lists

#### Fixed

- **Stage order.** `dft_architecture → bist_insertion → jtag_setup → scan_insertion → atpg →
  dft_signoff`. ATPG used to run before the MBIST controllers, TAP and boundary-scan cells were
  inserted, so its coverage was not for the final netlist. A new rule re-runs `scan_insertion`
  and `atpg` after any later netlist change (a BIST or JTAG fix, a test point). The skill's
  stage sections and `docs/DFT_Flow.md` follow the new order.
- **Sign-off matches the skill.** The agent's criteria add transition coverage, good-machine
  simulation of the full pattern set with its negative control, patterns generated on the final
  netlist, MBIST coverage and LEC against the pre-DFT netlist; coverage targets come from
  `constraints.dft.*` instead of a hard-coded 99.0. New loop-backs cover a transition-coverage
  shortfall, a good-machine mismatch and a failed LEC.
- **CSRs stay on scan chains.** "Memory-mapped registers" are no longer excluded from scan; only
  MBIST controllers and TAP/boundary-scan cells are, by decision.
- **One compression rule.** Compression is decided at `dft_architecture` from the ATE budget
  (above 100K flip-flops when none is given), replacing the contradictory 1M / 100K thresholds.
### issue #157: equivalence checking counts every verdict

#### Fixed

- **Sign-off counts non-equivalent and aborted points.** The synthesis and formal
  orchestrators gated on `lec_unmatched_points: 0` alone, so a netlist with failing or aborted
  compare points could sign off. Both now require `lec_non_equivalent_points: 0`,
  `lec_aborted_points: 0` and `lec_unmatched_points: 0` (a remaining unmatched waiver is named
  with its reason). The formal skill explains the three counts and where each goes.
- **Unmatched is a setup problem.** Synthesis no longer re-compiles for unmatched points: it
  re-reads the compare with its SVF / guide files and otherwise escalates `input_setup`.
  Non-equivalent points re-compile once and then escalate; aborted points re-run the compare
  with more effort (`tool_error`). Formal routes the same three ways.
- **Post-route LEC in PD sign-off.** The final logical netlist is compared against the netlist
  PD received; CTS, scan reordering, ECOs and power optimisation all change it. Clock-gating
  insertion and operand isolation after routing now require an equivalence check (they belong
  in synthesis).
- **No SDC in LEC.** The formal skill's "use the same SDC" rule and "SDC mismatch" fix row are
  gone; combinational equivalence reads no SDC.
- Experience records and `distill.py` / `qor_trends.py` track `lec_non_equivalent` and
  `lec_aborted` next to `lec_unmatched`.
### issue #158: timing sign-off rules

#### Fixed

- **Multicycle hold companion.** The synthesis and STA skills prescribed `-hold 1` for every
  `-setup N`; they now require `-hold N-1` on the same from/to points (`-start`/`-end` named on
  both when the clocks differ in period). `-hold 1` is right only for N = 2.
- **Hold targets.** New constraint keys `timing.hold_wns_ns_target` and
  `timing.hold_tns_ns_target` (default 0) in the documented defaults and the architecture
  template. STA and PD judge hold against them, not the setup `wns_ns_target`, and PD no
  longer reads the undefined `hold_ps_target` (multiplied by 1000) and gains a hold-TNS
  criterion. TNS criteria are now "≥ target" (TNS is a sum of negative slacks).
- **Electrical and other checks gate sign-off** in STA and PD: max transition / capacitance /
  fanout, crosstalk (SI delta delay; noise violations), min pulse width, clock-gating,
  recovery/removal, and test-mode timing. A check the engine cannot run (OpenSTA has no SI) is
  recorded `not checked`, never clean.
- **False-path guidance.** No more false-pathing async reset release (timed by
  recovery/removal) or CDC data: unrelated clocks go in `set_clock_groups -asynchronous`,
  multi-bit crossings get `set_max_delay -datapath_only` or a bus-skew constraint.
- **STA ECO loop.** STA hands its ECO list to PD, which implements it and re-extracts; STA
  re-times on the post-ECO netlist and SPEF. A fix needing more logic depth (retime, pipeline
  stage) is escalated upstream instead of listed as an ECO.
- **Exception revocation** loops back to `constraint_validation`, not `path_analysis`.
- **PD thresholds** scale with the clock period (pre-CTS WNS ≥ −10 %, post-CTS flag at −5 %)
  instead of fixed −0.5 / −0.3 / −0.2 ns, and PD gains loop-backs for a CTS failure (hold < 0
  before routing, skew/insertion above limit) and for placement congestion.

#### Docs

- `docs/STA_Flow.md` and `docs/Logic_Synthesis_Flow.md` carry the same corrections.
### issue #155: orchestrators keep to their own part of `design_state.json`

Several orchestrators could overwrite or erase state another one owned. Approval scoping
(#155 item 3) is tracked separately in #165.

#### Fixed

- **Gates no longer clobber `pending_approval`.** A checkpoint or constraint gate writes its
  entry only when `pending_approval` is null or already holds that gate's own entry (same
  `type`, `agent`, `stage`), and on re-invocation clears it only while it still holds that
  entry. An escalation, a refinement replay or another agent's gate is left in place (shared
  Stage Gating rule, item 5). Every domain agent's session-start read now extracts
  `pending_approval`, `refinement_replay` and its own domain key.
- **Formal can finish a replay.** `verification_status` is shared, so whichever of the
  verification and formal orchestrators signs off last clears its `stale_reason`, once every
  sign-off flag under it is `true` (shared Stale Sign-off rule).
- **Architecture writes no longer reset a refinement request.** The merge template dropped
  `refinement_needed`, `refinement_request` and `refinement_history`; only the closing path of
  Behaviour Rule 10 changes them. Template `null`s fill absent `constraints` keys only, so a
  value the user supplied after a constraint gap survives.
- **PD checkpoint name.** The PD gate looked up `"pd_signoff"` while its stage, the docs and
  examples use `"signoff"`; an approval could never release it.
- **`constraint_ref` is always a constraint key.** The pipeline history template, RTL and
  memory-IP closing rules and the verification and formal escalations put a `fix_request` id
  there; they now set it to `null` and name the id in `reason`.
- **Divergence check writes once.** Pipeline step 2a hands the divergence to the escalation
  branch, which writes `pending_approval` (with `type: "escalation"`) and the single history
  entry, instead of writing an untyped entry and a duplicate history line itself.
- **Memory-IP fix requests.** The auto-claim of entries `created_by` DFT/STA/PD/SoC was
  unreachable (none of them files one, and the pipeline routes fix requests to RTL only).
  Memory IP now services a fix request only when its id is passed in the prompt.
- **Locked, unique-temp writes everywhere.** The pipeline and 13 domain orchestrators wrote
  through a fixed `design_state.tmp` with no lock. All now hold an exclusive lock across the
  read-modify-write and rename a unique `design_state.<pid>.<uuid>.tmp`, as `memory/README.md`
  requires, and per-stage history appends and gates use the same path.

#### Tests

- New contract tests: one stage name per checkpoint gate, conditional set and clear, the read
  list, the shared `stale_reason` rule, the locked write protocol, `constraint_ref` never a
  fix id, the single divergence write, and memory-IP's dispatched-only claim.
### issue #154: the replay chain's refinement counter, resume and divergence paths

#### Fixed

- **A released or abandoned claim no longer uses up the cap.** `arch_refinement_iteration_count`
  now counts refinements *serviced* in the current episode: it rises at `claim_refinement` and
  falls back when the claim ends unserviced (an `arch_signoff` checkpoint, an abandoned or stale
  claim). Before, with the default cap of 1, the documented "approve arch_signoff and re-invoke"
  and "set the request back to open to retry" paths escalated `resource_limit` instead.
- **The counter resets when the episode closes**: a converged chain, or a serviced refinement the
  user replayed by hand (detected at the cap check). It stays up after `diverged` and
  `superseded`, and the escalation now tells the user they may reset it to start a new problem.
- **An interrupted chain resumes at `check_convergence`** when it stopped between the
  requester's sign-off and the convergence check (null `current_domain`, or `constraint_closed`
  still null), instead of being marked `halted` with a null `current_domain`.
- **A requester that misses the chain's constraint is recorded `diverged`** even when it filed no
  new request: `check_replay_domain` now routes it to `check_convergence` (new step 2) instead of
  the generic halt, which re-ran it and failed the same way on every resume.

#### Added

- Examples `design_state.arch_refinement_checkpoint_released.json` and
  `design_state.arch_refinement_replay_convergence_pending.json`, and contract tests for each
  path.
### issue #161: wrappers, MCP servers and analysis tools work outside a checkout

Agents named wrappers by a repo-relative path, and the installers copied only `agents/`,
`skills/` and `.claude-plugin/`, so an installed agent had no wrappers or MCP servers, the
`chip-design-memory` server failed to start, and `qor_trends.py` was nowhere to be found.

#### Fixed

- **Runtime tree.** `memory_root.py --init`, which every installer runs, now also installs
  `<data>/chip-design-agents/digital/runtime/` in the repository's layout: the wrappers and MCP
  server scripts, the `mcp-*.json` configs (with `/absolute/path/to` filled in to point at the
  tree), `memory_root.py`, `distill.py`, `tools/experience_search.py` and `tools/qor_trends.py`.
  Each entry is replaced whole, so a file removed upstream does not linger.
- **Plugin cache** gets the infrastructure plugin's `tools/` and `mcp/` (all three installers),
  without `__pycache__`; the npm package ships `tools/experience_search.py` and
  `tools/qor_trends.py`.
- **Wrapper lookup** (new shared block "Wrapper and MCP Location", synced to the 13 agents that
  use wrappers): checkout → plugin cache → runtime tree. A missing wrapper directory is reported
  and falls back to direct execution; it is never `tool_missing`.
- **`mcp-memory.py`** finds `experience_search.py` in the runtime tree when it runs from the
  plugin cache, and exits with the paths it tried instead of a `FileNotFoundError`.
- **MCP registration names the right file.** Agents, the infrastructure skill, every
  `mcp-*.json` comment and `docs/Infrastructure_Setup_Flow.md` now say `.mcp.json` or
  `claude mcp add`; Claude Code does not read MCP servers from `.claude/settings.json`.
- **Execute bits.** Nine wrappers and the three MCP server scripts were committed without the
  execute bit, and `mcp-adapter.py` runs a wrapper directly, so their MCP servers failed with
  "permission denied" from a fresh clone. Fixed in git, and the installers and runtime install
  set the bit regardless of the source.

#### Added

- **Installer end-to-end tests** (`tests/test_installers.py`): `install.sh --ide all` and
  `node bin/install.mjs --ide all` against a temporary HOME, asserting every agent, skill,
  wrapper, MCP server and config landed (executable, no bytecode), the runtime configs point at
  files that exist, and `mcp-memory.py` answers `tools/list` from the plugin cache. Run in CI's
  existing pytest job.
- **docs/INSTALL.md** "Wrappers, MCP servers and analysis tools": the runtime tree, the one
  command to install it after a marketplace install, and registering a server with
  `claude mcp add-json`.

### issue #162: installer, memory-tool and docs fixes

#### Fixed

- **Copilot lost the infrastructure skill.** All three installers named each
  `.github/instructions/` file after the plugin, so the infrastructure plugin's two skills both
  wrote `infrastructure.instructions.md` and only memory-keeper survived. A plugin with more
  than one skill now gets one file per skill (`memory-keeper.instructions.md`); every other file
  keeps its name.
- **`meta` memory can be distilled.** `distill.py` (and through it `experience_search` and the
  `chip-design-memory` MCP server) now accepts `meta`, which the pipeline-orchestrator writes
  and the resolver's reminder counts; `distill.py meta --mark-distilled` clears the reminder.
- **`distill.py` exit codes.** A usage error (such as an unknown domain) now exits 3, not
  argparse's 2, which already meant "skipped, too few records".
- **`distill.py` tolerates record drift.** Non-string `issues_encountered` items, a string
  `fixes_applied`, list `notes`, non-object `key_metrics` and boolean metrics no longer crash it.
- **MCP timeouts stop the tool.** `mcp-adapter.py` starts each wrapper in its own process
  group and, on timeout, terminates the whole group, so the EDA tool the wrapper launched no
  longer keeps running (and holding a licence). The call also no longer blocks until that tool
  exits on its own.
- **`memory_root.py --init` reports what it seeded** on a fresh root instead of
  `(none — all present)`.
- **Codex global target.** Codex reads `$CODEX_HOME/AGENTS.md` (default `~/.codex/AGENTS.md`),
  not `~/.codex/instructions.md`. The installers write there, and into the project `AGENTS.md`,
  only between `digital-chip-design-agents` BEGIN/END markers, keeping the rest of the file.
  Delete a `~/.codex/instructions.md` an earlier release wrote; Codex never read it.

#### Docs

- `docs/INSTALL.md` Option C now installs `chip-design-infrastructure` (required: it carries
  the memory resolver) and `chip-design-meta` first (from #161).
- `README.md` gives the central memory root instead of the repository's `memory/`.
- `FUTURE_WORK.md` item 10 counts 12 `failure_class` values.

#### Tests

- `tests/test_installers.py` runs `install.sh`, `bin/install.mjs` and the Python embedded in
  `install.ps1` against a temporary HOME for the Copilot and Codex targets.
- New `distill.py`, `memory_root.py --init` and process-group timeout tests.
### issue #156: agents and skills reference each other by plugin name

#### Fixed

- All 16 orchestrators preloaded their skill as `digital-chip-design-agents:<skill>` and all 16
  skills told the model to spawn `digital-chip-design-agents:<agent>`. That is the marketplace
  name; Claude Code namespaces plugin components by the plugin's `plugin.json` name
  (`<plugin>:<name>`), and skips a `skills:` entry that does not resolve with only a debug-log
  warning. The 32 references now use the plugin name (e.g. `chip-design-rtl:rtl-design`,
  `chip-design-rtl:rtl-design-orchestrator`), as the pipeline-orchestrator already did.
- `CONTRIBUTING.md`'s new-orchestrator template uses the plugin name and explains the rule.

#### Added

- `test_namespaced_references_resolve`: every `<namespace>:<name>` reference in agents, skills
  and docs must use a plugin name and name a component that plugin ships.
- `test_agent_preloads_its_own_plugins_skill`: each orchestrator preloads a skill of its own
  plugin.

### issue #152: a dedicated `tool_missing` failure class for a tool that is not there

A tool that was not installed, not loaded, too old or unlicensed had no class of its own, so
orchestrators borrowed `tool_error` (whose `regenerate` retries a stage that cannot start),
`input_setup` (which means the tool ran on the wrong files) or `resource_limit` (which means a
cap was hit). A `history[]` reader could not tell "repoint your filelist" from "install STA".

#### Added

- **`tool_missing` → `escalate`** in the shared Failure Classification table (synced to every
  orchestrator), the pipeline-orchestration skill's authoritative map and decision table, every
  agent's `failure_class` enum, and `docs/design_state.schema.json` (enum plus the
  `failure_class → retry_strategy` rule, so any other pairing is rejected).
- **Definition** against its neighbours (`tool_error`: ran and failed; `input_setup`: ran on the
  wrong inputs; `resource_limit`: a cap or budget was spent), with the required `reason`
  content: the tool, where it was looked for, the version or license required, and the fix. As
  with `input_setup`, no Loop-Back Rules row overrides it and every gate the tool would have run
  is NOT RUN.
- **Examples**: `design_state.tool_missing.json` (a replay chain halted by the preflight before
  any domain re-ran) and the negative `invalid/design_state.tool_missing_retry.json`.

#### Changed

- The pipeline-orchestrator escalates a child's `tool_missing` immediately in
  `check_iteration_cap`, like `input_setup`, and `preflight_tools` (#150) reports a domain with no
  usable tool as `tool_missing` instead of `input_setup`.
- Infrastructure Loop-Back Rules: python3 missing or not loaded, a critical tool MISSING or
  MISSING_LOAD_MODULE, and no Python meeting the cocotb floor now escalate as `tool_missing`
  (was `resource_limit`). An unlisted module system (availability unknown) and a failing
  simulator smoke test stay `resource_limit`.
- Verification: a failed license checkout escalates as `tool_missing` (was `resource_limit`).
- `docs/MASTER_INDEX.md`: `tool_error` no longer lists "license issue".

`format_version` stays `"1.5"`: a reader that does not know the value falls through to "prefer
`escalate`", which is its mapped action.

### issue #150 (#135 Phase 2): an approved architecture refinement replays itself, and the pipeline checks that it closed the constraint

Phase 1 stopped at a `refinement_replay` approval and left the user to re-run every
invalidated domain by hand, and nothing checked whether the refinement fixed the constraint it
was raised for or capped how often the architecture could be refined.

#### Added

- **Replay chain in the pipeline-orchestrator**: `start_replay → preflight_tools →
  dispatch_replay_domain → check_replay_domain → check_convergence → replay_close`.
  - **Gated start**: a replay runs only once the user approves it, with an
    `approved_checkpoints[]` entry `{ "stage": "refinement_replay", "refinement_id": "<id>" }`
    or by asking the pipeline-orchestrator to "approve refinement replay". An approval names the
    refinement it approves, so an old approval never starts a new chain. Replaying by hand and
    clearing `pending_approval` still works.
  - **Tool preflight**: the infrastructure orchestrator's `tool_discovery`, report-only, for
    every replay domain before any of them runs; a domain without a usable tool halts the chain
    up front instead of after RTL, verification and synthesis were redone.
  - **One domain at a time** in `replay_domains` order, each to full sign-off with its
    `stale_reason` cleared. A `fix_request` opened during the chain goes through the existing
    fix loop inside it.
  - **Halt and resume**: a domain's checkpoint, a long PD/STA job it hands over, or an
    escalation halts the chain (`halt_reason`); the next invocation resumes at
    `current_domain`, never re-running a completed domain. A `running` chain idle for
    `pipeline_config.replay_idle_minutes` (default 10) is treated as interrupted and resumed;
    raise it for flows with a stage that runs longer than that without logging.
  - **Convergence check** on the requester: constraint closed (`constraint_closed: true`);
    the same `constraint_ref` failing again is divergence and escalates without another
    architecture dispatch; a new request on a different constraint supersedes the chain.
  - **Cap**: `arch_refinement_iteration_count`, incremented before each architecture dispatch
    and reset when a chain converges, capped by `pipeline_config.max_arch_refinement_iterations`
    (default 1); past the cap an open refinement escalates as `resource_limit`.
- **RTL rework mode** (RTL orchestrator Behaviour Rule 12), entered with a `refinement_id`:
  plans from the difference between the old and refined microarchitecture, records it in
  `rtl.rework` (changed / added / removed / unchanged modules), re-implements only the changed
  modules, re-runs every gate on the whole block with none skipped as unaffected, and escalates
  `spec_gap` rather than reshaping an architecture it cannot implement.
- **Schema**: top-level `refinement_replay` (`status` `running | halted | converged | diverged |
  superseded`; a converged chain has no `current_domain` and `constraint_closed: true`, a
  halted one a `halt_reason`, a diverged one `constraint_closed: false`),
  `arch_refinement_iteration_count`, `pipeline_config.max_arch_refinement_iterations`,
  `pipeline_config.replay_idle_minutes` (integer, at least 1),
  `pending_approval.refinement_id`, and `refinement_id` required on a `refinement_replay`
  approval. All optional, so `format_version` stays `"1.5"`.
- **Examples**: `design_state.arch_refinement_replay_{halted,converged,diverged}.json`, and
  negatives for a converged chain with a `current_domain`, a halted chain without a reason, an
  unknown chain domain, and a replay approval without a `refinement_id`.
- **Experience record and QoR**: `replay_domains_completed`, `replay_constraint_closed`,
  `time_to_replay_converge`; outcomes `replay_halted | replay_converged | replay_diverged |
  replay_superseded`; `replay_divergence_rate`.

#### Changed

- The shared Stale Sign-off section: the user approves the replay approval or clears it after
  replaying by hand, and a new item 4 tells each domain how to behave as one step of a chain
  (run to sign-off, explain any stop in the terminal `history[]` entry, never write the chain).
- The pipeline-orchestrator's `maxTurns` rises from 40 to 80 for the chain's sequential
  dispatches.

### issue #135 Phase 1: the pipeline dispatches an architecture refinement and marks what it obsoletes as stale

Before this, a refinement flagged by synthesis, PD or STA (#35) waited for the user to re-invoke
architecture and then every downstream domain by hand, and the downstream sign-offs from the old
architecture stayed `true`, where agents trusted them.

#### Added

- **Refinement branch in the pipeline-orchestrator**: `claim_refinement → dispatch_architecture →
  invalidate_downstream → refinement_handoff`, entered when no `fix_request` is open (open ones
  always go first, and the branch also follows a converged fix loop).
  - **Claim**: `refinement_request.status = "claimed"` with `claimed_at`. A claim with activity
    in the last 10 minutes (`claimed_at`, or a later per-stage `history[]` entry from the
    architecture orchestrator, so a long refinement keeps its claim) blocks a second pipeline
    run; a claim with no recent activity is marked `abandoned` and escalated, never
    re-dispatched silently.
  - **Dispatch**: the architecture orchestrator, blocking. Success is read from state (the
    request archived in `refinement_history[]`), not from the child's report. An `arch_signoff`
    checkpoint halt releases the claim; any other unclosed exit marks the request `abandoned`
    and escalates with the request's `failure_class` and what to do next. Nothing is invalidated
    then.
  - **Invalidate**: for each of `rtl`, `verification_status`, `synthesis`, `dft`, `sta`, `pd`
    that is present: `signoff=false` (and `sim_signoff`/`formal_signoff`), plus a
    `stale_reason` naming the refinement. A narrow exception to the ownership rule; nothing
    else is touched.
  - **Hand off**: `pending_approval.type: "refinement_replay"` with the domains to re-run in a
    fixed order, the new `selected_candidate`, `constraint_ref` and `measured`. No replay runs
    unattended.
- **Stale Sign-off** shared section in every domain orchestrator except meta and architecture: a
  non-null `stale_reason` means not signed off and is never consumed as a signed-off input; a
  domain clears its own `stale_reason` only in the write that signs it off again; a
  `refinement_replay` approval is never overwritten or cleared by a domain.
- **Schema** (additive, `format_version` stays `1.5`): `refinement_request.status` (`open |
  claimed | serviced | abandoned`, absent = `open`) and `claimed_at` (required when claimed);
  `refinement_history[].status: "serviced"`; `pending_approval.type: "refinement_replay"` with
  its required fields; a `domainSignoff` definition for the six domain keys in which a
  `stale_reason` forces `signoff` (and the verification flags) to `false`.
- **Examples**: `design_state.arch_refinement_claimed.json`,
  `design_state.arch_refinement_replay.json`; negative examples for a bad request status, a
  claim without `claimed_at`, and a stale state still signed off.
- **QoR / memory**: the meta experience record gains `key_metrics.arch_refinement_count`,
  `time_to_refinement_close` and `invalidated_domains`, and the outcome
  `refinement_handed_off`.

#### Changed

- The requesters' Architecture Refinement Request section writes `"status": "open"`, leaves a
  claimed or abandoned request alone, and says the pipeline-orchestrator, not the requester,
  handles re-entry.
- The architecture orchestrator enters refinement mode for an `open`, `claimed` or status-less
  request, refuses an `abandoned` one, never changes the status itself, and archives the request
  with `status: "serviced"`.

#### Not changed

- #135 Phase 2: RTL rework mode, the automatic replay chain, the convergence check on
  `constraint_ref`, `max_arch_refinement_iterations` and mid-chain checkpoints (done in #150,
  above).

### issue #136: the memory root resolves in a consumer project for every IDE, per-project memory is never orphaned silently, and memory-keeper is prompted

#### Fixed

- **The resolver is found in an installed copy, for every IDE.** All 16 orchestrators ran
  `python3 plugins/infrastructure/skills/memory-keeper/memory_root.py`, a path that exists only in a
  checkout of this repository. In a consumer project the call failed, the output was discarded,
  and agents guessed a path. The orchestrators' `## Memory` paragraph and the 14 domain skills'
  Pre-run Context (all that Copilot, Gemini, Codex and OpenCode installs receive) now carry the
  same lookup: the repo-relative path, then the newest `chip-design-infrastructure` copy in the
  Claude Code plugin cache, then the copy the installers place in the data directory. It keeps
  stderr, and says to STOP and report, naming the fix, when no resolver is found and
  `$CHIP_DESIGN_MEMORY_ROOT` is unset, rather than guess.
- **A per-project `memory/` from releases before 1.9 is no longer ignored silently.** When no
  explicit root or `$CHIP_DESIGN_MEMORY_ROOT` is given and the working directory or git top level
  holds a `memory/<domain>/experiences.jsonl` or `run_state.md` that is not the root in use,
  `memory_root.py` prints a warning on stderr naming both paths and both fixes. The resolved root
  is unchanged. Orchestrators repeat the warning in their report and experience record. A
  `memory/` without orchestrator domains or runtime data (an SRAM macro directory, say) is not
  mistaken for agent memory.

#### Added

- **The resolver is installed for every IDE.** `memory_root.py --init` copies the script to
  `${XDG_DATA_HOME:-~/.local/share}/chip-design-agents/digital/bin/memory_root.py`
  (Windows: `%LOCALAPPDATA%\chip-design-agents\digital\bin\`), a path that does not depend on
  `$CHIP_DESIGN_MEMORY_ROOT`. `install.sh` now runs `--init` after every target, not only Claude
  Code; `install.ps1` runs it for the first time; the npm installer already did.
- **Memory-keeper reminder.** Nothing counted the "every 10 orchestrator sessions" rule. When it
  prints the root, the resolver now lists on stderr each domain with 10 or more experience
  records since its last distillation, and orchestrators relay that line.
  `distill.py <domain> --mark-distilled`, a new last step of memory-keeper, records the point in
  `<MEM>/<domain>/.distill_state.json`. A domain never distilled counts from zero.
- **`memory_root.py --merge-from PATH`** merges another memory root into the resolved one:
  experience records whose `run_id` is missing are appended (the destination wins on a clash,
  malformed source lines are skipped and counted), `run_state.md` and `knowledge.md` are copied
  only where absent, and nothing is overwritten or deleted. A malformed destination file stops
  the merge. `memory/README.md` gains "Upgrading from a per-project `memory/`".
- Tests: `tests/test_memory_root.py` (detection, warning, merge, installed copy, reminder), and
  contract tests that pin the orchestrators' and skills' lookup together, run it against a fake
  plugin cache and against an `--init`-installed copy, and check every installer runs `--init`.

#### Not changed

- Resolution order. The central root still wins over a project `memory/` unless
  `$CHIP_DESIGN_MEMORY_ROOT` says otherwise; preferring the project tree automatically would
  move other users' memory without notice.
- Issue #136's defects 3 and 4 (record on every invocation, superseding records) were fixed by
  #138.
- Plugin versions; bump them at release.

### Commercial RTL→GDS: measured Tool Notes from a Sky130 three-flow comparison

The outlines from the scaffolding entry below are replaced by commands and failure modes measured
on one 8 vCPU / 15 GB host: a Sky130 CPU macro (about 30k cells, 10 SRAM macros) taken through
DC-NXT → ICC2 and Genus → Innovus, judged against OpenROAD/LibreLane with StarRC + PrimeTime/PrimePower,
proven with Formality/Conformal, checked with Magic/KLayout/Netgen and RedHawk. Every note names
the tool version it was measured on; nothing unmeasured is stated as a recipe.
`chip-design-pd`, `-sta`, `-synthesis`, `-formal` 1.3.0 → 1.4.0; `chip-design-infrastructure`
1.4.0 → 1.5.0; the other domain plugins get a patch bump for the memory-root wording.

#### Added

- **pd `## PDK Enablement` → "Measured on Sky130"**: `lc_shell` exit segfault after `read_lib`
  (judge from the read-back), `.tf` derived from the tech LEF (LIB-007, gapless masks, routing
  directions per block), one **multi-pane NDM** for multi-corner ICC2 (`check_workspace
  -allow_missing`), `grdgenxo`/`Techgen` runtimes, the `generateCapTbl` li1-as-POLY trap and the
  `li1` → `met0` ICT fix, StarRC-vs-OpenRCX correlation settings, RedHawk tech conversion, the
  Genus/Innovus MMMC dialect split.
- **pd Tool Notes, measured**: Innovus 23.14 (per-view `-latency_file`, `update_io_latency
  false`, full MMMC removing the ss reg-to-reg loss, `holdTargetSlack 0.2` against a 0.17 ns ff
  optimism, activity 0.2 vs 0.1, `create_inst`/`editAddRoute` silent no-ops → `addInst
  -physical`/`add_shape`, `refinePlace` before `ecoRoute`, taps at the source, `npc.2`); ICC2
  X-2025.06-SP1 (`global_min_layer_mode hard`, met4 fat-table spacing to straps not enforced →
  0.1 um halos, PVT pane selection, tt-only hold → weak delay chains, `add_buffer` off grid,
  forced min-layer reroute, OpenROAD-driven antenna ECO, `change_names -case_insensitive` +
  `write_verilog -exclude supply_statements`, 30-65 min start-up); new **StarRC**, **RedHawk**
  (`INSTANCE_POWER_FILES` plural, escape-free names, `ENABLE_AUTO_EM 1`, PEAK-mode EM not a
  pass/fail, decap-dependent dynamic IR) and **Magic/KLayout/Netgen** (≈11 GiB, run alone,
  SRAM-footprint and `nwell.4` artefact classes) sections.
- **sta**: PrimeTime X-2025.06 multi-corner judge recipe (one session per library × RC corner,
  md5-asserted SDC, pin-to-pin annotation gate, empty-metric rejection), `read_sdc` dropping
  everything after its first unsupported command (Innovus-exported SDC), tool-written SDC
  variants, PrimePower activity matching OpenSTA. Fair-comparison rules 7 (prove each run's
  inputs by md5) and 8 (close the implementation in the judged corners).
- **synthesis**: DC-NXT X-2025.06-SP3 (`dcnxt_shell -topographical_mode` for NDM, TLU+, SVF,
  tt-only area recovery building a ripple adder → MCMM) and Genus 23.14 (`syn_*` timings,
  PHYS-1015 without a QRC tech file, SDC-200) notes, with peak RSS.
- **formal**: Formality and Conformal Tool Notes (SVF and read order, `lec -xl` for Genus
  do-files, `tclmode`, direct/flat confirmation, diode-stripped compares) and structural mutant
  anchors for flat netlists.
- **infrastructure**: *Licensed tools on a small shared host* — `flock` instead of `pgrep`
  gates, load/memory gates with a group-killed memory-capped scope, ≤ 2 threads, slow licensed
  start-up on a loaded VM, done-marker waits.
- Seeded `memory/{pd,sta,synthesis,formal,infrastructure}/knowledge.md` distilled from the
  campaign's experience records.

#### Changed

- Every domain skill uses the resolved `<MEM>` memory root instead of the literal `memory/`
  (pd/sta/synthesis already did); pinned by a test.
- `wrap-innovus.sh` / `wrap-genus.sh` usage examples show the measured invocations
  (`innovus -nowin -files … -log … -overwrite`, `genus -no_gui -overwrite -f …`).

### Commercial RTL→GDS scaffolding: PD/signoff wrappers, extraction and IR stages, fair comparison

Scaffolding for bringing commercial flows (DC/Genus/FC, Innovus/ICC2, StarRC/Quantus,
PrimeTime/PrimePower, RedHawk, Formality/Conformal) up on an open PDK and comparing them with
OpenROAD/LibreLane. Measured tool notes follow after the real runs; anything not measured is
marked as such. `chip-design-infrastructure` 1.3.0 → 1.4.0; `chip-design-pd`, `chip-design-sta`,
`chip-design-formal`, `chip-design-synthesis` 1.2.1 → 1.3.0.

#### Added

- **11 wrappers** (14 → 25): `wrap-dc.sh`, `wrap-genus.sh`, `wrap-innovus.sh`, `wrap-icc2.sh`
  (`WRAP_ICC2_TOOL=fc_shell`), `wrap-pt.sh`, `wrap-starrc.sh`, `wrap-fm.sh`, `wrap-lec.sh`,
  `wrap-redhawk.sh` (`WRAP_REDHAWK_TOOL=totem`), `wrap-magic.sh`, `wrap-netgen.sh`, same contract
  as the others. Message prefixes are line-anchored (Synopsys `Error:`/`Warning:` with codes,
  Cadence `**ERROR:`/`**WARN:`, Conformal `// Error:`) so `0 error(s)` is not an error.
  Formality `FAILED`/`INCONCLUSIVE`, Conformal `Non-equivalent`/`Abort` points and netgen
  `Netlists do not match` fail at exit 0; `wrap-starrc.sh` judges the SPEF the command file names
  (fresh, `*SPEF` header, `*D_NET` entries), not the log. Result markers are the documented
  formats, **not yet parsed from real logs**. They answer `--version` without starting the tool.
- **pd `extraction` and `ir_em` stages** (`… routing → extraction → timing_optimization … →
  ir_em → signoff`), an annotation-coverage gate, PG-shape check before IR, and
  `## PDK Enablement` (`.lib`→`.db` per corner incl. macros, NDM from the tech LEF, MMMC,
  authored ITF/ICT → `nxtgrd`/`qrcTech` correlated against OpenRCX/Magic, RedHawk tech, open
  Magic/KLayout/Netgen decks). Innovus and ICC2/FC Tool Notes are command outlines.
- **sta Fair Cross-Tool Comparison rule**: same SDC (md5), extractor + tech, STA engine and
  activity assumptions for every compared flow; native reports labelled `native`. PrimeTime
  multi-corner / PrimePower outline; unannotated parasitics fail as `input_setup`.
- **formal**: Formality and Conformal in `lec_run`, and a mutated-netlist negative control before
  an EQUIVALENT verdict counts.
- **synthesis**: DC topographical, Genus (`read_mmmc`, `read_physical`, `syn_*`) and FC
  (`compile_fusion`) outlines.
- **infrastructure**: rows for `lc_shell`, `icc2_lm_shell`, `grdgenxo`, `quantus`, `Techgen`,
  `joules`, `redhawk`, `totem`, `calibre`, `pvs`, `magic`, `netgen`; measured version probes on a
  second host (Innovus 123 s, PrimeTime ≈120 s → probe budget 60 → 180 s, run in a process group
  because a launcher's `*_exec` child survives `timeout` holding a licence); ≤ 16 GB hosts run one
  heavy PD/STA tool at a time (`environment_validation` rule 12).
- **QoR trends**: `power_mw`, `runtime_s`, `peak_rss_gb` (and pd `hold_wns_ns`, `tns_ns`,
  `util_pct`, `wirelength_um`) for pd/sta/synthesis.

#### Changed

- `conformal` → `lec` and `starrc` → `StarXtract` (neither old name is a binary). Tempus and Voltus
  are optional rows (absent on some hosts; use PrimeTime/PrimePower and RedHawk).
- pd agent sign-off criteria now include IR drop, EM, power and density, matching the skill.
- Comparison runs (`pipeline_config.comparison_run`) may omit area/power targets in synthesis and
  pd: recorded as "comparison run, no target" instead of escalating.
- maxTurns: synthesis 40 → 100, pd 100 → 150.
- pd/sta/synthesis skills use the resolved `<MEM>` memory root, not literal `memory/`.

#### Fixed

- `memory/formal/knowledge.md`: `sby --depth/--vacuity/--multiclock` are not CLI flags (depth and
  multiclock are `.sby` `[options]`; vacuity is checked with cover); `jg -allow_empty_cex` removed
  (absent from the JasperGold 2024.12 console binary and help).
- `memory/synthesis/knowledge.md`: `compile_ultra` was attributed to Genus and Fusion Compiler; it
  is Design Compiler's.

### SpyGlass and Tessent: prove a static check ran, and carry the Tessent flows

From adding SpyGlass lint/CDC/RDC, a Tessent scan + ATPG flow, and a Tessent MemoryBIST
evaluation to an SoC on the same host. Each run exited 0 at some point while checking nothing.

#### Added

- **rtl-design `cdc_rdc_analysis` rules 7–9.** A CDC/RDC run counts only once a negative-control
  design (an unsynchronised crossing, the same crossing synchronised, a cross-domain async reset)
  is flagged; otherwise the stage is NOT RUN. Measured: SpyGlass `cdc_verify_struct` exited 0
  with every crossing rule skipped (`Ac_license01`, feature `cdc_adv_checker` absent on a
  server listing `Advanced_CDC`). Logs are read for skipped rules and licence failures.
- **rtl-design `lint_check` rule 16.** A black-boxed first-party module has unknown findings,
  not zero. SpyGlass black-boxes any module with a `string` or `real` parameter, which removed
  the SoC top; the fix is a line-count-preserving analysis copy, never an RTL edit.
- **dft skill, Tool Notes: Siemens Tessent.** The context-based scan insertion + ATPG flow
  (the legacy `add_scan_groups` path inserted nothing and exited clean), the LibComp →
  `.tcelllib` cell-library build, `dft_cell_selection` curation, the MemoryBIST flow, TCD
  traps, and batch hazards (`< /dev/null`, `-replace`, stale TSDB).
- **dft skill rules.** `atpg` 6–8: a pattern-subset simulation is reported as a subset, the
  pattern testbench must fail a broken-scan-link netlist, and models derived from one source
  are not independent checks. `bist_insertion` 6–8: per-fault-class detection against an
  independent golden model, full address space (`reduced_address_count` off), like-for-like
  comparison with an in-house MBIST. `scan_insertion` 10: demoting a Scan DRC rule is allowed
  only for flops an architecture decision keeps off the chains.
- **dft-orchestrator Behaviour Rule 10** points at those fail-capable checks.
- **Seed knowledge** (`memory/dft`, `memory/rtl-design`): Tessent 2025.4, SpyGlass
  X-2025.06 (`mthresh`, licence feature) and Cadence HAL (`-NOHALSYNTH`) quirks.

#### Changed

- **dft `dft_architecture` rule 2.** A chain count the project's DFT architecture fixes wins;
  √(flip-flops) is a fallback only when nothing is specified.
- **Absent `knowledge.md` is reported, all 15 orchestrators but infrastructure.** With
  `CHIP_DESIGN_MEMORY_ROOT` pointing at a project `memory/`, nothing ran the resolver, so the
  root was never seeded and agents silently ran without the curated knowledge. They still
  proceed, but now say so in the experience record and name `memory_root.py --init`.

### Commercial simulator portability: port an existing testbench to VCS/Xcelium, review coverage, trust no exit code

From bringing a Verilator-only cocotb regression (~1,100 tests) up on Synopsys VCS and Cadence
Xcelium with code coverage. `chip-design-verification` and `chip-design-infrastructure` plugins
1.2.0 → 1.3.0.

#### Added

- **Wrappers `wrap-cocotb-results.sh`, `wrap-urg.sh`, `wrap-imc.sh`** (11 → 14 wrappers), invoked
  directly like the compile wrappers. `wrap-cocotb-results.sh` runs no tool: it sums cocotb
  `results.xml` files and FAILs on any failure/error, zero testcases, or a missing, empty,
  unparsable or stale file, because cocotb 1.9.2's `make` exited 0 with failing tests on both VCS
  and Xcelium. `wrap-urg.sh` parses `dashboard.txt` (layout measured on VCS Y-2026.03) and
  rejects a stale one. `wrap-imc.sh` searches for `imc` off PATH (`$XCELIUM_HOME/tools/bin`, …)
  and reports a clean tool-missing result where Xcelium ships without it, as on the reference host.
- **Verification port mode and the `simulator_portability` stage**:
  `simulator_portability → coverage_analysis → regression_signoff`. It covers cocotb `SIM` names
  and makefile variables, a Verilator → VCS/Xcelium flag translation table, one `SIM`-gated
  make include with a `make -n` + `cmp -s` proof that the reference simulator is unchanged,
  per-simulator `SIM_BUILD`, LRM-strictness triage (an RTL defect goes to a `fix_request`, never
  to a testbench workaround), root-caused semantics differences, a negative control per
  simulator, staged scope, and skip sets matched by name.
- **Coverage mechanics** in `coverage_analysis`: VCS / Xcelium / Verilator command table, scope
  and exclusion rules, unique per-test database names, merge before report. Also a
  **report-only mode** that suppresses both coverage loop-backs and outputs a ranked hole list.
- **`dft-orchestrator` maxTurns 50 → 150, `rtl-design-orchestrator` 60 → 120.** Measured caps hit
  on single scoped tasks: a Tessent scan-insertion + ATPG flow on a ~1,900-flop SoC fabric stopped
  at 50 turns with no report; three RTL fix tasks (each a small edit plus lint and three-simulator
  regression) stopped at 60. Both orchestrators already carry the Long-Running Jobs section, so a
  task that still runs out checkpoints and resumes; the higher cap stops a scoped task being cut off
  before its report.
- **RTL Lint Gate item 10: lint with the tool version CI runs, on everything CI lints**
  (rtl-design, fpga, soc, memory-ip, hls orchestrators; `simulator_portability` rule 5 points at
  it). A CI comment named Verilator 5.036 while CI ran 5.048, whose new `PROCASSINIT` warning
  failed the `-Wall` lint of a behavioural SRAM model that the gate had exempted as
  simulation-only. The version now comes from the CI log or lockfile; a testbench or model that a
  CI lint target compiles is gated like RTL; an unavailable version is built locally or reported
  NOT RUN; power-up values use an `initial` block (not a declaration initialiser, not on an
  `always_ff` target).
- **Multi-top coverage merges** (from the VCS coverage run on the same regression): `coverage_analysis`
  rules 5-8. A cocotb regression has one testbench top per suite, and plain `urg -dir a.vdb b.vdb`
  keeps only the first database's design, silently dropping the rest (a whole module vanished from a
  two-database merge), so the merge needs `urg -lca ... -flex_merge modules`. Scope each build with
  a `-cm_hier` file led by `+filelist` of its design files. An all-`--` urg summary (urg exits 0)
  is NOT RUN, and `wrap-urg.sh` now reports it as an unverified WARN instead of a PASS: it used to
  treat the presence of a `SCORE` column as evidence even when its value was `--`. VCS counts
  generate-loop lines per iteration and ignores Verilator coverage pragmas and waiver files, so
  hole counts are not comparable across simulators until the waivers are translated.
- **Regression license and resource rules**: a compile-and-run license smoke under a timeout
  (Xcelium's `-licqueue` hangs without a seat), a job bound of `min(cores, RAM / peak, seats)`,
  a `sim_build` free-space check, and background sharded runs checkpointed in `run_state.md`.
- **Infrastructure**: `urg`/`imc` rows (role `coverage_report`) and a `coverage_reporting_gaps`
  record; `environment_validation` rules 10–11 (`regression_resources` in `tool-manifest.json`);
  `tool_installation` rules 11–12 (take the cocotb version from the CI line, check 1.x/2.x API
  idioms; guard `activate.csh` against `prompt: Undefined variable`).

- **Findings from the real VCS/Xcelium port, folded into `simulator_portability`.**
  - `xrun -defparam` ignores string parameters (`*W,BDDSTR`), so they go through a generated
    `defparam` top module. VCS `-pvalue+` strings need one more level of escaping
    (`PRM_ILLG`). Any parameter-override warning is a FAIL.
  - Never put `EXTRA_ARGS` on the make command line for Xcelium.
  - Map Verilator's `-I` to `-y`/`+libext+` as well, since `-I` also finds modules.
  - 4-state `X` from undriven inputs or unwritten state is a TB defect.
  - Use one VPI hierarchy-access helper.
  - Verilator-accepted LRM violations (use before declaration, LRM 9.2.2.4 `ICPD`) are RTL
    defects with `basis: traced`.
  - Verilator-only tests are listed as NOT RUN against the pass floor.
  - The `make -n` parity proof uses a stub when the reference simulator is absent.
  - Each run gets its own results file, against rollup and concurrent-job collisions.
  - Runs need a UTF-8 locale (also added to the infrastructure env-script rule).
  - Long jobs are waited on with a background notification or one bounded wait per turn,
    not by polling.

#### Changed

- **Python selection no longer takes `which python3`.** An interpreter inside an EDA vendor
  tree is classified `bundled` and never selected. On the reference host `python3` was Calibre's
  3.8.16. The newest `python3.N` that meets the cocotb version's `Requires-Python` is chosen,
  and a project-local venv is preferred. `python_env.type` gains `venv`; `bundled` appears only
  in `candidates[]`.
- **Tools are resolved with `command -v` in a non-interactive bash**, never a user alias
  (`alias vcs 'vcs -full64'` was observed).
- **The `environment_validation` simulator smoke test compiles and runs**, not just compiles.
- **Experience-record rule, all 14 stage orchestrators** (verification plus architecture,
  compiler, dft, firmware, formal, fpga, hls, memory-ip, pd, rtl-design, soc, sta, synthesis):
  an experience record is written at the end of every task invocation, scoped single-stage
  tasks included, and a later invalidating result supersedes the earlier one (`supersedes`
  field in each record template). The rule is per-agent text, not a shared section, so a
  parametrised contract test now guards every copy. The 13 plugins get a patch bump.
  `meta` and `infrastructure` word their record rule differently and are unchanged.
- **`verification-orchestrator` maxTurns 80 → 150**, with Behaviour Rule 13 making long
  regressions resumable through `run_state.md` instead of relying on the turn count.

### issue #35: architecture candidates persist, and a downstream gap can send architecture back to refine them

#### Added

- **`architecture.candidates[]` is populated.** Candidates used to live only in session context, so the
  schema field always stayed `[]`. Architecture Behaviour Rule 10 now persists the full trade-off
  matrix at `arch_exploration`: every candidate, rejected ones included, with its PPA estimate,
  risk, `status` and `rejection_reason`. Entries are upserted by `name`.
- **Refinement request from synthesis, PD and STA.** A new shared section, Architecture
  Refinement Request, synced to those three orchestrators, is a narrow exception to "never change another domain's
  state". When the upstream fault is the microarchitecture, the orchestrator sets only
  `architecture.refinement_needed` and `architecture.refinement_request` (requester, `timing`/`power_area`, constraint,
  measured value, reason, evidence). It never overwrites an open request, and then escalates as before.
  Stage-gating item 4 now points to this section.
- **Refinement mode in the architecture orchestrator.** On a flagged state with persisted
  candidates, the orchestrator skips `spec_analysis`/`arch_exploration` and enters at `perf_modelling`. The downstream
  measurement overrides the model estimate, and every persisted candidate is re-scored. The request moves to
  `architecture.refinement_history[]` only when `arch_signoff` passes. A flagged state with no
  candidates falls back to the full flow.
- **Experience record** `key_metrics` gains `candidates_evaluated`, `winning_candidate_profile`
  and `refinement_of`.
- **Schema:** `docs/design_state.schema.json` defines `architecture`, `archCandidate` and
  `archRefinementRequest`. `refinement_needed: true` requires an open request. No
  `format_version` bump, since every field is optional and additive. New fixtures
  `design_state.arch_refinement.json` and `invalid/design_state.bad_arch_candidate.json`.

#### Not changed

- The pipeline-orchestrator does not auto-dispatch architecture on the flag. Re-entry is manual
  and remains a V2 extension point.

## [1.9.1] — 2026-10-04

Correctness fixes to what orchestrators check and report, from issues #126–#129. Highlights:

- **The RTL Lint Gate reaches what downstream tools actually read.** A new front-end check
  parses converted RTL (sv2v → yosys) with the consuming tool (#126). A new rule requires every
  tool's source list to see a new module, and `check_design_inputs.py --rtl-dir/--list` finds
  the omissions (#127).
- **Reporting Contract items 8 and 9.** Run every CI job a change triggers, not only the step
  that last failed (#128). Hand off what a run established even when it withholds signoff
  (#129).
- **rtl-design:**
  - closing a `fix_request` re-runs every gate the edit could affect, not only lint (#128);
  - the unverified-claims list builds up stage by stage instead of only at `rtl_signoff` (#129).

### issue #129: an honest run that withholds signoff still hands downstream what it established

#### Fixed

- **`rtl.unverified[]` was produced only by `rtl_signoff`.** A run that correctly withheld
  signoff — a CDC tool missing, a gate NOT RUN — never reached that stage and wrote no
  unverified-claims list. Downstream verification then read the absent key as "the RTL flow
  did not report". New Reporting Contract item 9, in all 16 orchestrators: on every
  termination path, merge every domain field with what the run actually established. Lists
  are written in full from the stages that ran, an unmeasured status is `false`/`null` with
  the reason, and a hand-off list is built in the stage that produces each entry. Withholding
  signoff never means withholding the hand-off. The IDE adapters' Verification and Reporting
  guards carry a short form.
- **rtl-design builds the list up stage by stage.** `rtl_coding`, `lint_check` and
  `cdc_rdc_analysis` each append their `UNVERIFIED` conclusions as they reach them, and
  `rtl_signoff` completes the list. New `cdc_rdc_analysis` rule 6: with no CDC tool the stage
  is NOT RUN, and every reasoned crossing becomes a `cdc` claim. `rtl.files[]` must be the
  block's complete current file set. `lint_clean`/`cdc_clean` are `true` only when measured
  in this run. A new rule is added to the Reporting Contract instead of the Behaviour Rules,
  so no rule is renumbered.

### issue #128: report the gates a change triggers, not only the gates the task names

#### Fixed

- **Fixing the one CI step that failed and pushing was compliant.** Reporting Contract item 1
  bound only "every gate named in the task" and the criteria an agent claims. New item 8, in
  all 16 orchestrators: before reporting complete or pushing to a repository with its own CI,
  read the workflow path filters, find every job the changed paths trigger, and run each job's
  steps locally, not only the step that last failed. A triggered step that cannot run is named
  with the reason. The IDE adapters' Verification and Reporting guards (Codex, Gemini, Copilot)
  carry the same rule.
- **rtl-design Behaviour Rule 10 closed a `fix_request` on `lint_check` alone.** It is now the
  fix-request gate: run every gate the edit could affect. That always includes `lint_check`
  with the front-end check, plus `cdc_rdc_analysis` for an edit to a crossing, synchroniser or
  reset path, and `synth_check` for an edit to logic depth or state, or one that adds a module.
  `status=fixed` needs lint and the front-end check to pass. Every other affected gate must
  pass or be reported NOT RUN, and `rtl_response.diff_summary` records each result.

### issues #126, #127: the RTL Lint Gate reaches the converted file and every source list

#### Fixed

- **#126 — legal SystemVerilog that sv2v cannot lower passed every gate.** A part-select on a
  function-call result (`f(x)[N-1:0]`) passes Verilator, slang and the whole simulation
  regression, but sv2v passes it through and yosys rejects the output. None of those gates reads
  the converted file. New RTL Lint Gate item 8, a **front-end check**, applies to all five
  RTL-authoring orchestrators: wherever a downstream flow converts the RTL (sv2v, Surelog/UHDM,
  a vendor SV-to-Verilog step), run the conversion and parse its output with the consuming tool
  (`yosys read_verilog; hierarchy -check`). Report it as its own gate. In rtl-design it is
  `lint_check` rule 15, a sign-off criterion, and part of Behaviour Rule 10's fix-request gate.
  `synth_check` gains a Loop-Back row for a parse/elaboration failure, distinct from the QoR
  rows, and a rule to use the front-end the downstream flow uses. `memory/rtl-design/knowledge.md`
  no longer recommends a Surelog-fronted `synth_check`, the one invocation that cannot catch
  this, or parsing sv2v output with `iverilog`.
- **#127 — a module missing from one tool's source list was black-boxed silently.** New RTL Lint
  Gate item 9: a new module is not integrated until every source list (simulation, lint,
  synthesis, PD, formal) can see it. Item 4's stub carve-out is narrowed. A stub is benign only
  if you can name the library, macro or IP it stands for, and an unknown first-party module is
  a missing filelist entry. The same rules reach rtl-design (`design_input_check` rule 8,
  `lint_check` rule 8) and soc `top_integration` (rules 11–13, the per-IP checklist, Common
  Integration Bugs, `integration_signoff`). rtl-design gets a registration-only
  `design_input_check` row that edits a list, never RTL. Synthesis `netlist_qc` gets black-box
  rows that escalate as `input_setup`, and a `compile_explore` row for a front-end parse error.

#### Added

- `check_design_inputs.py --rtl-dir DIR --list NAME=FILELIST [--exempt [LIST:]MODULE]`: walks
  the first-party RTL and reports each module that is on disk but missing from one of the
  lists. Each omission is an ERROR naming the list and the file. Testbenches are skipped and
  `-y` library directories count as visible. A list kept in a Makefile variable can be dumped to
  a file first.

## [1.9.0] — 2026-10-01

Mostly correctness fixes to orchestrator rules, from the issues below. Highlights:

- **New failure class `input_setup`** and an `rtl-design` stage, `design_input_check`. A lint
  failure caused by the input set now escalates instead of going to the stage that edits
  RTL (#83).
- **Loop-backs that could not succeed are gone.** `lec_run` no longer loops back to a stage
  that cannot fix a netlist (#102). A loop-back FAIL has its own `decision` value (#94). A
  loop-back cap now bounds whether retries converge, not only how many there are.
- **Infrastructure:**
  - proprietary tool versions and a role/dialect model (#82);
  - module-system detection, listing provenance and version selection (#87, #98);
  - critical-path tools keyed by command (#92, #86);
  - a working Verilator MCP lint mode (#112), and a smoke test that tells a working wrapper
    from a broken one (#95);
  - corrected MCP configuration text (#117);
  - a warning for custom module systems, root variables keyed by command, and QoR metrics
    owned by the stage that computes them (#99, #103, #104).
- **Shared orchestrator sections:** guidance for jobs that outlive a turn (#76), a reporting
  contract, and stage-gating guards.
- **Docs:** the flow docs link to their orchestrator instead of restating its loop-back rules
  (#118), and `docs/Infrastructure_Setup_Flow.md` is new.
- **The repository moved to `hdl-tools/digital-chip-design-agents`.** Package and plugin URLs
  follow it.

### issues #99, #103, #104: infrastructure `tool_installation` and QoR ownership

#### Fixed

- **#99 — a `custom` module system got a TCL-classic modulefile and no warning.**
  `tool_installation` rule 8 and the line under the modulefile block warned only when
  `module_system == "none"`. #87 added `"custom"`, and a site wrapper is the case least likely
  to read TCL classic. Each value now has its own WARN; the `custom` one names the TCL-classic
  assumption and points at `module_system_detail`. Generation stays unconditional. Rule 9's
  `$MODULEPATH` registration is now for `tclmod` only: `custom` is told the mechanism is
  site-specific, and `none` that the line applies once Environment Modules is installed.
  `tclmod` output is unchanged.
- **#103 — the modulefile root-var table was keyed by product name.** The `LLVM` row could not
  match `llvm-config`, so a generated LLVM modulefile omitted `LLVM_DIR`. Rows are now keyed by
  command, with the product name in parentheses. The text states that the `cocotb` row matches
  the package name `cocotb`, not its probe `cocotb-config`. The two Common Issues rows are keyed
  the same way (`openroad`, `bambu-hls`).
- **#104 — QoR metrics were declared by the wrong stage, or by none.**
  - `tool_installation` and `environment_validation` had no `### QoR Metrics to Evaluate`
    section.
  - `dialect_conflicts` was declared by `tool_discovery`, but `environment_validation` rule 7
    computes it.

  `tool_installation` now declares `install_scripts_generated`, and `dialect_conflicts`
  moves to `environment_validation`. The agent's `qor` block gains `proprietary_found` and
  `install_scripts_generated`, so it lists exactly the metrics the stages declare. Each stage
  now returns only its own keys and omits the rest: never a placeholder `0` or `null`.

#### Added

- **Tests** in `tests/test_agent_contract.py`:
  - `test_every_infrastructure_qor_key_is_declared_by_the_stage_that_computes_it`
  - `test_modulefile_root_vars_are_keyed_by_command`
  - `test_custom_module_system_is_warned_about_tcl_modulefiles`

### the repository moved to `hdl-tools`

#### Changed

- **Repository URLs now name `hdl-tools/digital-chip-design-agents`** in `package.json`,
  every `plugin.json`, `README.md`, `docs/INSTALL.md`, `CONTRIBUTING.md`, the schema `$id` and
  the release notes. GitHub redirects the old URLs, but npm trusted publishing and provenance
  are bound to the repository the release workflow runs in: with `package.json` still naming
  `chuanseng-ng`, the next publish would be rejected. `author` and marketplace `owner` fields
  name a person, not the repository, and are unchanged. Historical CHANGELOG entries keep the
  old name.
- **Release notes list the Codex CLI** among the other IDEs (`bash install.sh --ide codex`).

#### Added

- **`tests/test_repo_identity.py`** — `package.json` points at the current repository, and no
  file except this CHANGELOG names the old one.

### issue #118: flow docs restated loop-back rules that had drifted from the orchestrators

Each `docs/*Flow*.md` restated its orchestrator's loop-back rules up to three times: in a stage
diagram with loop arrows, in a Loop-Back Rules table, and in an "Orchestrator System Prompt"
block. The agents were corrected in #86, #102, #113 and #83, and the docs were not, so 8 of 13
disagreed with their agent. Three still described loop-backs that the agent now escalates
instead: `lec_run` unmatched → netlist fix → `lec_run`, FPV counterexample → RTL fix, a
directed-test DUT bug → RTL fix, and an unconditional scan-DRC retry. Others had the wrong
targets, caps or thresholds, or rows only one side had.

#### Changed

- **The flow docs no longer restate the rules.** In all 14 flow docs, Memory IP and PD
  included, the stage section now holds the agent's stage sequence line and a link to the
  agent's `## Loop-Back Rules`. The Loop-Back Rules table and the diagram's loop arrows are
  gone. The "Orchestrator System Prompt" section now links to the agent file, which *is* the
  system prompt. PD's `## Failure Escalation` list in the Sign-off skill spec and the §7 build
  step now point at the agent too. Overview, shared-state and skill-spec content is unchanged.
- **`docs/MASTER_INDEX.md`** states that the agent files are authoritative for stage sequence,
  loop-back rules, stage gating and escalation.
- **`docs/Infrastructure_Setup_Flow.md`** is new. `MASTER_INDEX.md` had listed it since the
  infrastructure plugin was added, but the file was never written. It is a map in the same
  shape, with no restated tables or counts:
  - the shared state files, with one writer each;
  - one summary per stage;
  - the execution tiers domain agents use;
  - an "adding a tool" checklist;
  - the handoff, including that no domain orchestrator reads `environment.signoff` today.

  It is registered in `FLOW_DOCS`, so the new tests cover it.

#### Fixed

- **The `tool-manifest.json` schema said `"wrappers": { "expected": 8 }`; there are 9.** The
  number was not raised when `wrap-verilator-lint.sh` was added (#112). The wrapper-count test
  only matched counts written as prose, so it missed this one. It now also matches the JSON
  field form, and the MCP count test likewise matches `"snippets_expected"` and `"mcp_target"`. `docs/PIPELINE.md` marks its PD example as an
  illustration and points at the agents.

#### Added

- **Tests** in `tests/test_agent_contract.py`:
  - `test_every_flow_doc_is_mapped_to_its_agent`
  - `test_flow_docs_do_not_restate_loop_back_rules`, parametrised over the 14 docs: no
    restated rules in any of the old forms, and a link to an agent that has `## Loop-Back Rules`.
  - `test_flow_doc_stage_sequence_matches_the_agent`, parametrised.
  
  The RTL-only stage-sequence check in `test_rtl_flow_doc_and_knowledge_follow_the_agent` is now
  covered by the parametrised test.

### issue #117: the MCP configuration text contradicted itself and the files on disk

#### Fixed

- **The `mcp_configuration` template ran a wrapper as the MCP server.** It set `command` to
  `wrap-<tool>.sh`, which rule 2 directly above it forbids. A wrapper prints one JSON object
  and exits, so it never completes MCP `initialize`, and rule 6 has the agent write the result
  over a working config in `plugins/infrastructure/mcp/`. The template was older than rule 2
  and had not been updated. It is now three templates taken from the configs on disk: batch
  (`python3 mcp-adapter.py --wrapper … --tool …`), session (`mcp-session-adapter.py --tool …`)
  and memory (`mcp-memory.py`).
- **`mcp-openroad.json` said `bash install.sh` copies the template and substitutes its paths.**
  No installer has ever done either. `_setup` now names the infrastructure orchestrator's
  `mcp_configuration` stage, or replacing the paths by hand. Rule 4 of that stage says the same.
- **`mcp-memory.json` was outside the stage that resolves MCP config paths.** It is the
  eleventh file in `plugins/infrastructure/mcp/`, while the stage named only ten, so nothing
  resolved its `/absolute/path/to/`, and the orchestrators' optional `query_experiences`
  lookup depends on it. Rule 1 and Output Required now name it as an optional, uncounted
  config. Its path is resolved along with the others. The skill's metric, `environment_validation`
  rule 4 and sign-off checklist, and the orchestrator's Behaviour Rule 5 now say "10
  tool-server" snippets, a count that can't be read as all 11 files. `memory/README.md` points
  at the stage.

#### Added

- **Tests** in `tests/test_agent_contract.py`:
  - `test_mcp_configs_run_a_server_script_not_a_wrapper`: every `mcpServers` block in the
    infrastructure skill and in `mcp/` runs `python3` with an MCP server script that exists.
  - `test_no_mcp_config_credits_an_installer`
  - `test_stated_mcp_count_matches_the_mcp_directory`: every config on disk is named in the
    stage, and every stated count equals the tool-server files on disk.

### issue #83: a lint failure caused by the input set was sent to the stage that edits RTL

`rtl-design` had one row for lint, `lint_check FAIL (errors > 0) → rtl_coding (max 5×)`, and no
stage that checked what the lint tool was given. In the originating case a stale generated
register-map header tree was listed first on the include path and shadowed the current one:
19 duplicate-declaration and undeclared-identifier fatals, rule checking aborted, and a fix of
one filelist line. Routed to `rtl_coding`, the plausible repair deletes a port that is real.

#### Added

- **`failure_class: input_setup` → `retry_strategy: escalate`** — the tool ran correctly on the
  wrong inputs (filelist, include path, project or config file, generated headers, library
  views). It is not `tool_error`, whose `regenerate` re-runs a failure that reproduces
  verbatim, and not `functional`, because the artifact was never evaluated. Added to the
  authoritative table and decision table in the `pipeline-orchestration` skill, the shared
  `failure-classification` block (15 orchestrators), `docs/design_state.schema.json` (enum and
  `allOf` map), the hand-written enum strings in all 16 agents, `docs/MASTER_INDEX.md` and
  `memory/README.md`. `format_version` stays `1.5`: the value is additive, and a reader that
  does not know it already falls through to "prefer `escalate`".
- **No Loop-Back Rules row overrides `input_setup`.** The shared section says a row with
  iterations left is not overridden by a mapped `escalate`; unqualified, that sentence sends
  the new class straight back down the row it exists to bypass. It now names `input_setup` as
  the one class that, like Stage Gating items 4 and 7, stops a loop on evidence.
- **`rtl-design` stage `design_input_check`**, between `rtl_coding` and `lint_check`. It prints
  the absolute filelist and the config that selected it, resolves the include directories in
  search order, and treats a file name present in two of them with different content as an
  ERROR — include search is first-match-wins, so this is a silent wrong answer, not a style
  nit. It also flags sibling trees (`X` beside `X_v2` / `X_old` / `X_bak`), paths outside the
  design root, and a generated tree older than its generator source. FAIL escalates as
  `input_setup` and edits nothing. Behaviour Rule 11 runs it before the first `lint_check`,
  again whenever the input set changes, and in fix-request-servicing mode.
- **`plugins/rtl-design/skills/rtl-design/check_design_inputs.py`** — stdlib-only, read-only
  checker for `.f` filelists (`-f`, `-F`, `+incdir+`, `-I`, `-y`, `$VAR` forms) that applies the
  stage's path rules and prints JSON; exit 1 on FAIL. A flow driven by a vendor project file is
  checked by hand against the same rules.
- **`lint_check` rules 12–14.** A run whose rule check did not complete ran zero rules: its
  counts are `null`, never `0`, and it is never `functional`. Every fatal is attributed before
  any file is edited — duplicate-declaration and undeclared-identifier in one run, two paths
  named for one file, a missing include, or a fatal in a file the run did not write is
  `input_setup`. Findings are triaged by cause (input set, library-model noise, the RTL) before
  severity, and a flow wrapper's non-zero exit is not "lint failed".
- **RTL Lint Gate item 7, "An aborted run is not a lint result"**, synced into `rtl-design`,
  `fpga`, `soc`, `memory-ip` and `hls`, which lint RTL without loading the `rtl-design` skill;
  one line in the Codex/Gemini/Copilot headers. The optional `hdl-rtl-skill` item is now 8.
- **Three Known Failure Patterns in `memory/rtl-design/knowledge.md`**: stale generated headers
  look like RTL bugs; an aborted lint says nothing about the RTL; a user-override config
  directory can bypass the managed project file. The file is copied into a memory root only if
  absent, so an existing root does not receive them.
- **Fixtures** `examples/design_state.input_setup.json` (valid) and
  `examples/invalid/design_state.input_setup_regenerate.json` (must be rejected).
- **Tests** `tests/test_design_inputs.py` (19 cases: the issue's filelist fails naming the
  header and both absolute paths; no file is modified; a clean design passes; nested
  filelists, variable forms, sibling trees, numbered instances that are not versions) and, in
  `tests/test_agent_contract.py`, `test_input_setup_always_escalates`,
  `test_no_loop_back_row_overrides_input_setup`, `test_failure_class_enum_lists_input_setup`,
  `test_rtl_design_checks_its_inputs_before_linting_them`,
  `test_rtl_skill_defines_the_input_check_and_aborted_run_rules`,
  `test_rtl_lint_gate_covers_an_aborted_run` and
  `test_rtl_flow_doc_and_knowledge_follow_the_agent`.

#### Changed

- **The lint row is split in four.** `design_input_check FAIL` and an aborted lint whose cause
  is in the input set, or is not attributed, escalate. An aborted lint goes to `rtl_coding`
  only for a parse error in RTL the run itself wrote, with `design_input_check` passing — as
  `tool_error`, never `functional`. The original row now says it applies to a completed rule
  check. **This departs from the letter of the issue's third acceptance criterion** ("never
  loops back to `rtl_coding`"): Verilator aborts on any syntax error, so the literal rule
  would turn every typo in freshly written RTL into a human escalation.
- **`pipeline-orchestrator`** escalates on a child's `input_setup` without opening a
  `fix_request` or re-dispatching.
- **`docs/RTL_Design_Flow.md`** stage list, diagram, loop-back table and system prompt.

### issue #112: the Verilator MCP server's lint mode could never run

#### Fixed

- **`mode: "lint"` handed `--lint-only` to a wrapper that expects a simulation binary.**
  `mcp-adapter.py` built `["--lint-only", …]` and passed it to the server's one `--wrapper`,
  `wrap-verilator-sim.sh`, which reported `sim binary not found or not executable: --lint-only`.
  Verilator was never invoked, so `rtl-design` `lint_check` and `soc-integration`
  `top_integration` had no working structured lint path and fell through to direct execution.
  Lint mode now runs `wrap-verilator-lint.sh` from the same directory as the configured
  wrapper, so an MCP config pasted before this change keeps working unedited.
- **The adapter raised on a wrapper without the executable bit.** `PermissionError` was not
  caught, which ends the server loop. It now returns `FAIL` with a `chmod +x` hint — relevant
  here because an existing install ran `chmod +x` before the ninth wrapper existed.
- **`rtl-design` and `soc-integration` named the sim wrapper as their lint wrapper**, and the
  `mcp-verilator.json` description promised lint counts the wrapper could not produce.

#### Added

- **`plugins/infrastructure/tools/wrap-verilator-lint.sh`.** Runs `verilator --lint-only`
  (added unless already given) and counts `%Error` and `%Warning-<CODE>` lines into
  `error_count`, `warning_count` and `warnings_by_code`. Verilator's closing
  `%Error: Exiting due to N …` line is not counted as a finding; it is recorded as
  `exited_on: "errors" | "warnings"`, because Verilator exits non-zero on warnings unless
  `-Wno-fatal` is passed and a warnings-only run must not read as one error.
- **Evidence for a clean lint.** A clean `verilator --lint-only` run prints nothing, and exit 0
  with empty output is not a pass under the Reporting Contract. The wrapper reports `PASS` /
  `verified: true` only when at least one argument names a design file that exists; a
  `--version` run, or a run whose input files are all missing, is `WARN` / `verified: false`.
- **Tests** `tests/test_wrappers.py::test_lint_*` (clean, warning, error, warnings-fatal,
  `--version`, missing input, missing tool) and
  `tests/test_mcp_adapter.py::test_lint_mode_end_to_end_*`, which drive `mode: "lint"` through
  the real wrappers with a fake `verilator` on `PATH`.
  `tests/test_wrappers.py::test_every_wrapper_script_is_exercised_here` fails if a wrapper is
  added without tests.

#### Changed

- **Wrapper count 8 → 9** in the infrastructure skill (`wrapper_deployment`,
  `environment_validation`, sign-off checklist) and agent. MCP target stays 10: the lint wrapper
  is reached through the existing `verilator` server.
  **Test** `tests/test_agent_contract.py::test_stated_wrapper_count_matches_the_tools_directory`
  compares every stated count with the `wrap-*.sh` files on disk.

### issue #95: the wrapper smoke test could not tell a working `wrap-verilator-sim.sh` from a mis-invoked one

#### Fixed

- **`wrap-verilator-sim.sh --version` reported a missing simulation binary.** `wrapper_deployment`
  rule 4 smoke-tests every wrapper with `--version` or `--help`, but this wrapper's first
  argument is the binary to run, so the flag was taken as a path and the result was the same
  `FAIL` a broken wrapper gives. The wrapper now answers `--version`, `--help` and `-h` itself
  with `WARN` / `verified: false` and its usage — what the other wrappers return on a
  `--version` run — and a path that is not an executable still fails. Rule 4 says so.
  **Tests** `tests/test_wrappers.py::test_verilator_sim_answers_version_and_help_itself`,
  `::test_verilator_sim_still_fails_on_a_missing_binary` and
  `tests/test_agent_contract.py::test_smoke_test_rule_covers_the_wrapper_that_takes_a_binary`.

### follow-up to #107: a loop-back cap bounded retries but not whether they converged

#### Added

- **Stage Gating and Escalation item 7, "A retry must make measurable progress toward the same
  target"**, synced into the 15 orchestrators that carry Stage Gating (all except
  `pipeline-orchestrator`, whose divergence check covers the cross-domain case) and, in one
  line, into the Codex/Gemini/Copilot headers. A cap says how many retries a failure gets; it
  says nothing about a retry that made the result worse, changed nothing, or passed by changing
  what was being checked. A rule against those existed only in the RTL Lint Gate (#111) and as
  domain rules in `verification`, `formal` and `dft` (#113). `architecture`, `synthesis`, `sta`,
  `pd`, `compiler`, `firmware` and `infrastructure` had none, and three rows — `fpga`
  `sw_validation` (two) and `sta` `path_analysis` — are marked `unlimited`, so nothing stopped
  them at all. After every loop-back iteration the stage now compares its measured result with
  the previous one:
  - **regression** — restore the previous artifact; the iteration still counts;
  - **no progress** — two consecutive iterations with the same result: escalate without
    spending the rest of the cap;
  - **moved target** — a pass obtained by relaxing a constraint, adding a waiver or exception,
    weakening a check, or changing behaviour to silence a tool is not a pass. A target may
    change only when the target was wrong, with its source cited and recorded; a target another
    domain owns is never the stage's to change.
- **Explicit precedence over a row's remaining iterations.** A Loop-Back Rules row sets the most
  attempts a failure may have, not a number that must be spent. The "fault is upstream" rule
  was inert in #86 and #102 for want of exactly this sentence; the Failure Classification
  section now says items 4 and 7 stop a loop on evidence, whatever the row still allows.
- **An early stop records the observed `failure_class`, not `resource_limit`** — the cap was
  not reached. Same pattern as item 4, so no enum or schema change.
- **Test** `tests/test_agent_contract.py::test_progress_guard_present_in_stage_gating`, so the
  item's load-bearing clauses cannot be trimmed back out of the canonical block.

#### Changed

- **RTL Lint Gate item 6 is now the RTL instance of item 7** instead of a separate statement of
  the same guard, and no longer routes "no progress" through the cap-exhausted procedure
  (item 3), which would have recorded `resource_limit`.

### follow-up to #107: `dft`, `verification` and `formal` had no coding rules and no hand-off from RTL

Issue #107 left these three as a separate decision. None writes synthesisable RTL, so none gets the
RTL Lint Gate, but each writes or audits code and each consumes what RTL leaves unproven.

#### Fixed

- **The `formal` skill told the reader to "fix RTL → re-run FPV"** while its agent says to
  write a `fix_request` and never retry locally. An IDE that loads skills without agents got
  only the skill, so formal edited RTL itself with no lint rules behind it. `cex_analysis` and
  the `fpv_run` result table now hand an RTL bug to the RTL flow.
- **`dft` retried scan insertion on errors insertion cannot repair.** The single
  `scan_insertion FAIL (DRC errors > 0) → scan_insertion (max 3×)` row covered a generated
  clock or an uncontrollable async reset in the incoming design, which three more insertion
  runs do not change — the unwinnable loop-back of #86 and #102. The row is split: errors
  insertion can repair are retried, errors caused by the design escalate to the RTL flow.
- **`rtl-design` never said testbenches are out of scope.** The exemption lived only in the
  agents' RTL Lint Gate, and the Copilot adapter applies the skill to every `**/*.sv`.
- **A formal property documented as "assumed correct" counted as a result.** It is now
  recorded as `UNVERIFIED`, does not count toward PROVEN, and blocks sign-off at P0.

#### Added

- **RTL → verification/formal hand-off, `design_state.rtl.unverified[]`.** `rtl-design` already
  labelled conclusions no tool proved `UNVERIFIED`, but the label was where the claim stopped.
  `rtl_signoff` now outputs the list (`{module, category, claim}`, including one entry per FSM
  that relies on a recovery assertion), the orchestrator writes it to `design_state`, and
  `formal` `property_planning` and `verification` `test_planning` must map every entry to a
  property, a test, or a stated reason. An absent key means "not reported", not "nothing to
  check".
- **`suspected_rtl.basis` (`traced | hypothesis`)** on `fix_request`, optional and
  schema-compatible. The RTL orchestrator routes straight to `suspected_rtl`; a location
  guessed from a symptom was indistinguishable from one followed in a waveform. A `hypothesis`
  or absent `basis` is now confirmed before any edit.
- **`verification`: testbench coding rules** (`default_nettype none`, named DUT connections,
  typed parameters and the signed-literal trap in scoreboard comparisons, `!==` so an X is a
  mismatch), the ready/valid contract for drivers and protocol assertions, the corner cases a
  directed test rarely reaches, boundary parameter values, and a symptom table for DUT-versus-
  testbench triage.
- **`formal`: a table of property targets lint cannot prove** (ready/valid, FSM reachability,
  exit and illegal-state recovery, arbiter, FIFO, arithmetic range, reset values, deadlock),
  and a rule to prove at boundary parameter values.
- **`dft`: a scan-readiness audit at `dft_architecture`**, so a scan blocker is found before
  insertion instead of at Scan DRC, and a rule that DFT logic delivered as RTL follows the
  `rtl-design` coding rules. `rtl-design` gains the matching **Scan Readiness** rules for the
  constructs only the RTL flow can fix.
- **A "do not pass by weakening the check" rule in each domain**: no loosened scoreboard or
  waived assertion (`verification`), no assumption that excludes legal stimulus (`formal`), no
  flops excluded from scan to clear a DRC error (`dft`).
- **Tests** in `tests/test_agent_contract.py`:
  `::test_formal_skill_hands_rtl_bugs_to_the_rtl_flow`,
  `::test_scan_drc_design_fault_escalates_instead_of_retrying_insertion`,
  `::test_rtl_unverified_handoff_has_a_producer_and_consumers`,
  `::test_suspected_rtl_schema_carries_basis` and `::test_rtl_design_scopes_out_testbenches`.

Most of the transferred content comes from `hdl-rtl-skill`'s review checklists, self-critique
and debug workflow. Two rules are additions of this change, not transfers: comparing with
`!==`, and restoring `` `default_nettype wire `` at the end of a testbench file.

### issue #107: `rtl-design` rules contradicted safe FSM recovery, and slang lint could not see latches

#### Fixed

- **Synthesis Safety rule 3 mandated `unique case`** in place of `casez`/`casex`, which cannot
  coexist with the `default` recovery arm an FSM needs: `unique` asserts the illegal state
  cannot occur, `default` exists to recover when it does, and slang flags the pair
  (`-Wcase-redundant-default`). The rule now forbids `casex`, unjustified `casez` and
  `full_case`/`parallel_case` — its real intent — and a new rule 7 states the FSM policy: plain
  `case` + `default` to a recovery state by default, or `unique case` without `default` plus a
  recovery assertion, never both.
- **Synthesis Safety rule 2 forbade every `initial` block in ASIC RTL**, including the
  elaboration-time parameter assertion that stops an illegal configuration (a gray-coded FIFO
  at depth 12) from building broken logic. Guarded assertions (`initial` + `$fatal` inside
  `// synthesis translate_off` / `translate_on`) are now the one exception.
- **The skill and orchestrator named slang with no invocation, and the command in
  `memory/rtl-design/knowledge.md` lacked `-Weverything`.** `lint_check` puts latches and multiply-driven signals at ERROR level, but
  `slang --lint-only` skips elaboration and drops both diagnostics, so a latch reports as clean;
  `-Wall` is not a slang option at all. The skill, the orchestrator and the knowledge seed now
  give `slang -Weverything --ignore-unknown-modules` and forbid `--lint-only`. Both slang
  behaviours are taken from the transcripts in #107 and from `hdl-rtl-skill`'s generated
  `hooks/slang-warnings.txt`; they were not re-run for this change.
- **`hls` `rtl_qc` applied "the same rules as the rtl-design skill" to generated RTL**, naming
  and style included, which a generator will not follow. It now lints for correctness only and
  states that its latch check needs slang full elaboration.
- **A `fix_request` could be closed `fixed` without the fix being linted.** `rtl-design`
  Behaviour Rule 10 now requires `lint_check` to pass first and the result to be recorded in
  `rtl_response.diff_summary`; `pipeline-orchestrator` `await_completion` says how to treat a
  fix that arrives without one.

#### Added

- **New shared section `## RTL Lint Gate`**, synced into the five orchestrators that write,
  modify or generate RTL (`rtl-design`, `fpga`, `soc`, `memory-ip`, `hls`). Only `rtl-design`
  loads the `rtl-design` skill, so the other four had a "lint clean" QoR line and no rules
  behind it. The gate covers slang invocation, filelist context, stubbed modules, evidence
  tiers (tool-proven vs `UNVERIFIED`), and three guards on auto-fixes: regression, no progress,
  and intent drift.
- **`rtl-design` `lint_check` rules 6–11** carry the same rules for IDEs that load skills
  without agents, plus a severity mapping (`BLOCKER`/`HIGH` → ERROR, `MEDIUM` → WARNING) so
  `lint_waivers.csv` keeps working with tools that report their own levels.
- **Naming precedence** in `rtl-design`: the suite's conventions are the project standard for
  new RTL, an existing file's conventions win when modifying it, and `_i`/`_o` is permitted but
  not required. Defaults are unchanged.
- **Per-domain RTL rules**: `fpga` `rtl_adaptation` (re-lint after loop-back edits, `initial`
  only in FPGA-only code, vendor primitives are stubs), `soc` `top_integration` (named ports,
  lint in full-filelist context, black-boxed IP is a stub), `memory-ip` (wrapper RTL follows
  the RTL rules; the behavioural model is simulation-only and exempt).
- **`hdl-rtl-skill` as an optional companion**, not a dependency. It is Claude-Code-only and
  installs by symlink plus a hand-pasted hook, so depending on it would leave the Copilot,
  Gemini, OpenCode and Codex adapters with nothing. The rules above are absorbed here; its
  `rtl-lint` runner, templates and catalogue are used when present and skipped silently when
  not.
- **Tests** `tests/test_agent_contract.py::test_slang_is_never_invoked_with_lint_only_or_wall`,
  `::test_rtl_lint_gate_present_in_rtl_authoring_agents` and
  `::test_rtl_design_rules_do_not_contradict_safe_fsm_recovery`, so the slang flags, the gate's
  load-bearing clauses and the two amended rules cannot regress.

### issue #76: no orchestrator had guidance for jobs that outlive a turn

#### Added

- **New shared section `## Long-Running Jobs`**, synced into all 16 orchestrators and the
  Codex/Gemini/Copilot headers by `tools/sync_agent_sections.py`. Before this, only
  `physical-design-orchestrator` said anything about jobs that outlive a turn (which files to
  read after an ORFS/LibreLane flow finishes), and nothing anywhere covered background
  execution, polling cadence, telling a slow job from a hung one, or handing off a job that will
  outlast the turn budget. Measured cost: `firmware-orchestrator` spent ~250k tokens busy-waiting
  on its own background build, never finished verification, and shipped a failing suite — while
  its own sign-off criteria demand a 24-hour stress test, the longest job in the family. A second
  measured case: a Verilated SoC model compiled for ~20 minutes with a completely static log
  while `cc1plus` sat at 99.9% CPU, so log silence had to be named explicitly as a normal state,
  not evidence of a hang. The new section: background the job and record its id/log; check at an
  interval matched to the job, not a tight loop; confirm liveness before calling a quiet log
  hung; stop and hand off (job id, log, invocation, remaining stages) if the job will outlive the
  turn budget; and never report a result from a job you have not read. Deliberately does **not**
  raise any orchestrator's `maxTurns` — more turns without a wait protocol just buys a longer
  stall; the protocol is the fix.
- **Test** `tests/test_agent_contract.py::test_long_running_jobs_guidance_present`, so the
  section's load-bearing clauses cannot be trimmed back out of the canonical block.

### issue #102: `lec_run` looped back to a stage that cannot fix a netlist

#### Fixed

- **`formal-orchestrator`'s `lec_run: unmatched points` row retried `lec_run` itself** on a
  netlist mismatch, but `lec_run` only compares the RTL/golden model against a netlist produced
  by synthesis — it never regenerates either side. Each retry re-ran the same comparison against
  the same unchanged netlist and reproduced the identical mismatch, spending all 3 permitted
  iterations before escalating on an input nothing in the retry loop could change. Same defect
  class, and same shared precedence rule, as #86 (fixed for `infrastructure-orchestrator`): the
  Stage Gating block already says a stage must stop looping and hand back when the fault is in
  an upstream artifact it does not own, but the row granted three iterations anyway, and a row
  wins over that rule where the two disagree. The row now escalates immediately, naming the
  netlist mismatch and that synthesis — not `lec_run` — must produce the fix.

#### Added

- **Test** `tests/test_agent_contract.py::test_lec_mismatch_escalates_instead_of_looping_back_to_lec_run`,
  so the row cannot regress back into looping to `lec_run`.

### issue #94: a loop-back FAIL had no `decision` value of its own

#### Fixed

- **A stage that FAILed and looped back was recorded as `decision: "proceed"`.** The
  `history[]` schema's `decision` enum (`proceed | escalate | abandoned | await_approval`)
  had no value for the commonest non-terminal outcome: the stage FAILed, and a Loop-Back
  Rules row sent the run to another stage to retry. Behaviour Rule 6 requires one entry per
  completed stage including failing ones, so every such entry had to pick the closest
  existing value — `proceed`, the one that means the opposite of what happened. Measured on a
  real host: `environment_validation` FAILed twice on critical tools MISSING and looped back
  to `tool_installation` each time, and both were written as `decision: "proceed"`.
  `design_state.json`'s `history[]` is the cross-orchestrator hand-off the
  pipeline-orchestrator reads to decide whether to retry, loop across domains, or escalate —
  a FAIL filed as `proceed` is indistinguishable there from a clean PASS. Added `loop_back` to
  the `decision` enum in all 15 domain orchestrators. `plugins/meta/agents/pipeline-orchestrator.md`
  keeps its narrower `proceed | escalate` enum, with a note explaining why: its own history
  entry is written only at the two terminal branches of `signoff_or_escalate`, never at the
  internal loop back inside `check_iteration_cap`.
- **`tools/agent_shared_sections.md`'s `failure-classification` block** now states when to
  write `decision: "loop_back"` instead of `"proceed"`, synced into all 15 agents via
  `tools/sync_agent_sections.py`.

#### Added

- **Test** `tests/test_agent_contract.py::test_decision_enum_lists_loop_back_for_agents_with_loop_back_rules`,
  parametrized over every agent with a `## Loop-Back Rules` section, so a new loop-back row
  cannot be added to an orchestrator whose `decision` enum omits the value it needs to record.

### issue #98: module version selection

#### Fixed

- **"Latest version" was selected by sorting version strings as text**, in two rules — `tool_discovery` rule 2 Step A c and `module_discovery` rule 9 — both saying "highest semver/lexicographic" as though the two orderings agree. Measured on the reference host, a 13-version Python tree spanning 3.6.x–3.14.x has newest `3.14.6` and lexicographic maximum `3.9.7`, the **fourth-oldest**, because `"9" > "1"` at the second segment. Step A runs *before* the PATH check and wins over it, so the stage replaced the host's `3.12.2` interpreter with an older module one and kept it loaded for all five remaining stages; `load-modules.sh` recorded the same wrong choice per tool with the newest version commented out as an "alternative". Selection is now specified once, in a new `#### Module version selection` rule that both call sites defer to.
- **The module system's own default was being discarded.** `module avail` annotates it — `klayout/adi/0.27.11 (adi default)` — and the entry-format rule added by #87 said to take the version "after stripping any trailing `(...)` annotation", so the site's answer to "which version" was present in the parsed data and thrown away as noise. Measured: **372 of 3813** listing entries carry that annotation. It is now captured, and the annotated default outranks anything this stage computes.
- **Non-release builds could be selected as "latest".** The trees carry `3.12.2_test`, `3.6.2-debug`, `5.24-dev` and similar alongside releases. A version with any segment equal to `dev`, `test`, `debug`, `rc`, `alpha`, `beta`, `snapshot` or `nightly` is now excluded from an automatic choice while a release exists — it stays in `versions_available`, since a user may want one. The marker list is deliberately short: a site revision tag like `3.12.2.R10`, or a patch letter like `3.9.7n`, is a release and is ordered by the comparator.

#### Changed

- **The result is "the version this host should use", not "the newest".** Where the module system marks a default, that default wins, and a site default is commonly an older qualified build — measured on the reference host, the annotated default differs from the newest available for every tool checked, and is several versions behind for some. That is deliberate and the rule says so, so the wording no longer promises newest.
- **`module-status.json` records `selected`, `selected_basis` (`site_default | highest_release | highest_prerelease`) and `candidates`** per tool, so a wrong pick is visible in the artifact rather than only in the loaded environment. `highest_prerelease` should be rare and is the value worth noticing.
- **`load-modules.sh`'s selected line states the basis** — `# selected: <basis>; alternatives: <versions>`, replacing `# latest; alternatives: …` — and the Stage Output Summary prints the basis and candidate count per tool.
- **`memory/infrastructure/knowledge.md`**'s quirk entry described the behaviour as lexicographic with "pin the intended module explicitly" as the mitigation. Rewritten: pinning is now only for where the site default is wrong for a particular flow, not the routine workaround it was when selection was a plain sort.

#### Added

- **Test** `tests/test_agent_contract.py::test_module_version_selection_is_specified`, four assertions, each mutation-checked: no call site may sort lexicographically (the word survives only inside the rule, which cites it as the defect); the rule exists once and both call sites defer to it; the site default is first in the selection order and every non-release marker is named; and the three selection fields are in the schema.

The comparator's specification was corrected during implementation by executing it against the measured set. A clause ranking an extra *non-numeric* segment lower — justified by `5.24` > `5.24-dev` — gave `3.12.2.R10` < `3.12.2`, which is wrong. Its motivating case is already handled by the non-release exclusion, so inside the release pool the only remaining extras are post-release revision tags, for which longer genuinely is newer. The tie-break is now simply "more segments ranks higher", which also reduces the comparator to a plain tuple comparison.

### issues #91, #90: one sentence, two defects in `environment_validation` rule 2

#### Fixed

- **`tool-manifest.json` had five references, no schema and no creator** (#91). This is a regression, not an omission: `git log -S 'tool-manifest'` returns two commits, and the second (`f1124c5`, "Added modulefile support for infrastructure orchestrator") deleted both the rule that wrote the file and the Output Required line that described it — `6. Write tool-manifest.json reflecting confirmed tool state after user runs the script` and `tool-manifest.json — final confirmed tool list after installation` — while rewriting the reader into today's rule 2 and keeping the comparison. The surviving references all treated the file as pre-existing ("compare against", "written", "**Updated**"), so two independent runs invented two incompatible shapes to satisfy the sign-off checklist and nothing downstream could rely on it. The file now has a schema and a named creator.
- **Rule 2 compared against that same stage's own output** (#91), so on any run there was nothing to compare against. The baseline is now `tool-status.json` — written by `tool_discovery`, updated in place by `module_discovery`, and the only tool record that exists when the rule runs. The rule also states that it never compares against its own output, and that a disagreement is a WARN rather than a status downgrade: the stage stays read-only on `tool-status.json`, which six of its nine rules already were.
- **Rule 2 claimed to use "the same Python-aware detection as `tool_discovery` rules 2–3" and specified detection that was not the same** (#90). Rule 3 gives `cocotb` and `uv` a fallback chain — try `$PYTHON_BIN_DIR/<tool>`, then fall back to PATH — and for `python_env.type == "system"` uses PATH only, never constructing a `$PYTHON_BIN_DIR` probe. Rule 2 dropped the fallback and forbade it, diverging two ways per tool: it dropped a fallback rule 3 grants, and on a system-Python host it probed a path rule 3 never builds. `openlane` never diverged — rule 3 has no fallback for it — and is unchanged. Rule 2 now performs rule 3's detection exactly, so the claim is true rather than aspirational.

#### Changed

- **`tool-manifest.json` is a validation receipt, not a tool list.** A tool-keyed manifest would restate every per-tool field `tool-status.json` already carries (`tool`, `command`, `status`, `version`, `path`, `role`, `dialect`, `module_names`, `versions_available`) plus `python_env` — and `module_discovery` already sets the precedent that a later stage updates that file in place rather than forking a parallel copy. Restating them is how the two invented shapes happened. Walking all nine rules, what this stage establishes that `tool-status.json` cannot express is exactly five things, and they are the schema: `python_env` **liveness** (the recorded module may no longer be loaded, the recorded `exec` may no longer match), wrapper executable bits, MCP artifact presence, the computed dialect-conflict set with its members rather than just rule 7's count, and the sign-off verdict. `tool_status_source` names the file it references instead of copying.
- **The deleted `tool_installation` rule 6 is deliberately not restored.** Its semantics were a post-install re-survey, which depended on that stage running the install and emitting one combined `install-missing-tools.sh`. It now never executes anything and emits one script per tool, so restoring the rule would recreate a contract the flow no longer has.
- **`docs/MASTER_INDEX.md`**'s infrastructure row listed `tool-manifest.json` as the flow's only artifact; it now also names `tool-status.json` and `module-status.json`, which are the files anything downstream actually reads.

#### Added

- **A WARN for the hazard the strict check was reaching for.** Where a package resolves via the PATH fallback while `python_env.type` is `custom` or `module`, the stage warns that the tool resolved outside the active Python environment's bin dir and may target a different interpreter than `python_env.exec` — never for `system`, where PATH *is* the active environment. It is recorded as `python_packages[].resolved_via` in the manifest, so it is auditable after the run rather than print-only. The issue proposed this *or* mirroring the chain; they are complementary, and the repo shows why the WARN cannot carry the issue's original justification: there is **no** wrapper or MCP config referencing `PYTHON_BIN_DIR`, `uv`, `cocotb-config` or `openlane` anywhere — all 8 wrappers resolve via bare `command -v` on PATH, and the downstream domains invoke bare commands — so "a wrapper invoking it via `PYTHON_BIN_DIR` will not find it" describes a consumer that does not exist. The real hazard is interpreter mismatch, and it is common: `tool_installation` prefers the standalone astral.sh installer for `uv`, which installs outside `$PYTHON_BIN_DIR`. Measured on the reference host, `python_env.type` is `custom`, `$PYTHON_BIN_DIR` holds no `uv`, and `uv` is on PATH under a different prefix — so the old rule reported absent what `tool_discovery` had recorded `FOUND`, and the new rule reports `FOUND` with `resolved_via: "path"` plus this WARN.
- **Test** `tests/test_agent_contract.py::test_environment_validation_artifacts_are_defined`, four assertions, each mutation-checked: every `.json` artifact a stage promises on its Output Required bullet list must be defined and carry a schema (this is the assertion that would have caught `f1124c5`); no rule may compare against an artifact its own stage produces, matched on collapsed text with a negation window so a sentence *forbidding* the comparison is not itself a violation; rule 2 may not forbid a PATH fallback that rule 3 performs; and the manifest may not restate per-tool `tool-status.json` fields.

Not included, deferred: #104 (`environment_validation` and `tool_installation` have no QoR section, and `dialect_conflicts` is declared by a stage that cannot compute it) stays separate — it would only couple to this change if the manifest had been deleted and its facts moved into the QoR object. One finding filed separately rather than fixed here: `docs/MASTER_INDEX.md` points at `docs/Infrastructure_Setup_Flow.md`, which does not exist.

### issues #92, #86: critical-path tools keyed by command, and an unwinnable loop-back removed

#### Fixed

- **`environment_validation`'s FAIL gate could not see the tool it gates on** (#92). Three rules named the critical-path set by product — `(Yosys, Verilator, OpenROAD, OpenSTA)` — while `tool-status.json` keys entries by command, and OpenSTA's command is `sta`. A run matching `"OpenSTA"` finds no entry and concludes *the tool is absent from the table*, not *the tool is missing*: a silent pass on a sign-off gate. The set is now defined once, by command, at the top of `environment_validation`'s Domain Rules, and the three rules carry `` (`yosys`, `verilator`, `openroad`, `sta`) ``. Defining it once rather than correcting three copies is the point — the third copy was added two commits ago by the #87 fix, which is how a two-site defect became a three-site one.
- **`tool` was never defined.** The root cause under #92: `tool-status.json`'s schema is `{ "tool": "", "command": "", … }` and no prose anywhere in the repo said what `tool` holds. The convention was inferable only from the sibling artifact, whose schema says `"tool": "<command>"`, and from the module-mapping table's "Tool command" column heading. Both fields are now stated to hold the command, with the explicit warning that a rule naming a product cannot find its entry wherever the two differ, and that "no entry found" is not the same answer as "tool missing". Scoped to the two status artifacts, because the Wrapper JSON Output Schema deliberately uses a wrapper *label* (`"tool": "<tool-name>"` — `opensta`, `verilator-sim`) to say which wrapper produced a record rather than to name an entry to match; the note says so, so the wrappers are not "corrected" to emit commands.
- **Formality's module-mapping row was keyed on its legacy command** (#92, same defect class, worse consequence). #82 established `fm_shell` as the primary command and `formality` as the legacy GUI alternate, but the mapping row stayed keyed `formality` and the orchestrator's Proprietary table still named `formality` as the command. On a host where Formality is installed as `fm_shell`, `module_discovery` rules 7–8 look for an entry keyed `formality`, find none, and silently skip the module upgrade — losing a tool rather than merely requiring an inference. The row is now keyed `fm_shell` and still *matches* `formality` and `synopsys/formality`, since sites name modules after the product. All seven proprietary primaries were cross-checked against the mapping table; Formality was the only mismatch.
- **`environment_validation FAIL (critical tool MISSING) → tool_installation (max 2×)` could never succeed** (#86). `tool_installation` only generates `install-<toolname>.sh` and never executes it, and it regenerates scripts only for tools already `MISSING` — so nothing on the loop-back path can change a status. The cap was spent on two identical checks against unchanged inputs before escalating anyway, on every fresh workstation missing a critical tool, which is the case this orchestrator exists for. Worse than the issue argued: the shared precedence rule says the Loop-Back row wins over a mapped `escalate` while an iteration remains, so the orchestrator was not merely permitted to burn both iterations but *instructed* to. The row now escalates, naming the generated scripts, the re-run, and **why** retrying cannot help — the last clause being what stops the row from being "fixed" back into a loop later. This matches the two rows that already got it right, `python3 missing` and `critical tool MISSING_LOAD_MODULE`; `pending_approval` stays unset, since Stage Gating reserves it for gates.

#### Changed

- **`environment_validation` rule 5 now states the action, not only the verdict.** It said "FAIL" and nothing else; the recovery lived solely in the agent's Loop-Back table, so skill and agent each carried half the contract. It now carries the same escalation and the same reason.

#### Added

- **Test** `tests/test_agent_contract.py::test_critical_path_tools_are_keyed_by_command`, four assertions, each mutation-checked: no enumerated critical-path set may name a product (this is what would have caught the site #87 added); the four commands must appear as commands in the authoritative Open-Source list, so the set cannot drift from the table it keys against; no loop-back row may *target* `tool_installation` for a missing critical tool — matched on the row's target rather than its prose, since an escalation row may legitimately name the stage while explaining why looping to it cannot work; and every proprietary primary command must key a module-mapping row, which is the Formality guard and the one assertion that generalises past these two issues.

Not included, deferred. `failure_class` on loop-back rows stays with #93: strictly zero rows carry a `history[]` class today — the two apparent exceptions carry `fix_request` classes from a separate enum — so annotating one row would make infrastructure a third format before #93 chooses one for all 83. Three same-class findings are filed separately rather than widening this change: the identical unwinnable loop in `formal-orchestrator`'s `lec_run` row, the modulefile tool-var table keyed by product name (`LLVM` cannot match command `llvm-config`), and `environment_validation` having no QoR subsection at all. The product-name list in this file's own #87 entry is left as written — a changelog records what was written at the time, so the new test is scoped to `plugins/`.

### issue #87: module-system detection and listing provenance

#### Fixed

- **Every site whose `module` is not Environment Modules was recorded as `tclmod`.** Detection tested "`$MODULESHOME` is set **or** `modulecmd` exists in PATH" and the `module-status.json` enum offered only `tclmod | none`, so a host with `$MODULESHOME` set and no `modulecmd` — whose `module` is a site shell wrapper carrying its own path variable — had to be written as classic Environment Modules and hope a caveat was read. Detection now requires `modulecmd` for `tclmod`, records `custom` for `$MODULESHOME` without it, and carries the evidence in `module_system_detail`.
- **An empty `tools_via_modules` could not be told apart from a listing that never ran.** `module` is frequently a shell function, so it is absent from the non-interactive shell the orchestrator uses: measured, `bash -c 'module avail'` returns 127 on a host where the module system is plainly installed. Both verification runs for #82 and #85 wrote `module_system: "tclmod"` with `tools_via_modules: []`, and on that host `verilator`, `iverilog`, `klayout`, `vsim`, `innovus`, `pt_shell` and `formality` are available **only** via modules — so the mis-detection did not merely mislabel a field, it silently lost seven tools and the run then FAILed on critical tools that were installed. `module_listing` now records whether the listing was obtained at all, and the stage states that an empty list is evidence of nothing unless it reads `LISTED`.
- **The availability *test* and the availability *command* checked different things.** Recording `custom` is necessary but not sufficient: a genuine TCL install whose `modulecmd` is off PATH would still fail the listing. Classification from the environment is now a starting guess that a succeeding invocation **upgrades** — a listing via `$MODULESHOME/init/bash` proves `tclmod` even where `modulecmd` was never in PATH. The probe decides, not the env var.
- **`load-modules.sh`'s omission condition named the wrong field.** "Omitted when `module_system` is `"none"`" coincides with "nothing to put in it" only when module detection works, which is the defect above: both #82/#85 runs had `module_system: "tclmod"` with zero qualifying tools, so the literal rule did not authorise omitting the file and there was nothing to write. The condition is now "no tool qualifies", with `module_system: "none"` named as one case among others.
- **Mapping-table patterns were matched as arbitrary substrings.** Latent while detection was broken — with no listing, nothing could be mis-matched — and reachable the moment the listing works. Measured against a real 3812-entry listing, substring matching produced two classes of false positive: a module whose name merely *ends* with a mapped command (an optimisation tool named `...slang` matching `slang`), and one whose name or version string merely *contains* one (a verification tool whose version ends `_python2`, and a GUI tool bundle whose name contains `python3`, both matching `python3`). The second class is damaging, because `tool_discovery` Step A loads the *latest* matched Python module and keeps it loaded for the whole run, and the highest-sorting substring match was that GUI bundle rather than an interpreter. A pattern now matches only whole `/`-delimited tokens — one token, or a contiguous run for a pattern containing `/` — which drops both false positives and leaves the 12 genuine tools. One rule in the shared matching step rather than a patch per pattern.
- **Module entries were parsed as `<name>/<version>`.** Measured entries are `klayout/adi/0.29.0`, `verilator/adi/3.922` and `klayout/adi/0.27.11 (adi default)` — two or more segments plus an optional annotation — so the old rule recorded `adi` as the version. The version is now the last `/`-separated segment after stripping a trailing `(...)`, and the full entry string is kept in `module_names`.

#### Added

- **A module invocation ladder**, five rungs tried in order with the winning one recorded verbatim in `module_invocation`: the orchestrator's own shell; `modulecmd bash avail`; `$MODULESHOME/init/bash`; a site wrapper's `$MODULESHOME/module.sh`; the wrapper invoked directly. Rung 4 is the one that works on the reference host — `module` becomes a shell function and `module avail` exits 0 with 3813 entries in 159.5 s — which is what recovers the seven lost tools rather than only labelling the loss.
- **A rung succeeds only where it exits 0 *and* its output holds at least one entry-shaped line** — neither test alone, and a failed rung never means the host has no modules. Both halves are measured: rung 5 on the reference host exits 1 printing `Usage: [-n] subcommand [arguments ...]`, and that usage text itself contains `modulename/scope`, `modulename/version` and `modulename/scope/version`, so an output-shape test alone reads the failure as a successful listing of three modules named `modulename`. The converse — exit 0 with no listing — is the trap #82 already documented for version probes, where a broken install answers 0 whatever the vendor.
- **The timeout wraps the shell, not the command, and the budget is 300 s.** `timeout` execs a binary and cannot wrap a shell function: measured, `timeout 60 module avail` returns 127 with `timeout: failed to run command 'module'` on a host where the rung had just succeeded, so every rung runs as `timeout 300 bash -c '<rung>; module avail </dev/null 2>&1'`. 300 s rather than the 60 s used for version probes because the listing walks every modulefile tree — 159.5 s measured on a warm NFS cache, with `ls: cannot access ...` noise from stale paths along the way — and a short budget records a working module system as unprobeable. Stdin is always `/dev/null`: a wrapper that prompts would otherwise block the whole run with no output to diagnose.
- **A WARN taxonomy that keeps "no module system" distinct from "module system present but not listable"**, the second naming the classification, the evidence and the failure reason, and telling the user to source `$MODULESHOME/module.sh` (bash) or `module.csh` (tcsh) — both, because the probes all run under `bash -c` regardless of the user's login shell while a user re-running by hand may be in either. Where that second case coincides with a critical-path tool (Yosys, Verilator, OpenROAD, OpenSTA) still `MISSING`, the stage escalates with `failure_class: "tool_error"` instead of proceeding. Escalating at `module_discovery` is chosen over qualifying `environment_validation` rule 5 because this is the stage that holds the information: rule 5 would otherwise FAIL five stages later with a diagnosis ("Verilator MISSING") that is simply wrong.
- **QoR metric `module_listing_ok`**, and `module_system_detected` redefined as "`module_system` is not `"none"`" so a custom wrapper counts. `tools_found_via_modules: 0` is documented as meaningful only when `module_listing_ok` is true.
- **Test** `tests/test_agent_contract.py::test_module_system_records_a_custom_wrapper_and_a_listing_status`: the enum must admit `custom`, the orchestrator's memory-record copy of that enum must not drift from the skill's (nothing cross-checked the two before), the schema must carry `module_listing`, and the stage must keep stating that an empty `tools_via_modules` may mean the listing failed.

#### Changed

- **`tool_discovery`'s Python probe (Step A)** restated the env-var heuristic instead of using it, and its fall-through covered only "no module system is available" — leaving "present but not invocable" unhandled. It now defers to `module_discovery`'s detection rules and ladder, and falls through explicitly on `UNAVAILABLE`, noting that recovering a PATH interpreter here does not suppress the WARN `module_discovery` owes.
- **The stage output summary** hardcoded `Module system : Environment Modules 4.8.0 (TCL)`. It now prints the classification with its evidence plus a `Module listing` line naming the winning invocation, and prints the module-tool count as `not surveyed` rather than `0` when the ladder was exhausted.

Not included, deferred, both found while verifying this fix: lexicographic "latest version" selection, which on the reference host picks the fourth-oldest of thirteen Python modules and silently downgrades the interpreter the remaining five stages depend on, is now #98. `SKILL.md`'s two `module_system == "none"` guards before the "automatic module loading is unavailable" WARN stay as they are — the comparisons remain literally correct with the wider enum, but a TCL-classic modulefile is not consumed by a `custom` wrapper either, and `custom` is now the one value that reaches those lines without a warning — now #99.

### issue #85: retry_strategy mapping reachable by every orchestrator

#### Fixed

- **15 of 16 orchestrators derived `retry_strategy` from a table they could not read.** Behaviour Rule 6 told every domain orchestrator to "derive `retry_strategy` from `failure_class` via the mapping in the pipeline-orchestration skill", but none of them declared that skill — only the meta orchestrator, which owns it, did. The values written into `design_state.json`'s `history[]` were therefore each agent's own inference, which contradicts the Reporting Contract's rule against reporting from memory what should be read from source. Since `format_version` 1.5 requires every entry to carry a `retry_strategy` and the pipeline-orchestrator reads those values to choose retry, cross-domain loop, or escalation, per-run inference means silent drift in the cross-domain hand-off.

#### Changed

- **New shared section `failure-classification`**, synced into all 15 domain orchestrators by `tools/sync_agent_sections.py`: the 10-row `failure_class` → `retry_strategy` table plus what each of `regenerate`, `refine`, `escalate` and `none` means in practice. Behaviour Rule 6 now points at that table instead of an undeclared skill. Chosen over adding `chip-design-meta:pipeline-orchestration` to each agent's `skills:` list because that would load a 494-line orchestration skill into every domain agent for one table — and that skill carries pipeline-orchestrator-only rules, including the `pending_approval type: "escalation"` the Stage Gating block reserves for it, so handing it to domain agents invites the confusion that guard exists to prevent.

#### Added

- **`tests/test_agent_contract.py::test_retry_strategy_mapping_matches_the_authoritative_table`** — the mapping now exists in two places, and `sync_agent_sections.py --check` only compares agents against the shared file, never the shared file against the skill that owns the table. This test closes that gap.
- **`tests/test_agent_contract.py::test_retry_strategy_mapping_is_reachable_by_the_agent`** — an agent that writes `retry_strategy` must either carry the table or declare the skill holding it, and an agent that does not declare the skill may not refer to it. The second half caught a stale citation in `verification-orchestrator.md`, whose rule 6 named the mapping twice with different wording.

### issue #82: proprietary tool versions and dialect model

#### Added

- **`role` and `dialect` on every `tool-status.json` entry** (issue #82, sections A and B). `role` groups tools that do the same job (`rtl_simulator`, `synthesis`, `sta`, …); `dialect` names the command-line and source-language vocabulary a tool accepts (`synopsys`, `cadence`, `siemens`, `verilator`, …). Both are recorded for open-source and proprietary tools alike, and are `null` for a tool with no same-role peer — never an invented role, since a `null` cannot produce a false conflict. `module_discovery` preserves both unchanged.
- **License-free version probes for proprietary tools**, each measured on a real install (exit 0, named line present, 1–26 s, no license queue): `vcs -ID` (parse the `Compiler version` line only — the FLEXlm host ID it also prints is never written to `tool-status.json`), `xrun -version`, `dc_shell -version`, `pt_shell -version` and `fm_shell -version`. Questa and Innovus remain `UNVERIFIED` rather than given a guessed flag that could open an interactive shell or check out a license; in both cases the reference host's obstacle was the install, not the flag (`innovus` reports an expired build authorisation, `vsim` cannot load `libXext.so.6`).
- **Probe timeout is 60 s, not a short one**: a Cadence Common UI tool starts a full shell to answer `-version`. `genus -version` measured 26 s cold and 12 s warm, so a 10 s budget would record a working probe as unprobeable.
- **A probe that exits 0 without printing the documented line leaves `version` empty and WARNs.** Exit status does not reveal this and it is the common failure: `innovus -version` exits 0 on an expired build authorisation, `voltus -version` exits 0 on a broken platform install, and `vsim -version` exits 0 on a missing shared library — none print a version. The version is recorded only when the documented line was actually found.
- **Formality's primary command is `fm_shell`**; `formality` is the legacy GUI wrapper, absent from recent installs, and is now the alternate rather than the primary.
- **`environment_validation` dialect-conflict WARN**: where detected tools sharing a `role` hold two or more differing `dialect` values and at least one is `PROPRIETARY_ONLY`, the stage emits **one** WARN for that role listing every member — one per role, never one per pair, since a five-member role would otherwise produce ten warnings saying the same thing. `dialect_conflicts` counts roles. This is the one check that would have caught the reported failure — an Xcelium compile line run by VCS, which silently discarded 8 switches plus `+access+rwc` before hard-failing on Cadence-only source — at setup time rather than six stages downstream. The WARN is restricted to pairs involving a proprietary tool so it stays rare enough to be read; two open-source simulators are on nearly every host.
- **QoR metrics** `proprietary_versioned` and `dialect_conflicts`, in the skill and in the orchestrator's stage-output block.
- **Test** `tests/test_agent_contract.py::test_proprietary_tools_carry_role_and_dialect`: fails if a proprietary tool is added without a role or dialect, if a probe marked verified loses its command, or if the `tool_discovery` output schema stops carrying both fields.

#### Changed

- **`tool_discovery` rule 6** captured a version for `FOUND` tools only. Proprietary tools are recorded `PROPRIETARY_ONLY`, never `FOUND`, so the rule never applied to them and the schema's `version` field was structurally always empty for that class. It now covers every tool found in PATH, including `PROPRIETARY_ONLY` tools with a verified probe.
- **Infrastructure memory** `key_metrics.tool_versions` was populated from `FOUND` entries only; it now takes every entry with a non-empty `version` (`FOUND`, `FOUND_PREFER_MODULE`, `PROPRIETARY_ONLY`), so a later session can scope a vendor-option lookup to the exact build in use.

Not included, deferred: the opt-in simulator invocation smoke test (#82 section C, now #88) and the proprietary compile wrappers (section D, now #89). Wrapper count stays 8; MCP target stays 10. Extending the table past the original seven tools — and confirming the probe flags for Questa and Innovus, which this host could not verify — is tracked in #84.

### feat/reporting-contract branch

#### Added

- **All 16 orchestrators**: new `## Reporting Contract` section (issues #75, #78), synced from `tools/agent_shared_sections.md`. Sign-off criteria were declarative properties with no rule that they be observed rather than asserted. The contract requires: run every named gate and quote its exact output; never report a gate as passing that was not run this session (report it NOT RUN, and why); exit 0 with empty or unparsable output is not a pass; re-read the deliverable list before finishing; separate measured values from inference; verify the provenance of any generated artifact a test consumes, in every environment that will run the test; and set `signoff` / `signoff_achieved` true only when every criterion is measured-PASS.
- **Codex, Gemini and Copilot headers**: five condensed lines of the contract added to `## Verification and Reporting`.
- **Wrapper JSON `verified` field**: `true` when `status` rests on a result parsed from the output or on a failure; `false` when the tool exited 0 without a recognisable result, or did not run. Documented in the infrastructure skill's wrapper schema.
- **Tests**: `tests/test_wrappers.py` runs each real wrapper through bash against a fake tool (skipped on Windows unless `RUN_WRAPPER_TESTS=1`); `tests/test_mcp_adapter.py` covers how the adapter interprets wrapper output.

#### Changed

- **Behaviour change — all 8 EDA wrappers no longer report `PASS` without evidence.** Status was computed from the exit code and ERROR/WARNING lines alone, so a tool that exited 0 and printed nothing the wrapper recognised was a `PASS`. A wrapper now needs a result it parsed from the output; otherwise it reports `WARN` with `verified: false` and says so in the first warning. Evidence is the set of fields each wrapper already extracted — no new log markers. A quiet run (`yosys -q`, a `--version` smoke test) that returned `PASS` now returns `WARN`. The exit code is still propagated unchanged.
  - `wrap-verilator-sim.sh`: `PASS` requires `TEST PASSED`. An ERROR line with exit 0 gives `WARN`, not `FAIL`, since simulation logs print lines such as "Error count: 0".
  - `wrap-klayout.sh`: a report that parses with no categories is a clean run; with no report and no count in the log, `drc_total` is `null` rather than `0`.
- **Behaviour change — `mcp-adapter.py`**: with exit 0, empty wrapper output was `PASS` and non-JSON output was `WARN`; JSON without a valid `status` was passed through. All three are now `FAIL` with `verified: false`, because the wrapper contract is to emit JSON on every run. Valid wrapper JSON is passed through unchanged. `isError` stays tied to `status == "FAIL"`.
- **`mcp-session-adapter.py`**: `query_drc` returns `drc_total: null`, not `0`, when no count could be parsed.

### feat/shared-orchestrator-guards branch

#### Added

- **Shared orchestrator sections, synced from one source** (issue #77). `tools/agent_shared_sections.md` holds the text every orchestrator carries word for word; `tools/sync_agent_sections.py` writes it into each target between `BEGIN SHARED` / `END SHARED` marker comments. `--check` reports drift and runs in CI, `--list` prints which block goes where. The script preserves each file's line endings, so a CRLF working tree and LF CI agree. Tests in `tests/test_sync_agent_sections.py`.
- **15 orchestrators**: new `## Stage Gating and Escalation` section — read the tool's result before assigning a stage status; never proceed past a FAIL without applying the loop-back rule; on an exhausted loop cap, stop and escalate with state and root cause; when the fault is in an upstream artifact, stop looping and hand back. These guards previously existed in one or two orchestrators each (`pd`, `rtl-design`, `memory-ip`, `architecture`, `infrastructure`); ten domain orchestrators had no rule at all for an exhausted loop cap. `pipeline-orchestrator` is excluded: it dispatches rather than runs stages and owns `pending_approval` type `escalation`.
- **`compiler` and `firmware` orchestrators**: new `### MCP Preference` section. No MCP server or wrapper exists for their toolchains, so it prescribes direct execution with output captured to a log file rather than the MCP → wrapper → direct tier list the EDA domains carry.
- **Codex, Gemini and Copilot headers**: new `## Verification and Reporting` section with the condensed guards. Copilot and Codex installs receive skills only, never agent files.
- **`.gitattributes`**: `* text=auto`, and `*.sh text eol=lf` so shell scripts are runnable from a Windows checkout.

#### Changed

- **`pending_approval` ownership made consistent.** The pipeline skill allowed domain orchestrators only `type: "checkpoint"` while also requiring them to set `type: "constraint_gap"`, and a sentence in 15 orchestrators implied they set `pending_approval` on any escalation. Domain orchestrators now set it only at their two gates (checkpoint, constraint validation); an escalation for an exhausted loop cap or an upstream fault is recorded in the terminal `history[]` entry, whose `reason` carries the `failure_class` and what the user must supply. `type: "escalation"` stays reserved for `pipeline-orchestrator`. No schema change.
- **Existing one-off guards** in `pd`, `architecture`, `infrastructure`, `rtl-design` and `memory-ip` keep their rule numbers and now point at the shared section.
- **`validate.yml`**: agents must contain `## Behaviour Rules` (the anchor for the shared sections); new step runs `tools/sync_agent_sections.py --check`.
- **`CONTRIBUTING.md`**: documents the sync step, corrects the file paths in the "Adding a New Skill" steps and the local validation snippet (both referred to a root `skills/` directory that does not exist), and corrects the count rule (skills may exceed agents).
- Stale counts corrected in `CONTRIBUTING.md`, `docs/MASTER_INDEX.md`, `memory/README.md` and `FUTURE_WORK.md`.

### fix/signoff-achieved-template branch

#### Fixed

- **13 orchestrators**: the `experiences.jsonl` template showed `"signoff_achieved": true` while the surrounding rules say the record is also written on escalation and abandonment (issue #74). `distill.py` counts sign-off with `is True`, so a template defaulting to `true` records failed runs as successes. The template now defaults to `false`, matching `pd` and `infrastructure`, and each one states the success condition directly beneath it (`soc` had no such sentence). A literal `false` is used rather than a `"<true|false>"` placeholder, because a string value never satisfies `is True`. `memory/README.md` carried the same literal in the canonical schema.
- **8 orchestrators** (`dft`, `firmware`, `fpga`, `memory-ip`, `rtl-design`, `sta`, `synthesis`, `verification`): said "append one JSON line" and gave a template with no `run_id`, contradicting `memory/README.md` and their own skills. They now upsert by `run_id` like the rest. The `fpga` skill's separate append-only schema (`stage`, `outcomes`, `metrics`, `tools`), which `distill.py` could not read metrics from, now points at the shared record schema. `README.md` no longer calls the file append-only.
- **6 orchestrators** (`architecture`, `dft`, `firmware`, `formal`, `fpga`, `hls`): the history `decision` enum omitted `await_approval`, which their own checkpoint gate writes.

#### Added

- **`tests/test_agent_contract.py`**: static checks on agent and skill markdown — no hardcoded `"signoff_achieved": true`, no append-only wording, every experience template carries `run_id`, and every `decision` enum lists `await_approval` where the agent writes it.

## [1.8.0] — Memory IP Design domain

### Added

- **`chip-design-memory-ip` — 16th plugin, 14th design domain.** Embedded memory IP design (SRAM / register file / ROM): the pipeline previously treated memories as an externally supplied black box — PD placed them, synthesis `dont_touch`ed them, DFT tested them, SoC qualified their views, FPGA swapped them for BRAM — but nothing *produced* one. This domain fills that gap.
  - **`plugins/memory-ip/skills/memory-ip-design/SKILL.md`** — seven stages: `memory_requirements → macro_selection → array_architecture → redundancy_repair → view_generation → integration_prep → memory_signoff`. Covers bandwidth and ECC sizing, column-mux/banking trade-offs, slow-corner access-time selection, write/read assist and Vmin, SECDED check-bit sizing and scrubbing, spare row/column allocation from defect density, soft vs. hard repair and efuse mapping, and view QA (pin consistency across `.lib`/`.lef`/`.v`, timing-arc completeness, corner coverage, LEF obstructions).
  - **`plugins/memory-ip/agents/memory-ip-orchestrator.md`** — stage sequence, seven loop-back rules, sign-off criteria, and an explicit boundary rule: never insert MBIST or claim MBIST coverage (owned by `chip-design-dft`), never floorplan (`chip-design-pd`), never sign off timing (`chip-design-sta`), never assign the memory map (`chip-design-soc`).
  - **`design_state.json` handoff** — new `memory_ip` block carrying `instances`, `views`, `repair` (scheme, spare counts, repair-register width, efuse map), `placement_constraints`, `ecc`, and `power_modes`. DFT consumes `instances` + `repair`; PD consumes `placement_constraints`; STA consumes `views.lib`; verification consumes `views.verilog`.
  - **`constraints.memory_ip`** — `vmin_margin_mv` (50), `repair_yield_pct_min` (99), `ecc_required` (false), `max_aspect_ratio` (4.0), `retention_required` (true). `constraints.dft.mbist_coverage_pct` is read-only here.
  - **`memory/memory-ip/knowledge.md`** seed and `docs/Memory_IP_Design_Flow.md`.
  - `key_metrics`: `memory_instances`, `total_memory_area_um2`, `worst_access_time_ns`, `view_qa_errors`, `projected_repair_yield_pct`.

### Changed

- Counts bumped to **16 plugins / 17 skills / 16 agents / 14 design domains** across `marketplace.json`, `package.json`, `README.md`, `CLAUDE.md`, `docs/PIPELINE.md`, `docs/MASTER_INDEX.md`, `docs/INSTALL.md`, the Codex/Gemini/Copilot IDE headers, and `.github/workflows/release.yml`.
- **Manifest version realigned to the release tag line.** `package.json` and `.claude-plugin/marketplace.json` had drifted to `1.3.0` while tags advanced to `v1.7.0`, and PR #71 bumped them to `1.4.0` — which matched neither the drift nor the tag line, and implied a `v1.4.0` tag after `v1.7.0`. Both now read `1.8.0`, the next tag for this MINOR change (new orchestrator domain, per `CONTRIBUTING.md`). The `npm-publish` job in `release.yml` stamps these fields from the tag at publish time, so the in-repo values are informational — but they should not contradict the tag they will be released under.
- `validate.yml` count asserts 15 → 16 (agents/marketplace and `applyto-map.json`); `tests/test_distill.py` domain count 14 → 15.
- `distill.py`, `tools/qor_trends.py`, `memory/README.md`, and `memory-keeper/SKILL.md` registered the new domain; `projected_repair_yield_pct` added to `HIGHER_IS_BETTER`.
- Installers updated: `install.sh` and `install.ps1` (plugin list, dir map, `enabledPlugins`, OpenCode mode map, completion message) and `bin/install.mjs` (`OPENCODE_MODE_DISPLAY`).

## [1.7.0] — feat/semantic-experience-search branch

### Added

- **Semantic / keyword search over experiences** (FUTURE_WORK item 2): a new way for orchestrators to retrieve prior fixes by relevance to a natural-language query (e.g. "what fixed WNS issues on sky130 before?") instead of reading the whole `experiences.jsonl`.
  - **`tools/experience_search.py`** — core library + standalone CLI. Default backend is a pure-stdlib **TF-IDF + cosine** ranker over the free-text fields (`issues_encountered`, `fixes_applied`, `notes`); reuses the shared `resolve_memory_root`, `load_records`, and `filter_by_design/pdk/tool` helpers so it sees exactly what orchestrators wrote. Returns ranked records with `score`, `matched_terms`, the `backend` used, and a `fell_back`/`fallback_reason` flag. CLI exit codes mirror the repo convention (`0` results, `1` no match, `2` error/bad memory root).
  - **Optional embedding backend, dormant by default** — `get_embedding_backend()` returns `None` until a deployment wires in an embedding library, keeping the repo stdlib-only. It activates only when a backend is available **and** the domain has ≥ `--min-records` records (default **50**, per the issue threshold); otherwise the tool transparently falls back to keyword. Embeddings cache in a stdlib `sqlite3` index (`<domain>/.experience_index.sqlite3`) keyed by record content hash, with incremental `--reindex`.
  - **`plugins/infrastructure/tools/mcp-memory.py`** — dedicated MCP stdio server (protocol `2024-11-05`, same scaffolding as `mcp-adapter.py`) exposing the `query_experiences` tool; **`plugins/infrastructure/mcp/mcp-memory.json`** — config template (server name `chip-design-memory`).
  - **Tests** — `tests/test_experience_search.py` (tokenizer, TF-IDF ranking, filter pre-narrowing, threshold/backend selection, sqlite cache incrementality + stale-hash eviction, CLI exit codes) and `tests/test_mcp_memory.py` (JSON-RPC `initialize`/`tools/list`/`tools/call` smoke + error codes).

### Changed

- **All 15 orchestrators**: added an optional "semantic experience lookup" note to the session-start memory block — call the `query_experiences` MCP tool when available, otherwise proceed with `knowledge.md` only (augments, never replaces). The note is tailored for the router (`pipeline-orchestrator`, queries the target producer domain) and the opt-in `infrastructure-orchestrator`.
- **`memory/README.md`**: new "Semantic / Keyword Experience Search" section documenting the CLI, the MCP server/config, the threshold/fallback semantics, the sqlite cache + `--reindex`, and the optional orchestrator read-path.
- **`FUTURE_WORK.md`**: item 2 marked implemented (phased); documented why the sqlite-vec/Chroma/hosted options were rejected in favor of a stdlib-only keyword default with a pluggable embedding hook.

## [1.5.11] — feat/agent-auto-detect branch

### Added

- **Auto-detection of installed AI coding agents**: running the installer with no `--ide` flag now detects which of the five supported agents (Claude Code, OpenAI Codex, OpenCode, Gemini, GitHub Copilot) are present, prints what it found and where each would write, and installs to them after a confirmation prompt. An agent counts as installed if its CLI is on `PATH` **or** its config directory exists (`~/.claude`, `~/.codex`, `~/.config/opencode`, `~/.gemini`); Copilot is project-scoped and detected via the `gh` / `copilot` CLI. New `bin/detect.mjs` is the single source of truth for the detection signatures.
- **`--yes` / `-y` (sh, mjs) and `-Yes` (ps1)** to skip the confirmation prompt; detection also auto-proceeds in non-interactive shells (CI, pipes).

### Changed

- **`bin/install.mjs` now installs all five targets natively in Node** — no Python dependency. The Copilot / Gemini / OpenCode / Codex generators that previously lived only in the Python blocks of `install.sh` were ported to Node, producing byte-identical output (modulo absolute paths and the "Generated by" comment). Gemini and OpenCode embed runtime file references, so under `npx` the referenced payload is copied to a durable `~/.digital-chip-design-agents/payload/` so the references survive package-dir reclamation. Explicit `--ide` (including `all`) bypasses detection and keeps its prior behaviour.
- **`install.sh` / `install.ps1`** gained the same detection mode (default when no `--ide`/`-IDE`). They still require `python3` (their Claude block reads plugin versions and merges `settings.json` via Python); the fully Python-free path is now the npm installer.
- **`README.md`**: documented auto-detection, the `--yes` flag, and that the npm path now installs every supported target.

## [1.5.3] — feat/structured-failure-handling branch

### Added

- **failure_class → retry_strategy mapping** (FUTURE_WORK item 10): every failure is now categorised into a recovery *strategy* — `regenerate | refine | escalate` — so retry behaviour is determined programmatically rather than by prose. The authoritative mapping is defined once in `plugins/meta/skills/pipeline-orchestration/SKILL.md` under `### Failure Classification & Retry Strategy`, reusing the existing 10-value `failure_class` enum (no new taxonomy). The four classes from the original draft (`invalid_rtl | verification_failure | interface_mismatch | incomplete_spec`) are reconciled as documented aliases.
  - **`regenerate`** — discard the faulty artifact and re-run the generating stage from a clean slate (`drc_lvs`, `connectivity`, `tool_error`).
  - **`refine`** — re-run targeting a specific defect with detailed feedback (`functional`, `timing`, `power_area`, `coverage_gap`).
  - **`escalate`** — halt and request human input (`spec_gap`, `resource_limit`); `none` ⇒ no retry.
- **`retry_strategy` history-entry field (`format_version "1.5"`)**: every `history[]` entry now carries `retry_strategy`, derived deterministically from `failure_class`. The pipeline-orchestrator decision table gains a `retry_strategy` column and branches on it as a coarse pre-filter (existing `confidence`/`suggested_next_step` precedence preserved; `resource_limit` and `low` confidence still always escalate).
- **Actionable escalation guidance**: when a strategy resolves to `escalate` or a max-iteration cap is hit, `pending_approval.reason` must state the `failure_class` plus a plain-language description of what the user must supply to unblock the flow.
- **Updated example fixtures**: `design_state.checkpoint.json` and `design_state.fix_request.json` bumped to `"1.5"` with `retry_strategy` on every history entry; the checkpoint fixture adds an illustrative `timing`/`refine` `synth_check` loop-back entry to exercise the non-`none` path.

### Changed

- **`format_version "1.5"`**: new capability tier covering the `retry_strategy` field and programmatic retry branching. All 14 history-writing orchestrators (the 13 domain orchestrators + infrastructure) upgrade to `"1.5"` on first write — including compiler/firmware/infrastructure, which advance from `"1.3"`; prior-version files remain readable (`retry_strategy` absent → derive from `failure_class`).
- **All 14 orchestrators + `pipeline-orchestrator.md`**: added `retry_strategy` to the Stage Agent Output Format and `history[]` schema (now 10 fields), updated the per-stage-trace behaviour rule to set and require it, and bumped the format_version upgrade step.
- **CI** (`validate.yml`): added `"1.5"` to `VALID_FORMAT_VERSIONS`, a `VALID_RETRY_STRATEGY` set and `RETRY_STRATEGY_MAP`, and a `check_retry_strategy` helper that validates each 1.5 history entry's `retry_strategy` against the value **and** its `failure_class` mapping, applied to both example fixtures.
- **`memory/README.md`**: documented `retry_strategy` in the `history[]` field list and added the `"1.4"` and `"1.5"` format_version tiers.

## [1.5.3] — feat/infrastructure-memory branch

### Added

- **Infrastructure orchestrator memory** (FUTURE_WORK item 4): opt-in, environment-keyed persistent tracking of tool versions and setup configuration under `memory/infrastructure/`, following the existing two-tier memory pattern (`knowledge.md` + `experiences.jsonl`).
  - **Opt-in, default off**: the infrastructure-orchestrator reads/writes `memory/infrastructure/` only when `design_state.pipeline_config.track_infrastructure == true` or it is invoked with `--track-memory`. When unset, no `memory/infrastructure/` I/O occurs — prior (memory-free) behavior is unchanged. This respects the original deferral rationale (infra state is environment-specific; lockfiles remain the primary version source of truth).
  - **Environment-keyed records**: each `experiences.jsonl` record carries an `environment` fingerprint (`host`, `os`, `os_version`, `arch`) and a `key_metrics.tool_versions` per-tool version map captured at `environment_validation` — the core value-add for diagnosing repeated version-mismatch debugging across sessions. Records are differentiated by environment, not by design (`design_name` is typically `null`).
  - **Seeded `memory/infrastructure/knowledge.md`**: Tier-2 summary with known env-mismatch failure patterns (e.g. Verilator < 5.0 lacks `--timing`, OpenROAD nightly vs release ABI drift, module-unload python3 fallback), successful flags/install notes, and tool quirks.
  - **Full memory-keeper integration**: `infrastructure` registered in `distill.py` `VALID_DOMAINS` and `METRIC_FIELDS` (`tools_detected`, `tools_missing`, `wrappers_deployed`, `mcp_servers_configured`) and added to the memory-keeper SKILL Domains table, so infrastructure quirks distil into `knowledge.md` via `/chip-design-infrastructure:memory-keeper --domain infrastructure`.

### Changed

- **`memory/README.md`**: added `infrastructure/` to the Directory Layout, an `infrastructure` row to the Domain key_metrics Fields table, and a new "Infrastructure memory (opt-in, environment-keyed)" subsection documenting the activation flag and env-keyed records.
- **`infrastructure-orchestrator.md`**: added Behaviour Rule 8 and an "Infrastructure Memory" section specifying the activation gate, session-start read, post-`environment_validation` upsert, and the environment-keyed record schema.

## [1.5.2] — feat/central-constraint-handling branch

### Added

- **Dynamic constraint loading from `design_state.constraints`** (FUTURE_WORK item 8): `design_state.constraints` is now the single source of truth for all design constraint values — clock target, area/power budgets, timing sign-off thresholds (WNS/TNS), utilisation targets, IR-drop limits, leakage budget, coverage targets, fault-coverage targets, HLS II/latency, and FPGA resource limits. All 11 constraint-bearing domain SKILL.md files now reference constraint keys (e.g. `design_state.constraints.timing.wns_ns_target`) instead of hardcoded literals; the literals are retained as documented defaults for backward compatibility.
- **Comprehensive `constraints` schema (`format_version "1.4"`)**: authoritative schema defined once in `plugins/meta/skills/pipeline-orchestration/SKILL.md` under `### Constraints Schema`. Nested by category: `clock`, `pvt_corners[]`, `timing`, `area`, `power`, `coverage`, `dft`, `hls`, `fpga`. All non-null defaults match the literals previously hardcoded in SKILL.md files.
- **Stage-entry constraint validation** (hard-fail on missing required constraints): every constraint-bearing orchestrator now reads `design_state.constraints` at its entry stage and, for each key in its required subset, performs an atomic RMW to set `pending_approval.type = "constraint_gap"` and halts when the key is missing or null. Optional constraints fall back to schema defaults with a WARN history entry. Required subsets: `clock.clk_mhz` (architecture, rtl-design, synthesis, sta, pd, soc, fpga); `area.area_um2` + `power.power_mw` (architecture, synthesis, pd); `pvt_corners` with non-null V/T (sta, pd); at least one of `hls.target_ii` or `hls.target_latency_cycles` (hls).
- **`pending_approval.type: "constraint_gap"`**: new discriminator value for the existing `pending_approval` mechanism. Pipeline-orchestrator prints a type-specific message directing the user to populate the missing constraint keys and clear `pending_approval` to resume.
- **`constraint_ref` tagging**: `history[]` entries now carry the dot-path constraint key compared at each QoR evaluation step (e.g. `"timing.wns_ns_target"`, `"power.power_mw"`, `"clock.clk_mhz"`), making every stage decision traceable to the constraint that gated it.
- **Updated `design_state.checkpoint.json` example**: `format_version` bumped to `"1.4"`, full `constraints` block added for `example_dsp_core` (500 MHz, 28nm), and `constraint_ref` set to real dot-path keys on `perf_modelling` (`"power.power_mw"`), `power_area_estimation`, `module_planning` (`"clock.clk_mhz"`), and `synth_check` (`"timing.wns_ns_target"`) history entries.

### Changed

- **`format_version "1.4"`**: new capability tier covering the full `constraints` object, stage-entry constraint validation, and `pending_approval.type: "constraint_gap"`. All 15 orchestrators upgrade to `"1.4"` on first write; prior-version files remain readable (`constraints` absent → apply schema defaults; missing `pending_approval.type` → treat as `"escalation"`).
- **Architecture orchestrator** (`architecture-orchestrator.md`): expanded `constraints` stub from `{clk_mhz, area_um2, power_mw}` to the full nested schema; added Behaviour Rule 8 (populate constraints during `spec_analysis`) and Behaviour Rule 9 (hard-fail if required keys remain null after extraction).
- **All 11 domain SKILL.md files** updated: `### QoR Metrics` and constraint-bearing `### Domain Rules` sections reworded to reference `design_state.constraints.<key>` with the prior literal as a documented default; each file gained a `## Constraint Validation` section listing the domain's required and optional keys.
- **`formal` and `dft` orchestrators**: `constraints` added to Design State Read extract list (was previously missing).
- **CI**: no schema-validation changes required — the edits are to tracked `.md` and `.json` files already covered by the existing lint checks.

---

## [1.5.1] — feat/approval-gates-traceability branch

### Added

- **Approval checkpoints** (FUTURE_WORK item 11, part A): proactive human-in-the-loop gates at any orchestrator's sign-off boundary, controlled by `pipeline_config.checkpoints[]` in `design_state.json`. Default positions: `arch_signoff`, `rtl_signoff`, and `signoff` (PD tape-out). When a checkpoint fires, the orchestrator sets `pending_approval { type: "checkpoint", stage, agent }` and halts without completing sign-off; the user resumes by adding the stage to `approved_checkpoints[]` and re-invoking. Empty `checkpoints` ⇒ fully autonomous (backward compatible).
- **Per-stage execution trace** (FUTURE_WORK item 11, part B): all 15 orchestrators now append one `history[]` entry per completed stage (PASS/FAIL/WARN) rather than a single terminal entry per run. Enables post-run audits without replaying the full agent conversation. Entry shape is unchanged (9-field schema).
- **`format_version "1.3"`**: new capability tier in `design_state.json` covering checkpoints + per-stage trace. All orchestrators upgrade to `"1.3"` on first write; prior-version files remain readable.
- **`design_state.checkpoint.json` fixture**: new golden example under `plugins/meta/skills/pipeline-orchestration/examples/` demonstrating a `pending_approval { type: "checkpoint" }` pause, `approved_checkpoints[]` entry, and per-stage history trace across architecture → RTL stages.

### Changed

- **`pending_approval` schema extended**: added `type` (`checkpoint` | `escalation`), `stage`, and `agent` fields. Backward-compatible — readers treating missing `type` as `"escalation"` remain correct.
- **Ownership rules amended**: domain orchestrators may now set `pending_approval` with `type: "checkpoint"` at their own sign-off stage; `type: "escalation"` remains the sole responsibility of the pipeline-orchestrator.
- **`pipeline_config` extended**: added `checkpoints` array (list of stage name strings, default `[]`).
- **`approved_checkpoints[]` added**: new top-level field; each entry `{ "stage", "approved_at", "approved_by" }`. Written by the user or by an orchestrator acting on an explicit approval instruction.
- **All 15 orchestrators updated**: Design State Read now extracts `pipeline_config` and `approved_checkpoints`; Design State Write upgrades `format_version` to `"1.3"`; all orchestrators carry two new Behaviour Rules (per-stage trace + checkpoint gate).
- **CI validation extended**: `VALID_FORMAT_VERSIONS` now includes `"1.3"`; new inline Python checks for `pipeline_config.checkpoints`, `approved_checkpoints`, `pending_approval.type`; both fixtures validated on every PR.
- **`memory/README.md`** updated with `format_version 1.3` tier, `checkpoints`, `approved_checkpoints`, and extended `pending_approval` field documentation.

---

## [1.5.0] — feat/rtl-verify-feedback-loop branch

### Added

- **Closed-loop verification↔RTL feedback** (FUTURE_WORK item 6): verification and formal orchestrators now write structured `fix_request` entries to `design_state.json` when a DUT bug or formal CEX is found, instead of suspending with prose-only output. The new `chip-design-meta` plugin (`plugins/meta/agents/pipeline-orchestrator.md`) detects open `fix_requests`, dispatches the RTL orchestrator to fix the bug, re-runs the originating verification or formal check, and loops up to 3 cross-domain iterations before escalating via `pending_approval`.
- **`fix_request` schema** (`format_version 1.1`): two new top-level fields in `design_state.json` — `fix_requests[]` (structured bug handoff with id, failure_class, suspected_rtl, waveform_path, status lifecycle) and `cross_domain_iteration_count` (integer cap enforced by the pipeline-orchestrator). Fully backward-compatible — all existing readers treat missing keys as null/zero.
- **`chip-design-meta` plugin** (`plugins/meta/`): 15th plugin in the marketplace, with `pipeline-orchestrator` agent, `pipeline-orchestration` skill (hosts authoritative fix_request schema and dispatch patterns), and persistent memory under `memory/meta/`.
- **Formal orchestrator fix_request support**: `formal-orchestrator.md` now writes `failure_class=formal_cex` fix_requests (including CEX trace path) on property counter-example, matching the verification orchestrator's protocol. Both route to the RTL orchestrator for fixing in V1.

### Changed

- **Plugin count**: 14 → 15 plugins. CI assertion in `validate.yml` and `ides/copilot/applyto-map.json` domain count updated accordingly.
- **`verification-orchestrator.md`**: loop-back rule for `directed_tests DUT bug found` and Behaviour Rule 4 updated to write structured fix_requests and exit with `decision=escalate`; Design State Read step extended to handle re-invocation context.
- **`rtl-design-orchestrator.md`**: Design State Read step extended to detect and claim open fix_requests; new Behaviour Rule 6 documents the fix_request close protocol.
- **`functional-verification/SKILL.md`**: Domain Rule 7 updated from "suspend and wait for confirmation" to "write fix_request and terminate for pipeline-orchestrator dispatch".
- **`memory/README.md`**: design_state.json schema documentation updated with `fix_requests[]`, `cross_domain_iteration_count`, and `format_version 1.1` details.
- **Divergence detection scoped to current session** (`pipeline_session_id`): the pipeline-orchestrator divergence check now compares only against `status=fixed` entries sharing the same `pipeline_session_id`, preventing false escalations when the same bug class legitimately recurs after a refactor in a later session.
- **Archival on signoff**: pipeline-orchestrator success branch moves resolved `fix_requests[]` entries into `design_state.archive_fix_requests[]` and resets session state, preventing unbounded array growth across long-running designs.
- **Configurable iteration cap** (`pipeline_config.max_cross_domain_iterations`): iteration limit lifted from hardcoded `3` to a user-tunable field in `design_state.json` (default 3 if absent). Set the field to tune per-design without editing agent files.
- **LEC unmatched-points loop intentionally deferred to V2**: `lec_run: unmatched points` in `formal-orchestrator.md` is not connected to the fix_request protocol in V1 — proper support requires `synthesis-orchestrator` as a consumer. Documented in `pipeline-orchestration/SKILL.md` V2 extension points.
- **Removed vestigial per-entry `iteration_count`** (S1): `fix_request` schema no longer includes `iteration_count` — the field was always 0 or 1 in practice because re-failures open a *new* entry. The top-level `cross_domain_iteration_count` is the sole iteration counter. Removed from `meta/SKILL.md`, both producer agent schemas, `rtl-design-orchestrator.md` Behaviour Rule 6 and Write step 5a, the fixture, and CI `REQUIRED_FIELDS`.
- **Seeded `memory/meta/experiences.jsonl`** (S7): two illustrative records added — one `converged` (single-iteration MAC unit fix) and one `escalated` (AXI DMA cap exceeded after 3 iterations).
- **Marketplace version bump** and **README reconciliation** (Cosmetic): `metadata.version` bumped to `1.3.0`; README header updated to "15 plugins · 16 skill files"; `chip-design-meta` added to the Available Plugins table.

---

## [1.4.4] — agent-scope-review branch

### Added
- **Pre-run context** (`## Pre-run Context`) section added to all 13 domain SKILL.md files:
  agents now read `knowledge.md` and `run_state.md` at every invocation point, not only
  at orchestrator session start.
- **Run-state tracking**: all 13 domain SKILL.md files and the PD orchestrator now write
  `memory/<domain>/run_state.md` as the first action before any tool invocation; `last_stage`
  is updated after each stage so wakeup-loop prompts can resume correctly.
- **Per-stage experience writes**: PD orchestrator (and all domain skills) now upsert to
  `experiences.jsonl` after each stage rather than only on session end; partial runs are
  persisted even if the session is interrupted.
- **Optional claude-mem integration**: all 13 domain skills and the memory-keeper skill now
  emit applied fixes to `mcp__plugin_ecc_memory__add_observations` when the MCP tool is
  present; guard clause skips silently when absent so JSONL remains the canonical record.
- **Clock gating opportunity analysis** added to `architecture` SKILL.md
  (`power_area_estimation` stage): classifies each clock domain by activity factor α,
  produces a `clock_power_budget` hand-off table (domain → frequency, α, est. clock power,
  gating class), and enforces a new QoR gate (≥ 70% of register bits in gateable domains).
- **Power intent / ICG insertion rules** added to `rtl-design` SKILL.md (`rtl_coding` stage):
  RTL agent reads `clock_power_budget` from architecture hand-off and inserts ICG cells for
  high/moderate gating domains; enforces `clock_gating_coverage` ≥ 60% QoR gate.
- **Architecture → RTL handoff contract** updated in `docs/MASTER_INDEX.md` to include
  `clock_power_budget` artifact.
- `memory/README.md` updated to document run_state.md, per-stage write semantics, `run_id`
  schema field, and the optional claude-mem index pattern.
- `docs/Architecture_Evaluation_Flow.md` and `docs/RTL_Design_Flow.md` updated to match
  the new clock gating analysis and ICG insertion rules added to the live SKILL.md files.
- OpenROAD MCP config (`mcp-openroad.json`) comment improved to call out the two placeholder
  values that require substitution during installation.

---

## [1.2.0] — 2026-04-14

### Added
- Multiple IDE support: GitHub Copilot, Google Gemini Code Assist, and OpenCode
- `ides/copilot/` — Copilot workspace instructions and per-domain file-glob mapping (`applyto-map.json`)
- `ides/gemini/` — preamble header injected into a generated `GEMINI.md`
- `ides/opencode/` — base OpenCode config template with all 13 chip-design modes
- `install.sh --ide <copilot|gemini|opencode|all>` flag to deploy IDE-specific config into the target project
- `install.ps1 -IDE <copilot|gemini|opencode|all>` equivalent for Windows PowerShell
- CI/CD validation extended to lint IDE config files on every PR

### Changed
- Agents and skills updated with explicit EDA tool usage annotations
- AgentShield CI step removed (no `.claude` directory present in repo)

---

## [1.1.1] — 2026-04-13

### Added
- AgentShield CI check to validate Claude agent files on every PR

### Fixed
- Issues reported after CodeRabbit review pass on the AgentShield integration

---

## [1.1.0] — 2026-04-13

### Added
- Install scripts for all OS: `install.sh` (macOS / Linux / Git Bash) and `install.ps1` (Windows PowerShell)
- `strict: true` set in `marketplace.json` to enforce exact plugin paths

### Changed
- **Breaking restructure:** all 13 agents and skills split from a shared flat directory into isolated per-plugin subdirectories (`plugins/<domain>/agents/` and `plugins/<domain>/skills/`) to eliminate file-system racing conditions when multiple plugins load concurrently
- Each plugin now has its own `.claude-plugin/plugin.json` manifest
- CI/CD updated for the new directory layout
- README updated to document the new structure and remove the prior racing-issue caveat

### Fixed
- Recursion guard added to agent and skill invocation chains
- Agents now read their skill file before executing; skills now spawn the corresponding orchestrator before executing

---

## [1.0.3] — 2026-04-12

### Fixed
- Marketplace recursive-directory bug: strengthened schema checks to enforce path typing and prevent the marketplace registry from resolving into subdirectories recursively

---

## [1.0.2] — 2026-04-12

### Fixed
- Validate CI and `plugin.json` incorrect formatting (follow-up to v1.0.1)

---

## [1.0.1] — 2026-04-12

### Fixed
- Validate CI pipeline failures on initial setup
- `plugin.json` formatting errors flagged by the CI linter
- Minor environment file corrections reported by CodeRabbit
- Removed stray `.claude` settings file from repo root

---

## [1.0.0] — 2026-04-12 — Initial Release

### Added
- 13 Claude Code marketplace plugins covering the complete digital chip design pipeline
- 13 skill files with YAML frontmatter, staged domain rules, QoR metrics, and fix guidance
- 13 orchestrator agent markdown files with stage sequences, loop-back rules, and sign-off criteria
- `.claude-plugin/plugin.json` — Claude Code plugin manifest
- `.claude-plugin/marketplace.json` — marketplace registry for all 13 plugins
- CI validation workflow (GitHub Actions) — validates every PR
- Automated release workflow with tar.gz archive generation

### Domains in v1.0.0
Architecture Evaluation · RTL Design (SystemVerilog) · Functional Verification (UVM) ·
Formal Verification (FPV/LEC) · Logic Synthesis · Design for Test (DFT) ·
Static Timing Analysis (STA) · High-Level Synthesis (HLS) · Physical Design ·
SoC IP Integration · Compiler Toolchain (LLVM) · Embedded Firmware · FPGA Emulation
