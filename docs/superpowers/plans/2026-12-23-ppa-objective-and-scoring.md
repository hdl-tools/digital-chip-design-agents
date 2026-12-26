# Feasibility-First PPA Objective, Deterministic Scoring & Outcome-Weighted Memory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional feasibility-first PPA objective schema (`design_state.constraints.objective`), a deterministic stdlib scorer (`tools/ppa_score.py`), OpenROAD/OpenSTA power+hold wrapper telemetry, multi-metric Stage Gating and PPA-domain agent integration, outcome-weighted memory retrieval/trending, and an opt-in `sky130hd` `mac16` reference benchmark.

**Architecture:** Extend `docs/design_state.schema.json` and `plugins/meta/skills/pipeline-orchestration/SKILL.md` with backward-compatible optional objective/fidelity definitions; centralize all feasibility gating, Pareto dominance, normalized margin utility, EDAP, and `--compare-prev` verdicts in one stdlib module (`tools/ppa_score.py`); propagate multi-metric retry rules via `tools/agent_shared_sections.md` (`sync_agent_sections.py`) and update only PPA-bearing plugins; finally wire verified outcome/calibration credit into `distill.py`, `experience_search.py`, `qor_trends.py`, and `benchmarks/mac16/`.

**Tech Stack:** Python 3.11+ (stdlib only), Bash (wrappers), JSON Schema Draft 2020-12 (`jsonschema==4.23.0`), `pytest`, Verilog-2005 (`benchmarks/mac16/`, optional Docker `openroad/orfs:latest` for manual re-runs).

**Spec:** [`docs/superpowers/specs/2026-12-23-ppa-objective-and-scoring-design.md`](../specs/2026-12-23-ppa-objective-and-scoring-design.md)

## Global Constraints

- Zero external runtime dependencies: all scripts under `tools/` and `plugins/infrastructure/tools/` must use Python 3.11+ stdlib and Bash only.
- Shared orchestrator sections live exclusively in `tools/agent_shared_sections.md` and are synced via `python3 tools/sync_agent_sections.py` (enforced by `--check`).
- Installer parity: `tools/ppa_score.py` must be listed in `plugins/infrastructure/skills/memory-keeper/memory_root.py` (`RUNTIME_ENTRIES`), `package.json` (`files`), `docs/INSTALL.md`, and `tests/test_installers.py`.
- Keep `format_version: "1.5"` — `constraints.objective` and `$defs.archCandidate` scoring fields are strictly optional and must never trigger `constraint_gap` when absent.
- Hard sign-off gates (`verified == true`, functional/LEC/DRC/hold/setup) are non-negotiable feasibility filters; below-`min_fidelity` candidates remain scorable for screening but must always carry `"authoritative": false`.
- Non-PPA plugins (`verification`, `formal`, `dft`, `soc`, `compiler`, `firmware`) must NOT receive PPA-objective rules (only the synced `stage-gating` block).
- Fast PR CI (`pytest -q`, `validate.yml`) must stay Docker-free and preserve all 1,147 existing passing tests.

## Review Focus

1. **Degenerate timing math in `tools/ppa_score.py`:** `clk_mhz <= 0` or `wns_ns >= 1000.0 / clk_mhz` makes `period - wns_ns <= 0` — must not divide by zero or produce negative/infinite `fmax_mhz`; mark candidate infeasible (`invalid:wns_ns`) with `fmax_mhz: null`. *(Tested in Task 2)*
2. **Custom profile weight edge cases:** `{perf: 0, power: 0, area: 0}` must fail JSON Schema validation and exit `2` in `ppa_score.py`; unnormalized positive custom weights (e.g. `{perf: 2, power: 1, area: 1}`) must normalize to sum `1.0` rather than inflating `utility_score`. *(Tested in Tasks 1 & 2)*
3. **Power report unit variants and subgroups in `wrap-openroad.sh` / `wrap-opensta.sh`:** `report_power` outputs scientific notation (`1.75e-03`) in `W`, `mW`, `uW`, or `nW` and includes subgroup rows (`Clock`, `Sequential`, `Combinational`) above `Total` — wrappers must parse the `Total` row, convert cleanly to `mW`, and never crash on `0.00e+00` or `N/A`. *(Tested in Task 3)*
4. **Null budgets / single-feasible comparison runs in `tools/ppa_score.py`:** When `area.area_um2` or `power.power_mw` is `null` (comparison runs), `weighted` mode must fall back to relative min-max normalization (`"relative_normalization": true`) and assign `0.0` margin when all feasible runs share the same value (including a single feasible run) without `ZeroDivisionError`. *(Tested in Task 2)*
5. **Malformed agent-authored metric values in memory/trending tools:** `None`, `bool`, strings (`"N/A"`), or `NaN`/`Inf` in `key_metrics.qor_delta`, `ppa_score`, or `proxy_error_pct` must degrade silently to neutral weight `1.0` / skipped datum in `experience_search.py`, `distill.py`, and `qor_trends.py`. *(Tested in Tasks 7, 8, 9)*

---

## File Structure Map

| File | Action | Responsibility |
|---|---|---|
| `docs/design_state.schema.json` | Modify | Add `$defs.fidelityLevel`, `$defs.constraintsObjective`, `constraints.properties.objective`, optional `$defs.archCandidate` scoring fields |
| `plugins/meta/skills/pipeline-orchestration/SKILL.md` | Modify | Document `constraints.objective` schema, defaults, and non-required status |
| `plugins/meta/skills/pipeline-orchestration/examples/*.json` | Create | Positive (`design_state.ppa_objective.json`) and 3 negative fixtures under `examples/invalid/` |
| `tools/ppa_score.py` | Create | Stdlib deterministic scorer (`ppa`, `architecture`, `hls`), ORFS JSON reader, Pareto + utility + EDAP, `--compare-prev` verdict engine |
| `plugins/infrastructure/skills/memory-keeper/memory_root.py` | Modify | Register `tools/ppa_score.py` in `RUNTIME_ENTRIES` |
| `package.json`, `docs/INSTALL.md`, `tests/test_installers.py` | Modify | Package & verify `tools/ppa_score.py` in npm tarball and runtime tree |
| `tests/conftest.py`, `tests/test_ppa_score.py` | Modify/Create | Module fixture and full unit test matrix for `tools/ppa_score.py` |
| `plugins/infrastructure/tools/wrap-openroad.sh`, `wrap-opensta.sh` | Modify | Extract `power_mw` (+ breakdown), `hold_wns_ns`, and `stdcell_area_um2` |
| `tests/test_wrappers.py` | Modify | Test power unit conversion, hold WNS, subgroup safety, unverified guard |
| `tools/agent_shared_sections.md` + 15 domain agents | Modify/Sync | Refine `stage-gating` item 7 for multi-metric retries; run `sync_agent_sections.py` |
| `plugins/{architecture,synthesis,pd,sta,hls}/...` | Modify | Integrate `constraints.objective`, `ppa_score.py`, two-fidelity rule (`cts_proxy` → `signoff`) |
| `plugins/{rtl-design,fpga,memory-ip}/skills/*/SKILL.md` | Modify | Light read-only `constraints.objective` guidance |
| `tests/test_agent_contract.py` | Modify | Contract assertions for new objective/two-fidelity rules and untouched non-PPA domains |
| `memory/README.md`, `plugins/infrastructure/skills/memory-keeper/distill.py` | Modify | Document & distill `ppa_score`, `edap_pj_ns_mm2`, `calibration_summary`, `outcome_stats` |
| `tools/experience_search.py`, `plugins/infrastructure/tools/mcp-memory.py` | Modify | Outcome-weighted ranking (`outcome_weight=True` / `--no-outcome-weight`) |
| `tools/qor_trends.py` | Modify | Track `ppa_score`/`edap_pj_ns_mm2`; annotate valid `TRADEOFF` moves |
| `benchmarks/mac16/*`, `FUTURE_WORK.md` | Create/Modify | Opt-in `sky130hd` reference benchmark, normalized `baseline_sky130hd.json`, roadmap update |

---

### Task 1: Schema & Authoritative Spec for `constraints.objective`

**Files:**
- Modify: `docs/design_state.schema.json:76,194-210`
- Modify: `plugins/meta/skills/pipeline-orchestration/SKILL.md:161-251`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/design_state.ppa_objective.json`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.bad_objective_mode.json`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.custom_objective_no_weights.json`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.custom_objective_zero_weights.json`
- Create: `plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.bad_fidelity.json`
- Test: `tests/test_agent_contract.py` (or existing schema validation command from `.github/workflows/validate.yml`)

**Interfaces:**
- Produces:
  - `$defs.fidelityLevel`: enum `["analytical_est", "mcpat_est", "floorplan_proxy", "cts_proxy", "signoff"]`
  - `$defs.constraintsObjective`: optional object under `constraints.objective` with `mode`, `profile`, `weights`, `min_fidelity`
  - Optional `$defs.archCandidate` properties: `ppa_score` (`number | null`), `pareto_optimal` (`boolean | null`), `fidelity` (`$defs.fidelityLevel | null`)

- [ ] **Step 1: Create the positive and 4 negative `design_state` example fixtures**

Create:
1. `examples/design_state.ppa_objective.json`: valid `format_version: "1.5"` state with `constraints.objective = {"mode": "weighted", "profile": "low_power", "min_fidelity": "cts_proxy"}` and an `architecture.candidates[]` entry carrying `ppa_score: 0.5201`, `pareto_optimal: true`, `fidelity: "cts_proxy"`.
2. `examples/invalid/design_state.bad_objective_mode.json`: `constraints.objective.mode = "maximize"` (not in enum).
3. `examples/invalid/design_state.custom_objective_no_weights.json`: `constraints.objective = {"mode": "weighted", "profile": "custom"}` (missing `weights`).
4. `examples/invalid/design_state.custom_objective_zero_weights.json`: `constraints.objective = {"mode": "weighted", "profile": "custom", "weights": {"perf": 0, "power": 0, "area": 0}}` (all-zero weights — Review Focus #2).
5. `examples/invalid/design_state.bad_fidelity.json`: `constraints.objective.min_fidelity = "post_route"` (not in `$defs.fidelityLevel`).

- [ ] **Step 2: Run schema validator to verify the 4 negative fixtures currently fail to reject**

Run:
```bash
python3 - <<'PY'
import glob, json, jsonschema
schema = json.load(open("docs/design_state.schema.json"))
for p in sorted(glob.glob("plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.*objective*.json")
                + glob.glob("plugins/meta/skills/pipeline-orchestration/examples/invalid/design_state.bad_fidelity.json")):
    try:
        jsonschema.validate(json.load(open(p)), schema)
        print("UNEXPECTED PASS:", p)
    except jsonschema.ValidationError:
        print("REJECTED:", p)
PY
```
Expected: All 4 print `UNEXPECTED PASS` (because `constraints` currently has `additionalProperties: true` with no `objective` sub-schema).

- [ ] **Step 3: Add `$defs.fidelityLevel`, `$defs.constraintsObjective`, and optional `$defs.archCandidate` scoring fields in `docs/design_state.schema.json`**

In `docs/design_state.schema.json`:
- Under `properties.constraints`: keep `"additionalProperties": true`, add `"properties": { "objective": { "$ref": "#/$defs/constraintsObjective" } }`.
- Add `$defs.fidelityLevel`: `{"enum": ["analytical_est", "mcpat_est", "floorplan_proxy", "cts_proxy", "signoff"]}`.
- Add `$defs.constraintsObjective`:
  - `mode`: `{"enum": ["satisfice", "pareto", "weighted"]}`
  - `profile`: `{"enum": ["balanced", "low_power", "high_perf", "low_area", "custom"]}`
  - `weights`: object with `required: ["perf", "power", "area"]`, each `{"type": "number", "minimum": 0}`, plus `"anyOf"` requiring at least one of `perf`/`power`/`area` to have `"exclusiveMinimum": 0` (rejects all-zero weights).
  - `min_fidelity`: `{"$ref": "#/$defs/fidelityLevel"}`
  - `if` `profile == "custom"` `then` `required: ["weights"]`.
- Under `$defs.archCandidate.properties`: add optional `ppa_score` (`["number", "null"]`), `pareto_optimal` (`["boolean", "null"]`), `fidelity` (`{"oneOf": [{"type": "null"}, {"$ref": "#/$defs/fidelityLevel"}]}`).

- [ ] **Step 4: Document `constraints.objective` in `plugins/meta/skills/pipeline-orchestration/SKILL.md`**

Add the `objective` sub-object under `### Constraints Schema (authoritative)` (with defaults `mode: "satisfice"`, `profile: "balanced"`, `min_fidelity: "cts_proxy"`), and state explicitly under `#### Required vs. optional constraints` that `objective` is strictly optional and never triggers `constraint_gap`.

- [ ] **Step 5: Verify all positive and negative schema fixtures pass**

Run:
```bash
python3 - <<'PY'
import glob, json, sys, jsonschema
schema = json.load(open("docs/design_state.schema.json"))
v = jsonschema.Draft202012Validator(schema)
for p in sorted(glob.glob("plugins/meta/skills/pipeline-orchestration/examples/*.json")):
    errs = list(v.iter_errors(json.load(open(p))))
    assert not errs, f"{p}: {errs}"
for p in sorted(glob.glob("plugins/meta/skills/pipeline-orchestration/examples/invalid/*.json")):
    errs = list(v.iter_errors(json.load(open(p))))
    assert errs, f"invalid fixture unexpectedly passed: {p}"
print("All positive and negative fixtures validated cleanly.")
PY
```
Expected: `All positive and negative fixtures validated cleanly.`

- [ ] **Step 6: Commit Task 1**

```bash
git add docs/design_state.schema.json plugins/meta/skills/pipeline-orchestration/SKILL.md plugins/meta/skills/pipeline-orchestration/examples/
git commit -m "feat(schema): add optional constraints.objective and fidelityLevel schema"
```

---

### Task 2: Deterministic PPA Scorer (`tools/ppa_score.py`) & Installer Packaging

**Files:**
- Create: `tools/ppa_score.py`
- Modify: `tests/conftest.py` (add `ppa_score` fixture)
- Create: `tests/test_ppa_score.py`
- Modify: `plugins/infrastructure/skills/memory-keeper/memory_root.py:113-122` (`RUNTIME_ENTRIES`)
- Modify: `package.json:12-22` (`files`)
- Modify: `docs/INSTALL.md:135-148`
- Modify: `tests/test_installers.py:163-166`

**Interfaces:**
- Consumes: Canonical nested `design_state.constraints` (`clock.clk_mhz`, `timing.*`, `area.area_um2`, `power.power_mw`, `hls.*`, `objective.*`) from Task 1.
- Produces (`tools/ppa_score.py`):
  - Constants: `FIDELITY_ORDER: dict[str, int]`, `PROFILES: dict[str, dict[str, float]]`
  - `resolve_weights(objective: dict | None, profile_override: str | None = None) -> dict[str, float]` (normalizes positive weights to sum `1.0`; raises `ValueError` on all-zero/negative weights)
  - `load_orfs_candidate(name: str, work_dir: Path, *, fidelity: str = "signoff", clk_mhz: float, platform: str | None = None, area_metric: str = "stdcell") -> dict`
  - `check_feasibility(run: dict, constraints: dict, *, domain: str = "ppa", fidelity: str = "signoff", comparison_run: bool = False) -> list[str]`
  - `evaluate_candidates(runs: list[dict], constraints: dict, *, domain: str = "ppa", profile: str | None = None, min_fidelity: str | None = None, comparison_run: bool = False) -> dict`
  - `compare_prev(prev: dict, curr: dict, constraints: dict, *, domain: str = "ppa", profile: str | None = None, comparison_run: bool = False, eps: float = 1e-4) -> dict` (returns `{"verdict": "improved"|"pareto_tradeoff"|"no_progress"|"regressed"|"infeasible", "deltas": {...}, "prev": ..., "curr": ..., "reason": "..."}`)
  - CLI `main(argv: list[str] | None = None) -> int` supporting `--design-state`, `--constraints`, `--candidates`, `--orfs-run NAME=DIR`, `--domain {ppa,architecture,hls}`, `--profile {balanced,low_power,high_perf,low_area,custom,all}`, `--fidelity`, `--min-fidelity`, `--require-signoff`, `--area-metric {stdcell,die}`, `--compare-prev PREV --curr CURR`, `--json`.

- [ ] **Step 1: Add `ppa_score` fixture to `tests/conftest.py` and write failing unit tests in `tests/test_ppa_score.py`**

Add tests in `tests/test_ppa_score.py` covering:
1. `test_hard_feasibility_gates_disqualify_timing_drc_unverified_and_functional`: negative WNS, `drc_violations > 0` at `signoff`, `verified: false`, `functional_pass: false` all yield `feasible: false` and rank below feasible candidates even with lowest power.
2. `test_degenerate_wns_above_clock_period_is_infeasible_not_crash` *(Review Focus #1)*: `clk_mhz=125.0`, `wns_ns=9.0` yields `feasible: false`, `"invalid:wns_ns"` in violations, `fmax_mhz is None` (no ZeroDivisionError).
3. `test_custom_weights_normalize_and_all_zero_raises` *(Review Focus #2)*: `{"perf": 2, "power": 1, "area": 1}` normalizes to `{0.5, 0.25, 0.25}`; `{0, 0, 0}` raises `ValueError` and CLI returns exit code `2`.
4. `test_null_budgets_relative_normalization_and_single_run` *(Review Focus #4)*: `area_um2: null, power_mw: null` sets `relative_normalization: True` and succeeds for both 1 feasible candidate (margin `0.0`) and 2 feasible candidates.
5. `test_fidelity_below_min_fidelity_is_scorable_but_not_authoritative`: `floorplan_proxy` under `min_fidelity="cts_proxy"` stays `feasible: True` with `authoritative: False` and non-empty `fidelity_warning`; `cts_proxy` and `signoff` have `authoritative: True`.
6. `test_architecture_domain_scores_design_state_candidates`: `--domain architecture` validates `freq_mhz >= clk_mhz`, waives `wns_ns`/`verified`, always marks `authoritative: False`.
7. `test_hls_domain_feasibility_pareto_and_renormalized_weights`: `--domain hls` enforces `cosim_match`, `latch_count == 0`, `hls.target_latency_cycles`, `hls.target_ii`, waives `wns_ns`/`power_mw`, computes Pareto over `(latency, ii, dsp_count)` and `edap_pj_ns_mm2 is None`.
8. `test_orfs_loader_derives_fmax_from_wns_prefers_stdcell_and_reads_5_2_drc`: synthetic ORFS `logs/sky130hd/mac/base/{2_1_floorplan,4_1_cts,5_2_route,6_report}.json` with inverted `finish__timing__fmax` verifies `fmax_mhz` derives from `wns_ns`, `area_um2` reads `*__stdcell` (unless `area_metric="die"`), and `drc_violations` comes from `5_2_route.json` (and is excused at `cts_proxy`).
9. `test_compare_prev_full_verdict_table`: verifies all 12 rows of the Spec Section 1.2 verdict table (`infeasible→feasible="improved"`, `feasible→infeasible="regressed"`, `infeasible→less_infeasible="improved"`, `infeasible→binary_gate_broken="regressed"`, `infeasible→mixed_tradeoff="infeasible"`, `feasible→Pareto_dom="improved"`, `weighted` non-dominated up/down, `pareto` non-dominated `"pareto_tradeoff"`, `satisfice` `"no_progress"`).
10. `test_cli_exit_codes_and_bundle_vs_bare_candidates`: verifies exit `0` (feasible), `1` (all infeasible), `2` (invalid weights/args), and both self-contained bundle and bare list + `--constraints`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_ppa_score.py -v`
Expected: FAIL (`FileNotFoundError` for `tools/ppa_score.py`).

- [ ] **Step 3: Implement `tools/ppa_score.py`**

Implement the exact public API and CLI contract defined in **Interfaces** and Spec Section 1.2 (stdlib only: `argparse`, `json`, `math`, `sys`, `pathlib`, `typing`). Make `chmod +x tools/ppa_score.py`.

- [ ] **Step 4: Wire `tools/ppa_score.py` into installer packaging & docs**

Update:
- `plugins/infrastructure/skills/memory-keeper/memory_root.py`: add `"tools/ppa_score.py"` to `RUNTIME_ENTRIES` and update module docstring.
- `package.json`: add `"tools/ppa_score.py"` to `files`.
- `docs/INSTALL.md`: list `ppa_score.py` alongside `experience_search.py` and `qor_trends.py`.
- `tests/test_installers.py`: add `"tools/ppa_score.py"` to `_assert_runtime_tree`'s `for rel in (...)` assertion.

- [ ] **Step 5: Run `test_ppa_score.py`, `test_installers.py`, and `test_memory_root.py`**

Run: `pytest tests/test_ppa_score.py tests/test_installers.py tests/test_memory_root.py -v`
Expected: All PASS.

- [ ] **Step 6: Commit Task 2**

```bash
git add tools/ppa_score.py tests/conftest.py tests/test_ppa_score.py plugins/infrastructure/skills/memory-keeper/memory_root.py package.json docs/INSTALL.md tests/test_installers.py
git commit -m "feat(tools): add stdlib feasibility-first PPA scorer and package in runtime installers"
```

---

### Task 3: Wrapper Telemetry Upgrades (`wrap-openroad.sh` & `wrap-opensta.sh`)

**Files:**
- Modify: `plugins/infrastructure/tools/wrap-openroad.sh:33-69`
- Modify: `plugins/infrastructure/tools/wrap-opensta.sh:38-71`
- Test: `tests/test_wrappers.py`

**Interfaces:**
- Produces (additive `summary` fields in wrapper JSON):
  - `wrap-openroad.sh`: `hold_wns_ns` (`float`), `stdcell_area_um2` (`float`), `power_mw` (`float`), `power_breakdown_mw` (`{"internal": float, "switching": float, "leakage": float}`)
  - `wrap-opensta.sh`: `hold_wns_ns` (`float`), `power_mw` (`float`), `power_breakdown_mw` (`{"internal": float, "switching": float, "leakage": float}`)

- [ ] **Step 1: Add failing wrapper tests in `tests/test_wrappers.py`**

Add tests for `openroad` and `opensta`:
1. `test_openroad_parses_power_hold_and_area`: fake log containing `wns 0.574`, `tns 0.000`, `hold wns 0.479` (and OpenROAD `worst slack min 0.479` form), `Design area 12866 u^2 44% utilization.`, and a full OpenSTA/OpenROAD `report_power` table with `Sequential`, `Combinational`, `Clock`, `Macro`, and `Total 1.02e-03 7.32e-04 5.86e-09 1.75e-03 100.0%` (default Watts) → asserts `summary["power_mw"] == pytest.approx(1.75, rel=1e-3)`, `summary["hold_wns_ns"] == pytest.approx(0.479)`, `summary["stdcell_area_um2"] == pytest.approx(12866.0)`, `verified is True`.
2. `test_opensta_parses_power_units_and_handles_zero_or_na` *(Review Focus #3)*: tests `mW`, `uW`, `nW`, and `W` unit suffixes, `0.00e+00`, and `N/A` cells without crashing, verifying subgroup rows (`Clock`) are never mistaken for `Total`.
3. Confirm existing `test_empty_output_with_exit_0_is_not_a_pass` still holds when no metrics appear.

- [ ] **Step 2: Run new wrapper tests to verify they fail**

Run: `pytest tests/test_wrappers.py -k "power_hold or power_units" -v`
Expected: FAIL (`KeyError: 'power_mw'`).

- [ ] **Step 3: Implement power, hold WNS, and area parsing in `wrap-openroad.sh` and `wrap-opensta.sh`**

In both embedded Python blocks:
- Match `hold_wns_ns` from `(?:hold\s+wns|worst\s+slack\s+min)\s+([-\d.]+)` (case-insensitive).
- Match `report_power` `Total` row (`^\s*Total\s+([\deE.+\-]+)\s+([\deE.+\-]+)\s+([\deE.+\-]+)\s+([\deE.+\-]+)` with optional unit header/suffix `W|mW|uW|nW`; default OpenSTA/OpenROAD unit is `W` → multiply by `1000.0` to get `mW`, or scale `mW: 1.0`, `uW: 1e-3`, `nW: 1e-6`).
- In `wrap-openroad.sh`: also match `Design area\s+([\d.]+)\s+u\^2` into `summary["stdcell_area_um2"]`.
- Include the new markers in `evidence` so a power-only or hold-only run is legitimately `verified: true` while empty/noise logs stay `verified: false`.

- [ ] **Step 4: Run full wrapper test suite**

Run: `pytest tests/test_wrappers.py -v`
Expected: All PASS.

- [ ] **Step 5: Commit Task 3**

```bash
git add plugins/infrastructure/tools/wrap-openroad.sh plugins/infrastructure/tools/wrap-opensta.sh tests/test_wrappers.py
git commit -m "feat(wrappers): extract power_mw, hold_wns_ns, and stdcell_area_um2 in openroad/opensta wrappers"
```

---

### Task 4: Shared Stage Gating Item 7 Refinement & Agent Sync

**Files:**
- Modify: `tools/agent_shared_sections.md:208-233` (`<!-- BLOCK stage-gating -->`)
- Sync: all 15 domain orchestrators under `plugins/*/agents/*-orchestrator.md` (via `tools/sync_agent_sections.py`)
- Test: `tests/test_sync_agent_sections.py`, `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `tools/ppa_score.py --compare-prev` verdict contract (`improved`, `pareto_tradeoff`, `no_progress`, `regressed`, `infeasible`) from Task 2 and `design_state.constraints.objective.mode` from Task 1.
- Produces: Synced `## Stage Gating and Escalation` item 7 across all domain orchestrators.

- [ ] **Step 1: Add contract test in `tests/test_agent_contract.py` for multi-metric Stage Gating wording**

Add a test asserting that `tools/agent_shared_sections.md` (`stage-gating` block) references `tools/ppa_score.py --compare-prev` for `constraints.objective.mode` in `pareto`/`weighted` and explicitly states that hard-gate regressions (`verified: false`, feasible → infeasible) always revert.

- [ ] **Step 2: Run the new contract test to verify it fails**

Run: `pytest tests/test_agent_contract.py -k "stage_gating_ppa" -v`
Expected: FAIL.

- [ ] **Step 3: Update `tools/agent_shared_sections.md` item 7 and run `sync_agent_sections.py`**

Under item 7's `Regression` bullet in `tools/agent_shared_sections.md`:
- Keep existing single-metric rule as the default (`constraints.objective` absent or `mode: "satisfice"`).
- Add a concise sub-rule for `constraints.objective.mode` in `"pareto"` or `"weighted"`: evaluate retries with `tools/ppa_score.py --compare-prev` — hard-gate regressions (`verified: false`, functional/LEC/DRC/hold violations, feasible → infeasible) always revert; `"improved"` (including infeasible → less-infeasible violation reduction) and `"pareto_tradeoff"` (new non-dominated frontier point in `pareto` mode) count as progress; `"regressed"` reverts; `"no_progress"` counts toward the 2-iteration halt; `"infeasible"` (mixed violation trade-off) triggers root-cause or escalation.
- Keep **Moved target** unchanged.
- Run: `python3 tools/sync_agent_sections.py`

- [ ] **Step 4: Run sync check and contract tests**

Run: `python3 tools/sync_agent_sections.py --check && pytest tests/test_sync_agent_sections.py tests/test_agent_contract.py -q`
Expected: Exit `0`, all PASS.

- [ ] **Step 5: Commit Task 4**

```bash
git add tools/agent_shared_sections.md plugins/*/agents/*.md tests/test_agent_contract.py
git commit -m "feat(agents): add multi-metric PPA progress semantics to shared Stage Gating item 7"
```

---

### Task 5: Primary PPA Domain Integration (`architecture`, `synthesis`, `pd`)

**Files:**
- Modify: `plugins/architecture/agents/architecture-orchestrator.md`, `plugins/architecture/skills/architecture/SKILL.md`
- Modify: `plugins/synthesis/agents/synthesis-orchestrator.md`, `plugins/synthesis/skills/logic-synthesis/SKILL.md`
- Modify: `plugins/pd/agents/physical-design-orchestrator.md`, `plugins/pd/skills/physical-design/SKILL.md`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `constraints.objective` (Task 1), `tools/ppa_score.py` (Task 2), updated `wrap-openroad.sh` summary fields (Task 3), updated Stage Gating item 7 (Task 4).
- Produces: Objective-aware, two-fidelity (`cts_proxy` → `signoff`) rules in the three primary PPA orchestrators and skills.

- [ ] **Step 1: Add contract tests in `tests/test_agent_contract.py` for `architecture`, `synthesis`, and `pd`**

Assert:
1. `architecture-orchestrator.md` and `plugins/architecture/skills/architecture/SKILL.md` reference `constraints.objective` (explicitly optional — never `constraint_gap`), `ppa_score.py --domain architecture`, candidate `fidelity`/`ppa_score`, and indicative/uncalibrated proxy warning.
2. `synthesis-orchestrator.md` and `plugins/synthesis/skills/logic-synthesis/SKILL.md` reference `constraints.objective`, `ppa_score.py --compare-prev`, `floorplan_proxy` caution (power underestimate / post-route area inflation), and verifying recipe knobs by measurement.
3. `physical-design-orchestrator.md` and `plugins/pd/skills/physical-design/SKILL.md` reference `constraints.objective`, two-fidelity screening at post-CTS (`4_1_cts.json` / `cts_proxy`) before promoting Pareto winners to full route (`signoff`), and `power_mw`/`hold_wns_ns` from `wrap-openroad.sh`.

- [ ] **Step 2: Run new contract tests to verify they fail**

Run: `pytest tests/test_agent_contract.py -k "ppa_objective_primary_domains" -v`
Expected: FAIL.

- [ ] **Step 3: Update `architecture`, `synthesis`, and `pd` orchestrators and skills**

Apply the exact domain changes in Spec Section 2.2 (keeping `architecture-orchestrator.md`'s Design State template backward-compatible with optional `"objective": { "mode": "satisfice" }`, and preserving all existing required sections checked by `.github/workflows/validate.yml`).

- [ ] **Step 4: Run contract tests and validate-skill checks**

Run: `pytest tests/test_agent_contract.py -q && python3 tools/sync_agent_sections.py --check`
Expected: All PASS.

- [ ] **Step 5: Commit Task 5**

```bash
git add plugins/architecture/ plugins/synthesis/ plugins/pd/ tests/test_agent_contract.py
git commit -m "feat(domains): integrate PPA objective scoring and two-fidelity screening in architecture, synthesis, and pd"
```

---

### Task 6: Supporting & Light Domain Integration (`sta`, `hls`, `rtl-design`, `fpga`, `memory-ip`)

**Files:**
- Modify: `plugins/sta/agents/sta-orchestrator.md`, `plugins/sta/skills/sta/SKILL.md`
- Modify: `plugins/hls/agents/hls-orchestrator.md`, `plugins/hls/skills/hls/SKILL.md`
- Modify: `plugins/rtl-design/skills/rtl-design/SKILL.md`
- Modify: `plugins/fpga/skills/fpga-emulation/SKILL.md`
- Modify: `plugins/memory-ip/skills/memory-ip-design/SKILL.md`
- Test: `tests/test_agent_contract.py`

**Interfaces:**
- Consumes: `constraints.objective`, `tools/ppa_score.py --domain hls`, updated `wrap-opensta.sh` fields.
- Produces: Objective-aware ECO/HLS/tie-breaker guidance while keeping non-PPA domains strictly untouched.

- [ ] **Step 1: Add contract tests in `tests/test_agent_contract.py`**

Assert:
1. `sta` references `constraints.objective` for ECO tie-breaking and `wrap-opensta.sh` `power_mw`/`hold_wns_ns`.
2. `hls` references `constraints.objective` and `ppa_score.py --domain hls` under hard `cosim_match`/`latch_count` gates.
3. `rtl-design`, `fpga`, `memory-ip` skills reference `constraints.objective` as optional read-only context.
4. Negative boundary test: none of `verification`, `formal`, `dft`, `soc`, `compiler`, `firmware` `SKILL.md` files mention `ppa_score.py` or `constraints.objective`.

- [ ] **Step 2: Run new contract tests to verify they fail**

Run: `pytest tests/test_agent_contract.py -k "ppa_objective_supporting_or_untouched" -v`
Expected: FAIL.

- [ ] **Step 3: Apply concise domain updates to `sta`, `hls`, `rtl-design`, `fpga`, `memory-ip`**

Apply Spec Section 2.2 edits verbatim in scope, without adding any mandatory constraint gates.

- [ ] **Step 4: Run contract tests**

Run: `pytest tests/test_agent_contract.py -q`
Expected: All PASS.

- [ ] **Step 5: Commit Task 6**

```bash
git add plugins/sta/ plugins/hls/ plugins/rtl-design/ plugins/fpga/ plugins/memory-ip/ tests/test_agent_contract.py
git commit -m "feat(domains): add PPA objective guidance to sta, hls, rtl-design, fpga, and memory-ip"
```

---

### Task 7: Outcome & Calibration Fields in Memory Schema and `distill.py`

**Files:**
- Modify: `memory/README.md`
- Modify: `plugins/infrastructure/skills/memory-keeper/distill.py:53-125,204-278`
- Test: `tests/test_distill.py`

**Interfaces:**
- Produces (`distill.py`):
  - `METRIC_FIELDS` updated with `"ppa_score"`, `"edap_pj_ns_mm2"` for `architecture`, `synthesis`, `pd`, `sta`, `hls`.
  - `compute_outcome_stats(records: list[dict]) -> dict` returning `{"signoff_rate": float | None, "median_qor_delta": float | None, "qor_delta_count": int}`.
  - `compute_calibration_summary(records: list[dict]) -> dict` returning per-key medians over `key_metrics.proxy_error_pct` (ignoring non-numeric, `bool`, `NaN`/`Inf` values).
  - Both included in `distill.py` CLI JSON output when non-empty (or always present with nulls/empty dict without breaking existing keys).

- [ ] **Step 1: Add failing tests in `tests/test_distill.py`**

Add tests:
1. `test_ppa_domains_register_ppa_score_and_edap`: checks `"ppa_score"` and `"edap_pj_ns_mm2"` in `distill.METRIC_FIELDS` for `architecture`, `synthesis`, `pd`, `sta`, `hls`.
2. `test_outcome_stats_and_calibration_summary_compute_medians`: feeds 3 records with `signoff_achieved` (`True, True, False`), `qor_delta` (`0.1, 0.3, -0.05`), and `proxy_error_pct` (`{"area": -8.0, "power": -35.0}`, `{"area": -6.0, "power": -39.0}`) and asserts exact medians (`signoff_rate == pytest.approx(2/3)`, `median_qor_delta == 0.1`, `calibration_summary["area"]["median"] == -7.0`, `calibration_summary["power"]["median"] == -37.0`).
3. `test_malformed_qor_delta_and_proxy_error_ignored` *(Review Focus #5)*: feeds `qor_delta: True`, `qor_delta: "N/A"`, `qor_delta: float("nan")`, `proxy_error_pct: {"area": None, "power": "bad"}` and asserts clean handling with `qor_delta_count == 0` and no crash.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_distill.py -v`
Expected: FAIL (`AttributeError: compute_outcome_stats`).

- [ ] **Step 3: Implement `distill.py` additions and document optional fields in `memory/README.md`**

Update `METRIC_FIELDS`, add `compute_outcome_stats` and `compute_calibration_summary` (filtering finite non-bool `int | float` via `math.isfinite`), wire into `main()` JSON output, and document optional `ppa_score`, `edap_pj_ns_mm2`, `qor_delta`, `fidelity`, `proxy_error_pct` in `memory/README.md`.

- [ ] **Step 4: Run `tests/test_distill.py`**

Run: `pytest tests/test_distill.py -v`
Expected: All PASS.

- [ ] **Step 5: Commit Task 7**

```bash
git add memory/README.md plugins/infrastructure/skills/memory-keeper/distill.py tests/test_distill.py
git commit -m "feat(memory): distill PPA outcome stats and proxy calibration errors"
```

---

### Task 8: Outcome-Weighted Retrieval (`tools/experience_search.py` & `mcp-memory.py`)

**Files:**
- Modify: `tools/experience_search.py:369-440,526-589`
- Modify: `plugins/infrastructure/tools/mcp-memory.py:81-140`
- Test: `tests/test_experience_search.py`, `tests/test_mcp_memory.py`

**Interfaces:**
- Produces (`tools/experience_search.py`):
  - `outcome_multiplier(rec: dict) -> float`: returns `base * delta_factor`, where `base = 1.0` if `signoff_achieved is True` else `0.65` if `signoff_achieved is False` else `1.0`; `delta_factor = 1.0 + min(0.25, max(0.0, qor_delta))` when `qor_delta > 0`, `max(0.75, 1.0 + qor_delta)` when `qor_delta < 0`, else `1.0` (malformed/non-finite/bool ignored → `1.0`).
  - `query_experiences(..., outcome_weight: bool = True) -> dict` (additive keyword arg; CLI adds `--no-outcome-weight`).
  - `_result_record` adds `"signoff_achieved": rec.get("signoff_achieved")` and `"outcome_multiplier": round(mult, 4)`.
  - `mcp-memory.py` exposes optional boolean `outcome_weight` (default `true`) in `_input_schema()` and forwards it in `_handle_call()`.

- [ ] **Step 1: Add failing tests in `tests/test_experience_search.py` and `tests/test_mcp_memory.py`**

Add tests:
1. `test_outcome_weight_boosts_signed_off_and_positive_qor_delta`: two records with identical text — one `signoff_achieved: True, key_metrics: {"qor_delta": 0.2}` and one `signoff_achieved: False, key_metrics: {"qor_delta": -0.1}` — asserts signed-off positive-delta record ranks first with `outcome_multiplier == 1.2`, failed record gets `0.65 * 0.9 == 0.585`, and `--no-outcome-weight` (`outcome_weight=False`) restores raw similarity tie with `outcome_multiplier == 1.0`.
2. `test_outcome_multiplier_handles_missing_and_malformed_fields` *(Review Focus #5)*: missing `signoff_achieved`, `qor_delta: None`, `"N/A"`, `True`, `float("nan")`, `float("inf")` all return neutral `1.0` without error.
3. In `tests/test_mcp_memory.py`: test `tools/list` advertises `outcome_weight` and `tools/call` honors `outcome_weight: false`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_experience_search.py tests/test_mcp_memory.py -v`
Expected: FAIL (`unexpected keyword argument 'outcome_weight'`).

- [ ] **Step 3: Implement outcome-weighted ranking in `tools/experience_search.py` and `plugins/infrastructure/tools/mcp-memory.py`**

Implement `outcome_multiplier(rec)` using `math.isfinite`, apply it after raw keyword/embedding scoring when `outcome_weight=True`, preserve existing tie-break (`timestamp` desc), add `--no-outcome-weight` CLI flag, and expose `outcome_weight` in `mcp-memory.py`.

- [ ] **Step 4: Run `test_experience_search.py` and `test_mcp_memory.py`**

Run: `pytest tests/test_experience_search.py tests/test_mcp_memory.py -v`
Expected: All PASS (including every existing test unchanged).

- [ ] **Step 5: Commit Task 8**

```bash
git add tools/experience_search.py plugins/infrastructure/tools/mcp-memory.py tests/test_experience_search.py tests/test_mcp_memory.py
git commit -m "feat(memory): add outcome-weighted ranking to experience_search and mcp-memory"
```

---

### Task 9: Trade-Off-Aware QoR Trending (`tools/qor_trends.py`)

**Files:**
- Modify: `tools/qor_trends.py:75-108,235-318`
- Test: `tests/test_qor_trends.py`

**Interfaces:**
- Produces (`tools/qor_trends.py`):
  - `NUMERIC_METRICS` adds `"ppa_score"`, `"edap_pj_ns_mm2"` for `architecture`, `synthesis`, `pd`, `sta`, `hls`; `HIGHER_IS_BETTER` adds `"ppa_score"`.
  - Keep `detect_regression(field: str, values: list[float]) -> str | None` signature unchanged.
  - Add `annotate_alert(field: str, values: list[float], ppa_values: list[float] | None = None, latest_signoff: bool | None = None) -> str | None`: calls `detect_regression(field, values)`; if a single-metric regression fired on a non-`ppa_score` field AND `latest_signoff is True` AND `ppa_values` has ≥2 finite points with `ppa_values[-1] > ppa_values[-2]`, returns `f"TRADEOFF ({field} regressed, ppa_score improved: {ppa_values[-2]:.3g} -> {ppa_values[-1]:.3g})"`, else returns the original `REGRESSION` string.

- [ ] **Step 1: Add failing tests in `tests/test_qor_trends.py`**

Add tests:
1. `test_ppa_domains_track_ppa_score_and_edap_polarity`: asserts `"ppa_score"` in `HIGHER_IS_BETTER`, `"edap_pj_ns_mm2"` NOT in `HIGHER_IS_BETTER`, both in `NUMERIC_METRICS` for `architecture`, `synthesis`, `pd`, `sta`, `hls`.
2. `test_annotate_alert_marks_valid_tradeoff_when_ppa_score_improved`: `area_um2` `[12866, 16070]` with `ppa_values=[0.30, 0.42]` and `latest_signoff=True` returns string starting with `"TRADEOFF"`; with `latest_signoff=False` or `ppa_values=[0.42, 0.30]` returns `"REGRESSION"`.
3. `test_annotate_alert_ignores_nan_ppa_values` *(Review Focus #5)*: `ppa_values=[0.30, float("nan")]` falls back cleanly to `"REGRESSION"`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_qor_trends.py -v`
Expected: FAIL (`AttributeError: annotate_alert`).

- [ ] **Step 3: Implement `NUMERIC_METRICS`, `HIGHER_IS_BETTER`, `annotate_alert`, and wire into `print_table`**

Update `tools/qor_trends.py` while keeping `print_table`'s existing positional signature backward-compatible (add optional `latest_signoff_by_domain: dict[str, dict[str, bool]] | None = None` default `None`).

- [ ] **Step 4: Run `tests/test_qor_trends.py`**

Run: `pytest tests/test_qor_trends.py -v`
Expected: All PASS.

- [ ] **Step 5: Commit Task 9**

```bash
git add tools/qor_trends.py tests/test_qor_trends.py
git commit -m "feat(qor): add ppa_score/EDAP tracking and trade-off alert annotations to qor_trends"
```

---

### Task 10: Opt-In `benchmarks/mac16/` Suite, Baseline Regression Test & `FUTURE_WORK.md`

**Files:**
- Create: `benchmarks/mac16/rtl/mac16_1stage.v` (from `/home/antigravity/ppa-bench-spike/rtl/mac16_1stage.v`)
- Create: `benchmarks/mac16/rtl/mac16_2stage.v` (from `/home/antigravity/ppa-bench-spike/rtl/mac16_2stage.v`)
- Create: `benchmarks/mac16/rtl/mac16_3stage.v` (from `/home/antigravity/ppa-bench-spike/rtl/mac16_3stage.v`)
- Create: `benchmarks/mac16/tb_mac16.v` (from `/home/antigravity/ppa-bench-spike/tb_mac16.v`)
- Create: `benchmarks/mac16/run_bench.py` (clean runner emitting canonical nested `design_state.constraints`, delegating scoring to `tools/ppa_score.py`, supporting `--fidelity floorplan_proxy|cts_proxy|signoff`, `--clk-ns`, `--jobs`)
- Create: `benchmarks/mac16/baseline_sky130hd.json` (normalized from `/home/antigravity/ppa-bench-spike/results.json`: canonical nested `design_state.constraints`, no machine-local paths)
- Create: `benchmarks/mac16/README.md`
- Modify: `tests/test_ppa_score.py` (add baseline test against `benchmarks/mac16/baseline_sky130hd.json`)
- Modify: `FUTURE_WORK.md` (document shipped PPA objective/scoring + note Approach C `explore_ppa` loop as deferred follow-up)

**Interfaces:**
- Consumes: `tools/ppa_score.py` (Task 2), canonical nested `design_state.constraints` (Task 1).
- Produces: Repeatable Docker-free PR-CI test on real `sky130hd` baseline measurements + opt-in local/nightly OpenROAD runner.

- [ ] **Step 1: Add failing baseline test in `tests/test_ppa_score.py`**

Add `test_mac16_sky130hd_baseline_reproduces_feasibility_and_winners`: runs `tools/ppa_score.py --candidates benchmarks/mac16/baseline_sky130hd.json --profile all --json` via `subprocess.run`, asserts exit code `0`, `mac16_1stage_default` is `feasible: False` (and `pareto_unfiltered: True`), `winner == "mac16_2stage_default"` for `balanced`/`low_power`/`low_area`, and `winner == "mac16_3stage_area_opt"` for `high_perf`.

- [ ] **Step 2: Run the baseline test to verify it fails**

Run: `pytest tests/test_ppa_score.py -k "mac16_sky130hd_baseline" -v`
Expected: FAIL (`benchmarks/mac16/baseline_sky130hd.json` not found).

- [ ] **Step 3: Graduate the spike files into `benchmarks/mac16/` and update `FUTURE_WORK.md`**

- Copy the 3 verified RTL files and `tb_mac16.v` from `/home/antigravity/ppa-bench-spike/`.
- Write normalized `benchmarks/mac16/baseline_sky130hd.json` (canonical nested `constraints`: `clock.clk_mhz: 125.0`, `timing.wns_ns_target: 0`, `timing.tns_ns_target: 0`, `timing.hold_wns_ns_target: 0`, `area.area_um2: 30000.0`, `power.power_mw: 5.0`, `objective: {"mode": "weighted", "profile": "balanced", "min_fidelity": "cts_proxy"}`; `log_path: null`; all 5 verified runs with `metrics` and `proxies`).
- Write `benchmarks/mac16/run_bench.py` and `benchmarks/mac16/README.md`.
- Append concise entry in `FUTURE_WORK.md` recording Approach B as implemented and Approach C (`explore_ppa` autonomous DSE loop) as deferred follow-up.

- [ ] **Step 4: Run full verification suite (all 4 Spec Section 7 criteria)**

Run:
```bash
python3 tools/sync_agent_sections.py --check
python3 tools/set_version.py --check
python3 tools/ppa_score.py --candidates benchmarks/mac16/baseline_sky130hd.json --profile all
pytest -q
```
Expected:
- `sync_agent_sections.py --check` exits `0`.
- `set_version.py --check` exits `0`.
- `ppa_score.py` disqualifies `mac16_1stage_default` and picks `mac16_2stage_default` (`balanced`/`low_power`/`low_area`) and `mac16_3stage_area_opt` (`high_perf`).
- `pytest -q` passes all existing 1,147+ tests plus all new tests with `0` failures.

- [ ] **Step 5: Commit Task 10**

```bash
git add benchmarks/mac16/ tests/test_ppa_score.py FUTURE_WORK.md
git commit -m "feat(benchmarks): add opt-in sky130hd mac16 reference benchmark and baseline tests"
```
