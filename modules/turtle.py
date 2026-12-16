"""turtle: a pen robot that draws in the course slides, with the same commands as
Python's own turtle module (forward, left, right, penup, pendown, goto, ...).

Python's real turtle draws in a desktop window, which a web page can't open. This
one records the drawing as an animation, so it works in the slides' live cells:

    from turtle import *
    forward(100)
    left(90)
    forward(100)
    done()          # the last line of a cell shows the drawing

Code written with it runs unchanged with Python's real turtle on your own computer.
"""
from __future__ import annotations

import math

try:
    from memviz.scene import Scene
except ImportError:  # in the browser: shipped as a plain file next to this one
    import sys
    sys.path.insert(0, "src/memviz")
    from scene import Scene

__all__ = ["backward", "done", "forward", "goto", "home", "left", "pendown", "penup", "reset",
           "right", "setheading", "setup", "speed"]

BLUE, INK, GREY = "#2f6fde", "#1f2933", "#cbd2d9"


class Robot:
    """A pen robot. It starts in the middle, facing right (east), pen down.

    forward(d) moves d units in the direction it faces, drawing a line if the pen
    is down. left(a) / right(a) turn on the spot by a degrees.
    """

    def __init__(self, width=400, height=300, *, speed=8, display_width=None,
                 color=INK, fps=30, show_robot=True, show_travel=False, origin=None,
                 stack_panel=None):
        self.x, self.y, self.heading = 0.0, 0.0, 0.0
        self._turned = 0.0                       # unwrapped heading, for smooth turns
        self.pen = True
        self.color = color
        self.speed = speed                       # units drawn per animation frame
        self.show_robot = show_robot
        self.show_travel = show_travel           # faint dotted path when the pen is up
        self._w, self._h = width, height
        self._ox, self._oy = origin or (width / 2, height / 2)
        self.stack = None              # list of frame labels, drawn if stack_panel is set
        self._panel = stack_panel      # x position of the call-stack panel
        self._shown = 0
        self.scene = Scene(width, height, width=display_width or width, fps=fps)
        self._n = 0
        self._draw_robot()
        self._snap(5)

    # screen coordinates: origin in the middle (or `origin`), y up like a maths graph
    def _sx(self, x):
        return self._ox + x

    def _sy(self, y):
        return self._oy - y

    def _snap(self, times=1):
        if self._panel is not None and self.stack is not None:
            self._draw_stack()
        self.scene.snap(times)

    def _draw_stack(self):
        x, w, h = self._panel, self._w - self._panel - 8, 34
        self.scene.text("stk", x, 18, "CALL STACK (newest at the bottom)", size=12, fill="#7b8794")
        for i, lab in enumerate(self.stack):
            active = i == len(self.stack) - 1
            self.scene.rect(f"fr{i}", x, 32 + i * (h + 6), w, h, rx=6, smooth=False, opacity=1,
                            fill="#f3f5f8", stroke=BLUE if active else GREY, stroke_width=2)
            self.scene.label(f"frl{i}", x + 10, 32 + i * (h + 6) + h / 2, lab, size=15,
                             fill=BLUE if active else INK)
        for i in range(len(self.stack), self._shown):
            self.scene.hide(f"fr{i}")
            for k in [k for k in self.scene._cur if k.startswith(f"frl{i}::")]:
                self.scene.hide(k)
        self._shown = max(self._shown, len(self.stack))

    def _draw_robot(self):
        if self.show_robot:
            self.scene.poly("robot", [(12, 0), (-8, -8), (-4, 0), (-8, 8)],
                            self._sx(self.x), self._sy(self.y), rot=-self._turned,
                            fill=BLUE, stroke="white", stroke_width=1.5)

    def forward(self, distance):
        return self.goto(self.x + distance * math.cos(math.radians(self.heading)),
                         self.y + distance * math.sin(math.radians(self.heading)))

    def goto(self, x, y):
        """Move in a straight line to (x, y), drawing if the pen is down. The heading
        doesn't change."""
        distance = math.hypot(x - self.x, y - self.y)
        steps = max(1, math.ceil(distance / self.speed))
        dx, dy = (x - self.x) / steps, (y - self.y) / steps
        for _ in range(steps):
            x0, y0 = self.x, self.y
            self.x, self.y = self.x + dx, self.y + dy
            if self.pen:
                self.scene.line(f"seg{self._n}", self._sx(x0), self._sy(y0),
                                self._sx(self.x), self._sy(self.y), smooth=False,
                                stroke=self.color, stroke_width=3, stroke_linecap="round")
                self._n += 1
            elif self.show_travel:
                self.scene.line(f"seg{self._n}", self._sx(x0), self._sy(y0),
                                self._sx(self.x), self._sy(self.y), smooth=False,
                                stroke="#9aa5b1", stroke_width=2, stroke_dasharray="2 5",
                                stroke_linecap="round")
                self._n += 1
            self._draw_robot()
            self._snap()
        return self

    def backward(self, distance):
        return self.forward(-distance)

    def left(self, degrees):
        steps = max(1, math.ceil(abs(degrees) / (15 * self.speed / 8)))
        for _ in range(steps):
            self._turned += degrees / steps
            self.heading = self._turned % 360
            self._draw_robot()
            self._snap()
        return self

    def right(self, degrees):
        return self.left(-degrees)

    def setheading(self, angle):
        """Face `angle` degrees: 0 right, 90 up, 180 left, 270 down."""
        return self.left((angle - self.heading + 180) % 360 - 180)

    def penup(self):
        self.pen = False
        return self

    def pendown(self):
        self.pen = True
        return self

    def pause(self, frames=10):
        self._snap(frames)
        return self

    def html(self, mode="auto"):
        return self.scene.html(mode)

    def _repr_html_(self):
        return self.html()




# --- plain-function interface: one current robot -----------------------------
_robot: Robot | None = None


_size = (400, 300)


def start(**kw) -> Robot:
    """Begin a fresh drawing (a new robot in the middle, facing right)."""
    global _robot
    _robot = Robot(**{"width": _size[0], "height": _size[1], "display_width": 340, **kw})
    return _robot


def _cur() -> Robot:
    return _robot or start()


def setup(width=400, height=300):
    """Start a fresh drawing on a width × height canvas."""
    global _size
    _size = (width, height)
    start()


def reset():
    """Clear the drawing and put the robot back in the middle, facing right."""
    start()


def speed(n):
    """1 (slowest) … 10 (fast), or 0 for fastest, as in Python's turtle."""
    _cur().speed = 40 if n == 0 else max(1.0, 1.5 * n)


def forward(distance):
    _cur().forward(distance)


def backward(distance):
    _cur().backward(distance)


def left(degrees):
    _cur().left(degrees)


def right(degrees):
    _cur().right(degrees)


def goto(x, y):
    """Move in a straight line to (x, y); (0, 0) is the middle, y points up."""
    _cur().goto(x, y)


def setheading(angle):
    """Face `angle` degrees: 0 right, 90 up, 180 left, 270 down."""
    _cur().setheading(angle)


def home():
    """Go back to the middle and face right."""
    _cur().goto(0, 0)
    _cur().setheading(0)


def penup():
    _cur().penup()


def pendown():
    _cur().pendown()


def done() -> Robot:
    """Put `done()` on the last line of a cell to see the drawing animate. The next
    drawing starts fresh."""
    global _robot
    robot = _cur()
    _robot = None
    return robot


# --- for building slides: run code one statement at a time ---------------------
def _fmt(v):
    return f"{v:g}" if isinstance(v, float) else repr(v) if isinstance(v, str) else str(v)


def trace(code: str, *, show_stack=False, **robot_kw):
    """Run robot code statement by statement. Returns (robot, steps); each step is a
    dict with the statement's line range, the frame index after it, the robot's
    state and the user's variables (functions shown as "ƒ recipe").
    show_stack=True records the call stack of the slide's own functions and draws it
    in a panel (pass stack_panel=x and a wide enough width/origin)."""
    import ast
    import sys
    import types

    robot = start(**robot_kw)
    if show_stack:
        robot.stack = ["main program"]

        def prof(frame, event, arg):
            co = frame.f_code
            if co.co_filename != "<slide>" or co.co_name == "<module>":
                return
            if event == "call":
                args = ", ".join(_fmt(frame.f_locals[n]) for n in co.co_varnames[:co.co_argcount])
                robot.stack.append(f"{co.co_name}({args})")
            elif event == "return":
                robot.stack.pop()
        sys.setprofile(prof)
    ns = {k: globals()[k] for k in __all__ if k not in ("Canvas", "Robot")}
    hidden = set(ns) | {"__builtins__"}
    code = code.strip("\n")
    steps = []
    for node in ast.parse(code).body:
        if isinstance(node, ast.ImportFrom) and node.module == "turtle":
            continue            # shown on the slide; the names are already loaded
        seg = ast.get_source_segment(code, node)
        exec(compile(ast.Module([node], []), "<slide>", "exec"), ns)
        lines = (f"{node.lineno}" if node.lineno == node.end_lineno
                 else f"{node.lineno}-{node.end_lineno}")
        user = {k: ("ƒ recipe" if isinstance(v, types.FunctionType) else v)
                for k, v in ns.items() if k not in hidden}
        steps.append(dict(lines=lines, src=seg, frame=len(robot.scene.frames) - 1,
                          x=round(robot.x, 1) + 0.0, y=round(robot.y, 1) + 0.0,
                          heading=round(robot.heading) % 360, pen="down" if robot.pen else "up",
                          vars=user))
    if show_stack:
        sys.setprofile(None)
        robot._snap(15)
    return robot, steps


