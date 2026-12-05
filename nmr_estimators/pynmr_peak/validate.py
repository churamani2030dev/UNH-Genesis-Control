"""Known-P validation on nmr_sim streams (val/*.jsonl): per-event CSV + summary per scenario and estimator.
Only sweeps with the line in the window and P_true >= 0.05 or <= -0.05 enter the accuracy summary
(the shape method cannot resolve TE-level P; those are reported separately as 'lowP')."""
import sys, json, glob, os, time, csv, numpy as np, multiprocessing as mp

def run(args):
    path, est_name = args
    import v4peak, ai_peak
    mat = "ND3" if "nd3" in os.path.basename(path) else "d-butanol"
    est = v4peak.V4Peak(mat) if est_name == "v451peak" else ai_peak.AIPeak()
    rows = []
    for l in open(path):
        m = json.loads(l); tr = m["_truth"]
        t = time.perf_counter(); o = est.process(m); dt = 1e3 * (time.perf_counter() - t)
        rows.append(dict(scenario=os.path.basename(path)[:-6], est=est_name, ts=m["ts"], segment=tr["segment"],
                         P_true=tr["P"], P=o["P"], sigma=o["sigma"], snr=o.get("snr"), ms=dt, warnings=";".join(o["warnings"])))
    return rows

if __name__ == "__main__":
    ests = sys.argv[1].split(","); out = sys.argv[2]
    files = sorted(glob.glob("val/*.jsonl"))
    with mp.Pool(min(12, len(files) * len(ests))) as p:
        R = p.map(run, [(f, e) for e in ests for f in files])
    rows = [r for rr in R for r in rr]
    with open(out + "_events.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    S = []
    for sc in sorted({r["scenario"] for r in rows}):
        for e in ests:
            rr = [r for r in rows if r["scenario"] == sc and r["est"] == e and r["segment"] != "baseline"]
            hi = [r for r in rr if abs(r["P_true"]) >= 0.05 and r["P"] is not None]
            err = np.array([r["P"] - r["P_true"] for r in hi]); sg = np.array([r["sigma"] or np.nan for r in hi])
            S.append(dict(scenario=sc, est=e, n=len(hi), n_fail=sum(r["P"] is None for r in rr if abs(r["P_true"]) >= 0.05),
                          bias_pp=100 * err.mean(), rms_pp=100 * np.sqrt((err ** 2).mean()), sd_pp=100 * err.std(),
                          med_sigma_pp=100 * np.nanmedian(sg), pull_sd=float(np.nanstd(err / sg)),
                          max_abs_pp=100 * np.abs(err).max(), ms=np.median([r["ms"] for r in rr])))
    with open(out + "_summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(S[0])); w.writeheader(); w.writerows(S)
    for s in S:
        print("{scenario:18s} {est:9s} n={n:4d} fail={n_fail:3d} bias={bias_pp:+7.3f} rms={rms_pp:6.3f} sd={sd_pp:6.3f} "
              "sig={med_sigma_pp:6.3f} pull={pull_sd:5.2f} max={max_abs_pp:6.3f} pp  {ms:5.1f} ms".format(**s))
