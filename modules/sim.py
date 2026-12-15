"""sim: tiny drawing and animation helpers for the course's live cells.
(The pen robot is in turtle.py: `from turtle import *`.)

    from sim import Canvas
    c = Canvas(400, 300)
    for t in range(60):
        c.circle(200, 5 * t, 12)    # draw this frame...
        c.frame()                   # ...and record it
    c

The same code runs in the browser (Pyodide) and when the slides are built, so a
demo on a slide is produced by exactly the code shown next to it.
"""
from __future__ import annotations

import math

try:
    from memviz.scene import Scene
except ImportError:  # in the browser: shipped as a plain file next to this package
    import sys
    sys.path.insert(0, "src/memviz")
    from scene import Scene

__all__ = ["Bars", "Canvas", "Maze", "PALETTE", "pixel_art", "run", "shuffled", "thermostat"]

BLUE, INK, GREY = "#2f6fde", "#1f2933", "#cbd2d9"

# colour numbers used by Canvas.pixels: 0 white, 1 ink, 2 blue, 3 red, 4 yellow, 5 green,
# 6 grey, 7 purple
PALETTE = ["#ffffff", "#1f2933", "#2f6fde", "#d64545", "#f0b429", "#2e8b57", "#cbd2d9", "#8e44ad"]

_ART = {
    "rocket": """
        ....11....
        ...1221...
        ..122221..
        ..124421..
        ..124421..
        ..122221..
        .11222211.
        1.122221.1
        ...3443...
        ....33....""",
    "heart": """
        .11...11.
        1331.1331
        133313331
        133333331
        .1333331.
        ..13331..
        ...131...
        ....1....""",
    "tree": """
        ....5....
        ...555...
        ..55555..
        ...555...
        ..55555..
        .5555555.
        555555555
        ....1....
        ....1....""",
}


def pixel_art(name):
    """A small picture as a list of rows; each row is a list of colour numbers.
    Names: "rocket", "heart", "tree"."""
    rows = [r.strip() for r in _ART[name].strip().splitlines()]
    return [[0 if ch == "." else int(ch) for ch in r] for r in rows]


class Canvas:
    """Frame-by-frame animation: draw shapes, call frame(), repeat.

    Shapes are matched across frames by `name`, so give each moving object its
    own name (the default for circle is "ball").
    """

    def __init__(self, width=400, height=300, *, fps=30, display_width=None, bg="#ffffff"):
        self.width, self.height = width, height
        self.scene = Scene(width, height, width=display_width or width, fps=fps, bg=bg)

    def circle(self, x, y, r=12, *, color=BLUE, name=None):
        who = getattr(self, "_who", None)
        self.scene.circle(name or (f"{who}-c" if who else "ball"), x, y, r, fill=color)
        return self

    def dot(self, x, y, r=12, *, color=BLUE):
        """A mark that stays: every call adds a new circle (unlike circle(), which moves)."""
        self._dots = getattr(self, "_dots", 0) + 1
        self.scene.circle(f"dot{self._dots}", x, y, r, fill=color)
        return self

    def rect(self, x, y, w, h, *, color=GREY, name=None):
        who = getattr(self, "_who", None)
        self.scene.rect(name or (f"{who}-r" if who else f"rect{x},{y},{w},{h}"), x, y, w, h,
                        fill=color)
        return self

    def line(self, x1, y1, x2, y2, *, color=INK, width=2, name=None):
        self.scene.line(name or f"line{x1},{y1},{x2},{y2}", x1, y1, x2, y2,
                        stroke=color, stroke_width=width, smooth=False)
        return self

    def text(self, x, y, txt, *, name="text", size=18, color=INK, anchor="start"):
        """anchor: "start" (x is the left edge), "middle" or "end" (x is the right edge)."""
        self.scene.label(name, x, y, txt, size=size, fill=color, anchor=anchor)
        return self

    def pixels(self, img, *, palette=None, x=0, y=0, cell=None, name="img"):
        """Draw a 2D list of colour numbers as squares (see PALETTE)."""
        pal = palette or PALETTE
        rows, cols = len(img), max(len(r) for r in img)
        cell = cell or min((self.width - x) / cols, (self.height - y) / rows)
        self._grid = (x, y, cell)
        for r, row in enumerate(img):
            for c, v in enumerate(row):
                colour = pal[v] if isinstance(v, int) and 0 <= v < len(pal) else v
                self.scene.rect(f"{name}-{r}-{c}", x + c * cell, y + r * cell, cell - 1, cell - 1,
                                fill=colour, smooth=False)
        return self

    def cursor(self, r, c, *, color="#f0b429", name="cursor"):
        """Outline one pixel of the last pixels() grid, e.g. the one a loop is visiting."""
        x, y, cell = getattr(self, "_grid", (0, 0, 20))
        self.scene.rect(name, x + c * cell - 2, y + r * cell - 2, cell + 3, cell + 3, rx=3,
                        fill="none", stroke=color, stroke_width=4, smooth=False)
        return self

    def frame(self, times=1):
        self.scene.snap(times)
        return self

    def html(self, mode="auto"):
        return self.scene.html(mode)

    def _repr_html_(self):
        return self.html()


# --- module 08: a maze you can mark cell by cell ---------------------------------
_MAZES = {
    "tiny": """
        #####
        #   #
        # # #
        # #E#
        #####""",
    "demo": """
        ###########
        #   #     #
        # # # ### #
        # #   #   #
        # ##### # #
        #     # # #
        ##### # # #
        #   # # # #
        # # ### # #
        # #     #E#
        ###########""",
}
MAZE_COLORS = {"#": INK, " ": "#ffffff", ".": BLUE, "x": "#cbd2d9", "E": "#2e8b57"}


class Maze:
    """A grid of characters: "#" wall, " " open, "E" exit. maze[r][c] reads a cell;
    maze.mark(r, c, ch) writes one and records an animation frame. Marks: "." on the
    current path, "x" dead end."""

    def __init__(self, name="demo", *, cell=24, display_width=None, fps=10, stack_label=True):
        self.grid = [list(r.strip()) for r in _MAZES[name].strip().splitlines()]
        rows, cols = len(self.grid), len(self.grid[0])
        self.cell, self.stack_label = cell, stack_label
        extra = 34 if stack_label else 0
        self.canvas = Canvas(cols * cell, rows * cell + extra, fps=fps,
                             display_width=display_width or cols * cell)
        self._draw()
        self.canvas.frame(4)

    def __getitem__(self, r):
        return self.grid[r]

    def _draw(self):
        cv = self.canvas
        for r, row in enumerate(self.grid):
            for c, v in enumerate(row):
                cv.scene.rect(f"m-{r}-{c}", c * self.cell, r * self.cell, self.cell - 1,
                              self.cell - 1, fill=MAZE_COLORS.get(v, v), smooth=False)
        if self.stack_label:
            n = sum(row.count(".") for row in self.grid)
            cv.text(6, len(self.grid) * self.cell + 18, f"call stack: {n} frames",
                    name="depth", size=16)

    def mark(self, r, c, ch):
        self.grid[r][c] = ch
        self._draw()
        self.canvas.frame()
        return self

    def html(self, mode="auto"):
        self.canvas.frame(8)
        return self.canvas.html(mode)

    def _repr_html_(self):
        return self.html()


# --- module 09: a list drawn as bars, one frame per comparison -------------------
def shuffled(n, seed=1):
    """The numbers 1..n in a fixed random order (the same every run)."""
    import random
    xs = list(range(1, n + 1))
    random.Random(seed).shuffle(xs)
    return xs


class Bars:
    """Draws the list `xs` as bars. Call look(i, j) each time your code compares
    xs[i] and xs[j]: it records a frame with those two highlighted and counts it.
    The bars follow the list, because Bars keeps a reference to it (module 07)."""

    def __init__(self, xs, title="", *, width=300, height=230, fps=30, display_width=None):
        self.xs, self.title, self.count = xs, title, 0
        self.w, self.h = width, height
        self.canvas = Canvas(width, height, fps=fps, display_width=display_width or width)
        self._draw(())
        self.canvas.frame(8)

    def _draw(self, hl):
        n, top = len(self.xs), max(self.xs)
        bw = (self.w - 20) / n
        base = self.h - 8
        for i, v in enumerate(self.xs):
            bh = (base - 60) * v / top
            self.canvas.scene.rect(f"bar{v}", 10 + i * bw, base - bh, bw - 2, bh, smooth=False,
                                   fill="#d64545" if i in hl else "#2f6fde")
        self.canvas.text(10, 18, self.title, name="title", size=17)
        self.canvas.text(10, 42, f"comparisons: {self.count}", name="count", size=15,
                         color="#52606d")

    def look(self, i, j):
        """Record one comparison of xs[i] with xs[j]."""
        self.count += 1
        self._draw((i, j))
        self.canvas.frame()

    def show(self):
        """Record a frame of the list as it is now (not a comparison)."""
        self._draw(())
        self.canvas.frame()

    def html(self, mode="auto"):
        self._draw(())
        self.canvas.frame(30)
        return self.canvas.html(mode)

    def _repr_html_(self):
        return self.html()


# --- module 10: a world of objects ----------------------------------------------
_OBJ_COLORS = [BLUE, "#d64545", "#2e8b57", "#f0b429", "#8e44ad", "#e8710a", "#0f9d9a", INK]


def run(things, steps=150, *, width=300, height=280, fps=30, display_width=400):
    """Animate a list of objects. Every frame, each thing's step() is called, then each
    is drawn: with its own draw(screen) method if it has one, otherwise as a circle at
    (thing.x, thing.y) in thing.color. Screen y points down; the floor is at y = 280."""
    screen = Canvas(width, height, fps=fps, display_width=display_width)

    def draw():
        for k, t in enumerate(things):
            screen._who = f"obj{k}"
            if hasattr(t, "draw"):
                t.draw(screen)
            else:
                screen.circle(t.x, t.y, 10,
                              color=getattr(t, "color", _OBJ_COLORS[k % len(_OBJ_COLORS)]))
        screen._who = None
        screen.frame()

    draw()
    for _ in range(steps):
        for t in things:
            t.step()
        draw()
    screen.frame(15)
    return screen


# --- module 03: run a thermostat decision once per simulated minute -----------
def thermostat(decide, minutes=240, start=16.0, outside=5.0, display_width=420):
    """Simulate a room heated by `decide(temp, on)` -> True/False (heater on?).
    If decide takes a third parameter it also gets the minute (0, 1, 2, ...).
    Returns a Canvas showing the temperature over time; red = heater on."""
    W, H, x0, x1, y0, y1 = 480, 300, 46, 466, 250, 40
    lo, hi = 10.0, 26.0

    def py(t):
        return y0 - (min(max(t, lo), hi) - lo) / (hi - lo) * (y0 - y1)

    c = Canvas(W, H, fps=40, display_width=display_width)
    for t in (10, 15, 20, 25):
        c.line(x0, py(t), x1, py(t), color="#e4e7eb", width=1)
        c.text(x0 - 8, py(t), f"{t}°", name=f"ax{t}", size=14, color="#7b8794", anchor="end")
    c.line(x0, y0, x1, y0, color="#cbd2d9", width=2)
    c.text(x1, y0 + 22, "time →", name="axt", size=14, color="#7b8794", anchor="end")
    takes_minute = decide.__code__.co_argcount >= 3
    temp, on, switches = start, False, 0
    for m in range(minutes):
        was = on
        on = bool(decide(temp, on, m) if takes_minute else decide(temp, on))
        switches += on != was
        new = temp + (0.4 if on else 0.0) - 0.02 * (temp - outside)
        xa = x0 + m / minutes * (x1 - x0)
        xb = x0 + (m + 1) / minutes * (x1 - x0)
        c.scene.line(f"tr{m}", xa, py(temp), xb, py(new), smooth=False,
                     stroke="#d64545" if on else "#2f6fde", stroke_width=3, stroke_linecap="round")
        c.scene.rect("heater", 330, 6, 136, 26, rx=5, smooth=False,
                     fill="#d64545" if on else "#cbd2d9")
        c.text(398, 19, "heater ON" if on else "heater off", name="hl", size=15,
               color="white" if on else "#52606d", anchor="middle")
        if m % 5 == 0 or m == minutes - 1:
            c.text(x0, 19, f"{new:4.1f} °C   switched {switches}×", name="tl", size=16)
        temp = new
        c.frame()
    c.frame(40)
    return c
