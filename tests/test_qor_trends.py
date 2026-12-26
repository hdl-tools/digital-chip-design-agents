"""Unit tests for tools/qor_trends.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QOR = Path(__file__).resolve().parents[1] / "tools/qor_trends.py"


def test_valid_domains_have_numeric_metrics(qor_trends):
    # Every trending domain must declare a numeric-metric list.
    for dom in qor_trends.VALID_DOMAINS:
        assert dom in qor_trends.NUMERIC_METRICS, f"{dom} missing from NUMERIC_METRICS"


def test_filter_by_design_is_case_insensitive(qor_trends):
    recs = [{"design_name": "AES_Core"}, {"design_name": "other"}, {"foo": 1}]
    assert qor_trends.filter_by_design(recs, "aes_core") == [{"design_name": "AES_Core"}]


def test_filter_by_pdk_and_tool(qor_trends):
    recs = [
        {"pdk": "sky130", "tool_used": "yosys"},
        {"pdk": "gf180mcu", "tool_used": "yosys"},
        {"pdk": "sky130", "tool_used": "dc"},
    ]
    assert qor_trends.filter_by_pdk(recs, "SKY130") == [recs[0], recs[2]]
    assert qor_trends.filter_by_tool(recs, "DC") == [recs[2]]


def test_load_domain_records_skips_malformed(qor_trends, tmp_path):
    mem = tmp_path / "memory"
    d = mem / "synthesis"
    d.mkdir(parents=True)
    (d / "experiences.jsonl").write_text(
        '{"a": 1}\n'
        "\n"                       # blank line ignored
        "not json\n"               # malformed -> skipped
        "[1, 2, 3]\n"              # valid JSON but not an object -> skipped
        '{"b": 2}\n')
    assert qor_trends.load_domain_records(mem, "synthesis") == [{"a": 1}, {"b": 2}]


def test_load_domain_records_missing_returns_empty(qor_trends, tmp_path):
    assert qor_trends.load_domain_records(tmp_path / "memory", "synthesis") == []


def test_extract_series_filters_metric_and_sorts(qor_trends):
    records = [
        {"timestamp": "2026-01-02T00:00:00Z", "key_metrics": {"wns_ns": -0.2, "cells": 100}},
        {"timestamp": "2026-01-01T00:00:00Z", "key_metrics": {"wns_ns": -0.4}},
    ]
    series = qor_trends.extract_series(records, "synthesis", "wns_ns", None)
    pts = series["wns_ns"][qor_trends._ALL_KEY]
    # Sorted by timestamp ascending; only the requested metric is present.
    assert [v for _, v in pts] == [-0.4, -0.2]
    assert "cells" not in series


def test_extract_series_groups_by_pdk(qor_trends):
    records = [
        {"timestamp": "2026-01-01T00:00:00Z", "pdk": "sky130", "key_metrics": {"wns_ns": 0.1}},
        {"timestamp": "2026-01-02T00:00:00Z", "pdk": "gf180mcu", "key_metrics": {"wns_ns": 0.2}},
    ]
    series = qor_trends.extract_series(records, "synthesis", "wns_ns", "pdk")
    assert set(series["wns_ns"].keys()) == {"sky130", "gf180mcu"}


def test_detect_regression_higher_is_better(qor_trends):
    # wns_ns is higher-is-better (closer to 0 is better); a drop is a regression.
    assert qor_trends.detect_regression("wns_ns", [-0.1, -0.5]) is not None
    assert qor_trends.detect_regression("wns_ns", [-0.5, -0.1]) is None


def test_detect_regression_lower_is_better(qor_trends):
    # drc_violations: lower is better; a rise is a regression.
    assert qor_trends.detect_regression("drc_violations", [0, 3]) is not None
    assert qor_trends.detect_regression("drc_violations", [3, 0]) is None


def test_detect_regression_needs_two_points(qor_trends):
    assert qor_trends.detect_regression("wns_ns", [-0.5]) is None
    assert qor_trends.detect_regression("wns_ns", []) is None


def test_group_key_for(qor_trends):
    rec = {"pdk": "sky130", "tool_used": "yosys"}
    assert qor_trends._group_key_for(rec, None) == qor_trends._ALL_KEY
    assert qor_trends._group_key_for(rec, "pdk") == "sky130"
    assert qor_trends._group_key_for(rec, "tool") == "yosys"
    assert qor_trends._group_key_for(rec, "pdk+tool") == "sky130|yosys"
    assert qor_trends._group_key_for({}, "pdk") == "(none)"


def _run(*args):
    return subprocess.run(
        [sys.executable, str(QOR), *args], capture_output=True, text=True)


def test_main_design_not_found_exits_1(tmp_path):
    (tmp_path / "memory").mkdir()
    res = _run("--design", "nope", "--memory-root", str(tmp_path / "memory"))
    assert res.returncode == 1


def test_main_missing_memory_root_exits_2(tmp_path):
    res = _run("--design", "x", "--memory-root", str(tmp_path / "nope"))
    assert res.returncode == 2


def test_main_reports_trend_and_regression(tmp_path, fixtures_dir):
    # The committed fixture loads, trends, and surfaces a regression in the table.
    mem = tmp_path / "memory"
    (mem / "synthesis").mkdir(parents=True)
    (mem / "synthesis" / "experiences.jsonl").write_text(
        (fixtures_dir / "sample_experiences.jsonl").read_text())
    res = _run("--design", "demo_cpu", "--memory-root", str(mem))
    assert res.returncode == 0, res.stderr
    # wns_ns trends 0.05 -> -0.02 -> -0.35 (higher-is-better): a regression.
    assert "REGRESSION" in res.stdout


def test_pd_sta_synthesis_trend_power_runtime_and_memory(qor_trends):
    """A tool-vs-tool comparison reads power, runtime and peak memory per flow; a field
    missing from NUMERIC_METRICS is silently dropped from every trend."""
    for dom in ("pd", "sta", "synthesis"):
        for field in ("power_mw", "runtime_s", "peak_rss_gb"):
            assert field in qor_trends.NUMERIC_METRICS[dom], (dom, field)
    for field in ("hold_wns_ns", "tns_ns", "util_pct", "wirelength_um"):
        assert field in qor_trends.NUMERIC_METRICS["pd"], field
    # Lower is better for cost metrics; slack metrics stay higher-is-better.
    assert not {"power_mw", "runtime_s", "peak_rss_gb", "wirelength_um"} & qor_trends.HIGHER_IS_BETTER
    assert {"hold_wns_ns", "tns_ns"} <= qor_trends.HIGHER_IS_BETTER


def test_ppa_domains_track_ppa_score_and_edap_polarity(qor_trends):
    assert "ppa_score" in qor_trends.HIGHER_IS_BETTER
    assert "edap_pj_ns_mm2" not in qor_trends.HIGHER_IS_BETTER
    for dom in ("architecture", "synthesis", "pd", "sta", "hls"):
        assert "ppa_score" in qor_trends.NUMERIC_METRICS[dom], dom
        assert "edap_pj_ns_mm2" in qor_trends.NUMERIC_METRICS[dom], dom


def test_annotate_alert_marks_valid_tradeoff_when_ppa_score_improved(qor_trends):
    res = qor_trends.annotate_alert(
        "area_um2",
        [12866, 16070],
        ppa_values=[0.30, 0.42],
        latest_signoff=True,
    )
    assert res == "TRADEOFF (area_um2 regressed, ppa_score improved: 0.3 -> 0.42)"

    # Without verified signoff, keep REGRESSION.
    no_signoff = qor_trends.annotate_alert(
        "area_um2",
        [12866, 16070],
        ppa_values=[0.30, 0.42],
        latest_signoff=False,
    )
    assert no_signoff is not None and no_signoff.startswith("REGRESSION")

    # When ppa_score regressed (or did not improve), keep REGRESSION.
    worse_ppa = qor_trends.annotate_alert(
        "area_um2",
        [12866, 16070],
        ppa_values=[0.42, 0.30],
        latest_signoff=True,
    )
    assert worse_ppa is not None and worse_ppa.startswith("REGRESSION")

    # ppa_score regressing itself is never annotated as a trade-off.
    ppa_self = qor_trends.annotate_alert(
        "ppa_score",
        [0.42, 0.30],
        ppa_values=[0.30, 0.42],
        latest_signoff=True,
    )
    assert ppa_self is not None and ppa_self.startswith("REGRESSION")

    # No regression -> None.
    assert qor_trends.annotate_alert(
        "area_um2",
        [16070, 12866],
        ppa_values=[0.30, 0.42],
        latest_signoff=True,
    ) is None


def test_annotate_alert_ignores_nan_ppa_values(qor_trends):
    for bad_ppa in (
        [0.30, float("nan")],
        [float("nan"), 0.42],
        [0.30, float("inf")],
        [float("-inf"), 0.42],
        [False, True],
        [0.30, True],
        ["N/A", 0.42],
        [0.30, None],
        [0.42],
        None,
    ):
        res = qor_trends.annotate_alert(
            "area_um2",
            [12866, 16070],
            ppa_values=bad_ppa,
            latest_signoff=True,
        )
        assert res is not None and res.startswith("REGRESSION"), bad_ppa

    # Truthy non-boolean latest_signoff must not be treated as verified sign-off.
    for bad_signoff in (None, 1, "true"):
        res = qor_trends.annotate_alert(
            "area_um2",
            [12866, 16070],
            ppa_values=[0.30, 0.42],
            latest_signoff=bad_signoff,
        )
        assert res is not None and res.startswith("REGRESSION"), bad_signoff

    # detect_regression ignores non-finite and bool endpoints cleanly.
    for bad_vals in (
        [10.0, float("nan")],
        [float("inf"), 10.0],
        [False, True],
        ["bad", 10.0],
    ):
        assert qor_trends.detect_regression("area_um2", bad_vals) is None


def test_extract_series_ignores_bool_and_non_finite_values(qor_trends):
    records = [
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "key_metrics": {
                "area_um2": 10000,
                "ppa_score": 0.30,
                "edap_pj_ns_mm2": 50.0,
            },
        },
        {
            "timestamp": 12345,
            "key_metrics": "malformed",
        },
        {
            "timestamp": "2026-01-02T00:00:00Z",
            "key_metrics": {
                "area_um2": True,
                "ppa_score": float("nan"),
                "edap_pj_ns_mm2": float("inf"),
            },
        },
        {
            "timestamp": "2026-01-03T00:00:00Z",
            "key_metrics": {
                "area_um2": 12000,
                "ppa_score": 0.42,
                "edap_pj_ns_mm2": 40.0,
            },
        },
    ]
    series = qor_trends.extract_series(records, "synthesis", None, None)
    assert [v for _, v in series["area_um2"][qor_trends._ALL_KEY]] == [10000.0, 12000.0]
    assert [v for _, v in series["ppa_score"][qor_trends._ALL_KEY]] == [0.30, 0.42]
    assert [v for _, v in series["edap_pj_ns_mm2"][qor_trends._ALL_KEY]] == [50.0, 40.0]


def test_print_table_and_cli_annotate_tradeoff(qor_trends, tmp_path, capsys):
    # 1. Backward-compatible 4-arg call to print_table still works.
    domain_series = {
        "synthesis": {
            "area_um2": {
                qor_trends._ALL_KEY: [
                    ("2026-01-01T00:00:00Z", 12866.0),
                    ("2026-01-02T00:00:00Z", 16070.0),
                ]
            },
            "ppa_score": {
                qor_trends._ALL_KEY: [
                    ("2026-01-01T00:00:00Z", 0.30),
                    ("2026-01-02T00:00:00Z", 0.42),
                ]
            },
        }
    }
    rows = qor_trends.print_table("demo_cpu", domain_series, 2, None)
    assert rows == 2
    out = capsys.readouterr().out
    assert "REGRESSION" in out
    assert "TRADEOFF" not in out

    # 2. Passing latest_signoff_by_domain with True turns area regression into TRADEOFF.
    rows = qor_trends.print_table(
        "demo_cpu",
        domain_series,
        2,
        None,
        latest_signoff_by_domain={"synthesis": {qor_trends._ALL_KEY: True}},
    )
    assert rows == 2
    out = capsys.readouterr().out
    assert "TRADEOFF (area_um2 regressed, ppa_score improved: 0.3 -> 0.42)" in out

    # 2b. Misaligned ppa_score timestamps do not downgrade REGRESSION to TRADEOFF.
    misaligned_series = {
        "synthesis": {
            "area_um2": {
                qor_trends._ALL_KEY: [
                    ("2026-01-01T00:00:00Z", 12866.0),
                    ("2026-01-02T00:00:00Z", 16070.0),
                ]
            },
            "ppa_score": {
                qor_trends._ALL_KEY: [
                    ("2026-01-01T00:00:00Z", 0.30),
                    ("2026-01-03T00:00:00Z", 0.42),
                ]
            },
        }
    }
    rows = qor_trends.print_table(
        "demo_cpu",
        misaligned_series,
        2,
        None,
        latest_signoff_by_domain={"synthesis": {qor_trends._ALL_KEY: True}},
    )
    assert rows == 2
    out = capsys.readouterr().out
    assert "REGRESSION" in out
    assert "TRADEOFF" not in out

    # 3. End-to-end CLI with grouped PDKs: sky130 signs off (TRADEOFF), gf180mcu does not (REGRESSION).
    mem = tmp_path / "memory"
    (mem / "synthesis").mkdir(parents=True)
    recs = [
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "sky130",
            "tool_used": "yosys",
            "signoff_achieved": True,
            "key_metrics": {"area_um2": 12866, "ppa_score": 0.30, "edap_pj_ns_mm2": 50.0},
        },
        {
            "timestamp": "2026-01-02T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "sky130",
            "tool_used": "yosys",
            "signoff_achieved": True,
            "key_metrics": {"area_um2": 16070, "ppa_score": 0.42, "edap_pj_ns_mm2": 38.0},
        },
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "gf180mcu",
            "tool_used": "yosys",
            "signoff_achieved": True,
            "key_metrics": {"area_um2": 20000, "ppa_score": 0.25, "edap_pj_ns_mm2": 80.0},
        },
        {
            "timestamp": "2026-01-02T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "gf180mcu",
            "tool_used": "yosys",
            "signoff_achieved": False,
            "key_metrics": {"area_um2": 25000, "ppa_score": 0.40, "edap_pj_ns_mm2": 70.0},
        },
    ]
    (mem / "synthesis" / "experiences.jsonl").write_text(
        "\n".join(json.dumps(r) for r in recs) + "\n"
    )
    res = _run("--design", "demo_cpu", "--group-by", "pdk", "--memory-root", str(mem))
    assert res.returncode == 0, res.stderr
    assert "TRADEOFF (area_um2 regressed, ppa_score improved: 0.3 -> 0.42)" in res.stdout
    assert "REGRESSION: 2e+04 -> 2.5e+04 (higher is worse)" in res.stdout


def test_partial_later_signed_off_run_does_not_mask_earlier_failed_signoff(qor_trends, tmp_path):
    """A newer partial run omitting area_um2/ppa_score with signoff_achieved=True must not
    downgrade an earlier un-signed-off run's area_um2 REGRESSION to TRADEOFF."""
    mem = tmp_path / "memory"
    (mem / "synthesis").mkdir(parents=True)
    recs = [
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "sky130",
            "tool_used": "yosys",
            "signoff_achieved": True,
            "key_metrics": {"area_um2": 12866, "ppa_score": 0.30, "wns_ns": 0.1},
        },
        {
            "timestamp": "2026-01-02T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "sky130",
            "tool_used": "yosys",
            "signoff_achieved": False,
            "key_metrics": {"area_um2": 16070, "ppa_score": 0.42, "wns_ns": 0.2},
        },
        {
            "timestamp": "2026-01-03T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "sky130",
            "tool_used": "yosys",
            "signoff_achieved": True,
            # Partial run: omits area_um2 and ppa_score
            "key_metrics": {"wns_ns": 0.3},
        },
    ]
    (mem / "synthesis" / "experiences.jsonl").write_text(
        "\n".join(json.dumps(r) for r in recs) + "\n"
    )
    res = _run("--design", "demo_cpu", "--domain", "synthesis", "--memory-root", str(mem))
    assert res.returncode == 0, res.stderr
    assert "REGRESSION: 1.29e+04 -> 1.61e+04 (higher is worse)" in res.stdout
    assert "TRADEOFF" not in res.stdout

    # Empty timestamps must not align in _aligned_ppa_values.
    assert qor_trends._aligned_ppa_values([("", 10.0), ("", 20.0)], [("", 0.3), ("", 0.5)]) is None


def test_cli_metric_filter_still_annotates_tradeoff_without_extra_ppa_row(tmp_path):
    """--metric area_um2 should still emit TRADEOFF using auxiliary ppa_score without
    printing an unrequested ppa_score row."""
    mem = tmp_path / "memory"
    (mem / "synthesis").mkdir(parents=True)
    recs = [
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "sky130",
            "tool_used": "yosys",
            "signoff_achieved": True,
            "key_metrics": {"area_um2": 12866, "ppa_score": 0.30},
        },
        {
            "timestamp": "2026-01-02T00:00:00Z",
            "domain": "synthesis",
            "design_name": "demo_cpu",
            "pdk": "sky130",
            "tool_used": "yosys",
            "signoff_achieved": True,
            "key_metrics": {"area_um2": 16070, "ppa_score": 0.42},
        },
    ]
    (mem / "synthesis" / "experiences.jsonl").write_text(
        "\n".join(json.dumps(r) for r in recs) + "\n"
    )
    res = _run(
        "--design", "demo_cpu",
        "--domain", "synthesis",
        "--metric", "area_um2",
        "--memory-root", str(mem),
    )
    assert res.returncode == 0, res.stderr
    assert "TRADEOFF (area_um2 regressed, ppa_score improved: 0.3 -> 0.42)" in res.stdout
    # Ensure no unrequested ppa_score table row was printed (only area_um2 row exists).
    data_rows = [
        line for line in res.stdout.splitlines()
        if line.startswith("  ") and not line.startswith("  Metric") and not line.startswith("  ---")
    ]
    assert len(data_rows) == 1
    assert data_rows[0].lstrip().startswith("area_um2")


def test_power_intent_domain_registered(qor_trends):
    assert "power-intent" in qor_trends.VALID_DOMAINS
    assert "power-intent" in qor_trends.NUMERIC_METRICS
    for metric in ("power_domains", "static_lp_errors", "missing_iso_count", "missing_ls_count", "pa_sim_pass_rate_pct"):
        assert metric in qor_trends.NUMERIC_METRICS["power-intent"]
    assert "pa_sim_pass_rate_pct" in qor_trends.HIGHER_IS_BETTER


def test_silicon_val_domain_registered(qor_trends):
    assert "silicon-val" in qor_trends.VALID_DOMAINS
    assert "silicon-val" in qor_trends.NUMERIC_METRICS
    for metric in ("ate_pattern_pass_pct", "vmin_v", "fmax_mhz", "silicon_power_mw", "open_errata_count"):
        assert metric in qor_trends.NUMERIC_METRICS["silicon-val"]
    assert "ate_pattern_pass_pct" in qor_trends.HIGHER_IS_BETTER
    assert "fmax_mhz" in qor_trends.HIGHER_IS_BETTER


def test_ams_domain_registered(qor_trends):
    assert "ams" in qor_trends.VALID_DOMAINS
    assert "ams" in qor_trends.NUMERIC_METRICS
    for metric in ("analog_blocks_qualified", "view_qa_errors", "model_correlation_err_pct", "cosim_pass_rate_pct", "open_ams_issues"):
        assert metric in qor_trends.NUMERIC_METRICS["ams"]
    assert "analog_blocks_qualified" in qor_trends.HIGHER_IS_BETTER
    assert "cosim_pass_rate_pct" in qor_trends.HIGHER_IS_BETTER

