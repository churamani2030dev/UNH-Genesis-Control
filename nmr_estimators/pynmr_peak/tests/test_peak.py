"""Shell-level checks: python3 -m pytest -q tests   (needs a val/ or the bundled tests/fixture_sweeps.jsonl)."""
import json, os, socket, subprocess, sys, time, glob
import numpy as np, pytest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import peak_common as pc, v4peak, ai_peak

FIX = os.path.join(HERE, "tests", "fixture_sweeps.jsonl")
EV = [json.loads(l) for l in open(FIX)]


@pytest.fixture(scope="module")
def ests():
    return ai_peak.AIPeak(), v4peak.V4Peak("ND3")


def flipped(m):
    m = dict(m)
    for k in ("basesub", "baseline_sub", "fitsub", "raw"):
        m[k] = [-v for v in m[k]]
    return m


def test_known_P_and_orientation(ests):
    for m in EV:
        P = m["_truth"]["P"]
        for e in ests:
            for mm in (m, flipped(m)):
                o = e.process(mm)
                if abs(P) < 0.05:
                    continue
                assert o["P"] is not None and abs(o["P"] - P) < 0.015, (e.name if hasattr(e, "name") else e, P, o)


def test_no_line_and_bad_input(ests):
    m = dict(EV[0]); rng = np.random.default_rng(0)
    m["basesub"] = m["baseline_sub"] = m["fitsub"] = list(1e-4 * rng.standard_normal(len(m["freqs_mhz"])))
    for e in ests:
        assert "NO_LINE" in e.process(m)["warnings"] and e.process(m)["P"] is None
        bad = dict(m, basesub=[1.0] * 10, baseline_sub=[1.0] * 10)
        assert e.process(bad)["P"] is None
        narrow = dict(EV[-1], freqs_mhz=list(np.linspace(32.6, 32.8, 512)))
        assert "WINDOW_TOO_NARROW" in e.process(narrow)["warnings"]


def test_non_deuteron_features_rejected(ests):
    m = dict(EV[0]); rng = np.random.default_rng(0)
    f = np.asarray(m["freqs_mhz"]); fc = 0.5 * (f[0] + f[-1])
    n_false = 0
    for i in range(10):
        noise = 1e-4 * rng.standard_normal(len(f))
        step = 3e-3 * np.tanh((f - fc - rng.uniform(-0.1, 0.1)) / 0.005)
        spike = np.zeros_like(f); spike[rng.integers(200, 312, 3)] = 1e-2
        for add in (step, spike):
            mm = dict(m, basesub=list(noise + add), baseline_sub=list(noise + add))
            n_false += sum(e.process(mm)["P"] is not None for e in ests)
    assert n_false <= 2, n_false


def test_listener_roundtrip(tmp_path):
    port = 18780
    p = subprocess.Popen([sys.executable, "-W", "ignore", os.path.join(HERE, "peak_listener.py"), "--port", str(port),
                          "--ai-publish-port", "0", "--v4-publish-port", "0", "--material", "ND3",
                          "--out", str(tmp_path), "--idle-exit", "3"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(120):
        try:
            s = socket.create_connection(("127.0.0.1", port)); break
        except OSError:
            time.sleep(0.5)
    for i, m in enumerate(EV):
        if i == len(EV) // 2:
            s.close(); time.sleep(0.5); s = socket.create_connection(("127.0.0.1", port))
        m = {k: v for k, v in m.items() if k != "_truth"}
        s.sendall((json.dumps(m) + "\r\n").encode())
    s.sendall(b"not json\r\n"); s.close()
    p.wait(120)
    st = json.load(open(tmp_path / "status.json")) if (tmp_path / "status.json").exists() else None
    rows = {e: sum(1 for f in glob.glob(str(tmp_path / f"{e}_*.csv")) for _ in open(f)) - len(glob.glob(str(tmp_path / f"{e}_*.csv")))
            for e in ("aipeak", "v451peak")}
    raw = sum(1 for f in glob.glob(str(tmp_path / "raw" / "*.jsonl")) for _ in open(f))
    assert rows == {"aipeak": len(EV), "v451peak": len(EV)} and raw == len(EV), (rows, raw, p.stdout.read())


def test_csv_header_change_opens_new_file(tmp_path):
    import csv, peak_listener as pl
    p = tmp_path / "aipeak_2026-12-05.csv"
    p.write_text("ts,P_pct\n1,2\n")
    d = pl.Daily(str(tmp_path), "aipeak", "csv", pl.FIELDS)
    d.write("2026-12-05", {"ts": "x", "P_pct": 3.0})
    assert p.read_text() == "ts,P_pct\n1,2\n"
    rows = list(csv.DictReader(open(tmp_path / "aipeak_2026-12-05_2.csv")))
    assert rows[0]["P_pct"] == "3.0"
    d2 = pl.Daily(str(tmp_path), "aipeak", "csv", pl.FIELDS)
    d2.write("2026-12-05", {"ts": "y", "P_pct": 4.0})
    assert len(list(csv.DictReader(open(tmp_path / "aipeak_2026-12-05_2.csv")))) == 2
