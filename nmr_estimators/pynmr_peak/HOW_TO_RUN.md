# START HERE: Polarization Estimators for UNH PyNMR + Genesis

*Churamani Paudel (NMSU), December 2026. A printable version with figures is in `UNH_QUICKSTART.pdf` in this folder.*

## 1. What is this, in one paragraph?

During a cooldown, PyNMR measures the NMR signal of the target over and over. Each measurement is
called a **sweep**. This package reads every sweep and calculates the target **polarization (P)** from
it, using two independent methods:

* **AI-peak v2.0.0**: a neural network (very fast).
* **V4.5.1-peak**: a physics fit of the deuteron line shape (slower; checks the AI).

The results show up live in the Genesis window (a **green** curve for AI, a **yellow** one for V4) and are
saved to files, one file per day, for as many days as the cooldown lasts.

**Nothing in PyNMR or Genesis is changed.** This package only listens and adds the two curves.

## 2. How the pieces fit together

```
  NMR hardware ---> PyNMR ---------------> Genesis window
  (Q-meter)         takes the sweeps       shows Genesis P + our green and yellow curves
                       |                          ^
                       v                          |
                  this package (runs in a terminal in the background)
                  calculates P with AI and V4 ---> saves daily CSV files
```

| Program | Its job | Do I need it running? |
|---|---|---|
| PyNMR | Talks to the NMR hardware and takes the sweeps | Yes, it is the only source of data |
| Genesis | Displays the polarization | Yes, this is where you look at the results |
| This package | Calculates P with AI and V4 and saves it | Yes, it runs quietly in a terminal |

* All three must run **on the same computer**.
* PyNMR's own "Polarization" box shows **PyNMR's** number, not ours. Our numbers are in Genesis and in the files.

## 3. What is in this folder

| File | What it is for |
|---|---|
| `HOW_TO_RUN.md` | This guide |
| `UNH_QUICKSTART.pdf` | The same guide, printable, with a figure |
| `run_cooldown.sh` | **Starts the estimators** (the main thing you run) |
| `genesis_overlay.py` | **Starts Genesis** with our green and yellow curves added |
| `compare_truth.py` | Checks our answers against the simulator's known P |
| `bench_speed.py` | Measures how fast each method is |
| `demo_testsim.sh` | A demo that needs no PyNMR at all (replays recorded sweeps) |
| `tests/` | A 1-minute self-test |
| `models/`, `*.py` | The estimators themselves (do not edit) |

## 4. One-time setup (about 10 minutes)

**Step 1. Put the folder in your home folder.** Unzip `pynmr_peak_cooldown.zip` in your home folder, so you
have a folder called `pynmr_peak` there. All commands below assume that location (`~/pynmr_peak`).

**Step 2. Open a terminal and check Python has the needed packages.** On the UNH DAQ computer, first run
`conda activate pynmr312`. Then:

```
python3 -c "import numpy, scipy, torch; print('ok')"
```

* You see `ok`: go to step 3.
* You see `No module named ...`: install the packages with `python3 -m pip install -r ~/pynmr_peak/requirements.txt`, then check again.

**Step 3. Run the self-test.**

```
cd ~/pynmr_peak
python3 -m pytest -q tests
python3 bench_speed.py
```

* You should see **`4 passed`**.
* The speed test should list both methods with **`invalid 0`**.
* The first run can take about 30 seconds longer, while V4 builds some tables. That is normal.

If both are true, the package works on this computer.

## 5. Practice run, no hardware needed (about 15 minutes)

PyNMR has a built-in **simulator** called `TestSim`. It pretends to be a cooldown, 60 times faster than real
time, and it remembers the true P it used, so you can check whether our answers are right.

| Time after you press Run | What the simulator does | What you see |
|---|---|---|
| 0 to 2 min | Baseline: no signal yet | Only noise. No green or yellow points yet (normal) |
| 2 to 3 min | Small thermal-equilibrium signal | A tiny line |
| 3 to 9 min | Polarization grows to 40 % | The line grows; green and yellow curves climb |
| after 9 min | Polarization slowly decays | The curves come down slowly |

Open **three terminal windows** and start things **in this order**.

**Terminal 1: start the estimators.** Leave it running.

```
rm -rf ~/test_data
bash ~/pynmr_peak/run_cooldown.sh ~/test_data --material ND3
```

(The simulator simulates ND3. On a Mac, put `caffeinate -i ` in front so the laptop does not go to sleep.)

**Terminal 2: start Genesis.** Wait about 30 seconds after terminal 1, then:

```
cd <the UNH-Genesis-Control folder>
python3 ~/pynmr_peak/genesis_overlay.py --mode equilibrium
```

The Genesis window opens **empty**. That is normal until PyNMR starts sending sweeps.

**Terminal 3: start PyNMR in simulator mode.**

```
cd <the PyNMR folder>
python pynmr_main.py -p TestSim
```

In the PyNMR window, press **Lock**, then **Run**. Then watch the Genesis window, following the table above.

Messages about LabJack, R&S or EPICS mean that the lab hardware is not connected. That is normal on a laptop.

**Check the answers against the truth** after about 10 minutes, in a fourth terminal:

```
python3 ~/pynmr_peak/compare_truth.py ~/test_data "$(ls -t <the PyNMR folder>/log/nmr_sim_truth_*.csv | head -1)" --plot ~/test_data/truth.png
```

* It prints how far each method is from the true P.
* **Pass:** an "rms" of a few tenths of a percent once the line is visible. On our test runs, both were about 0.2.
* Open `~/test_data/truth.png` to see the comparison as a picture.

**Stop everything:** close PyNMR and Genesis, and press **Ctrl-C** in terminal 1.

**Even quicker demo (no PyNMR needed):** `bash ~/pynmr_peak/demo_testsim.sh 4` replays recorded simulator sweeps
into the estimators and Genesis.

## 6. Real cooldown in the lab

The same three steps as the practice run, with three changes:

1. Use a **new folder** for the results, and the **real target material** (`d-butanol` or `ND3`).
2. Start PyNMR with the **real profile** (`-p Deuteron`), not `TestSim`.
3. Leave all three running for the whole cooldown.

**Terminal 1, estimators:**
```
conda activate pynmr312
bash ~/pynmr_peak/run_cooldown.sh ~/cooldown_data --material d-butanol
```

**Terminal 2, Genesis:**
```
cd <the UNH-Genesis-Control folder>
python ~/pynmr_peak/genesis_overlay.py --mode equilibrium
```

**Terminal 3, PyNMR, as you normally run it:**
```
cd <the PyNMR folder>
python pynmr_main.py -p Deuteron
```

Then press **Run** in PyNMR as usual.

**Is it working?** After the first few sweeps:

* Genesis shows green and yellow points next to its own P.
* `cat ~/cooldown_data/status.json`: the "received" number keeps going up.
* `tail -3 ~/cooldown_data/listener.log` shows `connected from 127.0.0.1`.

**During the cooldown:**

* You do not need to do anything. A new file starts automatically each day.
* If the estimator program ever crashes, it restarts itself within 5 seconds.
* PyNMR is never slowed down or stopped by this package.
* **Please write down the time and result of every TE measurement.** We need them to check accuracy on real data.

**At the end:** copy the whole `~/cooldown_data` folder, including the `raw` folder inside it.

## 7. What gets saved

All results go in the folder you gave in terminal 1, for example `~/cooldown_data`:

| File | What is in it |
|---|---|
| `aipeak_2026-12-05.csv` | AI result, one row per sweep, a new file each day |
| `v451peak_2026-12-05.csv` | V4 result, one row per sweep, a new file each day |
| `raw/pynmr_sweeps_2026-12-05.jsonl` | Every raw sweep, so everything can be recalculated later |
| `status.json` | How many sweeps were received and processed |
| `listener.log` | Messages and errors |

The CSV files open in Excel. The most useful columns are:

| Column | Meaning |
|---|---|
| `ts` | Time of the sweep |
| `P_pct` | **The polarization, in %** |
| `sigma_pp` | Its uncertainty (± this much, in percentage points) |
| `snr` | Signal-to-noise: bigger means a clearer signal |
| `warnings` | Empty if all is fine (see the table below) |

| Warning | Meaning |
|---|---|
| `NO_LINE` | No signal in this sweep, for example during a baseline. No P is given |
| `LOW_SNR` | Weak signal: P is given, with a bigger uncertainty |
| `LINE_INVERTED` | The signal is upside down. P is still given |
| `WINDOW_TOO_NARROW` | The frequency range is too narrow: it needs at least ±300 kHz (PyNMR's default is ±400 kHz) |

## 8. If something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| Genesis window is empty | PyNMR is not sending sweeps yet | Start PyNMR and press Run. In TestSim, wait about 3 min for the line |
| No CSV file yet (`No such file`) | No sweep has arrived yet | Same as above. Files appear after the first sweep |
| PyNMR does not show the AI/V4 values | Normal: PyNMR only shows its own value | Look in Genesis or in the CSV files |
| PyNMR shows a strange P, like -1400 % | Its calibration constant is not set yet (set by a TE measurement) | Normal. Ignore it, or set the constant after TE |
| `No module named 'numpy'` or `'torch'` | This Python is missing packages | Use the Python where step 2 printed `ok`, e.g. `PYTHON=/usr/bin/python3 bash ~/pynmr_peak/run_cooldown.sh ...` |
| `listener.log` repeats `exited with code 1` | Same as above: the packages are missing | Same as above |
| PyNMR: `No module named 'yaml'` or a numpy version error | PyNMR needs Python 3.12 or newer | Use the `pynmr312` environment |
| `Address already in use` | An old copy is still running | `run_cooldown.sh` stops old copies when it starts. Otherwise close the old terminal |
| LabJack / R&S / EPICS errors on a laptop | The lab hardware is not connected | Normal for TestSim |

## 9. Important limits (please read)

* Both methods were trained and checked **on simulated data only**. How accurate they are on the real UNH
  target is **not known yet**. It will be measured by comparing with the TE measurements from this cooldown,
  using the saved raw sweeps.
* Until then, treat the green and yellow curves as **new, still-being-validated** estimates, not as the official polarization.
* These are new versions made for PyNMR's sweeps. The older AI v1.9.0 and V4.5.1 versions (for the old LabVIEW system) are unchanged.

## 10. Words used in this guide

| Word | Meaning |
|---|---|
| Polarization (P) | How strongly the nuclear spins in the target are aligned, in % |
| Sweep | One NMR measurement: the signal measured across a range of frequencies |
| TE (thermal equilibrium) | A calibration measurement where P is known from the temperature and magnetic field |
| Baseline | A sweep with no signal, used to remove the background |
| Q-meter | The electronics that measure the NMR signal |
| TestSim | PyNMR's simulator mode: fake but realistic sweeps, with a known true P |
| ND3, d-butanol | The two target materials. Tell the program which one is in the cryostat |

## 11. Where the code lives

* Code: https://github.com/churamani2030dev/UNH-Genesis-Control/tree/feature/pynmr-v451-ai190 (folder `nmr_estimators/pynmr_peak/`)
* AI source: https://github.com/churamani2030dev/genesis_mission_phase_I (tag `v2.0.0`)
* V4 source: https://github.com/churamani2030dev/genesis_integrate (tag `v4.5.1-peak`)
* Works with UNH PyNMR (https://github.com/unhpoltarg/jlab_pynmr, branch `unh`) and UNH-Genesis-Control (https://github.com/ellie-long/UNH-Genesis-Control, branch `elong`)
* Questions: Churamani Paudel, cpaudel@nmsu.edu
