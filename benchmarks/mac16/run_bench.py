#!/usr/bin/env python3
"""Opt-in sky130hd OpenROAD-flow-scripts PPA benchmark runner for mac16.

Runs parameterized 1/2/3-stage mac16 RTL variants through OpenROAD-flow-scripts
inside Docker (default: ``openroad/orfs:latest``), verifies functional
equivalence with ``iverilog``/``vvp``, emits a portable bundle using canonical
nested ``design_state.constraints`` (with ``log_path: null`` — no machine-local
paths), and delegates PPA scoring to ``tools/ppa_score.py``.

Zero external Python dependencies (Python 3.11+ stdlib only).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent.parent
PPA_SCORE_CLI = REPO_ROOT / "tools" / "ppa_score.py"
DEFAULT_IMAGE = "openroad/orfs:latest"
DEFAULT_WORK_DIR = Path(tempfile.gettempdir()) / "mac16-orfs-work"

FIDELITY_SPEC: dict[str, dict[str, str]] = {
    "floorplan_proxy": {
        "make_target": "floorplan",
        "stage_json": "2_1_floorplan.json",
        "prefix": "floorplan__",
    },
    "cts_proxy": {
        "make_target": "cts",
        "stage_json": "4_1_cts.json",
        "prefix": "cts__",
    },
    "signoff": {
        "make_target": "finish",
        "stage_json": "6_report.json",
        "prefix": "finish__",
    },
}

SDC_TEMPLATE = """current_design mac16

set clk_name core_clock
set clk_port_name clk
set clk_period {clk_period}
set clk_io_pct 0.2

set clk_port [get_ports $clk_port_name]

create_clock -name $clk_name -period $clk_period $clk_port
set clk_io_name vclk_$clk_name
create_clock -name $clk_io_name -period $clk_period
set_clock_latency 0.290 [get_clocks $clk_name]
set_clock_latency 0.290 [get_clocks $clk_io_name]

set non_clock_inputs [all_inputs -no_clocks]

set_input_delay [expr {{ $clk_period * $clk_io_pct }}] -clock $clk_io_name $non_clock_inputs
set_output_delay [expr {{ $clk_period * $clk_io_pct }}] -clock $clk_io_name [all_outputs]
"""

CANDIDATES: list[dict[str, Any]] = [
    {
        "name": "mac16_1stage_default",
        "rtl": "mac16_1stage.v",
        "latency": 1,
        "core_util": 40,
        "abc_area": 0,
        "description": "1-stage combinational 16x16 MAC (min area/latency)",
    },
    {
        "name": "mac16_2stage_default",
        "rtl": "mac16_2stage.v",
        "latency": 2,
        "core_util": 40,
        "abc_area": 0,
        "description": "2-stage pipelined MAC, timing-focused synth",
    },
    {
        "name": "mac16_2stage_area_opt",
        "rtl": "mac16_2stage.v",
        "latency": 2,
        "core_util": 55,
        "abc_area": 1,
        "description": "2-stage pipelined MAC, area-focused synth + denser floorplan",
    },
    {
        "name": "mac16_3stage_default",
        "rtl": "mac16_3stage.v",
        "latency": 3,
        "core_util": 40,
        "abc_area": 0,
        "description": "3-stage split-8x8 MAC, timing-focused synth (max Fmax)",
    },
    {
        "name": "mac16_3stage_area_opt",
        "rtl": "mac16_3stage.v",
        "latency": 3,
        "core_util": 55,
        "abc_area": 1,
        "description": "3-stage split-8x8 MAC, area-focused synth + denser floorplan",
    },
]


def verify_rtl(cand: dict[str, Any], work_dir: Path, *, skip_sim: bool = False) -> bool | None:
    """Run self-checking iverilog simulation against tb_mac16.v."""
    if skip_sim:
        return None
    if shutil.which("iverilog") is None or shutil.which("vvp") is None:
        print(
            f"[warn] iverilog/vvp not found on PATH; skipping functional simulation for {cand['name']}",
            file=sys.stderr,
            flush=True,
        )
        return None

    sim_bin = work_dir / "runs" / cand["name"] / "sim.vvp"
    sim_bin.parent.mkdir(parents=True, exist_ok=True)
    c1 = subprocess.run(
        [
            "iverilog",
            "-g2005",
            f"-Ptb_mac16.LATENCY={cand['latency']}",
            "-o",
            str(sim_bin),
            str(BENCH_DIR / "rtl" / cand["rtl"]),
            str(BENCH_DIR / "tb_mac16.v"),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if c1.returncode != 0:
        return False
    c2 = subprocess.run(
        ["vvp", str(sim_bin)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    return c2.returncode == 0 and "PASS:" in c2.stdout


def write_candidate_config(cand: dict[str, Any], work_dir: Path, clk_period_ns: float) -> Path:
    """Generate ORFS config.mk and constraint.sdc inside ``work_dir``."""
    cfg_dir = work_dir / "configs" / cand["name"]
    cfg_dir.mkdir(parents=True, exist_ok=True)
    sdc_path = cfg_dir / "constraint.sdc"
    sdc_path.write_text(SDC_TEMPLATE.format(clk_period=clk_period_ns), encoding="utf-8")

    cfg_mk = cfg_dir / "config.mk"
    cfg_mk.write_text(
        f"""export DESIGN_NAME     = mac16
export DESIGN_NICKNAME = {cand['name']}
export PLATFORM        = sky130hd

export VERILOG_FILES   = /bench/rtl/{cand['rtl']}
export SDC_FILE        = /work/configs/{cand['name']}/constraint.sdc

export CORE_UTILIZATION = {cand['core_util']}
export ABC_AREA         = {cand['abc_area']}
export TNS_END_PERCENT  = 100
export SKIP_REPORT_METRICS = 0
""",
        encoding="utf-8",
    )
    return cfg_mk


def _mw(val: Any) -> float | None:
    return round(val * 1000.0, 5) if isinstance(val, (int, float)) and not isinstance(val, bool) else None


def _fmax(clk_ns: float, wns_ns: Any) -> float | None:
    if isinstance(wns_ns, (int, float)) and not isinstance(wns_ns, bool) and (clk_ns - wns_ns) > 0:
        return round(1000.0 / (clk_ns - wns_ns), 2)
    return None


def _extract_proxy(metrics_raw: dict[str, Any], prefix: str, clk_period_ns: float) -> dict[str, Any]:
    wns_ns = metrics_raw.get(f"{prefix}timing__setup__ws")
    area_um2 = metrics_raw.get(f"{prefix}design__instance__area__stdcell")
    if area_um2 is None:
        area_um2 = metrics_raw.get(f"{prefix}design__instance__area")
    return {
        "wns_ns": wns_ns,
        "fmax_mhz": _fmax(clk_period_ns, wns_ns),
        "area_um2": area_um2,
        "power_mw": _mw(metrics_raw.get(f"{prefix}power__total")),
    }


def parse_orfs_metrics(
    cand: dict[str, Any],
    work_dir: Path,
    clk_period_ns: float,
    fidelity: str,
    exit_code: int,
    elapsed_s: float | None,
    func_pass: bool | None,
) -> dict[str, Any]:
    """Parse ORFS stage JSON outputs into a portable candidate record (no local paths)."""
    spec = FIDELITY_SPEC[fidelity]
    prefix = spec["prefix"]
    logs_dir = work_dir / "runs" / cand["name"] / "logs" / "sky130hd" / cand["name"] / "base"

    metrics_raw: dict[str, Any] = {}
    if logs_dir.is_dir():
        for jf in sorted(logs_dir.glob("*.json")):
            try:
                metrics_raw.update(json.loads(jf.read_text(encoding="utf-8")))
            except Exception:
                pass

    wns_ns = metrics_raw.get(f"{prefix}timing__setup__ws")
    tns_ns = metrics_raw.get(f"{prefix}timing__setup__tns")
    hold_wns_ns = metrics_raw.get(f"{prefix}timing__hold__ws")
    stdcell_area_um2 = metrics_raw.get(f"{prefix}design__instance__area__stdcell")
    if stdcell_area_um2 is None:
        stdcell_area_um2 = metrics_raw.get(f"{prefix}design__instance__area")
    cells = metrics_raw.get(f"{prefix}design__instance__count__stdcell")
    util_pct = metrics_raw.get(f"{prefix}design__instance__utilization")
    if isinstance(util_pct, (int, float)) and not isinstance(util_pct, bool) and util_pct <= 1.0:
        util_pct = round(util_pct * 100.0, 2)

    power_mw = _mw(metrics_raw.get(f"{prefix}power__total"))
    leakage_w = metrics_raw.get(f"{prefix}power__leakage__total")
    leakage_mw = (
        round(leakage_w * 1000.0, 7)
        if isinstance(leakage_w, (int, float)) and not isinstance(leakage_w, bool)
        else None
    )

    if fidelity == "signoff":
        drc = metrics_raw.get("detailedroute__route__drc_errors")
        wirelength_um = metrics_raw.get("detailedroute__route__wirelength")
    else:
        drc = None
        wirelength_um = None

    has_core = wns_ns is not None and stdcell_area_um2 is not None and power_mw is not None
    if fidelity == "signoff":
        verified = exit_code == 0 and has_core and drc is not None
    else:
        verified = exit_code == 0 and has_core

    proxies: dict[str, Any] = {
        "floorplan": _extract_proxy(metrics_raw, "floorplan__", clk_period_ns),
    }
    if fidelity in ("cts_proxy", "signoff"):
        proxies["cts"] = _extract_proxy(metrics_raw, "cts__", clk_period_ns)

    return {
        "name": cand["name"],
        "rtl": cand["rtl"],
        "latency_cycles": cand["latency"],
        "knobs": {"core_util": cand["core_util"], "abc_area": cand["abc_area"]},
        "description": cand["description"],
        "clock_ns": clk_period_ns,
        "fidelity": fidelity,
        "exit_code": exit_code,
        "runtime_s": elapsed_s,
        "verified": verified,
        "functional_pass": func_pass,
        "metrics": {
            "wns_ns": wns_ns,
            "tns_ns": tns_ns,
            "hold_wns_ns": hold_wns_ns,
            "fmax_mhz": _fmax(clk_period_ns, wns_ns),
            "area_um2": stdcell_area_um2,
            "cells": cells,
            "util_pct": util_pct,
            "power_mw": power_mw,
            "power_breakdown_mw": {
                "internal": _mw(metrics_raw.get(f"{prefix}power__internal__total")),
                "switching": _mw(metrics_raw.get(f"{prefix}power__switching__total")),
                "leakage": leakage_mw,
            },
            "drc_violations": drc,
            "wirelength_um": wirelength_um,
        },
        "proxies": proxies,
        "log_path": None,
    }


def run_candidate(
    cand: dict[str, Any],
    work_dir: Path,
    clk_period_ns: float,
    fidelity: str,
    image: str,
    *,
    reuse_existing: bool = False,
    skip_sim: bool = False,
) -> dict[str, Any]:
    """Execute one candidate through OpenROAD-flow-scripts inside Docker."""
    spec = FIDELITY_SPEC[fidelity]
    func_pass = verify_rtl(cand, work_dir, skip_sim=skip_sim)
    out_dir = work_dir / "runs" / cand["name"]
    stage_json = out_dir / "logs" / "sky130hd" / cand["name"] / "base" / spec["stage_json"]

    if reuse_existing and stage_json.is_file():
        print(
            f">>> Reusing existing {fidelity} run for {cand['name']} (func_pass={func_pass})",
            flush=True,
        )
        return parse_orfs_metrics(
            cand, work_dir, clk_period_ns, fidelity, exit_code=0, elapsed_s=None, func_pass=func_pass
        )

    write_candidate_config(cand, work_dir, clk_period_ns)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "orfs.log"

    cmd_inside = (
        "source /OpenROAD-flow-scripts/env.sh && "
        "cd /OpenROAD-flow-scripts/flow && "
        f"make DESIGN_CONFIG=/work/configs/{cand['name']}/config.mk "
        f"WORK_HOME=/work/runs/{cand['name']} "
        f"{spec['make_target']}"
    )
    docker_cmd = [
        "docker",
        "run",
        "--rm",
        "-u",
        f"{os.getuid()}:{os.getgid()}",
        "-v",
        f"{BENCH_DIR}:/bench:ro",
        "-v",
        f"{work_dir.resolve()}:/work",
        image,
        "bash",
        "-c",
        cmd_inside,
    ]

    print(
        f">>> Starting {cand['name']} (fidelity={fidelity}, clk={clk_period_ns}ns, func_pass={func_pass})...",
        flush=True,
    )
    t0 = time.monotonic()
    proc = subprocess.run(docker_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    elapsed_s = round(time.monotonic() - t0, 2)
    log_path.write_text(proc.stdout, encoding="utf-8")

    res = parse_orfs_metrics(
        cand, work_dir, clk_period_ns, fidelity, proc.returncode, elapsed_s, func_pass
    )
    m = res["metrics"]
    print(
        f"<<< Finished {cand['name']} in {elapsed_s}s | exit={proc.returncode} "
        f"verified={res['verified']} | WNS={m['wns_ns']}ns Fmax={m['fmax_mhz']}MHz "
        f"Area={m['area_um2']}um2 Pwr={m['power_mw']}mW DRC={m['drc_violations']}",
        flush=True,
    )
    return res


def build_constraints(
    clk_period_ns: float,
    area_um2: float,
    power_mw: float,
    profile: str,
) -> dict[str, Any]:
    """Build canonical nested ``design_state.constraints``."""
    return {
        "clock": {
            "clk_mhz": round(1000.0 / clk_period_ns, 2),
        },
        "timing": {
            "wns_ns_target": 0,
            "tns_ns_target": 0,
            "hold_wns_ns_target": 0,
        },
        "area": {
            "area_um2": area_um2,
        },
        "power": {
            "power_mw": power_mw,
        },
        "objective": {
            "mode": "weighted",
            "profile": "balanced" if profile == "all" else profile,
            "min_fidelity": "cts_proxy",
        },
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the opt-in sky130hd mac16 OpenROAD PPA benchmark and score via tools/ppa_score.py."
    )
    parser.add_argument(
        "--fidelity",
        choices=list(FIDELITY_SPEC.keys()),
        default="signoff",
        help="ORFS stop stage & fidelity tag (default: signoff)",
    )
    parser.add_argument(
        "--clk-ns",
        type=float,
        default=8.0,
        help="Target clock period in ns (default: 8.0 = 125.0 MHz)",
    )
    parser.add_argument(
        "--area-max-um2",
        type=float,
        default=30000.0,
        help="Hard stdcell area ceiling in um^2 (default: 30000.0)",
    )
    parser.add_argument(
        "--power-max-mw",
        type=float,
        default=5.0,
        help="Hard total power ceiling in mW (default: 5.0)",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=2,
        help="Parallel Docker runs (default: 2)",
    )
    parser.add_argument(
        "--image",
        default=DEFAULT_IMAGE,
        help=f"OpenROAD-flow-scripts Docker image (default: {DEFAULT_IMAGE})",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=DEFAULT_WORK_DIR,
        help=f"Scratch directory for ORFS configs/runs/logs (default: {DEFAULT_WORK_DIR})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output bundle JSON path (default: <work-dir>/results.json)",
    )
    parser.add_argument(
        "--only",
        nargs="*",
        choices=[c["name"] for c in CANDIDATES],
        help="Run only the named candidates",
    )
    parser.add_argument(
        "--reuse-existing",
        action="store_true",
        help="Reuse completed runs whose target stage JSON already exists in --work-dir",
    )
    parser.add_argument(
        "--profile",
        choices=["balanced", "low_power", "high_perf", "low_area", "all"],
        default="all",
        help="Profile passed to tools/ppa_score.py after runs complete (default: all)",
    )
    parser.add_argument(
        "--skip-sim",
        action="store_true",
        help="Skip iverilog functional verification",
    )
    parser.add_argument(
        "--skip-score",
        action="store_true",
        help="Write the bundle JSON without invoking tools/ppa_score.py",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.clk_ns <= 0:
        parser.error("--clk-ns must be positive")
    if args.jobs < 1:
        parser.error("--jobs must be >= 1")
    if shutil.which("docker") is None and not args.reuse_existing:
        print("run_bench: error: 'docker' CLI not found on PATH", file=sys.stderr)
        return 2

    work_dir = args.work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    output_path = (args.output if args.output is not None else work_dir / "results.json").resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    selected = [c for c in CANDIDATES if not args.only or c["name"] in args.only]
    results_by_name: dict[str, dict[str, Any]] = {}

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futs = {
            pool.submit(
                run_candidate,
                c,
                work_dir,
                args.clk_ns,
                args.fidelity,
                args.image,
                reuse_existing=args.reuse_existing,
                skip_sim=args.skip_sim,
            ): c["name"]
            for c in selected
        }
        for fut in as_completed(futs):
            res = fut.result()
            results_by_name[res["name"]] = res

    ordered_runs = [results_by_name[c["name"]] for c in selected]
    payload = {
        "platform": "sky130hd",
        "image": args.image,
        "constraints": build_constraints(
            args.clk_ns,
            args.area_max_um2,
            args.power_max_mw,
            args.profile,
        ),
        "runs": ordered_runs,
    }
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {output_path} (local ORFS logs under {work_dir / 'runs'})", flush=True)

    if args.skip_score:
        return 0

    score_cmd = [
        sys.executable,
        str(PPA_SCORE_CLI),
        "--candidates",
        str(output_path),
        "--profile",
        args.profile,
    ]
    print(f"\nScoring via: {' '.join(score_cmd)}", flush=True)
    score_proc = subprocess.run(score_cmd)
    return score_proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
