"""AI-peak v2.0.0: simulation-trained network on the PyNMR peak-only line (peak_common.prepare).

Ensemble of MLPs -> (P, sigma). sigma combines each member's predicted sigma with the ensemble spread.
"""
import os, json, glob, numpy as np, torch
import peak_common as pc
from train_ai import Net

HERE = os.path.dirname(os.path.abspath(__file__))


class AIPeak:
    name = "aipeak"
    version = "2.0.1"
    SPREAD_MAX = 1.0
    SIGMA_MAX = 0.10

    def __init__(self, model_dir=os.path.join(HERE, "models")):
        torch.set_num_threads(1)
        self.nets = []
        for p in sorted(glob.glob(os.path.join(model_dir, "aipeak_*.pt"))):
            n = Net(); n.load_state_dict(torch.load(p, map_location="cpu")); n.eval(); self.nets.append(n)
        if not self.nets:
            raise FileNotFoundError(f"no aipeak_*.pt in {model_dir}")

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
            # networks disagree beyond their own noise estimate: sweep is unlike any simulated deuteron line
            out["warnings"].append(f"AI_REJECTED:P={100 * P:.2f},sigma={100 * sig:.2f},spread_ratio={spread_ratio:.2f}")
            out.update(P=None, sigma=None)
        return out
