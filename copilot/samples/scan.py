"""From a true surface to what the instrument records: tip dilation, then the feedback loop. Common to all
sample classes, so every class yields the same dict with truth, height and error channels.

    out = scan_sample(surface, tips, pixel_size_nm=2.0, line_rate_hz=2.0, noise=..., scan_seed=1)
    world = sample_world(surface, tips, pixel_size_nm=2.0)        # line by line, for control and estimators
"""
from __future__ import annotations

import numpy as np

from copilot.contracts import NOMINAL_TIP, TipParams
from copilot.sim.afm_sim import LoopParams, NoiseParams, scan_image
from copilot.sim.dilate import dilate_tips
from copilot.sim.world import SimWorld

__all__ = ["scan_sample", "sample_world"]


def _truth(surface, tips, pixel_size_nm):
    surface = np.asarray(surface, dtype=np.float64)
    ideal, kernels, line_kernel = dilate_tips(surface, tips, pixel_size_nm, return_kernels=True)
    return {"surface": surface, "ideal": ideal, "tips": tips, "kernels": kernels, "line_kernel": line_kernel,
            "pixel_size_nm": float(pixel_size_nm)}


def scan_sample(surface, tips=NOMINAL_TIP, *, pixel_size_nm: float, line_rate_hz: float | None = 1.0,
                loop: LoopParams | None = None, noise: NoiseParams | None = None, scan_seed=0, **kw) -> dict:
    """Scan a whole image. tips: one `TipParams` or one per line. kw goes to `afm_sim.scan_image` (speed,
    dwell, gains, turnaround_s, fixed_line_time).

    Returns the `scan_image` dict (height_trace, height_retrace, error_trace, error_retrace, t_*, lost_*,
    per-line diagnostics) plus truth: surface, ideal (surface dilated by each line's tip = what a perfect
    loop without noise records), tips, kernels (m, k, k), line_kernel (n_lines,), pixel_size_nm.
    """
    truth = _truth(surface, tips, pixel_size_nm)
    out = scan_image(truth["ideal"], pixel_size_nm=pixel_size_nm, line_rate_hz=line_rate_hz, loop=loop, noise=noise,
                     scan_seed=scan_seed, **kw)
    out.update(truth)
    return out


def sample_world(surface, tips: TipParams = NOMINAL_TIP, *, pixel_size_nm: float, meta: dict | None = None,
                 **kw) -> SimWorld:
    """The same scan as a `contracts.World`; truth is in `world.truth`. kw goes to `SimWorld` (line_rate_hz,
    loop, noise, scan_seed, scan_id, turnaround_s)."""
    truth = _truth(surface, tips, pixel_size_nm)
    return SimWorld(truth["ideal"], pixel_size_nm=pixel_size_nm, meta=meta, truth=truth, **kw)
