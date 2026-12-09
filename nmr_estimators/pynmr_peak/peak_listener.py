"""PyNMR `neural_net` listener for multi-day cooldowns: AI-peak v2.0.0 and V4.5.1-peak on every PyNMR sweep.

PyNMR (unh branch, data_streamer.yaml destination neural_net) connects to 127.0.0.1:8780 and sends one JSON object per
CRLF line; nothing is sent back. The socket thread only reads, archives and queues; each estimator has its own worker
thread, bounded queue and compute process, so PyNMR is never slowed down and a slow
estimator never slows the other one down. Outputs (all appended, so a restart continues the same files):

  <out>/raw/pynmr_sweeps_YYYY-MM-DD.jsonl    every received line, unchanged (for recomputation)
  <out>/aipeak_YYYY-MM-DD.csv                AI-peak v2.0.0 result per sweep
  <out>/v451peak_YYYY-MM-DD.csv              V4.5.1-peak result per sweep
  <out>/status.json                          heartbeat every 10 s (counts, last sweep, backlog)
  NDJSON result streams on 127.0.0.1:8793 (AI-peak) and 8792 (V4.5.1-peak) for the Genesis overlay.
Dates are the local date of the sweep's stop time (PyNMR stop_stamp), else of arrival.

    python3 peak_listener.py --out cooldown_2026-12 --material d-butanol
"""
import argparse, csv, datetime, json, math, multiprocessing, os, queue, socket, socketserver, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

META = ["channel", "sweeps", "stop_stamp", "npts", "centfreq_mhz", "span_mhz", "cent_freq_mhz", "mod_freq_khz",
        "line_sign", "amplitude_scale", "pynmr_pol", "pynmr_area", "pynmr_cc"]
FIELDS = ["ts", "date", "estimator", "version", "material", "ok", "P_pct", "sigma_pp", "snr", "warnings",
          "line_orientation", "delta_mhz", "split_scale", "g", "phase_rad", "tilt_abs", "tilt_disp", "chi2_dof", "n_models",
          "t_est_ms", "latency_ms", "t_recv_unix", "t_done_unix", "backlog", "dropped"] + ["pynmr_" + k if not k.startswith("pynmr") else k for k in META]


def day_of(m, t_recv):
    s = m.get("stop_stamp")
    t = s if isinstance(s, (int, float)) and math.isfinite(s) and s > 1e9 else t_recv
    return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d")


class Daily:
    """Append-only file per day; reopened on date change; flushed after every write."""
    def __init__(self, out, stem, ext, header=None):
        self.out, self.stem, self.ext, self.header, self.day, self.fh, self.w = out, stem, ext, header, None, None, None

    def _open(self, day):
        if self.fh:
            self.fh.close()
        path, n = os.path.join(self.out, f"{self.stem}_{day}.{self.ext}"), 1
        while self.header and not self._header_ok(path):
            n += 1; path = os.path.join(self.out, f"{self.stem}_{day}_{n}.{self.ext}")
        self.fh = open(path, "a", newline="" if self.header else None); self.day = day
        if self.header:
            self.w = csv.DictWriter(self.fh, fieldnames=self.header, extrasaction="ignore")
            if self.fh.tell() == 0:
                self.w.writeheader()

    def _header_ok(self, path):
        """An existing file written with other columns (older listener version) is left alone; a new _2, _3 file is used."""
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            return True
        with open(path, newline="") as f:
            return next(csv.reader(f), None) == self.header

    def write(self, day, row):
        if day != self.day:
            self._open(day)
        if self.header:
            self.w.writerow(row)
        else:
            self.fh.write(row)
        self.fh.flush()


class Publisher:
    """Loopback NDJSON fan-out; slow or closed subscribers are dropped."""
    def __init__(self, port):
        self.subs, self.lock = set(), threading.Lock()
        if not port:
            self.srv = None; return
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", port)); self.srv.listen(8)
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            c, _ = self.srv.accept(); c.settimeout(0.25)
            with self.lock:
                self.subs.add(c)

    def write(self, r):
        if not self.srv:
            return
        line = (json.dumps({k: (None if isinstance(v, float) and not math.isfinite(v) else v) for k, v in r.items()}) + "\n").encode()
        with self.lock:
            subs = list(self.subs)
        for c in subs:
            try:
                c.sendall(line)
            except OSError:
                with self.lock:
                    self.subs.discard(c)
                c.close()


def make_estimator(kind, material):
    if kind == "ai":
        from ai_peak import AIPeak
        return AIPeak()
    from v4peak import V4Peak
    return V4Peak(material)


def _compute(kind, material, conn):
    """Estimator in its own process (no GIL sharing between estimators)."""
    est = make_estimator(kind, material)
    conn.send((getattr(est, "version", ""), getattr(est, "material", "")))
    while True:
        m = conn.recv()
        if m is None:
            return
        t0 = time.perf_counter()
        try:
            r = est.process(m)
        except Exception as e:   # one bad sweep must not stop a multi-day run; rebuild the estimator state
            r = dict(P=None, warnings=[f"ERROR:{type(e).__name__}:{e}"])
            try:
                est = make_estimator(kind, material)
            except Exception:
                pass
        r["_t_est_ms"] = 1e3 * (time.perf_counter() - t0)
        conn.send(r)


class Worker(threading.Thread):
    def __init__(self, name, kind, material, out, port, qmax):
        super().__init__(daemon=True, name=name)
        self.kind, self.material_arg, self.q, self.dropped, self.n, self.n_ok, self.last = kind, material, queue.Queue(qmax), 0, 0, 0, None
        self._spawn()
        self.csv = Daily(out, name, "csv", FIELDS); self.pub = Publisher(port)

    def _spawn(self):
        ctx = multiprocessing.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_compute, args=(self.kind, self.material_arg, child), daemon=True, name=self.name)
        self.proc.start(); child.close()
        self.version, self.material = self.conn.recv()

    def put(self, item):
        while True:
            try:
                self.q.put_nowait(item); return
            except queue.Full:
                try:
                    self.q.get_nowait(); self.dropped += 1
                except queue.Empty:
                    pass

    def run(self):
        while True:
            item = self.q.get()
            if item is None:
                return
            t_recv, m = item
            t0 = time.perf_counter()
            try:
                self.conn.send(m); r = self.conn.recv()
            except (EOFError, OSError) as e:   # compute process died: restart it, keep the listener running
                r = dict(P=None, warnings=[f"ERROR:worker_restart:{type(e).__name__}"])
                try:
                    self.proc.kill()
                except Exception:
                    pass
                try:
                    self._spawn()
                except Exception:
                    time.sleep(5)
            t_est = r.pop("_t_est_ms", 1e3 * (time.perf_counter() - t0))
            t_done = time.time()
            P = r.get("P"); sg = r.get("sigma")
            row = {k: v for k, v in r.items() if k in FIELDS}
            row.update(ts=m.get("ts"), date=day_of(m, t_recv), estimator=self.name, version=self.version,
                       material=self.material, ok=P is not None,
                       P_pct=None if P is None else 100 * P, sigma_pp=None if sg is None else 100 * sg,
                       warnings=";".join(r.get("warnings", [])), t_est_ms=t_est,
                       t_recv_unix=t_recv, t_done_unix=t_done, latency_ms=1e3 * (t_done - t_recv),
                       backlog=self.q.qsize(), dropped=self.dropped)
            for k in META:
                row[k if k.startswith("pynmr") else "pynmr_" + k] = m.get(k)
            self.n += 1; self.n_ok += P is not None; self.last = row
            self.csv.write(row["date"], row); self.pub.write(row)
            if self.n <= 3 or self.n % 100 == 0:
                print(f"[{self.name}] {self.n} {row['ts']} P={row['P_pct']} +- {row['sigma_pp']} %  "
                      f"{row['t_est_ms']:.0f} ms {row['warnings']}", flush=True)


class Archive(threading.Thread):
    """Raw PyNMR lines to disk, off the socket thread."""
    def __init__(self, out):
        super().__init__(daemon=True); os.makedirs(os.path.join(out, "raw"), exist_ok=True)
        self.d = Daily(os.path.join(out, "raw"), "pynmr_sweeps", "jsonl"); self.q = queue.Queue(); self.n = 0

    def run(self):
        while True:
            day, line = self.q.get()
            self.d.write(day, line if line.endswith("\n") else line + "\n"); self.n += 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--out", default=os.path.join(HERE, "runs", "cooldown"))
    ap.add_argument("--material", default="d-butanol", choices=["d-butanol", "ND3"])
    ap.add_argument("--only", default="all", choices=["all", "ai", "v4"])
    ap.add_argument("--ai-publish-port", type=int, default=8793); ap.add_argument("--v4-publish-port", type=int, default=8792)
    ap.add_argument("--queue", type=int, default=100000); ap.add_argument("--no-archive", action="store_true")
    ap.add_argument("--channel", default="", help="only sweeps whose PyNMR channel name contains this (default: all)")
    ap.add_argument("--idle-exit", type=float, default=0, help="exit N s after the last sweep once queues are empty (tests)")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    ws = []
    if a.only in ("all", "ai"):
        ws.append(Worker("aipeak", "ai", a.material, a.out, a.ai_publish_port, a.queue))
    if a.only in ("all", "v4"):
        ws.append(Worker("v451peak", "v4", a.material, a.out, a.v4_publish_port, a.queue))
    for w in ws:
        w.start()
    arc = None if a.no_archive else Archive(a.out)
    if arc:
        arc.start()
    st = dict(started=time.time(), received=0, skipped=0, last_rx=None, connections=0)

    def handle(raw):
        t = time.time()
        try:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            m = json.loads(line)
        except ValueError:
            st["skipped"] += 1; return
        if not isinstance(m, dict) or m.get("type") != "sweep":
            st["skipped"] += 1; return
        if a.channel and a.channel not in str(m.get("channel", "")):
            st["skipped"] += 1; return
        st["received"] += 1; st["last_rx"] = t
        if arc:
            arc.q.put((day_of(m, t), line))
        for w in ws:
            w.put((t, m))

    class H(socketserver.StreamRequestHandler):
        def handle(self):
            st["connections"] += 1
            print(f"[pynmr] connected from {self.client_address[0]}:{self.client_address[1]}", flush=True)
            for raw in self.rfile:
                handle(raw)
            print("[pynmr] disconnected; waiting for PyNMR to reconnect", flush=True)

    class S(socketserver.ThreadingTCPServer):
        daemon_threads = True; allow_reuse_address = True

    def heartbeat():
        while True:
            s = dict(st, now=time.time(), out=os.path.abspath(a.out), archived=arc.n if arc else None,
                     estimators={w.name: dict(n=w.n, n_ok=w.n_ok, backlog=w.q.qsize(), dropped=w.dropped,
                                              last_ts=(w.last or {}).get("ts"), last_P_pct=(w.last or {}).get("P_pct"))
                                 for w in ws})
            tmp = os.path.join(a.out, "status.json.tmp")
            with open(tmp, "w") as fh:
                json.dump(s, fh, indent=1)
            os.replace(tmp, os.path.join(a.out, "status.json"))
            time.sleep(10)
    threading.Thread(target=heartbeat, daemon=True).start()

    with S((a.host, a.port), H) as srv:
        print(f"[pynmr] listening on {a.host}:{a.port}; AI-peak -> {a.ai_publish_port}, V4.5.1-peak -> {a.v4_publish_port}; "
              f"writing {os.path.abspath(a.out)}", flush=True)
        if a.idle_exit:
            def watchdog():
                while True:
                    time.sleep(0.5)
                    busy = any(w.q.qsize() for w in ws) or (arc and arc.q.qsize())
                    if st["last_rx"] and time.time() - st["last_rx"] > a.idle_exit and not busy:
                        time.sleep(1); srv.shutdown(); return
            threading.Thread(target=watchdog, daemon=True).start()
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    for w in ws:
        print(f"[{w.name}] processed {w.n} ({w.n_ok} with P), dropped {w.dropped}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
