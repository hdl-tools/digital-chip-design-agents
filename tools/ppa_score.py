#!/usr/bin/env python3
"""Deterministic, feasibility-first PPA scorer, Pareto analyzer, and retry comparator.

Zero external runtime dependencies (Python 3.11+ stdlib only).

Consumes canonical nested ``design_state.constraints`` (``clock.clk_mhz``,
``timing.*``, ``area.area_um2``, ``power.power_mw``, ``hls.*``, ``objective.*``)
and evaluates candidates across ``ppa``, ``architecture``, and ``hls`` domains,
ORFS stage JSON work directories, or ``--compare-prev`` / ``--curr`` retry pairs.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FIDELITY_ORDER: dict[str, int] = {
    "analytical_est": 0,
    "mcpat_est": 1,
    "floorplan_proxy": 2,
    "cts_proxy": 3,
    "signoff": 4,
}

PROFILES: dict[str, dict[str, float]] = {
    "balanced": {"perf": 0.34, "power": 0.33, "area": 0.33},
    "low_power": {"perf": 0.20, "power": 0.60, "area": 0.20},
    "high_perf": {"perf": 0.60, "power": 0.20, "area": 0.20},
    "low_area": {"perf": 0.20, "power": 0.20, "area": 0.60},
}

VALID_DOMAINS: tuple[str, ...] = ("ppa", "architecture", "hls")
VALID_MODES: tuple[str, ...] = ("satisfice", "pareto", "weighted")
WEIGHT_KEYS: tuple[str, ...] = ("perf", "power", "area")

_ORFS_STAGE_SPEC: dict[str, tuple[str, str]] = {
    "floorplan_proxy": ("2_1_floorplan.json", "floorplan__"),
    "cts_proxy": ("4_1_cts.json", "cts__"),
    "signoff": ("6_report.json", "finish__"),
}


def _is_finite_num(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _subdict(mapping: dict[str, Any], key: str) -> dict[str, Any]:
    val = mapping.get(key)
    return val if isinstance(val, dict) else {}


def _metric(run: dict[str, Any], key: str) -> Any:
    """Read a metric field from run['metrics'], then run['summary'], then top-level run."""
    metrics = run.get("metrics")
    if isinstance(metrics, dict) and key in metrics:
        return metrics[key]
    summary = run.get("summary")
    if isinstance(summary, dict) and key in summary:
        return summary[key]
    return run.get(key)


def _area_um2(run: dict[str, Any]) -> Any:
    """Read area_um2, falling back to stdcell_area_um2 (e.g. raw wrap-openroad.sh JSON)."""
    val = _metric(run, "area_um2")
    return val if val is not None else _metric(run, "stdcell_area_um2")


def _flag(run: dict[str, Any], key: str, default: Any = None) -> Any:
    """Read a candidate-level status/flag from top-level run, then metrics, then summary."""
    if key in run:
        return run[key]
    metrics = run.get("metrics")
    if isinstance(metrics, dict) and key in metrics:
        return metrics[key]
    summary = run.get("summary")
    if isinstance(summary, dict) and key in summary:
        return summary[key]
    return default


def _get_clk_mhz(constraints: dict[str, Any]) -> float | None:
    val = _subdict(constraints, "clock").get("clk_mhz")
    return float(val) if _is_finite_num(val) and val > 0 else None


def _get_timing_target(constraints: dict[str, Any], key: str, default: float = 0.0) -> float:
    val = _subdict(constraints, "timing").get(key)
    return float(val) if _is_finite_num(val) else default


def _get_area_max(constraints: dict[str, Any]) -> float | None:
    val = _subdict(constraints, "area").get("area_um2")
    return float(val) if _is_finite_num(val) and val > 0 else None


def _get_power_max(constraints: dict[str, Any]) -> float | None:
    val = _subdict(constraints, "power").get("power_mw")
    return float(val) if _is_finite_num(val) and val > 0 else None


def _get_hls_target(constraints: dict[str, Any], key: str) -> float | None:
    val = _subdict(constraints, "hls").get(key)
    return float(val) if _is_finite_num(val) and val > 0 else None


def _derive_fmax_from_wns(wns_ns: Any, clk_mhz: float | None) -> tuple[float | None, bool]:
    """Derive fmax_mhz from wns_ns and clk_mhz.

    Returns ``(fmax_mhz, is_degenerate)``. If ``wns_ns`` is non-finite or
    ``1000 / clk_mhz - wns_ns <= 0``, returns ``(None, True)`` without crashing.
    """
    if not _is_finite_num(wns_ns):
        return None, True
    if clk_mhz is None or clk_mhz <= 0:
        return None, False
    clk_period_ns = 1000.0 / clk_mhz
    eff_period_ns = clk_period_ns - float(wns_ns)
    if eff_period_ns <= 0.0:
        return None, True
    return round(1000.0 / eff_period_ns, 4), False


def _default_fidelity_for_domain(domain: str) -> str:
    return "analytical_est" if domain == "architecture" else "signoff"


def _validate_fidelity(level: str) -> str:
    if level not in FIDELITY_ORDER:
        raise ValueError(
            f"Invalid fidelity {level!r}; expected one of {tuple(FIDELITY_ORDER.keys())}"
        )
    return level


def _validate_domain(domain: str) -> str:
    if domain not in VALID_DOMAINS:
        raise ValueError(f"Invalid domain {domain!r}; expected one of {VALID_DOMAINS}")
    return domain


def resolve_weights(
    objective: dict[str, Any] | None,
    profile_override: str | None = None,
) -> dict[str, float]:
    """Resolve and normalize positive PPA weights to sum to 1.0.

    Raises ``ValueError`` on unknown profile, missing custom weights,
    negative/non-finite weights, or all-zero weights.
    """
    obj = objective if isinstance(objective, dict) else {}

    if profile_override is not None:
        profile = profile_override
    elif "profile" in obj and obj["profile"] is not None:
        profile = obj["profile"]
    elif "weights" in obj and obj["weights"] is not None:
        profile = "custom"
    else:
        profile = "balanced"

    if profile == "custom":
        raw = obj.get("weights")
        if not isinstance(raw, dict):
            raise ValueError("profile='custom' requires objective.weights dict")
    elif profile in PROFILES:
        raw = PROFILES[profile]
    else:
        raise ValueError(
            f"Unknown profile {profile!r}; expected one of {(*PROFILES.keys(), 'custom')}"
        )

    vals: dict[str, float] = {}
    for key in WEIGHT_KEYS:
        if key not in raw:
            raise ValueError(f"Missing required weight key {key!r}")
        v = raw[key]
        if not _is_finite_num(v):
            raise ValueError(f"Weight {key!r} must be a finite number, got {v!r}")
        if float(v) < 0.0:
            raise ValueError(f"Weight {key!r} must be non-negative, got {v!r}")
        vals[key] = float(v)

    total = sum(vals.values())
    if total <= 0.0:
        raise ValueError("Objective weights must have a strictly positive sum")

    return {k: vals[k] / total for k in WEIGHT_KEYS}


def _find_orfs_base_dir(work_dir: Path, platform: str | None = None) -> Path:
    work_dir = Path(work_dir)
    logs_root = work_dir / "logs"
    if logs_root.is_dir():
        if platform:
            matches = sorted(p for p in (logs_root / platform).glob("*/base") if p.is_dir())
        else:
            matches = sorted(p for p in logs_root.glob("*/*/base") if p.is_dir())
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(
                f"Ambiguous ORFS logs directories under {logs_root}: "
                f"{[str(m) for m in matches]}; pass --platform to disambiguate"
            )
    # Fallback: allow passing the <platform>/<design>/base directory directly.
    if any((work_dir / fname).is_file() for fname, _ in _ORFS_STAGE_SPEC.values()):
        return work_dir
    raise FileNotFoundError(
        f"Could not locate ORFS stage logs directory under {work_dir}"
        + (f" for platform {platform!r}" if platform else "")
    )


def _watts_to_mw(val: Any) -> float | None:
    if not _is_finite_num(val):
        return None
    return round(float(val) * 1000.0, 6)


def load_orfs_candidate(
    name: str,
    work_dir: Path,
    *,
    fidelity: str = "signoff",
    clk_mhz: float,
    platform: str | None = None,
    area_metric: str = "stdcell",
) -> dict[str, Any]:
    """Load an ORFS work directory into a candidate dict at the requested fidelity.

    - Always derives ``fmax_mhz`` from ``wns_ns`` and ``clk_mhz`` (ignores ``*__timing__fmax``).
    - Uses stdcell area (``*__design__instance__area__stdcell``) by default, or die area when
      ``area_metric == 'die'``, while keeping ``stdcell_area_um2``, ``die_area_um2``, and
      ``core_area_um2`` as diagnostic metadata.
    - Reads ``drc_violations`` and ``wirelength_um`` from ``5_2_route.json`` at ``signoff``
      fidelity; leaves ``drc_violations`` as ``None`` at ``floorplan_proxy`` / ``cts_proxy``.
    """
    if fidelity not in _ORFS_STAGE_SPEC:
        raise ValueError(
            f"ORFS loader supports fidelity in {tuple(_ORFS_STAGE_SPEC.keys())}, got {fidelity!r}"
        )
    if area_metric not in ("stdcell", "die"):
        raise ValueError(f"Invalid area_metric {area_metric!r}; expected 'stdcell' or 'die'")
    if not _is_finite_num(clk_mhz) or float(clk_mhz) <= 0:
        raise ValueError(f"clk_mhz must be a positive finite number, got {clk_mhz!r}")

    base_dir = _find_orfs_base_dir(Path(work_dir), platform=platform)
    stage_file, prefix = _ORFS_STAGE_SPEC[fidelity]
    stage_path = base_dir / stage_file
    if not stage_path.is_file():
        raise FileNotFoundError(f"Missing ORFS stage JSON: {stage_path}")
    stage_data = json.loads(stage_path.read_text(encoding="utf-8"))

    wns_ns = stage_data.get(f"{prefix}timing__setup__ws")
    tns_ns = stage_data.get(f"{prefix}timing__setup__tns")
    hold_wns_ns = stage_data.get(f"{prefix}timing__hold__ws")

    stdcell_area = stage_data.get(f"{prefix}design__instance__area__stdcell")
    if stdcell_area is None:
        stdcell_area = stage_data.get(f"{prefix}design__instance__area")
    die_area = stage_data.get(f"{prefix}design__die__area")
    core_area = stage_data.get(f"{prefix}design__core__area")
    area_um2 = die_area if area_metric == "die" else stdcell_area

    power_mw = _watts_to_mw(stage_data.get(f"{prefix}power__total"))
    power_breakdown_mw = {
        "internal": _watts_to_mw(stage_data.get(f"{prefix}power__internal__total")),
        "switching": _watts_to_mw(stage_data.get(f"{prefix}power__switching__total")),
        "leakage": (
            round(float(stage_data[f"{prefix}power__leakage__total"]) * 1000.0, 9)
            if _is_finite_num(stage_data.get(f"{prefix}power__leakage__total"))
            else None
        ),
    }

    drc_violations: int | None = None
    wirelength_um: float | None = None
    route_errors = 0
    if fidelity == "signoff":
        route_path = base_dir / "5_2_route.json"
        if route_path.is_file():
            route_data = json.loads(route_path.read_text(encoding="utf-8"))
            drc_raw = route_data.get("detailedroute__route__drc_errors")
            if _is_finite_num(drc_raw):
                drc_violations = int(drc_raw)
            wl_raw = route_data.get("detailedroute__route__wirelength")
            if _is_finite_num(wl_raw):
                wirelength_um = float(wl_raw)
            err_raw = route_data.get("detailedroute__flow__errors__count", 0)
            if _is_finite_num(err_raw):
                route_errors = int(err_raw)

    fmax_mhz: float | None = None
    if wns_ns is not None:
        fmax_mhz, _ = _derive_fmax_from_wns(wns_ns, float(clk_mhz))

    stage_errors_raw = stage_data.get(f"{prefix}flow__errors__count", 0)
    stage_errors = int(stage_errors_raw) if _is_finite_num(stage_errors_raw) else 0

    has_core = wns_ns is not None and area_um2 is not None and power_mw is not None
    if fidelity == "signoff":
        verified = has_core and drc_violations is not None and stage_errors == 0 and route_errors == 0
    else:
        verified = has_core and stage_errors == 0

    return {
        "name": name,
        "fidelity": fidelity,
        "verified": verified,
        "area_metric": area_metric,
        "source_dir": str(base_dir),
        "metrics": {
            "wns_ns": float(wns_ns) if _is_finite_num(wns_ns) else wns_ns,
            "tns_ns": float(tns_ns) if _is_finite_num(tns_ns) else tns_ns,
            "hold_wns_ns": float(hold_wns_ns) if _is_finite_num(hold_wns_ns) else hold_wns_ns,
            "fmax_mhz": fmax_mhz,
            "area_um2": float(area_um2) if _is_finite_num(area_um2) else area_um2,
            "stdcell_area_um2": float(stdcell_area) if _is_finite_num(stdcell_area) else stdcell_area,
            "die_area_um2": float(die_area) if _is_finite_num(die_area) else die_area,
            "core_area_um2": float(core_area) if _is_finite_num(core_area) else core_area,
            "power_mw": power_mw,
            "power_breakdown_mw": power_breakdown_mw,
            "drc_violations": drc_violations,
            "wirelength_um": wirelength_um,
        },
    }


def _effective_fidelity(run: dict[str, Any], domain: str, fallback: str | None = None) -> str:
    raw = run.get("fidelity")
    if raw is not None:
        return _validate_fidelity(str(raw))
    if fallback is not None:
        return _validate_fidelity(fallback)
    return _default_fidelity_for_domain(domain)


def _check_ppa_feasibility(
    run: dict[str, Any],
    constraints: dict[str, Any],
    eff_fidelity: str,
    comparison_run: bool,
) -> list[str]:
    violations: list[str] = []

    if _flag(run, "verified", False) is not True:
        violations.append("unverified_tool_output")
    if _flag(run, "functional_pass") is False:
        violations.append("functional_verification_failed")

    for gate_key in ("lec_non_equivalent", "lec_aborted", "lvs_errors"):
        gval = _metric(run, gate_key)
        if gval is not None:
            if not _is_finite_num(gval):
                violations.append(f"invalid:{gate_key}")
            elif gval != 0:
                violations.append(f"{gate_key}:{int(gval)}")

    drc = _metric(run, "drc_violations")
    if eff_fidelity == "signoff":
        if drc is None:
            violations.append("missing:drc_violations")
        elif not _is_finite_num(drc) or drc < 0:
            violations.append("invalid:drc_violations")
        elif drc > 0:
            violations.append(f"drc:{int(drc)} > 0")
    elif drc is not None:
        if not _is_finite_num(drc) or drc < 0:
            violations.append("invalid:drc_violations")
        elif drc > 0:
            violations.append(f"drc:{int(drc)} > 0")

    clk_mhz = _get_clk_mhz(constraints)
    wns_target = _get_timing_target(constraints, "wns_ns_target", 0.0)
    tns_target = _get_timing_target(constraints, "tns_ns_target", 0.0)
    hold_target = _get_timing_target(constraints, "hold_wns_ns_target", 0.0)

    wns = _metric(run, "wns_ns")
    fmax = _metric(run, "fmax_mhz")
    if wns is not None:
        _, is_degen = _derive_fmax_from_wns(wns, clk_mhz)
        if is_degen:
            violations.append("invalid:wns_ns")
        elif float(wns) < wns_target:
            violations.append(f"setup_wns:{float(wns):.3f}ns < {wns_target:.3f}ns")
    else:
        if fmax is None:
            violations.append("missing:wns_ns")
        elif not _is_finite_num(fmax) or float(fmax) <= 0.0:
            violations.append("invalid:fmax_mhz")
        elif clk_mhz is not None and float(fmax) < clk_mhz:
            violations.append(f"fmax:{float(fmax):.2f}MHz < {clk_mhz:.2f}MHz")

    tns = _metric(run, "tns_ns")
    if tns is not None:
        if not _is_finite_num(tns):
            violations.append("invalid:tns_ns")
        elif float(tns) < tns_target:
            violations.append(f"setup_tns:{float(tns):.3f}ns < {tns_target:.3f}ns")

    hold_wns = _metric(run, "hold_wns_ns")
    if hold_wns is not None:
        if not _is_finite_num(hold_wns):
            violations.append("invalid:hold_wns_ns")
        elif float(hold_wns) < hold_target:
            violations.append(f"hold_wns:{float(hold_wns):.3f}ns < {hold_target:.3f}ns")

    area = _area_um2(run)
    area_max = _get_area_max(constraints)
    if area is None:
        violations.append("missing:area_um2")
    elif not _is_finite_num(area) or float(area) <= 0.0:
        violations.append("invalid:area_um2")
    elif area_max is not None and not comparison_run and float(area) > area_max:
        violations.append(f"area:{float(area):.1f}um2 > {area_max:.1f}um2")

    power = _metric(run, "power_mw")
    power_max = _get_power_max(constraints)
    if power is None:
        violations.append("missing:power_mw")
    elif not _is_finite_num(power) or float(power) < 0.0:
        violations.append("invalid:power_mw")
    elif power_max is not None and not comparison_run and float(power) > power_max:
        violations.append(f"power:{float(power):.4f}mW > {power_max:.4f}mW")

    return violations


def _check_architecture_feasibility(
    run: dict[str, Any],
    constraints: dict[str, Any],
    comparison_run: bool,
) -> list[str]:
    violations: list[str] = []

    if _flag(run, "status") == "infeasible":
        violations.append("status:infeasible")

    clk_mhz = _get_clk_mhz(constraints)
    freq = _metric(run, "freq_mhz")
    if freq is None:
        freq = _metric(run, "fmax_mhz")
    if freq is None:
        violations.append("missing:freq_mhz")
    elif not _is_finite_num(freq) or float(freq) <= 0.0:
        violations.append("invalid:freq_mhz")
    elif clk_mhz is not None and float(freq) < clk_mhz:
        violations.append(f"freq:{float(freq):.2f}MHz < {clk_mhz:.2f}MHz")

    area = _area_um2(run)
    area_max = _get_area_max(constraints)
    if area is None:
        violations.append("missing:area_um2")
    elif not _is_finite_num(area) or float(area) <= 0.0:
        violations.append("invalid:area_um2")
    elif area_max is not None and not comparison_run and float(area) > area_max:
        violations.append(f"area:{float(area):.1f}um2 > {area_max:.1f}um2")

    power = _metric(run, "power_mw")
    power_max = _get_power_max(constraints)
    if power is None:
        violations.append("missing:power_mw")
    elif not _is_finite_num(power) or float(power) < 0.0:
        violations.append("invalid:power_mw")
    elif power_max is not None and not comparison_run and float(power) > power_max:
        violations.append(f"power:{float(power):.4f}mW > {power_max:.4f}mW")

    return violations


def _hls_ii(run: dict[str, Any]) -> Any:
    val = _metric(run, "ii_cycles")
    return val if val is not None else _metric(run, "ii")


def _check_hls_feasibility(
    run: dict[str, Any],
    constraints: dict[str, Any],
    eff_fidelity: str,
    comparison_run: bool,
) -> list[str]:
    violations: list[str] = []

    if _flag(run, "verified", False) is not True:
        violations.append("unverified_tool_output")
    if _flag(run, "functional_pass") is False:
        violations.append("functional_verification_failed")

    cosim = _flag(run, "cosim_match")
    if cosim is False:
        violations.append("cosim_mismatch")
    elif cosim is None and eff_fidelity == "signoff":
        violations.append("missing:cosim_match")

    latch_count = _metric(run, "latch_count")
    if latch_count is not None:
        if not _is_finite_num(latch_count) or latch_count < 0:
            violations.append("invalid:latch_count")
        elif latch_count != 0:
            violations.append(f"latch_count:{int(latch_count)} != 0")

    target_lat = _get_hls_target(constraints, "target_latency_cycles")
    lat = _metric(run, "latency_cycles")
    if lat is not None:
        if not _is_finite_num(lat) or float(lat) <= 0.0:
            violations.append("invalid:latency_cycles")
        elif target_lat is not None and float(lat) > target_lat:
            violations.append(f"latency_cycles:{float(lat):g} > {target_lat:g}")
    elif target_lat is not None:
        violations.append("missing:latency_cycles")

    target_ii = _get_hls_target(constraints, "target_ii")
    ii = _hls_ii(run)
    if ii is not None:
        if not _is_finite_num(ii) or float(ii) <= 0.0:
            violations.append("invalid:ii_cycles")
        elif target_ii is not None and float(ii) > target_ii:
            violations.append(f"ii_cycles:{float(ii):g} > {target_ii:g}")
    elif target_ii is not None:
        violations.append("missing:ii_cycles")

    area = _area_um2(run)
    area_max = _get_area_max(constraints)
    if area is not None:
        if not _is_finite_num(area) or float(area) <= 0.0:
            violations.append("invalid:area_um2")
        elif area_max is not None and not comparison_run and float(area) > area_max:
            violations.append(f"area:{float(area):.1f}um2 > {area_max:.1f}um2")

    power = _metric(run, "power_mw")
    power_max = _get_power_max(constraints)
    if power is not None:
        if not _is_finite_num(power) or float(power) < 0.0:
            violations.append("invalid:power_mw")
        elif power_max is not None and not comparison_run and float(power) > power_max:
            violations.append(f"power:{float(power):.4f}mW > {power_max:.4f}mW")

    return violations


def check_feasibility(
    run: dict[str, Any],
    constraints: dict[str, Any],
    *,
    domain: str = "ppa",
    fidelity: str = "signoff",
    comparison_run: bool = False,
) -> list[str]:
    """Return a list of hard constraint violations (empty list == feasible)."""
    _validate_domain(domain)
    eff_fidelity = _effective_fidelity(run, domain, fallback=fidelity)
    if domain == "ppa":
        return _check_ppa_feasibility(run, constraints, eff_fidelity, comparison_run)
    if domain == "architecture":
        return _check_architecture_feasibility(run, constraints, comparison_run)
    return _check_hls_feasibility(run, constraints, eff_fidelity, comparison_run)


def _normalize_run_metrics(
    run: dict[str, Any],
    constraints: dict[str, Any],
    domain: str,
) -> dict[str, Any]:
    """Return a non-mutating copy of metrics with canonical fmax_mhz derived."""
    raw_metrics = run.get("metrics")
    m: dict[str, Any] = dict(raw_metrics) if isinstance(raw_metrics, dict) else {}

    if domain == "ppa":
        clk_mhz = _get_clk_mhz(constraints)
        wns = _metric(run, "wns_ns")
        if wns is not None:
            m["wns_ns"] = float(wns) if _is_finite_num(wns) else wns
            fmax, _ = _derive_fmax_from_wns(wns, clk_mhz)
            m["fmax_mhz"] = fmax
        else:
            fmax_in = _metric(run, "fmax_mhz")
            m["fmax_mhz"] = float(fmax_in) if _is_finite_num(fmax_in) else None
        for key in ("tns_ns", "hold_wns_ns", "power_mw", "drc_violations"):
            if key not in m:
                val = _metric(run, key)
                if val is not None:
                    m[key] = val
        if m.get("area_um2") is None:
            area = _area_um2(run)
            if area is not None:
                m["area_um2"] = float(area) if _is_finite_num(area) else area
    elif domain == "architecture":
        freq = _metric(run, "freq_mhz")
        if freq is None:
            freq = _metric(run, "fmax_mhz")
        m["freq_mhz"] = float(freq) if _is_finite_num(freq) else None
        m["fmax_mhz"] = m["freq_mhz"]
        area = _area_um2(run)
        m["area_um2"] = float(area) if _is_finite_num(area) else None
        power = _metric(run, "power_mw")
        m["power_mw"] = float(power) if _is_finite_num(power) else None
    else:  # hls
        for key in ("latency_cycles", "dsp_count", "lut_count", "power_mw", "fmax_mhz", "latch_count"):
            val = _metric(run, key)
            if val is not None:
                m[key] = float(val) if _is_finite_num(val) else val
        area = _area_um2(run)
        if area is not None:
            m["area_um2"] = float(area) if _is_finite_num(area) else area
        ii = _hls_ii(run)
        if ii is not None:
            m["ii_cycles"] = float(ii) if _is_finite_num(ii) else ii
        if "cosim_match" not in m and _flag(run, "cosim_match") is not None:
            m["cosim_match"] = _flag(run, "cosim_match")

    return m


def _pareto_axes_for_pair(
    ma: dict[str, Any],
    mb: dict[str, Any],
    domain: str,
) -> list[tuple[str, int]]:
    """Return list of ``(metric_key, direction)`` where +1=maximize, -1=minimize."""
    if domain in ("ppa", "architecture"):
        axes = [("fmax_mhz", 1), ("area_um2", -1), ("power_mw", -1)]
        if any(not _is_finite_num(ma.get(k)) or not _is_finite_num(mb.get(k)) for k, _ in axes):
            return []
        return axes

    # HLS domain: (minimize latency_cycles, minimize ii_cycles, minimize area_or_dsp)
    axes_hls: list[tuple[str, int]] = []
    for k in ("latency_cycles", "ii_cycles"):
        if _is_finite_num(ma.get(k)) and _is_finite_num(mb.get(k)):
            axes_hls.append((k, -1))
    for res_key in ("area_um2", "dsp_count", "lut_count"):
        if _is_finite_num(ma.get(res_key)) and _is_finite_num(mb.get(res_key)):
            axes_hls.append((res_key, -1))
            break
    return axes_hls


def _dominates(ma: dict[str, Any], mb: dict[str, Any], domain: str, eps: float = 0.0) -> bool:
    axes = _pareto_axes_for_pair(ma, mb, domain)
    if not axes:
        return False
    strictly_better = False
    for key, direction in axes:
        diff = (float(ma[key]) - float(mb[key])) * direction
        if diff < -eps:
            return False
        if diff > eps:
            strictly_better = True
    return strictly_better


def _pareto_indices(entries: list[dict[str, Any]], domain: str) -> set[int]:
    """Return indices (into ``entries``) on the Pareto frontier."""
    front: set[int] = set()
    for i, cand in enumerate(entries):
        ma = cand["metrics"]
        # Ensure candidate has at least the required axes to participate in Pareto
        if not _pareto_axes_for_pair(ma, ma, domain):
            continue
        dominated = False
        for j, other in enumerate(entries):
            if i == j:
                continue
            if _dominates(other["metrics"], ma, domain):
                dominated = True
                break
        if not dominated:
            front.add(i)
    return front


def _minmax_bounds(entries: list[dict[str, Any]], key: str) -> tuple[float, float] | None:
    vals = [float(e["metrics"][key]) for e in entries if _is_finite_num(e["metrics"].get(key))]
    if not vals:
        return None
    return min(vals), max(vals)


def _relative_margin(val: float, bounds: tuple[float, float] | None, *, minimize: bool) -> float:
    if bounds is None:
        return 0.0
    lo, hi = bounds
    span = hi - lo
    if span <= 0.0:
        return 0.0
    if minimize:
        return (hi - val) / span
    return (val - lo) / span


def _compute_fom(metrics: dict[str, Any]) -> tuple[float | None, float | None]:
    fmax = metrics.get("fmax_mhz")
    power = metrics.get("power_mw")
    area = metrics.get("area_um2")
    if not (_is_finite_num(fmax) and float(fmax) > 0.0 and _is_finite_num(power)):
        return None, None
    period_ns = 1000.0 / float(fmax)
    energy_pj = float(power) * period_ns
    if _is_finite_num(area):
        edap = energy_pj * period_ns * (float(area) / 1e6)
        return round(energy_pj, 4), round(edap, 6)
    return round(energy_pj, 4), None


def _score_ppa_or_arch(
    metrics: dict[str, Any],
    constraints: dict[str, Any],
    weights: dict[str, float],
    anchors: dict[str, tuple[float, float] | None],
) -> tuple[dict[str, Any] | None, bool]:
    fmax = metrics.get("fmax_mhz")
    area = metrics.get("area_um2")
    power = metrics.get("power_mw")
    if not (_is_finite_num(fmax) and float(fmax) > 0.0 and _is_finite_num(area) and _is_finite_num(power)):
        return None, False

    clk_mhz = _get_clk_mhz(constraints)
    area_max = _get_area_max(constraints)
    power_max = _get_power_max(constraints)

    rel_norm = False
    if clk_mhz is not None:
        perf_margin = (float(fmax) - clk_mhz) / clk_mhz
    else:
        rel_norm = True
        perf_margin = _relative_margin(float(fmax), anchors.get("fmax_mhz"), minimize=False)

    if area_max is not None:
        area_margin = (area_max - float(area)) / area_max
    else:
        rel_norm = True
        area_margin = _relative_margin(float(area), anchors.get("area_um2"), minimize=True)

    if power_max is not None:
        power_margin = (power_max - float(power)) / power_max
    else:
        rel_norm = True
        power_margin = _relative_margin(float(power), anchors.get("power_mw"), minimize=True)

    utility = (
        weights["perf"] * perf_margin
        + weights["power"] * power_margin
        + weights["area"] * area_margin
    )
    energy_pj, edap = _compute_fom(metrics)
    return (
        {
            "perf_margin": round(perf_margin, 6),
            "area_margin": round(area_margin, 6),
            "power_margin": round(power_margin, 6),
            "utility_score": round(utility, 6),
            "effective_weights": dict(weights),
            "relative_normalization": rel_norm,
            "energy_pj_per_op": energy_pj,
            "edap_pj_ns_mm2": edap,
        },
        rel_norm,
    )


def _score_hls(
    metrics: dict[str, Any],
    constraints: dict[str, Any],
    weights: dict[str, float],
    anchors: dict[str, tuple[float, float] | None],
) -> tuple[dict[str, Any] | None, bool]:
    rel_norm = False

    # Perf axis: latency_cycles and ii_cycles split weights.perf evenly when both active
    perf_parts: list[float] = []
    lat = metrics.get("latency_cycles")
    target_lat = _get_hls_target(constraints, "target_latency_cycles")
    if _is_finite_num(lat):
        if target_lat is not None:
            perf_parts.append((target_lat - float(lat)) / target_lat)
        else:
            rel_norm = True
            perf_parts.append(_relative_margin(float(lat), anchors.get("latency_cycles"), minimize=True))

    ii = metrics.get("ii_cycles")
    target_ii = _get_hls_target(constraints, "target_ii")
    if _is_finite_num(ii):
        if target_ii is not None:
            perf_parts.append((target_ii - float(ii)) / target_ii)
        else:
            rel_norm = True
            perf_parts.append(_relative_margin(float(ii), anchors.get("ii_cycles"), minimize=True))

    perf_margin: float | None = (sum(perf_parts) / len(perf_parts)) if perf_parts else None

    # Area / resource axis: area_um2 preferred, falling back to dsp_count / lut_count
    area_margin: float | None = None
    area = metrics.get("area_um2")
    area_max = _get_area_max(constraints)
    if _is_finite_num(area):
        if area_max is not None:
            area_margin = (area_max - float(area)) / area_max
        else:
            rel_norm = True
            area_margin = _relative_margin(float(area), anchors.get("area_um2"), minimize=True)
    elif _is_finite_num(metrics.get("dsp_count")):
        rel_norm = True
        area_margin = _relative_margin(float(metrics["dsp_count"]), anchors.get("dsp_count"), minimize=True)
    elif _is_finite_num(metrics.get("lut_count")):
        rel_norm = True
        area_margin = _relative_margin(float(metrics["lut_count"]), anchors.get("lut_count"), minimize=True)

    # Power axis (optional in HLS; renormalized away when absent)
    power_margin: float | None = None
    power = metrics.get("power_mw")
    power_max = _get_power_max(constraints)
    if _is_finite_num(power):
        if power_max is not None:
            power_margin = (power_max - float(power)) / power_max
        else:
            rel_norm = True
            power_margin = _relative_margin(float(power), anchors.get("power_mw"), minimize=True)

    active: dict[str, float] = {}
    if perf_margin is not None:
        active["perf"] = perf_margin
    if power_margin is not None:
        active["power"] = power_margin
    if area_margin is not None:
        active["area"] = area_margin

    if not active:
        return None, rel_norm

    w_sum = sum(weights[a] for a in active)
    if w_sum > 0.0:
        eff_weights = {a: weights[a] / w_sum for a in active}
    else:
        eff_weights = {a: 1.0 / len(active) for a in active}

    utility = sum(eff_weights[a] * active[a] for a in active)
    energy_pj, edap = _compute_fom(metrics)

    return (
        {
            "perf_margin": round(perf_margin, 6) if perf_margin is not None else None,
            "area_margin": round(area_margin, 6) if area_margin is not None else None,
            "power_margin": round(power_margin, 6) if power_margin is not None else None,
            "utility_score": round(utility, 6),
            "effective_weights": {k: round(v, 6) for k, v in eff_weights.items()},
            "relative_normalization": rel_norm,
            "energy_pj_per_op": energy_pj,
            "edap_pj_ns_mm2": edap,
        },
        rel_norm,
    )


def evaluate_candidates(
    runs: list[dict[str, Any]],
    constraints: dict[str, Any],
    *,
    domain: str = "ppa",
    profile: str | None = None,
    min_fidelity: str | None = None,
    comparison_run: bool = False,
) -> dict[str, Any]:
    """Evaluate, gate, Pareto-analyze, and rank candidate runs under canonical constraints."""
    _validate_domain(domain)
    objective = _subdict(constraints, "objective")
    mode = str(objective.get("mode") or "satisfice")
    if mode not in VALID_MODES:
        raise ValueError(f"Invalid objective mode {mode!r}; expected one of {VALID_MODES}")

    resolved_profile = (
        profile
        if profile is not None
        else (
            str(objective["profile"])
            if objective.get("profile") is not None
            else ("custom" if objective.get("weights") is not None else "balanced")
        )
    )
    weights = resolve_weights(objective, profile_override=profile)

    eff_min_fidelity = _validate_fidelity(
        min_fidelity
        if min_fidelity is not None
        else str(objective.get("min_fidelity") or "cts_proxy")
    )

    evaluated: list[dict[str, Any]] = []
    for idx, run in enumerate(runs):
        cand_fidelity = _effective_fidelity(run, domain)
        violations = check_feasibility(
            run,
            constraints,
            domain=domain,
            fidelity=cand_fidelity,
            comparison_run=comparison_run,
        )
        feasible = len(violations) == 0

        if domain == "architecture":
            authoritative = False
            fidelity_warning: str | None = (
                f"{cand_fidelity} in architecture domain — indicative only, "
                "not valid for sign-off promotion"
            )
        elif FIDELITY_ORDER[cand_fidelity] < FIDELITY_ORDER[eff_min_fidelity]:
            authoritative = False
            fidelity_warning = (
                f"{cand_fidelity} below min_fidelity {eff_min_fidelity} — "
                "indicative only, not valid for sign-off promotion"
            )
        else:
            authoritative = feasible
            fidelity_warning = None

        entry = dict(run)
        entry["name"] = str(run.get("name", f"candidate_{idx}"))
        entry["fidelity"] = cand_fidelity
        entry["metrics"] = _normalize_run_metrics(run, constraints, domain)
        entry["feasible"] = feasible
        entry["authoritative"] = authoritative
        entry["fidelity_warning"] = fidelity_warning
        entry["violations"] = violations
        entry["_idx"] = idx
        evaluated.append(entry)

    feasible_entries = [e for e in evaluated if e["feasible"]]

    # Compute relative-normalization bounds strictly over feasible entries.
    anchors: dict[str, tuple[float, float] | None] = {
        k: _minmax_bounds(feasible_entries, k)
        for k in ("fmax_mhz", "area_um2", "power_mw", "latency_cycles", "ii_cycles", "dsp_count", "lut_count")
    }

    any_rel_norm = False
    if domain in ("ppa", "architecture"):
        if _get_clk_mhz(constraints) is None or _get_area_max(constraints) is None or _get_power_max(constraints) is None:
            any_rel_norm = True
    for e in evaluated:
        if domain == "hls":
            scoring, rel = _score_hls(e["metrics"], constraints, weights, anchors)
        else:
            scoring, rel = _score_ppa_or_arch(e["metrics"], constraints, weights, anchors)
        e["scoring"] = scoring
        if rel:
            any_rel_norm = True

    feas_front_local = _pareto_indices(feasible_entries, domain)
    feas_front_orig_ids = {feasible_entries[i]["_idx"] for i in feas_front_local}
    unfiltered_front_ids = _pareto_indices(evaluated, domain)

    for i, e in enumerate(evaluated):
        e["pareto_feasible"] = e["_idx"] in feas_front_orig_ids
        e["pareto_unfiltered"] = i in unfiltered_front_ids

    def _sort_key(e: dict[str, Any]) -> tuple[Any, ...]:
        util = e["scoring"]["utility_score"] if (e["feasible"] and e["scoring"] is not None) else -1e9
        if mode == "pareto":
            return (e["feasible"], e["pareto_feasible"], util, -len(e["violations"]), -e["_idx"])
        return (e["feasible"], util, e["pareto_feasible"], -len(e["violations"]), -e["_idx"])

    ranked = sorted(evaluated, key=_sort_key, reverse=True)
    for e in ranked:
        e.pop("_idx", None)

    pareto_feasible_names = sorted({e["name"] for e in ranked if e["pareto_feasible"]})
    pareto_unfiltered_names = sorted({e["name"] for e in ranked if e["pareto_unfiltered"]})
    winner = ranked[0]["name"] if (ranked and ranked[0]["feasible"]) else None

    return {
        "domain": domain,
        "mode": mode,
        "profile": resolved_profile,
        "weights": weights,
        "min_fidelity": eff_min_fidelity,
        "relative_normalization": any_rel_norm,
        "constraints": constraints,
        "feasible_count": len(feasible_entries),
        "authoritative_count": sum(1 for e in ranked if e["authoritative"]),
        "total_count": len(ranked),
        "pareto_feasible": pareto_feasible_names,
        "pareto_unfiltered": pareto_unfiltered_names,
        "winner": winner,
        "ranked": ranked,
    }


def _violation_severities(
    run: dict[str, Any],
    constraints: dict[str, Any],
    domain: str,
    eff_fidelity: str,
    comparison_run: bool,
) -> tuple[dict[str, float], dict[str, bool]]:
    """Compute non-negative violation severities and binary correctness/integrity gate states.

    Binary gate dict maps gate_name -> True if BROKEN, False if OK.
    """
    sev: dict[str, float] = {}
    binary_broken: dict[str, bool] = {}

    if domain in ("ppa", "hls"):
        unver = _flag(run, "verified", False) is not True
        binary_broken["verified"] = unver
        if unver:
            sev["verified"] = 1.0
        func_bad = _flag(run, "functional_pass") is False
        binary_broken["functional_pass"] = func_bad
        if func_bad:
            sev["functional_pass"] = 1.0

    if domain == "ppa":
        for gate_key in ("lec_non_equivalent", "lec_aborted", "lvs_errors"):
            val = _metric(run, gate_key)
            bad = val is not None and (not _is_finite_num(val) or float(val) != 0.0)
            binary_broken[gate_key] = bad
            if bad:
                sev[gate_key] = float(val) if _is_finite_num(val) else float("inf")

        drc = _metric(run, "drc_violations")
        if eff_fidelity == "signoff":
            drc_bad = drc is None or not _is_finite_num(drc) or float(drc) != 0.0
            binary_broken["drc"] = drc_bad
            if drc is None or not _is_finite_num(drc) or float(drc) < 0:
                sev["drc"] = float("inf")
            elif float(drc) > 0:
                sev["drc"] = float(drc)
        else:
            drc_bad = drc is not None and (not _is_finite_num(drc) or float(drc) != 0.0)
            binary_broken["drc"] = drc_bad
            if drc_bad:
                sev["drc"] = float(drc) if _is_finite_num(drc) and float(drc) > 0 else float("inf")

        clk_mhz = _get_clk_mhz(constraints)
        wns_target = _get_timing_target(constraints, "wns_ns_target", 0.0)
        tns_target = _get_timing_target(constraints, "tns_ns_target", 0.0)
        hold_target = _get_timing_target(constraints, "hold_wns_ns_target", 0.0)

        wns = _metric(run, "wns_ns")
        fmax = _metric(run, "fmax_mhz")
        if wns is not None:
            _, is_degen = _derive_fmax_from_wns(wns, clk_mhz)
            binary_broken["invalid_wns"] = is_degen
            if is_degen:
                sev["setup_wns"] = float("inf")
            elif float(wns) < wns_target:
                sev["setup_wns"] = wns_target - float(wns)
        elif fmax is None or not _is_finite_num(fmax) or float(fmax) <= 0.0:
            binary_broken["missing_timing"] = True
            sev["setup_wns"] = float("inf")
        elif clk_mhz is not None and float(fmax) < clk_mhz:
            sev["fmax"] = clk_mhz - float(fmax)

        tns = _metric(run, "tns_ns")
        if tns is not None:
            if not _is_finite_num(tns):
                binary_broken["invalid_tns"] = True
                sev["setup_tns"] = float("inf")
            elif float(tns) < tns_target:
                sev["setup_tns"] = tns_target - float(tns)

        hold = _metric(run, "hold_wns_ns")
        hold_bad = False
        if hold is not None:
            if not _is_finite_num(hold):
                hold_bad = True
                sev["hold_wns"] = float("inf")
            elif float(hold) < hold_target:
                hold_bad = True
                sev["hold_wns"] = hold_target - float(hold)
        binary_broken["hold"] = hold_bad

        area = _area_um2(run)
        area_max = _get_area_max(constraints)
        if area is None or not _is_finite_num(area) or float(area) <= 0.0:
            binary_broken["missing_area"] = True
            sev["area"] = float("inf")
        elif area_max is not None and not comparison_run and float(area) > area_max:
            sev["area"] = float(area) - area_max

        power = _metric(run, "power_mw")
        power_max = _get_power_max(constraints)
        if power is None or not _is_finite_num(power) or float(power) < 0.0:
            binary_broken["missing_power"] = True
            sev["power"] = float("inf")
        elif power_max is not None and not comparison_run and float(power) > power_max:
            sev["power"] = float(power) - power_max

    elif domain == "architecture":
        st_bad = _flag(run, "status") == "infeasible"
        binary_broken["status_infeasible"] = st_bad
        if st_bad:
            sev["status_infeasible"] = 1.0
        clk_mhz = _get_clk_mhz(constraints)
        freq = _metric(run, "freq_mhz")
        if freq is None:
            freq = _metric(run, "fmax_mhz")
        if freq is None or not _is_finite_num(freq) or float(freq) <= 0.0:
            binary_broken["missing_freq"] = True
            sev["freq"] = float("inf")
        elif clk_mhz is not None and float(freq) < clk_mhz:
            sev["freq"] = clk_mhz - float(freq)

        area = _area_um2(run)
        area_max = _get_area_max(constraints)
        if area is None or not _is_finite_num(area) or float(area) <= 0.0:
            binary_broken["missing_area"] = True
            sev["area"] = float("inf")
        elif area_max is not None and not comparison_run and float(area) > area_max:
            sev["area"] = float(area) - area_max

        power = _metric(run, "power_mw")
        power_max = _get_power_max(constraints)
        if power is None or not _is_finite_num(power) or float(power) < 0.0:
            binary_broken["missing_power"] = True
            sev["power"] = float("inf")
        elif power_max is not None and not comparison_run and float(power) > power_max:
            sev["power"] = float(power) - power_max

    else:  # hls
        cosim = _flag(run, "cosim_match")
        cosim_bad = cosim is False or (cosim is None and eff_fidelity == "signoff")
        binary_broken["cosim_match"] = cosim_bad
        if cosim_bad:
            sev["cosim_match"] = 1.0

        latch = _metric(run, "latch_count")
        latch_bad = latch is not None and (not _is_finite_num(latch) or float(latch) != 0.0)
        binary_broken["latch_count"] = latch_bad
        if latch_bad:
            sev["latch_count"] = float(latch) if _is_finite_num(latch) and float(latch) > 0 else float("inf")

        target_lat = _get_hls_target(constraints, "target_latency_cycles")
        lat = _metric(run, "latency_cycles")
        if lat is not None:
            if not _is_finite_num(lat) or float(lat) <= 0.0:
                binary_broken["invalid_latency_cycles"] = True
                sev["invalid_latency_cycles"] = float("inf")
            elif target_lat is not None and float(lat) > target_lat:
                sev["latency_cycles"] = float(lat) - target_lat
        elif target_lat is not None:
            binary_broken["missing_latency"] = True
            sev["latency_cycles"] = float("inf")

        target_ii = _get_hls_target(constraints, "target_ii")
        ii = _hls_ii(run)
        if ii is not None:
            if not _is_finite_num(ii) or float(ii) <= 0.0:
                binary_broken["invalid_ii_cycles"] = True
                sev["invalid_ii_cycles"] = float("inf")
            elif target_ii is not None and float(ii) > target_ii:
                sev["ii_cycles"] = float(ii) - target_ii
        elif target_ii is not None:
            binary_broken["missing_ii"] = True
            sev["ii_cycles"] = float("inf")

        area = _area_um2(run)
        area_max = _get_area_max(constraints)
        if area is not None:
            if not _is_finite_num(area) or float(area) <= 0.0:
                binary_broken["invalid_area_um2"] = True
                sev["invalid_area_um2"] = float("inf")
            elif area_max is not None and not comparison_run and float(area) > area_max:
                sev["area"] = float(area) - area_max

        power = _metric(run, "power_mw")
        power_max = _get_power_max(constraints)
        if power is not None:
            if not _is_finite_num(power) or float(power) < 0.0:
                binary_broken["invalid_power_mw"] = True
                sev["invalid_power_mw"] = float("inf")
            elif power_max is not None and not comparison_run and float(power) > power_max:
                sev["power"] = float(power) - power_max

    return sev, binary_broken


def _compute_deltas(prev_eval: dict[str, Any], curr_eval: dict[str, Any]) -> dict[str, float]:
    deltas: dict[str, float] = {}
    pm, cm = prev_eval["metrics"], curr_eval["metrics"]
    for key in ("wns_ns", "fmax_mhz", "area_um2", "power_mw", "latency_cycles", "ii_cycles", "dsp_count", "lut_count"):
        if _is_finite_num(pm.get(key)) and _is_finite_num(cm.get(key)):
            deltas[key] = round(float(cm[key]) - float(pm[key]), 6)
    ps, cs = prev_eval.get("scoring"), curr_eval.get("scoring")
    if isinstance(ps, dict) and isinstance(cs, dict):
        for key in ("utility_score", "edap_pj_ns_mm2"):
            if _is_finite_num(ps.get(key)) and _is_finite_num(cs.get(key)):
                deltas[key] = round(float(cs[key]) - float(ps[key]), 6)
    return deltas


def compare_prev(
    prev: dict[str, Any],
    curr: dict[str, Any],
    constraints: dict[str, Any],
    *,
    domain: str = "ppa",
    profile: str | None = None,
    comparison_run: bool = False,
    eps: float = 1e-4,
) -> dict[str, Any]:
    """Compare ``prev`` and ``curr`` under the 12-row Stage Gating verdict table.

    Returns ``{"verdict": ..., "deltas": {...}, "prev": ..., "curr": ..., "reason": "..."}``.
    """
    _validate_domain(domain)

    # Tag distinct internal names while evaluating together so relative normalization is shared,
    # then restore original names.
    prev_orig_name = str(prev.get("name", "prev"))
    curr_orig_name = str(curr.get("name", "curr"))
    prev_tagged = {**prev, "name": "__prev__"}
    curr_tagged = {**curr, "name": "__curr__"}

    batch = evaluate_candidates(
        [prev_tagged, curr_tagged],
        constraints,
        domain=domain,
        profile=profile,
        comparison_run=comparison_run,
    )
    by_tag = {e["name"]: e for e in batch["ranked"]}
    prev_eval = {**by_tag["__prev__"], "name": prev_orig_name}
    curr_eval = {**by_tag["__curr__"], "name": curr_orig_name}

    deltas = _compute_deltas(prev_eval, curr_eval)
    prev_feas = prev_eval["feasible"]
    curr_feas = curr_eval["feasible"]
    mode = batch["mode"]

    # Row 1: infeasible -> feasible
    if not prev_feas and curr_feas:
        return {
            "verdict": "improved",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": "All hard constraints now pass (infeasible -> feasible).",
        }

    # Row 2: feasible -> infeasible
    if prev_feas and not curr_feas:
        return {
            "verdict": "regressed",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": (
                "Hard constraint(s) newly violated (feasible -> infeasible): "
                + "; ".join(curr_eval["violations"])
            ),
        }

    # Rows 3-6: infeasible -> infeasible
    if not prev_feas and not curr_feas:
        prev_sev, prev_bin = _violation_severities(
            prev, constraints, domain, prev_eval["fidelity"], comparison_run
        )
        curr_sev, curr_bin = _violation_severities(
            curr, constraints, domain, curr_eval["fidelity"], comparison_run
        )

        newly_broken = [
            gate for gate, broken in curr_bin.items() if broken and not prev_bin.get(gate, False)
        ]
        if newly_broken:
            return {
                "verdict": "regressed",
                "deltas": deltas,
                "prev": prev_eval,
                "curr": curr_eval,
                "reason": (
                    "Infeasible retry newly broke binary correctness/integrity gate(s): "
                    + ", ".join(sorted(newly_broken))
                ),
            }

        all_keys = sorted(set(prev_sev.keys()) | set(curr_sev.keys()))
        any_better = False
        any_worse = False
        for key in all_keys:
            p = prev_sev.get(key, 0.0)
            c = curr_sev.get(key, 0.0)
            if p == c:
                continue
            if math.isinf(c) and not math.isinf(p):
                any_worse = True
            elif math.isinf(p) and not math.isinf(c):
                any_better = True
            elif c > p + eps:
                any_worse = True
            elif c < p - eps:
                any_better = True

        if any_worse and not any_better:
            return {
                "verdict": "regressed",
                "deltas": deltas,
                "prev": prev_eval,
                "curr": curr_eval,
                "reason": "Constraint violation severities worsened (infeasible -> infeasible).",
            }
        if any_better and not any_worse:
            return {
                "verdict": "improved",
                "deltas": deltas,
                "prev": prev_eval,
                "curr": curr_eval,
                "reason": "Constraint violation severity strictly reduced with no regressions.",
            }
        if not any_better and not any_worse:
            return {
                "verdict": "no_progress",
                "deltas": deltas,
                "prev": prev_eval,
                "curr": curr_eval,
                "reason": "All constraint violation severities unchanged within tolerance.",
            }
        return {
            "verdict": "infeasible",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": "Mixed infeasible violation trade-off (some violations reduced, others worsened).",
        }

    # Rows 7-12: feasible -> feasible
    axes = _pareto_axes_for_pair(prev_eval["metrics"], curr_eval["metrics"], domain)
    curr_better = False
    prev_better = False
    for key, direction in axes:
        diff = (float(curr_eval["metrics"][key]) - float(prev_eval["metrics"][key])) * direction
        if diff > eps:
            curr_better = True
        elif diff < -eps:
            prev_better = True

    # Row 9: all PPA metrics equal within eps
    if not curr_better and not prev_better:
        return {
            "verdict": "no_progress",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": "All feasible PPA metrics are equal within tolerance.",
        }

    # Row 7: curr Pareto-dominates prev
    if curr_better and not prev_better:
        return {
            "verdict": "improved",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": "curr Pareto-dominates prev across active PPA axes.",
        }

    # Row 8: prev Pareto-dominates curr
    if prev_better and not curr_better:
        return {
            "verdict": "regressed",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": "prev Pareto-dominates curr across active PPA axes.",
        }

    # Mutually non-dominated (Rows 10-12)
    if mode == "weighted":
        ps = prev_eval.get("scoring") or {}
        cs = curr_eval.get("scoring") or {}
        u_prev = ps.get("utility_score")
        u_curr = cs.get("utility_score")
        if not (_is_finite_num(u_prev) and _is_finite_num(u_curr)):
            return {
                "verdict": "no_progress",
                "deltas": deltas,
                "prev": prev_eval,
                "curr": curr_eval,
                "reason": "Mutually non-dominated; utility score unavailable.",
            }
        u_delta = float(u_curr) - float(u_prev)
        if u_delta > eps:
            return {
                "verdict": "improved",
                "deltas": deltas,
                "prev": prev_eval,
                "curr": curr_eval,
                "reason": f"Weighted utility improved by {u_delta:+.6f} under profile '{batch['profile']}'.",
            }
        if u_delta < -eps:
            return {
                "verdict": "regressed",
                "deltas": deltas,
                "prev": prev_eval,
                "curr": curr_eval,
                "reason": f"Weighted utility regressed by {u_delta:+.6f} under profile '{batch['profile']}'.",
            }
        return {
            "verdict": "no_progress",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": f"Weighted utility unchanged within eps ({u_delta:+.6f}).",
        }

    if mode == "pareto":
        return {
            "verdict": "pareto_tradeoff",
            "deltas": deltas,
            "prev": prev_eval,
            "curr": curr_eval,
            "reason": "Mutually non-dominated feasible PPA trade-off in pareto mode.",
        }

    # mode == "satisfice"
    return {
        "verdict": "no_progress",
        "deltas": deltas,
        "prev": prev_eval,
        "curr": curr_eval,
        "reason": "Both runs already satisfy all hard constraints in satisfice mode.",
    }


def _fmt_num(val: Any, fmt: str) -> str:
    return format(float(val), fmt) if _is_finite_num(val) else "n/a"


def _print_eval_table(result: dict[str, Any]) -> None:
    print(
        f"\n=== Domain: {result['domain']} | Mode: {result['mode']} | "
        f"Profile: {result['profile']} (weights={result['weights']}) ==="
    )
    print(
        f"min_fidelity={result['min_fidelity']} | "
        f"feasible={result['feasible_count']}/{result['total_count']} | "
        f"authoritative={result['authoritative_count']}/{result['total_count']}"
        + (" | relative_normalization=True" if result["relative_normalization"] else "")
    )
    if result["domain"] == "hls":
        header = (
            f"{'Rank':<4} {'Candidate':<22} {'Feas':<5} {'Auth':<5} {'Pareto':<7} "
            f"{'Lat':>7} {'II':>5} {'Area/DSP':>10} {'Score':>9} {'Violations'}"
        )
        print(header)
        print("-" * len(header))
        for i, r in enumerate(result["ranked"], 1):
            m = r["metrics"]
            s = r["scoring"]
            res_val = m.get("area_um2") if m.get("area_um2") is not None else m.get("dsp_count")
            score_str = f"{s['utility_score']:+.4f}" if (r["feasible"] and s) else "INFEAS"
            pareto_str = "YES" if r["pareto_feasible"] else ("(raw)" if r["pareto_unfiltered"] else "no")
            print(
                f"{i:<4} {r['name']:<22} {'YES' if r['feasible'] else 'NO':<5} "
                f"{'YES' if r['authoritative'] else 'NO':<5} {pareto_str:<7} "
                f"{_fmt_num(m.get('latency_cycles'), '.0f'):>7} {_fmt_num(m.get('ii_cycles'), '.0f'):>5} "
                f"{_fmt_num(res_val, '.1f'):>10} {score_str:>9} "
                f"{'; '.join(r['violations']) or (r['fidelity_warning'] or '-')}"
            )
    else:
        header = (
            f"{'Rank':<4} {'Candidate':<22} {'Feas':<5} {'Auth':<5} {'Pareto':<7} "
            f"{'WNS(ns)':>8} {'Fmax(MHz)':>10} {'Area(um2)':>10} {'Pwr(mW)':>9} "
            f"{'Score':>9} {'EDAP':>10} {'Violations / Notes'}"
        )
        print(header)
        print("-" * len(header))
        for i, r in enumerate(result["ranked"], 1):
            m = r["metrics"]
            s = r["scoring"]
            score_str = f"{s['utility_score']:+.4f}" if (r["feasible"] and s) else "INFEAS"
            edap_str = _fmt_num(s.get("edap_pj_ns_mm2"), ".5f") if s else "n/a"
            pareto_str = "YES" if r["pareto_feasible"] else ("(raw)" if r["pareto_unfiltered"] else "no")
            notes = "; ".join(r["violations"]) if r["violations"] else (r["fidelity_warning"] or "-")
            print(
                f"{i:<4} {r['name']:<22} {'YES' if r['feasible'] else 'NO':<5} "
                f"{'YES' if r['authoritative'] else 'NO':<5} {pareto_str:<7} "
                f"{_fmt_num(m.get('wns_ns'), '.3f'):>8} {_fmt_num(m.get('fmax_mhz'), '.2f'):>10} "
                f"{_fmt_num(m.get('area_um2'), '.1f'):>10} {_fmt_num(m.get('power_mw'), '.4f'):>9} "
                f"{score_str:>9} {edap_str:>10} {notes}"
            )
    print(f"Winner: {result['winner'] or 'NONE (all infeasible)'}")


def _print_compare_table(res: dict[str, Any]) -> None:
    print(f"Verdict: {res['verdict']}")
    print(f"Reason:  {res['reason']}")
    if res["deltas"]:
        delta_str = ", ".join(f"{k}={v:+.4g}" for k, v in res["deltas"].items())
        print(f"Deltas:  {delta_str}")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Deterministic feasibility-first PPA scorer and retry comparator."
    )
    ap.add_argument("--design-state", type=Path, default=None, help="Path to design_state.json")
    ap.add_argument("--constraints", type=Path, default=None, help="Path to standalone canonical constraints JSON")
    ap.add_argument("--candidates", type=Path, default=None, help="Path to candidate list JSON or self-contained bundle JSON")
    ap.add_argument(
        "--orfs-run",
        action="append",
        default=[],
        metavar="NAME=DIR",
        help="Load an ORFS work directory (repeatable)",
    )
    ap.add_argument("--platform", default=None, help="ORFS platform name to disambiguate --orfs-run logs/")
    ap.add_argument(
        "--domain",
        choices=list(VALID_DOMAINS),
        default=None,
        help="Scoring domain (defaults to 'architecture' for --design-state only, else 'ppa')",
    )
    ap.add_argument(
        "--profile",
        choices=[*PROFILES.keys(), "custom", "all"],
        default=None,
        help="PPA weight profile override (or 'all' for all 4 named presets)",
    )
    ap.add_argument(
        "--fidelity",
        choices=list(FIDELITY_ORDER.keys()),
        default=None,
        help="Stage/fidelity for --orfs-run extraction or tagging untagged candidates",
    )
    ap.add_argument(
        "--min-fidelity",
        choices=list(FIDELITY_ORDER.keys()),
        default=None,
        help="Minimum fidelity required for authoritative=True",
    )
    ap.add_argument(
        "--require-signoff",
        action="store_true",
        help="Require signoff fidelity for authoritative=True (shorthand for --min-fidelity signoff)",
    )
    ap.add_argument(
        "--area-metric",
        choices=["stdcell", "die"],
        default="stdcell",
        help="ORFS area metric (default: stdcell)",
    )
    ap.add_argument(
        "--comparison-run",
        action="store_true",
        help="Treat area/power hard budgets as comparison-only (non-gating)",
    )
    ap.add_argument("--compare-prev", type=Path, default=None, metavar="PREV_JSON", help="Previous run JSON for retry comparison")
    ap.add_argument("--curr", type=Path, default=None, metavar="CURR_JSON", help="Current run JSON (required with --compare-prev)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    return ap


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    try:
        if (args.compare_prev is None) != (args.curr is None):
            raise ValueError("--compare-prev and --curr must be provided together")

        constraints: dict[str, Any] | None = None
        ds_candidates: list[dict[str, Any]] | None = None

        if args.design_state is not None:
            ds = _load_json(args.design_state)
            if not isinstance(ds, dict):
                raise ValueError("--design-state must be a JSON object")
            if isinstance(ds.get("constraints"), dict):
                constraints = ds["constraints"]
            arch = ds.get("architecture")
            if isinstance(arch, dict) and isinstance(arch.get("candidates"), list):
                ds_candidates = arch["candidates"]

        if args.constraints is not None:
            c_obj = _load_json(args.constraints)
            if not isinstance(c_obj, dict):
                raise ValueError("--constraints must be a JSON object")
            constraints = c_obj

        min_fidelity = "signoff" if args.require_signoff else args.min_fidelity

        # Mode 1: --compare-prev PREV --curr CURR
        if args.compare_prev is not None:
            prev_obj = _load_json(args.compare_prev)
            curr_obj = _load_json(args.curr)
            if not isinstance(prev_obj, dict) or not isinstance(curr_obj, dict):
                raise ValueError("--compare-prev and --curr files must each be JSON objects")
            if constraints is None:
                raise ValueError("--compare-prev requires --design-state or --constraints")
            domain = args.domain or "ppa"
            if args.fidelity is not None:
                prev_obj = {**prev_obj, "fidelity": prev_obj.get("fidelity") or args.fidelity}
                curr_obj = {**curr_obj, "fidelity": curr_obj.get("fidelity") or args.fidelity}
            if args.profile == "all":
                raise ValueError("--profile all is not valid with --compare-prev")
            cmp_constraints = constraints
            if min_fidelity is not None:
                cmp_constraints = {
                    **constraints,
                    "objective": {**_subdict(constraints, "objective"), "min_fidelity": min_fidelity},
                }
            result = compare_prev(
                prev_obj,
                curr_obj,
                cmp_constraints,
                domain=domain,
                profile=args.profile,
                comparison_run=args.comparison_run,
            )
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                _print_compare_table(result)
            return 0 if result["verdict"] in ("improved", "pareto_tradeoff") else 1

        # Mode 2: candidate evaluation (--candidates, --orfs-run, and/or --design-state)
        runs: list[dict[str, Any]] = []
        if args.candidates is not None:
            cand_raw = _load_json(args.candidates)
            if isinstance(cand_raw, dict):
                if "runs" not in cand_raw or not isinstance(cand_raw["runs"], list):
                    raise ValueError("--candidates JSON object must contain a 'runs' list")
                if constraints is None and isinstance(cand_raw.get("constraints"), dict):
                    constraints = cand_raw["constraints"]
                runs.extend(cand_raw["runs"])
            elif isinstance(cand_raw, list):
                runs.extend(cand_raw)
            else:
                raise ValueError("--candidates must be a JSON list or bundle object")

        if args.orfs_run:
            if constraints is None:
                raise ValueError("--orfs-run requires --design-state or --constraints (for clock.clk_mhz)")
            clk_mhz = _get_clk_mhz(constraints)
            if clk_mhz is None:
                raise ValueError("--orfs-run requires positive constraints.clock.clk_mhz")
            orfs_fidelity = args.fidelity or "signoff"
            for spec in args.orfs_run:
                if "=" not in spec:
                    raise ValueError(f"--orfs-run expects NAME=DIR, got {spec!r}")
                r_name, r_dir = spec.split("=", 1)
                if not r_name or not r_dir:
                    raise ValueError(f"--orfs-run expects non-empty NAME=DIR, got {spec!r}")
                runs.append(
                    load_orfs_candidate(
                        r_name,
                        Path(r_dir),
                        fidelity=orfs_fidelity,
                        clk_mhz=clk_mhz,
                        platform=args.platform,
                        area_metric=args.area_metric,
                    )
                )

        if not runs and ds_candidates is not None:
            runs = list(ds_candidates)
            default_domain = "architecture"
        else:
            default_domain = "ppa"

        if not runs:
            raise ValueError(
                "No candidates supplied; pass --candidates, --orfs-run, --design-state, or --compare-prev"
            )
        if constraints is None:
            raise ValueError("Missing constraints; pass --constraints, --design-state, or a self-contained bundle")

        domain = args.domain or default_domain
        if args.fidelity is not None:
            runs = [{**r, "fidelity": r.get("fidelity") or args.fidelity} for r in runs]

        if args.profile == "all":
            outputs = [
                evaluate_candidates(
                    runs,
                    constraints,
                    domain=domain,
                    profile=p,
                    min_fidelity=min_fidelity,
                    comparison_run=args.comparison_run,
                )
                for p in PROFILES
            ]
            if args.as_json:
                print(json.dumps(outputs, indent=2))
            else:
                for out in outputs:
                    _print_eval_table(out)
            return 0 if outputs[0]["feasible_count"] > 0 else 1

        out = evaluate_candidates(
            runs,
            constraints,
            domain=domain,
            profile=args.profile,
            min_fidelity=min_fidelity,
            comparison_run=args.comparison_run,
        )
        if args.as_json:
            print(json.dumps(out, indent=2))
        else:
            _print_eval_table(out)
        return 0 if out["feasible_count"] > 0 else 1

    except (ValueError, FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        print(f"ppa_score: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
