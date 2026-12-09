"""V4.5.1-peak: physics fit of the PyNMR peak-only line (no Q-meter circuit).

Fits the wing-subtracted line (peak_common.prepare, on GRID) with the Dulya/McClellan deuteron lineshape:
  z = a * line(r, delta, s, g, phi) + x (b1 * absorption + b2 * dispersion) + c0 + c1 x
The x-terms are a first-order complex gain slope of the Q-meter across the line (circuit response), which otherwise
biases P (nmr_sim's coil-Q~2 circuit: +1.9 pp). a, b1, b2, c0, c1 linear (variable projection); nonlinear: r (spin-temperature asymmetry), delta (Larmor - fc), s (quadrupole
splitting scale), g (broadening A1), phi (dispersion admixture). P = (r^2 - 1)/(r^2 + r + 1).
Material constants eta, K, omegQ2/omegQ1 fixed per preset (peak_common.MATERIALS).
"""
import numpy as np
from scipy.optimize import least_squares
import peak_common as pc

X = pc.GRID / pc.GRID[-1]
_TABLES = {}


class V4Peak:
    name = "v451peak"
    version = "4.5.1-peak.2"

    def __init__(self, material="d-butanol", larmor=32.7, tilt=True):
        self.tilt = tilt
        self.material = material; self.m = dict(pc.MATERIALS[material]); self.larmor = larmor
        bl = pc.bonds(**self.m)
        self.tabs = []
        for sb, eb, gb, wb in bl:
            if eb not in _TABLES:
                _TABLES[eb] = pc.Table(eb)
            self.tabs.append((_TABLES[eb], sb, gb / self.m["g"], wb))
        self.prev = None

    def shape(self, th):
        lr, d, s, g, ph = th
        r = np.exp(lr); c = 0
        for T, sb, gfac, wb in self.tabs:
            sb = sb * s; R = (pc.GRID - d) / sb; tht = sb / 3 / self.larmor
            Kp, Km = T(R, g * gfac)
            pos = (r * r - r ** (1 - 3 * tht * R)) / r ** (1 - tht * R)
            neg = (r ** (1 + 3 * tht * R) - 1) / r ** (1 + tht * R)
            c = c + wb * (pos * Kp + neg * Km) / sb
        c = c * np.exp(-1j * ph)
        return -c.imag, c.real

    def solve(self, th, z):
        La, Ld = self.shape(th)
        cols = [La] + ([X * La, X * Ld] if self.tilt else []) + [np.ones_like(X), X]
        A = np.column_stack(cols)
        c, *_ = np.linalg.lstsq(A, z, rcond=None)
        return A, c, z - A @ c

    SIGMA_MAX = 0.10
    CHI2_MAX, RESID_FRAC_MAX = 2.0, 0.05
    LO = [-4.0, -0.06, 0.85, 0.008, -0.8]
    HI = [4.0, 0.06, 1.15, 0.35, 0.8]

    def fit(self, z):
        starts = [self.prev] if self.prev is not None else []
        for lr in (np.log(pc.r_of_P(0.3)), np.log(pc.r_of_P(-0.3)), np.log(pc.r_of_P(0.02))):
            for d in (-0.015, 0.0, 0.015):
                starts.append([lr, d, 1.0, self.m["g"], 0.0])
        best = None
        for k, th0 in enumerate(starts):
            th0 = np.clip(th0, np.add(self.LO, 1e-6), np.subtract(self.HI, 1e-6))
            r = least_squares(lambda t: self.solve(t, z)[2], th0, bounds=(self.LO, self.HI),
                              x_scale=[0.05, 0.005, 0.02, 0.005, 0.05], diff_step=1e-4, max_nfev=200)
            if best is None or r.cost < best.cost:
                best = r
            if k == 0 and self.prev is not None:
                A, c, res = self.solve(r.x, z)
                if np.std(res) < 2.0 * self.noise_hint:
                    break
        return best

    def process(self, msg):
        out = dict(ts=msg.get("ts"), stop_stamp=msg.get("stop_stamp"), P=None, sigma=None, warnings=[])
        try:
            f, y, fc = pc.from_msg(msg)
        except Exception as e:
            out["warnings"].append("BAD_MSG:" + type(e).__name__); return out
        x, info = pc.prepare(f, y, fc)
        if x is None:
            out["warnings"].append(info); return out
        out["snr"] = info["snr"]
        if info["snr"] < pc.SNR_MIN:
            out["warnings"].append("NO_LINE"); return out
        if info["snr"] < pc.SNR_LOW:
            out["warnings"].append("LOW_SNR")
        z = info["z"]; self.noise_hint = info["wing_rms"]
        r = self.fit(z)
        A, c, res = self.solve(r.x, z)
        s2 = float(res @ res) / max(len(z) - A.shape[1] - 5, 1)
        try:
            J = r.jac; Jf = np.column_stack([J, -A])
            with np.errstate(all="ignore"):
                cov = s2 * np.linalg.pinv(Jf.T @ Jf)
            P0 = pc.P_of_r(np.exp(r.x[0])); dP = (pc.P_of_r(np.exp(r.x[0] + 1e-5)) - P0) / 1e-5
            sig = float(abs(dP) * np.sqrt(max(cov[0, 0], 0)))
            sig = sig if np.isfinite(sig) else None
        except Exception:
            sig = None
        self.prev = list(r.x)
        out.update(P=float(pc.P_of_r(np.exp(r.x[0]))), sigma=sig, snr=info["snr"], delta_mhz=float(r.x[1]),
                   split_scale=float(r.x[2]), g=float(r.x[3]), phase_rad=float(r.x[4]), amp=float(c[0]), tilt_abs=float(c[1] / c[0]) if self.tilt else 0.0, tilt_disp=float(c[2] / c[0]) if self.tilt else 0.0,
                   chi2_dof=s2 / max(info["wing_rms"], 1e-12) ** 2, nfev=int(r.nfev))
        out["line_orientation"] = "up" if c[0] > 0 else "down"
        if c[0] < 0 and info["snr"] >= pc.SNR_LOW:
            out["warnings"].append("LINE_INVERTED")   # positive-P line arrives downward: PyNMR line_sign / phase tune convention
        if any(abs(v - b) < 1e-3 * (h - l) for v, l, h in zip(r.x, self.LO, self.HI) for b in (l, h)):
            out["warnings"].append("PARAM_AT_BOUND")
        resid_frac = float(np.sqrt(out["chi2_dof"]) / max(info["snr"], 1e-12))   # residual RMS / line RMS
        bad_shape = out["chi2_dof"] > self.CHI2_MAX and resid_frac > self.RESID_FRAC_MAX
        if abs(r.x[0]) > 0.99 * self.HI[0] or sig is None or sig > self.SIGMA_MAX or bad_shape or abs(out["P"]) > pc.P_MAX:
            # P at the limit, unconstrained, unphysical, or the residual is far above noise: not a deuteron line
            out["warnings"].append(f"FIT_REJECTED:P={100 * out['P']:.2f},sigma={'nan' if sig is None else f'{100 * sig:.2f}'}")
            out.update(P=None, sigma=None)
        return out
