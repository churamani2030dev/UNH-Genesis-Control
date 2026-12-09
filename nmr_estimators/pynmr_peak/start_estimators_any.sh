#!/usr/bin/env bash
# Starts AI-peak + V4.5.1-peak (wide and +-200 kHz windows) in the background (auto-restart, daily CSVs) and opens the estimator window.
# Safe to run twice: anything already running is left alone. Closing the terminal does not stop the estimators.
# usage: bash start_estimators.sh [--material d-butanol|ND3] [--out DIR] [--no-window]
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HOME/cooldown_data; MAT=d-butanol; WIN=1
while [ $# -gt 0 ]; do
  case $1 in
    --material) MAT=$2; shift 2 ;;
    --out) OUT=$2; shift 2 ;;
    --no-window) WIN=0; shift ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
ENV=${CONDA_ENV:-pynmr312}
if [ "$CONDA_DEFAULT_ENV" != "$ENV" ] && command -v conda >/dev/null; then
  source "$(conda info --base)/etc/profile.d/conda.sh" && conda activate "$ENV" 2>/dev/null
fi
mkdir -p "$OUT"
DETACH=nohup; command -v setsid >/dev/null && DETACH="nohup setsid"
alive() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
byhand() { pgrep -f "$1 $OUT( |\$)" 2>/dev/null | grep -vx -e $$ -e $PPID; }
listening() {
  if command -v ss >/dev/null; then ss -ltn 2>/dev/null | grep -q ':8780 '; else lsof -ti tcp:8780 -sTCP:LISTEN >/dev/null 2>&1; fi
}

if alive "$OUT/estimators.pid"; then
  echo "Estimators already running (material in use: see $OUT/estimators.material)."
else
  OLD=$(byhand run_cooldown.sh; byhand "peak_listener.py --out"; byhand run_cooldown_any.sh; byhand "peak_listener_any.py --out")
  if [ -n "$OLD" ]; then
    echo "Stopping estimators that were started by hand in another terminal."
    kill $OLD 2>/dev/null; sleep 3; kill -9 $OLD 2>/dev/null; sleep 1
  fi
  echo "$MAT" > "$OUT/estimators.material"
  $DETACH bash "$HERE/run_cooldown_any.sh" "$OUT" --material "$MAT" >> "$OUT/cooldown.out" 2>&1 < /dev/null &
  echo $! > "$OUT/estimators.pid"
  printf "Starting estimators (material %s)" "$MAT"
  for _ in $(seq 90); do listening && break; printf "."; sleep 1; done; echo
  if listening; then echo "Estimators running. Results are saved in $OUT"
  else echo "ERROR: estimators did not start. Last lines of $OUT/listener.log:"; tail -15 "$OUT/listener.log"; exit 1; fi
fi

if [ $WIN = 1 ]; then
  GUI=$(byhand "estimator_gui.py --out" | head -1)
  [ -n "$GUI" ] && ! alive "$OUT/window.pid" && echo "$GUI" > "$OUT/window.pid"
  if alive "$OUT/window.pid"; then echo "Estimator window already open."
  else
    $DETACH python3 "$HERE/estimator_gui.py" --out "$OUT" >> "$OUT/window.out" 2>&1 < /dev/null &
    echo $! > "$OUT/window.pid"; echo "Estimator window opening."
  fi
fi
echo
echo "In PyNMR (Run tab): Half-width = 200 kHz (any value from 190 kHz up works), then Apply Window, Lock, Run."
O=""; [ "$OUT" != "$HOME/cooldown_data" ] && O=" --out $OUT"
echo "To check: bash $HERE/status_estimators_any.sh$O     To stop: bash $HERE/stop_estimators_any.sh$O"
