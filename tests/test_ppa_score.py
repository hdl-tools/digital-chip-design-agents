"""Unit tests for tools/ppa_score.py — deterministic feasibility-first PPA scorer."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO_ROOT

PPA_SCORE_CLI = REPO_ROOT / "tools" / "ppa_score.py"


def _base_constraints(**overrides) -> dict:
    c = {
        "clock": {"clk_mhz": 125.0},
        "timing": {"wns_ns_target": 0.0, "tns_ns_target": 0.0, "hold_wns_ns_target": 0.0},
        "area": {"area_um2": 30000.0},
        "power": {"power_mw": 5.0},
        "objective": {
            "mode": "weighted",
            "profile": "balanced",
            "min_fidelity": "cts_proxy",
        },
    }
    for k, v in overrides.items():
        c[k] = v
    return c


def _ppa_run(
    name: str,
    *,
    wns_ns: float | None = 0.5,
    tns_ns: float | None = 0.0,
    hold_wns_ns: float | None = 0.3,
    area_um2: float | None = 15000.0,
    power_mw: float | None = 2.0,
    drc_violations: int | None = 0,
    verified: bool = True,
    functional_pass: bool | None = True,
    fidelity: str = "signoff",
    extra_metrics: dict | None = None,
) -> dict:
    metrics = {
        "wns_ns": wns_ns,
        "tns_ns": tns_ns,
        "hold_wns_ns": hold_wns_ns,
        "area_um2": area_um2,
        "power_mw": power_mw,
        "drc_violations": drc_violations,
    }
    if extra_metrics:
        metrics.update(extra_metrics)
    rec = {
        "name": name,
        "verified": verified,
        "fidelity": fidelity,
        "metrics": metrics,
    }
    if functional_pass is not None:
        rec["functional_pass"] = functional_pass
    return rec


def test_hard_feasibility_gates_disqualify_timing_drc_unverified_and_functional(ppa_score):
    constraints = _base_constraints()
    runs = [
        _ppa_run("neg_wns_low_power", wns_ns=-0.445, area_um2=13000.0, power_mw=1.1, drc_violations=0),
        _ppa_run("drc_dirty", wns_ns=1.0, area_um2=12000.0, power_mw=1.2, drc_violations=3),
        _ppa_run("unverified_run", wns_ns=1.2, area_um2=11000.0, power_mw=1.0, verified=False),
        _ppa_run("func_failed", wns_ns=1.2, area_um2=11000.0, power_mw=1.0, functional_pass=False),
        _ppa_run("feasible_ref", wns_ns=0.57, area_um2=16000.0, power_mw=2.5, drc_violations=0),
    ]

    result = ppa_score.evaluate_candidates(runs, constraints, domain="ppa")
    assert result["feasible_count"] == 1
    assert result["winner"] == "feasible_ref"
    assert result["ranked"][0]["name"] == "feasible_ref"
    assert result["ranked"][0]["feasible"] is True
    assert result["pareto_feasible"] == ["feasible_ref"]
    assert "neg_wns_low_power" not in result["pareto_feasible"]

    by_name = {r["name"]: r for r in result["ranked"]}
    for bad in ("neg_wns_low_power", "drc_dirty", "unverified_run", "func_failed"):
        assert by_name[bad]["feasible"] is False
        assert by_name[bad]["violations"]
        assert by_name[bad]["authoritative"] is False

    # Additional hard gates: hold slack, LEC, LVS
    assert ppa_score.check_feasibility(
        _ppa_run("bad_hold", hold_wns_ns=-0.05), constraints
    )
    assert ppa_score.check_feasibility(
        _ppa_run("bad_lec", extra_metrics={"lec_non_equivalent": 1}), constraints
    )
    assert ppa_score.check_feasibility(
        _ppa_run("bad_lvs", extra_metrics={"lvs_errors": 2}), constraints
    )


def test_degenerate_wns_above_clock_period_is_infeasible_not_crash(ppa_score):
    constraints = _base_constraints(clock={"clk_mhz": 125.0})  # period = 8.0 ns
    runs = [
        _ppa_run("wns_above_period", wns_ns=9.0),
        _ppa_run("wns_equal_period", wns_ns=8.0),
    ]

    result = ppa_score.evaluate_candidates(runs, constraints, domain="ppa")
    assert result["feasible_count"] == 0
    assert result["winner"] is None
    for entry in result["ranked"]:
        assert entry["feasible"] is False
        assert "invalid:wns_ns" in entry["violations"]
        assert entry["metrics"]["fmax_mhz"] is None


def test_custom_weights_normalize_and_all_zero_raises(ppa_score, tmp_path):
    norm = ppa_score.resolve_weights(
        {"profile": "custom", "weights": {"perf": 2, "power": 1, "area": 1}}
    )
    assert norm == pytest.approx({"perf": 0.5, "power": 0.25, "area": 0.25})
    assert sum(norm.values()) == pytest.approx(1.0)

    with pytest.raises(ValueError):
        ppa_score.resolve_weights(
            {"profile": "custom", "weights": {"perf": 0, "power": 0, "area": 0}}
        )

    with pytest.raises(ValueError):
        ppa_score.resolve_weights(
            {"profile": "custom", "weights": {"perf": -1, "power": 2, "area": 1}}
        )

    bad_bundle = {
        "constraints": _base_constraints(
            objective={
                "mode": "weighted",
                "profile": "custom",
                "weights": {"perf": 0, "power": 0, "area": 0},
            }
        ),
        "runs": [_ppa_run("cand1")],
    }
    bundle_path = tmp_path / "bad_weights.json"
    bundle_path.write_text(json.dumps(bad_bundle), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(PPA_SCORE_CLI), "--candidates", str(bundle_path), "--json"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2


def test_null_budgets_relative_normalization_and_single_run(ppa_score):
    constraints = _base_constraints(
        area={"area_um2": None},
        power={"power_mw": None},
    )

    # Single feasible candidate must not crash and receives 0.0 relative margins
    one = ppa_score.evaluate_candidates([_ppa_run("solo", wns_ns=0.5, area_um2=14000.0, power_mw=2.0)], constraints)
    assert one["relative_normalization"] is True
    assert one["feasible_count"] == 1
    assert one["winner"] == "solo"
    assert one["ranked"][0]["scoring"]["area_margin"] == 0.0
    assert one["ranked"][0]["scoring"]["power_margin"] == 0.0

    # Two feasible candidates use min-max relative normalization across feasible set
    two = ppa_score.evaluate_candidates(
        [
            _ppa_run("small_low_pwr", wns_ns=0.5, area_um2=10000.0, power_mw=1.5),
            _ppa_run("big_high_pwr", wns_ns=0.5, area_um2=20000.0, power_mw=3.0),
        ],
        constraints,
    )
    assert two["relative_normalization"] is True
    assert two["winner"] == "small_low_pwr"
    by_name = {r["name"]: r for r in two["ranked"]}
    assert by_name["small_low_pwr"]["scoring"]["area_margin"] == pytest.approx(1.0)
    assert by_name["small_low_pwr"]["scoring"]["power_margin"] == pytest.approx(1.0)
    assert by_name["big_high_pwr"]["scoring"]["area_margin"] == pytest.approx(0.0)
    assert by_name["big_high_pwr"]["scoring"]["power_margin"] == pytest.approx(0.0)


def test_fidelity_below_min_fidelity_is_scorable_but_not_authoritative(ppa_score):
    constraints = _base_constraints(
        objective={"mode": "weighted", "profile": "balanced", "min_fidelity": "cts_proxy"}
    )
    runs = [
        _ppa_run("fp_cand", wns_ns=1.0, area_um2=12000.0, power_mw=1.2, drc_violations=None, fidelity="floorplan_proxy"),
        _ppa_run("cts_cand", wns_ns=0.6, area_um2=13000.0, power_mw=1.8, drc_violations=None, fidelity="cts_proxy"),
        _ppa_run("so_cand", wns_ns=0.5, area_um2=13500.0, power_mw=1.9, drc_violations=0, fidelity="signoff"),
    ]

    result = ppa_score.evaluate_candidates(runs, constraints, domain="ppa")
    by_name = {r["name"]: r for r in result["ranked"]}

    assert by_name["fp_cand"]["feasible"] is True
    assert by_name["fp_cand"]["authoritative"] is False
    assert by_name["fp_cand"]["fidelity_warning"]
    assert by_name["fp_cand"]["scoring"]["utility_score"] is not None

    assert by_name["cts_cand"]["feasible"] is True
    assert by_name["cts_cand"]["authoritative"] is True
    assert by_name["cts_cand"]["fidelity_warning"] is None

    assert by_name["so_cand"]["feasible"] is True
    assert by_name["so_cand"]["authoritative"] is True
    assert by_name["so_cand"]["fidelity_warning"] is None


def test_architecture_domain_scores_design_state_candidates(ppa_score, tmp_path):
    design_state = {
        "format_version": "1.5",
        "design_name": "dsp_core",
        "constraints": {
            "clock": {"clk_mhz": 500.0},
            "area": {"area_um2": 2000000.0},
            "power": {"power_mw": 100.0},
            "objective": {"mode": "weighted", "profile": "low_power"},
        },
        "architecture": {
            "selected_candidate": "pipe4",
            "candidates": [
                {
                    "name": "pipe4",
                    "freq_mhz": 550.0,
                    "area_um2": 1500000.0,
                    "power_mw": 70.0,
                    "status": "selected",
                    "fidelity": "analytical_est",
                },
                {
                    "name": "pipe2_slow",
                    "freq_mhz": 420.0,
                    "area_um2": 1100000.0,
                    "power_mw": 50.0,
                    "status": "rejected",
                    "fidelity": "mcpat_est",
                },
                {
                    "name": "marked_infeasible",
                    "freq_mhz": 600.0,
                    "area_um2": 1200000.0,
                    "power_mw": 60.0,
                    "status": "infeasible",
                    "fidelity": "cts_proxy",
                },
            ],
        },
    }

    res = ppa_score.evaluate_candidates(
        design_state["architecture"]["candidates"],
        design_state["constraints"],
        domain="architecture",
    )
    by_name = {r["name"]: r for r in res["ranked"]}

    assert res["winner"] == "pipe4"
    assert by_name["pipe4"]["feasible"] is True
    assert by_name["pipe4"]["authoritative"] is False
    assert by_name["pipe2_slow"]["feasible"] is False
    assert by_name["marked_infeasible"]["feasible"] is False
    assert all(r["authoritative"] is False for r in res["ranked"])

    # Also verify CLI --design-state auto-defaults to architecture domain
    ds_path = tmp_path / "design_state.json"
    ds_path.write_text(json.dumps(design_state), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(PPA_SCORE_CLI), "--design-state", str(ds_path), "--json"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    cli_out = json.loads(proc.stdout)
    assert cli_out["domain"] == "architecture"
    assert cli_out["winner"] == "pipe4"
    assert all(r["authoritative"] is False for r in cli_out["ranked"])


def test_hls_domain_feasibility_pareto_and_renormalized_weights(ppa_score):
    constraints = {
        "clock": {"clk_mhz": 200.0},
        "hls": {"target_latency_cycles": 100, "target_ii": 4},
        "objective": {"mode": "weighted", "profile": "balanced", "min_fidelity": "cts_proxy"},
    }
    runs = [
        {
            "name": "fast_dsp_heavy",
            "verified": True,
            "fidelity": "signoff",
            "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 40, "ii_cycles": 1, "dsp_count": 16},
        },
        {
            "name": "compact_dsp_light",
            "verified": True,
            "fidelity": "signoff",
            "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 80, "ii_cycles": 2, "dsp_count": 4},
        },
        {
            "name": "dominated_hls",
            "verified": True,
            "fidelity": "signoff",
            "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 90, "ii_cycles": 3, "dsp_count": 16},
        },
        {
            "name": "bad_cosim",
            "verified": True,
            "fidelity": "signoff",
            "metrics": {"cosim_match": False, "latch_count": 0, "latency_cycles": 20, "ii_cycles": 1, "dsp_count": 2},
        },
        {
            "name": "bad_latch",
            "verified": True,
            "fidelity": "signoff",
            "metrics": {"cosim_match": True, "latch_count": 1, "latency_cycles": 20, "ii_cycles": 1, "dsp_count": 2},
        },
        {
            "name": "bad_latency",
            "verified": True,
            "fidelity": "signoff",
            "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 120, "ii_cycles": 1, "dsp_count": 2},
        },
        {
            "name": "bad_ii",
            "verified": True,
            "fidelity": "signoff",
            "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 50, "ii_cycles": 8, "dsp_count": 2},
        },
    ]

    res = ppa_score.evaluate_candidates(runs, constraints, domain="hls")
    assert res["feasible_count"] == 3
    assert res["pareto_feasible"] == ["compact_dsp_light", "fast_dsp_heavy"]

    by_name = {r["name"]: r for r in res["ranked"]}
    for bad in ("bad_cosim", "bad_latch", "bad_latency", "bad_ii"):
        assert by_name[bad]["feasible"] is False

    for good in ("fast_dsp_heavy", "compact_dsp_light", "dominated_hls"):
        assert by_name[good]["feasible"] is True
        scoring = by_name[good]["scoring"]
        assert scoring["edap_pj_ns_mm2"] is None
        eff_w = scoring["effective_weights"]
        assert "power" not in eff_w
        assert sum(eff_w.values()) == pytest.approx(1.0)
        assert eff_w["perf"] == pytest.approx(0.34 / 0.67, rel=1e-4)
        assert eff_w["area"] == pytest.approx(0.33 / 0.67, rel=1e-4)


def test_orfs_loader_derives_fmax_from_wns_prefers_stdcell_and_reads_5_2_drc(ppa_score, tmp_path):
    base_dir = tmp_path / "orfs_work" / "logs" / "sky130hd" / "mac" / "base"
    base_dir.mkdir(parents=True)

    (base_dir / "2_1_floorplan.json").write_text(
        json.dumps(
            {
                "floorplan__timing__setup__ws": 1.10642,
                "floorplan__timing__setup__tns": 0.0,
                "floorplan__timing__hold__ws": 0.403,
                "floorplan__timing__fmax": 9.99e8,  # inverted bogus value to ignore
                "floorplan__design__instance__area__stdcell": 11865.1,
                "floorplan__design__die__area": 30356.1,
                "floorplan__design__core__area": 28935.3,
                "floorplan__power__total": 0.00113684,
            }
        ),
        encoding="utf-8",
    )
    (base_dir / "4_1_cts.json").write_text(
        json.dumps(
            {
                "cts__timing__setup__ws": 0.542204,
                "cts__timing__setup__tns": 0.0,
                "cts__timing__hold__ws": 0.48439,
                "cts__timing__fmax": 9.99e8,
                "cts__design__instance__area__stdcell": 12866.1,
                "cts__design__die__area": 30356.1,
                "cts__design__core__area": 28935.3,
                "cts__power__total": 0.00177071,
            }
        ),
        encoding="utf-8",
    )
    (base_dir / "5_2_route.json").write_text(
        json.dumps(
            {
                "detailedroute__route__drc_errors": 2,
                "detailedroute__route__wirelength": 27217,
            }
        ),
        encoding="utf-8",
    )
    (base_dir / "6_report.json").write_text(
        json.dumps(
            {
                "finish__timing__setup__ws": 0.574022,
                "finish__timing__setup__tns": 0.0,
                "finish__timing__hold__ws": 0.479106,
                "finish__timing__fmax": 9.99e8,  # inverted bogus value to ignore
                "finish__design__instance__area__stdcell": 12866.1,
                "finish__design__die__area": 30356.1,
                "finish__design__core__area": 28935.3,
                "finish__power__total": 0.0017469,
                "finish__power__internal__total": 0.00101517,
                "finish__power__switching__total": 0.000731724,
                "finish__power__leakage__total": 5.86398e-9,
            }
        ),
        encoding="utf-8",
    )

    work_dir = tmp_path / "orfs_work"
    constraints = _base_constraints(clock={"clk_mhz": 125.0})

    # Signoff fidelity: derives fmax from WNS, prefers stdcell area, reads DRC from 5_2_route.json
    so = ppa_score.load_orfs_candidate("mac_so", work_dir, fidelity="signoff", clk_mhz=125.0)
    expected_fmax = 1000.0 / (8.0 - 0.574022)
    assert so["metrics"]["fmax_mhz"] == pytest.approx(expected_fmax, rel=1e-3)
    assert so["metrics"]["area_um2"] == pytest.approx(12866.1)
    assert so["metrics"]["die_area_um2"] == pytest.approx(30356.1)
    assert so["metrics"]["power_mw"] == pytest.approx(1.7469, rel=1e-4)
    assert so["metrics"]["drc_violations"] == 2
    assert so["verified"] is True
    # Non-zero DRC makes signoff infeasible
    so_viol = ppa_score.check_feasibility(so, constraints, fidelity="signoff")
    assert any("drc" in v for v in so_viol)

    # Die area override
    so_die = ppa_score.load_orfs_candidate(
        "mac_die", work_dir, fidelity="signoff", clk_mhz=125.0, area_metric="die"
    )
    assert so_die["metrics"]["area_um2"] == pytest.approx(30356.1)

    # CTS proxy: DRC is absent and excused
    cts = ppa_score.load_orfs_candidate("mac_cts", work_dir, fidelity="cts_proxy", clk_mhz=125.0)
    assert cts["metrics"]["drc_violations"] is None
    assert cts["metrics"]["area_um2"] == pytest.approx(12866.1)
    assert cts["metrics"]["power_mw"] == pytest.approx(1.77071, rel=1e-4)
    assert ppa_score.check_feasibility(cts, constraints, fidelity="cts_proxy") == []

    # Floorplan proxy
    fp = ppa_score.load_orfs_candidate("mac_fp", work_dir, fidelity="floorplan_proxy", clk_mhz=125.0)
    assert fp["metrics"]["area_um2"] == pytest.approx(11865.1)
    assert fp["metrics"]["power_mw"] == pytest.approx(1.13684, rel=1e-4)


def test_compare_prev_full_verdict_table(ppa_score):
    c_weighted = _base_constraints(objective={"mode": "weighted", "profile": "low_power"})
    c_pareto = _base_constraints(objective={"mode": "pareto", "profile": "balanced"})
    c_satisfice = _base_constraints(objective={"mode": "satisfice"})

    feas_a = _ppa_run("r", wns_ns=0.5, area_um2=15000.0, power_mw=2.0)
    infeas_wns = _ppa_run("r", wns_ns=-0.5, area_um2=15000.0, power_mw=2.0)

    # Row 1: infeasible -> feasible => improved
    r1 = ppa_score.compare_prev(infeas_wns, feas_a, c_weighted)
    assert r1["verdict"] == "improved"

    # Row 2: feasible -> infeasible => regressed
    r2 = ppa_score.compare_prev(feas_a, infeas_wns, c_weighted)
    assert r2["verdict"] == "regressed"

    # Row 3a: infeasible -> infeasible, newly breaks binary gate (drc 0 -> 1) => regressed
    infeas_wns_better_drc_bad = _ppa_run("r", wns_ns=-0.1, area_um2=15000.0, power_mw=2.0, drc_violations=1)
    r3a = ppa_score.compare_prev(infeas_wns, infeas_wns_better_drc_bad, c_weighted)
    assert r3a["verdict"] == "regressed"

    # Row 3b: infeasible -> infeasible, newly breaks hold (>=0 -> <0) => regressed
    infeas_hold_bad = _ppa_run("r", wns_ns=-0.1, hold_wns_ns=-0.05, area_um2=15000.0, power_mw=2.0)
    r3b = ppa_score.compare_prev(infeas_wns, infeas_hold_bad, c_weighted)
    assert r3b["verdict"] == "regressed"

    # Row 3c: infeasible -> infeasible, newly breaks verified => regressed
    infeas_unver = _ppa_run("r", wns_ns=-0.1, verified=False)
    r3c = ppa_score.compare_prev(infeas_wns, infeas_unver, c_weighted)
    assert r3c["verdict"] == "regressed"

    # Row 3d: infeasible -> infeasible, all violations worse/equal with >=1 strictly worse => regressed
    infeas_wns_worse = _ppa_run("r", wns_ns=-0.8, area_um2=15000.0, power_mw=2.0)
    r3d = ppa_score.compare_prev(infeas_wns, infeas_wns_worse, c_weighted)
    assert r3d["verdict"] == "regressed"

    # Row 4: infeasible -> infeasible, violation strictly reduced => improved
    infeas_wns_better = _ppa_run("r", wns_ns=-0.2, area_um2=15000.0, power_mw=2.0)
    r4 = ppa_score.compare_prev(infeas_wns, infeas_wns_better, c_weighted)
    assert r4["verdict"] == "improved"

    # Row 5: infeasible -> infeasible, equal within eps => no_progress
    infeas_wns_same = _ppa_run("r", wns_ns=-0.50001, area_um2=15000.0, power_mw=2.0)
    r5 = ppa_score.compare_prev(infeas_wns, infeas_wns_same, c_weighted)
    assert r5["verdict"] == "no_progress"

    # Row 6: infeasible -> infeasible, mixed violation trade-off (WNS better, area violation worse) => infeasible
    infeas_prev_mix = _ppa_run("r", wns_ns=-0.5, area_um2=31000.0, power_mw=2.0)
    infeas_curr_mix = _ppa_run("r", wns_ns=-0.2, area_um2=33000.0, power_mw=2.0)
    r6 = ppa_score.compare_prev(infeas_prev_mix, infeas_curr_mix, c_weighted)
    assert r6["verdict"] == "infeasible"

    # Row 7: feasible -> feasible, curr Pareto-dominates prev => improved
    feas_better = _ppa_run("r", wns_ns=0.8, area_um2=14000.0, power_mw=1.8)
    r7 = ppa_score.compare_prev(feas_a, feas_better, c_weighted)
    assert r7["verdict"] == "improved"

    # Row 8: feasible -> feasible, prev Pareto-dominates curr => regressed
    r8 = ppa_score.compare_prev(feas_better, feas_a, c_weighted)
    assert r8["verdict"] == "regressed"

    # Row 9: feasible -> feasible, all metrics equal within eps => no_progress
    feas_same = _ppa_run("r", wns_ns=0.5, area_um2=15000.0, power_mw=2.00001)
    r9 = ppa_score.compare_prev(feas_a, feas_same, c_weighted)
    assert r9["verdict"] == "no_progress"

    # Rows 10a/b/c: feasible -> feasible, mutually non-dominated, weighted mode
    # low_power weights = {perf: 0.2, power: 0.6, area: 0.2}
    # Trade a little area (+1000 um2 = -0.0333 margin) for big power win (-1.0 mW = +0.20 margin)
    feas_low_pwr = _ppa_run("r", wns_ns=0.5, area_um2=16000.0, power_mw=1.0)
    r10a = ppa_score.compare_prev(feas_a, feas_low_pwr, c_weighted)
    assert r10a["verdict"] == "improved"
    assert r10a["deltas"]["utility_score"] > 0

    # Reverse direction: utility goes down => regressed
    r10c = ppa_score.compare_prev(feas_low_pwr, feas_a, c_weighted)
    assert r10c["verdict"] == "regressed"
    assert r10c["deltas"]["utility_score"] < 0

    # Exact weighted tie within eps: trade area +3000 (-0.10 area margin * 0.2 = -0.02)
    # for power -0.16667 (+0.03333 power margin * 0.6 = +0.02)
    feas_tie_prev = _ppa_run("r", wns_ns=0.5, area_um2=15000.0, power_mw=2.0)
    feas_tie_curr = _ppa_run("r", wns_ns=0.5, area_um2=18000.0, power_mw=2.0 - (0.10 * 0.2 / 0.6) * 5.0)
    r10b = ppa_score.compare_prev(feas_tie_prev, feas_tie_curr, c_weighted)
    assert r10b["verdict"] == "no_progress"

    # Row 11: feasible -> feasible, mutually non-dominated, pareto mode => pareto_tradeoff
    r11 = ppa_score.compare_prev(feas_a, feas_low_pwr, c_pareto)
    assert r11["verdict"] == "pareto_tradeoff"

    # Row 12: feasible -> feasible, mutually non-dominated, satisfice mode => no_progress
    r12 = ppa_score.compare_prev(feas_a, feas_low_pwr, c_satisfice)
    assert r12["verdict"] == "no_progress"


def test_cli_exit_codes_and_bundle_vs_bare_candidates(tmp_path):
    constraints = _base_constraints()
    feasible = _ppa_run("good", wns_ns=0.6, area_um2=14000.0, power_mw=1.8)
    infeasible = _ppa_run("bad", wns_ns=-0.5, area_um2=12000.0, power_mw=1.5)

    # 1. Self-contained bundle -> exit 0
    bundle_path = tmp_path / "bundle.json"
    bundle_path.write_text(json.dumps({"constraints": constraints, "runs": [infeasible, feasible]}), encoding="utf-8")
    p_bundle = subprocess.run(
        [sys.executable, str(PPA_SCORE_CLI), "--candidates", str(bundle_path), "--json"],
        capture_output=True,
        text=True,
    )
    assert p_bundle.returncode == 0, p_bundle.stderr
    assert json.loads(p_bundle.stdout)["winner"] == "good"

    # 2. Bare list + --constraints -> exit 0
    bare_path = tmp_path / "bare.json"
    bare_path.write_text(json.dumps([feasible]), encoding="utf-8")
    c_path = tmp_path / "constraints.json"
    c_path.write_text(json.dumps(constraints), encoding="utf-8")
    p_bare = subprocess.run(
        [
            sys.executable,
            str(PPA_SCORE_CLI),
            "--candidates",
            str(bare_path),
            "--constraints",
            str(c_path),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert p_bare.returncode == 0, p_bare.stderr
    assert json.loads(p_bare.stdout)["winner"] == "good"

    # 3. Bare list without constraints -> exit 2
    p_missing_c = subprocess.run(
        [sys.executable, str(PPA_SCORE_CLI), "--candidates", str(bare_path), "--json"],
        capture_output=True,
        text=True,
    )
    assert p_missing_c.returncode == 2

    # 4. All candidates infeasible -> exit 1
    infeas_path = tmp_path / "infeas.json"
    infeas_path.write_text(json.dumps({"constraints": constraints, "runs": [infeasible]}), encoding="utf-8")
    p_infeas = subprocess.run(
        [sys.executable, str(PPA_SCORE_CLI), "--candidates", str(infeas_path), "--json"],
        capture_output=True,
        text=True,
    )
    assert p_infeas.returncode == 1
    assert json.loads(p_infeas.stdout)["winner"] is None

    # 5. --compare-prev exit codes: improved=0, regressed=1, missing --curr=2
    prev_path = tmp_path / "prev.json"
    curr_path = tmp_path / "curr.json"
    prev_path.write_text(json.dumps(infeasible), encoding="utf-8")
    curr_path.write_text(json.dumps(feasible), encoding="utf-8")

    p_cmp_ok = subprocess.run(
        [
            sys.executable,
            str(PPA_SCORE_CLI),
            "--compare-prev",
            str(prev_path),
            "--curr",
            str(curr_path),
            "--constraints",
            str(c_path),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert p_cmp_ok.returncode == 0, p_cmp_ok.stderr
    assert json.loads(p_cmp_ok.stdout)["verdict"] == "improved"

    p_cmp_reg = subprocess.run(
        [
            sys.executable,
            str(PPA_SCORE_CLI),
            "--compare-prev",
            str(curr_path),
            "--curr",
            str(prev_path),
            "--constraints",
            str(c_path),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert p_cmp_reg.returncode == 1
    assert json.loads(p_cmp_reg.stdout)["verdict"] == "regressed"

    p_cmp_bad = subprocess.run(
        [
            sys.executable,
            str(PPA_SCORE_CLI),
            "--compare-prev",
            str(prev_path),
            "--constraints",
            str(c_path),
        ],
        capture_output=True,
        text=True,
    )
    assert p_cmp_bad.returncode == 2


def test_mac16_sky130hd_baseline_reproduces_feasibility_and_winners():
    baseline_path = REPO_ROOT / "benchmarks" / "mac16" / "baseline_sky130hd.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(PPA_SCORE_CLI),
            "--candidates",
            str(baseline_path),
            "--profile",
            "all",
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr

    results = json.loads(proc.stdout)
    assert isinstance(results, list)
    by_profile = {r["profile"]: r for r in results}
    assert set(by_profile.keys()) == {"balanced", "low_power", "high_perf", "low_area"}

    for prof in ("balanced", "low_power", "low_area"):
        assert by_profile[prof]["winner"] == "mac16_2stage_default"
    assert by_profile["high_perf"]["winner"] == "mac16_3stage_area_opt"

    for res in by_profile.values():
        assert res["feasible_count"] == 4
        assert res["total_count"] == 5
        by_name = {c["name"]: c for c in res["ranked"]}
        stage1 = by_name["mac16_1stage_default"]
        assert stage1["feasible"] is False
        assert stage1["pareto_unfiltered"] is True
        assert stage1["pareto_feasible"] is False
        assert "mac16_1stage_default" in res["pareto_unfiltered"]
        assert "mac16_1stage_default" not in res["pareto_feasible"]

    # Guard baseline hygiene: canonical nested constraints and no machine-local paths
    raw_text = baseline_path.read_text(encoding="utf-8")
    assert "/home/" not in raw_text
    assert "/Users/" not in raw_text
    bundle = json.loads(raw_text)
    assert bundle["constraints"]["clock"]["clk_mhz"] == 125.0
    assert bundle["constraints"]["objective"]["mode"] == "weighted"
    assert all(r.get("log_path") is None for r in bundle["runs"])


def test_raw_wrap_openroad_json_scores_in_evaluate_and_compare_prev(ppa_score, tmp_path):
    constraints = _base_constraints(
        objective={"mode": "weighted", "profile": "low_power", "min_fidelity": "cts_proxy"}
    )
    prev_wrap = {
        "tool": "openroad",
        "exit_code": 0,
        "status": "PASS",
        "verified": True,
        "summary": {
            "wns_ns": 0.40,
            "tns_ns": 0.0,
            "hold_wns_ns": 0.25,
            "stdcell_area_um2": 15000.0,
            "power_mw": 2.4,
            "drc_violations": 0,
            "progress_messages": ["[INFO] done"],
            "error_count": 0,
            "warning_count": 0,
        },
        "errors": [],
        "warnings": [],
        "raw_log": "/tmp/openroad-prev.log",
    }
    curr_wrap = {
        "tool": "openroad",
        "exit_code": 0,
        "status": "PASS",
        "verified": True,
        "summary": {
            "wns_ns": 0.65,
            "tns_ns": 0.0,
            "hold_wns_ns": 0.30,
            "stdcell_area_um2": 14200.0,
            "power_mw": 1.8,
            "drc_violations": 0,
            "progress_messages": ["[INFO] done"],
            "error_count": 0,
            "warning_count": 0,
        },
        "errors": [],
        "warnings": [],
        "raw_log": "/tmp/openroad-curr.log",
    }

    # evaluate_candidates scores both raw wrapper payloads cleanly
    eval_res = ppa_score.evaluate_candidates([prev_wrap, curr_wrap], constraints, domain="ppa")
    assert eval_res["feasible_count"] == 2
    assert eval_res["winner"] == "candidate_1"
    for entry in eval_res["ranked"]:
        assert entry["feasible"] is True
        assert entry["metrics"]["area_um2"] in (15000.0, 14200.0)
        assert entry["scoring"] is not None
        assert entry["scoring"]["utility_score"] is not None

    # compare_prev works directly on raw wrapper payloads
    cmp_res = ppa_score.compare_prev(prev_wrap, curr_wrap, constraints, domain="ppa")
    assert cmp_res["verdict"] == "improved"
    assert cmp_res["prev"]["feasible"] is True
    assert cmp_res["curr"]["feasible"] is True
    assert cmp_res["deltas"]["area_um2"] == pytest.approx(-800.0)
    assert cmp_res["deltas"]["power_mw"] == pytest.approx(-0.6)

    # End-to-end CLI with --design-state and raw wrap-openroad.sh JSON files
    ds_path = tmp_path / "design_state.json"
    prev_path = tmp_path / "prev_or.json"
    curr_path = tmp_path / "curr_or.json"
    ds_path.write_text(json.dumps({"format_version": "1.5", "constraints": constraints}), encoding="utf-8")
    prev_path.write_text(json.dumps(prev_wrap), encoding="utf-8")
    curr_path.write_text(json.dumps(curr_wrap), encoding="utf-8")
    proc = subprocess.run(
        [
            sys.executable,
            str(PPA_SCORE_CLI),
            "--design-state",
            str(ds_path),
            "--compare-prev",
            str(prev_path),
            "--curr",
            str(curr_path),
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    cli_cmp = json.loads(proc.stdout)
    assert cli_cmp["verdict"] == "improved"
    assert cli_cmp["curr"]["metrics"]["area_um2"] == pytest.approx(14200.0)

    # Also verify explicit None stdcell area falls back to design__instance__area in ORFS loader
    base_dir = tmp_path / "orfs_null_stdcell" / "logs" / "sky130hd" / "blk" / "base"
    base_dir.mkdir(parents=True)
    (base_dir / "4_1_cts.json").write_text(
        json.dumps(
            {
                "cts__timing__setup__ws": 0.5,
                "cts__design__instance__area__stdcell": None,
                "cts__design__instance__area": 9876.5,
                "cts__power__total": 0.002,
            }
        ),
        encoding="utf-8",
    )
    loaded = ppa_score.load_orfs_candidate(
        "blk", tmp_path / "orfs_null_stdcell", fidelity="cts_proxy", clk_mhz=125.0
    )
    assert loaded["metrics"]["area_um2"] == pytest.approx(9876.5)


def test_hls_compare_prev_invalid_metric_regresses_even_without_budget(ppa_score):
    constraints = {
        "clock": {"clk_mhz": 200.0},
        "hls": {"target_latency_cycles": 100},
        "objective": {"mode": "weighted", "profile": "balanced", "min_fidelity": "cts_proxy"},
    }
    prev_run = {
        "name": "prev_hls",
        "verified": True,
        "fidelity": "signoff",
        "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 120},
    }
    curr_bad_area = {
        "name": "curr_bad_area",
        "verified": True,
        "fidelity": "signoff",
        "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 50, "area_um2": -10},
    }
    res_area = ppa_score.compare_prev(prev_run, curr_bad_area, constraints, domain="hls")
    assert res_area["prev"]["feasible"] is False
    assert res_area["curr"]["feasible"] is False
    assert res_area["verdict"] == "regressed"

    # Also verify negative power_mw and non-positive ii_cycles with no targets/budgets
    curr_bad_power = {
        "name": "curr_bad_power",
        "verified": True,
        "fidelity": "signoff",
        "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 50, "power_mw": -0.5},
    }
    assert ppa_score.compare_prev(prev_run, curr_bad_power, constraints, domain="hls")["verdict"] == "regressed"

    curr_bad_ii = {
        "name": "curr_bad_ii",
        "verified": True,
        "fidelity": "signoff",
        "metrics": {"cosim_match": True, "latch_count": 0, "latency_cycles": 50, "ii_cycles": 0},
    }
    assert ppa_score.compare_prev(prev_run, curr_bad_ii, constraints, domain="hls")["verdict"] == "regressed"

