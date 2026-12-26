# Multi-Servicer Fix Dispatch (`route_to`) — Design Spec

**Date:** 2026-12-26
**Status:** Approved (Approach A)
**Tracks:** `FUTURE_WORK.md` Item 14 (Phase 1 of post-1.11.0 roadmap)

## Intent & Why

Today, `pipeline-orchestrator` hardcodes `dispatch_to_producer` to `chip-design-rtl:rtl-design-orchestrator` and `re_verify` to `verification-orchestrator` / `formal-orchestrator`. Meanwhile, `sta-orchestrator` already has a manual cross-domain hand-off from `eco_guidance` to Physical Design (applying ECO batches) and escalates upstream for synthesis/constraint fixes.

Activating the already-reserved `fix_request.route_to` field turns cross-domain fix dispatch into a general multi-servicer loop before new adjacent domains (Item 12) or sub-agent splits (Item 13) land.

## Goals, Non-Goals, Anti-Goals

- **Goals:**
  - Constrain `fixRequest.route_to` to an explicit enum (`"rtl-design" | "synthesis" | "pd"`; absent defaults to `"rtl-design"`).
  - Extend `fixRequest.failure_class` with `"timing" | "power_area" | "drc_lvs"` and add optional `servicer_response` (keeping `rtl_response` unchanged for `rtl-design`).
  - Teach `pipeline-orchestrator` to dispatch servicers by `route_to`, verify closure via `rtl_response` (for `rtl-design`) or `servicer_response` (for `synthesis`/`pd`), and re-verify via `created_by` (adding `sta-orchestrator`).
  - Wire live `sta → pd` (ECO batch execution) and `sta → synthesis` (constraint/synthesis timing fixes) paths: `sta-orchestrator` emits `fix_request`s; `physical-design-orchestrator` and `synthesis-orchestrator` support fix-request-servicing mode.
  - Keep `format_version: "1.5"` and 100% backward compatibility with all existing fixtures and RTL/verification/formal flows.
- **Non-Goals:**
  - Adding fix-request-servicing modes to `dft`, `sta`, or new adjacent domains (deferred until a detector actively routes to them).
  - Changing `architecture.refinement_request` or `refinement_replay` semantics (architecture-level depth gaps still use `refinement_request`, not `fix_request`).
  - Changing `tools/agent_shared_sections.md` unless strictly needed (all 15 domain orchestrators stay in sync).
- **Anti-Goals:**
  - Breaking existing `design_state.fix_request.json` or any `examples/invalid/*.json` fixture.
  - Allowing `sta-orchestrator` to edit netlists/SDC/PD databases directly, or allowing a servicer to close a `fix_request` without running its domain gates.

## Constraints

- `format_version` remains `"1.5"`.
- Zero new runtime dependencies; all tests remain fast and Docker-free.
- Shared orchestrator sections stay in sync (`python3 tools/sync_agent_sections.py --check`).
- Manifest versions stay untouched (`1.11.0`, verified by `python3 tools/set_version.py --check`).
- All namespaced plugin/skill/agent references resolve (`tests/test_agent_contract.py::test_namespaced_references_resolve`).

## Approaches Considered

1. **Approach A (Selected): `route_to` dispatcher + live `sta → pd` & `sta → synthesis` paths.**
   - Activates `route_to` with a tight 3-servicer enum (`rtl-design`, `synthesis`, `pd`), adds `sta-orchestrator` as a detector/re-verifier, and adds fix-request-servicing mode to `synthesis` and `pd`.
   - Trade-off: small, focused surface area with two real, immediately useful cross-domain loops.
2. **Approach B (5-servicer table upfront: add `dft`, `sta`):**
   - Rejected because neither `dft` nor `sta` has an active automated detector routing `fix_requests` to it yet.
3. **Approach C (Dispatcher-only scaffolding):**
   - Rejected because it ships unexercised routing logic and leaves STA's ECO hand-off manual.

## Design Summary

### 1. Schema (`docs/design_state.schema.json`)
- `$defs.fixRequest.properties.route_to`: enum `["rtl-design", "synthesis", "pd"]` (optional; absent means `"rtl-design"`).
- `$defs.fixRequest.properties.failure_class`: enum `["functional", "protocol", "coverage_gap", "formal_cex", "timing", "power_area", "drc_lvs"]`.
- `$defs.fixRequest.properties.servicer_response`: `{ "type": ["object", "null"] }` (optional; populated by non-RTL servicers `synthesis` and `pd` with `{ fixed_at, diff_summary, files_changed, commit_ref }`, mirroring `rtl_response`). `rtl_response` remains in `required` (nullable: `null` for non-RTL servicers) so existing `1.5` contracts are never broken.
- Conditional schema guard (`allOf`):
  - If `status == "fixed"` and `route_to` is `"synthesis"` or `"pd"`, require `servicer_response` to be a non-null object (`required: ["fixed_at", "diff_summary", "files_changed"]`).

### 2. Pipeline Orchestrator & Skill (`plugins/meta/`)
- `dispatch_to_producer` reads `fix_request.route_to` (default `"rtl-design"`) via an explicit routing table:
  - `rtl-design` → `chip-design-rtl:rtl-design-orchestrator`
  - `synthesis` → `chip-design-synthesis:synthesis-orchestrator`
  - `pd` → `chip-design-pd:physical-design-orchestrator`
- Divergence check handles non-RTL requests as well: same `(route_to, summary)` (or same `suspected_rtl.module` + `summary` / `property_or_assertion` for RTL) as a prior `status=fixed` entry in the same `pipeline_session_id` escalates with `reason="divergence detected — same failure recurred after prior fix"`.
- `await_completion` checks `rtl_response` when `route_to` is absent/`"rtl-design"`, and `servicer_response` when `route_to` is `"synthesis"` or `"pd"`. Still-`claimed` entries are marked `abandoned` and escalated.
- `re_verify` routes by `fix_request.created_by`:
  - `verification-orchestrator` → `chip-design-verification:verification-orchestrator`
  - `formal-orchestrator` → `chip-design-formal:formal-orchestrator`
  - `sta-orchestrator` → `chip-design-sta:sta-orchestrator`
- `check_iteration_cap` checks `sta.signoff=true` (when `created_by == "sta-orchestrator"`) alongside `verification_status.signoff=true` and `formal_signoff=true`.
- Anti-recursion guard (Behaviour Rule 2) also permits `triggering_reason == "sta_escalation"`.
- Ownership rules in `plugins/meta/skills/pipeline-orchestration/SKILL.md` generalize `open→claimed` and `claimed→fixed|abandoned` ownership to the routed servicer (`rtl-design-orchestrator` | `synthesis-orchestrator` | `physical-design-orchestrator`), and document `servicer_response` and the `route_to` dispatch table.

### 3. Detector & Servicers (`sta`, `pd`, `synthesis`)
- **`sta-orchestrator` (detector + re-verifier):**
  - At `eco_guidance`, when an ECO batch is ready (≤ 2% cells), writes an open `fix_request` with `created_by: "sta-orchestrator"`, `route_to: "pd"`, `failure_class: "timing"` (or `"power_area"`), `retry_strategy: "refine"`, `rtl_response: null`, `servicer_response: null`, and ECO list / report path in `log_path` + `summary`, then escalates for pipeline dispatch (retaining existing manual-handoff note when run standalone).
  - When a timing/SDC gap is fixable at synthesis (e.g., synthesis-level constraint or logic restructuring that does not require an architecture change), emits an open `fix_request` with `route_to: "synthesis"`, `failure_class: "timing"` (or `"power_area"`). Architecture-level depth gaps still emit `architecture.refinement_request`.
  - In re-verification mode (dispatched with a `fix_request.id`), reads `pd` / `synthesis` updated netlist + SPEF, re-runs `multi_corner_analysis` → `sta_signoff`, and sets `sta.signoff=true` if clean (or opens a new `fix_request` if violations remain).
- **`physical-design-orchestrator` (servicer for `route_to: "pd"`):**
  - Reads `fix_requests` at session start. When dispatched with (or finding) an `open` entry with `route_to: "pd"`, claims it (`status=claimed`, appends `fix_request.history[]`), skips `floorplan` constraint-gap halt (fix-request-servicing mode), applies the ECO list (incremental place/route + parasitic `extraction` + DRC/LVS/LEC checks), and sets `status=fixed` with `servicer_response` (`fixed_at`, `diff_summary` with gate results, `files_changed`, `commit_ref: null`). Leaves `claimed` and escalates if gates fail or ECO exceeds 2% cells.
- **`synthesis-orchestrator` (servicer for `route_to: "synthesis"`):**
  - Reads `fix_requests` at session start. When dispatched with (or finding) an `open` entry with `route_to: "synthesis"`, claims it (`status=claimed`, appends `fix_request.history[]`), skips `constraint_setup` constraint-gap halt (fix-request-servicing mode), applies the constraint/synthesis fix, re-runs `compile_optimize`, `lec`, and `timing_area_check`, and sets `status=fixed` with `servicer_response` (`fixed_at`, `diff_summary` with gate results, `files_changed`, `commit_ref: null`). Leaves `claimed` and escalates if LEC or timing gates fail.

### 4. Documentation & Fixtures
- Positive fixtures:
  - `plugins/meta/skills/pipeline-orchestration/examples/design_state.route_to_pd.json` (STA → PD ECO fix closed with `servicer_response`)
  - `plugins/meta/skills/pipeline-orchestration/examples/design_state.route_to_synthesis.json` (STA → Synthesis timing fix closed with `servicer_response`)
- Negative fixtures under `examples/invalid/`:
  - `design_state.bad_route_to.json` (invalid `route_to: "unknown-domain"`)
  - `design_state.fixed_non_rtl_without_servicer_response.json` (`route_to: "pd"`, `status: "fixed"`, `servicer_response: null`)
- Contract tests in `tests/test_agent_contract.py` verifying schema rules, `pipeline-orchestrator` routing/re-verify tables, and `sta`/`pd`/`synthesis` fix-request hand-offs.
- Update `FUTURE_WORK.md` Item 14 to `✓ DONE` and update `docs/PIPELINE.md` Cross-Domain Loops section.
