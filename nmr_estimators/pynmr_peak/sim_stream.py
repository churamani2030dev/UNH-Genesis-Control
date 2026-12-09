"""PyNMR-format sweep events from PyNMR's own nmr_sim (independent physics code), with known P.

Writes one JSON message per line as unh/data_streamer.build_sweep_message does for real data (line_sign -1: nmr_sim at
the true 0 deg gives positive P as a dip, as the UNH hardware does),
plus a "_truth" key (simulator state) that real PyNMR does not send and the listener ignores.
"""
import sys, json, argparse, datetime, numpy as np
sys.path.insert(0, "/home/ubuntu/repos/pynmr_unh")
from unh.nmr_sim.simulator import Simulator

class Clock:
    def __init__(self): self.t = 0.0; self.started_unix = 0.0
    def now_s(self): return self.t
    def wall_s(self): return self.t

def fit_wings(y, deg=3, wings=(0.01, 0.25, 0.75, 0.99)):
    n = len(y); x = np.arange(n)
    w = ((x >= wings[0] * n) & (x <= wings[1] * n)) | ((x >= wings[2] * n) & (x <= wings[3] * n))
    return y - np.polyval(np.polyfit(x[w], y[w], deg), x)

def lv_ts(t):
    return t.strftime("%-m/%-d/%Y %-I:%M:%S %p")

def main():
    a = argparse.ArgumentParser()
    a.add_argument("out"); a.add_argument("--material", default="deuterated ammonia (Dec 2024)")
    a.add_argument("--hours", type=float, default=10.0); a.add_argument("--event-s", type=float, default=60.0)
    a.add_argument("--sweeps", type=int, default=64); a.add_argument("--seed", type=int, default=1)
    a.add_argument("--pinf", type=float, default=0.40); a.add_argument("--tau-s", type=float, default=3600.0)
    a.add_argument("--diode-dac", type=float, default=0.0, help="varactor DAC 0..1 (detunes the Q-meter)")
    a.add_argument("--phase-dac", type=float, default=0.0, help="phase DAC 0..1 (180 deg span)")
    a.add_argument("--field-offset-mhz", type=float, default=0.0, help="Larmor minus window centre")
    a.add_argument("--noise-x", type=float, default=1.0); a.add_argument("--drift-v-per-h", type=float, default=0.0)
    a.add_argument("--centre", type=float, default=32.7); a.add_argument("--mod-khz", type=float, default=400.0)
    a.add_argument("--npts", type=int, default=512); a.add_argument("--start", default="2026-12-10T08:00:00")
    o = a.parse_args()
    fc, hw = o.centre, o.mod_khz / 1000.0
    f = np.linspace(fc - hw, fc + hw, o.npts)
    cfg = dict(seed=o.seed, material=o.material, truth_log_dir=None,
               field_T=None if o.field_offset_mhz == 0 else (fc + o.field_offset_mhz) / 6.536,
               noise=dict(sigma_phase_V=1.5e-3 * o.noise_x, drift_rate_V_per_h=o.drift_v_per_h),
               timeline=[dict(name="baseline", kind="hold", P="te", duration_s=1800.0, line_offset_MHz=1.2),
                         dict(name="te", kind="hold", P="te", duration_s=1800.0),
                         dict(name="spinup", kind="spinup", P_inf=o.pinf, tau_s=o.tau_s, duration_s=o.hours * 3600 * 0.6),
                         dict(name="relax", kind="relax", T1_s=10800.0, duration_s=None)])
    clk = Clock(); sim = Simulator(cfg, fc, clock=clk)
    if o.diode_dac: sim.set_dac(o.diode_dac, 2)
    if o.phase_dac: sim.set_dac(o.phase_dac, 1)
    t0 = datetime.datetime.fromisoformat(o.start)
    n_ev = int(o.hours * 3600 / o.event_s); base = []; nb = 0
    with open(o.out, "w") as fh:
        for i in range(n_ev):
            clk.t = (i + 1) * o.event_s
            ph, di, tr = sim.sweep(f, o.sweeps)
            if tr["segment"] == "baseline" and nb < 20:
                base.append(ph); nb += 1
            b = np.mean(base, axis=0)
            basesub = -(ph - b); fitsub = fit_wings(basesub)
            stop = t0 + datetime.timedelta(seconds=clk.t)
            m = dict(type="sweep", ts=lv_ts(stop), centfreq_mhz=float(f[0] + (f[-1] - f[0]) / (len(f) - 1) * len(f) / 2),
                     span_mhz=float((f[-1] - f[0]) / (len(f) - 1) * len(f)), npts=len(f), raw=(-ph).tolist(),
                     baseline_sub=fitsub.tolist(), source="pynmr", uniform_axis=True, freqs_mhz=f.tolist(),
                     basesub=basesub.tolist(), fitsub=fitsub.tolist(), amplitude_scale=1.0, line_sign=-1.0,
                     channel="Deuteron5T", cent_freq_mhz=fc, mod_freq_khz=o.mod_khz, sweeps=o.sweeps,
                     pynmr_area=None, pynmr_pol=None, pynmr_cc=None, stop_stamp=stop.timestamp(),
                     _truth=dict(P=tr["P"], segment=tr["segment"], larmor_MHz=tr["larmor_MHz"],
                                 line_offset_MHz=tr["line_offset_MHz"], material=o.material))
            fh.write(json.dumps(m) + "\r\n")
    print(o.out, n_ev, "events; P_te", sim.P_te)

if __name__ == "__main__":
    main()
