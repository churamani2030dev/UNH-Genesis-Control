"""Training set for AI-peak-n.2 (+-0.19..0.30 MHz windows): gen_train_narrow.py plus strong Q-meter backgrounds.

At UNH the sweeps can arrive without a PyNMR baseline, so basesub still holds the Q-meter curve. Inside +-0.2 MHz
that curve can bend many times more than the line height, which n.1 (trained on gentle backgrounds) never saw.
Here 60 % of the sweeps carry a parabola+cubic background of 0.1..100x the line height (at +-0.4 MHz scale)."""
import sys, numpy as np, multiprocessing as mp
import peak_common as pc, peak_narrow as pn

def draw(seed, nP=8):
    rng = np.random.default_rng(seed)
    hw = 0.2 if rng.random() < 0.6 else rng.uniform(pn.NARROW_MIN_HALF_WIDTH, 0.30)
    n = int(rng.choice([256, 512, 512, 512, 1024]))
    f = 32.7 + np.linspace(-hw, hw, n)
    dlt = rng.uniform(-0.03, 0.03)
    if rng.random() < 0.6:
        m = dict(split=rng.uniform(0.058, 0.074), eta=rng.uniform(0, 0.10), g=np.exp(rng.uniform(np.log(0.012), np.log(0.12))),
                 od_frac=rng.uniform(0, 0.15), od_ratio=rng.uniform(1.12, 1.32), eta_od=rng.uniform(0.05, 0.3))
    else:
        m = dict(split=rng.uniform(0.074, 0.090), eta=rng.uniform(0.06, 0.18), g=np.exp(rng.uniform(np.log(0.015), np.log(0.12))))
    br = pc.branches(f - 32.7 - dlt, **m)
    ref = np.abs(pc.line(0.4, br, 0.0)).max()
    u = (f - 32.7) / 0.4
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
        if rng.random() < 0.6:
            A = 10 ** rng.uniform(-1, 2)
            uc = u - rng.uniform(-0.15, 0.15)
            bg = bg + ref * A * (rng.choice([-1, 1]) * rng.uniform(0.5, 1.5) * uc ** 2 + rng.normal(0, 0.3) * uc
                                 + rng.normal(0, 0.15) * uc ** 3 + rng.normal(0, 0.05) * uc ** 4)
        elif rng.random() < 0.5:
            w = rng.uniform(0.3, 1.5); cc = rng.uniform(-0.3, 0.3)
            bg = bg + ref * rng.uniform(-0.3, 0.3) / (1 + ((f - 32.7 - cc) / w) ** 2)
        y = y + bg + ref * 10 ** rng.uniform(-3.5, -1.0) * rng.standard_normal(f.size)
        x, info = pn.prepare(f, y, 32.7)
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
