"""Standalone live display for AI-peak v2.0.0 and V4.5.1-peak, separate from Genesis (Genesis is not touched).
Read-only: subscribes to the listener's result streams (AI-peak 8793, V4.5.1-peak 8792) and, with --out, loads the
existing daily CSVs first so a restart keeps the history. Error bars are +-1 sigma_pp.
    python estimator_gui.py --out ~/cooldown_data"""
import argparse, collections, csv, glob, json, os, socket, sys, threading, time
import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

EST = [("AI-peak v2.0.0", 8793, "#39ff6a", "aipeak"), ("V4.5.1-peak", 8792, "#ffe14d", "v451peak")]
MAXPTS = 500000
HINT = {"WINDOW_TOO_NARROW": "PyNMR sweep too narrow: set modulation to 400 kHz in PyNMR (needs at least 300 kHz)",
        "NO_LINE": "no NMR line above the noise yet (normal before the target polarizes)",
        "ZERO_SIGNAL": "sweep is flat (no signal)", "BAD_ARRAYS": "sweep arrays unreadable"}


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _row(r):
    """result row (stream or CSV) -> (t_unix, P_pct or None, sigma_pp or None, warnings, ts)"""
    t = _num(r.get("t_recv_unix")) or _num(r.get("t_done_unix")) or time.time()
    ok = str(r.get("ok", True)).lower() not in ("false", "0", "")
    p = _num(r.get("P_pct")) if ok else None
    return t, p, _num(r.get("sigma_pp")) if p is not None else None, r.get("warnings") or "", r.get("ts")


class Est:
    def __init__(self, name, port, color, prefix):
        self.name, self.port, self.color, self.prefix = name, port, color, prefix
        self.rows = collections.deque(maxlen=MAXPTS); self.lock = threading.Lock()
        self.connected = False; self.n = 0; self.n_ok = 0

    def add(self, row):
        with self.lock:
            self.rows.append(row); self.n += 1; self.n_ok += row[1] is not None

    def load_csv(self, out, days):
        files = sorted(glob.glob(os.path.join(out, f"{self.prefix}_*.csv")))[-days:] if days > 0 else []
        for f in files:
            try:
                with open(f, newline="") as fh:
                    for r in csv.DictReader(fh):
                        self.add(_row(r))
            except OSError:
                pass

    def read(self):
        while True:
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=2) as s:
                    s.settimeout(None); self.connected = True
                    for line in s.makefile("rb"):
                        try:
                            self.add(_row(json.loads(line)))
                        except ValueError:
                            continue
            except OSError:
                pass
            self.connected = False
            time.sleep(1)


class Window(QtWidgets.QMainWindow):
    def __init__(self, ests, out):
        super().__init__()
        self.ests, self.out = ests, out
        self.setWindowTitle("NMR estimators: AI-peak v2.0.0 and V4.5.1-peak (separate from Genesis)")
        pg.setConfigOptions(antialias=True, background="#101418", foreground="#c8d0d8")
        cw = QtWidgets.QWidget(); self.setCentralWidget(cw); h = QtWidgets.QHBoxLayout(cw)

        sw = QtWidgets.QWidget(); sw.setFixedWidth(380); side = QtWidgets.QVBoxLayout(sw); h.addWidget(sw, 0)
        self.alert = QtWidgets.QLabel(""); self.alert.setWordWrap(True)
        self.alert.setStyleSheet("color:#ff6b6b; font-size:11pt; font-weight:bold;"); side.addWidget(self.alert)
        self.lab = {}
        for e in ests:
            nm = QtWidgets.QLabel(f"P ({e.name})"); nm.setStyleSheet("color:#9aa4ae; font-size:11pt;"); nm.setWordWrap(True)
            val = QtWidgets.QLabel("--"); val.setStyleSheet(f"color:{e.color}; font-size:26pt; font-weight:bold;")
            info = QtWidgets.QLabel(""); info.setStyleSheet("color:#9aa4ae; font-size:9pt;"); info.setWordWrap(True)
            for w in (nm, val, info):
                w.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse); side.addWidget(w)
            side.addSpacing(10); self.lab[e.name] = (val, info)
        self.status = QtWidgets.QLabel(""); self.status.setStyleSheet("color:#9aa4ae; font-size:9pt;"); self.status.setWordWrap(True)
        side.addWidget(self.status)
        row = QtWidgets.QHBoxLayout(); row.addWidget(QtWidgets.QLabel("show last"))
        self.hours = QtWidgets.QDoubleSpinBox(); self.hours.setRange(0, 24 * 60); self.hours.setDecimals(1)
        self.hours.setValue(0); self.hours.setSuffix(" h"); self.hours.setSpecialValueText("all")
        row.addWidget(self.hours); side.addLayout(row)
        self.follow = QtWidgets.QCheckBox("auto-range"); self.follow.setChecked(True); side.addWidget(self.follow)
        note = QtWidgets.QLabel("error bars: \u00b11 \u03c3 (sigma_pp)\nmonitor values; not TE-validated")
        note.setStyleSheet("color:#6c7680; font-size:9pt;"); note.setWordWrap(True); side.addWidget(note)
        side.addStretch(1)

        glw = pg.GraphicsLayoutWidget(); h.addWidget(glw, 1)
        self.pP = glw.addPlot(row=0, col=0, axisItems={"bottom": pg.DateAxisItem()})
        self.pP.setLabel("left", "polarization", units="%"); self.pP.showGrid(x=True, y=True, alpha=0.2)
        self.pP.addLegend(offset=(10, 10)); self.pP.getAxis("left").enableAutoSIPrefix(False)
        self.pD = glw.addPlot(row=1, col=0, axisItems={"bottom": pg.DateAxisItem()})
        self.pD.setLabel("left", "AI \u2212 V4", units="pp"); self.pD.setXLink(self.pP)
        self.pD.showGrid(x=True, y=True, alpha=0.2); self.pD.getAxis("left").enableAutoSIPrefix(False)
        self.pD.setLabel("bottom", "time"); self.pD.addLine(y=0, pen=pg.mkPen("#6c7680", style=QtCore.Qt.DashLine))
        glw.ci.layout.setRowStretchFactor(0, 3); glw.ci.layout.setRowStretchFactor(1, 1)
        self.err, self.sc = {}, {}
        for e in ests:
            self.err[e.name] = pg.ErrorBarItem(x=np.zeros(0), y=np.zeros(0), height=np.zeros(0), beam=0,
                                               pen=pg.mkPen(e.color, width=1))
            self.pP.addItem(self.err[e.name])
            self.sc[e.name] = self.pP.plot(pen=None, symbol="o", symbolSize=4, symbolBrush=e.color, symbolPen=None, name=e.name)
        self.diff = self.pD.plot(pen=None, symbol="o", symbolSize=3, symbolBrush="#8fb8ff", symbolPen=None)
        self.resize(1400, 850)
        self.timer = QtCore.QTimer(self); self.timer.timeout.connect(self.redraw); self.timer.start(1000)

    def redraw(self):
        try:
            tmin = time.time() - 3600 * self.hours.value() if self.hours.value() > 0 else -np.inf
            byts = {}
            for e in self.ests:
                with e.lock:
                    rows = list(e.rows); n, n_ok, conn = e.n, e.n_ok, e.connected
                good = [r for r in rows if r[1] is not None and r[0] >= tmin]
                if good:
                    x = np.array([r[0] for r in good]); y = np.array([r[1] for r in good])
                    hgt = np.array([2 * r[2] if r[2] is not None else 0.0 for r in good])
                    self.sc[e.name].setData(x, y); self.err[e.name].setData(x=x, y=y, height=hgt)
                else:
                    self.sc[e.name].setData([], []); self.err[e.name].setData(x=np.zeros(0), y=np.zeros(0), height=np.zeros(0))
                byts[e.name] = {r[4]: (r[0], r[1]) for r in good if r[4] is not None}
                val, info = self.lab[e.name]
                if rows:
                    t, p, s, w, ts = rows[-1]
                    val.setText("--" if p is None else f"{p:.2f}" + ("" if s is None else
                                f"<span style='font-size:16pt;'><br>\u00b1 {s:.2f} %</span>"))
                    age = time.time() - t
                    info.setText(f"last sweep {ts}  ({age:.0f} s ago)\n{n_ok} valid / {n} sweeps"
                                 + (f"\nwarnings: {w}" if w else "") + ("" if conn else "\nNOT CONNECTED to listener"))
                else:
                    info.setText("waiting for sweeps" + ("" if conn else "\nNOT CONNECTED to listener (start Terminal 1)"))
            a, b = (byts.get(e.name, {}) for e in self.ests)
            common = [k for k in a if k in b]
            if common:
                d = sorted((a[k][0], a[k][1] - b[k][1]) for k in common)
                self.diff.setData(np.array([q[0] for q in d]), np.array([q[1] for q in d]))
            else:
                self.diff.setData([], [])
            if self.follow.isChecked():
                self.pP.enableAutoRange(); self.pD.enableAutoRange()
            st = self._read_status()
            self.status.setText(self._status(st))
            msg = self._why_no_p(st)
            self.alert.setText(msg)
            self.pP.setTitle(msg if msg and not any(byts.values()) else None, color="#ff6b6b")
        except Exception as ex:
            self.status.setText(f"display error: {ex}")

    def _read_status(self):
        if not self.out:
            return None
        try:
            with open(os.path.join(self.out, "status.json")) as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return None

    def _why_no_p(self, st):
        """plain-language reason why no P is shown right now ("" when the latest sweeps give P)"""
        if not any(e.connected for e in self.ests):
            return "NOT CONNECTED to the estimators: start Terminal 1 (run_cooldown.sh)"
        if st is not None and not st.get("connections"):
            return "PyNMR is not sending sweeps to the estimators: start PyNMR (Terminal 3), click Lock, then Run"
        if st is not None and st.get("last_rx") and time.time() - st["last_rx"] > 120:
            return f"no sweep from PyNMR for {(time.time() - st['last_rx']) / 60:.0f} min: is PyNMR running (Run pressed)?"
        last = [e.rows[-1] for e in self.ests if e.rows]
        if not last or any(r[1] is not None for r in last):
            return ""
        w = [x for x in (last[0][3] or "").split(";") if x]
        why = next((HINT[x] for x in w if x in HINT), ", ".join(w) or "estimators returned no P")
        return "no P: " + why

    def _status(self, s):
        if not self.out:
            return ""
        if s is None:
            return f"no status.json in {self.out}"
        lr = s.get("last_rx")
        return (f"listener: {s.get('received', 0)} sweeps received, {s.get('connections', 0)} PyNMR connection(s)\n"
                + (f"last sweep {time.time() - lr:.0f} s ago" if lr else "no sweep yet") + f"\n{self.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="", help="listener output folder (loads its daily CSVs and status.json)")
    ap.add_argument("--days", type=int, default=3, help="days of CSV history to load at start (0 = none)")
    a = ap.parse_args()
    out = os.path.abspath(os.path.expanduser(a.out)) if a.out else ""
    ests = [Est(*e) for e in EST]
    for e in ests:
        if out:
            e.load_csv(out, a.days)
        threading.Thread(target=e.read, daemon=True).start()
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    w = Window(ests, out); w.showMaximized()
    print(f"[estimators] display started (AI-peak 8793, V4.5.1-peak 8792){'; history from ' + out if out else ''}", flush=True)
    return app.exec() if hasattr(app, "exec") else app.exec_()


if __name__ == "__main__":
    sys.exit(main())
