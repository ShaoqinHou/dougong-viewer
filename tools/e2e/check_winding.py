"""Throwaway QA tool (NOT shipped): ray-parity winding check + payload
vertex-identity diff for dougong viewer datasets.

Usage (from project root):
  python tools/e2e/check_winding.py viewer/data.js [viewer/data_puzuo4.js ...]
      Ray-parity test per face of every part: cast a ray from the face
      centroid along its Newell normal, count mesh intersections
      (odd = wound INWARD).  Reported twice:
        global — intersections against the part's whole mesh (the
                 heuristic from the original diagnosis; contact faces
                 between touching primitives can read as false positives);
        shell  — intersections against the face's own connected shell
                 only (each primitive is a closed solid, so this is exact).
      Exit 1 if any shell-parity face is inward.

  python tools/e2e/check_winding.py --compare OLD.js NEW.js
      Vertex-identity proof: every part present in both payloads must have
      byte-identical vertex arrays (only face index ORDER may differ).
      Exit 1 on any vertex mismatch.
"""
from __future__ import annotations

import json
import math
import sys

EPS_T = 1e-6


def load_payload(path: str) -> dict:
    text = open(path, encoding="utf-8").read().strip()
    if text.startswith("window.ASSEMBLY"):
        text = text.split("=", 1)[1].strip().rstrip(";")
    return json.loads(text)


# ---------------------------------------------------------------- geometry
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def newell(verts, face):
    nx = ny = nz = 0.0
    m = len(face)
    for k in range(m):
        x0, y0, z0 = verts[face[k]]
        x1, y1, z1 = verts[face[(k + 1) % m]]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    n = (nx, ny, nz)
    length = math.sqrt(dot(n, n))
    if length < 1e-12:
        return None
    return (nx / length, ny / length, nz / length)


def triangulate(face):
    return [(face[0], face[k], face[k + 1]) for k in range(1, len(face) - 1)]


def ray_hits(origin, direction, verts, tris):
    """Möller–Trumbore vs every triangle; unique t values (edge-hit dedupe)."""
    ts = []
    for a, b, c in tris:
        v0, v1, v2 = verts[a], verts[b], verts[c]
        e1 = sub(v1, v0)
        e2 = sub(v2, v0)
        p = cross(direction, e2)
        det = dot(e1, p)
        if -1e-12 < det < 1e-12:
            continue
        inv = 1.0 / det
        tv = sub(origin, v0)
        u = dot(tv, p) * inv
        if u < -1e-9 or u > 1.0 + 1e-9:
            continue
        q = cross(tv, e1)
        v = dot(direction, q) * inv
        if v < -1e-9 or u + v > 1.0 + 1e-9:
            continue
        t = dot(e2, q) * inv
        if t > EPS_T:
            ts.append(t)
    ts.sort()
    unique = []
    for t in ts:
        if not unique or t - unique[-1] > EPS_T:
            unique.append(t)
    return len(unique)


def shells(faces):
    """Connected components of faces via shared undirected edges."""
    edge_faces: dict[tuple[int, int], list[int]] = {}
    for fi, face in enumerate(faces):
        m = len(face)
        for k in range(m):
            a, b = face[k], face[(k + 1) % m]
            if a == b:
                continue
            key = (a, b) if a < b else (b, a)
            edge_faces.setdefault(key, []).append(fi)
    adj: list[list[int]] = [[] for _ in faces]
    for users in edge_faces.values():
        for i in users:
            adj[i].extend(j for j in users if j != i)
    comp = [-1] * len(faces)
    ncomp = 0
    for seed in range(len(faces)):
        if comp[seed] >= 0:
            continue
        comp[seed] = ncomp
        stack = [seed]
        while stack:
            f0 = stack.pop()
            for f1 in adj[f0]:
                if comp[f1] < 0:
                    comp[f1] = ncomp
                    stack.append(f1)
        ncomp += 1
    return comp, ncomp


def inward_faces(part, scope):
    """Indices of faces wound inward, per ray-parity under `scope`.

    scope='global': rays tested against the whole part mesh.
    scope='shell':  rays tested only against the face's own shell.
    """
    verts = [tuple(v) for v in part["mesh"]["vertices"]]
    faces = [tuple(f) for f in part["mesh"]["faces"]]
    face_tris = [triangulate(f) for f in faces]
    all_tris = [t for ft in face_tris for t in ft]
    comp, _ = shells(faces)
    shell_tris: dict[int, list] = {}
    for fi, ft in enumerate(face_tris):
        shell_tris.setdefault(comp[fi], []).extend(ft)

    bad = []
    for fi, face in enumerate(faces):
        if len(face) < 3:
            continue
        n = newell(verts, face)
        if n is None:
            continue
        cx = sum(verts[i][0] for i in face) / len(face)
        cy = sum(verts[i][1] for i in face) / len(face)
        cz = sum(verts[i][2] for i in face) / len(face)
        origin = (cx, cy, cz)
        target = all_tris if scope == "global" else shell_tris[comp[fi]]
        # majority vote over the exact normal + two tiny deterministic
        # jitters (robust against rays grazing a shared edge/vertex)
        votes = []
        for d in (n,
                  (n[0] + 1e-4, n[1], n[2] + 1e-4),
                  (n[0], n[1] + 1e-4, n[2] - 1e-4)):
            hits = ray_hits(origin, d, verts, target)
            votes.append(hits % 2)
        if sum(votes) >= 2:  # odd crossings on >= 2 of 3 rays
            bad.append(fi)
    return bad


def check_files(paths: list[str]) -> int:
    worst = 0
    for path in paths:
        payload = load_payload(path)
        print(f"\n== {path} ({len(payload['parts'])} parts)")
        file_bad = 0
        for part in payload["parts"]:
            n_faces = len(part["mesh"]["faces"])
            g = inward_faces(part, "global")
            s = inward_faces(part, "shell")
            if g or s:
                file_bad += len(s)
                print(f"  {part['id']:<28} faces={n_faces:<4} "
                      f"global-inward={len(g):<3} shell-inward={len(s)}")
                for fi in s[:6]:
                    verts = part["mesh"]["vertices"]
                    face = part["mesh"]["faces"][fi]
                    pts = [verts[i] for i in face]
                    print(f"      stubborn face {fi}: {pts}")
        if not file_bad:
            print("  all parts: 0 inward faces (shell parity)")
        worst += file_bad
    print(f"\nTOTAL shell-inward faces: {worst}")
    return 1 if worst else 0


def compare(old_path: str, new_path: str) -> int:
    old = {p["id"]: p for p in load_payload(old_path)["parts"]}
    new = {p["id"]: p for p in load_payload(new_path)["parts"]}
    ok = True
    if set(old) != set(new):
        print(f"  PART SET DIFF {old_path}: "
              f"only-old={sorted(set(old) - set(new))} "
              f"only-new={sorted(set(new) - set(old))}")
        ok = False
    changed_faces = 0
    for pid in sorted(set(old) & set(new)):
        vo, vn = old[pid]["mesh"]["vertices"], new[pid]["mesh"]["vertices"]
        if vo != vn:
            ok = False
            print(f"  VERTEX DIFF {pid}: "
                  f"{len(vo)} vs {len(vn)} verts; first diff at "
                  + next((str(i) for i, (a, b) in enumerate(zip(vo, vn))
                          if a != b), "len"))
        fo, fn = old[pid]["mesh"]["faces"], new[pid]["mesh"]["faces"]
        if fo != fn:
            changed_faces += 1
    tag = "OK" if ok else "FAIL"
    print(f"{tag} {old_path} vs {new_path}: vertices identical={ok}, "
          f"parts with rewound faces={changed_faces}")
    return 0 if ok else 1


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    if args[0] == "--compare":
        if len(args) != 3:
            print("usage: --compare OLD.js NEW.js")
            return 2
        return compare(args[1], args[2])
    return check_files(args)


if __name__ == "__main__":
    sys.exit(main())
