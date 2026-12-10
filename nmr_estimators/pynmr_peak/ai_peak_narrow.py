"""AI-peak-n: AI-peak for narrow PyNMR windows (+-0.19..0.30 MHz; UNH runs +-0.2 MHz). ai_peak.py and models/ unchanged.

Ensemble of MLPs (train_ai.Net, 188 inputs) trained on simulation only (gen_train_narrow.py) on peak_narrow.prepare()
input; models in models/narrow/. Same (P, sigma) output, warnings and rejection rules as AI-peak v2.0.1.
"""
import os, glob, numpy as np, torch
import peak_common as pc, peak_narrow as pn
from train_ai import Net
from ai_peak import AIPeak

HERE = os.path.dirname(os.path.abspath(__file__))


class AIPeakNarrow(AIPeak):
    version = "2.0.1-n.2"
    SIGMA_MAX = 0.03   # n.2 is trained on strong Q-meter curves; sweeps it cannot read come back with sigma >= ~3 pp

    def __init__(self, model_dir=os.path.join(HERE, "models", "narrow")):
        torch.set_num_threads(1)
        self.nets = []
        for p in sorted(glob.glob(os.path.join(model_dir, "aipeak_n_*.pt"))):
            n = Net(len(pn.GRID) + 1); n.load_state_dict(torch.load(p, map_location="cpu")); n.eval(); self.nets.append(n)
        if not self.nets:
            raise FileNotFoundError(f"no aipeak_n_*.pt in {model_dir}")

    def process(self, msg):
        out = dict(ts=msg.get("ts"), stop_stamp=msg.get("stop_stamp"), P=None, sigma=None, warnings=[])
        try:
            f, y, fc = pc.from_msg(msg)
        except Exception as e:
            out["warnings"].append("BAD_MSG:" + type(e).__name__); return out
        x, info = pn.prepare(f, y, fc)
        if x is None:
            out["warnings"].append(info); return out
        out["snr"] = info["snr"]
        out["line_snr"] = info["line_snr"]
        if info["snr"] < pc.SNR_MIN or info["line_snr"] < pn.NARROW_LINE_SNR_MIN:
            out["warnings"].append("NO_LINE"); return out
        with torch.no_grad():
            xt = torch.from_numpy(x[None])
            r = [n(xt) for n in self.nets]
        mu = np.array([float(a) for a, b in r]); sg = np.array([float(np.exp(float(b))) for a, b in r])
        P = float(mu.mean()); sig = float(np.sqrt(np.mean(sg ** 2) + mu.var()))
        spread_ratio = float(mu.std() / max(np.sqrt(np.mean(sg ** 2)), 1e-12))
        out.update(P=P, sigma=sig, snr=info["snr"], n_models=len(self.nets), spread_ratio=spread_ratio)
        if info["snr"] < pc.SNR_LOW:
            out["warnings"].append("LOW_SNR")
        if spread_ratio > self.SPREAD_MAX or sig > self.SIGMA_MAX or abs(P) > pc.P_MAX:
            out["warnings"].append(f"AI_REJECTED:P={100 * P:.2f},sigma={100 * sig:.2f},spread_ratio={spread_ratio:.2f}")
            out.update(P=None, sigma=None)
        return out


class AIPeakAny:
    """Window dispatch: >= +-0.30 MHz -> AI-peak v2.0.1 (ai_peak.AIPeak, unchanged); +-0.19..0.30 MHz -> AI-peak-n."""
    name = "aipeak"

    def __init__(self):
        self.wide = AIPeak(); self.narrow = AIPeakNarrow()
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
