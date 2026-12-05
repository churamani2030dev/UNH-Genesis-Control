#!/usr/bin/env bash
# Live demo without hardware: replays a recorded PyNMR TestSim stream (simulated ND3, known P) at PyNMR's pace to the
# estimators (8780) and to Genesis (8777). Start the Genesis overlay GUI first.   usage: bash demo_testsim.sh [rate] [V4 material, default ND3]
HERE=$(cd "$(dirname "$0")" && pwd); RATE=${1:-4}; MAT=${2:-ND3}; PY=${PYTHON:-python3}
OUT=$HERE/runs/demo_$(date +%Y-%m-%d_%H%M%S); mkdir -p "$OUT"
bash "$HERE/run_cooldown.sh" "$OUT" --material "$MAT" > "$OUT/cooldown.out" 2>&1 & W=$!
trap 'kill $W 2>/dev/null; sleep 1; for p in 8780 8792 8793; do lsof -ti tcp:$p -sTCP:LISTEN | xargs kill 2>/dev/null; done; echo "[demo] stopped; results in $OUT"; exit 0' INT TERM
echo "[demo] starting estimators (first start builds V4 tables, about 30 s)"
for i in $(seq 1 120); do grep -q "listening on" "$OUT/listener.log" 2>/dev/null && break; sleep 1; done
grep -q "listening on" "$OUT/listener.log" 2>/dev/null || { echo "[demo] listener did not start:"; tail -20 "$OUT/listener.log"; kill $W; exit 1; }
GP=8777; $PY -c "import socket;socket.create_connection(('127.0.0.1',8777),timeout=2)" 2>/dev/null || { echo "[demo] Genesis not on 8777, sending to the estimators only"; GP=0; }
echo "[demo] replaying 1572 TestSim sweeps at $RATE/s (spin-up starts after about $((360/RATE)) s)"
$PY "$HERE/send_stream.py" "$HERE/demo/testsim_stream.jsonl.gz" --rate "$RATE" --genesis-port $GP
sleep 5
$PY "$HERE/compare_truth.py" "$OUT" "$HERE/demo/nmr_sim_truth_testsim.csv" --plot "$OUT/cmp_truth.png"
echo "[demo] results in $OUT  (Ctrl-C to stop the estimators)"
wait $W
