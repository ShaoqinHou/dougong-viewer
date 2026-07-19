"""OBJ export: one `o` group per part, so part identity survives the export."""
from __future__ import annotations

from pathlib import Path

from ..component import PartInstance
from ..explode import DEFAULT_GAP, placed_parts
from ..render_solid import canonical_mesh


def write_obj(
    parts: list[PartInstance],
    path: str | Path,
    t: float = 1.0,
    gap: float = DEFAULT_GAP,
) -> Path:
    """Write the bracket set at explode progress t to a Wavefront OBJ file.

    Every part is emitted as its own named object (`o step00_ludou` …),
    transformed into assembly space.
    """
    lines = ["# dougong export — t=%.3f gap=%.1f fen" % (t, gap)]
    vbase = 0
    for part, tr in placed_parts(parts, t, gap):
        m = canonical_mesh(part.component.build()).transformed(tr)
        lines.append(f"o {part.instance_id}")
        lines += [f"v {x:.6f} {y:.6f} {z:.6f}" for x, y, z in m.vertices]
        lines += ["f " + " ".join(str(i + 1 + vbase) for i in f) for f in m.faces]
        vbase += len(m.vertices)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
