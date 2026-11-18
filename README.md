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
| `modules/NN-slug/slides.qmd` | one reveal.js deck per module (01 and 07 are complete; the rest are stubs) |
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
- `Diagram(heap=False, stack_title="Memory")` gives a flat memory view (module 01).
- Preview one diagram outside Quarto: `uv run python -m memviz --out demo.html`.

Don't put a `##` heading directly before a `slides(...)` cell: it makes an empty slide.

## Manim (optional)

Needs the Pango/Cairo dev headers (already present on this machine), and Python pinned to
**3.12.12**. uv's old 3.12.0 build has clang-only CFLAGS baked in, which makes gcc fail to compile
`manimpango` (`unrecognized command-line option '-fdebug-default-version=4'`).

```bash
uv sync --extra anim
uv run python assets/manim/render.py --quality high      # writes assets/video/*.mp4
```

Embed with `![](../../assets/video/RecursionTree.mp4)` or `{background-video=...}` on a slide.
