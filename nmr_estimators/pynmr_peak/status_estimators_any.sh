#!/usr/bin/env bash
# One-screen check of the estimators: running or not, sweeps received, latest AI and V4.5.1 values.
# usage: bash status_estimators.sh [--out DIR]
OUT=$HOME/cooldown_data; [ "$1" = "--out" ] && OUT=$2
PY=python3; command -v $PY >/dev/null || PY=python
alive() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
RUNNING=0; alive "$OUT/estimators.pid" && RUNNING=1
[ $RUNNING = 1 ] && echo "Estimators:  RUNNING (material $(cat "$OUT/estimators.material" 2>/dev/null))" \
                            || echo "Estimators:  NOT RUNNING  ->  bash $(cd "$(dirname "$0")" && pwd)/start_estimators_any.sh"
alive "$OUT/window.pid" && echo "Window:      open" || echo "Window:      closed"
$PY - "$OUT" "$RUNNING" <<'PYEOF'
import json, os, sys, time, glob, csv
out, running = sys.argv[1], sys.argv[2] == "1"
try:
    st = json.load(open(os.path.join(out, "status.json")))
except Exception:
    print("No status yet (estimators never started in", out, ")"); sys.exit()
lr = st.get("last_rx")
age = "never" if not lr else f"{time.time() - lr:.0f} s ago"
if running:
    print(f"PyNMR:       {'connected' if st.get('connections') else 'NOT connected'}; sweeps received {st.get('received', 0)}; last sweep {age}")
else:
    print("Last saved results (estimators are stopped):")
for name, label in (("aipeak", "AI"), ("v451peak", "V4.5.1")):
    files = sorted(glob.glob(os.path.join(out, f"{name}_*.csv")), key=os.path.getmtime)
    if not files:
        print(f"{label + ':':12s} no results yet"); continue
    rows = list(csv.DictReader(open(files[-1])))
    if not rows:
        print(f"{label + ':':12s} no results yet"); continue
    r = rows[-1]
    if r.get("P_pct"):
        print(f"{label + ':':12s} P = {float(r['P_pct']):.2f} +- {float(r['sigma_pp']):.2f} %   ({r['ts']})")
    else:
        w = r.get("warnings", "")
        why = ("no polarization signal yet" if "NO_LINE" in w else
               "sweep range too narrow: set PyNMR Half-width to 200 kHz or more, Apply Window" if "WINDOW_TOO_NARROW" in w else
               "sweep does not look like a deuteron line" if "REJECTED" in w else w)
        print(f"{label + ':':12s} no value for the latest sweep ({why})   ({r['ts']})")
print("Saved in:   ", out)
PYEOF
