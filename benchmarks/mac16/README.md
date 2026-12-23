# `benchmarks/mac16/` — Opt-In `sky130hd` PPA Reference Benchmark

An opt-in, repeatable OpenROAD-flow-scripts (`sky130hd`) benchmark suite exercising
`tools/ppa_score.py` across 5 real post-route candidates: 3 functionally verified
16×16→32 unsigned MAC RTL architectures (`1stage`, `2stage`, `3stage`) × 2 synthesis/floorplan
recipes (`default` vs. `ABC_AREA=1` + `CORE_UTILIZATION=55`).

> **Fast PR CI stays Docker-free.** `tests/test_ppa_score.py` validates scoring, feasibility
> gating, Pareto frontiers, and profile winners directly against the committed snapshot
> `benchmarks/mac16/baseline_sky130hd.json` (0 s Docker cost). Full OpenROAD execution via
> `run_bench.py` is strictly opt-in for local or nightly validation.

## Directory Layout

| Path | Purpose |
|---|---|
| `rtl/mac16_1stage.v` | 1-cycle combinational 16×16 MAC (lowest raw power, misses 125 MHz setup timing) |
| `rtl/mac16_2stage.v` | 2-stage pipelined MAC (multiply → accumulate) |
| `rtl/mac16_3stage.v` | 3-stage split-8×8 partial-product pipelined MAC (highest Fmax) |
| `tb_mac16.v` | Latency-parameterized (`-Ptb_mac16.LATENCY=N`) self-checking Verilog-2005 testbench |
| `baseline_sky130hd.json` | Normalized verified 5-candidate `sky130hd` snapshot using canonical nested `design_state.constraints` |
| `run_bench.py` | Stdlib-only Docker ORFS runner (`--fidelity floorplan_proxy\|cts_proxy\|signoff`, `--clk-ns`, `--jobs`) |

## Verified `sky130hd` Baseline (125 MHz / 8.0 ns, Area ≤ 30,000 µm², Power ≤ 5.0 mW)

All 5 candidates pass `iverilog` functional verification and route with 0 DRC violations on
`openroad/orfs:latest` (`sky130hd`):

| Candidate | Feasible | Pareto (Feasible) | WNS (ns) | Fmax (MHz) | Stdcell Area (µm²) | Power (mW) | Sign-off Runtime |
|---|:---:|:---:|---:|---:|---:|---:|---:|
| `mac16_1stage_default` | **NO** (`WNS < 0`, `TNS < 0`) | no *(raw only)* | `-0.445` | `118.41` | `13,965.9` | `1.6880` | 170 s |
| `mac16_2stage_default` | YES | **YES** | `+0.574` | `134.66` | `12,866.1` | `1.7469` | 105 s |
| `mac16_2stage_area_opt` | YES | **YES** | `+0.785` | `138.59` | `14,288.7` | `1.9581` | 159 s |
| `mac16_3stage_default` | YES | **YES** | `+1.964` | `165.66` | `16,070.4` | `2.7669` | 122 s |
| `mac16_3stage_area_opt` | YES | **YES** | `+2.336` | `176.54` | `17,424.2` | `2.8485` | 142 s |

**Profile winners** (under `tools/ppa_score.py --profile all`):
- `balanced`, `low_power`, `low_area` → **`mac16_2stage_default`**
- `high_perf` → **`mac16_3stage_area_opt`**
- `mac16_1stage_default` is **always disqualified** (`feasible: false`) despite having the lowest raw power and appearing on the unfiltered Pareto front.

**Key empirical takeaways captured by this baseline:**
1. **Hard feasibility gating must precede scoring** — otherwise `mac16_1stage_default` wins unfiltered power/Pareto trade-offs despite failing setup timing (`WNS = -0.445 ns`).
2. **Post-CTS (`cts_proxy`) tracks sign-off; floorplan (`floorplan_proxy`) inverts rankings** — `floorplan_proxy` underestimates power by `-34.9%` to `-43.1%` and makes `1stage` look smaller than `2stage`, whereas `cts_proxy` matches final feasible stdcell area (`0.0%` error), power (`±1.4%`), and WNS (`±0.06 ns`) at ~5× lower runtime.
3. **Real EDA measurements override heuristic assumptions** — `ABC_AREA=1` + `CORE_UTILIZATION=55` (`*_area_opt`) increased post-route stdcell area by `+8.4%` to `+11.1%` while improving Fmax by `+4` to `+11 MHz`.

## Quick Start (Docker-Free)

Score the committed baseline across all four named weight profiles:

```bash
python3 tools/ppa_score.py --candidates benchmarks/mac16/baseline_sky130hd.json --profile all
```

Run the baseline regression test:

```bash
pytest tests/test_ppa_score.py -k "mac16_sky130hd_baseline" -v
```

Verify functional equivalence of all 3 RTL variants with `iverilog` (optional):

```bash
for s in 1 2 3; do
  iverilog -g2005 -Ptb_mac16.LATENCY=$s -o /tmp/mac16_${s}stage.vvp \
    benchmarks/mac16/rtl/mac16_${s}stage.v benchmarks/mac16/tb_mac16.v && \
  vvp /tmp/mac16_${s}stage.vvp
done
```

## Opt-In Full OpenROAD Execution (Requires Docker)

### Prerequisites & Runtime Expectations

- **Docker** with `openroad/orfs:latest` pulled (`docker pull openroad/orfs:latest`).
- **Icarus Verilog** (`iverilog`, `vvp`) on `PATH` for functional verification (pass `--skip-sim` if unavailable).
- **Hardware / Wall-Clock Expectations** (4+ vCPU, 8 GB RAM):
  - `--fidelity floorplan_proxy`: ~10–15 s per candidate (~1 min total at `--jobs 2`).
  - `--fidelity cts_proxy`: ~20–25 s per candidate (~1.5 min total at `--jobs 2`) — recommended for fast screening.
  - `--fidelity signoff`: ~105–170 s per candidate (~6–8 min total at `--jobs 2`) — required for sign-off confirmation and DRC verification.

### Commands

Fast post-CTS screening run:

```bash
python3 benchmarks/mac16/run_bench.py \
  --fidelity cts_proxy \
  --clk-ns 8.0 \
  --jobs 2
```

Full post-route sign-off run (matches `baseline_sky130hd.json`):

```bash
python3 benchmarks/mac16/run_bench.py \
  --fidelity signoff \
  --clk-ns 8.0 \
  --jobs 2 \
  --work-dir /tmp/mac16-signoff \
  --output /tmp/mac16-signoff/results.json
```

All scratch configs, ORFS work directories, and logs are written under `--work-dir` (default:
`/tmp/mac16-orfs-work`), keeping the repository working tree clean. Emitted JSON bundles always
set `log_path: null` and use canonical nested `design_state.constraints`.

## Comparing an Agent or Recipe Change Against Baseline

1. Run your modified candidate(s) or recipe to produce a new bundle (e.g. `/tmp/mac16-new/results.json`) or ORFS work directory.
2. Rank the new bundle directly with `tools/ppa_score.py`:
   ```bash
   python3 tools/ppa_score.py --candidates /tmp/mac16-new/results.json --profile all
   ```
3. Compare a single candidate before and after a recipe/RTL edit using `--compare-prev`:
   ```bash
   python3 -c '
   import json
   base = json.load(open("benchmarks/mac16/baseline_sky130hd.json"))
   new  = json.load(open("/tmp/mac16-new/results.json"))
   json.dump(base["constraints"], open("/tmp/constraints.json", "w"), indent=2)
   json.dump(next(r for r in base["runs"] if r["name"] == "mac16_2stage_default"),
             open("/tmp/prev.json", "w"), indent=2)
   json.dump(next(r for r in new["runs"] if r["name"] == "mac16_2stage_default"),
             open("/tmp/curr.json", "w"), indent=2)
   '
   python3 tools/ppa_score.py \
     --compare-prev /tmp/prev.json \
     --curr /tmp/curr.json \
     --constraints /tmp/constraints.json
   ```
   `tools/ppa_score.py` exits `0` on `improved` / `pareto_tradeoff` and `1` on `regressed` /
   `no_progress` / `infeasible`.
