"""V4.5.1-peak-n: V4.5.1-peak for narrow PyNMR windows (+-0.19..0.30 MHz; UNH runs +-0.2 MHz). v4peak.py is unchanged.

Same Dulya/McClellan deuteron lineshape, circuit gain slope and nonlinear parameters as V4.5.1-peak, fitted on
peak_narrow.GRID to the line with only a straight line through the short outer wings removed; the background is a
cubic in x fitted jointly with the line (variable projection), since a +-0.2 MHz window has too little wing to
subtract it beforehand.
"""
import numpy as np
import peak_common as pc, peak_narrow as pn
from v4peak import V4Peak

XN = pn.GRID / pn.GRID[-1]


class V4PeakNarrow(V4Peak):
    name = "v451peak"
    version = "4.5.1-peak-n.1"
    BG_DEG = 3

    def shape(self, th):
        lr, d, s, g, ph = th
        r = np.exp(lr); c = 0
        for T, sb, gfac, wb in self.tabs:
            sb = sb * s; R = (pn.GRID - d) / sb; tht = sb / 3 / self.larmor
            Kp, Km = T(R, g * gfac)
            pos = (r * r - r ** (1 - 3 * tht * R)) / r ** (1 - tht * R)
            neg = (r ** (1 + 3 * tht * R) - 1) / r ** (1 + tht * R)
            c = c + wb * (pos * Kp + neg * Km) / sb
        c = c * np.exp(-1j * ph)
        return -c.imag, c.real

    def solve(self, th, z):
        La, Ld = self.shape(th)
        cols = [La] + ([XN * La, XN * Ld] if self.tilt else []) + [XN ** k for k in range(self.BG_DEG + 1)]
        A = np.column_stack(cols)
        c, *_ = np.linalg.lstsq(A, z, rcond=None)
        return A, c, z - A @ c

    def process(self, msg):
        out = dict(ts=msg.get("ts"), stop_stamp=msg.get("stop_stamp"), P=None, sigma=None, warnings=[])
        try:
            f, y, fc = pc.from_msg(msg)
        except Exception as e:
            out["warnings"].append("BAD_MSG:" + type(e).__name__); return out
        x, info = pn.prepare(f, y, fc)
        if x is None:
            out["warnings"].append(info); return out
        return self._finish(out, info)

    def _finish(self, out, info):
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
                   split_scale=float(r.x[2]), g=float(r.x[3]), phase_rad=float(r.x[4]), amp=float(c[0]),
                   tilt_abs=float(c[1] / c[0]) if self.tilt else 0.0, tilt_disp=float(c[2] / c[0]) if self.tilt else 0.0,
                   chi2_dof=s2 / max(info["wing_rms"], 1e-12) ** 2, nfev=int(r.nfev))
        out["line_orientation"] = "up" if c[0] > 0 else "down"
        if c[0] < 0 and info["snr"] >= pc.SNR_LOW:
            out["warnings"].append("LINE_INVERTED")
        if any(abs(v - b) < 1e-3 * (h - l) for v, l, h in zip(r.x, self.LO, self.HI) for b in (l, h)):
            out["warnings"].append("PARAM_AT_BOUND")
        resid_frac = float(np.sqrt(out["chi2_dof"]) / max(info["snr"], 1e-12))
        bad_shape = out["chi2_dof"] > self.CHI2_MAX and resid_frac > self.RESID_FRAC_MAX
        if abs(r.x[0]) > 0.99 * self.HI[0] or sig is None or sig > self.SIGMA_MAX or bad_shape or abs(out["P"]) > pc.P_MAX:
            out["warnings"].append(f"FIT_REJECTED:P={100 * out['P']:.2f},sigma={'nan' if sig is None else f'{100 * sig:.2f}'}")
            out.update(P=None, sigma=None)
        return out


class V4PeakAny:
    """Window dispatch: >= +-0.30 MHz -> V4.5.1-peak (v4peak.V4Peak, unchanged); +-0.19..0.30 MHz -> V4.5.1-peak-n."""
    name = "v451peak"

    def __init__(self, material="d-butanol", larmor=32.7, tilt=True):
        self.wide = V4Peak(material, larmor, tilt); self.narrow = V4PeakNarrow(material, larmor, tilt)
        self.material = material
        self.version = f"{self.wide.version}+{self.narrow.version}"

    def process(self, msg):
        try:
            f, y, fc = pc.from_msg(msg)
            wide = pn.is_wide(f, fc)
        except Exception:
            wide = True
        o = (self.wide if wide else self.narrow).process(msg)
        o["window"] = "wide" if wide else "narrow"
        return o
