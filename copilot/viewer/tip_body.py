"""The tip as one solid body seen from the side, and the smooth way from one estimate to the next.

    body = TipBody()
    body.aim(tip, t)                        # new estimate (TipParams or TipMap) at video time t; None keeps the old one
    rgba = body.picture(t, w, h)            # uint8, moves for MOVE_S seconds after each `aim`
    body.outline(nominal)                   # (s, height) of the delivered tip on the same axes, for a line behind it

Display only. Between two estimates the heights are blended, so the shape moves instead of jumping; every number beside the picture
belongs to the newest estimate. A second apex comes down at its measured place.

Axes: s along the line that joins the two points (along the scan line while there is one), height above the lowest point, nm, the same scale for
both and for all tips. All parts end at one ceiling, CEILING_NM. A height map is known only down to its `valid_depth_nm`, which is as
far as the sample reaches up the tip; what lies above is drawn pale, continued with the flank of the delivered tip.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from scipy import ndimage

from copilot.contracts import TipMap, TipParams, render_tip

__all__ = ["TipBody", "CEILING_NM", "PX_PER_NM", "MOVE_S"]

CEILING_NM = 28.0
PX_PER_NM = 8.4
MOVE_S = 0.7
_STEP, _HALF = 0.5, 64.0                                  # grid of a tip, nm
_S = np.arange(-_HALF, _HALF + 1e-9, 0.25)
_T = np.arange(-26.0, 26.0 + 1e-9, 0.5)
_MAIN, _SECOND = np.array([0.145, 0.49, 0.88]), np.array([0.95, 0.53, 0.10])
_LIGHT = np.array([-0.55, -0.72, -0.42]) / np.linalg.norm([-0.55, -0.72, -0.42])


def _heights(tip: TipParams | TipMap, flank: float) -> tuple[np.ndarray, float]:
    """(height of the surface above the apex on the square grid, as the tip stands above the sample; height up to which it is known)."""
    n = int(_HALF / _STEP)
    if isinstance(tip, TipParams):
        return -render_tip(tip, _STEP, n)[::-1, ::-1], math.inf
    u = np.arange(-n, n + 1) * _STEP / tip.pixel_size_nm
    hy, hx = (s // 2 for s in tip.kernel.shape)
    at = np.meshgrid(u + hy, u + hx, indexing="ij")
    z = -ndimage.map_coordinates(tip.kernel.astype(float), at, order=1, cval=-1000.0)[::-1, ::-1]
    known = float(tip.valid_depth_nm)
    inside = z <= known
    beyond = ndimage.distance_transform_edt(~inside) * _STEP
    return np.where(inside, z, known + beyond / flank), known


def _side(z: np.ndarray, e: np.ndarray, at=(0.0, 0.0)) -> np.ndarray:
    """Heights on the (s, t) grid: s along e, t away from the viewer; `at`: where the apex of z stands."""
    s, t = np.meshgrid(_S, _T, indexing="ij")
    x, y = s * e[0] - t * e[1] - at[0], s * e[1] + t * e[0] - at[1]
    n = z.shape[0] // 2
    return ndimage.map_coordinates(z, [y / _STEP + n, x / _STEP + n], order=1, mode="nearest")


class TipBody:
    def __init__(self):
        self._from = self._to = None                      # {"main", "second", "centre", "known", "two", "place"}
        self._t0, self._e, self._shown = -math.inf, np.array([1.0, 0.0]), None
        self._flank = math.tan(math.radians(18.0))
        self._line = None
        self._rest = None                                 # the picture while nothing moves

    @property
    def ready(self) -> bool:
        return self._to is not None

    def moving(self, t: float) -> bool:
        return self.ready and t - self._t0 < MOVE_S

    def aim(self, tip: TipParams | TipMap | None, t: float, nominal: TipParams | None = None) -> None:
        if tip is None or tip is self._shown or tip == self._shown:
            return
        now = self.state(t if math.isfinite(t) else math.inf)
        self._shown, self._rest = tip, None
        if nominal is not None:
            self._flank = math.tan(math.radians(nominal.half_angle_deg))
        second = next((b for b in getattr(tip, "lobes", ()) if b.kind == "apex"), None)
        place = None
        if second is not None:
            place = -np.array([second.du_nm, second.dv_nm])
            e = place / np.linalg.norm(place)
            self._e = e if e[0] >= 0 else -e
            tip_main = replace(tip, lobes=tuple(b for b in tip.lobes if b.kind != "apex"))
            other = replace(tip, radius_nm=second.radius_a_nm, plateau_radius_nm=0.0, lobes=())
        else:
            tip_main = tip
        z, known = _heights(tip_main, self._flank)
        new = {"main": _side(z, self._e), "second": None, "centre": 0.0, "known": min(known, CEILING_NM), "two": 0.0, "place": 0.0}
        if second is not None:
            new |= {"second": _side(_heights(other, self._flank)[0], self._e, place) + second.recess_nm, "centre": float(place @ self._e) / 2, "two": 1.0, "place": float(place @ self._e)}
            known = now["known"] if now is not None else CEILING_NM
            new["known"] = known                          # how far up the sample reaches does not change with the finding
        if now is None:
            now, self._t0 = new, -math.inf
        else:
            self._t0 = t
        away = CEILING_NM + 8.0                           # a second point that is not there yet, or no longer, is above the ceiling
        now, new = dict(now), dict(new)
        if new["second"] is None and now["second"] is not None:
            new["second"] = now["second"] + away * now["two"]
        elif now["second"] is None and new["second"] is not None:
            now["second"] = new["second"] + away
        if new["two"]:
            now["place"] = new["place"]                   # of the second point along s: it moves in height only
        else:
            new["place"] = now["place"]
        self._from, self._to = now, new

    def state(self, t: float) -> dict | None:
        if self._to is None:
            return None
        a = min(max((t - self._t0) / MOVE_S, 0.0), 1.0)
        a = a * a * (3 - 2 * a)
        if a >= 1.0:
            return self._to if self._to["two"] else {**self._to, "second": None}
        return {k: None if self._to[k] is None or self._from[k] is None else (1 - a) * self._from[k] + a * self._to[k] for k in self._to}

    def outline(self, tip: TipParams) -> tuple[np.ndarray, np.ndarray]:
        if self._line is None or self._line[0] != tip:    # round: the same from every side
            self._line = (tip, _side(_heights(tip, self._flank)[0], np.array([1.0, 0.0])).min(axis=1))
        h = self._line[1]
        keep = h <= CEILING_NM
        return _S[keep], h[keep]

    def picture(self, t: float, w: int, h: int) -> np.ndarray:
        """w x h px for a panel of that size at PX_PER_NM; the lowest point is at the middle of the bottom edge plus `margin`."""
        if not self.moving(t) and self._rest is not None and self._rest.shape == (h, w, 4):
            return self._rest
        state, fine = self.state(t), 2
        scale = PX_PER_NM * fine
        s = state["centre"] + (np.arange(w * fine) + 0.5 - w * fine / 2) / scale
        up = (np.arange(h * fine)[::-1] + 0.5) / scale - MARGIN_NM
        body = state["main"] if state["second"] is None else np.minimum(state["main"], state["second"])
        ds, dt = (ndimage.gaussian_filter(g, (2.0, 1.0)) for g in np.gradient(body, _S[1] - _S[0], _T[1] - _T[0]))
        warm = np.zeros_like(body) if state["second"] is None else np.clip(0.5 + (state["main"] - state["second"]) / 0.8, 0, 1)
        col = np.interp(s, _S, np.arange(len(_S)))
        i = np.minimum(col.astype(int), len(_S) - 2)
        f = (col - i)[:, None]
        body, ds, dt, warm = ((1 - f) * a[i] + f * a[i + 1] for a in (body, ds, dt, warm))
        front = np.minimum.accumulate(body, axis=1)
        out = np.zeros((h * fine, w * fine, 4))
        nt = len(_T)
        for j in range(w * fine):
            k = np.searchsorted(-front[j], -up, side="left")
            hit = (k < nt) & (up >= 0) & (up <= CEILING_NM)
            if not hit.any():
                continue
            k = k[hit]
            b = np.maximum(k - 1, 0)
            gap = front[j, b] - front[j, k]
            g = np.where(gap > 1e-9, np.clip((up[hit] - front[j, k]) / np.where(gap > 1e-9, gap, 1), 0, 1), 0.0)
            ns, nd, two = (g * a[j, b] + (1 - g) * a[j, k] for a in (ds, dt, warm))
            size = np.sqrt(ns * ns + nd * nd + 1)
            light = np.clip((ns * _LIGHT[0] + nd * _LIGHT[1] - _LIGHT[2]) / size, 0, 1)
            edge = np.clip(-nd / size, 0, 1)              # 1 where the surface faces the viewer
            colour = (1 - two)[:, None] * _MAIN + two[:, None] * _SECOND
            shade = 0.38 + 0.74 * light
            shine = 0.32 * light ** 14
            rgb = np.clip(colour * (shade * (0.72 + 0.28 * edge))[:, None] + shine[:, None], 0, 1)
            pale = np.clip((up[hit] - state["known"]) / 2.5, 0, 1)
            out[hit, j, :3] = rgb
            out[hit, j, 3] = 1.0 - 0.58 * pale
        out[..., :3] *= out[..., 3:]                      # average of 2 x 2 with alpha, for smooth edges
        out = out.reshape(h, fine, w, fine, 4).mean(axis=(1, 3))
        out[..., :3] /= np.maximum(out[..., 3:], 1e-6)
        out = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
        if not self.moving(t):
            self._rest = out
        return out


MARGIN_NM = 4.5                                           # free space below the lowest point
