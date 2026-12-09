#!/usr/bin/env bash
# Multi-day cooldown run: keeps peak_listener_any.py (AI-peak + V4.5.1-peak, wide and narrow (+-200 kHz) windows) running on 127.0.0.1:8780 and restarts
# it within 5 s if it ever exits. All output is appended under one folder, one CSV per day per estimator.
# usage: bash run_cooldown.sh [OUT_DIR] [--material d-butanol|ND3]     (Ctrl-C stops it)
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${1:-$HERE/runs/cooldown_$(date +%Y-%m-%d)}; shift || true
PY=${PYTHON:-python3}
mkdir -p "$OUT"
if command -v lsof >/dev/null; then
  for p in 8780 8792 8793; do old=$(lsof -ti tcp:$p -sTCP:LISTEN 2>/dev/null); [ -n "$old" ] && kill $old 2>/dev/null; done; sleep 1
fi
trap 'echo "[cooldown] stopped; results in $OUT"; kill $CHILD 2>/dev/null; exit 0' INT TERM
echo "[cooldown] writing $OUT (log: $OUT/listener.log)"
while true; do
  echo "[cooldown] $(date '+%F %T') starting listener" | tee -a "$OUT/listener.log"
  $PY -u -W ignore "$HERE/peak_listener_any.py" --out "$OUT" "$@" >> "$OUT/listener.log" 2>&1 & CHILD=$!
  wait $CHILD; rc=$?
  echo "[cooldown] $(date '+%F %T') listener exited with code $rc; restarting in 5 s" | tee -a "$OUT/listener.log"
  sleep 5
done
