"""Unit tests for the memory-keeper distill.py helper."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

DISTILL = Path(__file__).resolve().parents[1] / \
    "plugins/infrastructure/skills/memory-keeper/distill.py"


def test_every_valid_domain_has_metric_fields(distill):
    # The 17 design domains, infrastructure and meta must each be registered.
    assert len(distill.VALID_DOMAINS) == 19
    for dom in distill.VALID_DOMAINS:
        assert dom in distill.METRIC_FIELDS, f"{dom} missing from METRIC_FIELDS"
    assert "infrastructure" in distill.VALID_DOMAINS
    assert "synthesis" in distill.VALID_DOMAINS


def test_load_records_skips_malformed_and_non_objects(distill, tmp_path):
    p = tmp_path / "experiences.jsonl"
    p.write_text(
        '{"a": 1}\n'
        "\n"                       # blank line ignored
        "not json\n"               # malformed -> skipped
        "[1, 2, 3]\n"              # valid JSON but not an object -> skipped
        '{"b": 2}\n')
    records = distill.load_records(p)
    assert records == [{"a": 1}, {"b": 2}]


def test_load_records_missing_file_returns_empty(distill, tmp_path):
    assert distill.load_records(tmp_path / "nope.jsonl") == []


def test_compute_metric_ranges(distill):
    records = [
        {"key_metrics": {"wns_ns": -0.4, "cells": 1000}},
        {"key_metrics": {"wns_ns": -0.2, "cells": 1100}},
        {"key_metrics": {"wns_ns": 0.1}},
    ]
    ranges = distill.compute_metric_ranges(records, "synthesis")
    assert ranges["wns_ns"]["min"] == -0.4
    assert ranges["wns_ns"]["max"] == 0.1
    assert ranges["wns_ns"]["latest"] == 0.1
    assert ranges["wns_ns"]["count"] == 3
    assert ranges["cells"]["count"] == 2


def test_extract_issue_fix_pairs(distill):
    records = [
        {"issues_encountered": ["wns -0.4ns"], "fixes_applied": ["upsize drivers"]},
        {"issues_encountered": ["wns -0.4ns"], "fixes_applied": ["upsize drivers"]},
        {"issues_encountered": ["high area"], "fixes_applied": ["remap"]},
    ]
    pairs = distill.extract_issue_fix_pairs(records)
    top = pairs[0]
    assert top["issue"] == "wns -0.4ns" and top["fix"] == "upsize drivers"
    assert top["count"] == 2


def test_extract_tool_flag_candidates(distill):
    records = [
        {"fixes_applied": ["re-ran synth with -flatten"], "notes": "used `abc -dff` pass"},
    ]
    cands = distill.extract_tool_flag_candidates(records)
    assert "-flatten" in cands
    assert "abc -dff" in cands


def _run(domain, memory_root, min_records=5):
    return subprocess.run(
        [sys.executable, str(DISTILL), domain,
         "--memory-root", str(memory_root), "--min-records", str(min_records)],
        capture_output=True, text=True)


def test_main_skips_below_threshold(tmp_path):
    mem = tmp_path / "memory" / "synthesis"
    mem.mkdir(parents=True)
    (mem / "experiences.jsonl").write_text('{"timestamp": "t", "key_metrics": {}}\n')
    res = _run("synthesis", tmp_path / "memory", min_records=5)
    assert res.returncode == 2
    payload = json.loads(res.stdout)
    assert payload["skipped"] is True
    assert payload["record_count"] == 1


def test_main_emits_summary_when_enough_records(tmp_path):
    mem = tmp_path / "memory" / "synthesis"
    mem.mkdir(parents=True)
    lines = []
    for i in range(5):
        lines.append(json.dumps({
            "timestamp": f"2026-03-0{i+1}T00:00:00Z",
            "key_metrics": {"wns_ns": -0.5 + i * 0.1},
            "issues_encountered": ["x"], "fixes_applied": ["y"],
            "notes": f"run {i}", "signoff_achieved": i % 2 == 0,
        }))
    (mem / "experiences.jsonl").write_text("\n".join(lines) + "\n")
    res = _run("synthesis", tmp_path / "memory", min_records=5)
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["skipped"] is False
    assert payload["record_count"] == 5
    assert "wns_ns" in payload["metric_ranges"]
    assert payload["signoff_rate"] == round(3 / 5, 3)


def test_main_rejects_unknown_domain(tmp_path):
    res = _run("not-a-domain", tmp_path / "memory")
    # #162: a usage error must not share exit code 2 ("skipped, too few records").
    assert res.returncode == 3
    assert "invalid choice" in res.stderr


def test_meta_can_be_distilled_and_marked(tmp_path):
    """#162: the pipeline orchestrator writes meta/experiences.jsonl and the resolver
    reminds about it, so --mark-distilled must accept meta or the reminder never clears."""
    mem = tmp_path / "memory" / "meta"
    mem.mkdir(parents=True)
    rec = {"timestamp": "2026-03-01T00:00:00Z", "key_metrics": {"arch_refinement_count": 1}}
    (mem / "experiences.jsonl").write_text(json.dumps(rec) + "\n")
    res = _run("meta", tmp_path / "memory", min_records=1)
    assert res.returncode == 0, res.stderr
    assert "arch_refinement_count" in json.loads(res.stdout)["metric_ranges"]
    marked = subprocess.run(
        [sys.executable, str(DISTILL), "meta", "--memory-root", str(tmp_path / "memory"),
         "--mark-distilled"], capture_output=True, text=True)
    assert marked.returncode == 0, marked.stderr
    assert json.loads(marked.stdout)["marked_records"] == 1


def test_main_tolerates_unexpected_record_shapes(tmp_path):
    """#162: agent-written records drift from the documented shapes; distillation keeps
    what reads as text instead of crashing with exit 1."""
    mem = tmp_path / "memory" / "synthesis"
    mem.mkdir(parents=True)
    records = [
        {"issues_encountered": [{"code": 7}, None, 3], "fixes_applied": "use -flatten",
         "notes": ["first", "uses `--retime`"], "key_metrics": "n/a"},
        {"issues_encountered": "single issue", "fixes_applied": [None],
         "notes": 42, "key_metrics": {"wns_ns": True, "cells": 10}},
    ]
    (mem / "experiences.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n")
    res = _run("synthesis", tmp_path / "memory", min_records=1)
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert {"issue": "single issue", "fix": None, "count": 1} in payload["issue_fix_pairs"]
    assert "--retime" in payload["tool_flag_candidates"]
    assert payload["free_notes"] == ["first", "uses `--retime`", "42"]
    assert "wns_ns" not in payload["metric_ranges"]       # a bool is not a measurement
    assert payload["metric_ranges"]["cells"]["count"] == 1


def test_ppa_domains_register_ppa_score_and_edap(distill):
    for dom in ("architecture", "synthesis", "pd", "sta", "hls"):
        fields = distill.METRIC_FIELDS[dom]
        assert "ppa_score" in fields, f"{dom} missing ppa_score"
        assert "edap_pj_ns_mm2" in fields, f"{dom} missing edap_pj_ns_mm2"


def test_outcome_stats_and_calibration_summary_compute_medians(distill, tmp_path):
    records = [
        {
            "timestamp": "2026-04-01T00:00:00Z",
            "signoff_achieved": True,
            "key_metrics": {
                "ppa_score": 0.72,
                "edap_pj_ns_mm2": 12.5,
                "qor_delta": 0.1,
                "fidelity": "cts_proxy",
                "proxy_error_pct": {"area": -8.0, "power": -35.0},
            },
        },
        {
            "timestamp": "2026-04-02T00:00:00Z",
            "signoff_achieved": True,
            "key_metrics": {
                "ppa_score": 0.85,
                "edap_pj_ns_mm2": 10.1,
                "qor_delta": 0.3,
                "fidelity": "signoff",
                "proxy_error_pct": {"area": -6.0, "power": -39.0},
            },
        },
        {
            "timestamp": "2026-04-03T00:00:00Z",
            "signoff_achieved": False,
            "key_metrics": {
                "qor_delta": -0.05,
                "fidelity": "floorplan_proxy",
            },
        },
    ]

    outcome_stats = distill.compute_outcome_stats(records)
    assert outcome_stats["signoff_rate"] == pytest.approx(2 / 3)
    assert outcome_stats["median_qor_delta"] == 0.1
    assert outcome_stats["qor_delta_count"] == 3

    calibration_summary = distill.compute_calibration_summary(records)
    assert calibration_summary["area"]["median"] == -7.0
    assert calibration_summary["area"]["count"] == 2
    assert calibration_summary["power"]["median"] == -37.0
    assert calibration_summary["power"]["count"] == 2

    # Verify CLI JSON output wires both outcome_stats and calibration_summary
    mem = tmp_path / "memory" / "synthesis"
    mem.mkdir(parents=True)
    (mem / "experiences.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n")
    res = _run("synthesis", tmp_path / "memory", min_records=1)
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["outcome_stats"]["signoff_rate"] == pytest.approx(2 / 3)
    assert payload["outcome_stats"]["median_qor_delta"] == 0.1
    assert payload["outcome_stats"]["qor_delta_count"] == 3
    assert payload["calibration_summary"]["area"]["median"] == -7.0
    assert payload["calibration_summary"]["power"]["median"] == -37.0
    assert "ppa_score" in payload["metric_ranges"]
    assert "edap_pj_ns_mm2" in payload["metric_ranges"]


def test_malformed_qor_delta_and_proxy_error_ignored(distill):
    records = [
        {"key_metrics": {"qor_delta": True, "proxy_error_pct": {"area": None, "power": "bad"}}},
        {"key_metrics": {"qor_delta": "N/A", "proxy_error_pct": {"area": True, "power": float("nan")}}},
        {"key_metrics": {"qor_delta": float("nan"), "proxy_error_pct": {"area": float("inf"), "power": float("-inf")}}},
        {"key_metrics": {"qor_delta": float("inf"), "proxy_error_pct": "not-a-dict"}},
        {"key_metrics": "not-a-dict"},
    ]

    outcome_stats = distill.compute_outcome_stats(records)
    assert outcome_stats["qor_delta_count"] == 0
    assert outcome_stats["median_qor_delta"] is None
    assert outcome_stats["signoff_rate"] == 0.0

    calibration_summary = distill.compute_calibration_summary(records)
    assert calibration_summary == {}

    empty_outcome = distill.compute_outcome_stats([])
    assert empty_outcome == {
        "signoff_rate": None,
        "median_qor_delta": None,
        "qor_delta_count": 0,
    }
    assert distill.compute_calibration_summary([]) == {}


def test_power_intent_domain_registered(distill):
    assert "power-intent" in distill.VALID_DOMAINS
    assert "power-intent" in distill.METRIC_FIELDS
    for metric in ("power_domains", "static_lp_errors", "missing_iso_count", "missing_ls_count", "pa_sim_pass_rate_pct"):
        assert metric in distill.METRIC_FIELDS["power-intent"]


def test_silicon_val_domain_registered(distill):
    assert "silicon-val" in distill.VALID_DOMAINS
    assert "silicon-val" in distill.METRIC_FIELDS
    for metric in ("ate_pattern_pass_pct", "vmin_v", "fmax_mhz", "silicon_power_mw", "open_errata_count"):
        assert metric in distill.METRIC_FIELDS["silicon-val"]


def test_ams_domain_registered(distill):
    assert "ams" in distill.VALID_DOMAINS
    assert "ams" in distill.METRIC_FIELDS
    for metric in ("analog_blocks_qualified", "view_qa_errors", "model_correlation_err_pct", "cosim_pass_rate_pct", "open_ams_issues"):
        assert metric in distill.METRIC_FIELDS["ams"]

