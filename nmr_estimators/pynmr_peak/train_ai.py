"""Train AI-peak (sim-only): MLP on peak_common.prepare() input -> (P, log sigma), Gaussian NLL."""
import os, sys, json, hashlib, numpy as np, torch, torch.nn as nn
FLIP = os.environ.get("AIPEAK_FLIP", "1") == "1"

class Net(nn.Module):
    def __init__(self, n_in=202):
        super().__init__()
        self.f = nn.Sequential(nn.Linear(n_in, 512), nn.SiLU(), nn.Linear(512, 512), nn.SiLU(),
                               nn.Linear(512, 256), nn.SiLU(), nn.Linear(256, 2))
    def forward(self, x):
        o = self.f(x); return o[:, :1], o[:, 1:].clamp(-12, 2)

def main(train, val, out, seed=0, epochs=40):
    torch.manual_seed(seed); np.random.seed(seed); torch.set_num_threads(3)
    d = [np.load(p) for p in train.split(",")]
    X = torch.tensor(np.concatenate([a["X"] for a in d])); Y = torch.tensor(np.concatenate([a["Y"] for a in d]))
    v = np.load(val); Xv, Yv = torch.tensor(v["X"]), torch.tensor(v["Y"])
    if FLIP:   # line orientation is a site/config convention (PyNMR line_sign); learn P from the line asymmetry instead
        X = torch.cat([X, torch.cat([-X[:, :-1], X[:, -1:]], 1)]); Y = torch.cat([Y, Y])
        Xv = torch.cat([Xv, torch.cat([-Xv[:, :-1], Xv[:, -1:]], 1)]); Yv = torch.cat([Yv, Yv])
    net = Net(X.shape[1]); opt = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-5)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=epochs * (len(X) // 1024 + 1))
    for ep in range(epochs):
        net.train(); perm = torch.randperm(len(X))
        for i in range(0, len(X), 1024):
            b = perm[i:i + 1024]; mu, ls = net(X[b])
            mse = ((mu - Y[b]) ** 2).mean()
            nll = (0.5 * ((mu - Y[b]) / ls.exp()) ** 2 + ls).mean()
            loss = nll + (10 * mse if ep < 5 else 0.0)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step(); sched.step()
        net.eval()
        with torch.no_grad():
            mu, ls = net(Xv); e = (mu - Yv).squeeze()
            pull = (e / ls.exp().squeeze()).std()
        print(f"ep {ep} val rmse {100*e.pow(2).mean().sqrt():.3f} pp  med|e| {100*e.abs().median():.3f} pp  pull {pull:.2f}", flush=True)
    torch.save(net.state_dict(), out)
    print("sha256", hashlib.sha256(open(out, "rb").read()).hexdigest())

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0)
