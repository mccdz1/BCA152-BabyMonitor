"""Train on grouped development clips only. No access to either test set."""

import numpy as np
import torch
import torch.nn.functional as F
from audio_pairs import CACHE, load
from scipy.special import expit
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from torch import nn

torch.set_num_threads(3)


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.cnn = nn.Sequential(
            nn.Conv2d(1, 8, (3, 3), padding=1),
            nn.BatchNorm2d(8),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Dropout2d(0.1),
            nn.Conv2d(8, 12, (3, 3), padding=1),
            nn.BatchNorm2d(12),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Dropout2d(0.15),
            nn.Conv2d(12, 16, 3, padding=1),
            nn.BatchNorm2d(16),
            nn.ReLU(),
        )
        self.fc = nn.Sequential(
            nn.Linear(256, 32), nn.BatchNorm1d(32), nn.ReLU(), nn.Dropout(0.25), nn.Linear(32, 1)
        )

    def forward(self, x):
        x = (x - x.mean(-1, keepdim=True)) / 4
        if self.training:
            x = x + torch.randn(len(x), 1, 32) * 0.16 + torch.randn_like(x) * 0.1
        x = self.cnn(x.unsqueeze(1))
        return self.fc(torch.cat((x.mean(2), x.amax(2)), 1).flatten(1))[:, 0]


def learn(x, m, s):
    y = m[:, 3] == "crying_baby"
    w = np.where((m[:, 0] == "esc") & y, 4.0, 1.0)
    torch.manual_seed(s)
    net = Net()
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=0.02)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 23, eta_min=0.0002)
    x = torch.tensor(x)
    y = torch.Tensor(y * 1.0)
    w = torch.Tensor(w)
    for epoch in range(23):
        net.train()
        for b in torch.randperm(len(x)).split(32):
            p = net(x[b].flatten(0, 1)).reshape(-1, 5)
            windows = F.binary_cross_entropy_with_logits(
                p, y[b, None].expand_as(p), reduction="none"
            ).mean(1)
            event = torch.minimum(p[:, 1:], p[:, :-1]).amax(1)
            loss = (
                w[b]
                * (
                    0.55 * windows
                    + 0.45 * F.binary_cross_entropy_with_logits(event, y[b], reduction="none")
                )
            ).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        sched.step()
    return net.eval()


@torch.no_grad()
def predict(net, x):
    return (
        torch.cat([net(t) for t in torch.tensor(x).flatten(0, 1).split(128)])
        .view(-1, 5)
        .sigmoid()
        .numpy()
    )


def vectors(x, spec):
    # Spectral shape excludes absolute volume. Keep time variation of the envelope.
    s = spec - spec.mean(axis=-1, keepdims=True)
    v = spec.max(-1)
    tim = np.stack([v.std(-1), v.max(-1) - v.mean(-1), abs(np.diff(v, axis=2)).mean(2)], axis=-1)
    return np.concatenate(
        [x[:, :, :65], s.mean(2), s.std(2), abs(np.diff(s, axis=2)).mean(2), tim], axis=2
    )


def quant(x):
    return np.rint(x * 16).clip(-127, 127).astype(np.int8)


def fit_sv(a, m):
    y = m[:, 3] == "crying_baby"
    weight = np.where((m[:, 0] == "esc") & y, 4.0, 1.0)
    flat = a.reshape(-1, 164)
    sc = StandardScaler().fit(flat)
    model = SVC(C=6, gamma="scale")
    model.fit(sc.transform(flat), y.repeat(4), sample_weight=weight.repeat(4))
    return {
        "mean": sc.mean_.astype("f"),
        "scale": (1 / sc.scale_).astype("f"),
        "intercept": model.intercept_.astype("f"),
        "gamma": np.array([model._gamma / 256], dtype="f"),
        "vectors": quant(model.support_vectors_),
        "dual": model.dual_coef_.flatten().astype("f"),
    }


def infer_sv(sv, a):
    # Exact integer squared distances (all sums fit in 32 bits).
    b = quant((a.reshape(-1, 164) - sv["mean"]) * sv["scale"]).astype("f")
    z = sv["vectors"].astype("f")
    dist = (b * b).sum(1)[:, None] + (z * z).sum(1)[None, :] - 2 * b @ z.T
    return expit(sv["intercept"] + np.exp(-dist * sv["gamma"]) @ sv["dual"]).reshape(-1, 4)


def scores(sv, p, w):
    pair = w * sv + (1 - w) * 0.5 * (p[:, 1:] + p[:, :-1])
    return np.where(np.minimum(p[:, 1:], p[:, :-1]) >= 0.10, pair, 0)


def choose(m, net, sv):
    y = m[:, 3] == "crying_baby"
    choices = []
    for w in (0.5, 0.6, 0.7):
        z = scores(sv, net, w).max(1)
        for c in np.arange(48, 66) / 100:
            err = (z >= c) != y
            # Optimize clip accuracy, with a ceiling on misses within each condition.
            misses = [err[y & (m[:, 5] == variant)].mean() for variant in ("original", "mixed")]
            if max(misses) <= 0.15:
                choices.append((err.mean(), w, c))
    _loss, w, c = min(choices)
    pred = scores(sv, net, w).max(1) >= c
    for v in ["original", "mixed"]:
        mask = m[:, 5] == v
        print(
            v,
            f"accuracy {(pred[mask] == y[mask]).mean():.3f}",
            "FP",
            sum(mask & pred & ~y),
            "FN",
            sum(mask & ~pred & y),
            flush=True,
        )
    print("weight", w, "cutoff", c, flush=True)
    return w, c


SEEDS = [5, 23]


def main():
    x, s, m = load("development")
    assert set(m[:, 4]) == set("123")
    v = vectors(x, s)
    a = 0.5 * (v[:, 1:] + v[:, :-1])
    net = np.zeros(s.shape[:2], dtype="f")
    sv = np.zeros(a.shape[:2], dtype="f")
    for k in "321":
        mask = m[:, 4] == k
        assert not set(m[mask, 2]).intersection(m[~mask, 2])
        sv[mask] = infer_sv(fit_sv(a[~mask], m[~mask]), a[mask])
        for seed in SEEDS:
            model = learn(s[~mask], m[~mask], seed)
            net[mask] += predict(model, s[mask]) / len(SEEDS)
        print("Held out development fold", k, flush=True)
    w, c = choose(m, net, sv)
    np.savez(CACHE / "validation.npz", p=net, sv=sv, w=w, c=c)
    np.savez(CACHE / "pair_model.npz", **fit_sv(a, m), weight=np.array([w]), cutoff=np.array([c]))
    for seed in SEEDS:
        model = learn(s, m, seed)
        torch.save(model.state_dict(), CACHE / f"net{seed}.pt")
        print("Fitted network", seed, flush=True)


if __name__ == "__main__":
    main()
