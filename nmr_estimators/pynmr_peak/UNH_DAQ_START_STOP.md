# UNH DAQ: AI and V4.5.1 at ±200 kHz (d-butanol), all commands from the start

For the UNH DAQ computer. Type each block in the **WSL terminal where PyNMR runs**, one line at a time.
AI and V4.5.1 get the sweeps straight from PyNMR (127.0.0.1:8780) and show P ± uncertainty in their own window.
They do not need Genesis or the online fit. Nothing in PyNMR or Genesis has to change.

## Step 0. Stop the old ±400 kHz estimators (first time only)

```bash
conda activate pynmr312
bash ~/pynmr_peak/stop_estimators.sh
```

They use the same ports and `~/cooldown_data`; while they run, the new start script says "already running" and does
not start the ±200 kHz version. Leave PyNMR open if it is taking data.

## Step 1. Get the ±200 kHz estimators (first time only)

```bash
conda activate pynmr312
cd ~
git clone -b pynmr-peak-200khz-dbutanol https://github.com/churamani2030dev/genesis_mission_estimators.git
cd ~/genesis_mission_estimators
python -m pytest -q tests
```

Expect `11 passed`. Later updates: `cd ~/genesis_mission_estimators && git pull`.

## Step 2. Start the estimators and the window

```bash
conda activate pynmr312
cd ~
bash ~/genesis_mission_estimators/start_estimators_any.sh --material d-butanol
```

Wait for `Estimators running`. The window opens by itself. You may close this terminal; the estimators keep running,
save every sweep, and restart themselves if they crash. Running this twice is safe (it reopens only a closed window).

## Step 3. PyNMR (skip if it is already open and on Run)

```bash
conda activate pynmr312
cd $(dirname $(find ~ -maxdepth 4 -name pynmr_main.py | head -1))
python pynmr_main.py -p Deuteron
```

In PyNMR, on the Run tab:
1. Set Half-width ± (kHz) to **200** and click **Apply Window**.
2. Click **Lock**, then **Run**.

PyNMR brings back its last setting at start, so check the 200 kHz after every PyNMR restart.
(400 kHz also works: windows of ±300 kHz or wider use the original estimators unchanged.)

## Step 4. Check (any time)

```bash
conda activate pynmr312
bash ~/genesis_mission_estimators/status_estimators_any.sh
```

Shows whether the estimators run, whether PyNMR is sending, and the latest AI and V4.5.1 P ± uncertainty.
Before the target polarizes it says no polarization signal yet; that is normal.

## Step 5. Stop (end of cooldown only)

```bash
conda activate pynmr312
bash ~/genesis_mission_estimators/stop_estimators_any.sh
```

Closes the window and stops the estimators. Saved files are kept. PyNMR and Genesis are not touched.
To close only the window: `bash ~/genesis_mission_estimators/stop_estimators_any.sh --window-only`

## After a computer restart

Repeat only Step 2 and Step 3.

## Where the results are

`~/cooldown_data`: `aipeak_DATE.csv` and `v451peak_DATE.csv` (columns `P_pct`, `sigma_pp`; one row per PyNMR event,
new file each day). `pynmr_mod_freq_khz` under 300 means the ±200 kHz estimators were used. The error bar is the ±1σ
statistical uncertainty, not the full calibration uncertainty. Below about 10 % P, use V4.5.1 as the reference.

## If something is wrong

Send the output of Step 4 and of `tail -30 ~/cooldown_data/listener.log` to Churamani Paudel, then do Step 5 and Step 2 once.

## Ports

| Port | What |
|---|---|
| 8780 | PyNMR → estimators (input) |
| 8793 | AI results (window, Genesis overlay) |
| 8792 | V4.5.1 results (window, Genesis overlay) |
