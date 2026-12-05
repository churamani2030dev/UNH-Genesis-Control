#!/usr/bin/env bash
# Stage the cooldown package (no data, no caches) into DEST and zip it.  usage: bash build_package.sh DEST_DIR
set -e
SRC=$(cd "$(dirname "$0")" && pwd); DEST=${1:?dest}
rm -rf "$DEST"; mkdir -p "$DEST/models" "$DEST/tests"
cp "$SRC"/{README.md,peak_common.py,v4peak.py,ai_peak.py,train_ai.py,gen_train.py,peak_listener.py,run_cooldown.sh,genesis_overlay.py,send_stream.py,compare_truth.py,pynmr_autorun.py,validate.py,sim_stream.py,make_val.sh,build_package.sh,demo_testsim.sh,bench_speed.py} "$DEST/"
cp "$SRC"/models/aipeak_*.pt "$DEST/models/"
cp "$SRC"/tests/test_peak.py "$SRC"/tests/fixture_sweeps.jsonl "$DEST/tests/"
(cd "$DEST/models" && sha256sum aipeak_*.pt > SHA256SUMS)
echo "staged $DEST"; du -sh "$DEST"
