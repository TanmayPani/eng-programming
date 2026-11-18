"""Render Manim hero animations into assets/video/ for embedding in decks.

    uv sync --extra anim
    uv run python assets/manim/render.py --quality high            # all scenes
    uv run python assets/manim/render.py --scene RecursionTree --quality low
"""
import argparse
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "video"
SCENES = {"RecursionTree": "recursion_tree.py"}
QUALITY = {"low": "-ql", "medium": "-qm", "high": "-qh"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scene", choices=sorted(SCENES), action="append",
                    help="scene to render (repeatable; default: all)")
    ap.add_argument("--quality", choices=sorted(QUALITY), default="medium")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    for scene in a.scene or SCENES:
        media = HERE / "media"
        subprocess.run(["manim", QUALITY[a.quality], "--media_dir", str(media),
                        str(HERE / SCENES[scene]), scene], check=True)
        mp4 = max(media.rglob(f"{scene}.mp4"), key=lambda p: p.stat().st_mtime)
        shutil.copy(mp4, OUT / f"{scene}.mp4")
        print(f"→ {OUT / f'{scene}.mp4'}")


if __name__ == "__main__":
    main()
