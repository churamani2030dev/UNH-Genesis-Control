# Validation of the +-200 kHz add-on (simulation with known P; no real data used)

## 1. Known-P streams at +-200 kHz (`bash make_val200.sh`, `python3 validate_any.py v4any,aiany val200 out/n200`)
Each scenario: 600 PyNMR-format events from `sim_stream.py --mod-khz 200` (one at +-250 kHz), 64 sweeps per event,
baseline -> TE -> spin-up to 40 % -> relax. Statistics over the 533 events with |P| >= 5 %;
"false" = a P reported on baseline events (no line in the window).

### V4.5.1-peak-n (`v4any`)
| Scenario | n | rejected | false | bias (pp) | RMS (pp) | max (pp) |
|---|---|---|---|---|---|---|
| d-butanol 13th/15th nominal | 533 | 0 | 0 | -0.05 | 0.24 | 1.39 |
| d-butanol 12th nominal | 533 | 0 | 0 | +0.05 | 0.25 | 3.05 |
| d-butanol detuned Q-meter | 533 | 0 | 0 | +0.11 | 0.29 | 2.51 |
| d-butanol phase +9 deg | 533 | 0 | 0 | +0.14 | 0.32 | 3.14 |
| d-butanol field +30 kHz | 533 | 0 | 0 | +0.03 | 0.19 | 1.72 |
| d-butanol baseline drift | 533 | 0 | 0 | -0.00 | 0.21 | 1.38 |
| d-butanol negative P | 531 | 0 | 0 | -0.02 | 0.26 | 1.15 |
| d-butanol 4x noise | 533 | 0 | 0 | +0.06 | 0.92 | 6.15 |
| d-butanol, +-250 kHz window | 533 | 0 | 0 | -0.05 | 0.23 | 1.08 |
| ND3 | 533 | 0 | 0 | +0.23 | 0.35 | 1.80 |
| propanediol (no preset; d-butanol line used) | 533 | 0 | 0 | -0.65 | 0.73 | 1.70 |

### AI-peak-n.1 (first version, replaced by n.2 below)
| Scenario | n | rejected | false | bias (pp) | RMS (pp) | max (pp) |
|---|---|---|---|---|---|---|
| d-butanol 13th/15th nominal | 533 | 0 | 0 | -0.06 | 0.31 | 2.25 |
| d-butanol 12th nominal | 533 | 0 | 0 | +0.04 | 0.27 | 1.73 |
| d-butanol detuned Q-meter | 533 | 0 | 0 | +0.11 | 0.35 | 3.43 |
| d-butanol phase +9 deg | 533 | 0 | 0 | +0.14 | 0.40 | 4.01 |
| d-butanol field +30 kHz | 533 | 0 | 0 | +0.11 | 0.26 | 2.69 |
| d-butanol baseline drift | 533 | 0 | 0 | -0.04 | 0.29 | 2.26 |
| d-butanol negative P | 531 | 0 | 0 | +0.30 | 0.43 | 1.53 |
| d-butanol 4x noise | 533 | 0 | 0 | +0.32 | 1.07 | 7.43 |
| d-butanol, +-250 kHz window | 533 | 0 | 0 | +0.00 | 0.30 | 2.23 |
| ND3 | 533 | 0 | 0 | -0.04 | 0.31 | 1.75 |
| propanediol (no preset; d-butanol line used) | 533 | 0 | 0 | +0.14 | 0.37 | 2.34 |

### AI-peak-n.2 (`aiany`, current `models/narrow/aipeak_n_s{0,1,2}.pt`)
| Scenario | n | rejected | false | bias (pp) | RMS (pp) | max (pp) |
|---|---|---|---|---|---|---|
| d-butanol 13th/15th nominal | 533 | 0 | 0 | -0.05 | 0.31 | 1.87 |
| d-butanol 12th nominal | 533 | 0 | 0 | +0.06 | 0.28 | 1.49 |
| d-butanol detuned Q-meter | 533 | 0 | 0 | +0.12 | 0.35 | 3.31 |
| d-butanol phase +9 deg | 533 | 0 | 0 | +0.11 | 0.39 | 3.96 |
| d-butanol field +30 kHz | 533 | 0 | 0 | -0.01 | 0.28 | 3.53 |
| d-butanol baseline drift | 533 | 0 | 0 | -0.03 | 0.28 | 2.09 |
| d-butanol negative P | 531 | 0 | 0 | +0.16 | 0.36 | 1.90 |
| d-butanol 4x noise | 531 | 2 | 0 | +0.49 | 1.14 | 7.27 |
| d-butanol, +-250 kHz window | 532 | 1 | 0 | +0.00 | 0.31 | 2.28 |
| ND3 | 533 | 0 | 0 | +0.28 | 0.40 | 1.75 |
| propanediol (no preset; d-butanol line used) | 533 | 0 | 0 | -0.15 | 0.35 | 1.62 |

### Real UNH Q-meter curve (no PyNMR baseline), +-200 kHz
Simulated d-butanol lines added to 12 real UNH sweeps (Dec 9 2026, cut to 31.75 +- 0.2 MHz; the Q-meter curve
bends ~0.018 V inside the window). Mean P over the 12 sweeps; "amp" = line peak height at P = 40 %:

| true P | amp 0.003 V | amp 0.01 V | amp 0.03 V | amp 0.3 V |
|---|---|---|---|---|
| n.1, 44 % | 1.3 / 0.8 | 25.2 / none | 42.2 / none | 44.0 / 44.1 |
| n.2, 44 % | 46.5 / none | 44.7 / 42.8 | 44.9 / 43.8 | 43.8 / 44.1 |
| n.2, 25 % | none / none | 28.1 / 24.7 | 26.4 / 24.1 | 25.0 / 25.0 |
| n.2, 10 % | none / none | none / none | 13.4 / 9.3 | 10.5 / 11.1 |
| n.2, -20 % | none / none | none / none | -21.4 / -19.2 | -20.4 / -19.5 |

(x / y = line pointing up / down; "none" = no P reported, the line is too small to read on this curve.)
RMS error over all cells with a value: n.1 16.2 pp, n.2 1.3 pp (max 3.4 pp).
On the 501 real sweeps themselves (only a thermal-equilibrium line, too small for one sweep) n.2 reports no P on any.

## 2. +-400 kHz: unchanged
`validate_any.py v451peak,v4any val out/v4_400` over the original 12 x 550 sweeps (`make_val.sh`): the add-on gives
**exactly the same P** as the original V4.5.1-peak on all 6600 sweeps (max |dP| = 0), because wide sweeps are passed to
the unchanged `v4peak.V4Peak`. Likewise `validate_any.py aipeak,aiany val out/ai_400`: AI-peak through the add-on gives **exactly the same P** as the
original AI-peak v2.0.1 on all 6600 sweeps (max |dP| = 0, no NaN mismatch).

## 3. Live: real PyNMR GUI (TestSim, d-butanol 13th/15th, +-200 kHz) -> peak_listener_any.py
TestSim profile in a copy of PyNMR with `material: irradiated d-butanol (Dec 2025, 13th/15th)`, `mod_freq: 200.0`;
`pynmr_autorun_window.py <copy> TestSim 200`; listener `--material d-butanol`; truth from `log/nmr_sim_truth_*.csv`
(`compare_live.py`, nearest truth row in time).

Run of 2026-12-09 02:20 UTC, 25 min of simulated history (speed 60): baseline (line out of window) -> TE (P = 0.1 %)
-> spin-up to 39.9 % -> relaxation to 0.3 %. 3,129 events, 64 sweeps each, both estimators in separate processes.
Plot: `live_200kHz_dbutanol.png` (`plot_live.py`).

| true \|P\| | events | AI-peak-n with P | AI bias / RMS / max (pp) | V4.5.1-peak-n with P | V4 bias / RMS / max (pp) |
|---|---|---|---|---|---|
| baseline, no line | 226 | 0 | - | 0 | - |
| TE, 0.1 % | 115 | 0 | - | 0 | - |
| 0-1 % | 943 | 128 | +3.32 / 5.08 / 11.9 | 128 | -0.46 / 6.54 / 16.8 |
| 1-2 % | 278 | 278 | +2.10 / 3.72 / 11.5 | 278 | -0.06 / 4.78 / 14.0 |
| 2-3 % | 163 | 163 | +1.58 / 2.58 / 7.2 | 163 | +0.08 / 2.46 / 7.6 |
| 3-5 % | 208 | 208 | +1.21 / 2.00 / 5.2 | 208 | +0.05 / 1.63 / 5.1 |
| 5-10 % | 289 | 289 | +0.76 / 1.23 / 3.9 | 289 | -0.08 / 0.89 / 3.0 |
| 10-20 % | 317 | 317 | +0.37 / 0.61 / 2.0 | 317 | -0.01 / 0.43 / 1.3 |
| 20-41 % | 950 | 950 | -0.02 / 0.21 / 0.9 | 950 | -0.00 / 0.18 / 0.7 |
| all \|P\| >= 5 % | 1557 | 1557 (0 rejected) | +0.21 / 0.62 / 3.9 | 1557 (0 rejected) | -0.02 / 0.45 / 3.0 |

No P on any sweep without a line, for either estimator. Below ~5 % both scatter by several pp (64-sweep events,
~40 kHz of wing per side), and AI-peak-n reads high at low P (+0.8 pp at 5-10 %, +1-3 pp below 5 %); use V4.5.1-peak-n
as the reference below ~10 %. Above 20 % both agree with the truth to ~0.2 pp RMS. V4 marks most sweeps
`LINE_INVERTED` because TestSim's line sign is not settled yet (see PyNMR `unh/stream_listener/README.md`); P is unaffected.
