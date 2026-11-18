"""memviz — memory-model diagrams for reveal.js auto-animate slides.

Build one `Diagram` per execution step. Every box gets a stable `data-id`
derived from its name, so when consecutive slides carry `auto-animate`,
reveal.js morphs boxes (position, size, colour) between steps instead of
cutting. Arrows are redrawn per step and fade in.

Typical use inside a Quarto deck (cell with `output: asis`):

    from memviz import Diagram, Ref, Step, slides

    def state(a):
        d = Diagram()
        d.frame("main").var("a", a)
        return d

    print(slides("Pass by value", CODE, "c", [
        Step("6", state(5), "`a` lives in main's frame"),
        ...
    ]))
"""

from __future__ import annotations

import argparse
import html
import itertools
from dataclasses import dataclass, field
from pathlib import Path

_MARKER_IDS = itertools.count()

__all__ = ["Diagram", "Frame", "Ref", "Step", "slides"]

# Layout constants (px, in reveal.js slide coordinates)
ROW_H = 58
FRAME_HEAD = 34
FRAME_PAD = 10
FRAME_GAP = 16
NAME_W = 120
VAL_W = 150
CELL_W = 80
OBJ_HEAD = 26
OBJ_GAP = 34


def _esc(v) -> str:
    return html.escape(str(v))


def _cell_w(c) -> float:
    if isinstance(c, Ref):
        return CELL_W
    return max(CELL_W, 16 * len(str(c)) + 22)


def _slug(s: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in str(s))


@dataclass(frozen=True)
class Ref:
    """A cell or variable value that points at another box (by its id)."""

    target: str


@dataclass
class _Box:
    id: str
    x: float
    y: float
    w: float
    h: float


@dataclass
class _Var:
    name: str
    value: object
    addr: str | None
    highlight: bool


@dataclass
class Frame:
    name: str
    active: bool = False
    vars: list[_Var] = field(default_factory=list)

    def var(self, name, value="", *, addr=None, highlight=False) -> "Frame":
        """Add a variable. `value` may be a plain value or a `Ref("obj_id")`
        (or a ref to another var: `Ref("frame.var")`)."""
        self.vars.append(_Var(name, value, addr, highlight))
        return self


@dataclass
class _Obj:
    id: str
    label: str
    cells: list
    highlight: set[int]
    pos: tuple[float, float] | None
    garbage: bool


class Diagram:
    """One snapshot of memory: a stack column of frames and a heap column."""

    def __init__(self, width=640, height=520, *, heap=True,
                 stack_title="Stack", heap_title="Heap", stack_w=None):
        self.width, self.height = width, height
        self.heap = heap
        self.stack_title, self.heap_title = stack_title, heap_title
        self.stack_w = stack_w or (NAME_W + VAL_W + 2 * FRAME_PAD)
        self._addr_w = 0
        self.frames: list[Frame] = []
        self.objs: list[_Obj] = []

    # --- building -------------------------------------------------------
    def frame(self, name, *, active=False) -> Frame:
        f = Frame(name, active)
        self.frames.append(f)
        return f

    def obj(self, id, cells, *, label=None, highlight=(), pos=None,
            garbage=False) -> "Diagram":
        """Heap object. `cells` is a list (shown as indexed slots) or a single
        value. `pos=(dx, dy)` overrides auto placement inside the heap area.
        `garbage=True` greys it out (unreachable)."""
        if not isinstance(cells, list):
            cells, label = [cells], label if label is not None else ""
        self.objs.append(_Obj(id, label if label is not None else "list",
                              cells, set(highlight), pos, garbage))
        return self

    # --- layout ---------------------------------------------------------
    def _layout(self):
        boxes: dict[str, _Box] = {}
        if any(v.addr for f in self.frames for v in f.vars) and not self._addr_w:
            self._addr_w = 78
            self.stack_w += self._addr_w
        y = 32
        for f in self.frames:
            h = FRAME_HEAD + len(f.vars) * ROW_H + FRAME_PAD
            boxes[f"fr:{f.name}"] = _Box(f"fr:{f.name}", 0, y, self.stack_w, h)
            for i, v in enumerate(f.vars):
                vy = y + FRAME_HEAD + i * ROW_H
                boxes[f"{f.name}.{v.name}"] = _Box(
                    f"{f.name}.{v.name}", FRAME_PAD + NAME_W, vy + 4,
                    VAL_W, ROW_H - 8)
            y += h + FRAME_GAP

        hx0 = self.stack_w + 110
        hy = 32
        for o in self.objs:
            w = sum(_cell_w(c) for c in o.cells) or CELL_W
            h = OBJ_HEAD + ROW_H
            if o.pos is not None:
                x, yy = hx0 + o.pos[0], 32 + o.pos[1]
            else:
                x, yy = hx0, hy
                hy += h + OBJ_GAP
            boxes[o.id] = _Box(o.id, x, yy, w, h)
        return boxes

    # --- rendering ------------------------------------------------------
    def html(self) -> str:
        b = self._layout()
        out = [f'<div class="memviz" data-id="memviz" style="width:{self.width}px;'
               f'height:{self.height}px">']
        out.append(f'<div class="mv-title" data-id="mv-st" style="left:0;top:0">'
                   f'{_esc(self.stack_title)}</div>')
        if self.heap:
            out.append(f'<div class="mv-title" data-id="mv-ht" style="left:'
                       f'{self.stack_w + 110}px;top:0">{_esc(self.heap_title)}</div>')

        arrows: list[tuple[tuple[float, float], str, str]] = []

        for f in self.frames:
            fb = b[f"fr:{f.name}"]
            cls = "mv-frame active" if f.active else "mv-frame"
            out.append(f'<div class="{cls}" data-id="fr-{_slug(f.name)}" '
                       f'style="left:{fb.x}px;top:{fb.y}px;width:{fb.w}px;height:{fb.h}px">'
                       f'<span class="mv-fname">{_esc(f.name)}</span></div>')
            for v in f.vars:
                vb = b[f"{f.name}.{v.name}"]
                key = f"{_slug(f.name)}-{_slug(v.name)}"
                out.append(f'<div class="mv-name" data-id="vn-{key}" style="left:'
                           f'{FRAME_PAD}px;top:{vb.y}px;width:{NAME_W - 8}px;'
                           f'height:{vb.h}px">{_esc(v.name)}</div>')
                is_ref = isinstance(v.value, Ref)
                cls = "mv-val" + (" hl" if v.highlight else "") + (" ref" if is_ref else "")
                txt = "&bull;" if is_ref else _esc(v.value)
                out.append(f'<div class="{cls}" data-id="vv-{key}" style="left:{vb.x}px;'
                           f'top:{vb.y}px;width:{vb.w}px;height:{vb.h}px">{txt}</div>')
                if v.addr:
                    out.append(f'<div class="mv-addr" data-id="va-{key}" style="left:'
                               f'{vb.x + vb.w + 6}px;top:{vb.y}px;height:{vb.h}px">'
                               f'{_esc(v.addr)}</div>')
                if is_ref:
                    arrows.append(((vb.x + vb.w - 14, vb.y + vb.h / 2), v.value.target, key))

        for o in self.objs:
            ob = b[o.id]
            cls = "mv-obj" + (" garbage" if o.garbage else "")
            out.append(f'<div class="{cls}" data-id="ob-{_slug(o.id)}" style="left:{ob.x}px;'
                       f'top:{ob.y}px;width:{ob.w}px;height:{ob.h}px">'
                       f'<span class="mv-olabel">{_esc(o.label)}</span></div>')
            cx = ob.x
            for i, c in enumerate(o.cells):
                cw, cy = _cell_w(c), ob.y + OBJ_HEAD
                is_ref = isinstance(c, Ref)
                ccls = "mv-cell" + (" hl" if i in o.highlight else "") + (" ref" if is_ref else "")
                txt = "&bull;" if is_ref else _esc(c)
                idx = f'<span class="mv-idx">{i}</span>' if len(o.cells) > 1 or o.label == "list" else ""
                out.append(f'<div class="{ccls}" data-id="oc-{_slug(o.id)}-{i}" style="left:{cx}px;'
                           f'top:{cy}px;width:{cw}px;height:{ROW_H}px">{txt}{idx}</div>')
                if is_ref:
                    arrows.append(((cx + cw / 2, cy + ROW_H / 2), c.target, f"{_slug(o.id)}-{i}"))
                cx += cw

        out.append(self._svg_arrows(arrows, b))
        out.append("</div>")
        return "".join(out)

    def _svg_arrows(self, arrows, b) -> str:
        # unique per diagram: url(#id) resolving into a hidden slide draws nothing
        mid = f"mv-head-{next(_MARKER_IDS)}"
        paths = []
        for (sx, sy), target, key in arrows:
            if target not in b:
                raise KeyError(f"memviz: arrow target {target!r} not in diagram")
            t = b[target]
            if target in self._var_ids():
                # pointer to a stack variable: loop out to the right and back
                ex, ey = t.x + t.w, t.y + t.h / 2
                bulge = max(sx, ex) + 70
                d = f"M{sx},{sy} C{bulge},{sy} {bulge},{ey} {ex + 4},{ey}"
            elif t.x > sx + 40:
                ex, ey = t.x, t.y + OBJ_HEAD + ROW_H / 2
                mx = (sx + ex) / 2
                d = f"M{sx},{sy} C{mx},{sy} {mx},{ey} {ex - 3},{ey}"
            elif t.y + t.h < sy:
                # heap -> heap above: rise from cell into target bottom
                ex, ey = t.x + min(t.w / 2, 30), t.y + t.h + 14
                d = f"M{sx},{sy} C{sx},{(sy + ey) / 2} {ex},{(sy + ey) / 2} {ex},{ey + 3}"
            else:
                # heap -> heap below: drop from cell into target top
                ex, ey = t.x + min(t.w / 2, 30), t.y
                d = f"M{sx},{sy} C{sx},{(sy + ey) / 2} {ex},{(sy + ey) / 2} {ex},{ey - 3}"
            paths.append(f'<path d="{d}" marker-end="url(#{mid})"/>')
        return (f'<svg class="mv-arrows" width="{self.width}" height="{self.height}" '
                f'viewBox="0 0 {self.width} {self.height}" aria-hidden="true">'
                f'<defs><marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" '
                'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                '<path d="M0,0 L10,5 L0,10 z"/></marker></defs>'
                + "".join(paths) + "</svg>")

    def _var_ids(self):
        return {f"{f.name}.{v.name}" for f in self.frames for v in f.vars}


@dataclass
class Step:
    """One slide in a step-through: highlighted code lines, memory, caption."""

    lines: str
    diagram: Diagram
    note: str = ""


def slides(title: str, code: str, lang: str, steps: list[Step], *,
           code_width: int = 45) -> str:
    """Return Quarto markdown for a run of auto-animated slides.

    Emit from a cell with `#| output: asis`. Each step becomes its own slide
    with the same title, so reveal.js auto-animates between them.
    """
    code = code.strip("\n")
    blocks = []
    for i, s in enumerate(steps, 1):
        blocks.append(
            f"\n\n## {title} {{auto-animate=true .mv-step}}\n\n"
            f":::: {{.columns}}\n::: {{.column width=\"{code_width}%\"}}\n"
            f"```{{.{lang} code-line-numbers=\"{s.lines}\"}}\n{code}\n```\n\n"
            f"[step {i}/{len(steps)}]{{.mv-counter}}\n\n"
            f"{s.note}\n:::\n"
            f"::: {{.column width=\"{100 - code_width}%\"}}\n"
            f"```{{=html}}\n{s.diagram.html()}\n```\n:::\n::::\n"
        )
    return "".join(blocks) + "\n"


# --- CLI: standalone preview ---------------------------------------------
def _demo() -> Diagram:
    d = Diagram()
    d.frame("main").var("a", Ref("L1")).var("b", Ref("L1"), highlight=True)
    d.frame("helper", active=True).var("n", 3, addr="0x7ff0")
    d.obj("L1", [1, 2, 3, 4], highlight=[3])
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description="Preview a memviz demo diagram as HTML.")
    ap.add_argument("--out", type=Path, default=Path("memviz-demo.html"))
    ap.add_argument("--css", type=Path, default=Path(__file__).with_name("memviz.css"))
    a = ap.parse_args(argv)
    a.out.write_text(f"<!doctype html><meta charset=utf-8><style>{a.css.read_text()}"
                     f"</style><body style='padding:40px'>{_demo().html()}</body>")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
