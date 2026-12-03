"""Animated scenes for reveal.js, recorded from a real Python run (no video, no JS).

Draw shapes into a `Scene`, call `snap()` to record a frame, change the shapes,
`snap()` again, and so on. A shape is "the same thing" across frames when it has
the same id. Rendering turns the frames into per-shape CSS @keyframes that play
when the slide becomes current (re-entering the slide replays them).

    s = Scene(400, 300)
    s.rect("floor", 0, 290, 400, 10, fill="#cbd2d9")
    y, v = 20.0, 0.0
    while ...:
        s.circle("ball", 200, y, 12, fill="#2f6fde")
        s.snap()
        ...
    print("```{=html}\\n" + s.html("auto") + "\\n```")

`s.at(i)` is a static snapshot of frame i; it has `.html()`, so it can go into
`Group(...)` inside a step-through `Step`.

Coordinates are SVG user units, y pointing down. Position (x, y) and rotation
are animated through a CSS transform; fill, stroke and opacity are animated
directly. Everything else (radius, size, points, text) is fixed per shape id:
to change a text, use a new id (see `label`).
"""
from __future__ import annotations

import copy
import html
import itertools
import sys
from dataclasses import dataclass, field

_IDS = itertools.count()
# scenes made live in the browser (Pyodide) share the page with scenes built into the
# slides: give them a different id prefix so their generated CSS never collides
_PREFIX = "mvl" if sys.platform == "emscripten" else "mvs"

# style keys that become plain SVG attributes (static) vs animated CSS properties
_ANIM = ("fill", "stroke", "opacity")


def _esc(v) -> str:
    return html.escape(str(v))


def _num(v) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


@dataclass
class _Shape:
    kind: str                     # circle | rect | line | poly | text
    geom: dict                    # static geometry, drawn relative to (0, 0)
    x: float = 0.0
    y: float = 0.0
    rot: float = 0.0
    style: dict = field(default_factory=dict)
    order: int = 0                # draw order (first time the id was seen)
    smooth: bool = True           # linear motion between frames (else jumps)

    def anim_state(self):
        t = f"translate({_num(self.x)}px,{_num(self.y)}px)"
        if self.rot:
            t += f" rotate({_num(self.rot)}deg)"
        return (t,) + tuple(self.style.get(k) for k in _ANIM)


class Scene:
    """A list of frames of 2D shapes, rendered as an SVG that animates itself."""

    def __init__(self, w, h, *, width=None, bg="#ffffff", border=True, fps=12,
                 hold=1.5, delay=0.3, loop=False, caption=None):
        self.w, self.h = w, h
        self.width = width or w                    # displayed width, px
        self.bg, self.border = bg, border
        self.fps, self.hold, self.delay, self.loop = fps, hold, delay, loop
        self.caption = caption
        self._cur: dict[str, _Shape] = {}
        self._order = itertools.count()
        self.frames: list[dict[str, _Shape]] = []
        self.uid = f"{_PREFIX}{next(_IDS)}"

    # --- drawing (each call adds a shape or updates the one with that id) ----
    def _put(self, id, kind, geom, x, y, rot, style, smooth):
        old = self._cur.get(id)
        order = old.order if old else next(self._order)
        if old and old.kind == kind:  # keep previous style unless overridden
            style = {**old.style, **style}
        self._cur[id] = _Shape(kind, geom, x, y, rot, style, order, smooth)
        return self

    def circle(self, id, cx, cy, r, *, smooth=True, **style):
        return self._put(id, "circle", {"r": r}, cx, cy, 0, style, smooth)

    def rect(self, id, x, y, w, h, *, rx=0, smooth=True, **style):
        return self._put(id, "rect", {"width": w, "height": h, "rx": rx}, x, y, 0, style, smooth)

    def line(self, id, x1, y1, x2, y2, *, smooth=True, **style):
        style.setdefault("stroke", "#1f2933")
        return self._put(id, "line", {"x2": x2 - x1, "y2": y2 - y1}, x1, y1, 0, style, smooth)

    def poly(self, id, points, x=0, y=0, *, rot=0, closed=True, smooth=True, **style):
        """Polygon (or polyline with closed=False) with points relative to (x, y)."""
        pts = " ".join(f"{_num(float(a))},{_num(float(b))}" for a, b in points)
        return self._put(id, "poly" if closed else "polyline", {"points": pts},
                         x, y, rot, style, smooth)

    def text(self, id, x, y, txt, *, size=18, anchor="start", smooth=True, **style):
        style.setdefault("fill", "#1f2933")
        return self._put(id, "text", {"txt": str(txt), "size": size, "anchor": anchor},
                         x, y, 0, style, smooth)

    def label(self, id, x, y, txt, **kw):
        """Text whose content changes between frames: one hidden shape per distinct
        value, only the current one shown."""
        key = f"{id}::{txt}"
        for k in [k for k in self._cur if k.startswith(id + "::") and k != key]:
            self._cur[k].style["opacity"] = 0
        return self.text(key, x, y, txt, smooth=False, opacity=1, **kw)

    def grid(self, id, cells, palette, *, x=0, y=0, cell=20, gap=1):
        """2D list of keys -> coloured squares (pixels, maze cells). Ids are id-r-c."""
        for r, row in enumerate(cells):
            for c, v in enumerate(row):
                self.rect(f"{id}-{r}-{c}", x + c * cell, y + r * cell, cell - gap, cell - gap,
                          fill=palette.get(v, v), smooth=False)
        return self

    def hide(self, id):
        if id in self._cur:
            self._cur[id].style["opacity"] = 0
        return self

    def remove(self, id):
        self._cur.pop(id, None)
        return self

    def snap(self, times=1) -> int:
        """Record the current picture as the next frame (`times` frames for a pause).
        Returns the index of the (last) frame recorded."""
        for _ in range(times):
            self.frames.append(copy.deepcopy(self._cur))
        return len(self.frames) - 1

    # --- rendering -----------------------------------------------------------
    def _svg_shape(self, sid, s: _Shape, cls="", style_extra="") -> str:
        g, st = s.geom, dict(s.style)
        attrs = []
        for k, v in st.items():
            if k in _ANIM or v is None:
                continue
            attrs.append(f'{k.replace("_", "-")}="{_esc(v)}"')
        anim = s.anim_state()
        css = f"transform:{anim[0]};" + "".join(
            f"{k}:{v};" for k, v in zip(_ANIM, anim[1:]) if v is not None) + style_extra
        a = " ".join(attrs)
        c = f' class="{cls}"' if cls else ""
        d = ""  # no per-shape data-id: reveal's auto-animate would fight the CSS transforms
        if s.kind == "circle":
            return f'<circle{c}{d} r="{_num(g["r"])}" style="{css}" {a}/>'
        if s.kind == "rect":
            return (f'<rect{c}{d} width="{_num(g["width"])}" height="{_num(g["height"])}" '
                    f'rx="{_num(g["rx"])}" style="{css}" {a}/>')
        if s.kind == "line":
            return f'<line{c}{d} x1="0" y1="0" x2="{_num(g["x2"])}" y2="{_num(g["y2"])}" style="{css}" {a}/>'
        if s.kind in ("poly", "polyline"):
            tag = "polygon" if s.kind == "poly" else "polyline"
            return f'<{tag}{c}{d} points="{g["points"]}" style="{css}" {a}/>'
        if s.kind == "text":
            return (f'<text{c}{d} font-size="{g["size"]}" text-anchor="{g["anchor"]}" '
                    f'dominant-baseline="middle" style="{css}" {a}>{_esc(g["txt"])}</text>')
        raise ValueError(s.kind)

    def _wrap(self, body: str, extra_css="", cls="") -> str:
        H = self.h * self.width / self.w
        border = "border:2px solid #cbd2d9;border-radius:8px;" if self.border else ""
        cap = (f'<div class="mv-scap">{self.caption}</div>' if self.caption else "")
        return (f'<div class="memviz mv-scene {cls}" id="{self.uid}" '
                f'style="width:{self.width}px">'
                + (f"<style>{extra_css}</style>" if extra_css else "")
                + f'<svg width="{self.width}" height="{H:.0f}" viewBox="0 0 {self.w} {self.h}" '
                f'style="background:{self.bg};{border}display:block;box-sizing:border-box">' + body + "</svg>" + cap
                + "</div>")

    def at(self, i: int) -> "_Snapshot":
        """Static picture of frame i, usable inside Group(...)."""
        return _Snapshot(self, i)

    def _static(self, i) -> str:
        fr = self.frames[i]
        return "".join(self._svg_shape(k, s) for k, s in sorted(fr.items(), key=lambda kv: kv[1].order))

    def html(self, mode="auto", *, start=0, end=None) -> str:
        """mode="auto": plays on slide entry. mode="still": the last frame only.
        `start`/`end` play only part of the recording."""
        frames = self.frames[start:end]
        if not frames:
            raise ValueError("Scene has no frames: call snap()")
        if mode == "still":
            return self.at(start + len(frames) - 1).html()
        n = len(frames)
        dt = 1 / self.fps
        play = (n - 1) * dt
        total = play + (0 if self.loop else self.hold) or dt
        ids = {}
        for f in frames:
            for k, s in f.items():
                ids.setdefault(k, s)
        css, body = [], []
        for j, (sid, first) in enumerate(sorted(ids.items(), key=lambda kv: kv[1].order)):
            states = []
            last = None
            for f in frames:
                s = f.get(sid)
                if s is None:  # absent: invisible at its first-seen position
                    ref = last or first
                    st = ref.anim_state()
                    states.append((st[0],) + st[1:3] + ("0",))
                else:
                    last = s
                    st = s.anim_state()
                    states.append(st[:3] + (st[3] if st[3] is not None else "1",))
            if all(st == states[0] for st in states):
                body.append(self._svg_shape(sid, frames[0].get(sid) or first,
                                            style_extra="" if sid in frames[0] else "opacity:0;"))
                continue
            name = f"{self.uid}k{j}"
            keys = []
            for i, st in enumerate(states):
                prev = states[i - 1] if i else None
                nxt = states[i + 1] if i + 1 < n else None
                if i in (0, n - 1) or st != prev or (first.smooth and st != nxt):
                    pct = 100 * i * dt / total
                    keys.append(f"{pct:.3f}%{{transform:{st[0]};"
                                + "".join(f"{k}:{v};" for k, v in zip(_ANIM, st[1:]) if v is not None)
                                + "}")
            if not self.loop:
                st = states[-1]
                keys.append("100%{transform:" + st[0] + ";"
                            + "".join(f"{k}:{v};" for k, v in zip(_ANIM, st[1:]) if v is not None) + "}")
            css.append(f"@keyframes {name}{{{''.join(keys)}}}")
            timing = "linear" if first.smooth else "step-end"
            reps = "infinite" if self.loop else "1"
            css.append(f".reveal section.present #{self.uid} .{name}{{animation:{name} {total:.3f}s "
                       f"{timing} {self.delay:.2f}s {reps} both}}")
            shape0 = frames[0].get(sid)
            extra = "" if shape0 is not None else "opacity:0;"
            body.append(self._svg_shape(sid, shape0 or first, cls=name, style_extra=extra))
        # inside a fragment that isn't shown yet: hold the first frame, so the animation
        # starts when the fragment appears rather than when the slide was entered
        css.append(f".reveal section.present .fragment:not(.visible) #{self.uid} *{{animation:none}}")
        return self._wrap("".join(body), "".join(css), cls="mv-sauto")


class _Snapshot:
    def __init__(self, scene: Scene, i: int):
        self.scene, self.i = scene, i

    def html(self) -> str:
        return self.scene._wrap(self.scene._static(self.i))
