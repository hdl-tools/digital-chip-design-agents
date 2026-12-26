#!/usr/bin/env bash
# wrap-openroad.sh — run OpenROAD and emit a compact JSON summary
set -euo pipefail

TOOL="openroad"

if ! command -v "$TOOL" &>/dev/null; then
  python3 - <<'PYEOF'
import json
print(json.dumps({"tool":"openroad","exit_code":1,"status":"FAIL","verified":False,"summary":{},"errors":["tool not found: openroad"],"warnings":[],"raw_log":""}))
PYEOF
  exit 1
fi

LOG=$(mktemp /tmp/openroad-XXXXXX.log)
set +e
"$TOOL" "$@" >"$LOG" 2>&1
EXIT_CODE=$?
set -e

python3 - "$LOG" "$EXIT_CODE" <<'PYEOF'
import json, math, re, sys

log_path = sys.argv[1]
exit_code = int(sys.argv[2])

with open(log_path, encoding='utf-8', errors='replace') as f:
    text = f.read()

errors   = [l.strip() for l in text.splitlines() if re.search(r'\bERROR\b', l, re.I)]
warnings = [l.strip() for l in text.splitlines() if re.search(r'\bWARN\b',  l, re.I)]

_NUM = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
_POWER_SCALES = {
    "w": 1000.0, "watt": 1000.0, "watts": 1000.0,
    "mw": 1.0, "milliwatt": 1.0, "milliwatts": 1.0,
    "uw": 1e-3, "\u00b5w": 1e-3, "\u03bcw": 1e-3, "microwatt": 1e-3, "microwatts": 1e-3,
    "nw": 1e-6, "nanowatt": 1e-6, "nanowatts": 1e-6,
}
_POWER_HEADER_UNIT_RE = re.compile(
    r'(?:(?:power|total)\s*[\(\[]\s*|power\s+units?\s*[:=]\s*)'
    r'(milliwatts?|microwatts?|nanowatts?|watts?|mW|uW|' + '\u00b5W|\u03bcW' + r'|nW|W)\b',
    re.I,
)
_POWER_GROUP_HDR_RE = re.compile(r'^[ \t]*Group[ \t]+Internal\b', re.I)
_POWER_TOKEN = r'(?:N/A|' + _NUM + r')'
_POWER_UNIT = r'(?:milliwatts?|microwatts?|nanowatts?|watts?|mW|uW|' + '\u00b5W|\u03bcW' + r'|nW|W)'
_POWER_CELL = rf'({_POWER_TOKEN})(?:[ \t]*({_POWER_UNIT})\b)?'
_POWER_TOTAL_RE = re.compile(
    rf'^[ \t]*Total[ \t]+{_POWER_CELL}[ \t]+{_POWER_CELL}[ \t]+{_POWER_CELL}[ \t]+{_POWER_CELL}'
    rf'(?:[ \t]+(?:[-+]?(?:[\d.]+|nan)[ \t]*%|N/A))?[ \t]*$',
    re.I,
)


def parse_power_report(log_text):
    header_unit = None
    result = None
    for line in log_text.splitlines():
        if _POWER_GROUP_HDR_RE.match(line):
            header_unit = None
        hm = _POWER_HEADER_UNIT_RE.search(line)
        if hm:
            header_unit = hm.group(1).lower()
        tm = _POWER_TOTAL_RE.match(line)
        if not tm:
            continue
        cells = [(tm.group(i), tm.group(i + 1)) for i in (1, 3, 5, 7)]
        total_unit = cells[3][1]
        prefix_has_unit = any(u is not None for _, u in cells[:3])
        if header_unit is not None:
            row_unit = header_unit
        elif total_unit is not None and not prefix_has_unit:
            row_unit = total_unit.lower()
        else:
            row_unit = "w"

        parsed = []
        for raw_val, raw_unit in cells:
            if raw_val.upper() == "N/A":
                parsed.append(None)
                continue
            try:
                val = float(raw_val)
            except ValueError:
                parsed.append(None)
                continue
            if not math.isfinite(val):
                parsed.append(None)
                continue
            scale = _POWER_SCALES[raw_unit.lower() if raw_unit else row_unit]
            parsed.append(val * scale)

        if parsed[3] is not None:
            result = (
                parsed[3],
                {
                    "internal": parsed[0],
                    "switching": parsed[1],
                    "leakage": parsed[2],
                },
            )
    return result


wns_val = None
for m in re.finditer(rf'\b(?:(hold)\s+)?wns(?:\s+max)?\s+({_NUM})', text, re.I):
    if not m.group(1):
        wns_val = float(m.group(2))

tns_val = None
for m in re.finditer(rf'\b(?:(hold)\s+)?tns(?:\s+max)?\s+({_NUM})', text, re.I):
    if not m.group(1):
        tns_val = float(m.group(2))

hold_wns_matches = re.findall(rf'\b(?:hold\s+wns|wns\s+min|worst\s+slack\s+min)\s+({_NUM})', text, re.I)
hold_wns_val     = float(hold_wns_matches[-1]) if hold_wns_matches else None
area_matches     = re.findall(r'Design\s+area\s+(\d+(?:\.\d*)?(?:[eE][-+]?\d+)?)\s+u\^2', text, re.I)
area_val         = float(area_matches[-1]) if area_matches else None
drc_m            = re.search(r'(\d+)\s+(?:DRC\s+)?violations?', text, re.I)
power_res        = parse_power_report(text)

summary = {}
if wns_val is not None:      summary["wns_ns"]           = wns_val
if tns_val is not None:      summary["tns_ns"]           = tns_val
if hold_wns_val is not None: summary["hold_wns_ns"]      = hold_wns_val
if area_val is not None:     summary["stdcell_area_um2"] = area_val
if drc_m:                    summary["drc_violations"]   = int(drc_m.group(1))
if power_res is not None:
    summary["power_mw"]           = power_res[0]
    summary["power_breakdown_mw"] = power_res[1]

progress = re.findall(r'\[INFO\][^\n]+', text)
summary["progress_messages"] = progress[-5:] if progress else []
summary["error_count"]   = len(errors)
summary["warning_count"] = len(warnings)

# PASS needs a result found in the output; exit 0 alone is not one.
evidence = bool(
    wns_val is not None
    or tns_val is not None
    or hold_wns_val is not None
    or area_val is not None
    or drc_m
    or power_res is not None
    or progress
)

if exit_code != 0 or errors:
    status = "FAIL"
elif not evidence:
    status = "WARN"
    warnings.insert(0, "no recognisable result in tool output (exit 0) - not verified; read raw_log")
elif warnings:
    status = "WARN"
else:
    status = "PASS"

print(json.dumps({
    "tool":      "openroad",
    "exit_code": exit_code,
    "status":    status,
    "verified":  status == "FAIL" or evidence,
    "summary":   summary,
    "errors":    errors[:10],
    "warnings":  warnings[:10],
    "raw_log":   log_path
}, indent=2))
PYEOF

exit $EXIT_CODE
