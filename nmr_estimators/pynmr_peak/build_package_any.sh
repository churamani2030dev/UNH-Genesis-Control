#!/usr/bin/env bash
# Stage the original package (byte-for-byte from its zip) plus the +-200 kHz add-on into DEST and zip it.
# usage: bash build_package_any.sh ORIGINAL_ZIP DEST_DIR
set -e
SRC=$(cd "$(dirname "$0")" && pwd); ZIP=${1:?original zip}; DEST=${2:?dest}
rm -rf "$DEST"; mkdir -p "$DEST"; unzip -q "$ZIP" -d "$DEST"
P="$DEST/pynmr_peak"; mkdir -p "$P/models/narrow"
cp "$SRC"/{peak_narrow.py,v4peak_narrow.py,ai_peak_narrow.py,peak_listener_any.py,gen_train_narrow.py,validate_any.py,compare_live.py,plot_live.py,pynmr_autorun_window.py,make_val200.sh,build_package_any.sh,run_cooldown_any.sh,start_estimators_any.sh,stop_estimators_any.sh,status_estimators_any.sh,README_200kHz.md} "$P/"
[ -f "$SRC/VALIDATION_200kHz.md" ] && cp "$SRC/VALIDATION_200kHz.md" "$P/"
[ -f "$SRC/live_200kHz_dbutanol.png" ] && cp "$SRC/live_200kHz_dbutanol.png" "$P/"
cp "$SRC"/tests/{test_narrow.py,fixture_sweeps_200k.jsonl} "$P/tests/"
cp "$SRC"/models/narrow/aipeak_n_*.pt "$P/models/narrow/"
(cd "$P/models/narrow" && sha256sum aipeak_n_*.pt > SHA256SUMS)
(cd "$DEST" && rm -f ../pynmr_peak_200kHz.zip && zip -qr "$(dirname "$DEST")/pynmr_peak_200kHz.zip" pynmr_peak)
echo "staged $P"; du -sh "$P"; ls -la "$(dirname "$DEST")/pynmr_peak_200kHz.zip"
