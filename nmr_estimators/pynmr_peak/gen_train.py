"""Simulation-only training set for AI-peak: Dulya lines on PyNMR-like 512-point windows, randomized material,
offset, dispersion admixture, first-order complex gain slope of the circuit (+-0.15 per 0.2 MHz), Q-meter nonlinearity, residual background and noise, through peak_common.prepare."""
import sys, numpy as np, multiprocessing as mp
import peak_common as pc

def draw(seed, nP=8):
    rng = np.random.default_rng(seed)
    hw = 0.4 if rng.random() < 0.75 else 0.8
    f = 32.7 + np.linspace(-hw, hw, 512, endpoint=False)
    dlt = rng.uniform(-0.03, 0.03)
    if rng.random() < 0.6:
        m = dict(split=rng.uniform(0.058, 0.074), eta=rng.uniform(0, 0.10), g=np.exp(rng.uniform(np.log(0.012), np.log(0.12))),
                 od_frac=rng.uniform(0, 0.15), od_ratio=rng.uniform(1.12, 1.32), eta_od=rng.uniform(0.05, 0.3))
    else:
        m = dict(split=rng.uniform(0.074, 0.090), eta=rng.uniform(0.06, 0.18), g=np.exp(rng.uniform(np.log(0.015), np.log(0.12))))
    br = pc.branches(f - 32.7 - dlt, **m)
    ref = np.abs(pc.line(0.4, br, 0.0)).max()
    u = (f - 32.7) / hw
    X, Y = [], []
    for _ in range(nP):
        P = rng.uniform(-0.7, 0.7) if rng.random() < 0.5 else rng.uniform(0.15, 0.65)
        ph = rng.uniform(-0.3, 0.3)
        c = pc.chi(P, br) * np.exp(-1j * ph)
        La, Ld = -c.imag, c.real
        xl = (f - 32.7) / 0.2
        y = La + xl * (rng.uniform(-0.15, 0.15) * La + rng.uniform(-0.15, 0.15) * Ld)
        y = y + rng.uniform(-0.08, 0.08) * y * y / ref
        bg = ref * np.polyval(rng.normal(0, 0.3, 4), u)
        if rng.random() < 0.7:
            w = rng.uniform(0.3, 1.5); c = rng.uniform(-0.3, 0.3)
            bg = bg + ref * rng.uniform(-0.3, 0.3) / (1 + ((f - 32.7 - c) / w) ** 2)
        y = y + bg + ref * 10 ** rng.uniform(-3.5, -1.5) * rng.standard_normal(f.size)
        x, info = pc.prepare(f, y, 32.7)
        if x is None:
            continue
        X.append(x); Y.append([P])
    return np.array(X, np.float32), np.array(Y, np.float32)

if __name__ == "__main__":
    n, out, s0 = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 0
    with mp.Pool(8) as p:
        r = p.map(draw, range(s0, s0 + n), chunksize=200)
    X = np.concatenate([a for a, b in r]); Y = np.concatenate([b for a, b in r])
    np.savez(out, X=X, Y=Y); print(out, X.shape)
