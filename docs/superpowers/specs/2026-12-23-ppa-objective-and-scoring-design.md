# Design Spec: Feasibility-First PPA Objective, Deterministic Scoring & Outcome-Weighted Memory

**Date:** 2026-12-23  
**Status:** Ready for Approval (builder-reviewed)  
**Selected Approach:** Approach B — Constraints, Wrappers & Deterministic Scorer + Outcome-Weighted Memory & Opt-In Reference Benchmark

---

## 1. Intent & Why

Today, `digital-chip-design-agents` operates purely on **binary constraint satisfaction (satisficing)**:
- `design_state.constraints` defines hard ceilings (`clock.clk_mhz`, `area.area_um2`, `power.power_mw`, timing targets), with no machine-readable way to express multi-objective PPA priorities (e.g., power-critical IoT vs. frequency-critical DSP vs. die-cost MCU).
- `architecture`, `synthesis`, `pd`, `sta`, and `hls` agents pick candidates or evaluate retries qualitatively (or via single-metric checks in Stage Gating item 7 and `tools/qor_trends.py`), so valid P/P/A trade-offs risk being misflagged as regressions while dominated candidates pass unchecked.
- `tools/experience_search.py` ranks prior runs purely by text similarity (TF-IDF / embedding cosine), treating failed or regressed runs identically to verified PPA wins.

An empirical `sky130hd` OpenROAD-flow-scripts spike (5 candidates across 1/2/3-stage `mac16` RTL variants × default/`ABC_AREA=1` recipes, verified with `iverilog`) established four concrete engineering findings that shape this design:
1. **Hard feasibility gating must precede scoring.** The 1-stage MAC achieved the lowest raw power (`1.688 mW`) and appeared on an unfiltered Pareto front, yet failed setup timing (`WNS = -0.445 ns`). Any scalar or Pareto reward that allows partial credit on constraint violations invites Goodhart's Law / "Moved target" reward hacking.
2. **Post-synthesis proxies invert rankings; post-CTS does not.** Post-synth floorplan area underestimated post-route area by `-19.9%` on `1stage` (making `1stage` look 5.7% smaller than `2stage` pre-route when it ended up 8.5% *larger* post-route due to timing-repair upsizing) and underestimated total power by `-34.9%` to `-43.1%` across all 5 runs. In contrast, **post-CTS (`4_1_cts.json`)** ran ~5× faster (~20–25 s vs. ~105–170 s) while matching final feasible area (`0.0%` error), power (`±1.4%`), and WNS (`±0.06 ns`).
3. **Real EDA feedback catches textbook-heuristic inversions.** Enabling `ABC_AREA=1` + `CORE_UTILIZATION=55` increased post-route area by `+8.4%` to `+11.1%` while raising Fmax by `+4` to `+11 MHz` on both 2-stage and 3-stage designs. Agents must score measured tool outputs deterministically, never rely on heuristic intuition or LLM arithmetic.
4. **Wrapper telemetry is currently incomplete for PPA.** Existing `wrap-openroad.sh` and `wrap-opensta.sh` parse setup WNS/TNS and DRC, but omit `power_mw` (internal/switching/leakage), `hold_wns_ns`, and ORFS per-stage JSON metrics (`4_1_cts.json`, `6_report.json`).

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- Express optional multi-objective PPA preferences in `design_state.constraints.objective` while keeping every existing hard constraint non-negotiable.
- Provide a zero-dependency stdlib Python scorer (`tools/ppa_score.py`) that computes domain-aware feasibility, Pareto dominance, budget-anchored margin utility, EDAP, and `--compare-prev` retry verdicts deterministically.
- Extend OpenROAD/OpenSTA wrapper telemetry to extract power and hold WNS, and support reading ORFS stage JSON with explicit fidelity tags (`analytical_est`, `mcpat_est`, `floorplan_proxy`, `cts_proxy`, `signoff`).
- Update shared Stage Gating item 7 and the **PPA-relevant** domains (`architecture`, `synthesis`, `pd`, `sta`, `hls`, plus light context in `rtl-design`, `fpga`, `memory-ip`) to use objective scoring and the two-fidelity (post-CTS screen → post-route confirm) rule.
- Add outcome-weighted credit assignment and proxy-calibration tracking to `experiences.jsonl`, `tools/experience_search.py`, `distill.py`, and `tools/qor_trends.py`.
- Graduate the spike's `mac16` benchmark into an opt-in reference suite (`benchmarks/mac16/`) for repeatable local/nightly OpenROAD `sky130hd` validation.

### Non-Goals
- No autonomous N-trial inner-loop DSE orchestrator state machine (`explore_ppa` / persisted `pareto_frontier[]` — deferred to Approach C after Approach B is proven on real runs).
- No RL / fine-tuning / ML dependencies (strict stdlib-only Python convention preserved).
- No changes to non-PPA correctness/coverage domains (`verification`, `formal`, `dft`, `soc`, `compiler`, `firmware`).
- No Docker requirement in fast PR CI (`validate.yml` stays Docker-free and fast).

### Anti-Goals (What Would Make This a Failure)
- **Prompt-level gamification** ("+20 points for area, -50 for timing") anywhere in skills or orchestrators.
- **Trading off hard sign-off criteria for score** — an unverified measured run (`verified: false`), failing functional/LEC/DRC check, or negative WNS/hold slack must **always** be `feasible: false` and ranked strictly below every feasible candidate.
- **Conflating estimates with sign-off measurements** — early estimates (`analytical_est`, `mcpat_est`) or proxies below `min_fidelity` must always carry `authoritative: false` and never pass sign-off promotion.
- **Breaking backward compatibility** — existing `design_state.json` files (without `constraints.objective`), existing `experiences.jsonl` records (without `ppa_score`/`qor_delta`), and all 1,147 existing `pytest` tests must continue to pass unchanged.
- **Forcing a `constraint_gap` halt** when `constraints.objective` is absent (it is strictly optional and defaults to `mode: "satisfice"`).

---

## 3. Constraints & Repository Invariants

1. **Zero external runtime dependencies:** All tools under `tools/` and `plugins/infrastructure/tools/` must use Python 3.11+ stdlib and Bash only.
2. **Contract sync:** Shared orchestrator text lives exclusively in `tools/agent_shared_sections.md` and is synced via `python3 tools/sync_agent_sections.py` (enforced by CI `--check` and `tests/test_sync_agent_sections.py`).
3. **Installer parity:** Any new runtime Python tool in `tools/` (`tools/ppa_score.py`) must be packaged by `install.sh`, `install.ps1`, and `bin/install.mjs` into `<data>/chip-design-agents/digital/runtime/tools/`, documented in `docs/INSTALL.md`, and asserted in `tests/test_installers.py`.
4. **Schema validation:** `docs/design_state.schema.json` (Draft 2020-12) must validate all positive and negative fixtures under `plugins/meta/skills/pipeline-orchestration/examples/` (including new fixtures for `constraints.objective`).
5. **Wrapper verification rule:** `tests/test_wrappers.py` enforces that exit 0 with empty/unrecognisable output is never `PASS` (`verified: false`). New power/hold extraction must preserve that invariant.
6. **Format version policy *(architect's call)*:** Add `constraints.objective` (and optional scoring metadata on `$defs.archCandidate`) as **optional** schema-validated fields in `docs/design_state.schema.json` without bumping `format_version` past `"1.5"`. Because `constraints` and `archCandidate` already permit `additionalProperties: true` and all new keys are optional with safe defaults (`mode: "satisfice"`), this preserves full backward compatibility and avoids a noisy 16-file version bump across non-PPA orchestrators while strictly validating the new fields whenever present.

---

## 4. Approaches Considered

| Approach | Scope | Trade-offs | Decision |
|---|---|---|---|
| **A — Lean Foundation** | `constraints.objective` schema + `tools/ppa_score.py` + wrapper power/hold extraction + Stage Gating item 7 + PPA domain skills/orchestrators | Smallest blast radius, fast to land; leaves `experience_search.py` outcome-blind and leaves no repeatable EDA benchmark in the repo | Superseded by B |
| **B — Foundation + Outcome-Weighted Memory & Opt-In Benchmark** | Everything in A + outcome/calibration fields in `experiences.jsonl`, outcome-weighted ranking in `experience_search.py`, EDAP/trade-off awareness in `qor_trends.py`, `distill.py` ranges, and opt-in `benchmarks/mac16/` | 3 clean dependency-ordered milestones; closes the full measurement → scoring → memory → benchmark loop validated by the spike without adding new orchestrator loops | **Selected** |
| **C — B + Autonomous Bounded Inner-Loop DSE** | Everything in B + `explore_ppa` budgeted N-trial Pareto loop and `pareto_frontier[]` state in `synthesis`/`pd`/`hls` orchestrators | Highest automation upside, but adds substantial orchestrator state-machine complexity and token/runtime cost before B has real usage data | Deferred to follow-up |

---

## 5. Detailed Design (3 Dependency-Ordered Milestones)

### Milestone 1: Constraints Schema, Deterministic Scorer & Wrapper Telemetry

#### 1.1 `constraints.objective` & `archCandidate` Schema (`docs/design_state.schema.json` + `plugins/meta/skills/pipeline-orchestration/SKILL.md`)
Add an optional `$defs.constraintsObjective` referenced under `properties.constraints.properties.objective`, plus a shared `$defs.fidelityLevel` enum:

```json
"fidelityLevel": {
  "enum": ["analytical_est", "mcpat_est", "floorplan_proxy", "cts_proxy", "signoff"]
}
```
Ordered fidelity rank: `analytical_est (0) < mcpat_est (1) < floorplan_proxy (2) < cts_proxy (3) < signoff (4)`.

```json
"objective": {
  "mode": "satisfice | pareto | weighted",
  "profile": "balanced | low_power | high_perf | low_area | custom",
  "weights": {
    "perf": 0.34,
    "power": 0.33,
    "area": 0.33
  },
  "min_fidelity": "cts_proxy"
}
```

Rules enforced by schema & prose:
- `objective` is **optional**. When absent, agents behave identically to today (`mode: "satisfice"`). Never trigger `constraint_gap` for an absent `objective`.
- No duplicate `latency_budget_cycles` key is added *(architect's call)*: HLS already uses `constraints.hls.target_latency_cycles` / `constraints.hls.target_ii`, and architecture already tracks latency in `spec`/perf models.
- `mode`:
  - `"satisfice"` (default): pass/fail on hard constraints only.
  - `"pareto"`: retain non-dominated feasible candidates; use `profile`/`weights` only as tie-breaker when a single winner must be handed off.
  - `"weighted"`: rank feasible candidates by budget-anchored normalized margin utility using `profile` (or explicit `weights` when `profile == "custom"`).
- `profile`: named presets (`balanced`: `{0.34, 0.33, 0.33}`, `low_power`: `{0.20, 0.60, 0.20}`, `high_perf`: `{0.60, 0.20, 0.20}`, `low_area`: `{0.20, 0.20, 0.60}`). Schema requires `weights` (each `>= 0`; sum `> 0` checked by `ppa_score.py` and schema `anyOf` at least one `exclusiveMinimum: 0`) when `profile == "custom"`.
- `min_fidelity` (optional enum `$defs.fidelityLevel`, default `"cts_proxy"` for exploration/screening and `"signoff"` for final sign-off checks): minimum fidelity required before a score is marked `authoritative: true`.
- Optional scoring fields on `$defs.archCandidate`: `ppa_score` (`number | null`), `pareto_optimal` (`boolean | null`), `fidelity` (`$defs.fidelityLevel | null`).
- Add positive fixture (`examples/design_state.ppa_objective.json`) and negative fixtures (`examples/invalid/design_state.bad_objective_mode.json`, `examples/invalid/design_state.custom_objective_no_weights.json`, `examples/invalid/design_state.bad_fidelity.json`).
- Update `architecture-orchestrator.md` Design State template to show `"objective": { "mode": "satisfice" }` as optional (filling only if absent, never overwriting user-set values).

#### 1.2 Deterministic PPA Scorer (`tools/ppa_score.py`)
Create a standalone stdlib-only CLI & importable Python module `tools/ppa_score.py` (with unit tests in `tests/test_ppa_score.py`).

##### CLI & Input Contracts *(canonical nested constraints everywhere — architect's call)*
- **Constraints source:**
  - `--design-state <path>`: reads `design_state.constraints` (canonical nested schema) and, when `--candidates` and `--orfs-run` are omitted, scores `design_state.architecture.candidates[]` with `--domain architecture`.
  - `--constraints <path>`: standalone JSON file containing a `design_state.constraints` object.
  - Self-contained bundle: `--candidates <path>` may point to either a bare JSON array of candidate records (requires `--design-state` or `--constraints`) OR a self-contained bundle `{"constraints": <canonical nested design_state.constraints>, "runs": [...]}` (the exact format used by `benchmarks/mac16/baseline_sky130hd.json`).
- **ORFS direct ingestion (`--orfs-run <name=work_dir>`, repeatable):**
  - Parses ORFS stage JSONs under `<work_dir>/logs/<platform>/<design>/base/` (auto-detecting the single `<platform>/<design>/base/` subdirectory when unambiguous, or via `--platform`):
    - `floorplan_proxy`: `2_1_floorplan.json` (`floorplan__timing__setup__ws`, `floorplan__design__instance__area__stdcell`, `floorplan__power__total`)
    - `cts_proxy`: `4_1_cts.json` (`cts__timing__setup__ws`, `cts__design__instance__area__stdcell`, `cts__power__total`)
    - `signoff`: `6_report.json` (`finish__timing__setup__ws`, `finish__timing__setup__tns`, `finish__timing__hold__ws`, `finish__design__instance__area__stdcell`, `finish__power__total` + breakdown) AND `5_2_route.json` (`detailedroute__route__drc_errors`, `detailedroute__route__wirelength`).
  - **Canonical ORFS metric rules *(architect's call, empirically grounded in spike)*:**
    1. **Always derive `fmax_mhz`** from `1000.0 / (1000.0 / clk_mhz - wns_ns)` whenever `wns_ns` and `constraints.clock.clk_mhz` are present — **ignore** ORFS's `*_timing__fmax` (which only measures internal reg-to-reg paths and inverted the 2-stage vs. 3-stage Fmax ranking in the spike). This also lets `wrap-openroad.sh` / `wrap-opensta.sh` outputs be scored directly without `fmax_mhz`.
    2. **Canonical area metric is stdcell area** (`*__design__instance__area__stdcell` / `Design area`) so arbitrary `CORE_UTILIZATION` whitespace padding does not invert area rankings. Record `die_area_um2` / `core_area_um2` as diagnostic metadata; support optional `--area-metric die` override when a user explicitly wants die/GDS area.
    3. **DRC gate by fidelity:** `drc_violations == 0` is mandatory at `signoff` fidelity (read from `5_2_route.json`); absent DRC is excused at `floorplan_proxy` and `cts_proxy` (since detailed routing has not run yet).
- **Flags:** `--domain {ppa,architecture,hls}` (default `ppa`), `--profile {balanced,low_power,high_perf,low_area,custom,all}` (overrides `constraints.objective.profile`; `all` evaluates all 4 named presets), `--fidelity {analytical_est,mcpat_est,floorplan_proxy,cts_proxy,signoff}` (selects which proxy/stage to extract from `--orfs-run` or tags input candidates; default `signoff` for `--domain ppa`, `analytical_est` for `--domain architecture`), `--min-fidelity <level>` (overrides `constraints.objective.min_fidelity`; default `cts_proxy` unless `--require-signoff` is set), `--compare-prev <prev_json> --curr <curr_json>`, `--json`.

##### Domain-Aware Feasibility & Fidelity Gating *(architect's call)*
1. **Fidelity vs. feasibility separation:** A candidate whose `fidelity` is strictly lower than `min_fidelity` is **not** marked `feasible: false` (so synthesis/architecture exploration remains scorable), **but** is explicitly tagged `"authoritative": false` with a `fidelity_warning` (e.g. `"floorplan_proxy below min_fidelity cts_proxy — indicative only, not valid for sign-off promotion"`). Only candidates with `feasible == true` AND `fidelity >= min_fidelity` carry `"authoritative": true`. This satisfies Reporting Contract item 5 ("Separate measured from inferred") without blocking early-stage screening.
2. **`--domain ppa` (synthesis, PD, STA, FPGA/memory-ip PPA runs):**
   - Hard gates: `verified == true`; `functional_pass` (if present) not `false`; `lec_non_equivalent`, `lec_aborted`, `drc_violations` (required at `signoff` fidelity), `lvs_errors` (if present) must be `0`; `wns_ns >= timing.wns_ns_target` (default `0`); `tns_ns >= timing.tns_ns_target` (if present, default `0`); `hold_wns_ns >= timing.hold_wns_ns_target` (if present, default `0`); `area_um2 <= area.area_um2` (when budget is non-null and not a comparison run); `power_mw <= power.power_mw` (when budget is non-null and not a comparison run).
   - Required metrics for scoring: `wns_ns` (or `fmax_mhz`), `area_um2`, `power_mw` (missing metric → `feasible: false`, `missing:<field>`).
3. **`--domain architecture` (`architecture.candidates[]` estimates):**
   - Hard gates: `freq_mhz >= clock.clk_mhz`; `area_um2 <= area.area_um2` (when set); `power_mw <= power.power_mw` (when set); `status != "infeasible"`. Waives `verified` and `wns_ns` because architecture candidates are pre-RTL estimates (`analytical_est` / `mcpat_est`), and **always** sets `"authoritative": false` (indicative) unless upgraded to a measured proxy/signoff.
4. **`--domain hls` (`hls` directive sweeps):**
   - Hard gates: `verified == true`; `cosim_match == true` (when present, required for signoff); `latch_count == 0` (when present); `latency_cycles <= hls.target_latency_cycles` (when target non-null); `ii_cycles <= hls.target_ii` (when target non-null); `area_um2 <= area.area_um2` (when both present). Waives `wns_ns` and `power_mw`.
   - Pareto axes: `(minimize latency_cycles, minimize ii_cycles, minimize area_or_dsp)` over whichever axes are present (`area_um2` preferred, falling back to `dsp_count` / `lut_count`).
   - Utility score (in `weighted` mode): `weights.perf` splits evenly across active perf metrics (`(target - val) / target` for `latency_cycles` and `ii_cycles`), `weights.area` applies to `area_um2` (or relative min-max over `dsp_count`), and `weights.power` is renormalized across active axes when `power_mw` is absent. `edap_pj_ns_mm2` is `null` when `power_mw` or `fmax_mhz` is absent.

##### Scoring & Pareto Math (Feasible Candidates)
- **Pareto dominance (`--domain ppa` / `architecture`):** over `(maximize fmax_mhz, minimize area_um2, minimize power_mw)`. Emits both `pareto_feasible` (authoritative) and `pareto_unfiltered` (diagnostic, to expose infeasible traps like `mac16_1stage_default`).
- **Budget-anchored normalized margin utility:**
  - `perf_margin = (fmax_mhz - clk_mhz) / clk_mhz`
  - `area_margin = (area_max - area_um2) / area_max` (or min-max normalized across feasible set when `area_max` is null, flagged `"relative_normalization": true`)
  - `power_margin = (power_max - power_mw) / power_max` (same fallback)
  - `utility_score = w_perf * perf_margin + w_power * power_margin + w_area * area_margin`
- **Physical FOM:** `energy_pj_per_op = power_mw * (1000 / fmax_mhz)` and `edap_pj_ns_mm2 = energy_pj_per_op * (1000 / fmax_mhz) * (area_um2 / 1e6)` (lower is better).

##### `--compare-prev` Verdict Table (Stage Gating Item 7) *(architect's call)*
Given `prev`, `curr`, `constraints`, and tolerance `eps = 1e-4`:

| Transition | Condition | Verdict | Stage Gating Action |
|---|---|---|---|
| `infeasible → feasible` | All hard gates now pass | `"improved"` | Keep `curr` |
| `feasible → infeasible` | Any hard gate newly violated | `"regressed"` | Revert to `prev` |
| `infeasible → infeasible` | `curr` newly breaks a binary correctness/integrity gate (`verified`, `functional_pass`, `lec`, `drc > 0` from `0`, `hold < 0` from `>= 0`) OR all violations worse/equal with ≥1 strictly worse | `"regressed"` | Revert to `prev` |
| `infeasible → infeasible` | Every violation severity `<= prev` and ≥1 violation strictly reduced (or eliminated) | `"improved"` | Keep `curr` (closure making progress) |
| `infeasible → infeasible` | All violation severities equal within `eps` | `"no_progress"` | Count toward 2× no-progress escalate |
| `infeasible → infeasible` | Violations moved in opposite directions (mixed infeasible trade-off, no binary correctness regression) | `"infeasible"` | Do not blindly accept; agent must root-cause or escalate |
| `feasible → feasible` | `curr` Pareto-dominates `prev` | `"improved"` | Keep `curr` |
| `feasible → feasible` | `prev` Pareto-dominates `curr` | `"regressed"` | Revert to `prev` |
| `feasible → feasible` | All PPA metrics equal within `eps` | `"no_progress"` | Stop retrying |
| `feasible → feasible` (mutually non-dominated) | `mode == "weighted"`: `utility_score` delta `> +eps` / within `±eps` / `< -eps` | `"improved"` / `"no_progress"` / `"regressed"` | Keep / stop / revert per explicit weights |
| `feasible → feasible` (mutually non-dominated) | `mode == "pareto"` | `"pareto_tradeoff"` | Valid frontier exploration point (counts as distinct move; bounded by loop cap; revisiting a prior point is `"no_progress"`) |
| `feasible → feasible` (mutually non-dominated) | `mode == "satisfice"` | `"no_progress"` | Already meets all hard constraints; proceed |

- **Exit codes:** `0` = feasible winner (or `--compare-prev` verdict in `{"improved", "pareto_tradeoff"}`); `1` = all candidates infeasible (or `--compare-prev` verdict in `{"regressed", "no_progress", "infeasible"}`); `2` = usage / input error.
- **Installer parity:** Add `tools/ppa_score.py` to runtime tool copying in `install.sh`, `install.ps1`, `bin/install.mjs`, `docs/INSTALL.md`, and `tests/test_installers.py`.

#### 1.3 Wrapper Telemetry Upgrades (`plugins/infrastructure/tools/`)
- **`wrap-openroad.sh`:**
  - Parse `hold_wns_ns` (OpenROAD `report_worst_slack -min` / `hold` WNS lines), `stdcell_area_um2` (`Design area <N> u^2`), and `power_mw` + breakdown (`Total` row from `report_power`, converting `W`/`mW`/`uW` → `mW` deterministically) into `summary`.
  - Preserve strict `verified` semantics (`status == "FAIL" or evidence`).
- **`wrap-opensta.sh`:**
  - Parse `hold_wns_ns` (min-delay slack lines) and `power_mw` (`Total` row from `report_power`, converting to `mW`) into `summary`, preserving existing `wns_ns`, `tns_ns`, `worst_endpoint`, and strict `verified` semantics.
- **`tests/test_wrappers.py`:** Add unit tests covering scientific-notation power parsing and unit conversion, hold WNS parsing, and confirming empty/unrecognisable output still yields `verified: false`.

---

### Milestone 2: Shared Stage Gating & Relevant Domain Integration

#### 2.1 Shared Stage Gating Refinement (`tools/agent_shared_sections.md`)
Update `<!-- BLOCK stage-gating -->` item 7 (**A retry must make measurable progress toward the same target**), then run `python3 tools/sync_agent_sections.py`:
- Keep **No progress** and **Moved target** unchanged and strictly enforced.
- Clarify **Regression** for multi-metric PPA retries when `design_state.constraints.objective.mode` is `"pareto"` or `"weighted"`:
  - Hard-gate failures (`verified: false`, functional/LEC/DRC/hold violations, or moving from feasible → infeasible) are **always** regressions.
  - Evaluate retries with `tools/ppa_score.py --compare-prev` using the verdict table in Section 1.2: `"improved"` (including infeasible→less-infeasible violation reduction) and `"pareto_tradeoff"` (in `pareto` mode, for a distinct new frontier point) count as progress; `"regressed"` reverts to `prev`; `"no_progress"` counts toward the 2-iteration halt; `"infeasible"` (mixed violation trade-off) triggers root-cause or escalation rather than blind acceptance.
  - When `objective` is absent or `"satisfice"`, existing single-metric comparison stands unchanged.

#### 2.2 Domain Orchestrators & Skills (Targeted Updates Only)
Every domain update follows the repo's thin-rule style and locates `tools/ppa_score.py` via the same runtime-tools lookup as `qor_trends.py`:

| Plugin | Files Touched | Specific Changes |
|---|---|---|
| **`architecture`** | `architecture-orchestrator.md`, `skills/architecture/SKILL.md` | (1) At `spec_analysis`, optionally extract `constraints.objective` from spec intent (never `constraint_gap` if absent). (2) At `arch_exploration` / `power_area_estimation` / refinement mode, score persisted `candidates[]` via `tools/ppa_score.py --domain architecture` instead of qualitative prose ranking; record optional `ppa_score`, `pareto_optimal`, and `fidelity` (`"analytical_est"` / `"mcpat_est"` / `"cts_proxy"` / `"signoff"`) on each candidate. (3) Add explicit calibration rule in `power_area_estimation`: uncalibrated McPAT/post-synth area & power proxies can err by 20–43% and invert pipeline rankings; flag estimates as indicative (`authoritative: false`) and recalibrate against measured downstream PPA on refinement. |
| **`synthesis`** | `synthesis-orchestrator.md`, `skills/logic-synthesis/SKILL.md` | (1) Read `constraints.objective` at `constraint_setup` (optional, default `satisfice`). (2) In `compile_explore` / `compile_final`, evaluate recipe iterations via `tools/ppa_score.py --compare-prev --fidelity floorplan_proxy` and note that synthesis-only area/power are `"floorplan_proxy"` (typically −35% to −43% optimistic on power and vulnerable to post-route timing-repair area inflation) and that textbook knobs (`ABC_AREA=1`, high util) must be verified by measurement rather than assumed. |
| **`pd`** | `physical-design-orchestrator.md`, `skills/physical-design/SKILL.md` | (1) Read `constraints.objective` at `floorplan` (optional). (2) Codify the **two-fidelity exploration rule**: when comparing floorplan/placement/CTS knobs (`CORE_UTILIZATION`, synthesis recipes, clock tree settings), screen candidates at **post-CTS (`4_1_cts.json`, `cts_proxy`)** (~5× faster than detailed route, within ~1–2% of final feasible area/power and ~0.06 ns WNS), and promote only feasible Pareto winners to full detailed route + extraction + sign-off STA/power/DRC (`signoff` fidelity). (3) Use updated `wrap-openroad.sh` / ORFS JSON power & hold WNS fields and `ppa_score.py --compare-prev` across `timing_optimization` / `power_optimization` / `area_optimization`. |
| **`sta`** | `sta-orchestrator.md`, `skills/sta/SKILL.md` | (1) Read `constraints.objective` (optional) when selecting ECO strategies (prefer lower-power ECOs under `low_power`, lower-area ECOs under `low_area`) while holding setup/hold WNS/TNS and DRV as hard feasibility gates. (2) Consume updated `wrap-opensta.sh` `power_mw` and `hold_wns_ns` summary fields. |
| **`hls`** | `hls-orchestrator.md`, `skills/hls/SKILL.md` | (1) Read `constraints.objective` at `algorithm_analysis` (optional). (2) In `directive_planning ↔ hls_synthesis`, track `(latency_cycles, ii_cycles, area/dsp_count)` via `tools/ppa_score.py --domain hls` under hard gates `cosim_match == true`, `latch_count == 0`, and `constraints.hls.*` targets, preventing pragma loops from oscillating between latency and area. |
| **`rtl-design`, `fpga`, `memory-ip`** *(light)* | Respective `SKILL.md` only | Add concise read-only guidance: `rtl-design` reads `constraints.objective.profile` when choosing datapath/pipelining style; `fpga` uses `objective` as tie-breaker on Fmax vs. LUT/BRAM/DSP under hard utilization caps; `memory-ip` uses `objective` as tie-breaker on area vs. access time/power under hard yield/Vmin/ECC gates. |

**Explicitly untouched plugins:** `verification`, `formal`, `dft`, `soc`, `compiler`, `firmware` (except synced `stage-gating` block via `sync_agent_sections.py`).

---

### Milestone 3: Outcome-Weighted Memory, QoR Trending & Opt-In Benchmark

#### 3.1 Optional Outcome & Calibration Fields in `experiences.jsonl` (`memory/README.md` + `distill.py`)
Extend the optional `key_metrics` documented for PPA-bearing domains (`architecture`, `synthesis`, `pd`, `sta`, `hls`):
- `ppa_score` (float or null): deterministic `utility_score` from `tools/ppa_score.py`
- `edap_pj_ns_mm2` (float or null): physical Energy-Delay-Area Product
- `qor_delta` (float or null): `ppa_score(final) - ppa_score(initial)` within the run (positive = net improvement)
- `fidelity` (`"analytical_est" | "mcpat_est" | "floorplan_proxy" | "cts_proxy" | "signoff" | null`)
- `proxy_error_pct` (object or null, e.g., `{"area": -7.8, "power": -34.9, "wns_ns_delta": 0.53}`): recorded whenever both a proxy stage and a higher-fidelity stage ran in the same flow (or architecture estimate vs. downstream measurement).

In `plugins/infrastructure/skills/memory-keeper/distill.py`:
- Register `ppa_score` and `edap_pj_ns_mm2` in `METRIC_FIELDS` for `architecture`, `synthesis`, `pd`, `sta`, `hls`.
- Emit optional `calibration_summary` (median `proxy_error_pct` per domain when present) and `outcome_stats` (`signoff_rate`, median `qor_delta`) in the distillation JSON so `memory-keeper` can distill real PDK calibration factors into `<domain>/knowledge.md`.

#### 3.2 Outcome-Weighted Retrieval (`tools/experience_search.py` + `plugins/infrastructure/tools/mcp-memory.py`)
Add an optional `outcome_weight` factor (enabled by default in `query_experiences` with `--no-outcome-weight` / `outcome_weight: bool = True` toggle) that multiplies text similarity:
- `signoff_achieved is True` → base `1.0`; `signoff_achieved is False` → `0.65` (still retrievable for debugging failures, never hidden, while verified fixes rank ahead of unresolved attempts).
- If `key_metrics.qor_delta` is a positive finite number → gentle bounded boost `1.0 + min(0.25, max(0.0, qor_delta))`; if negative → bounded penalty `max(0.75, 1.0 + qor_delta)`.
- Records missing `qor_delta` receive neutral delta multiplier `1.0`, preserving **100% backward compatibility** with existing fixtures and tests (and exact raw similarity when `outcome_weight=False`).
- Include `signoff_achieved` and `outcome_multiplier` in each returned result record for transparency.

#### 3.3 Trade-Off-Aware QoR Trending (`tools/qor_trends.py`)
- Add `ppa_score` (in `HIGHER_IS_BETTER`) and `edap_pj_ns_mm2` (lower is better) to `NUMERIC_METRICS` for `architecture`, `synthesis`, `pd`, `sta`, `hls`.
- When `detect_regression` fires on an individual metric (e.g., `area_um2` increased), if the same two runs also carry `ppa_score` and `ppa_score[-1] > ppa_score[-2]` with `signoff_achieved: true`, annotate the trend output as `TRADEOFF (area regressed, ppa_score improved: X -> Y)` rather than an unqualified `REGRESSION` alarm. Keep `detect_regression(field, values)` signature untouched so all existing tests pass without modification.

#### 3.4 Opt-In Reference Benchmark (`benchmarks/mac16/`)
Graduate the verified spike from `/home/antigravity/ppa-bench-spike/` into a clean, self-contained opt-in benchmark directory *(source & schema normalized — architect's call)*:
- `benchmarks/mac16/rtl/{mac16_1stage.v, mac16_2stage.v, mac16_3stage.v}` (imported directly from `/home/antigravity/ppa-bench-spike/rtl/`)
- `benchmarks/mac16/tb_mac16.v` (imported from `/home/antigravity/ppa-bench-spike/tb_mac16.v`)
- `benchmarks/mac16/run_bench.py` (Docker ORFS `sky130hd` runner emitting canonical nested `design_state.constraints`, stripping machine-local paths, invoking `tools/ppa_score.py`, supporting `--fidelity floorplan_proxy|cts_proxy|signoff`, `--clk-ns`, `--jobs`)
- `benchmarks/mac16/baseline_sky130hd.json` (normalized snapshot of our verified 5-candidate `sky130hd` run using canonical nested `design_state.constraints` and relative/null log paths, usable directly by `tests/test_ppa_score.py` with zero Docker dependency)
- `benchmarks/mac16/README.md` (exact reproduction commands, hardware/runtime expectations, and how to compare a new agent/recipe change against baseline).
- **CI integration:** Unit tests in `tests/test_ppa_score.py` run against `benchmarks/mac16/baseline_sky130hd.json` in fast PR CI (0 s Docker cost). Full Docker re-execution stays manual/opt-in (documented in `benchmarks/mac16/README.md`).

---

## 6. Left to the Builder

- Exact internal helper decomposition inside `tools/ppa_score.py` and `benchmarks/mac16/run_bench.py`.
- Exact regex patterns inside `wrap-openroad.sh` and `wrap-opensta.sh` (must handle OpenROAD/OpenSTA `report_power` scientific notation such as `1.75e-03` and `W`/`mW`/`uW` units, covered by `tests/test_wrappers.py`).
- Exact pytest test names and synthetic edge-case fixtures in `tests/test_ppa_score.py`, `tests/test_experience_search.py`, `tests/test_qor_trends.py`, `tests/test_distill.py`, and `tests/test_agent_contract.py`.
- Updating `FUTURE_WORK.md` with a concise entry recording the shipped capability and noting Approach C (`explore_ppa` autonomous loop) as deferred follow-up.

---

## 7. Verification Criteria

Before completion of implementation:
1. `python3 tools/sync_agent_sections.py --check` exits `0`.
2. `pytest -q` passes all existing 1,147+ tests plus new unit/contract/wrapper/installer tests with `0` failures.
3. All positive and negative fixtures under `plugins/meta/skills/pipeline-orchestration/examples/` validate cleanly against `docs/design_state.schema.json` using `jsonschema==4.23.0`.
4. `python3 tools/ppa_score.py --candidates benchmarks/mac16/baseline_sky130hd.json --profile all` reproduces the verified `sky130hd` feasibility gating (`mac16_1stage_default` disqualified) and profile winners (`mac16_2stage_default` for `balanced`/`low_power`/`low_area`; `mac16_3stage_area_opt` for `high_perf`).
