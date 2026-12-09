"""Plot a live run: estimator P (AI-peak / V4.5.1-peak CSVs) vs the PyNMR nmr_sim truth log.
    python3 plot_live.py OUT_DIR TRUTH_CSV PNG"""
import csv, glob, os, sys, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

def rows(p):
    with open(p) as fh:
        return list(csv.DictReader(l for l in fh if not l.startswith("#")))

out, truth, png = sys.argv[1:4]
t = rows(truth); tt = np.array([float(r["unix_time"]) for r in t]); o = np.argsort(tt); tt = tt[o]
tP = 100 * np.array([float(t[i]["P"]) for i in o]); t0 = tt[0]
seg = np.array([t[i]["segment"] for i in o])
fig, ax = plt.subplots(3, 1, figsize=(11, 11), gridspec_kw=dict(height_ratios=[3, 2, 2]))
ax[0].plot((tt - t0) / 60, tP, "k-", lw=1.5, label="truth (nmr_sim)")
stats = []
for name, col, lab in (("aipeak", "tab:green", "AI-peak(-n)"), ("v451peak", "tab:orange", "V4.5.1-peak(-n)")):
    fs = sorted(glob.glob(os.path.join(out, name + "_*.csv")))
    if not fs: continue
    e = [r for f in fs for r in rows(f)]
    x = np.array([float(r["t_recv_unix"]) for r in e])
    P = np.array([float(r["P_pct"]) if r["P_pct"] not in ("", "None") else np.nan for r in e])
    s = np.array([float(r["sigma_pp"]) if r["sigma_pp"] not in ("", "None") else np.nan for r in e])
    Pt = np.interp(x, tt, tP); m = (x - t0) / 60
    bl = seg[np.clip(np.searchsorted(tt, x), 0, len(tt) - 1)] == "baseline"; ok = np.isfinite(P); err = P - Pt
    ax[0].errorbar(m[ok], P[ok], s[ok], fmt=".", ms=3, color=col, alpha=.6, lw=.5, label=lab)
    ax[0].plot(m[~ok], np.zeros((~ok).sum()), "x", color=col, ms=3, alpha=.5)
    ax[1].plot(m[ok], err[ok], ".", ms=3, color=col, label=lab)
    ax[2].errorbar(Pt[ok], err[ok], s[ok], fmt=".", ms=3, color=col, alpha=.5, lw=.5, label=lab)
    hi = np.abs(Pt) >= 5; g = hi & ok
    stats.append(f"{lab}: |P|>=5%: n={hi.sum()} rejected={int((hi & ~ok).sum())} bias={err[g].mean():+.2f} "
                 f"rms={np.sqrt((err[g] ** 2).mean()):.2f} max={np.abs(err[g]).max():.2f} pp; "
                 f"baseline (line out of window): P reported on {int((ok & bl).sum())}/{int(bl.sum())}")
ax[0].set(ylabel="P (%)", title="Live PyNMR TestSim, d-butanol, window +-200 kHz  (x at 0 = sweep rejected, no P)")
ax[1].set(xlabel="time (min)", ylabel="P - P_true (pp)"); ax[1].axhline(0, color="k", lw=.5)
ax[2].set(xlabel="P_true (%)", ylabel="P - P_true (pp)"); ax[2].axhline(0, color="k", lw=.5)
for a in ax: a.grid(alpha=.3); a.legend(loc="best", fontsize=8)
ax[1].set_ylim(-5, 5); ax[2].set_ylim(-5, 5)
fig.text(0.01, 0.005, "\n".join(stats), fontsize=8, family="monospace")
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(png, dpi=110)
print("\n".join(stats)); print("wrote", png)
