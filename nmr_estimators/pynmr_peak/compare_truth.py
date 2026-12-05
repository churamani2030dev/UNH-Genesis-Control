"""Compare listener CSVs with the PyNMR nmr_sim truth log (TestSim only; real runs have no truth).
    python3 compare_truth.py RUN_DIR /path/to/jlab_pynmr/log/nmr_sim_truth_<UTC>.csv [--plot out.png]
Truth P per sweep = mean truth P over the chunks with wall time in (previous stop, this stop]."""
import argparse, csv, glob, os, numpy as np
a = argparse.ArgumentParser(); a.add_argument("run"); a.add_argument("truth"); a.add_argument("--plot")
o = a.parse_args()
T = np.array([[float(r[0]), float(r[3])] for r in csv.reader(l for l in open(o.truth) if not l.startswith("#"))
              if r and r[0][0].isdigit()])
seg = [r[2] for r in csv.reader(l for l in open(o.truth) if not l.startswith("#")) if r and r[0][0].isdigit()]
res = {}
for e in ("aipeak", "v451peak"):
    rows = [r for f in sorted(glob.glob(os.path.join(o.run, f"{e}_*.csv"))) for r in csv.DictReader(open(f))]
    rows = [r for r in rows if r["pynmr_stop_stamp"]]
    st = np.array([float(r["pynmr_stop_stamp"]) for r in rows]); out = []
    for i, r in enumerate(rows):
        lo = st[i - 1] if i else st[i] - 1
        m = (T[:, 0] > lo) & (T[:, 0] <= st[i] + 1e-3)
        if not m.any() or not r["P_pct"]:
            continue
        out.append((st[i], float(r["P_pct"]), 100 * T[m, 1].mean(), float(r["sigma_pp"] or "nan")))
    x = np.array(out); res[e] = x
    if not len(x):
        print(e, "no matched sweeps"); continue
    hi = np.abs(x[:, 2]) >= 5
    d = x[hi, 1] - x[hi, 2]
    print(f"{e:9s} rows {len(rows)}  with P {len(x)}  P_true>=5%: n={hi.sum()} bias {d.mean():+.3f} rms {np.sqrt((d**2).mean()):.3f} "
          f"max {np.abs(d).max():.3f} pp  pull sd {np.std(d / x[hi, 3]):.2f}")
if o.plot:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    t0 = T[0, 0]
    ax[0].plot((T[:, 0] - t0) / 60, 100 * T[:, 1], "k-", lw=1, label="nmr_sim truth")
    for e, c in (("aipeak", "tab:green"), ("v451peak", "tab:orange")):
        x = res.get(e)
        if x is not None and len(x):
            lab = "AI-peak v2.0.0" if e == "aipeak" else "V4.5.1-peak"
            ax[0].plot((x[:, 0] - t0) / 60, x[:, 1], ".", ms=3, color=c, label=lab)
            ax[1].plot((x[:, 0] - t0) / 60, x[:, 1] - x[:, 2], ".", ms=3, color=c, label=lab)
    ax[0].set_ylabel("P (%)"); ax[0].legend(); ax[1].set_ylabel("estimate - truth (pp)"); ax[1].set_ylim(-3, 3)
    ax[1].axhline(0, color="k", lw=0.5); ax[1].set_xlabel("wall minutes since PyNMR start (TestSim, speed 60)")
    ax[0].set_title("Real PyNMR app (unh, TestSim) -> neural_net 8780 -> peak listener")
    fig.tight_layout(); fig.savefig(o.plot, dpi=110); print("plot", o.plot)
