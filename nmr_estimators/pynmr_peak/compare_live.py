"""Compare a live listener CSV against the PyNMR nmr_sim truth log (nearest truth row in time); numpy only.
    python3 compare_live.py <listener_csv> <nmr_sim_truth_csv>"""
import csv, sys, numpy as np

def rows(p):
    with open(p) as fh:
        return list(csv.DictReader(l for l in fh if not l.startswith("#")))

e, t = rows(sys.argv[1]), rows(sys.argv[2])
tt = np.array([float(r["unix_time"]) for r in t]); order = np.argsort(tt); tt = tt[order]; t = [t[i] for i in order]
segs = {}
for r in e:
    x = float(r["t_recv_unix"]); i = int(np.clip(np.searchsorted(tt, x), 1, len(tt) - 1))
    tr = t[i] if abs(tt[i] - x) < abs(tt[i - 1] - x) else t[i - 1]
    Pt = 100 * float(tr["P"]); P = float(r["P_pct"]) if r["P_pct"] not in ("", "None") else None
    segs.setdefault(tr["segment"], []).append((Pt, P))
hi = []
for s, v in segs.items():
    Pt = np.array([a for a, _ in v]); err = np.array([b - a for a, b in v if b is not None])
    stat = f"bias {err.mean():+.3f}  rms {np.sqrt((err ** 2).mean()):.3f}  max {np.abs(err).max():.3f} pp" if err.size else "no P reported"
    print(f"{s:9s} n={len(v):4d} with P={err.size:4d}  P_true {Pt.min():6.2f}..{Pt.max():6.2f}  {stat}")
    hi += [(a, b) for a, b in v if abs(a) >= 5]
err = np.array([b - a for a, b in hi if b is not None])
if hi:
    print(f"|P_true|>=5%: {len(hi)} sweeps, rejected {sum(b is None for _, b in hi)}, "
          f"bias {err.mean():+.3f} rms {np.sqrt((err ** 2).mean()):.3f} max {np.abs(err).max():.3f} pp")
