"""Track T: radius RMSE of the tip network on blunting and fracture windows, to compare with track A's tip benchmark.

    conda run -n microhack python results/track_t/t2_radius_rmse.py <checkpoint.pt> [<checkpoint.pt> ...]

Track A's bar (track A page, benchmark (a), 2026-12-15): radius RMSE for classes 1-2, per scan over the lines after
the change, a constant 18 nm after the split: 9.93 nm (tune) / 11.54 nm (tune_sparse); 2 nm everywhere 18.73 / 18.06.
Here: per WINDOW (the 12 windows per scan of `copilot.learned.data`, every window after a blunting or fracture
change), effective radius max(R, plateau) of the apex head against the truth; tune from the training-data folder,
tune_sparse from `windows_v2` (version 2). Indicative only: windows sample the post-change lines unevenly (half
within 200 lines of the onset), and nothing is averaged per scan first.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from copilot.learned import data                                   # noqa: E402
from copilot.learned.tipnet import build_model, effective_radius   # noqa: E402
from copilot.learned.train import Windows                          # noqa: E402

FOLDERS = {"tune": data.OUT, "tune_sparse": data.OUT.parent / "windows_v2"}


@torch.no_grad()
def rmse(checkpoint: str) -> dict:
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ck = torch.load(checkpoint, map_location=dev, weights_only=False)
    net = build_model(ck.get("config", {}).get("model", "lobes")).to(dev).eval()
    net.load_state_dict(ck["model"])
    out = {"step": ck.get("step")}
    for name, folder in FOLDERS.items():
        full = Windows(data.shards([name], folder))
        take = np.flatnonzero(np.isin(full.meta["cls"], (1, 2)))
        ds = Windows(data.shards([name], folder), take=take)
        pred, true = [], []
        for x, tip, relief, pixel, cls, radius in DataLoader(ds, batch_size=64, num_workers=2):
            pred.append(effective_radius(net(x.to(dev), pixel.to(dev))["main"]).cpu())
            true.append(radius)
        p, t = torch.cat(pred).numpy(), torch.cat(true).numpy()
        out[name] = {"n": int(len(t)), "rmse": float(np.sqrt(np.mean((p - t) ** 2))),
                     "rmse_const18": float(np.sqrt(np.mean((18.0 - t) ** 2))),
                     "rmse_nominal2": float(np.sqrt(np.mean((2.0 - t) ** 2)))}
    return out


if __name__ == "__main__":
    for c in sys.argv[1:]:
        r = rmse(c)
        print(f"{Path(c).parent.name} step {r['step']}: " + "; ".join(
            f"{k} n {v['n']} RMSE {v['rmse']:.2f} (const 18 nm {v['rmse_const18']:.2f}, 2 nm {v['rmse_nominal2']:.2f})"
            for k, v in r.items() if k != "step"))
