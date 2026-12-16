# Programming Foundations for Engineers

Quarto + reveal.js course: programming fundamentals (Python, with C++ where memory matters) for
engineers who are new to code. Every module opens with a small visual project that runs animated,
then builds it up concept by concept.
Course plan & rationale: `~/.claude/plans/i-am-creating-a-eager-neumann.md`.

## Setup

```bash
uv sync                       # Python env (jupyter, numpy, matplotlib, memviz)
uv run quarto preview         # live-reload site at localhost
uv run quarto render          # build to _site/
```

Always run Quarto through `uv run` so it picks up the project venv (and `memviz`).

## Layout

| Path | What |
|---|---|
| `index.qmd` | course map (generated from `modules/_index.json`: title + project per module) |
| `modules/NN-slug/slides.qmd` | one reveal.js deck per module, 01–11, each opening with an animated project (see `modules/_index.json`) |
| `modules/turtle.py` | the pen robot, with the same commands as Python's `turtle` (`from turtle import *`), so student code runs unchanged on a desktop |
| `modules/slide_tools.py` | other student-facing helpers for live cells: `Canvas`, `thermostat`, `show_image`, `show_maze`, `show_sort`, `run`, … |
| `modules/_metadata.yml` | shared deck settings (`live-revealjs` format, theme, size) |
| `theme.scss` | deck theme + `.keyidea` / `.predict` callouts |
| `src/memviz/` | memory-diagram generator for auto-animate step-throughs |
| `_extensions/r-wasm/live` | quarto-live: in-browser Python via ```` ```{pyodide} ```` cells |

## Writing a step-through (memviz)

In a deck, use a cell with `#| output: asis`. Each `Step` becomes its own slide; boxes keep their
ids between slides, so reveal.js auto-animate morphs them:

```python
from memviz import Diagram, Ref, Step, slides

def state(n):
    d = Diagram()
    d.frame("globals", active=True).var("a", Ref("L")).var("b", Ref("L"))
    d.obj("L", list(range(n)), highlight={n - 1})
    return d

print(slides("Aliasing", "a = [0, 1]\nb = a\nb.append(2)", "python", [
    Step("1-2", state(2), "two names, one list"),
    Step("3", state(3), "mutation is visible through both"),
]))
```

- `frame(name, active=)` → `.var(name, value, addr=, highlight=)`; a value of `Ref("obj_id")` or
  `Ref("frame.var")` draws an arrow (heap reference or C pointer).
- `obj(id, cells, label=, highlight={idx}, pos=(dx, dy), garbage=)` → a heap object; cells may be `Ref`s too.
- `flat({name: value}, hl={names})` gives a flat memory view with addresses (modules 01–04).
- `TraceTable(headers, rows)` draws a tracing table, and `Group(diagram, table)` stacks them in one step (module 04).
- `Diagram(row_h=48, cell_w=64)` compacts tall stacks or wide arrays. `obj(..., index_labels=[...])` relabels the cells (`[]` hides the labels).
- `CallTree.trace(fn, *args, label=...)` runs a real recursive function and records its call tree;
  `.html("auto", step_s=0.7)` auto-plays on slide entry (replays on re-entry), `.html("click")` makes
  each call/return a fragment (`returns=False` for calls only). Used on module 08's opening slide.
- Preview outside Quarto: `uv run python -m memviz --out demo.html` (memory diagram) or
  `uv run python -m memviz --demo scene --out demo.html` (animated scene).
- `Row(a, b)` puts renderables side by side (e.g. a scene next to memory); `Group` stacks them.

## Animated scenes (memviz `Scene`) and live cells (`slide_tools`)

`Scene(w, h)` records frames of shapes from a real Python run and renders them as an SVG that
animates itself with generated CSS `@keyframes` when the slide becomes current (and replays on re-entry):

```python
s = Scene(400, 300)
s.rect("floor", 0, 282, 400, 18, fill="#cbd2d9")
for ...:
    s.circle("ball", x, y, 12, fill="#2f6fde")   # same id = same shape, moved
    s.snap()                                      # record a frame
print("```{=html}\n" + s.html("auto") + "\n```")
```

- `s.at(i)` is a static picture of frame *i*: put it in a `Step` via `Row(s.at(i), memory)`.
- Shapes: `circle`, `rect`, `line`, `poly`, `text`, `label` (changing text), `grid` (pixels/maze).
  Position and rotation animate smoothly; fill/stroke/opacity too. Pass `smooth=False` for jumps.
- Shapes carry no `data-id`: reveal's auto-animate would fight the CSS transforms.

`modules/slide_tools.py` wraps `Scene` for students. The same code runs when the slides are built and in
the browser, so a slide's demo is produced by exactly the code shown next to it:

- Pen robot (`modules/turtle.py`, shadowing Python's own `turtle`, which can't run in a browser):
  `from turtle import *`, `setup(400, 300)`, `forward`, `left`, `right`, `penup`, `pendown`, `goto`,
  `setheading`, `speed`, … and `done()` on the last line, which shows the drawing and starts the next
  one fresh. Only use names that real turtle has. On a slide, `turtle.trace(code)` runs code statement by statement and returns the robot plus each
  statement's line range, frame index, robot state and variables, for building step-throughs (module 01).
- `Canvas` (call it `screen` in student code): `screen.circle(x, y)` (a moving ball), `screen.dot(x, y)`
  (a mark that stays), `screen.rect`, `screen.line`, `screen.text`, then `screen.frame()`; `screen.draw(points)`
  draws a list of `[x, y]` dots and records a frame; `screen` on the last line plays it (modules 04, 07).
- `thermostat(decide)` simulates a heated room (module 03).
- `pixel_art(name)` returns a 2D list of colour numbers; `show_image(img)` replays every change the
  student's plain loops made to it, then shows the result (module 05).
- `trace(code, show_stack=True, stack_panel=x, origin=(…))` draws a live call-stack
  panel beside the robot (module 06).
- `load_maze(name)` returns a list of lists of characters; the student writes `maze[r][c] = "."`
  in plain Python and `show_maze(maze)` replays the changes (module 08).
- `show_sort(sort, numbers=None, n=24)` runs a plain sorting function on shuffled numbers that count
  their own comparisons, and animates each one (module 09).
- `run(things)` calls `step()` on every object each frame and draws it with its own `draw(screen)`
  or as a circle at `(x, y)` (modules 10–11).

Keep the student's code ordinary Python: `slide_tools` calls go at the edge (an import at the top,
one `show_…` call at the end). Where drawing has to happen inside a loop, put it in its own group under
a `# draw (slide_tools)` comment. Module 01's "Loading and using tools" slide presents `slide_tools`
as a module students load (like `turtle`) to run the visualisations; it may be distributed to them
later, so never describe it as existing only in the slides.

A deck whose live cells use `slide_tools` needs this front matter (the files are also listed under
`project: resources` in `_quarto.yml`):

```yaml
pyodide:
  resources:
    - ../slide_tools.py          # and/or ../turtle.py
    - ../../src/memviz/scene.py
```

Live cells are laid out by `theme.scss`: code on the left, output in a 420px column on the right,
and slides never scroll. Keep live-cell lines under about 52 characters and cells under about
16 lines (18 at most, with a one-line prompt) so they fit 1280×720.

In the deck's setup cell, set `sys.dont_write_bytecode = True` before `sys.path.insert(0, "..")`
and `import slide_tools`, so no `__pycache__` ends up in the files sent to the browser.

Don't put a `##` heading directly before a `slides(...)` cell: it makes an empty slide. Step slides fit about 36 characters of code per line at the default 45% code column.

## Animation policy

All animation is native to the slides: memviz step-throughs (auto-animate), `CallTree`
(auto-play / fragments), `Scene` (CSS keyframes), and CSS. No embedded video files.
