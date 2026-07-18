"""Render every registered component type to previews/components/<type>.png.

Usage (from project root):  python scripts/render_components.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.component import PartInstance
from dougong.components import TYPES, create
from dougong.mesh import Transform
from render_preview import render


def main() -> None:
    outdir = Path("previews/components")
    for name in TYPES:
        comp = create(name)
        part = PartInstance(comp, f"step00_{name}", 0, Transform())
        out = render([part], 1.0, outdir / f"{name}.png")
        print("wrote", out)


if __name__ == "__main__":
    main()
