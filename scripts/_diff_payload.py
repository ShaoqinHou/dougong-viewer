"""Temp diagnostic: diff old green viewer payloads vs current core output."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import build_preset
from dougong.verify import part_prims, _combined


def old_parts(n):
    raw = open(f"viewer/data_puzuo{n}.js", encoding="utf-8").read()
    data = json.loads(raw.split("=", 1)[1].strip().rstrip(";"))
    return data["parts"]


def aabb_of_verts(verts, tr):
    import math
    ox, oy, oz = tr["offset"]
    rz = math.radians(tr.get("rz") or 0.0)
    c, s = math.cos(rz), math.sin(rz)
    pts = []
    for x, y, z in verts:
        pts.append((ox + c * x - s * y, oy + s * x + c * y, oz + z))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def main(n):
    old = {p["id"]: p for p in old_parts(n)}
    bs = build_preset(n)
    new = {p.instance_id: p for p in bs.parts}
    print(f"=== {n} puzuo: old {len(old)} parts, new {len(new)} parts ===")
    only_old = sorted(set(old) - set(new))
    only_new = sorted(set(new) - set(old))
    if only_old:
        print("only in OLD:", only_old)
    if only_new:
        print("only in NEW:", only_new)
    rows = []
    for pid in sorted(set(old) & set(new)):
        o, w = old[pid], new[pid]
        ot = o["transform"]
        nt = w.transform
        doff = [round(nt.offset[i] - ot["offset"][i], 3) for i in range(3)]
        drz = round((nt.rz or 0) - (ot["rz"] or 0), 3)
        # world AABBs
        o_lo, o_hi = aabb_of_verts(o["mesh"]["vertices"], ot)
        prims = part_prims(w)
        n_lo, n_hi = _combined(prims)
        dlo = [round(n_lo[i] - o_lo[i], 2) for i in range(3)]
        dhi = [round(n_hi[i] - o_hi[i], 2) for i in range(3)]
        if any(abs(v) > 0.01 for v in doff) or abs(drz) > 0.01 or \
           any(abs(v) > 0.02 for v in dlo) or any(abs(v) > 0.02 for v in dhi):
            rows.append((pid, doff, drz, dlo, dhi,
                         o.get("clearance"), w.clearance))
    print(f"{len(rows)} parts differ (offset>0.01 or AABB>0.02):")
    for pid, doff, drz, dlo, dhi, oc, nc in rows:
        print(f"  {pid}: doff={doff} drz={drz} dAABBlo={dlo} dAABBhi={dhi} clear {oc}->{nc}")


if __name__ == "__main__":
    for n in [int(a) for a in sys.argv[1:]] or [5]:
        main(n)
