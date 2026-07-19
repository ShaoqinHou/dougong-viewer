"""Render bracket-set preview PNGs at given explode progress values.

Usage (from the project root):
    python scripts/render_preview.py --demo -t 0 0.5 1 -o previews

`--demo` builds a staircase of dummy parts so the explode machinery and
renderer can be smoke-tested before the real component library lands.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from dougong.component import Component, PartInstance
from dougong.explode import DEFAULT_GAP, ordered, placements
from dougong.mesh import Mesh, Transform
from dougong.render_solid import canonical_mesh

PALETTE = {
    "dou": "#c8a25a",   # blocks — lighter wood
    "gong": "#a0522d",  # arms — sienna
    "ang": "#8b0000",   # levers — dark red
    "fang": "#6b4226",  # ties — dark brown
}
FALLBACK = "#b5651d"


def color_of(part: PartInstance) -> str:
    for key, col in PALETTE.items():
        if key in part.component.type_name:
            return col
    return FALLBACK


def render(parts: list[PartInstance], t: float, out: str | Path,
           gap: float = DEFAULT_GAP, elev: float = 18.0, azim: float = -55.0) -> Path:
    ps = ordered(parts)
    pl = placements(ps, t, gap)
    fig = plt.figure(figsize=(10, 10))
    ax = fig.add_subplot(111, projection="3d")
    allpts: list[tuple[float, float, float]] = []
    for p in ps:
        # Preview the same single exterior B-rep shipped to Three.js. Rendering
        # raw analytic cells would reintroduce interior/coplanar faces and make
        # this visual QA path disagree with the public viewer.
        m = canonical_mesh(p.component.build()).transformed(pl[p.instance_id])
        quads = [[m.vertices[i] for i in f] for f in m.faces]
        pc = Poly3DCollection(
            quads, facecolor=color_of(p), edgecolor="k", linewidths=0.25, alpha=0.96
        )
        ax.add_collection3d(pc)
        allpts += m.vertices
    xs, ys, zs = zip(*allpts)
    spans = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]
    mid = [(max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2]
    r = max(spans) / 2 * 1.05
    ax.set_xlim(mid[0] - r, mid[0] + r)
    ax.set_ylim(mid[1] - r, mid[1] + r)
    ax.set_zlim(mid[2] - r, mid[2] + r)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(f"explode t = {t:.2f}", fontsize=10)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return out


class BoxPart(Component):
    """Dummy staircase block for smoke-testing (not a real component)."""

    def build(self) -> Mesh:
        m = Mesh(self.type_name)
        m.add_box((30, 10, self.dims_fen["h"]))
        return m


def demo_parts(n: int = 5) -> list[PartInstance]:
    parts = []
    for i in range(n):
        c = BoxPart(f"gong_demo{i}", f"演示{i}", "smoke-test block", {"h": 8 + 2 * i})
        parts.append(
            PartInstance(c, f"step{i:02d}_demo{i}", i, Transform((0, 0, 12.0 * i)))
        )
    return parts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="use dummy staircase parts")
    ap.add_argument("--puzuo", type=int, choices=[4, 5, 6, 7, 8],
                    help="build a canonical bracket set by 铺作数")
    ap.add_argument("-t", "--ts", type=float, nargs="+", default=[0.0, 0.5, 1.0])
    ap.add_argument("-o", "--outdir", default="previews")
    ap.add_argument("--gap", type=float, default=DEFAULT_GAP)
    ap.add_argument("--azim", type=float, default=-55.0)
    args = ap.parse_args()
    if args.puzuo:
        from dougong.assembly import build_preset
        bs = build_preset(args.puzuo)
        print(bs.name, "-", bs.meta()["n_parts"], "parts")
        stem = f"puzuo{args.puzuo}"
        parts = bs.parts
    elif args.demo:
        stem = "demo"
        parts = demo_parts()
    else:
        ap.error("pass --puzuo N or --demo")
    for t in args.ts:
        out = render(parts, t, Path(args.outdir) / f"{stem}_t{t:.2f}.png",
                     gap=args.gap, azim=args.azim)
        print("wrote", out)


if __name__ == "__main__":
    main()
