# PyNMR peak estimators for the cooldown: AI-peak v2.0.0 and V4.5.1-peak

These estimators run next to UNH-Genesis-Control and get every PyNMR (unh branch) sweep on the `neural_net` stream
(127.0.0.1:8780, send-only, CRLF JSON lines). They predict the deuteron vector polarization for each sweep and write
CSVs for as many days as the cooldown lasts.

**Status.** These are new versions, separate from the frozen AI v1.9.0 and V4.5.1. Those two read the LabVIEW VME
Q-meter raw signal (451 points, 31.5–31.9 MHz). They reject PyNMR sweeps on purpose and are unchanged.
The peak versions use only PyNMR's baseline-subtracted NMR line on PyNMR's own frequency axis. They were trained and
calibrated on simulation only, so they don't need a calibration of the PyNMR Q-meter. They have no real-data
validation yet, and an absolute accuracy claim on real data needs a TE measurement.

| | AI-peak v2.0.0 | V4.5.1-peak |
|---|---|---|
| Method | 3-network MLP ensemble on the normalized line (±200 kHz around the window centre) | Dulya/McClellan spin-1 lineshape fit (variable projection) with a first-order Q-meter gain slope |
| Material | material-agnostic (trained over randomized quadrupole constants) | `--material d-butanol` or `ND3` |
| Time per sweep | about 1 ms | about 80 ms (slower on windows over ±400 kHz) |
| Uncertainty | ensemble spread plus predicted sigma | fit covariance |

## Run during the cooldown

```
bash run_cooldown.sh ~/cooldown_2026-12 --material d-butanol
```
`run_cooldown.sh` keeps `peak_listener.py` running and restarts it within 5 s if it ever stops. All output is appended
in the folder you give it, so running the command again continues the same files.

| File | Content |
|---|---|
| `aipeak_YYYY-MM-DD.csv`, `v451peak_YYYY-MM-DD.csv` | one row per sweep: ts, P_pct, sigma_pp, snr, warnings, fit parameters, latency, PyNMR metadata |
| `raw/pynmr_sweeps_YYYY-MM-DD.jsonl` | every PyNMR sweep exactly as received, for recomputation and later Q-meter calibration |
| `status.json` | refreshed every 10 s: sweeps received, per-estimator counts, backlog, dropped, last P |
| `listener.log` | start/restart/connection log |

Days are the local date of PyNMR's `stop_stamp`. If a newer listener version writes different columns, the existing
day file is left as is and rows go to `<name>_YYYY-MM-DD_2.csv`. Each estimator has its own queue, thread and compute process, so a slow V4 fit never delays AI-peak. PyNMR is never slowed
down, and a failing sweep is logged as `ERROR:...` without stopping the run.

Warnings: `NO_LINE` means no NMR line above the noise (SNR < 3), as in a baseline segment or at TE-level P; no P is
written. `LOW_SNR` means SNR < 10. `PARAM_AT_BOUND` means a V4 fit parameter hit its limit. `LINE_INVERTED`
(V4.5.1-peak) means a positive-P line arrives downward. Both estimators still give the right P, but Genesis's fit
will not: check PyNMR's `line_sign` and phase tune. In a fresh TestSim session (phase DAC 0) the line is downward
with `line_sign: 1.0`, and Genesis reads about 7.5 % at a true 40 %.

**Line orientation.** AI-peak is trained with both orientations, and V4.5.1-peak fits the sign of the amplitude.
Each takes the sign of P from the line's asymmetry, so neither depends on `line_sign`. Below about 5 % P the
asymmetry is weak, and the sign of a small P is less certain.

## Shift takers: start, check, stop

See `SHIFT_GUIDE.pdf` (daily use) and `DAQ_COMMANDS.pdf` (all commands, first-time setup on the DAQ computer). In short:
```
bash start_estimators.sh            # estimators in the background (auto-restart) + the window; safe to run twice
bash status_estimators.sh           # running?, PyNMR sending?, latest AI and V4.5.1 P +- sigma
bash stop_estimators.sh             # stops window and estimators; CSVs are kept (--window-only: window only)
```
Defaults: `--out ~/cooldown_data --material d-butanol`; `start_estimators.sh` activates conda env `pynmr312` if conda exists.

## Separate estimator window (Genesis untouched)

The estimators get every sweep straight from PyNMR (8780), so they run with or without Genesis and its online fit.
Show them in their own window:
```
python3 estimator_gui.py --out ~/cooldown_data
```
It only reads the listener's result streams (AI-peak 8793, V4.5.1-peak 8792) and never connects to Genesis (8777/8778).
It shows the live AI and V4.5.1 readouts (P +- sigma_pp %), P vs time with +-1 sigma_pp error bars, and one plain status line
(Live / waiting for PyNMR / sweep range too narrow / no polarization signal yet).
With `--out` it first loads the last `--days` (default 3) of daily CSVs, so a restart keeps the history.

## Show them in the Genesis GUI

From the UNH-Genesis-Control root (elong branch), start Genesis with the overlay instead of `python3 -m online_fitter.run`:
```
python3 /path/to/genesis_overlay.py --mode equilibrium
```
AI-peak (green, from 8793) and V4.5.1-peak (yellow, from 8792) are drawn with Genesis P (fit) in the Polarizations
panel, and their live values are shown in the side panel. Genesis files are not modified.

## Test without hardware

1. Real PyNMR app with its simulator: start PyNMR with `python pynmr_main.py -p TestSim` and press Run (or
   `python pynmr_autorun.py /path/to/jlab_pynmr TestSim`). TestSim simulates ND3, so start the listener with `--material ND3`.
2. Compare with the simulator truth log: `python3 compare_truth.py RUN_DIR /path/to/jlab_pynmr/log/nmr_sim_truth_<UTC>.csv --plot cmp.png`
3. Known-P validation suite: `bash make_val.sh` then `python3 validate.py aipeak,v451peak results`

## Validation (simulation only, not real data)

Errors are estimate minus simulator truth for sweeps with |P| >= 5 %. "Down" means the same sweeps with the line inverted.

| Test | AI-peak v2.0.0 bias / rms (pp) | V4.5.1-peak bias / rms (pp) |
|---|---|---|
| Real PyNMR app, TestSim (ND3), 984 sweeps, line arrives downward | +0.04 / 0.20 | −0.05 / 0.16 |
| d-butanol nominal, up / down | +0.02 / 0.29, −0.03 / 0.31 | −0.05 / 0.23 |
| ND3 nominal, up / down | +0.08 / 0.21, +0.09 / 0.22 | −0.01 / 0.15 |
| detuned Q-meter | +0.11 / 0.31 | −0.04 / 0.23 |
| phase +9° | +0.01 / 0.26 | −0.32 / 0.38 |
| field +30 kHz | −0.07 / 0.30 | −0.42 / 0.47 |
| 4× noise | −0.12 / 0.94 | −0.24 / 0.80 |
| drift | +0.16 / 0.32 | +0.01 / 0.18 |
| negative P | −0.11 / 0.34 | +0.06 / 0.23 |
| window ±800 kHz | +0.05 / 0.39 | −0.65 / 0.72 |
| d-propanediol | −0.06 / 0.29 | +0.65 / 0.68 |

AI-peak networks (`models/`, SHA-256): `aipeak_s0.pt` abaf616c…, `aipeak_s2.pt` da08182c…, `aipeak_s3.pt` c9a6cc2f…
(full hashes in `models/SHA256SUMS`).

## Speed check

`python3 bench_speed.py` runs both estimators back to back on the demo sweeps and prints ms/sweep and sweeps/s.
`bash demo_testsim.sh 4` replays a recorded PyNMR TestSim stream (simulated ND3, known P) into the listener and Genesis.

## Requirements
Python 3.10+, numpy, scipy, torch (CPU). The V4 lineshape tables are built on first start (about 30 s) and cached in `cache/`.
