"""Song 枓 (dou) bearing blocks generated from the juan 4 rules.

Every dou retains its directional mouth.  In particular 散枓 is a 16×14
block with a transverse (横开) corridor; rotating a 齐心枓 is not the same
solid.  The ear/ping/qi zones, tapered-concave qi and 隔口包耳 bridges are
separate generating primitives so the fit kernel can inspect their faces.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..component import Component
from ..mesh import Mesh
from ..units import CAI_W

NOTCH_W = CAI_W


@dataclass
class Dou(Component):
    """Parametric dou; local X is length, local Y is breadth."""

    face_l: float = 16.0
    face_w: float = 16.0
    cross_notch: bool = False
    slot_axis: str = "x"          # single mouth: x=顺身, y=横开
    er_h: float = 4.0
    ping_h: float = 2.0
    qi_h: float = 4.0
    notch_w: float = NOTCH_W
    sha: float = 2.0
    baoer_h: float = 0.0
    baoer_t: float = 0.0
    qi_concavity: float = 0.5
    qi_segments: int = 3
    earless: bool = False
    riding_ang: bool = False
    riding_pad_top: float | None = None
    riding_bed: tuple[float, float] | None = None
    vertical_channels: list[tuple[float, float, float, float]] = field(default_factory=list)
    # Plate-attested sloping passages cut upward from a dou's underside.
    # Rows are (local-x centre, local-y centre, x width, y width,
    # local-z at the row centre, dz/dy).  The slope is across local Y
    # because a qixindou rotated onto a transverse gong receives the radial
    # Ang/Shuai through that direction.  Unlike ``vertical_channels`` the
    # upper bridge remains, so the bearing block is still one timber.
    bottom_reliefs: list[
        tuple[float, float, float, float, float, float]
    ] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.dims_fen = {
            "face_l": self.face_l,
            "face_w": self.face_w,
            "face": [self.face_l, self.face_w],
            "zones": {"er": self.er_h, "ping": self.ping_h, "qi": self.qi_h},
            "mouth": "xy" if self.cross_notch else self.slot_axis,
            "notch_width": self.notch_w,
            "bottom_inset_each_side": self.sha,
            "baoer": [self.baoer_h, self.baoer_t] if self.cross_notch else None,
            "qi_concavity": self.qi_concavity,
            "earless": self.earless,
            "riding_ang": self.riding_ang,
            "riding_pad_top": self.riding_pad_top,
            "riding_bed": list(self.riding_bed) if self.riding_bed else None,
            "vertical_channels": self.vertical_channels,
            "bottom_reliefs": self.bottom_reliefs,
        }

    @property
    def height(self) -> float:
        return self.er_h + self.ping_h + self.qi_h

    @property
    def seat_z(self) -> float:
        return self.qi_h + self.ping_h

    def build(self) -> Mesh:
        m = Mesh(self.type_name)
        l, w = self.face_l, self.face_w

        def cuts(axis: int, lo: float, hi: float):
            values = {lo, hi}
            for cx, cy, sx, sy in self.vertical_channels:
                centre, size = (cx, sx) if axis == 0 else (cy, sy)
                values |= {max(lo, centre - size / 2),
                           min(hi, centre + size / 2)}
            for cx, cy, sx, sy, _z, _slope_y in self.bottom_reliefs:
                centre, size = (cx, sx) if axis == 0 else (cy, sy)
                values |= {max(lo, centre - size / 2),
                           min(hi, centre + size / 2)}
            return sorted(v for v in values if lo <= v <= hi)

        def vertical_blocked(x: float, y: float) -> bool:
            return any(abs(x - cx) < sx / 2 and abs(y - cy) < sy / 2
                       for cx, cy, sx, sy in self.vertical_channels)

        def reliefs_at(x: float, y: float):
            return [row for row in self.bottom_reliefs
                    if abs(x - row[0]) < row[2] / 2 + 1e-9 and
                    abs(y - row[1]) < row[3] / 2 + 1e-9]

        def relief_floor(row, y: float) -> float:
            return row[4] + row[5] * (y - row[1])

        def relief_at(x: float, y: float):
            """Return the one continuous relief face at a sample point.

            Analytic envelope segmentation emits adjacent rows which share
            an endpoint.  A partition midpoint can land on that endpoint
            after a tapered face is clamped.  Those two rows describe the
            same physical plane there and are not overlapping cuts.  Truly
            conflicting faces still fail loudly.
            """

            active = reliefs_at(x, y)
            if len(active) <= 1:
                return active[0] if active else None
            values = [relief_floor(row, y) for row in active]
            if max(values) - min(values) > 1e-5:
                raise ValueError(
                    f"{self.type_name}: overlapping dou bottom reliefs"
                )
            return active[values.index(max(values))]

        def add_box_cut(x0, x1, y0, y1, z0, z1):
            xs, ys = cuts(0, x0, x1), cuts(1, y0, y1)
            for xa, xb in zip(xs, xs[1:]):
                for ya, yb in zip(ys, ys[1:]):
                    if xb <= xa + 1e-9 or yb <= ya + 1e-9:
                        continue
                    xm, ym = (xa + xb) / 2, (ya + yb) / 2
                    if vertical_blocked(xm, ym):
                        continue
                    row = relief_at(xm, ym)
                    if row is None:
                        m.add_box((xb - xa, yb - ya, z1 - z0),
                                  (xa, ya, z0))
                        continue
                    za = max(z0, relief_floor(row, ya))
                    zb = max(z0, relief_floor(row, yb))
                    if min(z1 - za, z1 - zb) <= 1e-9:
                        continue
                    if abs(za - zb) < 1e-9:
                        m.add_box((xb - xa, yb - ya, z1 - za),
                                  (xa, ya, za))
                    else:
                        m.add_prism_yz(
                            [(ya, za), (yb, zb), (yb, z1), (ya, z1)],
                            xa, xb,
                        )

        def add_frustum_piece(bottom, top, z0, z1):
            bx, by = bottom[0] / 2, bottom[1] / 2
            tx, ty = top[0] / 2, top[1] / 2
            # Both through-channels and underside reliefs are spatially
            # bounded.  Their footprint edges must partition a tapered qi
            # before midpoint classification: without these breaks, a
            # central Shuai passage can incorrectly delete the dou's two
            # outer bearing strips as well.
            footprints = [
                (cx, cy, sx, sy)
                for cx, cy, sx, sy in self.vertical_channels
            ] + [
                (cx, cy, sx, sy)
                for cx, cy, sx, sy, _zc, _slope_y in self.bottom_reliefs
            ]
            xedges = sorted({
                edge for cx, _cy, sx, _sy in footprints
                for edge in (cx - sx / 2, cx + sx / 2)
                if -max(bx, tx) < edge < max(bx, tx)
            })
            yedges = sorted({
                edge for _cx, cy, _sx, sy in footprints
                for edge in (cy - sy / 2, cy + sy / 2)
                if -max(by, ty) < edge < max(by, ty)
            })
            # A fixed vertical channel may begin part-way up a widening qi.
            # Clamp each channel edge independently to both sloping faces;
            # this yields an exact zero-to-positive wedge at the height where
            # the channel first enters the dou, instead of leaving a thin
            # collision sliver around the pin.
            bxs = [-bx, *(max(-bx, min(bx, edge)) for edge in xedges), bx]
            txs = [-tx, *(max(-tx, min(tx, edge)) for edge in xedges), tx]
            bys = [-by, *(max(-by, min(by, edge)) for edge in yedges), by]
            tys = [-ty, *(max(-ty, min(ty, edge)) for edge in yedges), ty]
            for ix in range(len(bxs) - 1):
                for iy in range(len(bys) - 1):
                    brect = (bxs[ix], bxs[ix + 1], bys[iy], bys[iy + 1])
                    trect = (txs[ix], txs[ix + 1], tys[iy], tys[iy + 1])
                    mx = sum((brect[0], brect[1], trect[0], trect[1])) / 4
                    my = sum((brect[2], brect[3], trect[2], trect[3])) / 4
                    if vertical_blocked(mx, my):
                        continue
                    row = relief_at(mx, my)
                    if row is not None:
                        yvalues = (brect[2], brect[3], trect[2], trect[3])
                        floors = [relief_floor(row, y) for y in yvalues]
                        if min(floors) >= z1 - 1e-9:
                            continue
                        if max(floors) > z0 + 1e-9:
                            raise ValueError(
                                f"{self.type_name}: bottom relief crosses a "
                                "tapered qi band; split at the exact height"
                            )
                    m.add_frustum_bounds(brect, trect, z0, z1)

        def add_frustum_cut(bottom, top, z0, z1):
            """Subtract vertical channels from a linearly tapered qi band.

            A channel edge can enter the widening dou part-way through a
            frustum.  Splitting at that exact Z is required: merely clamping
            the edge at the two end faces retains a triangular collision
            sliver.  Each resulting piece has a stable inside/outside
            relation to every channel plane and can be partitioned exactly.
            """

            ts = {0.0, 1.0}
            bhx, bhy = bottom[0] / 2, bottom[1] / 2
            thx, thy = top[0] / 2, top[1] / 2
            for cx, cy, sx, sy in self.vertical_channels:
                for edge, a, b in (
                    (cx - sx / 2, bhx, thx),
                    (cx + sx / 2, bhx, thx),
                    (cy - sy / 2, bhy, thy),
                    (cy + sy / 2, bhy, thy),
                ):
                    target = abs(edge)
                    if abs(b - a) > 1e-12:
                        t = (target - a) / (b - a)
                        if 1e-9 < t < 1.0 - 1e-9:
                            ts.add(t)
            for _cx, cy, _sx, sy, zc, slope_y in self.bottom_reliefs:
                for y in (cy - sy / 2, cy + sy / 2):
                    value = zc + slope_y * (y - cy)
                    t = (value - z0) / (z1 - z0)
                    if 1e-9 < t < 1.0 - 1e-9:
                        ts.add(t)
            ordered = sorted(ts)
            for ta, tb in zip(ordered, ordered[1:]):
                bot = tuple(bottom[i] + (top[i] - bottom[i]) * ta
                            for i in range(2))
                cap = tuple(bottom[i] + (top[i] - bottom[i]) * tb
                            for i in range(2))
                za = z0 + (z1 - z0) * ta
                zb = z0 + (z1 - z0) * tb
                add_frustum_piece(bot, cap, za, zb)

        bottom_l, bottom_w = l - 2 * self.sha, w - 2 * self.sha
        n = max(1, self.qi_segments)
        sizes: list[tuple[float, float]] = []
        for i in range(n + 1):
            t = i / n
            bow = 2 * self.qi_concavity * math.sin(math.pi * t)
            sizes.append((
                bottom_l + (l - bottom_l) * t - bow,
                bottom_w + (w - bottom_w) * t - bow,
            ))
        for i in range(n):
            add_frustum_cut(sizes[i], sizes[i + 1], self.qi_h * i / n,
                             self.qi_h * (i + 1) / n)
        add_box_cut(-l / 2, l / 2, -w / 2, w / 2,
                    self.qi_h, self.qi_h + self.ping_h)

        z0, z1 = self.seat_z, self.height
        if self.earless or self.er_h <= 1e-9:
            return m
        nw = self.notch_w / 2
        if self.cross_notch:
            for sx in (-1.0, 1.0):
                for sy in (-1.0, 1.0):
                    x0, x1 = (nw, l / 2) if sx > 0 else (-l / 2, -nw)
                    y0, y1 = (nw, w / 2) if sy > 0 else (-w / 2, -nw)
                    add_box_cut(x0, x1, y0, y1, z0, z1)
            # The bridges remain outside the clear ten-fen crossing mouth.
            bh = min(self.baoer_h, self.er_h)
            bt = min(self.baoer_t, max(0.0, w / 2 - nw))
            if bh > 0 and bt > 0:
                add_box_cut(-nw, nw, nw, nw + bt, z0, z0 + bh)
                add_box_cut(-nw, nw, -nw - bt, -nw, z0, z0 + bh)
            if self.riding_ang and self.riding_bed is not None:
                # Plate 03-2-4: the 骑昂交互斗 is cut diagonally beneath the
                # next ang.  The compiler supplies (slope, centre height)
                # from that exact mating solid.  Build the remaining central
                # bed between the ordinary qi+ping core and the sloped face.
                slope, centre_h = self.riding_bed
                x0, x1 = -nw, nw
                breaks = {x0, x1}
                if abs(slope) > 1e-12:
                    for cap in (z0, z1):
                        x = (centre_h - cap) / slope
                        if x0 < x < x1:
                            breaks.add(x)
                points = sorted(breaks)
                for xa, xb in zip(points, points[1:]):
                    ta = max(z0, min(z1, centre_h - slope * xa))
                    tb = max(z0, min(z1, centre_h - slope * xb))
                    if min(ta, tb) <= z0 + 1e-9:
                        continue
                    m.add_prism_xz(
                        [(xa, z0), (xb, z0), (xb, tb), (xa, ta)],
                        -nw, nw,
                    )
        elif self.slot_axis == "x":
            add_box_cut(-l / 2, l / 2, nw, w / 2, z0, z1)
            add_box_cut(-l / 2, l / 2, -w / 2, -nw, z0, z1)
        elif self.slot_axis == "y":
            add_box_cut(nw, l / 2, -w / 2, w / 2, z0, z1)
            add_box_cut(-l / 2, -nw, -w / 2, w / 2, z0, z1)
        else:
            raise ValueError(f"slot_axis must be 'x' or 'y', got {self.slot_axis!r}")
        return m


def ludou() -> Dou:
    return Dou(
        "ludou", "栌斗",
        "Base dou bearing block: 32×32, er/ping/qi 8/4/8, cross mouth "
        "10×8, bottom inset four fen. In this external-eave intermediate "
        "scope it bears on the 阑额 lan'e architrave. [refs §2, §5]",
        source_ids=("YZF-J4-DOU", "YZF-J4-BAOER"),
        face_l=32, face_w=32, cross_notch=True, er_h=8, ping_h=4,
        qi_h=8, sha=4, qi_concavity=1.0, qi_segments=3,
        baoer_h=4.0, baoer_t=3.0,
    )


def jiaohudou() -> Dou:
    return Dou(
        "jiaohudou", "交互斗",
        "Crossing jump-head dou: 18×16, er/ping/qi 4/2/4, bottom "
        "14×12. [ref §2]",
        source_ids=("YZF-J4-DOU", "YZF-J4-BAOER"),
        face_l=18, face_w=16, cross_notch=True,
        qi_concavity=0.5, qi_segments=3,
        baoer_h=2.0, baoer_t=1.5,
    )


def jiaohudou_ang() -> Dou:
    return Dou(
        "jiaohudou_ang", "骑昂交互斗",
        "Crossing dou registered specifically on an ang-back seat. The "
        "envelope and zones remain the prescribed 交互斗 18×16×10; its "
        "identity records the plate-derived riding use. [ref §2/§8]",
        source_ids=("YZF-J4-DOU", "YZF-PLATE-03-2-4"),
        evidence="plate-derived", inventory_type="jiaohudou",
        face_l=18, face_w=16, cross_notch=True, riding_ang=True,
        qi_concavity=0.5, qi_segments=3,
        baoer_h=2.0, baoer_t=1.5,
    )


def qixindou() -> Dou:
    return Dou(
        "qixindou", "齐心斗",
        "Central two-ear dou: square 16, er/ping/qi 4/2/4, 顺身 mouth. "
        "[ref §2]",
        source_ids=("YZF-J4-DOU",), face_l=16, face_w=16, slot_axis="x",
        qi_concavity=0.5, qi_segments=3,
    )


def sandou() -> Dou:
    return Dou(
        "sandou", "散斗",
        "End dou: directional 16×14 body, er/ping/qi 4/2/4, 横开 mouth "
        "(corridor along local X, across the carried gong). [ref §2]",
        source_ids=("YZF-J4-DOU",), face_l=16, face_w=14, slot_axis="x",
        qi_concavity=0.5, qi_segments=3,
    )


def pingpandou() -> Dou:
    return Dou(
        "pingpandou", "平盘斗",
        "Earless six-fen bearing block used below corner/由昂 work. "
        "Registered for the future corner grammar; it is not substituted "
        "into straight intermediate presets. [ref §2]",
        source_ids=("YZF-J4-DOU",), face_l=16, face_w=16,
        er_h=0, ping_h=2, qi_h=4, earless=True,
    )


DOU_TYPES = {
    "ludou": ludou,
    "jiaohudou": jiaohudou,
    "jiaohudou_ang": jiaohudou_ang,
    "qixindou": qixindou,
    "sandou": sandou,
    "pingpandou": pingpandou,
}
