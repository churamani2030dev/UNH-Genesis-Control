"""Speed check: run AI-peak and V4.5.1-peak one after the other on the same PyNMR sweeps (no Genesis, no sockets).
    python3 bench_speed.py [demo/testsim_stream.jsonl] [--material ND3|d-butanol] [--n 400]"""
import argparse, gzip, json, os, sys, time, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
a = argparse.ArgumentParser(); a.add_argument("file", nargs="?", default=os.path.join(HERE, "demo", "testsim_stream.jsonl.gz"))
a.add_argument("--material", default="ND3"); a.add_argument("--n", type=int, default=400); o = a.parse_args()
import ai_peak, v4peak
ev = []
for l in (gzip.open(o.file, "rt") if o.file.endswith(".gz") else open(o.file)):
    m = json.loads(l)
    if m.get("type") == "sweep":
        ev.append(m)
ev = ev[-o.n:]
res = {}
for name, est in (("AI-peak v2.0.0", ai_peak.AIPeak()), (f"V4.5.1-peak ({o.material})", v4peak.V4Peak(o.material))):
    for m in ev[:5]:
        est.process(m)
    t, P, T0 = [], [], time.perf_counter()
    for m in ev:
        t0 = time.perf_counter(); P.append(est.process(m).get("P")); t.append(1e3 * (time.perf_counter() - t0))
    tot = time.perf_counter() - T0; res[name] = st.median(t)
    bad = sum(p is not None and not (p == p and abs(p) < 1.5) for p in P)
    print(f"{name:28s} {len(ev)} sweeps in {tot:6.2f} s   median {st.median(t):7.2f} ms/sweep   {len(ev)/tot:7.0f} sweeps/s   P given {sum(p is not None for p in P)}, invalid {bad}", flush=True)
ai, v4 = list(res.values())
print(f"AI-peak is {v4/ai:.0f}x faster per sweep")
