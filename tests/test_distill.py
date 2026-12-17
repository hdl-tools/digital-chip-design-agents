"""Unit tests for the memory-keeper distill.py helper."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

DISTILL = Path(__file__).resolve().parents[1] / \
    "plugins/infrastructure/skills/memory-keeper/distill.py"


def test_every_valid_domain_has_metric_fields(distill):
    # The 14 design domains, infrastructure and meta must each be registered.
    assert len(distill.VALID_DOMAINS) == 16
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
