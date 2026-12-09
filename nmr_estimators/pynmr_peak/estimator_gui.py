"""Standalone live display of AI and V4.5.1 polarization (P +- uncertainty), separate from Genesis and its online fit.
Read-only: subscribes to the listener's result streams (AI-peak 8793, V4.5.1-peak 8792) and, with --out, loads the
existing daily CSVs first so a restart keeps the history. Error bars are +-1 sigma_pp.
    python estimator_gui.py --out ~/cooldown_data"""
import argparse, collections, csv, glob, json, os, socket, sys, threading, time
import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

EST = [("AI", 8793, "#39ff6a", "aipeak"), ("V4.5.1", 8792, "#ffe14d", "v451peak")]
MAXPTS = 500000
SPANS = [("last 1 hour", 1), ("last 6 hours", 6), ("last 24 hours", 24), ("everything", 0)]
RED, GREEN, GREY = "#ff6b6b", "#39ff6a", "#9aa4ae"
HINT = {"WINDOW_TOO_NARROW": "Sweep range too narrow. In PyNMR (Run tab) set Half-width to 400 kHz and click Apply Window.",
        "NO_LINE": "No polarization signal in the sweeps yet. Values appear once the target polarizes.",
        "ZERO_SIGNAL": "The NMR sweeps are flat (no signal).", "BAD_ARRAYS": "The NMR sweeps could not be read.",
        "AI_REJECTED": "The latest sweep does not look like a deuteron NMR line, so no value is shown.",
        "FIT_REJECTED": "The latest sweep does not look like a deuteron NMR line, so no value is shown."}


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
        self.rows = collections.deque(maxlen=MAXPTS); self.lock = threading.Lock(); self.connected = False

    def add(self, row):
        with self.lock:
            self.rows.append(row)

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
        self.setWindowTitle("NMR polarization: AI and V4.5.1")
        self.setStyleSheet("QMainWindow, QWidget { background:#101418; color:#c8d0d8; }"
                           "QComboBox, QPushButton { background:#1c232a; border:1px solid #3a444e; padding:4px 10px; font-size:12pt; }")
        pg.setConfigOptions(antialias=True, background="#101418", foreground="#c8d0d8")
        cw = QtWidgets.QWidget(); self.setCentralWidget(cw); v = QtWidgets.QVBoxLayout(cw)

        cards = QtWidgets.QHBoxLayout(); v.addLayout(cards); self.lab = {}
        for e in ests:
            box = QtWidgets.QFrame(); box.setStyleSheet("QFrame { background:#161c22; border-radius:8px; }")
            b = QtWidgets.QVBoxLayout(box)
            nm = QtWidgets.QLabel(e.name); nm.setStyleSheet(f"color:{e.color}; font-size:20pt; font-weight:bold; background:transparent;")
            val = QtWidgets.QLabel("\u2014"); val.setStyleSheet(f"color:{e.color}; font-size:44pt; font-weight:bold; background:transparent;")
            age = QtWidgets.QLabel(""); age.setStyleSheet(f"color:{GREY}; font-size:12pt; background:transparent;")
            for w in (nm, val, age):
                w.setAlignment(QtCore.Qt.AlignCenter); w.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse); b.addWidget(w)
            cards.addWidget(box, 1); self.lab[e.name] = (val, age)

        self.msg = QtWidgets.QLabel(""); self.msg.setAlignment(QtCore.Qt.AlignCenter); self.msg.setWordWrap(True)
        v.addWidget(self.msg)

        bar = QtWidgets.QHBoxLayout(); v.addLayout(bar)
        bar.addWidget(QtWidgets.QLabel("Show:")); self.span = QtWidgets.QComboBox()
        for name, _ in SPANS:
            self.span.addItem(name)
        self.span.setCurrentIndex(len(SPANS) - 1); self.span.currentIndexChanged.connect(self.reset_view); bar.addWidget(self.span)
        rb = QtWidgets.QPushButton("Reset zoom"); rb.clicked.connect(self.reset_view); bar.addWidget(rb)
        bar.addStretch(1)
        note = QtWidgets.QLabel("bars show \u00b1 uncertainty"); note.setStyleSheet(f"color:{GREY}; font-size:11pt;"); bar.addWidget(note)

        self.pw = pg.PlotWidget(axisItems={"bottom": pg.DateAxisItem()}); v.addWidget(self.pw, 1)
        self.pP = self.pw.getPlotItem()
        self.pP.setLabel("left", "Polarization", units="%"); self.pP.setLabel("bottom", "Time")
        self.pP.getAxis("left").enableAutoSIPrefix(False); self.pP.showGrid(x=True, y=True, alpha=0.2)
        self.pP.addLegend(offset=(10, 10), labelTextSize="12pt")
        self.err, self.sc = {}, {}
        for e in ests:
            self.err[e.name] = pg.ErrorBarItem(x=np.zeros(0), y=np.zeros(0), height=np.zeros(0), beam=0, pen=pg.mkPen(e.color, width=1))
            self.pP.addItem(self.err[e.name])
            self.sc[e.name] = self.pP.plot(pen=None, symbol="o", symbolSize=5, symbolBrush=e.color, symbolPen=None, name=e.name)
        self.resize(1400, 900)
        self.timer = QtCore.QTimer(self); self.timer.timeout.connect(self.redraw); self.timer.start(1000)

    def reset_view(self, *_):
        self.pP.enableAutoRange(); self.redraw()

    def redraw(self):
        try:
            hrs = SPANS[self.span.currentIndex()][1]
            tmin = time.time() - 3600 * hrs if hrs else -np.inf
            for e in self.ests:
                with e.lock:
                    rows = list(e.rows)
                good = [r for r in rows if r[1] is not None and r[0] >= tmin]
                x = np.array([r[0] for r in good]); y = np.array([r[1] for r in good])
                hgt = np.array([2 * r[2] if r[2] is not None else 0.0 for r in good])
                self.sc[e.name].setData(x, y); self.err[e.name].setData(x=x, y=y, height=hgt)
                val, age = self.lab[e.name]
                last = rows[-1] if rows else None
                if last and last[1] is not None:
                    val.setText(f"{last[1]:.2f} \u00b1 {last[2]:.2f} %" if last[2] is not None else f"{last[1]:.2f} %")
                else:
                    val.setText("\u2014")
                age.setText(f"updated {self._ago(time.time() - last[0])}" if last else "no sweeps yet")
            text, color = self._message()
            self.msg.setText(text); self.msg.setStyleSheet(f"color:{color}; font-size:15pt; font-weight:bold;")
        except Exception as ex:
            self.msg.setText(f"display error: {ex}")

    @staticmethod
    def _ago(s):
        return f"{s:.0f} s ago" if s < 120 else f"{s / 60:.0f} min ago" if s < 7200 else f"{s / 3600:.1f} h ago"

    def _read_status(self):
        if not self.out:
            return None
        try:
            with open(os.path.join(self.out, "status.json")) as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return None

    def _message(self):
        """(one plain sentence on what the window is showing, colour)"""
        if not any(e.connected for e in self.ests):
            return "The AI and V4.5.1 estimators are not running. Start them first (Terminal 1).", RED
        st = self._read_status()
        if st is not None and not st.get("connections"):
            return "Waiting for NMR sweeps from PyNMR (in PyNMR click Lock, then Run).", GREY
        lr = st.get("last_rx") if st else None
        if lr and time.time() - lr > 120:
            return f"No new NMR sweep for {self._ago(time.time() - lr)[:-4]}. Check that PyNMR is running.", RED
        last = [e.rows[-1] for e in self.ests if e.rows]
        if not last:
            return "Waiting for the first NMR sweep.", GREY
        if any(r[1] is not None for r in last):
            return "Live", GREEN
        w = [x.split(":")[0] for x in (last[0][3] or "").split(";") if x]
        text = next((HINT[x] for x in w if x in HINT), "No polarization value for the latest sweep.")
        return text, GREY if "NO_LINE" in w else RED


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
    print(f"[estimators] display started (AI 8793, V4.5.1 8792){'; history from ' + out if out else ''}", flush=True)
    return app.exec() if hasattr(app, "exec") else app.exec_()


if __name__ == "__main__":
    sys.exit(main())
