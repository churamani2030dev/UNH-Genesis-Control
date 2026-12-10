# Estimators for the UNH +-200 kHz PyNMR window (d-butanol)

The original estimators need a window of at least +-300 kHz, so at the UNH +-200 kHz setting they only
report `WINDOW_TOO_NARROW`. This add-on makes them work at +-190..300 kHz **without changing any original
file or model**:

| PyNMR half-width | Estimator used | Files |
|---|---|---|
| 300 kHz or more (e.g. 400) | original AI-peak v2.0.1 / V4.5.1-peak.2, unchanged | `ai_peak.py`, `v4peak.py`, `models/aipeak_s*.pt` |
| 190..300 kHz (e.g. 200) | AI-peak-n / V4.5.1-peak-n (new) | `peak_narrow.py`, `ai_peak_narrow.py`, `v4peak_narrow.py`, `models/narrow/` |

The choice is made per sweep from the sweep's own frequency axis, so nothing has to be switched by hand.
Ports (8780 in, 8792 V4, 8793 AI), CSV names and columns, the estimator window and the Genesis overlay are
the same as before. The CSV `version` column shows `...+...-n.2` (AI) / `...-n.1` (V4) and, in the narrow path, the result is fit on
the +-200 kHz window only.

How the narrow path works
* **V4.5.1-peak-n**: the same Dulya line shape and parameters as V4.5.1-peak, but the background is fit as a
  cubic polynomial *together with* the line over the whole window (there is only ~40 kHz of wing per side, too
  little to subtract the background first). Same rejection rules (LOW_SNR, FIT_REJECTED, NO_LINE, ...).
* **AI-peak-n**: same network design as AI-peak, 3 networks trained only on simulated deuteron
  sweeps (randomized d-butanol- and ND3-like line parameters, as for AI-peak) in +-190..300 kHz windows (no real data used), with a straight line removed from the outer wings.
  No P (`NO_LINE`) when the sweep has no line: besides the usual SNR test, the RMS left after a cubic over the whole
  window must be at least 2x the noise (noise + smooth Q-meter curve give ~1, e.g. when PyNMR has no baseline yet;
  a line at P >= 2 % gives >~6).
  **n.2 (Dec 9 2026)**: retrained after the first UNH run at +-200 kHz, where n.1 read ~10 % against V4.5.1's ~44 %.
  There, PyNMR sent sweeps without a baseline, so the Q-meter curve was still in the window and bent more than the
  line; n.1 had only seen gentle backgrounds. n.2 adds 1M sweeps with parabola/cubic backgrounds of 0.1-100x the
  line height (`gen_train_narrow_bg.py`) to the n.1 set, and rejects (`AI_REJECTED`) any result with sigma > 3 pp.

## Start (UNH DAQ, or a Mac)

```
cd ~/pynmr_peak
bash start_estimators_any.sh --material d-butanol        # instead of start_estimators.sh
bash status_estimators_any.sh                            # check
bash stop_estimators_any.sh                              # stop
```
On the Mac, if `python3` is not the one with numpy/scipy/torch: `PYTHON=/usr/bin/python3 bash start_estimators_any.sh --material d-butanol`.
Then in PyNMR (Run tab): Half-width = **200 kHz**, Apply Window, Lock, Run. Genesis: `python3 genesis_overlay.py` as before.

Only one set of estimators can run at a time (they use the same ports); `start_estimators_any.sh` stops
estimators started by hand first. To go back to the original behaviour use `start_estimators.sh` as before.

### On the UNH DAQ computer (PyNMR runs inside WSL)
Per `unh/stream_listener/README.md` on the PyNMR `unh` branch, PyNMR connects to the neural-net listener at
**127.0.0.1:8780** (`unh/data_streamer.yaml`, destination `neural_net`, `reply: False`, on by default), so start the
estimators **inside the same WSL** as PyNMR (a Windows-side listener is only reachable with WSL mirrored networking).
The listener never replies on 8780 and accepts reconnections, so it can be started before or after PyNMR.
The estimators read the message's `basesub` (baseline removed only) and fit their own background, so PyNMR's
`signal: fitsub`/`basesub` setting does not matter; `line_sign` is handled (both orientations are accepted).

## Self-test (1 minute)

```
python3 -m pytest -q tests                   # original tests + tests/test_narrow.py
```

## Test with the PyNMR simulator at +-200 kHz (d-butanol)

TestSim simulates ND3 by default. For a d-butanol test, in a **copy** of PyNMR set, in the `TestSim` profile of
`pynmr_config.yaml`, `material: irradiated d-butanol (Dec 2025, 13th/15th)` and `mod_freq: 200.0`, then:
```
bash start_estimators_any.sh --material d-butanol --out ~/live200
python3 pynmr_autorun_window.py ~/pynmr_copy TestSim 200            # PyNMR venv python; presses Lock + Run
# after ~6 min (spin-up starts at ~3 min):
python3 compare_live.py ~/live200/v451peak_$(date +%F).csv ~/pynmr_copy/log/nmr_sim_truth_*.csv
python3 compare_live.py ~/live200/aipeak_$(date +%F).csv   ~/pynmr_copy/log/nmr_sim_truth_*.csv
```

Plot of live estimates vs simulator truth: `python3 plot_live.py ~/live200 ~/pynmr_copy/log/nmr_sim_truth_<newest>.csv live200.png`

## Validation (simulation with known P)
See `VALIDATION_200kHz.md`. Re-run: `bash make_val200.sh` then
`python3 validate_any.py v4any,aiany val200 out/n200`.
