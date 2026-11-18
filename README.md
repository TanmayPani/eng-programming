# Code for CAD Engineers

Quarto + reveal.js course: programming fundamentals for SolidWorks engineers moving toward ML/AI.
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
| `index.qmd` | course map (generated from `modules/_index.json`) |
| `modules/NN-slug/slides.qmd` | one reveal.js deck per module (01–11, i.e. Part A, are complete; 12–16 are stubs) |
| `modules/_metadata.yml` | shared deck settings (`live-revealjs` format, theme, size) |
| `theme.scss` | deck theme + `.analogy` / `.predict` callouts |
| `src/memviz/` | memory-diagram generator for auto-animate step-throughs |
| `assets/manim/` | Manim hero animations (optional) |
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
- Preview one diagram outside Quarto: `uv run python -m memviz --out demo.html`.

Don't put a `##` heading directly before a `slides(...)` cell: it makes an empty slide. Step slides fit about 36 characters of code per line at the default 45% code column.

## Manim (optional)

Prefer native in-slide animation (memviz / `CallTree`) over video; Manim is kept only for cases
that can't be done natively. No deck currently embeds a video.

Needs the Pango/Cairo dev headers (already present on this machine), and Python pinned to
**3.12.12**. uv's old 3.12.0 build has clang-only CFLAGS baked in, which makes gcc fail to compile
`manimpango` (`unrecognized command-line option '-fdebug-default-version=4'`).

```bash
uv sync --extra anim
uv run python assets/manim/render.py --quality high      # writes assets/video/*.mp4
```

Embed with `![](../../assets/video/RecursionTree.mp4)` or `{background-video=...}` on a slide.
