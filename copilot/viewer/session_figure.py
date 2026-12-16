"""The picture of a session, 1920 x 1080: growing height image, story, tip now beside the fresh tip, quality.

    pic = SessionFigure(limits=height_limits(session))
    rgba = pic.draw(session, scan=0, phase="scan")       # uint8 (1080, 1920, 4); also in pic.fig for a window

Only what moves (image rows, scan line, clock, quality curve) is redrawn per frame; everything else is kept as a
background until its content changes. `pic.texts` holds the words on screen, for tests.

What is an estimate is labelled so: "estimate" at the tip and the quality of a real tracker, "as delivered, not
measured yet" while the tracker has no confidence in its start value, "demo values, true tip known" for an oracle.
Without an estimate the panel says so; an old value is never shown.
"""
from __future__ import annotations

import math
from functools import lru_cache

import matplotlib
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LightSource, LinearSegmentedColormap, to_rgb
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Rectangle

from copilot.contracts import TipMap, TipParams, render_tip
from copilot.viewer.replay import _font, _levelled
from copilot.viewer.session import (Session, holds, is_simulated, quality_now, quality_value, scan_state, story, tip_now,
                                    truth_known)

__all__ = ["SessionFigure", "height_limits", "W", "H"]

W, H = 1920, 1080                                         # px at dpi 100
_INK, _INK2, _LINE, _AXIS = "#191919", "#5a5a5a", "#e3e3e3", "#c2c2c2"
_BLANK = "#ececec"
_ALERT, _WARN, _GOOD, _BLUE, _GREY = "#dc3c3d", "#fbb315", "#0a8a1c", "#257de0", "#8d8d8d"
_HEIGHT = LinearSegmentedColormap.from_list("height", ["#20140b", "#55310f", "#9a5f16", "#d9982f", "#f6d27d", "#fffbe9"])
_LUT = (_HEIGHT(np.linspace(0, 1, 256)) * 255).astype(np.uint8)
_TIP_HALF_NM, _TIP_DEPTH_NM = 25.0, 30.0                  # what both tip panels show
_TIPS_Y = 560                                            # top of the tip panels
_PLOT = (1012, 868, 612, 138)                             # quality curve


def _px(x, y, w, h):
    """Figure fractions of a box given in px from the top left."""
    return (x / W, 1 - (y + h) / H, w / W, h / H)


# ----------------------------------------------------------------------------------------------------------
# height image, kept line by line
# ----------------------------------------------------------------------------------------------------------
class _Rows:
    """Levelled height image of one scan and its colours, extended as lines arrive. Same levelling as
    `replay._levelled`: causal, so finished rows never change."""

    def __init__(self, view):
        hd = view.header
        self.z = np.full((hd.n_lines, hd.n_px), np.nan)
        self.rgba = np.empty((hd.n_lines, hd.n_px, 4), np.uint8)
        self.rgba[:] = [int(_BLANK[i:i + 2], 16) for i in (1, 3, 5)] + [255]
        self.n, self.offset, self.before, self.limits = 0, 0.0, None, None

    def update(self, view, limits) -> bool:
        first = self.n
        for k in range(self.n, view.lines_done):
            row = np.asarray(view.height_trace[k], np.float64)
            if np.isfinite(row).any():
                self.offset += float(np.nanmedian(row if self.before is None else row - self.before))
                self.z[k], self.before = row - self.offset, row
        self.n = view.lines_done
        if limits is None:
            limits = self._own_limits()
        if limits != self.limits:
            self.limits, first = limits, 0
        if first == self.n:
            return False
        lo, hi = self.limits
        z = self.z[first:self.n]
        index = np.clip(np.nan_to_num((z - lo) / (hi - lo)) * 255, 0, 255).astype(np.uint8)
        self.rgba[first:self.n] = np.where(np.isfinite(z)[..., None], _LUT[index], self.rgba[first:self.n])
        return True

    def _own_limits(self):
        """Running scan: limits from the data so far, moved only when they are off by more than 10 %."""
        z = self.z[:self.n]
        z = z[np.isfinite(z)]
        if z.size == 0:
            return self.limits or (0.0, 1.0)
        lo, hi = (float(v) for v in np.percentile(z, [0.5, 99.8]))
        hi = max(hi, lo + 1e-3)
        if self.limits is not None:
            a, b = self.limits
            if abs(lo - a) < 0.1 * (b - a) and abs(hi - b) < 0.1 * (b - a):
                return self.limits
        return lo, hi


def height_limits(session: Session) -> tuple[float, float]:
    """One pair of colour limits (nm) for all scans of a finished session, so colours compare and hold still."""
    z = np.concatenate([_levelled(v.height_trace).ravel() for v in session.views])
    z = z[np.isfinite(z)]
    if z.size == 0:
        return 0.0, 1.0
    lo, hi = (float(v) for v in np.percentile(z, [0.5, 99.8]))
    return lo, max(hi, lo + 1e-3)


# ----------------------------------------------------------------------------------------------------------
# tip as a picture
# ----------------------------------------------------------------------------------------------------------
def _tip_shape(tip: TipParams | TipMap, step: float, n: int) -> np.ndarray:
    """Kernel on a (2n + 1)^2 grid of `step` nm. A map is interpolated; outside it: very low."""
    if isinstance(tip, TipParams):
        return render_tip(tip, step, n)
    from scipy.ndimage import map_coordinates

    u = np.arange(-n, n + 1) * step / tip.pixel_size_nm
    hy, hx = (s // 2 for s in tip.kernel.shape)
    at = np.meshgrid(u + hy, u + hx, indexing="ij")
    return map_coordinates(tip.kernel.astype(float), at, order=1, cval=-1000.0)


@lru_cache(maxsize=64)
def _tip_picture(tip: TipParams | TipMap, colour: str, w: int, h: int) -> np.ndarray:
    """The tip itself, apex down, seen from slightly below. The kernel is the tip mirrored at the apex, hence the
    double flip. Every tip is drawn with the same box and view."""
    step, n = 0.5, int(_TIP_HALF_NM / 0.5)
    z = np.maximum(_tip_shape(tip, step, n), -_TIP_DEPTH_NM - 1e-6)
    z = -z[::-1, ::-1]
    u = np.arange(-n, n + 1) * step
    uu, vv = np.meshgrid(u, u)
    fig = Figure(figsize=(w / 100, h / 100), dpi=100)
    FigureCanvasAgg(fig)
    fig.patch.set_alpha(0)
    ax = fig.add_axes((-0.12, -0.2, 1.24, 1.4), projection="3d")
    ax.patch.set_alpha(0)
    shade = LightSource(azdeg=300, altdeg=35).hillshade(-z, vert_exag=0.35, dx=step, dy=step)
    base = np.array(to_rgb(colour))
    rgb = np.where(shade[..., None] < 0.6, base * (0.35 + 1.08 * shade[..., None]),
                   base + (1 - base) * (shade[..., None] - 0.6) * 1.2)
    face = np.dstack([np.clip(rgb, 0, 1), np.ones_like(z)])
    low = z < _TIP_DEPTH_NM                               # a cell is drawn if any of its corners is inside the box
    cell = low[:-1, :-1] | low[1:, :-1] | low[:-1, 1:] | low[1:, 1:]
    if isinstance(tip, TipMap):                           # nothing is drawn that the map does not know
        known = z <= min(tip.valid_depth_nm, _TIP_DEPTH_NM)
        cell = known[:-1, :-1] & known[1:, :-1] & known[:-1, 1:] & known[1:, 1:]
    face[:-1, :-1, 3] = cell
    ax.plot_surface(uu, vv, z, facecolors=face, rstride=1, cstride=1, linewidth=0, antialiased=False, shade=False)
    ax.set_xlim(-_TIP_HALF_NM, _TIP_HALF_NM)
    ax.set_ylim(-_TIP_HALF_NM, _TIP_HALF_NM)
    ax.set_zlim(0, _TIP_DEPTH_NM)
    ax.set_box_aspect((2 * _TIP_HALF_NM, 2 * _TIP_HALF_NM, _TIP_DEPTH_NM), zoom=1.3)
    ax.view_init(elev=-14, azim=-60)
    ax.set_axis_off()
    fig.canvas.draw()
    return np.asarray(fig.canvas.buffer_rgba()).copy()


# ----------------------------------------------------------------------------------------------------------
# the figure
# ----------------------------------------------------------------------------------------------------------
class SessionFigure:
    """limits: fixed colour limits in nm, None for a running scan. words: `AgentWords` or None. fig: a pyplot
    figure for a window (its size is set by the caller), None for export."""

    def __init__(self, *, limits=None, words=None, fig=None, dpi: float = 100.0):
        self.limits, self.words = limits, words
        self.fig = Figure(figsize=(W / 100, H / 100), dpi=dpi) if fig is None else fig
        if fig is None:
            FigureCanvasAgg(self.fig)
        self._rows: dict[int, _Rows] = {}
        self._key = self._back = None
        self._moving: list = []
        self.texts: dict[str, str] = {}
        self.redraws = 0                                  # number of full rebuilds
        self.fig.canvas.mpl_connect("resize_event", lambda event: setattr(self, "_key", None))

    # ---- public
    def draw(self, session: Session, *, scan: int | None = None, phase: str = "live", speed: float | None = None,
             note: str = "") -> np.ndarray:
        """scan: index of the scan shown (None: the newest). phase: a `Moment.phase`, or "live". speed: playback
        speed for the label. note: small text beside a paused scan. Returns the frame."""
        with matplotlib.rc_context({"font.family": [_font()], "text.color": _INK, "axes.edgecolor": _AXIS,
                                    "axes.linewidth": 1.0, "text.parse_math": False}):
            self._fit()
            if not session.views:
                return self._waiting()
            i = len(session.views) - 1 if scan is None else scan
            view = session.views[i]
            if i not in self._rows or self._rows[i].z.shape != view.height_trace.shape:
                self._rows[i] = _Rows(view)
            rows = self._rows[i]
            rows.update(view, self.limits)
            if phase == "compare" and len(session.views) > 1:
                key = ("compare", len(session.views))
                build = self._build_compare
                move = None
            else:
                tip, conf = tip_now(view)
                q = quality_now(view)
                told = tuple(tuple(r.items()) for r in story(session, self.words))
                key = ("scan", i, phase, scan_state(view), bool(note), told, tip, conf is None, len(view.events), rows.limits,
                       view.lines_done == 0, None if q is None else (q.alarm, q.goal, quality_value(q) is None,
                       q.parts.get("tip_state"), q.parts.get("limited_by")))
                build, move = self._build_scan, self._move_scan
            if key != self._key:
                self.fig.clear()
                self.fig.set_facecolor("white")
                self.texts, self._moving = {}, []
                build(session, i, phase, note)
                self.fig.canvas.draw()
                self._back = self.fig.canvas.copy_from_bbox(self.fig.bbox)
                self._key = key
                self.redraws += 1
            else:
                self.fig.canvas.restore_region(self._back)
            if move is not None:
                move(session, i, speed, note)
                renderer = self.fig.canvas.get_renderer()
                for artist in self._moving:
                    artist.set_visible(True)
                    artist.draw(renderer)
                    artist.set_visible(False)
            return np.asarray(self.fig.canvas.buffer_rgba())

    @property
    def stale(self) -> bool:
        """The picture is gone, for example after the window changed its size."""
        return self._key is None

    # ---- small helpers
    def _fit(self):
        """A window can have any size: change the dpi, not the inches, so text and boxes scale together."""
        w, h = self.fig.get_size_inches() * self.fig.dpi
        dpi = min(w / W, h / H) * 100
        if abs(dpi / self.fig.dpi - 1) > 0.002 and dpi > 10:
            self.fig.set_dpi(dpi)
            self.fig.set_size_inches(w / dpi, h / dpi, forward=False)
            self._key = None

    def _waiting(self):
        self.fig.clear()
        self._key = ("waiting",)
        self._text("waiting", W / 2, H / 2, "Waiting for the scan to start ...", 26, colour=_INK2, ha="center")
        self.fig.canvas.draw()
        return np.asarray(self.fig.canvas.buffer_rgba())

    def _text(self, name, x, y, text, size, *, colour=_INK, weight="normal", ha="left", va="center", style="normal",
              moving=False):
        t = self.fig.text(x / W, 1 - y / H, text, fontsize=size, color=colour, fontweight=weight, ha=ha, va=va,
                          fontstyle=style, zorder=10)
        if name:
            t.set_gid(name)
            self.texts[name] = text
        if moving:
            t.set_visible(False)
            self._moving.append(t)
        return t

    def _width(self, text, size, weight="normal", style="normal") -> float:
        prop = FontProperties(family=[_font()], size=size, weight=weight, style=style)
        w, _, _ = self.fig.canvas.get_renderer().get_text_width_height_descent(text, prop, False)
        return w * 100.0 / self.fig.dpi

    def _wrap(self, text, size, width, lines, **font) -> list[str]:
        """Text broken at spaces to at most `lines` lines; what does not fit is cut with an ellipsis."""
        out, line = [], ""
        todo = str(text).split()
        while todo:
            longer = (line + " " + todo[0]).strip()
            if self._width(longer, size, **font) <= width or not line:
                line = longer
                todo.pop(0)
                continue
            if len(out) == lines - 1:
                while line and self._width(line + " ...", size, **font) > width:
                    line = line.rsplit(" ", 1)[0] if " " in line else ""
                return out + [line + " ..."]
            out.append(line)
            line = ""
        return out + [line] if line else out

    def _chip(self, name, right, y, text, *, fill, ink, size=14.5):
        """Rounded label whose right edge is at `right`; returns its left edge."""
        w = self._width(text, size, "semibold") + 32
        x, y0, fw, fh = _px(right - w, y - 20, w, 40)
        self.fig.add_artist(FancyBboxPatch((x, y0), fw, fh, transform=self.fig.transFigure, mutation_aspect=W / H,
                                           boxstyle=f"round,pad=0,rounding_size={8 / W}", fc=fill[0], ec=fill[1], lw=1.5))
        self._text(name, right - w / 2, y, text, size, colour=ink, weight="semibold", ha="center")
        return right - w

    def _rule(self, x0, x1, y, colour=_LINE, lw=1.2):
        self.fig.add_artist(Line2D([x0 / W, x1 / W], [1 - y / H] * 2, color=colour, lw=lw, transform=self.fig.transFigure,
                                   solid_capstyle="butt"))

    def _image_axes(self, view, x, y, w, h):
        """Axes with the scan's aspect in the box, in data coordinates of pixels; returns (axes, px box)."""
        hd = view.header
        scale = min(w / hd.n_px, h / hd.n_lines)
        box = (x, y, hd.n_px * scale, hd.n_lines * scale)
        ax = self.fig.add_axes(_px(*box))
        ax.set(xlim=(0, hd.n_px), ylim=(hd.n_lines, 0), xticks=[], yticks=[])
        ax.set_anchor("NW")                              # a window of another shape must not stretch the scan
        return ax, box

    def _show_rows(self, ax, rows):
        ny, nx = rows.z.shape
        return ax.imshow(rows.rgba, extent=(0, nx, ny, 0), aspect="equal", interpolation="auto", origin="upper", zorder=1)

    def _mark_event(self, ax, ev, n_px, *, moving):
        """Red line with a white edge over the line at which the event was reported."""
        out = [ax.plot([0, n_px], [ev.line + 0.5] * 2, color=c, lw=w, zorder=z, gid="event_marker", scalex=False,
                       scaley=False)[0] for c, w, z in (("white", 5.5, 3), (_ALERT, 2.6, 4))]
        if moving:
            for a in out:
                a.set_visible(False)
                self._moving.append(a)

    def _scale_strip(self, view, limits, x, y, px_per_pixel):
        """Length bar and height colours below an image. The heights shown have their line offsets removed."""
        nm = view.header.pixel_size_nm
        want = 160 / px_per_pixel * nm
        mag = 10.0 ** math.floor(math.log10(want))
        length = next(m * mag for m in (5.0, 2.0, 1.0) if m * mag <= want * 1.001)
        wide = length / nm * px_per_pixel
        self._rule(x, x + wide, y, colour=_INK, lw=4)
        self._text("", x + wide + 14, y, f"{length:g} nm", 14.5)
        x1 = x + 400
        lo, hi = limits
        self._text("", x1, y, "Height, levelled", 14.5, ha="right", colour=_INK2)
        self._text("", x1 + 60, y, f"{lo:.0f}" if round(lo) else "0", 14.5, ha="right")
        ax = self.fig.add_axes(_px(x1 + 70, y - 9, 220, 18))
        ax.imshow(_LUT[None, :, :], aspect="auto")
        ax.set(xticks=[], yticks=[])
        self._text("", x1 + 300, y, f"{hi:.0f} nm", 14.5)

    # ---- header shared by both layouts
    def _header(self, session, title, sub, state):
        view = session.views[-1]
        self._text("title", 40, 50, title, 29, weight="bold")
        self._text("subtitle", 40 + self._width(title, 29, "bold") + 22, 54, sub, 18, colour=_INK2)
        x = W - 40
        if is_simulated(view):
            x = self._chip("simulated", x, 50, "SIMULATED SCAN", fill=("white", _INK), ink=_INK) - 14
        if truth_known(view):
            x = self._chip("truth", x, 50, "DEMO VALUES, TRUE TIP KNOWN", fill=("white", _ALERT), ink=_INK) - 14
        label, fill, ink = {"paused": ("PAUSED", _WARN, _INK), "finished": ("FINISHED", _INK, "white"),
                            "scanning": ("SCANNING", _BLUE, "white"),
                            "compare": ("COMPARISON", _INK, "white")}[state]
        self._chip("state", x, 50, label, fill=(fill, fill), ink=ink)
        self._rule(40, W - 40, 92)

    def _sources(self, view, x, y, width):
        """What is simulated, estimated or read from the truth."""
        meta = view.header.meta
        if truth_known(view):
            names = [f"{what}: {meta[k]}" for what, k in (("Tip", "estimator"), ("Quality", "quality")) if meta.get(k)]
            text = "Demo values, true tip known. " + "; ".join(names or ["Tip and quality read the simulated truth"])
        else:
            text = ("Scan simulated. " if is_simulated(view) else "") + "Tip and quality are estimates from the recorded lines"
            text += "; the true tip is not used." if meta.get("truth_access") is False else "."
        lines = self._wrap(text, 13.5, width, 2)
        for k, line in enumerate(lines):
            self._text("", x, y + 24 * (k - (len(lines) - 1) / 2), line, 13.5, colour=_INK2)
        self.texts["sources"] = text

    # ---- layout 1: one scan
    def _build_scan(self, session, i, phase, note):
        view, rows = session.views[i], self._rows[i]
        hd, state = view.header, "paused" if phase == "decided" else scan_state(view)
        sub = "first tip" if i == 0 else "same area, fresh tip"
        self._header(session, f"Scan {i + 1}", sub, state)
        self._note = None
        self._clock = self._text("clock", 968, 50, "", 18, ha="center", colour=_INK2, moving=True)

        ax, box = self._image_axes(view, 40, 112, 880, 880)
        self._im = self._show_rows(ax, rows)
        self._im.set_visible(False)
        self._moving.append(self._im)
        for ev in view.events:
            self._mark_event(ax, ev, hd.n_px, moving=True)
        if view.events:                                   # label beside the line, on the side with more room
            ev = view.events[-1]
            below = ev.line < 0.5 * hd.n_lines
            t = ax.text(0.985 * hd.n_px, ev.line + 0.5, f"Tip change detected, line {ev.line}", fontsize=16, ha="right",
                        va="top" if below else "bottom", fontweight="semibold", zorder=6, gid="event_label",
                        bbox={"boxstyle": "square,pad=0.3", "fc": "white", "ec": _ALERT, "lw": 1.6})
            t.set_transform(ax.transData + matplotlib.transforms.ScaledTranslation(0, (-0.12 if below else 0.12),
                                                                                  self.fig.dpi_scale_trans))
            t.set_visible(False)
            self._moving.append(t)
            self.texts["event_label"] = t.get_text()
        self._tipline, = ax.plot([0, hd.n_px], [0, 0], color=_BLUE, lw=3, zorder=5, scalex=False, scaley=False)
        self._tipline.set_visible(False)
        self._moving.append(self._tipline)

        left = hd.n_lines - view.lines_done               # unscanned part of the image: room for words
        if state == "paused" and left * box[3] / hd.n_lines > 230:
            y = box[1] + box[3] * (view.lines_done / hd.n_lines + 1) / 2 + 20
            decision = holds(view)[-1]["decision"]
            told = {t["row"]: t for t in story(session)}["decision"]
            big, small = (("Scan paused", "Waiting for a decision") if decision is None else
                          (told["main"], f"Decision by: {told['detail']}"))
            self._text("banner", box[0] + box[2] / 2, y - 22, big, 30, weight="bold", ha="center", moving=True)
            self._text("banner_detail", box[0] + box[2] / 2, y + 30, small, 19, ha="center", moving=True)
            if note:
                self._note = self._text("note", box[0] + box[2] / 2, y + 76, note, 14, ha="center", colour=_INK2, moving=True)
        self._scale_strip(view, rows.limits, box[0], 1030, box[2] / hd.n_px)

        self._still = state == "paused"
        self._story(session, 968, 112, W - 40 - 968)
        self._tips(view, _TIPS_Y)
        self._quality(session, i)
        self._sources(view, 968, 1052, W - 40 - 968)

    def _story(self, session, x, y, width):
        label_w = 150
        names = {"goal": "Goal", "noticed": "Noticed", "decision": "Decision", "result": "Result"}
        empty = {"goal": "None yet", "noticed": "Nothing so far", "decision": "None needed so far", "result": ""}
        rows = story(session, self.words)
        many = len(session.views) > 1
        ended = bool(rows[3]["main"])
        for k, r in enumerate(rows):
            if r["row"] == "result" and not ended:
                continue
            main, open_row = r["main"], not r["main"]
            waiting = r["row"] == "decision" and open_row and bool(r["detail"])
            if open_row:
                main = r["detail"] or empty[r["row"]]
            if k:
                self._rule(x, x + width, y - 11)
            self._text(f"{r['row']}_name", x, y + 16, names[r["row"]], 16, weight="semibold",
                       colour=_ALERT if r["alert"] else _INK2)
            if r["line"] is not None and r["row"] in ("noticed", "decision"):
                where = (f"scan {r['scan'] + 1}, " if many else "") + f"line {r['line']}"
                self._text(f"{r['row']}_where", x, y + 45, where, 13.5, colour=_INK2)
            strong = not open_row or waiting
            size, weight = (19, "semibold") if strong else (17, "normal")
            lines = self._wrap(main, size, width - label_w, 2, weight=weight)
            for line in lines:
                self._text("", x + label_w, y + 16, line, size, weight=weight, colour=_INK if strong else _INK2)
                y += 31
            self.texts[f"{r['row']}_main"] = main
            if r["detail"] and not open_row:
                for line in self._wrap(r["detail"], 15, width - label_w, 2):
                    self._text("", x + label_w, y + 14, line, 15, colour=_INK2)
                    y += 27
                self.texts[f"{r['row']}_detail"] = r["detail"]
            room = int((_TIPS_Y - 14 - y - 29) // 26)         # lines left above the tip panels
            if r["quote"] and room > 0 and not (ended and r["row"] == "decision"):
                y += 4
                lines = self._wrap(r["quote"], 14.5, width - label_w - 18, min(room, 5))
                top = y
                self._text("", x + label_w + 18, y + 13, "The agent's words:", 13.5, colour=_INK2)
                y += 25
                for line in lines:
                    self._text("", x + label_w + 18, y + 13, line, 14.5)
                    y += 26
                self.fig.add_artist(Rectangle(_px(x + label_w, top, 4, y - top)[:2], 4 / W, (y - top) / H, fc=_BLUE,
                                              ec="none", transform=self.fig.transFigure))
                self.texts[f"{r['row']}_quote"] = " ".join(lines)
            y += 22

    def _tips(self, view, y):
        x, w = 968, 444
        self._rule(x, W - 40, y - 8)
        known = truth_known(view)
        tip, conf = tip_now(view)
        hd = view.header
        before = view.events and tip is None
        if known:
            tag = "true tip, demo value"
        elif tip is not None and conf is None:
            tag = "as delivered, not measured yet"
        else:
            tag = "estimate"
        panels = (("now", x, "Tip now", tag if tip is not None else "", tip, _BLUE),
                  ("fresh", x + w + 24, "Fresh tip", "as delivered", hd.nominal_tip, _GREY))
        for name, px, title, tag, shape, colour in panels:
            self._text(f"tip_{name}_title", px, y + 16, title, 17, weight="semibold")
            self._text(f"tip_{name}_tag", px + self._width(title, 17, "semibold") + 12, y + 17, tag, 14.5, colour=_INK2)
            if shape is None:
                said = "No estimate" + (f" since line {view.events[-1].line}" if before else " yet")
                self._text("tip_now_none", px + w / 2, y + 122, said, 18, colour=_INK2, ha="center")
                if before:
                    self._text("", px + w / 2, y + 154, "The old tip shape no longer holds", 14.5, colour=_INK2, ha="center")
                continue
            ax = self.fig.add_axes(_px(px + 110, y + 36, w - 110, 200), label=f"tip_{name}")
            ax.imshow(_tip_picture(shape, colour, 2 * (w - 110), 400), aspect="equal", interpolation="antialiased")
            ax.set_axis_off()
            self._text(f"tip_{name}_radius", px, y + 112, f"{shape.effective_radius_nm:.0f} nm", 27, weight="semibold")
            self._text("", px, y + 145, "radius", 14.5, colour=_INK2)
            if shape.lobes:
                n = len(shape.lobes)
                self._text("", px, y + 172, f"+ {n} extra contact" + ("s" if n > 1 else ""), 14.5, colour=_INK2)
        self._text("", W - 40, y + 17, f"same scale, {2 * _TIP_HALF_NM:.0f} nm wide", 13.5, ha="right", colour=_INK2)

    def _quality(self, session, i):
        view = session.views[i]
        n = view.header.n_lines
        x, y, w, h = _PLOT
        self._rule(968, W - 40, y - 56)
        q = quality_now(view)
        value = None if q is None else quality_value(q)
        self._text("quality_title", 968, y - 34, "Quality", 17, weight="semibold")
        tag = "demo value" if truth_known(view) else "estimate"
        self._text("quality_tag", 968 + self._width("Quality", 17, "semibold") + 12, y - 33,
                   f"{tag}, 1 is perfect", 14.5, colour=_INK2)
        ax = self.fig.add_axes(_px(x, y, w, h), label="quality")
        ax.set(xlim=(0, n), ylim=(0, 1.04), yticks=[0, 0.5, 1])
        ax.tick_params(labelsize=13.5, colors=_INK2, length=0)
        ax.grid(True, axis="y", color=_LINE, lw=1)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.set_xticks([0, n // 4, n // 2, 3 * n // 4, n], ["0", str(n // 4), str(n // 2), str(3 * n // 4), f"line {n}"])
        if i:                                             # the first scan stays visible behind the new one
            old = np.array([self._value_at(session.views[0], k) for k in range(session.views[0].header.n_lines)])
            ax.plot(np.arange(old.size), old, color=_AXIS, lw=2.5, zorder=2)
            end = session.views[0].lines_done
            ax.axvline(end, color=_AXIS, lw=1.5, ls=(0, (3, 3)), ymax=0.9)
            ax.text(end + n * 0.012, 0.12, "scan 1 ended", fontsize=13.5, color=_INK2)
        for ev in view.events:
            ax.axvline(ev.line, color=_ALERT, lw=2.2, zorder=3, gid="event_marker")
        self._goal_line, = ax.plot([], [], color=_INK, lw=1.6, ls=(0, (4, 3)), zorder=4)
        self._curve, = ax.plot([], [], color=_BLUE, lw=3.2, zorder=5, solid_capstyle="round", gid="quality_curve")
        for a in (self._goal_line, self._curve):
            a.set_visible(False)
            self._moving.append(a)
        x1 = x + w + 28
        if value is None:
            self._number = None
            self._text("quality_none", x1, y + 22, "No number", 18, colour=_INK2)
            since = "the tip change" if view.events else "the start"
            state = q.parts.get("state", "") if q is not None else ""
            if "64 valid lines" in state:
                self._text("", x1, y + 52, "64 lines needed", 14.5, colour=_INK2)
                self._text("", x1, y + 76, f"since {since}", 14.5, colour=_INK2)
        else:
            bad = q.goal is not None and value < q.goal
            self._number = self._text("quality_value", x1, y + 18, "", 34, weight="semibold", moving=True)
            if q.goal is not None:
                self._text("quality_goal", x1, y + 62, "below goal" if bad else "goal met", 17, weight="semibold",
                           colour=_ALERT if bad else _GOOD)
            withheld = str(q.parts.get("tip_state", "")).startswith("withheld")
            why = ("tip not graded" if withheld else {"tip": "limited by the tip", "within": "limited by noise, speed"}
                   .get(q.parts.get("limited_by"), ""))
            self._text("quality_why", x1, y + 92, why, 14.5, colour=_INK2)
        if q is not None and q.goal is not None:
            self._text("quality_minimum", x1, y + 120, f"- -  minimum {q.goal:.2f}", 14.5)

    @staticmethod
    def _value_at(view, k) -> float:
        q = view.quality[k] if k < len(view.quality) and view.quality[k].line == k else None
        value = None if q is None else quality_value(q)
        return math.nan if value is None else value

    def _move_scan(self, session, i, speed, note):
        view, rows = session.views[i], self._rows[i]
        hd, n = view.header, view.lines_done
        self._im.set_data(rows.rgba)
        if self._note is not None:
            self._note.set_text(note)
            self.texts["note"] = note
        self._tipline.set_ydata([n, n])
        self._tipline.set_alpha(1.0 if view.end is None and 0 < n < hd.n_lines and not self._still else 0.0)
        if n:
            t = view.t_start_s[n - 1] + np.nan_to_num(view.line_duration_s[n - 1])
            clock = f"{int(t // 60)}:{int(t % 60):02d} min" if math.isfinite(t) else "no clock"
        else:
            clock = "0:00 min"
        text = f"Line {n} of {hd.n_lines}    Scan time {clock}"
        if speed is not None:
            text += f"    Playback {speed:.3g}x"
        self._clock.set_text(text)
        self.texts["clock"] = text
        if view.quality:
            at = np.full(hd.n_lines, math.nan)
            goal = np.full(hd.n_lines, math.nan)
            for q in view.quality:
                value = quality_value(q)
                at[q.line] = math.nan if value is None else value
                goal[q.line] = math.nan if q.goal is None else q.goal
            self._curve.set_data(np.arange(hd.n_lines), at)
            self._goal_line.set_data(np.arange(hd.n_lines), goal)
        q = quality_now(view)
        if self._number is not None and q is not None:
            self.texts["quality_value"] = f"{quality_value(q):.2f}"
            self._number.set_text(self.texts["quality_value"])

    # ---- layout 2: first and last scan side by side
    def _build_compare(self, session, i, phase, note):
        last = len(session.views) - 1
        pair = (0, last)
        for k in pair:
            if k not in self._rows:
                self._rows[k] = _Rows(session.views[k])
            self._rows[k].update(session.views[k], self.limits)
        a, b = (session.views[k] for k in pair)
        self._header(session, "Before and after", "the same area, scanned twice", "compare")
        rows_told = {r["row"]: r for r in story(session, self.words)}
        goal = rows_told["goal"]["main"]
        if goal:
            self._text("goal_main", 40, 122, "Goal: " + " ".join(self._wrap(goal, 18, W - 160, 1)), 18)
        zoom = self._zoom_box(a, b, self._rows[0].z, self._rows[last].z)
        for view, k, x in ((a, 0, 40), (b, last, 980)):
            changed = bool(view.events)
            title = f"Scan {k + 1}: " + (f"tip change detected at line {view.events[-1].line}" if changed else
                                         "fresh tip, no tip change detected" if k else "first tip")
            self._text(f"compare_title_{k}", x, 166, title, 20, weight="semibold")
            ax, box = self._image_axes(view, x, 194, 590, 590)
            self._show_rows(ax, self._rows[k])
            for ev in view.events:
                self._mark_event(ax, ev, view.header.n_px, moving=False)
            if view.lines_done < 0.7 * view.header.n_lines:
                mid = (view.lines_done + view.header.n_lines) / 2
                ax.text(view.header.n_px / 2, mid, {"tip_exchange": "Stopped here for the tip exchange"}.get(
                    view.end.reason if view.end else "", "Not scanned"), fontsize=17, ha="center", va="center", color=_INK2)
            xn = x + box[2] + 26
            tip, conf = tip_now(view)
            q = quality_now(view)
            value = None if q is None else quality_value(q)
            tag = "demo value" if truth_known(view) else "estimate"
            shown = (("Quality", "none" if value is None else f"{value:.2f}",
                      "no number after the" if value is None and changed else tag,
                      "tip change" if value is None and changed else ""),
                     ("Tip radius", "unknown" if tip is None else f"{tip.effective_radius_nm:.0f} nm",
                      "no estimate after the" if tip is None and changed else "true, demo value" if truth_known(view) else
                      "as delivered" if conf is None else "estimate", "tip change" if tip is None and changed else ""),
                     ("Lines", f"{view.lines_done}", f"of {view.header.n_lines}", ""))
            for j, (name, number, line1, line2) in enumerate(shown):
                y = 212 + 168 * j
                self._text("", xn, y, name, 16, colour=_INK2)
                self._text(f"compare_{name.split()[0].lower()}_{k}", xn, y + 42, number, 28, weight="semibold")
                self._text("", xn, y + 80, line1, 14.5, colour=_INK2)
                self._text("", xn, y + 103, line2, 14.5, colour=_INK2)
            if zoom is not None:
                x0, y0, nx, ny = zoom
                for c, lw in (("white", 5), (_BLUE, 2.4)):
                    ax.add_patch(Rectangle((x0, y0), nx, ny, fill=False, ec=c, lw=lw, zorder=6))
                self._text("", x, 808, f"Enlarged: lines {y0} to {y0 + ny - 1}, the same spot in both scans", 15, colour=_INK2)
                big = self.fig.add_axes(_px(x, 826, 900, 900 * ny / nx), label=f"zoom_{k}")
                z = self._rows[k].rgba[y0:y0 + ny, x0:x0 + nx]
                big.imshow(z, extent=(x0, x0 + nx, y0 + ny, y0), aspect="auto", interpolation="nearest")
                big.set(xticks=[], yticks=[])
                for s in big.spines.values():
                    s.set(edgecolor=_BLUE, linewidth=2.4)
        self._sources(b, 40, 1048, 900)
        quote = rows_told["result"]["quote"]
        if quote:
            for k, line in enumerate(self._wrap("The agent's words: " + quote, 14, 900, 2)):
                self._text("", 980, 1036 + 25 * k, line, 14)
            self.texts["result_quote"] = quote

    @staticmethod
    def _zoom_box(a, b, za, zb):
        """(x0, y0, nx, ny): the last lines (up to 44) of the first scan, at the columns where the two scans differ most.
        None if they cannot be compared line by line."""
        if za.shape != zb.shape or a.header.pixel_size_nm != b.header.pixel_size_nm:
            return None
        ny = min(44, a.lines_done, b.lines_done, za.shape[1] * 185 // 900)
        nx = min(int(round(ny * 900 / 185)), za.shape[1])
        if ny < 8 or 900 * ny / nx > 190:
            return None
        y0 = min(a.lines_done, b.lines_done) - ny
        diff = np.nan_to_num(np.abs(za[y0:y0 + ny] - zb[y0:y0 + ny])).sum(axis=0)
        total = np.concatenate([[0.0], np.cumsum(diff)])
        return int(np.argmax(total[nx:] - total[:-nx])), y0, nx, ny
