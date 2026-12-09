#!/usr/bin/env bash
# Stops the estimator window and the AI-peak + V4.5.1-peak estimators started by start_estimators.sh.
# The saved CSV files are kept. PyNMR and Genesis are not touched.
# usage: bash stop_estimators.sh [--out DIR] [--window-only]
OUT=$HOME/cooldown_data; ONLYWIN=0
while [ $# -gt 0 ]; do
  case $1 in
    --out) OUT=$2; shift 2 ;;
    --window-only) ONLYWIN=1; shift ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
stop_pid() {
  local f=$1 pid
  [ -f "$f" ] || return 0
  pid=$(cat "$f")
  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null
    for _ in $(seq 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
    kill -9 "$pid" 2>/dev/null
  fi
  rm -f "$f"
}
byhand() { pgrep -f "$1 $OUT( |\$)" 2>/dev/null | grep -vx -e $$ -e $PPID; }
stop_pid "$OUT/window.pid"; kill $(byhand "estimator_gui.py --out") 2>/dev/null; echo "Estimator window closed."
[ $ONLYWIN = 1 ] && exit 0
stop_pid "$OUT/estimators.pid"
kill $(byhand run_cooldown.sh) $(byhand "peak_listener.py --out") $(byhand run_cooldown_any.sh) $(byhand "peak_listener_any.py --out") 2>/dev/null
sleep 2
kill -9 $(byhand run_cooldown.sh) $(byhand "peak_listener.py --out") $(byhand run_cooldown_any.sh) $(byhand "peak_listener_any.py --out") 2>/dev/null
echo "Estimators stopped. Saved results are in $OUT"
