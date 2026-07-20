"""Geometric and procedural correctness verification.

The verifier consumes the *same generating primitives* used to make the
viewer meshes.  It distinguishes four questions that the earlier regression
guard conflated:

1. Do any two solids interpenetrate in the final state?
2. Does every declared joint meet on a real face of sufficient area?
3. Are there contacts the assembly grammar did not declare?
4. Can each part follow its complete, reversible assembly path without a
   collision or an unproved swept-volume interval?

Boxes, sloped X-Z/Y-Z prisms, and tapered dou frustums are retained as
analytic primitives.  Box/box, box/prism, prism/prism, box/frustum and
frustum/frustum volumes are integrated exactly.  The only conservative case
is prism/frustum; a positive upper bound is therefore never called "clean".
"""
from __future__ import annotations

import math
from collections import defaultdict
from functools import lru_cache

from .component import PartInstance
from .contracts import AuditReport, ValidationIssue

AABB = tuple  # ((x0,y0,z0), (x1,y1,z1))
TRAP = tuple  # (u0,u1,v0,v1,zb0,zb1,zt0,zt1), z edges linear in u
FRUST = tuple  # (z0,z1, xb0,xb1,xt0,xt1, yb0,yb1,yt0,yt1)
PRIM = tuple[str, object]

TOL = 0.01  # fen³
CONTACT_TOL = 0.05  # fen


# ---------------------------------------------------------------------------
# Primitive conversion
# ---------------------------------------------------------------------------

def _slice_z(points: list[tuple[float, float]], x: float) -> list[float]:
    """Z values where polygon edges cross vertical line ``x``."""

    zs: list[float] = []
    n = len(points)
    for i in range(n):
        (ax, az), (bx, bz) = points[i], points[(i + 1) % n]
        if abs(ax - bx) < 1e-12:
            if abs(ax - x) < 1e-9:
                zs += [az, bz]
            continue
        if (ax - x) * (bx - x) <= 0:
            t = (x - ax) / (bx - ax)
            zs.append(az + t * (bz - az))
    return zs


def _prism_traps(points: list[tuple[float, float]], y0: float, y1: float,
                 max_seg: float = 4.0) -> list[TRAP]:
    """Vertex-aligned trapezoids covering an X-Z prism.

    Extra subdivisions tighten continuous swept bounds without changing the
    exact overlap integral: every boundary remains linear in each segment.
    """

    xs = sorted({p[0] for p in points})
    out: list[TRAP] = []
    eps = 1e-7
    for xa, xb in zip(xs, xs[1:]):
        n = max(1, math.ceil((xb - xa) / max_seg))
        for k in range(n):
            u = xa + (xb - xa) * k / n
            v = xa + (xb - xa) * (k + 1) / n
            zu = _slice_z(points, u + eps) if k == 0 else _slice_z(points, u)
            zv = _slice_z(points, v - eps)
            if not zu or not zv:
                continue
            out.append((u, v, y0, y1, min(zu), min(zv), max(zu), max(zv)))
    return out


def _to_world_aabb(part: PartInstance, lo, hi) -> AABB:
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    pts = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    ws = [part.transform.apply(p) for p in pts]
    xs, ys, zs = zip(*ws)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _world_frustum(part: PartInstance, spec) -> FRUST:
    if len(spec) == 5:
        bottom, top, z0, z1, bottom_center = spec
        top_center = bottom_center
    else:
        bottom, top, z0, z1, bottom_center, top_center = spec

    def face(size, z, center):
        cx, cy = center
        sx, sy = size
        corners = [
            part.transform.apply((cx + dx * sx / 2, cy + dy * sy / 2, z))
            for dx in (-1, 1) for dy in (-1, 1)
        ]
        xs, ys, _ = zip(*corners)
        return min(xs), max(xs), min(ys), max(ys)

    xb0, xb1, yb0, yb1 = face(bottom, z0, bottom_center)
    xt0, xt1, yt0, yt1 = face(top, z1, top_center)
    wz0 = part.transform.apply((*bottom_center, z0))[2]
    wz1 = part.transform.apply((*top_center, z1))[2]
    if wz1 < wz0:
        wz0, wz1 = wz1, wz0
        xb0, xb1, xt0, xt1 = xt0, xt1, xb0, xb1
        yb0, yb1, yt0, yt1 = yt0, yt1, yb0, yb1
    return (wz0, wz1, xb0, xb1, xt0, xt1, yb0, yb1, yt0, yt1)


def part_prims(part: PartInstance) -> list[PRIM]:
    """World-space analytic primitives for one part."""

    mesh = part.component.build()
    out: list[PRIM] = []
    for corner, size in mesh.boxes:
        x0, y0, z0 = corner
        sx, sy, sz = size
        out.append(("box", _to_world_aabb(
            part, (x0, y0, z0), (x0 + sx, y0 + sy, z0 + sz))))
    if mesh.prisms:
        if abs(part.transform.ry) > 1e-9:
            raise ValueError(
                f"{part.instance_id}: Y-tilted polygon prisms are not supported; "
                "the XiaAng profile is already authored in its final slope"
            )
        rz = part.transform.rz % 360
        if not any(abs(rz - value) < 1e-8 for value in (0, 90, 180, 270, 360)):
            raise ValueError(
                f"{part.instance_id}: prism rotation must be a quarter turn, got {rz}"
            )
        for points, y0, y1 in mesh.prisms:
            # Transform the profile and extrusion analytically.  A quarter
            # turn changes an X-linear prism into a Y-linear prism; keeping
            # that distinction avoids replacing curved gong ends with AABBs.
            if abs(rz) < 1e-8 or abs(rz - 360) < 1e-8:
                transformed = [(part.transform.apply((x, 0, z))[0],
                                part.transform.apply((x, 0, z))[2])
                               for x, z in points]
                vy = sorted((part.transform.apply((0, y0, 0))[1],
                             part.transform.apply((0, y1, 0))[1]))
                for trap in _prism_traps(transformed, vy[0], vy[1]):
                    out.append(("xtrap", trap))
            elif abs(rz - 180) < 1e-8:
                transformed = [(part.transform.apply((x, 0, z))[0],
                                part.transform.apply((x, 0, z))[2])
                               for x, z in points]
                vy = sorted((part.transform.apply((0, y0, 0))[1],
                             part.transform.apply((0, y1, 0))[1]))
                for trap in _prism_traps(transformed, vy[0], vy[1]):
                    out.append(("xtrap", trap))
            else:
                transformed = [(part.transform.apply((x, 0, z))[1],
                                part.transform.apply((x, 0, z))[2])
                               for x, z in points]
                vx = sorted((part.transform.apply((0, y0, 0))[0],
                             part.transform.apply((0, y1, 0))[0]))
                for trap in _prism_traps(transformed, vx[0], vx[1]):
                    out.append(("ytrap", trap))
    if mesh.y_prisms:
        if abs(part.transform.ry) > 1e-9:
            raise ValueError(
                f"{part.instance_id}: Y-tilted polygon prisms are not supported; "
                "author the component profile in its final slope"
            )
        rz = part.transform.rz % 360
        if not any(abs(rz - value) < 1e-8
                   for value in (0, 90, 180, 270, 360)):
            raise ValueError(
                f"{part.instance_id}: prism rotation must be a quarter turn, got {rz}"
            )
        for points, x0, x1 in mesh.y_prisms:
            if abs(rz) < 1e-8 or abs(rz - 180) < 1e-8 or \
                    abs(rz - 360) < 1e-8:
                transformed = [
                    (part.transform.apply((0, y, z))[1],
                     part.transform.apply((0, y, z))[2])
                    for y, z in points
                ]
                vx = sorted((part.transform.apply((x0, 0, 0))[0],
                             part.transform.apply((x1, 0, 0))[0]))
                for trap in _prism_traps(transformed, vx[0], vx[1]):
                    out.append(("ytrap", trap))
            else:
                transformed = [
                    (part.transform.apply((0, y, z))[0],
                     part.transform.apply((0, y, z))[2])
                    for y, z in points
                ]
                vy = sorted((part.transform.apply((x0, 0, 0))[1],
                             part.transform.apply((x1, 0, 0))[1]))
                for trap in _prism_traps(transformed, vy[0], vy[1]):
                    out.append(("xtrap", trap))
    for frustum in mesh.frustums:
        out.append(("frustum", _world_frustum(part, frustum)))
    return out


def solid_component_count(part: PartInstance, tol: float = 1e-6, *,
                          primitives: list[PRIM] | None = None) -> int:
    """Count area-connected islands in one generated component solid.

    The mesh intentionally stores adjacent analytic primitives without
    welding their render vertices.  Index connectivity is therefore not a
    manufacturability test.  Two primitives belong to one timber only when
    they overlap by volume or share a positive-area face; line/point contact
    cannot join pieces of wood and remains disconnected.
    """

    prims = primitives if primitives is not None else part_prims(part)
    if not prims:
        return 0
    parent = list(range(len(prims)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def join(a: int, b: int) -> None:
        ra, rb = root(a), root(b)
        if ra != rb:
            parent[rb] = ra

    for i, a in enumerate(prims):
        for j, b in enumerate(prims[i + 1:], i + 1):
            volume, _exact = _overlap(a, b)
            if volume > tol or any(
                    area > tol for area in _prim_contacts(a, b, tol).values()):
                join(i, j)
    return len({root(index) for index in range(len(prims))})


# ---------------------------------------------------------------------------
# Exact overlap volumes
# ---------------------------------------------------------------------------

def _overlap_aabb(a: AABB, b: AABB) -> float:
    dx = min(a[1][0], b[1][0]) - max(a[0][0], b[0][0])
    dy = min(a[1][1], b[1][1]) - max(a[0][1], b[0][1])
    dz = min(a[1][2], b[1][2]) - max(a[0][2], b[0][2])
    return max(0.0, dx) * max(0.0, dy) * max(0.0, dz)


def _line(v0: float, v1: float, x0: float, x1: float, x: float) -> float:
    if abs(x1 - x0) < 1e-12:
        return (v0 + v1) / 2
    return v0 + (v1 - v0) * (x - x0) / (x1 - x0)


def _root(v0: float, v1: float, x0: float, x1: float, value: float) -> float | None:
    if abs(v1 - v0) < 1e-12:
        return None
    return x0 + (value - v0) * (x1 - x0) / (v1 - v0)


def _trap_rect_xz_area(t: TRAP, bx0: float, bx1: float,
                       bz0: float, bz1: float) -> float:
    """Exact area of one X-Z trapezoid intersected by a rectangle."""

    x0, x1, _y0, _y1, zb0, zb1, zt0, zt1 = t
    xa, xb = max(x0, bx0), min(x1, bx1)
    if xa >= xb:
        return 0.0

    def zb(x):
        return _line(zb0, zb1, x0, x1, x)

    def zt(x):
        return _line(zt0, zt1, x0, x1, x)

    points = {xa, xb}
    for c in (bz0, bz1):
        for a0, a1 in ((zb0, zb1), (zt0, zt1)):
            root = _root(a0, a1, x0, x1, c)
            if root is not None and xa < root < xb:
                points.add(root)
    xs = sorted(points)
    area = 0.0
    for u, v in zip(xs, xs[1:]):
        def height(x):
            return max(0.0, min(zt(x), bz1) - max(zb(x), bz0))
        area += (height(u) + height(v)) * (v - u) / 2
    return area


def _overlap_trap_box(t: TRAP, box: AABB) -> float:
    (bx0, by0, bz0), (bx1, by1, bz1) = box
    dy = min(t[3], by1) - max(t[2], by0)
    if dy <= 0:
        return 0.0
    return _trap_rect_xz_area(t, bx0, bx1, bz0, bz1) * dy


def _line_intersection(a0, a1, b0, b1, x0, x1) -> float | None:
    d0, d1 = a0 - b0, a1 - b1
    if abs(d1 - d0) < 1e-12:
        return None
    return x0 - d0 * (x1 - x0) / (d1 - d0)


def _trap_trap_xz_area(a: TRAP, b: TRAP) -> float:
    """Exact X-Z intersection area of two linear trapezoids."""

    xa, xb = max(a[0], b[0]), min(a[1], b[1])
    if xa >= xb:
        return 0.0

    def vals(t: TRAP, x: float) -> tuple[float, float]:
        return (
            _line(t[4], t[5], t[0], t[1], x),
            _line(t[6], t[7], t[0], t[1], x),
        )

    points = {xa, xb}
    # Every min/max/zero switch is an intersection between two of the four
    # boundary lines.  Adding all pairwise roots makes h(x) linear per span.
    va0 = (*vals(a, xa), *vals(b, xa))
    va1 = (*vals(a, xb), *vals(b, xb))
    for i in range(4):
        for j in range(i + 1, 4):
            root = _line_intersection(va0[i], va1[i], va0[j], va1[j], xa, xb)
            if root is not None and xa < root < xb:
                points.add(root)
    xs = sorted(points)
    area = 0.0
    for u, v in zip(xs, xs[1:]):
        def height(x):
            ab, at = vals(a, x)
            bb, bt = vals(b, x)
            return max(0.0, min(at, bt) - max(ab, bb))
        area += (height(u) + height(v)) * (v - u) / 2
    return area


def _overlap_trap_trap(a: TRAP, b: TRAP) -> float:
    dy = min(a[3], b[3]) - max(a[2], b[2])
    if dy <= 0:
        return 0.0
    return _trap_trap_xz_area(a, b) * dy


def _frust_bounds(f: FRUST, z: float) -> tuple[float, float, float, float]:
    z0, z1, xb0, xb1, xt0, xt1, yb0, yb1, yt0, yt1 = f
    return (
        _line(xb0, xt0, z0, z1, z),
        _line(xb1, xt1, z0, z1, z),
        _line(yb0, yt0, z0, z1, z),
        _line(yb1, yt1, z0, z1, z),
    )


def _integrate_interval_product(z0: float, z1: float, breaks: set[float], fn) -> float:
    points = sorted({z0, z1, *(z for z in breaks if z0 < z < z1)})
    total = 0.0
    for a, b in zip(points, points[1:]):
        m = (a + b) / 2
        total += (b - a) * (fn(a) + 4 * fn(m) + fn(b)) / 6
    return total


def _overlap_frust_box(f: FRUST, box: AABB) -> float:
    (bx0, by0, bz0), (bx1, by1, bz1) = box
    za, zb = max(f[0], bz0), min(f[1], bz1)
    if za >= zb:
        return 0.0
    breaks: set[float] = set()
    for v0, v1 in ((f[2], f[4]), (f[3], f[5])):
        for edge in (bx0, bx1):
            root = _root(v0, v1, f[0], f[1], edge)
            if root is not None:
                breaks.add(root)
    for v0, v1 in ((f[6], f[8]), (f[7], f[9])):
        for edge in (by0, by1):
            root = _root(v0, v1, f[0], f[1], edge)
            if root is not None:
                breaks.add(root)

    def area(z):
        x0, x1, y0, y1 = _frust_bounds(f, z)
        dx = max(0.0, min(x1, bx1) - max(x0, bx0))
        dy = max(0.0, min(y1, by1) - max(y0, by0))
        return dx * dy

    return _integrate_interval_product(za, zb, breaks, area)


def _overlap_frust_frust(a: FRUST, b: FRUST) -> float:
    za, zb = max(a[0], b[0]), min(a[1], b[1])
    if za >= zb:
        return 0.0
    breaks: set[float] = set()
    # switches of max(left), min(right), and zero overlap
    for axis in ((2, 3, 4, 5), (6, 7, 8, 9)):
        al0, ar0, al1, ar1 = (a[i] for i in axis)
        bl0, br0, bl1, br1 = (b[i] for i in axis)
        lines = ((al0, al1), (ar0, ar1), (bl0, bl1), (br0, br1))
        for i in range(4):
            for j in range(i + 1, 4):
                ai0 = _line(lines[i][0], lines[i][1], a[0] if i < 2 else b[0],
                            a[1] if i < 2 else b[1], za)
                ai1 = _line(lines[i][0], lines[i][1], a[0] if i < 2 else b[0],
                            a[1] if i < 2 else b[1], zb)
                aj0 = _line(lines[j][0], lines[j][1], a[0] if j < 2 else b[0],
                            a[1] if j < 2 else b[1], za)
                aj1 = _line(lines[j][0], lines[j][1], a[0] if j < 2 else b[0],
                            a[1] if j < 2 else b[1], zb)
                root = _line_intersection(ai0, ai1, aj0, aj1, za, zb)
                if root is not None:
                    breaks.add(root)

    def area(z):
        ax0, ax1, ay0, ay1 = _frust_bounds(a, z)
        bx0, bx1, by0, by1 = _frust_bounds(b, z)
        return max(0.0, min(ax1, bx1) - max(ax0, bx0)) * \
            max(0.0, min(ay1, by1) - max(ay0, by0))

    return _integrate_interval_product(za, zb, breaks, area)


def _trap_slice_interval(t: TRAP, z: float) -> tuple[float, float] | None:
    """Horizontal interval through one convex X-Z trapezoid."""

    polygon = [(t[0], t[4]), (t[1], t[5]),
               (t[1], t[7]), (t[0], t[6])]
    xs: list[float] = []
    for (x0, z0), (x1, z1) in zip(polygon, polygon[1:] + polygon[:1]):
        if abs(z1 - z0) < 1e-12:
            if abs(z - z0) < 1e-9:
                xs += [x0, x1]
            continue
        if (z0 - z) * (z1 - z) <= 0:
            q = (z - z0) / (z1 - z0)
            xs.append(x0 + q * (x1 - x0))
    if len(xs) < 2:
        return None
    return min(xs), max(xs)


def _adaptive_simpson(fn, a: float, b: float, eps: float = 1e-7,
                      depth: int = 12) -> float:
    if b <= a:
        return 0.0
    m = (a + b) / 2
    fa, fm, fb = fn(a), fn(m), fn(b)
    whole = (b - a) * (fa + 4 * fm + fb) / 6

    def rec(x0, x1, f0, fm0, f1, estimate, remaining):
        mid = (x0 + x1) / 2
        lm, rm = (x0 + mid) / 2, (mid + x1) / 2
        flm, frm = fn(lm), fn(rm)
        left = (mid - x0) * (f0 + 4 * flm + fm0) / 6
        right = (x1 - mid) * (fm0 + 4 * frm + f1) / 6
        if remaining <= 0 or abs(left + right - estimate) <= 15 * eps:
            return left + right + (left + right - estimate) / 15
        return rec(x0, mid, f0, flm, fm0, left, remaining - 1) + \
            rec(mid, x1, fm0, frm, f1, right, remaining - 1)

    return max(0.0, rec(a, b, fa, fm, fb, whole, depth))


def _overlap_trap_frust(t: TRAP, f: FRUST) -> float:
    za = max(min(t[4], t[5]), f[0])
    zb = min(max(t[6], t[7]), f[1])
    if za >= zb:
        return 0.0
    breaks = {za, zb, t[4], t[5], t[6], t[7], f[0], f[1]}

    def area(z):
        interval = _trap_slice_interval(t, z)
        if interval is None:
            return 0.0
        fx0, fx1, fy0, fy1 = _frust_bounds(f, z)
        dx = _rect_area(interval[0], interval[1], fx0, fx1)
        dy = _rect_area(t[2], t[3], fy0, fy1)
        return dx * dy

    points = sorted(x for x in breaks if za <= x <= zb)
    return sum(_adaptive_simpson(area, a, b) for a, b in zip(points, points[1:]))


def _overlap_cross_traps(xtrap: TRAP, ytrap: TRAP) -> float:
    za = max(min(xtrap[4], xtrap[5]), min(ytrap[4], ytrap[5]))
    zb = min(max(xtrap[6], xtrap[7]), max(ytrap[6], ytrap[7]))
    if za >= zb:
        return 0.0
    breaks = {za, zb, xtrap[4], xtrap[5], xtrap[6], xtrap[7],
              ytrap[4], ytrap[5], ytrap[6], ytrap[7]}

    def area(z):
        xi, yi = _trap_slice_interval(xtrap, z), _trap_slice_interval(ytrap, z)
        if xi is None or yi is None:
            return 0.0
        return _rect_area(xi[0], xi[1], ytrap[2], ytrap[3]) * \
            _rect_area(yi[0], yi[1], xtrap[2], xtrap[3])

    points = sorted(x for x in breaks if za <= x <= zb)
    return sum(_adaptive_simpson(area, a, b) for a, b in zip(points, points[1:]))


def _combined(prims: list[PRIM]) -> AABB:
    los, his = [], []
    for kind, prim in prims:
        if kind == "box":
            los.append(prim[0])
            his.append(prim[1])
        elif kind == "xtrap":
            x0, x1, y0, y1, zb0, zb1, zt0, zt1 = prim
            los.append((x0, y0, min(zb0, zb1)))
            his.append((x1, y1, max(zt0, zt1)))
        elif kind == "ytrap":
            y0, y1, x0, x1, zb0, zb1, zt0, zt1 = prim
            los.append((x0, y0, min(zb0, zb1)))
            his.append((x1, y1, max(zt0, zt1)))
        else:
            z0, z1, xb0, xb1, xt0, xt1, yb0, yb1, yt0, yt1 = prim
            los.append((min(xb0, xt0), min(yb0, yt0), z0))
            his.append((max(xb1, xt1), max(yb1, yt1), z1))
    return (
        tuple(min(p[i] for p in los) for i in range(3)),
        tuple(max(p[i] for p in his) for i in range(3)),
    )


def _overlap(a: PRIM, b: PRIM) -> tuple[float, bool]:
    """Return (volume or safe upper bound, exact?)."""

    ka, kb = a[0], b[0]
    if ka == "box" and kb == "box":
        return _overlap_aabb(a[1], b[1]), True
    if ka == "xtrap" and kb == "xtrap":
        return _overlap_trap_trap(a[1], b[1]), True
    if ka == "ytrap" and kb == "ytrap":
        return _overlap_trap_trap(a[1], b[1]), True
    if {ka, kb} == {"box", "xtrap"}:
        trap, box = (a[1], b[1]) if ka == "xtrap" else (b[1], a[1])
        return _overlap_trap_box(trap, box), True
    if {ka, kb} == {"box", "ytrap"}:
        trap, box = (a[1], b[1]) if ka == "ytrap" else (b[1], a[1])
        (x0, y0, z0), (x1, y1, z1) = box
        return _overlap_trap_box(trap, ((y0, x0, z0), (y1, x1, z1))), True
    if {ka, kb} == {"box", "frustum"}:
        frust, box = (a[1], b[1]) if ka == "frustum" else (b[1], a[1])
        return _overlap_frust_box(frust, box), True
    if ka == "frustum" and kb == "frustum":
        return _overlap_frust_frust(a[1], b[1]), True
    if {ka, kb} == {"xtrap", "ytrap"}:
        xt, yt = (a[1], b[1]) if ka == "xtrap" else (b[1], a[1])
        return _overlap_cross_traps(xt, yt), True
    if {ka, kb} == {"xtrap", "frustum"}:
        trap, frust = (a[1], b[1]) if ka == "xtrap" else (b[1], a[1])
        return _overlap_trap_frust(trap, frust), True
    if {ka, kb} == {"ytrap", "frustum"}:
        trap, frust = (a[1], b[1]) if ka == "ytrap" else (b[1], a[1])
        return _overlap_trap_frust(trap, _swap_frust_xy(frust)), True
    return _overlap_aabb(_combined([a]), _combined([b])), False


def _pair_overlap(prims_a: list[PRIM], prims_b: list[PRIM]) -> tuple[float, bool]:
    volume, exact = 0.0, True
    for a in prims_a:
        for b in prims_b:
            v, is_exact = _overlap(a, b)
            volume += v
            exact = exact and is_exact
    return volume, exact


def verify(bracket_set, tol: float = TOL) -> list[tuple[str, str, float]]:
    """Legacy final-fit report, now using exact analytic volumes."""

    parts = bracket_set.parts if hasattr(bracket_set, "parts") else bracket_set
    prims = {p.instance_id: part_prims(p) for p in parts}
    clips: list[tuple[str, str, float]] = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            volume, _exact = _pair_overlap(prims[a.instance_id], prims[b.instance_id])
            if volume > tol:
                clips.append((a.instance_id, b.instance_id, round(volume, 3)))
    return clips


# ---------------------------------------------------------------------------
# Exact planar contact areas
# ---------------------------------------------------------------------------

def _rect_area(a0, a1, b0, b1) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def _box_box_contact(a: AABB, b: AABB, tol: float) -> dict[int, float]:
    out: dict[int, float] = {}
    for axis in range(3):
        if min(abs(a[1][axis] - b[0][axis]), abs(b[1][axis] - a[0][axis])) > tol:
            continue
        others = [i for i in range(3) if i != axis]
        d0 = _rect_area(a[0][others[0]], a[1][others[0]],
                        b[0][others[0]], b[1][others[0]])
        d1 = _rect_area(a[0][others[1]], a[1][others[1]],
                        b[0][others[1]], b[1][others[1]])
        if d0 > 0 and d1 > 0:
            out[axis] = d0 * d1
    return out


def _flat_edge_area(t: TRAP, z: float, bx0: float, bx1: float,
                    by0: float, by1: float, top: bool, tol: float) -> float:
    e0, e1 = (t[6], t[7]) if top else (t[4], t[5])
    if abs(e0 - z) > tol or abs(e1 - z) > tol:
        return 0.0
    return _rect_area(t[0], t[1], bx0, bx1) * _rect_area(t[2], t[3], by0, by1)


def _box_trap_contact(box: AABB, trap: TRAP, tol: float) -> dict[int, float]:
    out: dict[int, float] = defaultdict(float)
    (bx0, by0, bz0), (bx1, by1, bz1) = box
    # horizontal faces
    for z in (bz0, bz1):
        out[2] += _flat_edge_area(trap, z, bx0, bx1, by0, by1, False, tol)
        out[2] += _flat_edge_area(trap, z, bx0, bx1, by0, by1, True, tol)
    # extrusion side faces (Y)
    if min(abs(by1 - trap[2]), abs(trap[3] - by0),
           abs(by0 - trap[3]), abs(trap[2] - by1)) <= tol:
        out[1] += _trap_rect_xz_area(trap, bx0, bx1, bz0, bz1)
    # end faces (X)
    for x, zb, zt in ((trap[0], trap[4], trap[6]),
                      (trap[1], trap[5], trap[7])):
        if min(abs(x - bx0), abs(x - bx1)) <= tol:
            out[0] += _rect_area(trap[2], trap[3], by0, by1) * \
                _rect_area(min(zb, zt), max(zb, zt), bz0, bz1)
    return dict(out)


def _trap_trap_contact(a: TRAP, b: TRAP, tol: float) -> dict[int, float]:
    out: dict[int, float] = defaultdict(float)
    # Y extrusion faces
    if min(abs(a[3] - b[2]), abs(b[3] - a[2]),
           abs(a[2] - b[3]), abs(b[2] - a[3])) <= tol:
        out[1] += _trap_trap_xz_area(a, b)
    # X end faces
    for ax, az0, az1 in ((a[0], a[4], a[6]), (a[1], a[5], a[7])):
        for bx, bz0, bz1 in ((b[0], b[4], b[6]), (b[1], b[5], b[7])):
            if abs(ax - bx) <= tol:
                out[0] += _rect_area(a[2], a[3], b[2], b[3]) * \
                    _rect_area(min(az0, az1), max(az0, az1),
                               min(bz0, bz1), max(bz0, bz1))
    # Coincident profile edges extrude to genuine planar faces.  Preserve a
    # separate axis key (3 = sloped X-Z face) so a contract may distinguish
    # horizontal bearing from the documented ang/huatouzi sloping interface.
    xa, xb = max(a[0], b[0]), min(a[1], b[1])
    dy = _rect_area(a[2], a[3], b[2], b[3])
    if xa < xb and dy > 0:
        for ae in ((a[4], a[5]), (a[6], a[7])):
            for be in ((b[4], b[5]), (b[6], b[7])):
                av0 = _line(*ae, a[0], a[1], xa)
                av1 = _line(*ae, a[0], a[1], xb)
                bv0 = _line(*be, b[0], b[1], xa)
                bv1 = _line(*be, b[0], b[1], xb)
                if abs(av0 - bv0) <= tol and abs(av1 - bv1) <= tol:
                    dz = ((av1 - av0) + (bv1 - bv0)) / 2
                    area = math.hypot(xb - xa, dz) * dy
                    if abs(dz) <= tol:
                        out[2] += area
                    else:
                        out[3] += area
    return dict(out)


def _cross_trap_contact(xtrap: TRAP, ytrap: TRAP,
                        tol: float) -> dict[int, float]:
    """Planar contact between orthogonally extruded trapezoids.

    Only horizontal faces can have non-zero area: a sloping edge meeting the
    other solid is a line and is deliberately not promoted to support.
    """

    out: dict[int, float] = defaultdict(float)
    # xtrap footprint: X=u range, Y=v range.  ytrap footprint: Y=u,
    # X=v.  Compare each flat bottom/top edge pair.
    for xe in ((xtrap[4], xtrap[5]), (xtrap[6], xtrap[7])):
        if abs(xe[0] - xe[1]) > tol:
            continue
        for ye in ((ytrap[4], ytrap[5]), (ytrap[6], ytrap[7])):
            if abs(ye[0] - ye[1]) > tol or abs(xe[0] - ye[0]) > tol:
                continue
            dx = _rect_area(xtrap[0], xtrap[1], ytrap[2], ytrap[3])
            dy = _rect_area(xtrap[2], xtrap[3], ytrap[0], ytrap[1])
            if dx > 0 and dy > 0:
                out[2] += dx * dy
    return dict(out)


def _frust_face(f: FRUST, top: bool) -> tuple[float, float, float, float, float]:
    if top:
        return f[1], f[4], f[5], f[8], f[9]
    return f[0], f[2], f[3], f[6], f[7]


def _frust_box_contact(f: FRUST, box: AABB, tol: float) -> dict[int, float]:
    out: dict[int, float] = defaultdict(float)
    for top in (False, True):
        z, x0, x1, y0, y1 = _frust_face(f, top)
        for bz in (box[0][2], box[1][2]):
            if abs(z - bz) <= tol:
                out[2] += _rect_area(x0, x1, box[0][0], box[1][0]) * \
                    _rect_area(y0, y1, box[0][1], box[1][1])
    return dict(out)


def _frust_frust_contact(a: FRUST, b: FRUST, tol: float) -> dict[int, float]:
    out: dict[int, float] = defaultdict(float)
    for at in (False, True):
        az, ax0, ax1, ay0, ay1 = _frust_face(a, at)
        for bt in (False, True):
            bz, bx0, bx1, by0, by1 = _frust_face(b, bt)
            if abs(az - bz) <= tol:
                out[2] += _rect_area(ax0, ax1, bx0, bx1) * \
                    _rect_area(ay0, ay1, by0, by1)
    return dict(out)


def _trap_frust_contact(trap: TRAP, frust: FRUST,
                        tol: float) -> dict[int, float]:
    out: dict[int, float] = defaultdict(float)
    for edge in ((trap[4], trap[5]), (trap[6], trap[7])):
        if abs(edge[0] - edge[1]) > tol:
            continue
        z = (edge[0] + edge[1]) / 2
        for top in (False, True):
            fz, fx0, fx1, fy0, fy1 = _frust_face(frust, top)
            if abs(z - fz) <= tol:
                out[2] += _rect_area(trap[0], trap[1], fx0, fx1) * \
                    _rect_area(trap[2], trap[3], fy0, fy1)
    return dict(out)


def _swap_frust_xy(frust: FRUST) -> FRUST:
    z0, z1, xb0, xb1, xt0, xt1, yb0, yb1, yt0, yt1 = frust
    return (z0, z1, yb0, yb1, yt0, yt1, xb0, xb1, xt0, xt1)


def _swap_axes(areas: dict[int, float]) -> dict[int, float]:
    return {({0: 1, 1: 0, 2: 2}[axis]): area for axis, area in areas.items()}


def _prim_contacts(a: PRIM, b: PRIM, tol: float) -> dict[int, float]:
    ka, kb = a[0], b[0]
    if ka == "box" and kb == "box":
        return _box_box_contact(a[1], b[1], tol)
    if {ka, kb} == {"box", "xtrap"}:
        box, trap = (a[1], b[1]) if ka == "box" else (b[1], a[1])
        return _box_trap_contact(box, trap, tol)
    if {ka, kb} == {"box", "ytrap"}:
        box, trap = (a[1], b[1]) if ka == "box" else (b[1], a[1])
        (x0, y0, z0), (x1, y1, z1) = box
        return _swap_axes(_box_trap_contact(
            ((y0, x0, z0), (y1, x1, z1)), trap, tol))
    if ka == "xtrap" and kb == "xtrap":
        return _trap_trap_contact(a[1], b[1], tol)
    if ka == "ytrap" and kb == "ytrap":
        return _swap_axes(_trap_trap_contact(a[1], b[1], tol))
    if {ka, kb} == {"xtrap", "ytrap"}:
        xtrap, ytrap = (a[1], b[1]) if ka == "xtrap" else (b[1], a[1])
        return _cross_trap_contact(xtrap, ytrap, tol)
    if {ka, kb} == {"box", "frustum"}:
        box, frust = (a[1], b[1]) if ka == "box" else (b[1], a[1])
        return _frust_box_contact(frust, box, tol)
    if ka == "frustum" and kb == "frustum":
        return _frust_frust_contact(a[1], b[1], tol)
    if {ka, kb} == {"xtrap", "frustum"}:
        trap, frust = (a[1], b[1]) if ka == "xtrap" else (b[1], a[1])
        return _trap_frust_contact(trap, frust, tol)
    if {ka, kb} == {"ytrap", "frustum"}:
        trap, frust = (a[1], b[1]) if ka == "ytrap" else (b[1], a[1])
        return _swap_axes(_trap_frust_contact(trap, _swap_frust_xy(frust), tol))
    # The tapered dou sides and a sloped ang cannot form a horizontal bearing
    # plane.  Any line/point meeting is intentionally reported as zero area.
    return {}


def pair_contact_axes(part_a: PartInstance, part_b: PartInstance,
                      tol: float = CONTACT_TOL,
                      prims: dict[str, list[PRIM]] | None = None) -> dict[int, float]:
    cache = prims or {
        part_a.instance_id: part_prims(part_a),
        part_b.instance_id: part_prims(part_b),
    }
    cells_a = cache[part_a.instance_id]
    cells_b = cache[part_b.instance_id]
    bounds_a, bounds_b = _combined(cells_a), _combined(cells_b)
    if any(max(bounds_a[0][axis], bounds_b[0][axis]) -
           min(bounds_a[1][axis], bounds_b[1][axis]) > tol
           for axis in range(3)):
        return {}
    areas: dict[int, float] = defaultdict(float)
    for a in cells_a:
        for b in cells_b:
            for axis, area in _prim_contacts(a, b, tol).items():
                areas[axis] += area
    return {axis: area for axis, area in areas.items() if area > 1e-6}


def _edge_root(v0: float, v1: float, u0: float, u1: float,
               level: float, tol: float) -> float | None:
    if abs(v1 - v0) <= tol:
        return None
    root = _root(v0, v1, u0, u1, level)
    if root is None or root < u0 - tol or root > u1 + tol:
        return None
    return root


def _box_trap_line_length(box: AABB, trap: TRAP,
                          tol: float = CONTACT_TOL) -> float:
    """Longest horizontal line where a sloped trap edge meets a box face."""

    (bx0, by0, bz0), (bx1, by1, bz1) = box
    overlap_v = _rect_area(trap[2], trap[3], by0, by1)
    if overlap_v <= 0:
        return 0.0
    ua, ub = max(trap[0], bx0), min(trap[1], bx1)
    if ua > ub + tol:
        return 0.0
    for edge in ((trap[4], trap[5]), (trap[6], trap[7])):
        for level in (bz0, bz1):
            root = _edge_root(edge[0], edge[1], trap[0], trap[1], level, tol)
            if root is not None and ua - tol <= root <= ub + tol:
                return overlap_v
    return 0.0


def pair_line_contact(part_a: PartInstance, part_b: PartInstance,
                      tol: float = CONTACT_TOL,
                      prims: dict[str, list[PRIM]] | None = None) -> float:
    """Conservative exact length for documented line-bearing joints.

    The Song gong's juansha may meet the flat of a small dou along an edge,
    not a face.  This routine recognizes that explicit sloped-edge/plane
    condition.  It returns the longest proven line rather than adding shared
    trap boundaries twice.
    """

    cache = prims or {
        part_a.instance_id: part_prims(part_a),
        part_b.instance_id: part_prims(part_b),
    }
    longest = 0.0
    for a in cache[part_a.instance_id]:
        for b in cache[part_b.instance_id]:
            ka, kb = a[0], b[0]
            if {ka, kb} == {"box", "xtrap"}:
                box, trap = (a[1], b[1]) if ka == "box" else (b[1], a[1])
                longest = max(longest, _box_trap_line_length(box, trap, tol))
            elif {ka, kb} == {"box", "ytrap"}:
                box, trap = (a[1], b[1]) if ka == "box" else (b[1], a[1])
                (x0, y0, z0), (x1, y1, z1) = box
                swapped = ((y0, x0, z0), (y1, x1, z1))
                longest = max(longest, _box_trap_line_length(swapped, trap, tol))
    return longest


def pair_boundary_meeting(part_a: PartInstance, part_b: PartInstance,
                          tol: float = 1e-6,
                          prims: dict[str, list[PRIM]] | None = None) -> bool:
    """Return whether two finished solids meet at least at a point.

    Face area and the documented box/trapezoid line case are measured by the
    routines above.  This predicate closes the remaining semantic hole: a
    line/point meeting must not disappear merely because its area is zero.
    Static SAT over every convex analytic cell accepts boundary equality but
    rejects a real gap.  It deliberately reports only *lower-dimensional
    meeting*; it does not invent a structural area from that meeting.
    """

    cache = prims or {
        part_a.instance_id: part_prims(part_a),
        part_b.instance_id: part_prims(part_b),
    }
    part_bounds_a = _combined(cache[part_a.instance_id])
    part_bounds_b = _combined(cache[part_b.instance_id])
    if any(max(part_bounds_a[0][axis], part_bounds_b[0][axis]) -
           min(part_bounds_a[1][axis], part_bounds_b[1][axis]) > tol
           for axis in range(3)):
        return False
    for a in cache[part_a.instance_id]:
        bounds_a = _combined([a])
        for b in cache[part_b.instance_id]:
            bounds_b = _combined([b])
            if any(max(bounds_a[0][axis], bounds_b[0][axis]) -
                   min(bounds_a[1][axis], bounds_b[1][axis]) > tol
                   for axis in range(3)):
                continue
            # Negative SAT tolerance expands each projection by ``tol``.
            # With zero motion this is an exact boundary/proximity query over
            # the complete convex feature-axis set.
            if _moving_sat_interval(a, b, (0.0, 0.0, 0.0), -tol) is not None:
                return True
    return False


def contact_relations(bracket_set, *, tol: float = 1e-6,
                      contact_tol: float = CONTACT_TOL,
                      prims: dict[str, list[PRIM]] | None = None
                      ) -> tuple[list[dict], list[dict]]:
    """Classify every touching pair once, from face through point.

    Contact classification used to rescan every primitive pair separately
    for the face report and the lower-dimensional report.  That preserved
    correctness but made large presets needlessly expensive.  This shared
    broad/narrow phase is deterministic and retains the same exact tests.
    """

    parts = bracket_set.parts if hasattr(bracket_set, "parts") else bracket_set
    cache = prims or {part.instance_id: part_prims(part) for part in parts}
    bounds = {part.instance_id: _combined(cache[part.instance_id]) for part in parts}
    broad_tol = max(tol, contact_tol)
    faces: list[dict] = []
    lower: list[dict] = []
    for index, part_a in enumerate(parts):
        for part_b in parts[index + 1:]:
            aabb_a, aabb_b = bounds[part_a.instance_id], bounds[part_b.instance_id]
            if any(max(aabb_a[0][axis], aabb_b[0][axis]) -
                   min(aabb_a[1][axis], aabb_b[1][axis]) > broad_tol
                   for axis in range(3)):
                continue
            axes = pair_contact_axes(part_a, part_b, tol=contact_tol,
                                     prims=cache)
            area = sum(axes.values())
            if area > 0.5:
                faces.append({
                    "a": part_a.instance_id,
                    "b": part_b.instance_id,
                    "area": round(area, 3),
                    "axes": {str(k): round(v, 3) for k, v in axes.items()},
                })
                continue
            line = pair_line_contact(part_a, part_b, prims=cache)
            if line > 1e-6:
                lower.append({
                    "a": part_a.instance_id,
                    "b": part_b.instance_id,
                    "contact_dimension": 1,
                    "measure": round(line, 3),
                    "unit": "fen",
                })
            elif pair_boundary_meeting(part_a, part_b, tol=tol, prims=cache):
                lower.append({
                    "a": part_a.instance_id,
                    "b": part_b.instance_id,
                    "contact_dimension": 0,
                    "measure": 0.0,
                    "unit": "point/lower-dimensional",
                })
    return faces, lower


def lower_dimensional_contact_pairs(bracket_set,
                                    tol: float = 1e-6) -> list[dict]:
    """Enumerate line/point meetings that have no positive-area face."""

    return contact_relations(bracket_set, tol=tol)[1]


def contact_pairs(bracket_set, tol: float = CONTACT_TOL) -> list[dict]:
    # ``tol`` historically controlled planar contact tolerance here.  Keep
    # that public behavior while sharing the single-pass classifier.
    parts = bracket_set.parts if hasattr(bracket_set, "parts") else bracket_set
    prims = {p.instance_id: part_prims(p) for p in parts}
    faces, _lower = contact_relations(
        parts, tol=min(tol, 1e-6), contact_tol=tol, prims=prims)
    return faces


def contacts(bracket_set, tol: float = CONTACT_TOL) -> dict[str, list[tuple[str, float]]]:
    """Compatibility map backed by exact planar contacts."""

    parts = bracket_set.parts if hasattr(bracket_set, "parts") else bracket_set
    rep: dict[str, list[tuple[str, float]]] = {p.instance_id: [] for p in parts}
    for row in contact_pairs(bracket_set, tol):
        rep[row["a"]].append((row["b"], row["area"]))
        rep[row["b"]].append((row["a"], row["area"]))
    return rep


# ---------------------------------------------------------------------------
# Continuous/reversible path verification
# ---------------------------------------------------------------------------

def _shift(prims: list[PRIM], off) -> list[PRIM]:
    ox, oy, oz = off
    out: list[PRIM] = []
    for kind, prim in prims:
        if kind == "box":
            lo, hi = prim
            out.append((kind, (
                (lo[0] + ox, lo[1] + oy, lo[2] + oz),
                (hi[0] + ox, hi[1] + oy, hi[2] + oz),
            )))
        elif kind == "xtrap":
            x0, x1, y0, y1, zb0, zb1, zt0, zt1 = prim
            out.append((kind, (
                x0 + ox, x1 + ox, y0 + oy, y1 + oy,
                zb0 + oz, zb1 + oz, zt0 + oz, zt1 + oz,
            )))
        elif kind == "ytrap":
            y0, y1, x0, x1, zb0, zb1, zt0, zt1 = prim
            out.append((kind, (
                y0 + oy, y1 + oy, x0 + ox, x1 + ox,
                zb0 + oz, zb1 + oz, zt0 + oz, zt1 + oz,
            )))
        else:
            z0, z1, xb0, xb1, xt0, xt1, yb0, yb1, yt0, yt1 = prim
            out.append((kind, (
                z0 + oz, z1 + oz,
                xb0 + ox, xb1 + ox, xt0 + ox, xt1 + ox,
                yb0 + oy, yb1 + oy, yt0 + oy, yt1 + oy,
            )))
    return out


def _aabb_hit(a: AABB, b: AABB, tol: float = 0.0) -> bool:
    return all(min(a[1][i], b[1][i]) - max(a[0][i], b[0][i]) > tol
               for i in range(3))


def _swept_bounds(box: AABB, p0, p1) -> AABB:
    return (
        tuple(box[0][i] + min(p0[i], p1[i]) for i in range(3)),
        tuple(box[1][i] + max(p0[i], p1[i]) for i in range(3)),
    )


def _xy_hit(a: AABB, b: AABB, tol: float = 0.0) -> bool:
    return all(min(a[1][i], b[1][i]) - max(a[0][i], b[0][i]) > tol
               for i in (0, 1))


def _vertical_withdrawal_proof(moving: list[PRIM], obstacles: list[PRIM],
                               p0, p1, tol: float) -> bool:
    """Prove a monotone upward segment clear for its whole continuum.

    At disassembly time all later/upper members have already parked.  If
    each horizontally overlapping primitive of the moving member starts on
    or above the obstacle's top face, increasing Z can never create an
    intersection.  Primitive-level bounds preserve openings and notches;
    unlike a whole-part AABB this does not erase a valid half-lap path.
    """

    if abs(p1[0] - p0[0]) > 1e-9 or abs(p1[1] - p0[1]) > 1e-9 \
            or p1[2] <= p0[2] + 1e-9:
        return False
    shifted = _shift(moving, p0)
    for mp in shifted:
        mb = _combined([mp])
        for op in obstacles:
            ob = _combined([op])
            if _xy_hit(mb, ob) and mb[0][2] < ob[1][2] - tol:
                return False
    return True


_HEX_FACES = (
    (0, 1, 2, 3), (4, 7, 6, 5),
    (0, 4, 5, 1), (1, 5, 6, 2),
    (2, 6, 7, 3), (3, 7, 4, 0),
)
_HEX_EDGES = (
    (0, 1), (1, 2), (2, 3), (3, 0),
    (4, 5), (5, 6), (6, 7), (7, 4),
    (0, 4), (1, 5), (2, 6), (3, 7),
)


@lru_cache(maxsize=131072)
def _prim_vertices(prim: PRIM) -> tuple[tuple[float, float, float], ...]:
    """Eight ordered vertices of one convex analytic primitive."""

    kind, p = prim
    if kind == "box":
        (x0, y0, z0), (x1, y1, z1) = p
        bottom = ((x0, y0, z0), (x1, y0, z0),
                  (x1, y1, z0), (x0, y1, z0))
        top = ((x0, y0, z1), (x1, y0, z1),
               (x1, y1, z1), (x0, y1, z1))
    elif kind == "xtrap":
        x0, x1, y0, y1, b0, b1, t0, t1 = p
        bottom = ((x0, y0, b0), (x1, y0, b1),
                  (x1, y1, b1), (x0, y1, b0))
        top = ((x0, y0, t0), (x1, y0, t1),
               (x1, y1, t1), (x0, y1, t0))
    elif kind == "ytrap":
        y0, y1, x0, x1, b0, b1, t0, t1 = p
        bottom = ((x0, y0, b0), (x0, y1, b1),
                  (x1, y1, b1), (x1, y0, b0))
        top = ((x0, y0, t0), (x0, y1, t1),
               (x1, y1, t1), (x1, y0, t0))
    elif kind == "frustum":
        z0, z1, xb0, xb1, xt0, xt1, yb0, yb1, yt0, yt1 = p
        bottom = ((xb0, yb0, z0), (xb1, yb0, z0),
                  (xb1, yb1, z0), (xb0, yb1, z0))
        top = ((xt0, yt0, z1), (xt1, yt0, z1),
               (xt1, yt1, z1), (xt0, yt1, z1))
    else:
        raise ValueError(f"unknown primitive kind: {kind}")
    return (*bottom, *top)


def _vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(v):
    length = math.sqrt(_dot(v, v))
    if length <= 1e-10:
        return None
    out = tuple(value / length for value in v)
    # Canonical sign makes parallel-axis de-duplication deterministic.
    for value in out:
        if abs(value) > 1e-9:
            return tuple(-q for q in out) if value < 0 else out
    return out


@lru_cache(maxsize=131072)
def _sat_axes(vertices):
    axes = []
    seen_normals = set()
    for face in _HEX_FACES:
        a, b, c = (vertices[face[i]] for i in range(3))
        axis = _unit(_cross(_vsub(b, a), _vsub(c, a)))
        if axis is not None:
            key = tuple(round(value, 10) for value in axis)
            if key in seen_normals:
                continue
            seen_normals.add(key)
            axes.append(axis)
    # A box has twelve edges but only three directions.  SAT needs direction
    # classes, not every parallel instance; retaining duplicates made each
    # primitive pair generate 144 redundant edge cross-products.  Trapezoids
    # similarly collapse to a small deterministic set.
    edges = []
    seen_edges = set()
    for a, b in _HEX_EDGES:
        edge = _unit(_vsub(vertices[b], vertices[a]))
        if edge is None:
            continue
        key = tuple(round(value, 10) for value in edge)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        edges.append(edge)
    return axes, edges


def _moving_sat_interval(a: PRIM, b: PRIM, delta,
                         tol: float = 1e-7) -> tuple[float, float] | None:
    """Exact time interval where two convex primitives have positive volume.

    This is continuous dynamic SAT: orientation is fixed, so every separating
    axis is constant and the moving projection is linear in time.  It proves
    the complete segment, including diagonal ang withdrawal, without relying
    on sample spacing or a conservative swept AABB verdict.
    """

    av, bv = _prim_vertices(a), _prim_vertices(b)
    an, ae = _sat_axes(av)
    bn, be = _sat_axes(bv)
    raw_axes = [*an, *bn]
    raw_axes.extend(_cross(ea, eb) for ea in ae for eb in be)
    axes = []
    seen = set()
    for raw in raw_axes:
        axis = _unit(raw)
        if axis is None:
            continue
        key = tuple(round(value, 8) for value in axis)
        if key not in seen:
            seen.add(key); axes.append(axis)

    lo_t, hi_t = 0.0, 1.0
    for axis in axes:
        ap = [_dot(v, axis) for v in av]
        bp = [_dot(v, axis) for v in bv]
        amin, amax = min(ap), max(ap)
        bmin, bmax = min(bp), max(bp)
        speed = _dot(delta, axis)
        lower = bmin + tol - amax
        upper = bmax - tol - amin
        if abs(speed) <= 1e-12:
            if not (lower < 0.0 < upper):
                return None
            continue
        ta, tb = lower / speed, upper / speed
        if ta > tb:
            ta, tb = tb, ta
        lo_t, hi_t = max(lo_t, ta), min(hi_t, tb)
        if hi_t <= lo_t + 1e-10:
            return None
    lo_t, hi_t = max(0.0, lo_t), min(1.0, hi_t)
    return (lo_t, hi_t) if hi_t > lo_t + 1e-10 else None


def segment_collision(moving: list[PRIM], obstacles: list[PRIM], p0, p1,
                      volume_tol: float = TOL,
                      separation_tol: float = 1e-7) -> tuple[float, float] | None:
    """Return the earliest continuously proved material collision interval.

    Dynamic SAT works in linear projection units, while the release contract
    defines a solid collision in cubic fen.  Fitted analytic cells can retain
    micrometre-scale coincident seams after Boolean subdivision; treating the
    resulting zero-volume SAT interval as a timber collision deadlocks a
    physically valid withdrawal.  A swept AABB is a conservative volume upper
    bound for the *whole* interval.  We discard a candidate only when that
    bound proves it cannot reach ``volume_tol``; every larger possibility still
    goes through continuous dynamic SAT.
    """

    shifted = _shift(moving, p0)
    delta = tuple(p1[i] - p0[i] for i in range(3))
    earliest = None
    for mp in shifted:
        swept = _swept_bounds(_combined([mp]), (0.0, 0.0, 0.0), delta)
        for op in obstacles:
            obstacle_bounds = _combined([op])
            if not _aabb_hit(swept, obstacle_bounds):
                continue
            # Cheap proof over the complete segment.  This is an upper bound,
            # so it cannot hide a collision at or above the release tolerance.
            if _overlap_aabb(swept, obstacle_bounds) <= volume_tol:
                continue
            interval = _moving_sat_interval(mp, op, delta, separation_tol)
            if interval is not None:
                lo_t, hi_t = interval
                interval_swept = _swept_bounds(
                    _combined([mp]),
                    tuple(value * lo_t for value in delta),
                    tuple(value * hi_t for value in delta),
                )
                if _overlap_aabb(interval_swept, obstacle_bounds) <= volume_tol:
                    interval = None
            if interval is not None and (earliest is None or interval[0] < earliest[0]):
                earliest = interval
    return earliest


def _segment_point(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _relative_path(part: PartInstance, gap: float) -> tuple[tuple[float, float, float], ...]:
    if len(part.assembly_path) > 1:
        return part.assembly_path
    # Same lift-then-slide semantics as explode.disassembly_path: a
    # half-lapped member first rises by its clearance, then slides along its
    # explode_dir.  Verifying any other motion (e.g. a diagonal shortcut)
    # would report collisions the documented path never produces.
    from .explode import disassembly_path
    return disassembly_path(part, part.step, gap)


def verify_paths_detailed(bracket_set, tol: float = TOL,
                          gap: float = 25.0) -> list[dict]:
    """Verify every full disassembly segment in reverse installation order.

    A swept primitive bound proves broad-phase clearance continuously.  Any
    remaining interval is solved with continuous dynamic SAT over the convex
    primitive pair; keyframe sampling is never used as a release proof.
    """

    from .explode import ordered

    parts = ordered(bracket_set.parts)
    home = {p.instance_id: part_prims(p) for p in parts}
    paths = {p.instance_id: _relative_path(p, gap) for p in parts}
    issues: list[dict] = []
    for k in range(len(parts) - 1, -1, -1):
        moving = parts[k]
        waypoints = paths[moving.instance_id]
        obstacles: list[tuple[PartInstance, list[PRIM]]] = []
        for j, other in enumerate(parts):
            if j == k:
                continue
            offset = (0.0, 0.0, 0.0) if j < k else paths[other.instance_id][-1]
            obstacles.append((other, _shift(home[other.instance_id], offset)))
        for seg_i, (p0, p1) in enumerate(zip(waypoints, waypoints[1:])):
            if p0 == p1:
                continue
            for other, obstacle_prims in obstacles:
                if _vertical_withdrawal_proof(
                        home[moving.instance_id], obstacle_prims, p0, p1, tol):
                    continue
                interval = segment_collision(
                    home[moving.instance_id], obstacle_prims, p0, p1,
                    volume_tol=tol,
                )
                if interval is None:
                    continue
                t = (interval[0] + interval[1]) / 2
                off = _segment_point(p0, p1, t)
                volume, _exact = _pair_overlap(
                    _shift(home[moving.instance_id], off), obstacle_prims)
                issues.append({
                    "status": "collision",
                    "moving": moving.instance_id,
                    "other": other.instance_id,
                    "segment": seg_i,
                    "progress": round(t, 5),
                    "volume": round(volume, 3),
                    "proof": "continuous-dynamic-SAT",
                })
    return issues


def verify_paths(bracket_set, tol: float = TOL, spacing: float = 5.0,
                 gap: float = 25.0) -> list[tuple[str, str, float, float]]:
    """Compatibility tuple report; includes unresolved intervals as volume 0."""

    del spacing  # continuous proof no longer depends on a sampling spacing
    rows = []
    for issue in verify_paths_detailed(bracket_set, tol=tol, gap=gap):
        distance = float(issue.get("segment", 0)) + float(issue.get("progress") or 0)
        rows.append((issue["moving"], issue["other"], round(distance, 3),
                     float(issue.get("volume") or 0.0)))
    return rows


# ---------------------------------------------------------------------------
# Explicit support graph and full strict audit
# ---------------------------------------------------------------------------

def support_edges(bracket_set, tol: float = 0.2) -> list[dict]:
    del tol
    parts = {p.instance_id: p for p in bracket_set.parts}
    cache = {pid: part_prims(p) for pid, p in parts.items()}
    edges: list[dict] = []
    joints = getattr(bracket_set, "joints", [])
    if joints:
        for joint in joints:
            if not joint.load_bearing or joint.part_id not in parts or joint.mate_id not in parts:
                continue
            axes = pair_contact_axes(parts[joint.part_id], parts[joint.mate_id],
                                     prims=cache)
            if joint.contact_dimension == 2:
                measure = axes.get(joint.axis, 0.0) if joint.axis is not None else sum(axes.values())
            elif joint.contact_dimension == 1:
                measure = pair_line_contact(parts[joint.part_id], parts[joint.mate_id],
                                            prims=cache)
            else:
                measure = 0.0
            edges.append({
                "part": joint.part_id,
                "supporter": joint.mate_id,
                "area": round(measure, 3),
                "measure": round(measure, 3),
                "contact_dimension": joint.contact_dimension,
                "joint": joint.joint_id,
                "kind": joint.kind,
                "source_ids": list(joint.source_ids),
            })
        return edges

    # Legacy fallback for external callers with no contracts.
    for row in contact_pairs(bracket_set):
        a, b = parts[row["a"]], parts[row["b"]]
        za = _combined(cache[a.instance_id])
        zb = _combined(cache[b.instance_id])
        area = float(row["axes"].get("2", 0.0))
        if area <= 0.5:
            continue
        if za[1][2] <= zb[1][2]:
            part, supporter = b, a
        else:
            part, supporter = a, b
        edges.append({"part": part.instance_id, "supporter": supporter.instance_id,
                      "area": round(area, 3), "joint": None, "kind": "inferred"})
    return edges


def audit(bracket_set, tol: float = TOL, *, check_paths: bool = True) -> AuditReport:
    """Run the strict final-fit, contact, evidence, inventory and path audit.

    ``check_paths=False`` is an explicit static-fit diagnostic mode.  Full
    reports retain the default, so a published pass always includes swept
    assembly and disassembly clearance.
    """

    report = AuditReport()
    parts = bracket_set.parts
    by_id = {p.instance_id: p for p in parts}
    prims = {p.instance_id: part_prims(p) for p in parts}
    from .joint_features import (
        feature_validation_issues,
        inspect_joint_features,
    )
    feature_checks: dict[str, dict] = {}
    for joint in getattr(bracket_set, "joints", []):
        check = inspect_joint_features(joint, by_id)
        if check is None:
            continue
        feature_checks[joint.joint_id] = check
        report.issues.extend(feature_validation_issues(joint, check))

    # A named component must remain one manufacturable timber/block after
    # every procedural mouth, mortise and passage is applied.  Clean
    # assembly-level overlap alone cannot reveal a member that a full-depth
    # cut silently divided into anonymous islands.
    for part in parts:
        islands = solid_component_count(part)
        if islands == 0:
            report.issues.append(ValidationIssue(
                "empty-component-solid", "error",
                f"{part.instance_id} generated no solid material",
                (part.instance_id,), metric=0.0,
            ))
        elif islands > 1:
            report.issues.append(ValidationIssue(
                "disconnected-component-solid", "error",
                f"{part.instance_id} generated {islands} area-disconnected solid islands",
                (part.instance_id,), metric=float(islands),
            ))

    # Final solid fit, preserving proof status for conservative cases.
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            volume, exact = _pair_overlap(prims[a.instance_id], prims[b.instance_id])
            if volume > tol:
                code = "solid-overlap" if exact else "unresolved-solid-overlap"
                report.issues.append(ValidationIssue(
                    code, "error",
                    f"{a.instance_id} and {b.instance_id} overlap "
                    f"{'by' if exact else 'within a conservative bound of'} {volume:.3f} fen³",
                    (a.instance_id, b.instance_id), metric=round(volume, 3),
                ))

    report.contacts, lower_contacts = contact_relations(parts, prims=prims)
    actual_pairs = {frozenset((row["a"], row["b"])): row for row in report.contacts}
    declared_pairs: set[frozenset[str]] = set()
    passing_support: set[str] = set()

    def channel_interface(pin, member) -> float:
        """Exact side-wall area for a rectangular pin in its named channel.

        The solid kernel correctly reports no *solid-to-solid* face between a
        pin and a subtracted void.  Its restraint interface is instead the
        four coincident walls of that void, which is measured from the same
        channel parameters that generated the subtraction.
        """

        channels = getattr(member.component, "vertical_channels", ())
        if not channels:
            return 0.0
        dx = pin.transform.offset[0] - member.transform.offset[0]
        dy = pin.transform.offset[1] - member.transform.offset[1]
        theta = math.radians(member.transform.rz)
        lx = math.cos(theta) * dx + math.sin(theta) * dy
        ly = -math.sin(theta) * dx + math.cos(theta) * dy
        pb, mb = pin.mesh().bounds(), member.mesh().bounds()
        engagement = max(0.0, min(pb[1][2], mb[1][2]) -
                         max(pb[0][2], mb[0][2]))
        best = 0.0
        for cx, cy, sx, sy in channels:
            if abs(lx - cx) <= 0.02 and abs(ly - cy) <= 0.02:
                best = max(best, 2.0 * (sx + sy) * engagement)
        return best

    for joint in getattr(bracket_set, "joints", []):
        if joint.part_id not in by_id or joint.mate_id not in by_id:
            report.issues.append(ValidationIssue(
                "joint-missing-part", "error",
                f"{joint.joint_id} references a missing part",
                (joint.part_id, joint.mate_id), joint.joint_id,
                source_ids=joint.source_ids,
            ))
            continue
        declared_pairs.add(frozenset((joint.part_id, joint.mate_id)))
        part = by_id[joint.part_id]
        mate = by_id[joint.mate_id]
        feature_check = feature_checks.get(joint.joint_id)
        feature_ok = feature_check is None or bool(feature_check.get("ok"))
        axes = pair_contact_axes(part, mate, prims=prims)
        method = "solid-face"
        declared_dimension = joint.contact_dimension
        relation = "fitted-clearance" if (
            "clearance" in joint.kind or joint.kind == "dou-relief"
        ) else "contact"
        if joint.contact_dimension == 2:
            measure = axes.get(joint.axis, 0.0) if joint.axis is not None else sum(axes.values())
            unit = "fen²"
            actual_dimension = 2 if measure > 1e-6 else -1
            if joint.kind == "pin" and measure + 1e-9 < joint.min_area:
                pa, pb = part, mate
                pin_types = {"anqi_pin", "angshuan"}
                if pa.component.type_name in pin_types:
                    measure = max(measure, channel_interface(pa, pb))
                elif pb.component.type_name in pin_types:
                    measure = max(measure, channel_interface(pb, pa))
                if measure > 0:
                    method = "generated-channel-walls"
                    actual_dimension = 2
        elif joint.contact_dimension == 1:
            measure = pair_line_contact(part, mate, prims=prims)
            unit = "fen"
            actual_dimension = 1 if measure > 1e-6 else -1
        else:
            # Zero in the source contract means a non-load relationship, not
            # an assertion that the final geometry is necessarily a point.
            # Report the *measured* relationship instead of collapsing real
            # faces, lines and separations into one misleading UI label.
            area = sum(axes.values())
            line = pair_line_contact(part, mate, prims=prims)
            if area > 0.5:
                actual_dimension, measure, unit = 2, area, "fen²"
            elif line > 1e-6:
                actual_dimension, measure, unit = 1, line, "fen"
                method = "solid-line"
            elif pair_boundary_meeting(part, mate, prims=prims):
                actual_dimension, measure, unit = 0, 0.0, "point/lower-dimensional"
                method = "static-SAT-boundary"
            else:
                actual_dimension, measure, unit = -1, 0.0, "clear gap"
                method = "static-SAT-separated"
        if relation == "fitted-clearance":
            ok = joint.evidence != "unresolved"
        elif declared_dimension == 0:
            ok = actual_dimension >= 0 and joint.evidence != "unresolved"
        else:
            ok = measure + 1e-9 >= joint.min_area and joint.evidence != "unresolved"
        contact_ok = ok
        ok = contact_ok and feature_ok
        report.joints.append({
            "id": joint.joint_id,
            "part": joint.part_id,
            "mate": joint.mate_id,
            "kind": joint.kind,
            "axis": joint.axis,
            "measure": round(measure, 3),
            "unit": unit,
            "contact_dimension": actual_dimension,
            "required_contact_dimension": declared_dimension,
            "relation": relation,
            "minimum": joint.min_area,
            "load_bearing": joint.load_bearing,
            "install_order": joint.install_order,
            "ok": ok,
            "contact_ok": contact_ok,
            "feature_ok": feature_ok,
            "feature_alignment": feature_check,
            "measure_method": method,
            "evidence": joint.evidence,
            "source_ids": list(joint.source_ids),
            "note": joint.note,
        })
        if joint.evidence == "unresolved":
            report.issues.append(ValidationIssue(
                "unresolved-joint-evidence", "error",
                f"{joint.joint_id} has unresolved historical evidence",
                (joint.part_id, joint.mate_id), joint.joint_id,
                source_ids=joint.source_ids,
            ))
        elif relation == "contact" and declared_dimension == 0 and actual_dimension < 0:
            report.issues.append(ValidationIssue(
                "missing-registration-contact", "error",
                f"{joint.joint_id} declares contact registration but the "
                "finished solids have a clear gap",
                (joint.part_id, joint.mate_id), joint.joint_id,
                source_ids=joint.source_ids,
            ))
        elif relation == "contact" and measure + 1e-9 < joint.min_area:
            report.issues.append(ValidationIssue(
                "insufficient-contact-area", "error",
                f"{joint.joint_id} has {measure:.3f} {unit} contact; "
                f"requires {joint.min_area:.3f} {unit}",
                (joint.part_id, joint.mate_id), joint.joint_id,
                metric=round(measure, 3), source_ids=joint.source_ids,
            ))
        elif ok and joint.load_bearing and joint.contact_dimension > 0:
            passing_support.add(joint.part_id)

    # Every geometric meeting—including zero-area line/point meetings—must be
    # explained by the assembly grammar.
    report.contacts.extend(lower_contacts)
    for row in lower_contacts:
        pair = frozenset((row["a"], row["b"]))
        if pair not in declared_pairs:
            report.issues.append(ValidationIssue(
                "undeclared-lower-dimensional-contact", "error",
                f"{row['a']} and {row['b']} meet as a {row['unit']} but no "
                "joint declares that relationship",
                (row["a"], row["b"]), metric=row["measure"],
            ))

    for pair, row in actual_pairs.items():
        if pair not in declared_pairs:
            a, b = tuple(pair)
            report.issues.append(ValidationIssue(
                "undeclared-contact", "error",
                f"{a} and {b} touch over {row['area']:.3f} fen² but no joint declares it",
                (a, b), metric=row["area"],
            ))

    # Every structural part needs a passing support contract.  Pins are
    # restraints, while the ludou is the explicit 阑额/building interface.
    for part in parts:
        if part.component.type_name == "ludou" or part.motion_kind == "pin-slide":
            continue
        if part.instance_id not in passing_support:
            report.issues.append(ValidationIssue(
                "unsupported-part", "error",
                f"{part.instance_id} has no passing load-bearing joint contract",
                (part.instance_id,),
            ))

    # Source-backed quantities.
    inventory = getattr(bracket_set, "inventory_contract", None)
    if inventory is not None:
        got: dict[str, float] = defaultdict(float)
        for part in parts:
            if part.component.inventory_units > 0:
                got[part.component.inventory_key] += part.component.inventory_units
        mismatches = []
        for key, expected in inventory.counts.items():
            actual = got.get(key, 0)
            if actual != expected:
                mismatches.append({"type": key, "expected": expected, "actual": actual})
                report.issues.append(ValidationIssue(
                    "inventory-mismatch", "error",
                    f"{key}: generated {actual}, source requires {expected}",
                    metric=float(actual), source_ids=inventory.source_ids,
                ))
        if inventory.closed:
            for key, actual in got.items():
                if key not in inventory.counts and abs(actual) > 1e-9:
                    mismatches.append({"type": key, "expected": 0, "actual": actual})
                    report.issues.append(ValidationIssue(
                        "unexpected-inventory-member", "error",
                        f"{key}: generated {actual:g}, but the closed source inventory does not list it",
                        metric=float(actual), source_ids=inventory.source_ids,
                    ))
        report.inventory = {
            "ok": not mismatches,
            "scope": inventory.scope,
            "source_ids": list(inventory.source_ids),
            "expected": inventory.counts,
            "actual": dict(sorted(got.items())),
            "mismatches": mismatches,
        }

    # Full reversible swept paths.  Static-fit diagnostics may defer this
    # expensive stage, but that mode is never used for a release verdict.
    if check_paths:
        report.paths = verify_paths_detailed(bracket_set, tol=tol)
        for path in report.paths:
            report.issues.append(ValidationIssue(
                "path-collision" if path["status"] == "collision" else "unresolved-path-clearance",
                "error",
                f"{path['moving']} path segment {path['segment']} vs {path['other']}: "
                f"{path['status']} ({path['proof']})",
                (path["moving"], path["other"]), metric=path.get("volume"),
            ))

    unresolved = list(getattr(bracket_set, "unresolved", []))
    for item in unresolved:
        report.issues.append(ValidationIssue(
            "historical-rule-unresolved", "error", str(item),
        ))

    from .explode import disassembly_path, ordered

    ordered_parts = ordered(parts)
    path_segments = sum(
        max(0, len(disassembly_path(part, index)) - 1)
        for index, part in enumerate(ordered_parts)
    )
    report.proof = {
        "solid_kernel": (
            "exact box/box, box/prism, prism/prism, box/frustum and "
            "frustum/frustum analytic integration"
        ),
        "conservative_case": "prism/frustum positive bounds fail strict mode",
        "contacts": (
            "finished face area plus exact line/static-SAT boundary; lower "
            "dimensions require explicit sourced non-load contracts"
        ),
        "paths": "continuous swept bounds plus dynamic SAT; no keyframe sampling",
        "unsafe_policy": (
            "explicit unsafe inspection may expose diagnostics but never "
            "turns a failed proposal into a release-valid set"
        ),
        "volume_tolerance_fen3": tol,
        "contact_tolerance_fen": CONTACT_TOL,
        "parts_checked": len(parts),
        "solid_pairs_checked": len(parts) * (len(parts) - 1) // 2,
        "joint_contracts_checked": len(getattr(bracket_set, "joints", [])),
        "feature_contracts_checked": len(feature_checks),
        "load_joints_checked": sum(
            1 for joint in getattr(bracket_set, "joints", [])
            if joint.load_bearing
        ),
        "motion_paths_checked": len(ordered_parts),
        "motion_segments_checked": path_segments,
        "motion_path_issues": len(report.paths),
    }
    return report
