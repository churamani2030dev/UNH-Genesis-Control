"""Peak-only input for PyNMR sweeps: shared by training, the AI-peak network and the V4.5.1-peak fit.

PyNMR's `basesub` (empty-coil baseline removed) -> cubic fitted to the wings |f - fc| >= WING_MHZ, subtracted
-> interpolated onto GRID (MHz relative to the window centre fc) -> scaled to unit RMS.
The Q-meter circuit never enters, so any Q-meter whose window covers fc +- WING_MHZ works.
P comes from the line shape alone (spin-temperature asymmetry), not from the area: no calibration constant needed.
"""
import numpy as np

WING_MHZ = 0.20          # wings: |f - fc| >= this (PyNMR's default wings 0.25/0.75 of a +-0.4 MHz window)
GRID = np.linspace(-0.20, 0.20, 201)
MIN_HALF_WIDTH = 0.30    # MHz: need some wing on each side
P_MAX = 0.70             # above any deuteron DNP polarization reached in butanol or ND3
POLY_DEG = 3
SNR_MIN = 3.0     # below: no line above the noise (baseline segment, TE-level P) -> no P reported
SNR_LOW = 10.0    # below: P reported with LOW_SNR


def wing_subtract(f, y, fc):
    """Cubic through the wings (as PyNMR's fitsub), subtracted. Returns (z, wing_rms, half_width)."""
    f = np.asarray(f, float); y = np.asarray(y, float)
    hw = 0.5 * (f[-1] - f[0])
    u = (f - fc) / hw
    w = (np.abs(f - fc) >= WING_MHZ) & (np.abs(u) <= 0.98)
    c = np.polyfit(u[w], y[w], POLY_DEG)
    z = y - np.polyval(c, u)
    return z, float(np.std(z[w])), hw


def prepare(f, y, fc):
    """-> (x, info): x = unit-RMS line on GRID plus one feature log10(wing_rms/line_rms); None if unusable."""
    f = np.asarray(f, float); y = np.asarray(y, float)
    if f.ndim != 1 or f.size != y.size or f.size < 64 or not np.all(np.isfinite(y)) or not np.all(np.diff(f) > 0):
        return None, "BAD_ARRAYS"
    if fc is None:
        fc = 0.5 * (f[0] + f[-1])
    if f[0] > fc - MIN_HALF_WIDTH or f[-1] < fc + MIN_HALF_WIDTH:
        return None, "WINDOW_TOO_NARROW"
    z, wrms, hw = wing_subtract(f, y, fc)
    g = np.interp(GRID, f - fc, z)
    s = float(np.sqrt(np.mean(g * g)))
    if not s > 0:
        return None, "ZERO_SIGNAL"
    noise = np.log10(max(wrms, 1e-12) / s)
    return np.concatenate([g / s, [noise]]).astype(np.float32), dict(scale=s, wing_rms=wrms, half_width=hw, fc=fc,
                                                                    snr=s / max(wrms, 1e-12), z=g)


def from_msg(m):
    """PyNMR sweep message -> (f, y, fc). Uses basesub (baseline only), else baseline_sub."""
    f = m.get("freqs_mhz")
    if not f:
        n = int(m["npts"]); f = m["centfreq_mhz"] + m["span_mhz"] * (np.arange(n) / n - 0.5)
    y = m.get("basesub") or m.get("baseline_sub") or []
    fc = m.get("cent_freq_mhz") or 0.5 * (float(f[0]) + float(f[-1]))
    return np.asarray(f, float), np.asarray(y, float), float(fc)


# ---- Dulya spin-1 powder line (independent of PyNMR's FastModel port) --------------------------------
def _branch(x, eps, eta, g, nphi=24):
    nodes, wts = np.polynomial.legendre.leggauss(nphi)
    phi = (nodes + 1) * np.pi / 4; wts = wts / 2
    if eta == 0:
        phi = np.zeros(1); wts = np.ones(1)
    xx = np.asarray(x, float)[..., None]
    yv = np.sqrt(3 - eta * np.cos(2 * phi))
    zz = 1 - eps * xx - eta * np.cos(2 * phi) + 1j * g
    r = np.sqrt(zz)
    I = np.arctanh(yv / r) / r
    if eps == -1:
        I = -np.conj(I)
    with np.errstate(all="ignore"):   # macOS Accelerate matmul can raise spurious FP warnings
        return (I / (np.pi * yv)) @ wts


MATERIALS = {   # nmr_sim / dissertation presets (split = 3 omegQ1, g = A1, od_ratio = omegQ2/omegQ1, od_frac = K)
    "d-butanol": dict(split=3 * 0.021701, eta=0.036356, g=0.025472, od_frac=0.058355, od_ratio=0.026227 / 0.021701,
                      eta_od=0.170048),
    "ND3": dict(split=3 * 0.027335, eta=0.116228, g=0.038029),
}


def P_of_r(r):
    return (r * r - 1) / (r * r + r + 1)


def r_of_P(P):
    return (P + np.sqrt(4 - 3 * P * P)) / (2 * (1 - P))


def bonds(split, eta, g, od_frac=0.0, od_ratio=1.2, eta_od=0.17):
    """[(split_b, eta_b, g_b, weight_b)]; outer-doublet broadening pegged as in Dulya (A2 = A1 omegQ1/omegQ2)."""
    out = [(split, eta, g, 1.0 - od_frac)]
    if od_frac > 0:
        out.append((split * od_ratio, eta_od, g / od_ratio, od_frac))
    return out


def branches(df, split, eta, g, od_frac=0.0, od_ratio=1.2, eta_od=0.17, larmor=32.7, nphi=32):
    """Per bond: (K+, K-, R, theta, weight); K are complex unit-normalized transition lines, df in MHz from Larmor."""
    out = []
    for sb, eb, gb, wb in bonds(split, eta, g, od_frac, od_ratio, eta_od):
        R = df / sb
        out.append((_branch(R, 1, eb, gb, nphi) / sb, _branch(R, -1, eb, gb, nphi) / sb, R, sb / 3 / larmor, wb))
    return out


def chi(P, br):
    """Complex susceptibility (arbitrary scale) with the full McClellan/Dulya population factors."""
    r = r_of_P(P)
    c = 0
    for Kp, Km, R, th, w in br:
        pos = (r * r - r ** (1 - 3 * th * R)) / r ** (1 - th * R)
        neg = (r ** (1 + 3 * th * R) - 1) / r ** (1 + th * R)
        c = c + w * (pos * Kp + neg * Km)
    return c


def line(P, br, phase):
    """Phase-detector line: absorption cos(phase) + dispersion sin(phase); positive P = upward."""
    c = chi(P, br)
    return -c.imag * np.cos(phase) + c.real * np.sin(phase)


class Table:
    """Fast K+-, tabulated on R and log g per bond (fixed eta), for the V4.5.1-peak fit."""
    def __init__(self, eta, nphi=48):
        import os
        self.R = np.linspace(-12, 12, 6001)
        self.lg = np.linspace(np.log(0.008), np.log(0.4), 120)
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", f"table_eta{eta:.6f}_n{nphi}.npz")
        if os.path.exists(path):
            d = np.load(path); self.Kp, self.Km = d["Kp"], d["Km"]; return
        self.Kp = np.array([_branch(self.R, 1, eta, np.exp(v), nphi) for v in self.lg])
        self.Km = np.array([_branch(self.R, -1, eta, np.exp(v), nphi) for v in self.lg])
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            np.savez(path + ".tmp.npz", Kp=self.Kp, Km=self.Km); os.replace(path + ".tmp.npz", path)
        except OSError:
            pass

    def __call__(self, R, g):
        u = np.clip((np.log(g) - self.lg[0]) / (self.lg[1] - self.lg[0]), 0, len(self.lg) - 1.000001)
        i = int(u); t = u - i
        def ip(T):
            a = T[i] * (1 - t) + T[i + 1] * t
            return np.interp(R, self.R, a.real) + 1j * np.interp(R, self.R, a.imag)
        return ip(self.Kp), ip(self.Km)
