# Multi-Servicer Fix Dispatch (`route_to`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Activate `fix_request.route_to` multi-servicer dispatch in `pipeline-orchestrator` and wire live `sta → pd` (ECO batch) and `sta → synthesis` (constraint/synthesis timing fix) cross-domain fix loops, backed by JSON Schema validation, fixtures, and contract tests.

**Architecture:** Extend `$defs.fixRequest` in `docs/design_state.schema.json` (additive, keeping `format_version: "1.5"`) with a 3-value `route_to` enum (`rtl-design`, `synthesis`, `pd`), timing/power/DRC failure classes, and `servicer_response` for non-RTL servicers. Update `pipeline-orchestrator` and `pipeline-orchestration/SKILL.md` to dispatch via `route_to` and re-verify via `created_by` (adding `sta-orchestrator`), then wire `sta-orchestrator` (detector/re-verifier), `physical-design-orchestrator` (`route_to: "pd"` servicer), and `synthesis-orchestrator` (`route_to: "synthesis"` servicer), with full contract tests and docs.

**Tech Stack:** JSON Schema (Draft 2020-12), Markdown agent/skill specifications, Python `pytest` + `jsonschema`.

**Spec:** `docs/superpowers/specs/2026-12-26-multi-servicer-fix-dispatch-design.md`

## Global Constraints

- `format_version` MUST remain `"1.5"`; all existing positive and negative fixtures under `plugins/meta/skills/pipeline-orchestration/examples/` MUST continue to pass/fail as before.
- Absent `route_to` MUST default to `"rtl-design"` (100% backward compatibility with existing verification/formal → RTL flows).
- Zero new dependencies; all tests MUST remain fast and Docker-free.
- All 18 manifest versions MUST remain untouched (`python3 tools/set_version.py --check`).
- Shared agent sections MUST stay in sync (`python3 tools/sync_agent_sections.py --check`).
- Every namespaced `chip-design-<plugin>:<component>` reference MUST resolve (`pytest tests/test_agent_contract.py -k test_namespaced_references_resolve`).

## Review Focus

1. **Absent `route_to` legacy `fix_request`:** Existing `design_state.fix_request.json` (no `route_to`, `status: "fixed"`, `rtl_response` populated, no `servicer_response`) MUST remain valid — the conditional `servicer_response` requirement MUST NOT fire when `route_to` is absent or `"rtl-design"`. (Pinned in Task 1.)
2. **Non-RTL `status: "fixed"` with missing or null `servicer_response`:** A `route_to: "pd"` or `"synthesis"` entry marked `status: "fixed"` without a non-null `servicer_response` object (`fixed_at`, `diff_summary`, `files_changed`) MUST be rejected by the schema. (Pinned in Task 1.)
3. **Unknown `route_to` domain string:** A `fix_request` with `route_to: "unknown-domain"` (or an unimplemented domain like `"firmware"`) MUST be rejected by the schema. (Pinned in Task 1.)
4. **Non-RTL `open` or `claimed` entry with `servicer_response: null`:** An `open` or `claimed` `route_to: "pd"` / `"synthesis"` entry with `servicer_response: null` (or omitted) MUST be accepted by the schema so detectors can open requests before a servicer responds. (Pinned in Task 1.)
5. **Cross-domain divergence detection for non-RTL requests:** `pipeline-orchestrator` divergence check MUST not rely solely on `suspected_rtl.module` (which may be generic/null for PD ECOs) — it MUST also detect repeated `(route_to, summary)` within the same `pipeline_session_id`. (Pinned in Task 2.)

---

### Task 1: Schema Extension & Positive/Negative Fixtures

**Files:**
- Modify: `docs/design_state.schema.json:281-330`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/design_state.route_to_pd.json`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/design_state.route_to_synthesis.json`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.bad_route_to.json`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.fixed_non_rtl_without_servicer_response.json`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: existing `$defs.fixRequest` in `docs/design_state.schema.json`.
- Produces:
  - `$defs.fixRequest.properties.route_to` enum `["rtl-design", "synthesis", "pd"]`
  - `$defs.fixRequest.properties.failure_class` enum `["functional", "protocol", "coverage_gap", "formal_cex", "timing", "power_area", "drc_lvs"]`
  - `$defs.fixRequest.properties.servicer_response` nullable object (`fixed_at`, `diff_summary`, `files_changed`, optional `commit_ref`)
  - Conditional `allOf` rule requiring non-null `servicer_response` when `status == "fixed"` and `route_to ∈ {"synthesis", "pd"}`.

- [ ] **Step 1: Create positive and negative fixtures plus schema contract tests**

Create the two positive fixtures:
- `plugins/meta/skills/pipeline-orchestration/examples/design_state.route_to_pd.json`: `format_version: "1.5"`, `created_by: "sta-orchestrator"`, `route_to: "pd"`, `failure_class: "timing"`, `retry_strategy: "refine"`, `status: "fixed"`, `rtl_response: null`, `servicer_response: { fixed_at, diff_summary, files_changed, commit_ref: null }`, plus a second `open` entry with `route_to: "pd"`, `servicer_response: null` (verifies Review Focus #4).
- `plugins/meta/skills/pipeline-orchestration/examples/design_state.route_to_synthesis.json`: `format_version: "1.5"`, `created_by: "sta-orchestrator"`, `route_to: "synthesis"`, `failure_class: "power_area"`, `retry_strategy: "refine"`, `status: "fixed"`, `rtl_response: null`, `servicer_response: { fixed_at, diff_summary, files_changed, commit_ref: null }`.

Create the two negative fixtures:
- `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.bad_route_to.json`: `route_to: "unknown-domain"`.
- `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.fixed_non_rtl_without_servicer_response.json`: `route_to: "pd"`, `status: "fixed"`, `servicer_response: null`.

Add test `test_fix_request_route_to_schema_contract()` in `tests/test_agent_contract.py` asserting:
- `$defs.fixRequest.properties.route_to["enum"] == ["rtl-design", "synthesis", "pd"]`
- `{"timing", "power_area", "drc_lvs"}.issubset(set($defs.fixRequest.properties.failure_class["enum"]))`
- `"servicer_response"` is in `$defs.fixRequest.properties`
- Existing `design_state.fix_request.json` (absent `route_to`, no `servicer_response`) still validates cleanly.

- [ ] **Step 2: Run schema tests to verify they fail before schema edit**

Run: `pytest tests/test_agent_contract.py -k "route_to or example" -v`
Expected: FAIL (new positive fixtures fail on `failure_class: "timing"`/`"power_area"`, negative fixtures pass because `route_to` is unconstrained, and `test_fix_request_route_to_schema_contract` fails).

- [ ] **Step 3: Update `$defs.fixRequest` in `docs/design_state.schema.json`**

In `docs/design_state.schema.json`:
- Update `failure_class.enum` to `["functional", "protocol", "coverage_gap", "formal_cex", "timing", "power_area", "drc_lvs"]`.
- Update `route_to` to `{ "enum": ["rtl-design", "synthesis", "pd"], "description": "Optional dispatch target naming the servicer domain for this fix (default when absent: 'rtl-design')." }`.
- Add `servicer_response` property: `{ "type": ["object", "null"], "additionalProperties": true, "required": ["fixed_at", "diff_summary", "files_changed"], "properties": { "fixed_at": { "type": "string" }, "diff_summary": { "type": "string" }, "files_changed": { "type": "array", "items": { "type": "string" } }, "commit_ref": { "type": ["string", "null"] } } }`.
- Add `allOf` conditional on `$defs.fixRequest`: when `required: ["route_to", "status"]` with `route_to.enum: ["synthesis", "pd"]` and `status.const: "fixed"`, then `required: ["servicer_response"]` and `properties.servicer_response.type: "object"`.

- [ ] **Step 4: Run schema and fixture tests to verify they pass**

Run: `pytest tests/test_agent_contract.py -k "route_to or schema or example" -v`
Expected: PASS (all positive fixtures accepted, all negative fixtures rejected, legacy `design_state.fix_request.json` still passes).

- [ ] **Step 5: Commit**

```bash
git add docs/design_state.schema.json plugins/meta/skills/pipeline-orchestration/examples/ tests/test_agent_contract.py
git commit -m "feat(schema): constrain fix_request.route_to enum and add servicer_response"
```

---

### Task 2: Pipeline Orchestrator & Skill Multi-Servicer Dispatch

**Files:**
- Modify: `plugins/meta/agents/pipeline-orchestrator.md:129-183,400-463`
- Modify: `plugins/meta/skills/pipeline-orchestration/SKILL.md:48-130`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `$defs.fixRequest.route_to` (`"rtl-design" | "synthesis" | "pd"`), `servicer_response`, `rtl_response` from Task 1.
- Produces:
  - `dispatch_to_producer` routing table: `rtl-design` → `chip-design-rtl:rtl-design-orchestrator`, `synthesis` → `chip-design-synthesis:synthesis-orchestrator`, `pd` → `chip-design-pd:physical-design-orchestrator` (default `rtl-design` when absent).
  - `await_completion` closure check: `rtl_response` for `rtl-design`, `servicer_response` for `synthesis`/`pd`.
  - `re_verify` originator table: `verification-orchestrator` → `chip-design-verification:verification-orchestrator`, `formal-orchestrator` → `chip-design-formal:formal-orchestrator`, `sta-orchestrator` → `chip-design-sta:sta-orchestrator`.
  - `check_iteration_cap` convergence check includes `sta.signoff=true` for `created_by == "sta-orchestrator"`.
  - Anti-recursion guard permits `triggering_reason == "sta_escalation"`.

- [ ] **Step 1: Write failing contract tests in `tests/test_agent_contract.py`**

Add `test_pipeline_orchestrator_multi_servicer_route_to()` verifying:
- `dispatch_to_producer` reads `route_to` (default `rtl-design`) and maps:
  - `rtl-design` → `chip-design-rtl:rtl-design-orchestrator`
  - `synthesis` → `chip-design-synthesis:synthesis-orchestrator`
  - `pd` → `chip-design-pd:physical-design-orchestrator`
- Divergence check in `dispatch_to_producer` covers both RTL (`suspected_rtl.module` + `summary` / `property_or_assertion`) and non-RTL (`route_to` + `summary`).
- `await_completion` checks `servicer_response` for non-RTL servicers and `rtl_response` for `rtl-design`.
- `re_verify` maps `sta-orchestrator` → `chip-design-sta:sta-orchestrator`.
- `check_iteration_cap` mentions `sta.signoff=true`.
- Behaviour Rule 2 permits `sta_escalation`.
- `plugins/meta/skills/pipeline-orchestration/SKILL.md` documents the active `route_to` routing table and `servicer_response` (no longer says "NOT yet implemented" / "forward-compatible scaffolding only").

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent_contract.py::test_pipeline_orchestrator_multi_servicer_route_to -v`
Expected: FAIL.

- [ ] **Step 3: Update `plugins/meta/agents/pipeline-orchestrator.md` and `plugins/meta/skills/pipeline-orchestration/SKILL.md`**

- In `pipeline-orchestrator.md`:
  - Update `dispatch_to_producer` step 2a (divergence check for both RTL and `(route_to, summary)` non-RTL) and step 3 (routing table for `route_to` with default `rtl-design`).
  - Update `await_completion` to check `rtl_response` for `rtl-design` and `servicer_response` for `synthesis` / `pd`.
  - Update `re_verify` to add `sta-orchestrator` → `chip-design-sta:sta-orchestrator`.
  - Update `check_iteration_cap` to include `sta-orchestrator` terminal history entry and `sta.signoff=true`, plus check `input_setup`/`tool_missing` on the routed servicer's terminal entry (not only RTL).
  - Update `signoff_or_escalate` escalation branch to pull `last_summary` from `rtl_response.diff_summary` or `servicer_response.diff_summary`, and Sign-off Criteria + Behaviour Rules 2, 4, 6 to include `sta-orchestrator`, `synthesis-orchestrator`, and `physical-design-orchestrator`.
- In `plugins/meta/skills/pipeline-orchestration/SKILL.md`:
  - Update the `fix_request` JSON example and `route_to` callout to document active multi-servicer dispatch (`rtl-design`, `synthesis`, `pd`), `servicer_response` schema, and updated Ownership Rules.

- [ ] **Step 4: Run contract tests including namespaced reference check**

Run: `pytest tests/test_agent_contract.py -k "route_to or namespaced_references or pipeline" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/meta/agents/pipeline-orchestrator.md plugins/meta/skills/pipeline-orchestration/SKILL.md tests/test_agent_contract.py
git commit -m "feat(meta): implement multi-servicer fix_request dispatch via route_to"
```

---

### Task 3: Wire STA Detector/Re-Verifier & PD/Synthesis Servicer Modes

**Files:**
- Modify: `plugins/sta/agents/sta-orchestrator.md`
- Modify: `plugins/pd/agents/physical-design-orchestrator.md`
- Modify: `plugins/synthesis/agents/synthesis-orchestrator.md`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `route_to` dispatch and `servicer_response` contract from Tasks 1–2.
- Produces:
  - `sta-orchestrator`: emits `fix_request` with `created_by: "sta-orchestrator"`, `route_to: "pd"` (ECO batch ≤ 2% cells) or `route_to: "synthesis"` (synthesis/SDC timing/power fix); supports re-verification mode when invoked with `fix_request.id`.
  - `physical-design-orchestrator`: reads `fix_requests` at session start; fix-request-servicing mode for `status=open` & `route_to: "pd"` (claims, applies ECO + extraction + DRC/LVS/LEC gates, sets `status=fixed` + `servicer_response` or leaves `claimed` on failure).
  - `synthesis-orchestrator`: reads `fix_requests` at session start; fix-request-servicing mode for `status=open` & `route_to: "synthesis"` (claims, applies constraint/synthesis fix + `compile_optimize`/`lec`/`timing_area_check`, sets `status=fixed` + `servicer_response` or leaves `claimed` on failure).

- [ ] **Step 1: Write failing contract tests in `tests/test_agent_contract.py`**

Add `test_sta_pd_synthesis_route_to_handoff()` asserting:
- `sta-orchestrator.md` defines `fix_request` emission for `route_to: "pd"` (ECO batch) and `route_to: "synthesis"` (constraint/synthesis fix), keeps architecture-level depth gaps on `architecture.refinement_request`, and reads `fix_requests` in Design State Read for re-verification mode.
- `physical-design-orchestrator.md` extracts `fix_requests` in Design State Read, defines fix-request-servicing mode for `route_to: "pd"` (claim → ECO + extraction + DRC/LVS/LEC → `status=fixed` + `servicer_response`; leave `claimed` on gate failure), and writes only its claimed `fix_requests[]` entry.
- `synthesis-orchestrator.md` extracts `fix_requests` in Design State Read, defines fix-request-servicing mode for `route_to: "synthesis"` (claim → constraint/synthesis fix + LEC/timing gate → `status=fixed` + `servicer_response`; leave `claimed` on gate failure), and writes only its claimed `fix_requests[]` entry.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent_contract.py::test_sta_pd_synthesis_route_to_handoff -v`
Expected: FAIL.

- [ ] **Step 3: Update `sta-orchestrator.md`, `physical-design-orchestrator.md`, and `synthesis-orchestrator.md`**

- `plugins/sta/agents/sta-orchestrator.md`:
  - Update `eco_guidance` loop-back rule and add a Behaviour Rule for cross-domain `fix_request` emission (`route_to: "pd"` for ECO lists ≤ 2% cells; `route_to: "synthesis"` for synthesis/SDC-fixable timing/power gaps; keep architecture depth gaps on `refinement_request`) and re-verification mode on `fix_request.id`.
  - Add `fix_requests` to Design State Read (`Extract:`) and add `fix_requests[]` append note in Design State Write.
- `plugins/pd/agents/physical-design-orchestrator.md`:
  - Add Behaviour Rule for fix-request-servicing mode (`route_to: "pd"`): claim `open` entry (`status=claimed`), run incremental ECO + `extraction` + DRC/LVS/LEC checks, populate `servicer_response` with gate results and set `status=fixed` (or leave `claimed` and escalate if gates fail or ECO > 2% cells).
  - Add `fix_requests` to Design State Read (`Extract:`) and add `5a.` close-claimed-entry step in Design State Write (mirroring `rtl-design-orchestrator.md`).
- `plugins/synthesis/agents/synthesis-orchestrator.md`:
  - Add Behaviour Rule for fix-request-servicing mode (`route_to: "synthesis"`): claim `open` entry (`status=claimed`), apply SDC/synthesis fix, re-run `compile_optimize` + `lec` + `timing_area_check`, populate `servicer_response` with gate results and set `status=fixed` (or leave `claimed` and escalate if LEC/timing fails).
  - Add `fix_requests` to Design State Read (`Extract:`) and add `5a.` close-claimed-entry step in Design State Write.

- [ ] **Step 4: Run contract tests and shared-section sync check**

Run: `python3 tools/sync_agent_sections.py --check && pytest tests/test_agent_contract.py -k "route_to or handoff or stage_table" -v`
Expected: PASS (19 targets in sync, all new and existing contract tests pass).

- [ ] **Step 5: Commit**

```bash
git add plugins/sta/agents/sta-orchestrator.md plugins/pd/agents/physical-design-orchestrator.md plugins/synthesis/agents/synthesis-orchestrator.md tests/test_agent_contract.py
git commit -m "feat(domains): wire STA fix_request emission and PD/synthesis servicer modes"
```

---

### Task 4: Documentation Update (`FUTURE_WORK.md`, `docs/PIPELINE.md`) & Full Verification

**Files:**
- Modify: `FUTURE_WORK.md:366-406`
- Modify: `docs/PIPELINE.md` (Cross-Domain Loops section)

**Interfaces:**
- Consumes: completed implementation from Tasks 1–3.
- Produces: accurate documentation reflecting shipped multi-servicer `route_to` dispatch.

- [ ] **Step 1: Update `FUTURE_WORK.md` Item 14 and `docs/PIPELINE.md`**

- Mark `## 14. Multi-Servicer Fix Dispatch (\`route_to\`)` as `✓ DONE` in `FUTURE_WORK.md`, summarizing the shipped schema enum (`rtl-design`, `synthesis`, `pd`), `servicer_response`, `pipeline-orchestrator` routing/re-verify tables, and `sta → pd` / `sta → synthesis` paths.
- Update the Cross-Domain Loops section in `docs/PIPELINE.md` to document the multi-servicer `fix_request.route_to` loop (verification/formal → RTL, STA → PD ECO, STA → Synthesis).

- [ ] **Step 2: Run full repository verification gates**

Run:
```bash
python3 tools/sync_agent_sections.py --check
python3 tools/set_version.py --check
pytest tests/ -q
```
Expected:
- `19 target(s) in sync with tools/agent_shared_sections.md`
- `All 18 manifests at version 1.11.0`
- All tests pass (0 failures).

- [ ] **Step 3: Commit**

```bash
git add FUTURE_WORK.md docs/PIPELINE.md
git commit -m "docs: mark Item 14 multi-servicer fix dispatch done and update PIPELINE.md"
```
