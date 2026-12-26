# Agent Memory System

This directory is the **version-controlled seed** for persistent, file-based memory used by the
digital chip design orchestrators. Live memory does **not** live here at runtime — it lives in a
central, machine-level root so any working directory shares the same accumulated knowledge.
Agents read memory at session start, write a run-state file before the first stage, and upsert
an experience record after each stage completes — no new infrastructure required.

## Where Memory Lives (Resolution)

The active memory root is resolved by
[`plugins/infrastructure/skills/memory-keeper/memory_root.py`](../plugins/infrastructure/skills/memory-keeper/memory_root.py)
— the single source of truth that orchestrators, `distill.py`, and `tools/qor_trends.py` all use —
in this priority order:

1. an explicit `--memory-root PATH` argument (scripts)
2. the `$CHIP_DESIGN_MEMORY_ROOT` environment variable
3. the central default `${XDG_DATA_HOME:-$HOME/.local/share}/chip-design-agents/digital/memory`
   (Windows: `%LOCALAPPDATA%\chip-design-agents\digital\memory`)
4. this in-repo `memory/` tree as a seed fallback (only if the central root is unwritable)

On first resolution the central root is created and each `<domain>/knowledge.md` here is copied
in **if absent** (accumulated data is never overwritten; runtime `experiences.jsonl`/`run_state.md`
are never seeded). The analog and digital flavors use separate subdirs (`.../digital/` vs
`.../analog/`) so same-named domains never collide.

```bash
# Where does my data actually live?
python3 plugins/infrastructure/skills/memory-keeper/memory_root.py
# Seed the central root + migrate any repo-local runtime data, then report:
python3 plugins/infrastructure/skills/memory-keeper/memory_root.py --init
```

In an installed copy the resolver lives in the Claude Code plugin cache, at
`${CLAUDE_CONFIG_DIR:-~/.claude}/plugins/cache/<marketplace>/chip-design-infrastructure/<version>/skills/memory-keeper/memory_root.py`.
Every installer (`install.sh`, `install.ps1`, `npx digital-chip-design-agents`), whatever the
IDE, also runs `--init`, which copies the resolver to
`${XDG_DATA_HOME:-~/.local/share}/chip-design-agents/digital/bin/memory_root.py`
(Windows: `%LOCALAPPDATA%\chip-design-agents\digital\bin\memory_root.py`). Agents try the
repo-relative path, then the plugin cache, then that copy, and stop rather than guess a path
when they find none (unless `$CHIP_DESIGN_MEMORY_ROOT` is set).

When it prints the root, the resolver also lists on stderr each domain with 10 or more
experience records since memory-keeper last distilled it. `distill.py <domain> --mark-distilled`,
the last step of memory-keeper, records that point in `<MEM>/<domain>/.distill_state.json`.

**Per-project scoping (opt-out of the central store):** `export CHIP_DESIGN_MEMORY_ROOT="$PWD/memory"`
or pass `--memory-root ./memory` to the scripts. Throughout this document, `<MEM>` denotes the
resolved root; orchestrators use the resolved absolute path, not the literal `memory/` directory.

### Upgrading from a per-project `memory/` (releases before 1.9)

Releases before 1.9 wrote memory to a literal `memory/` directory in the project. When neither
`--memory-root` nor `$CHIP_DESIGN_MEMORY_ROOT` is given and the working directory (or the git top
level) holds such a tree with runtime data (`<domain>/experiences.jsonl` or `run_state.md`), the
resolver still returns the central root but prints a warning on stderr naming both paths.
Orchestrators repeat that warning in their report. Pick one root and merge the other into it;
`--merge-from` appends records whose `run_id` is missing, copies `run_state.md`/`knowledge.md`
only where the destination has none, and never overwrites or deletes anything:

```bash
# Keep the project's memory (recommended when it holds curated knowledge.md files):
export CHIP_DESIGN_MEMORY_ROOT="$PWD/memory"
python3 plugins/infrastructure/skills/memory-keeper/memory_root.py \
    --merge-from "${XDG_DATA_HOME:-$HOME/.local/share}/chip-design-agents/digital/memory"
# ...or move the project's records into the central root instead:
python3 plugins/infrastructure/skills/memory-keeper/memory_root.py --merge-from "$PWD/memory"
```

A `knowledge.md` that differs on both sides is reported as `kept`; fold the other copy in by hand
or let memory-keeper re-distil it from the merged records.

## Two-Tier Design

### Tier 1 — `experiences.jsonl`
JSONL file with per-stage upsert/overwrite by run_id. One record per orchestrator run,
updated as stages complete. Machine-parseable; grows over time; never edited manually.

### Tier 2 — `knowledge.md`
Human- and agent-readable distilled summary. Seeded with known failure patterns, successful
tool flags, and PDK/tool quirks. Intended to be periodically updated by a memory-keeper skill
(see `FUTURE_WORK.md`) as experience records accumulate.

## Experience Record Schema

```json
{
  "run_id": "<domain>_<YYYYMMDD>_<HHMMSS>",
  "timestamp": "<ISO-8601>",
  "domain": "<domain>",
  "design_name": "<from state>",
  "pdk": "<from state if known, else null>",
  "tool_used": "<primary tool>",
  "stages_completed": ["<stage>", "..."],
  "loop_backs": {"<stage>": "<count>", "..."},
  "key_metrics": { "<domain-specific fields — see table below>" },
  "issues_encountered": ["<description>", "..."],
  "fixes_applied": ["<description>", "..."],
  "signoff_achieved": false,
  "notes": "<free-text observations>"
}
```

`signoff_achieved` is a JSON boolean and defaults to `false`. Set it to `true` only when the
sign-off stage passes all criteria; escalated, abandoned, and partial runs stay `false`.
`distill.py` counts only a real `true`, so a string such as `"true"` is not a sign-off.

## Domain key_metrics Fields

| Domain       | key_metrics fields                                                    |
|--------------|-----------------------------------------------------------------------|
| architecture | `selected_arch`, `estimated_mhz`, `estimated_area_um2`, `candidates_evaluated`, `winning_candidate_profile`, `refinement_of`, `ppa_score`, `edap_pj_ns_mm2` |
| compiler     | `isa_tests_passed`, `abi_compliant`, `regression_pass_rate`          |
| dft          | `scan_coverage_pct`, `atpg_fault_coverage_pct`                       |
| firmware     | `build_pass`, `flash_size_kb`, `bsp_tests_passed`                    |
| formal       | `proved`, `failed`, `unknown`                                         |
| fpga         | `lut_count`, `fmax_mhz`, `timing_met`                                |
| hls          | `latency_cycles`, `dsp_count`, `ii_achieved`, `ppa_score`, `edap_pj_ns_mm2` |
| infrastructure | `tools_detected`, `tools_missing`, `wrappers_deployed`, `mcp_servers_configured`, `module_system`, `tool_versions` |
| memory-ip    | `memory_instances`, `total_memory_area_um2`, `worst_access_time_ns`, `view_qa_errors`, `projected_repair_yield_pct` |
| power-intent | `power_domains`, `static_lp_errors`, `missing_iso_count`, `missing_ls_count`, `pa_sim_pass_rate_pct` |
| silicon-val  | `ate_pattern_pass_pct`, `vmin_v`, `fmax_mhz`, `silicon_power_mw`, `open_errata_count` |
| ams          | `analog_blocks_qualified`, `view_qa_errors`, `model_correlation_err_pct`, `cosim_pass_rate_pct`, `open_ams_issues` |
| pd           | `wns_ns`, `hold_wns_ns`, `tns_ns`, `drc_violations`, `lvs_errors`, `gds_area_um2`, `power_mw`, `util_pct`, `wirelength_um`, `runtime_s`, `peak_rss_gb`, `ppa_score`, `edap_pj_ns_mm2` |
| rtl-design   | `lint_errors`, `cdc_violations`, `synth_check_pass`                  |
| soc          | `ip_blocks_integrated`, `simulation_pass`, `memory_map_conflicts`    |
| sta          | `setup_wns_ns`, `hold_wns_ns`, `tns_ns`, `failing_paths`, `power_mw`, `runtime_s`, `peak_rss_gb`, `ppa_score`, `edap_pj_ns_mm2` |
| synthesis    | `wns_ns`, `tns_ns`, `cells`, `area_um2`, `lec_unmatched`, `lec_non_equivalent`, `lec_aborted`, `power_mw`, `runtime_s`, `peak_rss_gb`, `ppa_score`, `edap_pj_ns_mm2` |
| verification | `functional_coverage_pct`, `regression_failures`, `assertions_triggered` |

### Optional PPA Outcome & Calibration Fields (`key_metrics`)

Any PPA domain (`architecture`, `synthesis`, `pd`, `sta`, `hls` — or other domains when applicable) may also record the following **strictly optional** fields inside `key_metrics`. Legacy records that omit them remain fully compatible with `distill.py` and `tools/qor_trends.py`:

- `ppa_score` (`float`, optional): composite feasibility-first PPA score computed by `tools/ppa_score.py` (higher is better). Tracked in `distill.py` `metric_ranges` for `architecture`, `synthesis`, `pd`, `sta`, and `hls`.
- `edap_pj_ns_mm2` (`float`, optional): Energy-Delay-Area Product in pJ·ns·mm² (lower is better). Tracked in `distill.py` `metric_ranges` for `architecture`, `synthesis`, `pd`, `sta`, and `hls`.
- `qor_delta` (`float`, optional): signed QoR improvement relative to the baseline or previous run (positive = improvement). `distill.py` summarizes finite numeric values across records in `outcome_stats` (`signoff_rate`, `median_qor_delta`, `qor_delta_count`), ignoring booleans, strings, `null`, `NaN`, and `Inf`.
- `fidelity` (`string`, optional): evaluation fidelity tag matching `design_state.json` (`"analytical_est"` | `"mcpat_est"` | `"floorplan_proxy"` | `"cts_proxy"` | `"signoff"`).
- `proxy_error_pct` (`object`, optional): map from metric name (e.g. `"area"`, `"power"`, `"wns_ns"`) to signed percentage error of an earlier proxy estimate against a higher-fidelity or sign-off measurement (e.g. `{"area": -8.0, "power": -35.0}` where negative values mean the proxy underestimated). `distill.py` aggregates finite numeric values per key into `calibration_summary` (`min`, `max`, `median`, `latest`, `count`), ignoring non-numeric, boolean, `NaN`, and `Inf` entries.

## Directory Layout

```
memory/
├── README.md                    ← this file
├── designs/                     ← per-design metric history (future use)
│   └── .gitkeep
├── architecture/
│   ├── knowledge.md             ← Tier 2: seeded domain knowledge
│   ├── experiences.jsonl        ← Tier 1: created on first run
│   └── run_state.md             ← active run identity (created at session start)
├── compiler/
├── dft/
├── firmware/
├── formal/
├── fpga/
├── hls/
├── infrastructure/             ← opt-in, environment-keyed (see note below)
├── memory-ip/
├── pd/
├── rtl-design/
├── soc/
├── sta/
├── synthesis/
└── verification/
```

### Infrastructure memory (opt-in, environment-keyed)

The `infrastructure` domain is **opt-in**: the infrastructure-orchestrator writes an
`experiences.jsonl` record only when `design_state.pipeline_config.track_infrastructure` is
`true` (or it is invoked with `--track-memory`). Default is off — infrastructure state is
environment-specific and lockfiles remain the primary version source of truth, so memory is
written only when tool-version mismatches have caused repeated cross-session debugging.

When enabled, each record carries an `environment` fingerprint (`host`, `os`, `os_version`,
`arch`) and a `key_metrics.tool_versions` map. Records are **environment-keyed**: prefer entries
whose `environment.host`/`os` matches the current machine, since versions and quirks do not
transfer across hosts.

## Design State

`design_state.json` is a cross-orchestrator shared file written to the working directory.
It persists spec, interfaces, constraints, and per-domain outputs across all 16 orchestrator
boundaries. Every orchestrator reads it at session start (after `knowledge.md`) and performs
an atomic read-modify-write at session end (alongside `experiences.jsonl`).

Key top-level fields:
- `spec` — raw and structured product specification (written by architecture)
- `interfaces` — AXI/protocol interface list (written by architecture)
- `constraints` — shared timing, area, and power targets (written by architecture)
- `architecture`, `rtl`, `synthesis`, `sta`, `pd`, ... — per-domain signoff state. `rtl`, `verification_status`, `synthesis`, `dft`, `sta` and `pd` may carry `stale_reason`: set (with `signoff: false`) by the pipeline-orchestrator after an architecture refinement, cleared by the domain's own orchestrator when it signs off again. A non-null `stale_reason` means not signed off.
- `architecture.candidates[]` — every candidate the architecture orchestrator evaluated, selected and rejected, with its PPA estimate, risk, `status` and `rejection_reason`. `architecture.refinement_needed` + `architecture.refinement_request` — set by synthesis, PD or STA when a measured gap is an architecture fault; the architecture orchestrator then resumes at `perf_modelling` from the persisted candidates and, on sign-off, moves the request to `architecture.refinement_history[]` with `status: "serviced"`. `refinement_request.status` is `open | claimed | serviced | abandoned` (absent = `open`); with no open `fix_request`, the pipeline-orchestrator claims the request, dispatches architecture, invalidates downstream sign-offs and stops at a `refinement_replay` approval (#135 Phase 1). Once the user approves it (an `approved_checkpoints[]` entry `{ "stage": "refinement_replay", "refinement_id": "<requested_at>" }`), the pipeline-orchestrator runs the replay chain, tracked in `refinement_replay` (`status` `running | halted | converged | diverged | superseded`, `replay_domains`, `completed_domains`, `current_domain`, `constraint_closed`, `halt_reason`, `outcome`), with the RTL orchestrator in rework mode (`rtl.rework`) (#150). `arch_refinement_iteration_count`, capped by `pipeline_config.max_arch_refinement_iterations` (default 1), counts refinements serviced in the current episode (falls back when a claim ends unserviced; resets when a chain converges or a refinement was replayed by hand; the user may reset it); `pipeline_config.replay_idle_minutes` (default 10) is how long a `running` chain may go without activity before the next pipeline run takes it as interrupted and resumes it.
- `history[]` — append-only execution trace; one entry per **stage** (not per run — as of format_version 1.3), each with: `timestamp`, `agent`, `stage`, `decision` (`proceed|escalate|abandoned|await_approval`), `confidence` (`high|medium|low`), `failure_class` (see taxonomy below), `retry_strategy` (`none|regenerate|refine|escalate`, mapped from `failure_class`; format_version 1.5+), `suggested_next_step` (`proceed|loop_back_to:<stage>|retry_stage|escalate|abandon`), `reason`, `constraint_ref`
- `fix_requests[]` — structured RTL fix requests written by verification/formal on DUT bug; consumed by RTL orchestrator and dispatched by pipeline-orchestrator (format_version 1.2+)
- `cross_domain_iteration_count` — integer count of verification↔RTL feedback cycles driven by pipeline-orchestrator; capped at 3 before escalation
- `pipeline_config.checkpoints` — list of stage names requiring human approval before the orchestrator may declare signoff (format_version 1.3+). Empty/absent ⇒ fully autonomous. Example: `["arch_signoff", "rtl_signoff", "signoff"]`. Written by user; never overwritten by orchestrators.
- `approved_checkpoints[]` — checkpoints cleared by the user. Each entry: `{ "stage": "<name>", "refinement_id": "<id>" (optional), "scope": "<run_id or revision>" (optional), "approved_at": "<ISO-8601>", "approved_by": "user" }` (format_version 1.3+, scoped matching #165). Inside a replay chain (`refinement_replay.status == "running"`) or architecture refinement mode (`architecture.refinement_needed == true`), a gate matches only an entry whose `refinement_id` equals the active refinement id — unscoped pre-refinement entries do not match. Outside replay/refinement, entries carrying `refinement_id` never match, entries carrying `scope` match only that run/revision, and unscoped legacy entries match for backward compatibility. New approvals written via `"approve checkpoint <stage>"` are scoped automatically (`refinement_id` in replay/refinement, `scope: <run_id>` standalone).
- `pending_approval` — non-null when a human decision is required. Field `type` distinguishes: `"checkpoint"` (proactive gate set by a domain orchestrator at its sign-off boundary), `"constraint_gap"` (a required constraint is missing, set by a domain orchestrator at stage-entry validation), `"escalation"` (failure-driven, set only by pipeline-orchestrator) and `"refinement_replay"` (set only by pipeline-orchestrator after a serviced architecture refinement; adds `refinement_id`, `replay_domains`, `selected_candidate`, `constraint_ref`, `measured`, `refinement_requested_by`; cleared by the pipeline-orchestrator when it starts an approved replay chain, never overwritten or cleared by a domain orchestrator). A domain orchestrator that escalates on an exhausted loop cap or an upstream fault records it in its terminal `history[]` entry and leaves `pending_approval` unset. A domain orchestrator writes its gate's entry only when `pending_approval` is null or already holds that gate's own entry (same `type`, `agent` and `stage`), and clears it only while it still holds that entry; any other entry is left in place (shared Stage Gating rule, item 5). Additional fields: `stage` (checkpoint stage name or null), `agent` (orchestrator that set it), `reason`, `fix_request_id`, `last_summary`, `requires_user`.

`failure_class` values in `history[]` entries: `none` (PASS), `functional`, `timing`, `power_area`, `drc_lvs`, `coverage_gap`, `connectivity`, `tool_error`, `input_setup`, `tool_missing` (the tool did not run: not installed, not loaded, too old or unlicensed; always escalates, #152), `spec_gap`, `resource_limit`. Distinct from `fix_request.failure_class` which is scoped to verification/formal root causes.

`format_version` tiers:
- `"1.1"` — `fix_requests[]` and `cross_domain_iteration_count` present
- `"1.2"` — history entries carry standardized `confidence`/`failure_class`/`suggested_next_step`
- `"1.3"` — `pipeline_config.checkpoints`, `approved_checkpoints[]`, `pending_approval.type/stage/agent`; per-stage history entries (one per stage, not one per run)
- `"1.4"` — authoritative `constraints` object, stage-entry constraint validation, `pending_approval.type: "constraint_gap"`
- `"1.5"` — every history entry carries `retry_strategy` (`none|regenerate|refine|escalate`), deterministically mapped from `failure_class`; escalations include `failure_class` + actionable guidance

When `fix_requests[]` contains entries with `status=open`, the chip-design-meta `pipeline-orchestrator` is responsible for routing them to the RTL orchestrator for fixing, then re-running verification.

Atomic write protocol with multi-writer protection: acquire an exclusive lock (e.g., flock or application-level mutex) around the entire read-modify-write sequence → read `design_state.json` (or {}) and record a version/checksum → modify → write to a unique temp file (e.g., `design_state.<pid>.<uuid>.tmp`) → re-check that the version/checksum of `design_state.json` is unchanged (or retry on mismatch) → rename temp to `design_state.json` while still holding the lock → release the lock. This prevents both partial writes and lost updates from concurrent orchestrators. Apply the same pattern to `experiences.jsonl` upsert operations if multiple writers can touch it.

## How Orchestrators Use This

**Session start**: Read `<MEM>/<domain>/knowledge.md` and `<MEM>/<domain>/run_state.md`
before the first stage. `knowledge.md` provides known failure patterns and tool flags.
`run_state.md` (if present) identifies an interrupted run to resume.

**Before first stage**: Write `<MEM>/<domain>/run_state.md` with `run_id`, `design_name`,
`tool`, `start_time`, and `last_stage`. Update `last_stage` after each stage completes.

**Per stage**: Upsert (create-or-replace by `run_id`) one JSON line in
`<MEM>/<domain>/experiences.jsonl` with `signoff_achieved: false` and the metrics
available so far. On final sign-off, set `signoff_achieved: true`. Do not append a second
line for the same `run_id` — overwrite the existing line.

**Optional — claude-mem index**: If `mcp__plugin_ecc_memory__add_observations` is available
in the session, also emit each applied fix as an observation to entity
`chip-design-<domain>-fixes`. Skip silently if the tool is absent — JSONL is the canonical
record; claude-mem is a supplemental cross-session search index only.

## Distilling New Knowledge

After enough runs accumulate (default threshold: 5 records), merge new learnings back
into `knowledge.md`:

```text
/chip-design-infrastructure:memory-keeper --domain synthesis
/chip-design-infrastructure:memory-keeper --all --min-records 10
```

The `memory-keeper` skill reads the JSONL records, identifies new issue/fix patterns and
tool flags not already captured, and updates the relevant sections of `knowledge.md`
without discarding still-valid content.

## QoR Trend Analysis

Track how key metrics evolve across runs for a named design with `tools/qor_trends.py`:

```bash
# Text table for all domains where design "aes_core" appears
python3 tools/qor_trends.py --design aes_core

# WNS trend for synthesis only, with regression alerts
python3 tools/qor_trends.py --design aes_core --domain synthesis --metric wns_ns

# Save a matplotlib chart
python3 tools/qor_trends.py --design aes_core --plot --output aes_core_qor.png

# Compare area/timing across sky130 vs gf180mcu
python3 tools/qor_trends.py --design aes_core --domain synthesis --group-by pdk

# Compare Yosys vs DC for the same design on sky130, with a grouped chart
python3 tools/qor_trends.py --design aes_core --pdk sky130 --group-by tool --plot
```

Regression alerts fire automatically when a metric moves in the wrong direction between
runs (e.g. WNS degrades, coverage drops).

## Semantic / Keyword Experience Search

`tools/experience_search.py` ranks past experience records by relevance to a
natural-language query (e.g. *"what fixed WNS issues on sky130 before?"*) so an
orchestrator can retrieve prior fixes by similarity instead of reading the whole
JSONL file. It reuses the shared memory-root resolver and the same `load_records`
/ filter helpers as the other tools, so it sees exactly what the orchestrators
wrote.

Two backends share one stable contract:

- **keyword** (default, always available) — a pure-stdlib TF-IDF + cosine ranker
  over the free-text fields (`issues_encountered`, `fixes_applied`, `notes`).
  Adds value at any dataset size; needs no index or external dependency.
- **embedding** (optional, dormant) — a pluggable semantic backend that activates
  only when (a) an embedding library is wired in via `get_embedding_backend()`
  **and** (b) the domain has at least `--min-records` records (default **50**,
  per the issue #28 threshold). Vectors are cached in a stdlib `sqlite3` index
  (`<domain>/.experience_index.sqlite3`) keyed by a content hash, so re-embedding
  is incremental. Below the threshold (or with no backend), the tool transparently
  **falls back to keyword** and flags `"backend": "keyword"`, `"fell_back": true`.

```bash
# Keyword search (works today, any dataset size)
python3 tools/experience_search.py --domain synthesis \
  --query "what fixed WNS on sky130" --pdk sky130

# Machine-readable JSON (the MCP server uses this shape)
python3 tools/experience_search.py --domain synthesis \
  --query "wns closure" --json

# Warm/refresh the embedding cache once enough records accumulate (no-op
# until an embedding backend is wired in)
python3 tools/experience_search.py --domain synthesis --reindex
```

### MCP memory server

`plugins/infrastructure/tools/mcp-memory.py` exposes the same search as an MCP
stdio tool, `query_experiences`, following the protocol of the EDA tool adapters
(MCP `2024-11-05`). Register it from the template at
`plugins/infrastructure/mcp/mcp-memory.json` (server name `chip-design-memory`)
by pasting the `mcpServers` block into your `.claude/settings.json` and replacing
the placeholder repo path. The infrastructure orchestrator's `mcp_configuration`
stage resolves that path along with the tool-server configs.

### Optional orchestrator read-path

When the `query_experiences` MCP tool is available, orchestrators may call it at
session start — with this `domain`, the current goal/issue as `query`, and known
`filters` (`pdk`, `tool_used`, `design_name`) — to surface ranked prior fixes.
This **augments, never replaces**, the `knowledge.md` read: if the tool is
absent, orchestrators proceed with `knowledge.md` exactly as before (the same
skip-silently pattern as the optional claude-mem index above). All 16
orchestrators carry this optional note in their session-start memory block.
