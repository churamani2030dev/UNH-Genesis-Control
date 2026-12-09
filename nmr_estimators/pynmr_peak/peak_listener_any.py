"""peak_listener.py with window dispatch, for PyNMR windows from +-0.19 MHz up (UNH runs +-0.2 MHz).

Same sockets, CSVs, status.json and result streams as peak_listener.py (which is unchanged). Each sweep goes to
  half-width >= 0.30 MHz : AI-peak v2.0.1 / V4.5.1-peak.2 (unchanged files and models)
  0.19 .. 0.30 MHz       : AI-peak-n / V4.5.1-peak-n (ai_peak_narrow.py, v4peak_narrow.py, models/narrow/)
CSV rows carry version "<wide>+<narrow>" and the per-sweep path in `warnings` is not changed; see README_200kHz.md.

    python3 peak_listener_any.py --out cooldown_2026-12 --material d-butanol
"""
import multiprocessing, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import peak_listener as pl


def make_estimator(kind, material):
    if kind == "ai":
        from ai_peak_narrow import AIPeakAny
        return AIPeakAny()
    from v4peak_narrow import V4PeakAny
    return V4PeakAny(material)


def _compute(kind, material, conn):
    est = make_estimator(kind, material)
    conn.send((getattr(est, "version", ""), getattr(est, "material", "")))
    while True:
        m = conn.recv()
        if m is None:
            return
        t0 = time.perf_counter()
        try:
            r = est.process(m)
        except Exception as e:
            r = dict(P=None, warnings=[f"ERROR:{type(e).__name__}:{e}"])
            try:
                est = make_estimator(kind, material)
            except Exception:
                pass
        r["_t_est_ms"] = 1e3 * (time.perf_counter() - t0)
        conn.send(r)


class Worker(pl.Worker):
    def _spawn(self):
        ctx = multiprocessing.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_compute, args=(self.kind, self.material_arg, child), daemon=True, name=self.name)
        self.proc.start(); child.close()
        self.version, self.material = self.conn.recv()


if __name__ == "__main__":
    pl.Worker = Worker
    sys.exit(pl.main())
