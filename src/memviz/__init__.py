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

__all__ = ["CallTree", "Diagram", "Frame", "Group", "Ref", "Row", "Scene", "Step", "TraceTable", "flat",
           "slides", "stack_view"]

from .scene import Scene  # noqa: E402
from .tree import CallTree  # noqa: E402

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


def _cell_w(c, base=CELL_W) -> float:
    if isinstance(c, Ref):
        return base
    return max(base, 16 * len(str(c)) + 22)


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
    index_labels: list | None = None


class Diagram:
    """One snapshot of memory: a stack column of frames and a heap column."""

    def __init__(self, width=640, height=None, *, heap=True,
                 stack_title="Stack", heap_title="Heap", stack_w=None,
                 row_h=ROW_H, cell_w=CELL_W):
        self.row_h, self.cell_w = row_h, cell_w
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
            garbage=False, index_labels=None) -> "Diagram":
        """Heap object. `cells` is a list (shown as indexed slots) or a single
        value. `pos=(dx, dy)` overrides auto placement inside the heap area.
        `garbage=True` greys it out (unreachable). `index_labels` replaces the
        0..n-1 labels under the cells (pass [] to hide them)."""
        if not isinstance(cells, list):
            cells, label = [cells], label if label is not None else ""
        self.objs.append(_Obj(id, label if label is not None else "list",
                              cells, set(highlight), pos, garbage, index_labels))
        return self

    # --- layout ---------------------------------------------------------
    def _layout(self):
        boxes: dict[str, _Box] = {}
        if any(v.addr for f in self.frames for v in f.vars) and not self._addr_w:
            self._addr_w = 78
            self.stack_w += self._addr_w
        y = 32
        for f in self.frames:
            h = FRAME_HEAD + len(f.vars) * self.row_h + FRAME_PAD
            boxes[f"fr:{f.name}"] = _Box(f"fr:{f.name}", 0, y, self.stack_w, h)
            for i, v in enumerate(f.vars):
                vy = y + FRAME_HEAD + i * self.row_h
                boxes[f"{f.name}.{v.name}"] = _Box(
                    f"{f.name}.{v.name}", FRAME_PAD + NAME_W, vy + 4,
                    VAL_W, self.row_h - 8)
            y += h + FRAME_GAP

        hx0 = self.stack_w + 110
        hy = 32
        for o in self.objs:
            w = sum(_cell_w(c, self.cell_w) for c in o.cells) or self.cell_w
            h = OBJ_HEAD + self.row_h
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
        if self.height is None:  # grow to fit contents
            self.height = int(max((x.y + x.h for x in b.values()), default=40) + 30)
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
                cw, cy = _cell_w(c, self.cell_w), ob.y + OBJ_HEAD
                is_ref = isinstance(c, Ref)
                ccls = "mv-cell" + (" hl" if i in o.highlight else "") + (" ref" if is_ref else "")
                txt = "&bull;" if is_ref else _esc(c)
                if o.index_labels is not None:
                    lab = o.index_labels[i] if i < len(o.index_labels) else ""
                else:
                    lab = i if len(o.cells) > 1 or o.label == "list" else ""
                idx = f'<span class="mv-idx">{_esc(lab)}</span>' if lab != "" else ""
                out.append(f'<div class="{ccls}" data-id="oc-{_slug(o.id)}-{i}" style="left:{cx}px;'
                           f'top:{cy}px;width:{cw}px;height:{self.row_h}px">{txt}{idx}</div>')
                if is_ref:
                    arrows.append(((cx + cw / 2, cy + self.row_h / 2), c.target, f"{_slug(o.id)}-{i}"))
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
                ex, ey = t.x, t.y + OBJ_HEAD + self.row_h / 2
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


def flat(vals: dict, hl=(), *, title="Memory", width=420, addr_base=0x1000) -> Diagram:
    """Flat memory view (no stack/heap split): one box per name, with addresses.
    `hl` is a set of names to highlight."""
    d = Diagram(heap=False, stack_title=title, width=width)
    f = d.frame(title.lower())
    for i, (k, v) in enumerate(vals.items()):
        f.var(k, v, addr=f"0x{addr_base + 8 * i:04x}", highlight=k in hl)
    return d


def stack_view(*frames, hl=(), title="Call stack (newest at the bottom)", width=560,
               row_h=48, heap=False) -> Diagram:
    """Call-stack view. frames = (name, {var: value}) tuples; the last one is active.
    `hl` holds "frame.var" keys to highlight. With heap=True, add objects with d.obj()."""
    d = Diagram(heap=heap, stack_title=title, width=width, row_h=row_h)
    for i, (name, vs) in enumerate(frames):
        f = d.frame(name, active=i == len(frames) - 1)
        for k, v in vs.items():
            f.var(k, v, highlight=f"{name}.{k}" in hl)
    return d


class TraceTable:
    """A tracing table: one column per variable, one row per iteration.
    Rows keep stable ids, so new rows fade in under auto-animate."""

    def __init__(self, headers, rows, *, hl_last=True):
        self.headers, self.rows, self.hl_last = list(headers), list(rows), hl_last

    def html(self) -> str:
        h = "".join(f"<th>{_esc(c)}</th>" for c in self.headers)
        body = []
        for i, r in enumerate(self.rows):
            cls = ' class="hl"' if self.hl_last and i == len(self.rows) - 1 else ""
            cells = "".join(f"<td>{_esc(c)}</td>" for c in r)
            body.append(f'<tr data-id="tr-{i}"{cls}>{cells}</tr>')
        return (f'<table class="mv-trace" data-id="mv-trace"><thead><tr>{h}</tr></thead>'
                f'<tbody>{"".join(body)}</tbody></table>')


class Group:
    """Stack several renderables (Diagram, TraceTable) vertically in one step."""

    def __init__(self, *items):
        self.items = items

    def html(self) -> str:
        return '<div class="mv-group">' + "".join(i.html() for i in self.items) + "</div>"


class Row(Group):
    """Place several renderables side by side (e.g. a scene next to memory)."""

    def html(self) -> str:
        return '<div class="mv-group mv-row">' + "".join(i.html() for i in self.items) + "</div>"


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


def _demo_scene():
    s = Scene(400, 260, width=520, fps=30)
    s.rect("floor", 0, 250, 400, 10, fill="#cbd2d9")
    x, y, vx, vy = 30.0, 30.0, 2.0, 0.0
    for _ in range(150):
        s.circle("ball", x, y, 12, fill="#2f6fde")
        s.snap()
        vy += 0.5
        x, y = x + vx, y + vy
        if y > 238:
            y, vy = 238, -vy * 0.8
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description="Preview a memviz demo as HTML.")
    ap.add_argument("--demo", choices=["memory", "scene"], default="memory",
                    help="memory: a stack/heap diagram; scene: an auto-playing Scene")
    ap.add_argument("--out", type=Path, default=Path("memviz-demo.html"))
    ap.add_argument("--css", type=Path, default=Path(__file__).with_name("memviz.css"))
    a = ap.parse_args(argv)
    body = _demo().html() if a.demo == "memory" else _demo_scene().html("auto")
    # outside reveal.js there is no "section.present": wrap it so the scene plays
    a.out.write_text(f"<!doctype html><meta charset=utf-8><style>{a.css.read_text()}"
                     f"</style><body style='padding:40px'><div class='reveal'><section "
                     f"class='present'>{body}</section></div></body>")
    print(f"wrote {a.out}")

if __name__ == "__main__":
    main()
