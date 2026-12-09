"""Narrow PyNMR windows (UNH runs +-200 kHz) for the peak estimators; peak_common.py is not changed.

The deuteron line reaches about +-0.16 MHz, so a +-0.2 MHz window has no room for peak_common's cubic on
|f - fc| >= 0.20 MHz (it reports WINDOW_TOO_NARROW below +-0.30 MHz). Here, for NARROW_MIN_HALF_WIDTH <= half-width
< peak_common.MIN_HALF_WIDTH, only a straight line through the short outer wings NARROW_WING_MHZ <= |f - fc| <= 0.98 hw
is removed; the remaining background is handled by the estimators (AI-peak narrow networks trained on +-0.19..0.30 MHz
simulated windows; V4.5.1-peak-n fits a cubic background jointly with the line). Wider windows use peak_common.prepare.
"""
import numpy as np
import peak_common as pc

NARROW_MIN_HALF_WIDTH = 0.19
NARROW_WING_MHZ = 0.165
GRID = np.linspace(-0.186, 0.186, 187)
NARROW_LINE_SNR_MIN = 2.0   # line_snr below this: no line, only noise + smooth background (e.g. no PyNMR baseline)


def noise_diff(y):
    """Point-to-point noise from first differences (robust MAD; the line is smooth on the sweep step)."""
    d = np.diff(np.asarray(y, float))
    return float(1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2))


def line_snr(f, z, fc, hw, nrms):
    """RMS left after a cubic over the whole window, in noise units: ~1 for noise + smooth Q-meter background,
    >~6 for a deuteron line at P >= 2 %."""
    k = np.abs(f - fc) <= 0.98 * hw
    r = z[k] - np.polyval(np.polyfit(f[k] - fc, z[k], 3), f[k] - fc)
    return float(np.sqrt(np.mean(r * r)) / max(nrms, 1e-12))


def prepare(f, y, fc):
    """-> (x, info): x = unit-RMS line on GRID plus log10(noise/line_rms); noise from first differences, scaled to
    the noise left after interpolation onto GRID."""
    f = np.asarray(f, float); y = np.asarray(y, float)
    if f.ndim != 1 or f.size != y.size or f.size < 64 or not np.all(np.isfinite(y)) or not np.all(np.diff(f) > 0):
        return None, "BAD_ARRAYS"
    if fc is None:
        fc = 0.5 * (f[0] + f[-1])
    if f[0] > fc - NARROW_MIN_HALF_WIDTH or f[-1] < fc + NARROW_MIN_HALF_WIDTH:
        return None, "WINDOW_TOO_NARROW"
    hw = 0.5 * (f[-1] - f[0])
    a = np.abs(f - fc)
    w = (a >= NARROW_WING_MHZ) & (a <= 0.98 * hw)
    if (w & (f < fc)).sum() < 4 or (w & (f > fc)).sum() < 4:
        return None, "WINDOW_TOO_NARROW"
    c = np.polyfit(f[w] - fc, y[w], 1)
    z = y - np.polyval(c, f - fc)
    g = np.interp(GRID, f - fc, z)
    s = float(np.sqrt(np.mean(g * g)))
    if not s > 0:
        return None, "ZERO_SIGNAL"
    nrms = noise_diff(z)
    noise = np.log10(max(nrms, 1e-12) / s)
    return np.concatenate([g / s, [noise]]).astype(np.float32), dict(scale=s, wing_rms=nrms, half_width=hw, fc=fc,
                                                                    snr=s / max(nrms, 1e-12), z=g, mode="narrow",
                                                                    line_snr=line_snr(f, z, fc, hw, nrms))


def is_wide(f, fc):
    f = np.asarray(f, float)
    if fc is None:
        fc = 0.5 * (f[0] + f[-1])
    return f.size > 1 and f[0] <= fc - pc.MIN_HALF_WIDTH and f[-1] >= fc + pc.MIN_HALF_WIDTH
