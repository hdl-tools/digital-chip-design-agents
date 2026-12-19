---
name: memory-keeper
description: >
  Distil accumulated experience records (experiences.jsonl) into updated domain knowledge
  summaries (knowledge.md) for any chip-design domain. Run when the memory-root resolver
  reports a domain with 10 or more records since its last distillation, or on demand when a
  domain has collected new issue/fix patterns.
version: 1.0.0
author: chuanseng-ng
license: MIT
allowed-tools: Read, Write, Bash
---

# Skill: Memory Keeper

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

```text
/chip-design-infrastructure:memory-keeper [--domain <name>] [--all] [--min-records <n>] [--init]
```

- `--domain <name>` — distil a single domain (e.g. `synthesis`, `sta`, `pd`)
- `--all` — distil every domain that has an `experiences.jsonl` with enough records
- `--min-records <n>` — minimum record count to proceed (default: 5); skip domains below threshold
- `--init` — resolve and seed the central memory root, migrating any repo-local runtime data
  (runs `memory_root.py --init`); no distillation. Use once after install or to inspect the location.

If neither `--domain` nor `--all` nor `--init` is given, prompt the user to choose.

---

## Memory Root Resolution

Memory does **not** live at a fixed relative `memory/` path. The active root is resolved by
`memory_root.py` (the single source of truth that `distill.py` and `tools/qor_trends.py` import),
in this priority order (non-strict mode only):

1. an explicit `--memory-root PATH` argument
2. the `$CHIP_DESIGN_MEMORY_ROOT` environment variable
3. the central default `${XDG_DATA_HOME:-$HOME/.local/share}/chip-design-agents/digital/memory`
   (Windows: `%LOCALAPPDATA%\chip-design-agents\digital\memory`)
4. the in-repo `memory/` tree as a seed fallback (used only if the central root is unwritable)

The in-repo `memory/` tree is the version-controlled **seed**: on first resolution each
`<domain>/knowledge.md` is copied into the central root if absent (never overwriting accumulated
data; runtime `experiences.jsonl`/`run_state.md` are never seeded). Orchestrators resolve this same
root at session start and use it as `<MEM>` for every read/write. To print the resolved path:

```bash
python3 plugins/infrastructure/skills/memory-keeper/memory_root.py        # prints the root
python3 plugins/infrastructure/skills/memory-keeper/memory_root.py --init  # seed + migrate + report
```

In an installed copy the script is under the Claude Code plugin cache
(`${CLAUDE_CONFIG_DIR:-~/.claude}/plugins/cache/<marketplace>/chip-design-infrastructure/<version>/skills/memory-keeper/memory_root.py`),
and `--init` (run by every installer) also copies it to one fixed place per user,
`${XDG_DATA_HOME:-~/.local/share}/chip-design-agents/digital/bin/memory_root.py`
(Windows: `%LOCALAPPDATA%\chip-design-agents\digital\bin\memory_root.py`), so agents
installed for Copilot, Gemini, Codex or OpenCode find it too. The orchestrators' `## Memory`
section and each domain skill's Pre-run Context show the lookup.

**Distillation reminder.** When it prints the root, the resolver also lists on stderr each
domain with 10 or more experience records since memory-keeper last distilled it (a domain
never distilled counts from zero). Orchestrators relay that line; step 8 of
`distil_knowledge` resets it.

Per-project scoping (opt-out of the central store): `export CHIP_DESIGN_MEMORY_ROOT="$PWD/memory"`
(or pass `--memory-root ./memory` to the scripts).

**Project memory from an earlier release.** If the project holds a `memory/` tree with runtime
data that is not the active root, the resolver prints a warning on stderr naming both paths.
Relay it to the user, then merge one root into the other with
`memory_root.py --merge-from <other-root>` (appends missing records by `run_id`, copies
`run_state.md`/`knowledge.md` only where absent, never overwrites). See `memory/README.md`,
"Upgrading from a per-project `memory/`".

For isolated task runtimes, set `CHIP_DESIGN_MEMORY_STRICT=1` and set
`CHIP_DESIGN_MEMORY_ROOT` to an existing, canonical absolute directory owned by
that task, outside the source checkout. Also set `CHIP_DESIGN_SOURCE_ROOT` to
that original full checkout and follow Runtime Path Handoff.
A supplied explicit path must identify
the same directory; relative paths, missing roots, links, reparse points,
hardlinked files and write-probe errors are rejected. Strict resolution does
not seed or migrate memory, and `--init` is refused. The caller must pass the
same environment to child tools and the resolved absolute path to every agent.
Prepare any required seed knowledge in the task's isolated directory before
invocation; do not copy private global state. This is a filesystem preflight,
not protection against concurrent writers or arbitrary agent/tool file access:
the host must enforce isolation independently. Non-strict configured roots
also fail rather than falling back when creation fails.

---

## Purpose

Orchestrators write one JSON record to `<MEM>/<domain>/experiences.jsonl` after every run.
Over time those records accumulate issue descriptions, applied fixes, metric ranges, and
tool-flag observations. This skill reads that evidence and merges the new learnings into
`<MEM>/<domain>/knowledge.md` — the Tier-2 summary that every orchestrator reads at session
start. Without periodic distillation, knowledge.md drifts stale while the evidence log grows.

---

## Domains

Valid domain names match the original seed subdirectories under `<SRC>/memory/`:

| Domain | JSONL path |
|--------|-----------|
| `architecture` | `<MEM>/architecture/experiences.jsonl` |
| `compiler` | `<MEM>/compiler/experiences.jsonl` |
| `dft` | `<MEM>/dft/experiences.jsonl` |
| `firmware` | `<MEM>/firmware/experiences.jsonl` |
| `formal` | `<MEM>/formal/experiences.jsonl` |
| `fpga` | `<MEM>/fpga/experiences.jsonl` |
| `hls` | `<MEM>/hls/experiences.jsonl` |
| `infrastructure` | `<MEM>/infrastructure/experiences.jsonl` (opt-in; env-keyed) |
| `memory-ip` | `<MEM>/memory-ip/experiences.jsonl` |
| `meta` | `<MEM>/meta/experiences.jsonl` (pipeline-orchestrator) |
| `pd` | `<MEM>/pd/experiences.jsonl` |
| `rtl-design` | `<MEM>/rtl-design/experiences.jsonl` |
| `soc` | `<MEM>/soc/experiences.jsonl` |
| `sta` | `<MEM>/sta/experiences.jsonl` |
| `synthesis` | `<MEM>/synthesis/experiences.jsonl` |
| `verification` | `<MEM>/verification/experiences.jsonl` |

---

## Stage: load_experiences

### Domain Rules

1. Read `<MEM>/<domain>/experiences.jsonl` (one JSON object per line).
2. Count valid records. If count < `--min-records` (default 5), print a skip notice and
   stop — not enough signal to distil.
3. If the file does not exist or is empty, skip with the same notice.
4. Parse every record into an in-memory list. Ignore malformed lines (log a warning).
   `distill.py` does this step: exit 0 prints the summary, exit 2 is the skip notice
   (too few records), exit 3 is a usage error such as an unknown domain — report that as
   an error, never as a skip — and exit 1 is any other failure.
5. Group records along three axes for the analysis stage:
   - **Issues + fixes**: collect all `issues_encountered` and `fixes_applied` strings
   - **Tool flags**: scan `notes` and `fixes_applied` for explicit flag/command patterns
     (lines containing `-`, `--`, or backtick-quoted commands)
   - **Metric ranges**: for each numeric field in `key_metrics`, collect the list of values
     across all records; compute min, max, median, and the most recent value

### QoR Metrics to Evaluate
- `records_read`: total valid JSONL records parsed (target ≥ min-records threshold)
- `records_skipped`: malformed lines ignored (target: 0)
- `signoff_rate`: fraction of records where `signoff_achieved: true` (informational)

### Output

Structured summary object (in-memory) passed to `distil_knowledge`:
```json
{
  "domain": "<domain>",
  "record_count": "<n>",
  "date_range": ["<oldest ISO-8601>", "<newest ISO-8601>"],
  "signoff_rate": "<fraction>",
  "issue_fix_pairs": [{"issue": "...", "fix": "...", "count": "<n>"}],
  "tool_flag_candidates": ["<flag or command fragment>"],
  "metric_ranges": {
    "<metric_field>": {"min": "x", "max": "y", "median": "z", "latest": "w"}
  },
  "free_notes": ["<note string>"]
}
```

---

## Stage: distil_knowledge

### Domain Rules

1. Read the **existing** `<MEM>/<domain>/knowledge.md` in full.
2. Using the structured summary from `load_experiences`, identify new evidence that is
   **not already captured** in the current knowledge.md:
   - New issue/fix pairs not yet present under **Known Failure Patterns**
   - New successful flags not yet under **Successful Tool Flags**
   - PDK or tool quirks mentioned in notes not yet under **PDK / Tool Quirks**
3. For each new finding, draft a concise bullet following the style of existing entries:
   - Lead with the symptom or scenario in **bold**
   - Follow with the cause and the fix in plain prose
   - Keep each entry to 2–4 sentences maximum
4. Merge new entries **below** existing entries in the relevant section — never delete or
   overwrite an existing entry unless it directly contradicts new evidence (note the
   contradiction explicitly).
5. If the signoff rate across records is < 50%, add a note in the **Notes** section
   flagging common failure modes that did not reach signoff.
6. Update the `## Notes` section with a distillation timestamp:
   `_Last distilled: <ISO-8601 date> from <n> experience records._`
   Replace any previous such line.
7. Write the updated content back to `<MEM>/<domain>/knowledge.md`.
8. Record the distillation so the resolver's reminder resets:
   `python3 distill.py <domain> --mark-distilled` (with the same `--memory-root`, if one was
   given). It writes `<MEM>/<domain>/.distill_state.json` with the current record count.
   Skip this step if knowledge.md was not written.

### Merge Policy

| Scenario | Action |
|----------|--------|
| New issue/fix not in knowledge.md | Add under Known Failure Patterns |
| Existing entry confirmed by ≥ 3 records | Add `(confirmed across N runs)` annotation |
| Existing entry contradicted by ≥ 3 records | Strike through old text, add corrected entry |
| New tool flag observed in ≥ 2 records | Add under Successful Tool Flags |
| Single-record observation | Add only if `signoff_achieved: true` and notes are detailed |

### QoR Metrics to Evaluate
- `new_failure_patterns`: new entries added under Known Failure Patterns (target ≥ 1 if new issues exist)
- `new_tool_flags`: new entries added under Successful Tool Flags (target ≥ 1 if new flags observed)
- `existing_entries_annotated`: count of existing entries updated with confirmation or correction notes
- `contradictions_flagged`: entries where new evidence contradicts old — must never be silently overwritten

### Output Required

- Updated `<MEM>/<domain>/knowledge.md`
- Console summary: how many new entries were added per section, and how many existing
  entries were annotated or corrected

### Optional: claude-mem index
After writing `knowledge.md`, if `mcp__plugin_ecc_memory__add_observations` is available
in this session, emit each new issue/fix pair as an observation to entity
`chip-design-<domain>-fixes`. Skip this step silently if the tool is absent — `knowledge.md`
and `experiences.jsonl` are the canonical records. Do not hard-depend on claude-mem
availability.

---

## Stage: report

### Domain Rules

1. Print a per-domain distillation report:
   ```text
   Domain:        <domain>
   Records read:  <n>
   Date range:    <oldest> → <newest>
   Signoff rate:  <pct>%
   New entries:   +<k> Known Failure Patterns, +<j> Successful Tool Flags, +<i> PDK Quirks
   Annotations:   <m> existing entries updated
   knowledge.md:  <MEM>/<domain>/knowledge.md  [updated]
   ```
2. If `--all` was used, print a summary table across all processed domains.
3. If any domain was skipped (too few records), list them with their current record count.

### QoR Metrics to Evaluate
- `domains_processed`: count of domains where knowledge.md was updated (target ≥ 1)
- `domains_skipped`: count of domains below the min-records threshold (informational)

### Output Required
- Printed per-domain distillation report
- If `--all`: printed summary table across all processed and skipped domains

---

## Sign-off Checklist

- [ ] `experiences.jsonl` read; record count ≥ min-records threshold
- [ ] Structured summary produced (issue/fix pairs, metric ranges, tool flags)
- [ ] Existing `knowledge.md` read without modification during analysis
- [ ] New entries drafted in the style of existing entries
- [ ] Contradicted entries flagged, not silently overwritten
- [ ] Distillation timestamp updated in Notes section
- [ ] `knowledge.md` written back to disk
- [ ] Console report printed

---

## Example Invocations

```bash
# Distil synthesis domain (must have ≥ 5 records)
/chip-design-infrastructure:memory-keeper --domain synthesis

# Distil all domains with ≥ 10 records
/chip-design-infrastructure:memory-keeper --all --min-records 10

# Force distillation even with 3 records (debugging or early feedback)
/chip-design-infrastructure:memory-keeper --domain sta --min-records 3
```
