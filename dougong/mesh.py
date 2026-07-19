"""Minimal polygon-mesh toolkit for dougong parts.

Every component is modeled as a composite of non-overlapping primitives
(boxes and frustums), so no boolean CSG is needed and exports stay clean.

Units: fen 分 of the Yingzao Fashi cai-fen modular system (see units.py).

Coordinate conventions
----------------------
Assembly space:
    X — transverse; positive toward the building exterior (出跳 direction).
    Y — longitudinal; along the wall / architrave line.
    Z — up.
Local part space:
    every elongated part is modeled with its length along X, width along Y
    and height along Z; longitudinal parts are rotated into place with
    Transform(rz=90).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

Vec = tuple[float, float, float]

UP: Vec = (0.0, 0.0, 1.0)


def solid_intervals(lo: float, hi: float,
                    holes: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Return the pieces of ``[lo, hi]`` left after interval subtraction."""

    clipped = sorted((max(lo, a), min(hi, b)) for a, b in holes
                     if min(hi, b) > max(lo, a) + 1e-9)
    merged: list[list[float]] = []
    for a, b in clipped:
        if merged and a <= merged[-1][1] + 1e-9:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out, cursor = [], lo
    for a, b in merged:
        if a > cursor + 1e-9:
            out.append((cursor, a))
        cursor = max(cursor, b)
    if hi > cursor + 1e-9:
        out.append((cursor, hi))
    return out


def _rot_z(p: Vec, deg: float) -> Vec:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    x, y, z = p
    return (c * x - s * y, s * x + c * y, z)


def _rot_y(p: Vec, deg: float) -> Vec:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    x, y, z = p
    return (c * x + s * z, y, -s * x + c * z)


@dataclass(frozen=True)
class Transform:
    """Placement of a part: rotate about Y, then about Z, then translate.

    ry is used for tilted parts (昂 ang); rz orients transverse (0) vs
    longitudinal (90) parts; offset is the part's local origin in
    assembly space.
    """

    offset: Vec = (0.0, 0.0, 0.0)
    rz: float = 0.0
    ry: float = 0.0

    def apply(self, p: Vec) -> Vec:
        x, y, z = _rot_z(_rot_y(p, self.ry), self.rz)
        return (x + self.offset[0], y + self.offset[1], z + self.offset[2])

    def apply_dir(self, d: Vec) -> Vec:
        """Rotate a direction vector (no translation)."""
        return _rot_z(_rot_y(d, self.ry), self.rz)

    def translated(self, delta: Vec) -> Transform:
        o = self.offset
        return Transform(
            (o[0] + delta[0], o[1] + delta[1], o[2] + delta[2]), self.rz, self.ry
        )


_BOX_FACES = (
    (0, 3, 2, 1),  # bottom (-z)
    (4, 5, 6, 7),  # top (+z)
    (0, 1, 5, 4),  # -y
    (1, 2, 6, 5),  # +x
    (2, 3, 7, 6),  # +y
    (3, 0, 4, 7),  # -x
)


def _signed_area(points: list[tuple[float, float]]) -> float:
    a = 0.0
    for i in range(len(points)):
        x0, z0 = points[i]
        x1, z1 = points[(i + 1) % len(points)]
        a += x0 * z1 - x1 * z0
    return a / 2


def _triangulate(points: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Ear-clipping triangulation of a simple (possibly non-convex) polygon."""
    idx = list(range(len(points)))
    if _signed_area(points) < 0:
        idx.reverse()

    def cross(a, b, c):
        (ax, az), (bx, bz), (cx, cz) = points[a], points[b], points[c]
        return (bx - ax) * (cz - bz) - (bz - az) * (cx - bx)

    def in_tri(p, a, b, c):
        (px, pz), (ax, az), (bx, bz), (cx, cz) = points[p], points[a], points[b], points[c]
        d1 = (bx - ax) * (pz - az) - (bz - az) * (px - ax)
        d2 = (cx - bx) * (pz - bz) - (cz - bz) * (px - bx)
        d3 = (ax - cx) * (pz - cz) - (az - cz) * (px - cx)
        return d1 >= -1e-9 and d2 >= -1e-9 and d3 >= -1e-9

    tris: list[tuple[int, int, int]] = []
    guard = 0
    while len(idx) > 3 and guard < 1000:
        guard += 1
        ear = False
        for i in range(len(idx)):
            a, b, c = idx[i - 1], idx[i], idx[(i + 1) % len(idx)]
            if cross(a, b, c) <= 1e-9:
                continue
            if any(in_tri(p, a, b, c) for p in idx if p not in (a, b, c)):
                continue
            tris.append((a, b, c))
            idx.pop(i)
            ear = True
            break
        if not ear:
            break
    if len(idx) == 3:
        tris.append((idx[0], idx[1], idx[2]))
    else:  # degenerate fallback: fan
        for k in range(1, len(idx) - 1):
            tris.append((idx[0], idx[k], idx[k + 1]))
    return tris


@dataclass
class Mesh:
    """A simple quad mesh in local coordinates (fen units).

    `boxes` / `prisms` record the generating primitives (local coords) so
    dougong.verify can run exact box-collision checks between parts.
    """

    name: str = ""
    vertices: list[Vec] = field(default_factory=list)
    faces: list[tuple[int, ...]] = field(default_factory=list)
    boxes: list[tuple[Vec, Vec]] = field(default_factory=list)      # (corner, size)
    prisms: list[tuple[list, float, float]] = field(default_factory=list)
    # Frustum specs are either legacy
    # (bottom-size, top-size, z0, z1, shared-centre) or
    # (bottom-size, top-size, z0, z1, bottom-centre, top-centre).
    frustums: list[tuple] = field(default_factory=list)

    # -- primitives ----------------------------------------------------
    def add_box(self, size: Vec, corner: Vec = (0.0, 0.0, 0.0)) -> None:
        """Axis-aligned box grown from its minimum corner."""
        sx, sy, sz = size
        x0, y0, z0 = corner
        x1, y1, z1 = x0 + sx, y0 + sy, z0 + sz
        self.boxes.append((corner, size))
        base = len(self.vertices)
        self.vertices += [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        self.faces += [tuple(base + i for i in f) for f in _BOX_FACES]

    def add_box_centered(
        self, sx: float, sy: float, z0: float, z1: float, cx: float = 0.0, cy: float = 0.0
    ) -> None:
        """Box centered on (cx, cy), spanning z0..z1."""
        self.add_box((sx, sy, z1 - z0), (cx - sx / 2, cy - sy / 2, z0))

    def add_frustum_z(
        self,
        size_bottom: tuple[float, float],
        size_top: tuple[float, float],
        z0: float,
        z1: float,
        center: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        """Frustum centered on `center`: bottom rect at z0, top rect at z1.

        Used for the tapered 欹 (qi) base of dou blocks.
        """
        cx, cy = center
        bx, by = size_bottom[0] / 2, size_bottom[1] / 2
        tx, ty = size_top[0] / 2, size_top[1] / 2
        self.frustums.append((size_bottom, size_top, z0, z1, center))
        base = len(self.vertices)
        self.vertices += [
            (cx - bx, cy - by, z0), (cx + bx, cy - by, z0),
            (cx + bx, cy + by, z0), (cx - bx, cy + by, z0),
            (cx - tx, cy - ty, z1), (cx + tx, cy - ty, z1),
            (cx + tx, cy + ty, z1), (cx - tx, cy + ty, z1),
        ]
        self.faces += [tuple(base + i for i in f) for f in _BOX_FACES]

    def add_frustum_bounds(
        self,
        bottom: tuple[float, float, float, float],
        top: tuple[float, float, float, float],
        z0: float,
        z1: float,
    ) -> None:
        """Add a truncated rectangular prism with independently moving faces.

        This is used to retain a dou's tapered qi exactly while subtracting
        a vertical pin channel.  It is still an analytic convex primitive,
        not a triangulated/voxel approximation.
        """

        bx0, bx1, by0, by1 = bottom
        tx0, tx1, ty0, ty1 = top
        # A clipped vertical channel can meet a widening frustum part-way up,
        # producing a legitimate triangular wedge with zero width on one
        # face.  Keep that analytic primitive; reject only intervals that
        # have no extent on *both* faces.
        if z1 - z0 <= 1e-9 or \
                max(bx1 - bx0, tx1 - tx0) <= 1e-9 or \
                max(by1 - by0, ty1 - ty0) <= 1e-9:
            return
        bsize, tsize = (bx1 - bx0, by1 - by0), (tx1 - tx0, ty1 - ty0)
        bc = ((bx0 + bx1) / 2, (by0 + by1) / 2)
        tc = ((tx0 + tx1) / 2, (ty0 + ty1) / 2)
        self.frustums.append((bsize, tsize, z0, z1, bc, tc))
        base = len(self.vertices)
        self.vertices += [
            (bx0, by0, z0), (bx1, by0, z0),
            (bx1, by1, z0), (bx0, by1, z0),
            (tx0, ty0, z1), (tx1, ty0, z1),
            (tx1, ty1, z1), (tx0, ty1, z1),
        ]
        self.faces += [tuple(base + i for i in f) for f in _BOX_FACES]

    def add_prism_xz(
        self, points: list[tuple[float, float]], y0: float, y1: float
    ) -> None:
        """Prism from an X-Z side profile (list of (x, z)) extruded y0..y1.

        Caps are ear-clip triangulated, so non-convex profiles (the 昂's
        seat shoulders) render correctly in any viewer.
        """
        n = len(points)
        self.prisms.append((list(points), y0, y1))
        base = len(self.vertices)
        for y in (y0, y1):
            self.vertices += [(x, y, z) for x, z in points]
        for tri in _triangulate(points):
            self.faces.append(tuple(base + i for i in tri))
            self.faces.append(tuple(base + n + i for i in reversed(tri)))
        for i in range(n):
            j = (i + 1) % n
            self.faces.append((base + i, base + j, base + n + j, base + n + i))

    # -- whole-mesh ops --------------------------------------------------
    def merge(self, other: Mesh) -> Mesh:
        base = len(self.vertices)
        self.vertices += other.vertices
        self.faces += [tuple(i + base for i in f) for f in other.faces]
        self.boxes += other.boxes
        self.prisms += other.prisms
        self.frustums += other.frustums
        return self

    def _signed_volume(self, face_ids: list[int]) -> float:
        """Signed volume enclosed by the given faces (divergence theorem).

        Fan-triangulating each planar face from its first vertex is exact
        for signed contributions, convex or not.
        """
        v = 0.0
        for fi in face_ids:
            f = self.faces[fi]
            p0 = self.vertices[f[0]]
            for k in range(1, len(f) - 1):
                p1, p2 = self.vertices[f[k]], self.vertices[f[k + 1]]
                v += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1])
                      - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                      + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0]))
        return v / 6.0

    def unify_winding(self) -> None:
        """Rewind every face so each shell winds consistently outward (CCW).

        Two faces sharing an edge must traverse it in opposite directions:
        a BFS over the shared-edge graph propagates that constraint from a
        seed per connected shell, then the shell's signed volume fixes the
        global sign (negative => flip the whole shell).  Only index ORDER
        within faces changes — vertices are never reordered or welded, so
        fan triangulation downstream is unaffected.  Non-manifold edges
        (not shared by exactly two faces) carry no constraint and are
        skipped; the solids built here are closed and manifold.
        """
        n = len(self.faces)
        if n == 0:
            return
        edge_use: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for fi, face in enumerate(self.faces):
            m = len(face)
            for k in range(m):
                a, b = face[k], face[(k + 1) % m]
                if a == b:
                    continue
                key = (a, b) if a < b else (b, a)
                edge_use.setdefault(key, []).append((fi, 1 if a < b else -1))
        # keep[f] = +1 keeps a face's input order, -1 reverses it.
        # Consistency across a shared edge: keep[f0]*d0 == -keep[f1]*d1.
        adj: list[list[tuple[int, int]]] = [[] for _ in range(n)]
        for uses in edge_use.values():
            if len(uses) != 2:
                continue
            (f0, d0), (f1, d1) = uses
            adj[f0].append((f1, -d0 * d1))
            adj[f1].append((f0, -d0 * d1))
        keep = [0] * n
        comps: list[list[int]] = []
        for seed in range(n):
            if keep[seed]:
                continue
            keep[seed] = 1
            comp = [seed]
            stack = [seed]
            while stack:
                f0 = stack.pop()
                for f1, rel in adj[f0]:
                    if not keep[f1]:
                        keep[f1] = keep[f0] * rel
                        comp.append(f1)
                        stack.append(f1)
            comps.append(comp)
        # Apply the consistency flips first; only then is each shell's
        # signed volume meaningful (input winding can be mixed, and its
        # volume sign says nothing about the unified orientation).
        self.faces = [face if keep[fi] > 0 else tuple(reversed(face))
                      for fi, face in enumerate(self.faces)]
        for comp in comps:
            if self._signed_volume(comp) < 0:
                for fi in comp:
                    self.faces[fi] = tuple(reversed(self.faces[fi]))

    def transformed(self, t: Transform) -> Mesh:
        return Mesh(self.name, [t.apply(p) for p in self.vertices], list(self.faces))

    def bounds(self) -> tuple[Vec, Vec]:
        xs, ys, zs = zip(*self.vertices)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    # -- export ------------------------------------------------------------
    def to_obj(self) -> str:
        lines = [f"o {self.name or 'mesh'}"]
        lines += [f"v {x:.6f} {y:.6f} {z:.6f}" for x, y, z in self.vertices]
        lines += ["f " + " ".join(str(i + 1) for i in f) for f in self.faces]
        return "\n".join(lines) + "\n"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "vertices": [list(p) for p in self.vertices],
            "faces": [list(f) for f in self.faces],
        }
