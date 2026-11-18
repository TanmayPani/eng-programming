"""Call-tree diagrams for recursion, animated natively in reveal.js (no video).

Record the calls of a real recursive function, then render them as HTML/SVG whose
steps are either reveal.js fragments (advance with the next key) or CSS animations
that auto-play when the slide is shown.

    t = CallTree.trace(mass, assy, label=lambda n: f"mass({n['name']})")
    print("```{=html}\n" + t.html(mode="click") + "\n```")
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field

NODE_W, NODE_H = 220, 58
COL_W, ROW_H = 255, 125


@dataclass
class _Node:
    id: str
    label: str
    parent: str | None
    children: list[str] = field(default_factory=list)
    value: str | None = None
    x: float = 0.0
    depth: int = 0


class CallTree:
    def __init__(self):
        self.nodes: dict[str, _Node] = {}
        self.events: list[tuple[str, str]] = []   # ("call" | "ret", node id)

    # -- building ---------------------------------------------------------
    def call(self, id, label, parent=None):
        self.nodes[id] = _Node(id, label, parent)
        if parent is not None:
            self.nodes[parent].children.append(id)
        self.events.append(("call", id))
        return self

    def ret(self, id, value):
        self.nodes[id].value = str(value)
        self.events.append(("ret", id))
        return self

    @classmethod
    def trace(cls, fn, *args, label, fmt=lambda v: str(round(v, 4))):
        """Run fn(*args) and record every call/return of fn as a tree."""
        t, stack, code, counter = cls(), [], fn.__code__, [0]

        def prof(frame, event, arg):
            if frame.f_code is not code:
                return
            if event == "call":
                params = [frame.f_locals[n] for n in code.co_varnames[:code.co_argcount]]
                nid = f"n{counter[0]}"
                counter[0] += 1
                t.call(nid, label(*params), stack[-1] if stack else None)
                stack.append(nid)
            elif event == "return":
                t.ret(stack.pop(), fmt(arg))

        old = sys.getprofile()
        sys.setprofile(prof)
        try:
            fn(*args)
        finally:
            sys.setprofile(old)
        return t

    # -- layout -----------------------------------------------------------
    def _layout(self):
        roots = [n for n in self.nodes.values() if n.parent is None]
        next_leaf = [0]

        def place(n, depth):
            n.depth = depth
            if not n.children:
                n.x = next_leaf[0]
                next_leaf[0] += 1
            else:
                for c in n.children:
                    place(self.nodes[c], depth + 1)
                xs = [self.nodes[c].x for c in n.children]
                n.x = (min(xs) + max(xs)) / 2

        for r in roots:
            place(r, 0)
        return next_leaf[0], 1 + max(n.depth for n in self.nodes.values())

    # -- rendering --------------------------------------------------------
    def html(self, mode="click", *, returns=True, step_s=0.55, show_root=True):
        """mode="click": each event is a fragment. mode="auto": plays on slide entry."""
        n_cols, n_rows = self._layout()
        W, H = n_cols * COL_W, (n_rows - 1) * ROW_H + NODE_H + 30
        pos = {k: (n.x * COL_W + (COL_W - NODE_W) / 2, n.depth * ROW_H + 4)
               for k, n in self.nodes.items()}

        events = [e for e in self.events if returns or e[0] == "call"]
        if show_root and events and events[0][0] == "call":
            first, events = events[0], events[1:]
        else:
            first = None

        def anim(i):  # -> (extra classes, extra attributes, extra style)
            if mode == "click":
                return "fragment", f' data-fragment-index="{i}"', ""
            return "mv-auto", "", f"animation-delay:{(i + 1) * step_s:.2f}s;"

        edges, boxes = [], []
        for i, (kind, nid) in enumerate([first] + events if first else events):
            idx = i - 1 if first else i
            n = self.nodes[nid]
            x, y = pos[nid]
            static = first is not None and i == 0
            cls_attr, extra, style = ("", "", "") if static else anim(idx)
            if kind == "call":
                if n.parent is not None:
                    px, py = pos[n.parent]
                    x1, y1 = px + NODE_W / 2, py + NODE_H
                    x2, y2 = x + NODE_W / 2, y
                    my = (y1 + y2) / 2
                    edges.append(
                        f'<path class="mv-edge {cls_attr}"{extra} style="{style}" '
                        f'd="M{x1:.0f},{y1:.0f} C{x1:.0f},{my:.0f} {x2:.0f},{my:.0f} {x2:.0f},{y2:.0f}"/>')
                boxes.append(
                    f'<div class="mv-tnode {cls_attr}"{extra} style="left:{x:.0f}px;top:{y:.0f}px;'
                    f'width:{NODE_W}px;height:{NODE_H}px;{style}">{n.label}</div>')
            else:
                boxes.append(
                    f'<div class="mv-tnode done {cls_attr}"{extra} style="left:{x:.0f}px;top:{y:.0f}px;'
                    f'width:{NODE_W}px;height:{NODE_H}px;{style}">{n.label}'
                    f'<span class="mv-tval">{n.value}</span></div>')

        svg = (f'<svg class="mv-tedges" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
               + "".join(edges) + "</svg>")
        return (f'<div class="memviz mv-tree mv-{mode}" style="width:{W}px;height:{H}px">'
                + svg + "".join(boxes) + "</div>")
