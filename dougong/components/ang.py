"""昂 (ang) — sloping lever arms, and their 华头子 wedge.

下昂 geometry (YZF j.4 飞昂 section — REFERENCES.md §4):

- section 广厚如材: 单材 15×10 fen (modeled as ±7.5 fen vertical about
  the axis, so assembly heights in the 制度's vertical arithmetic hold
  exactly);
- YZF deliberately fixes NO slope — it is a parameter, default 3/11
  (陈彤's "ideal slope"; measured examples ≈ 0.3);
- each ang's bearing-dou position corresponds to one jump
  (凡昂安枓处，高下及远近皆准一跳): `jumps * run` between the bearing dou
  and the head dou it carries;
- tip reach beyond the head dou's bottom centre: 23 fen; the tip is a
  plumb cut at that reach (the 昂尖 wedge proper — 留厚2, 中䫜2,
  琴面/批竹 styles — still needs the 图样 reconstruction, ref §4);
- the dou on the ang's back sits 归平 (level): a level seat is cut into
  the sloping top under the head dou's whole base (what the 斜开镫口 does
  in built examples; REFERENCES.md §4, §7). The seat is levelled at the
  slope line under the dou's centre, so it is coplanar with the dou's
  bottom by construction; the rise of at most 2分 past the centre is the
  documented 昂面中䫜 (§4).

华头子: wedge inside the bearing dou's mouth supporting the ang's
underside (自斗口外长9分, 两卷瓣). The assembly sizes its step heights to
follow the ang's underside, so the two actually couple.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..component import Component
from ..mesh import Mesh, solid_intervals
from ..units import CAI_H, CAI_W

JUMP_RUN = 30.0          # standard per-jump horizontal spacing (每跳心不过30分)
TIP_REACH = 23.0         # 昂尖 reach beyond the head dou bottom centre
IDEAL_SLOPE = 3.0 / 11.0  # 陈彤 ideal slope (YZF fixes none — parameter)
HALF = CAI_H / 2


@dataclass
class XiaAng(Component):
    """下昂 — downward-sloping lever arm (批竹-style straight body)."""

    jumps: int = 1               # jumps spanned (bearing dou → head dou)
    run: float = JUMP_RUN
    tip_reach: float = TIP_REACH
    slope: float = IDEAL_SLOPE
    height: float = CAI_H
    width: float = CAI_W
    rear_len: float = 67.0       # 昂尾 behind bearing; derived from overall length
    overall_length: float | None = 120.0  # j.17 inventory length when known
    # The level 鐙口 must clear the widening qi and ping zones, not merely
    # the 14-fen bottom footprint.  Its run therefore follows the complete
    # 18-fen 交互斗 face (plate 03-2-4).
    seat_half: float = 9.0
    support_half: float = 5.0    # full 10-fen bearing band under the ang
    support_back: float = 0.0    # the flat bearing starts at the dou centre
    support_front: float = 9.0   # and runs out to the dou's outer face
    bearing_lift: float = 0.0    # optional underside cut above the raw slope
    # First ang: level worked bearing on the huatouzi.  Successive angs:
    # natural sloping underside seated in a matching 骑昂交互斗 bed.
    support_flat: bool = True
    tip_outer: float = 9.0       # head-dou outer face → start of tip cut
    tip_thickness: float = 2.0   # prescribed thickness left at the ang point
    # Procedurally solved receiving cuts, local coordinates relative to the
    # ang axis: (x centre, run, ceiling/floor z).
    top_clearances: list[tuple[float, float, float]] = field(default_factory=list)
    bottom_clearances: list[tuple[float, float, float]] = field(default_factory=list)
    vertical_channels: list[tuple[float, float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.dims_fen = {
            "jumps": self.jumps, "run": self.run, "tip_reach": self.tip_reach,
            "slope": round(self.slope, 4), "section": [self.height, self.width],
            "rear_len": self.effective_rear,
            "overall_length": self.front_x + self.effective_rear,
            "head_seat": [self.head_x, self.seat_half, self.head_seat_z],
            "support_seat": [-self.support_half, self.support_half, -HALF],
            "bearing_interface": [
                -self.support_back, self.support_front,
                -HALF + self.bearing_lift,
            ],
            "support_flat": self.support_flat,
            "tip_thickness": self.tip_thickness,
            "top_clearances": self.top_clearances,
            "bottom_clearances": self.bottom_clearances,
            "vertical_channels": self.vertical_channels,
        }

    @property
    def angle_deg(self) -> float:
        return math.degrees(math.atan(self.slope))

    @property
    def head_x(self) -> float:
        """Horizontal distance from the bearing dou centre to the head dou."""
        return self.jumps * self.run

    @property
    def front_x(self) -> float:
        return self.head_x + self.tip_reach

    @property
    def effective_rear(self) -> float:
        if self.overall_length is not None:
            return max(0.0, self.overall_length - self.front_x)
        return self.rear_len

    @property
    def head_seat_z(self) -> float:
        """Flat 归平 seat: levelled at the slope line under the dou's centre,
        so it is coplanar with the placed dou's bottom by construction."""
        return self.top_z(self.head_x)

    def top_z(self, x: float) -> float:
        """Top edge height at x (axis through local origin, ±7.5 vertical)."""
        return -self.slope * x + HALF

    def _build(self) -> Mesh:
        s = self.slope
        xf, xr = self.front_x, -self.effective_rear
        xh = self.head_x
        seat = self.head_seat_z
        xl, xrr = xh - self.seat_half, xh + self.seat_half
        tip_start = min(xf, xh + self.tip_outer)
        tip_bottom = self.top_z(xf) - self.tip_thickness
        sr, sl = self.support_front, -self.support_back
        bearing_bottom = -HALF + self.bearing_lift

        breaks = {xr, xf, xl, xrr, tip_start, sl, sr}
        for centre, run, value in [*self.top_clearances,
                                   *self.bottom_clearances]:
            breaks |= {centre - run / 2, centre + run / 2}
            if s > 1e-9:
                # Natural top/bottom crossing the flat fitted surface.
                breaks |= {(HALF - value) / s, (-HALF - value) / s}
        for cx, _cy, sx, _sy in self.vertical_channels:
            breaks |= {cx - sx / 2, cx + sx / 2}
        xs = sorted(x for x in breaks if xr <= x <= xf)

        def natural_bottom(x: float) -> float:
            if x <= tip_start or xf <= tip_start + 1e-9:
                return -s * x - HALF
            t = (x - tip_start) / (xf - tip_start)
            return (-s * tip_start - HALF) * (1 - t) + tip_bottom * t

        def top_at(x: float, mid: float) -> float:
            if xl < mid < xrr:
                # The 归平 seat is a level pad under the head dou's whole
                # base: it cuts the rising back and fills the falling one.
                top = seat
            elif mid <= xl:
                # Straight 昂面 chord from the tail end down to the seat's
                # inner edge (the documented profile; it stays clear of the
                # jump-stack gongs sliding past above).
                top = self.top_z(xr) if abs(xl - xr) < 1e-12 else \
                    self.top_z(xr) + (seat - self.top_z(xr)) * (x - xr) / (xl - xr)
            else:
                top = self.top_z(x)
            for centre, run, ceiling in self.top_clearances:
                if abs(mid - centre) < run / 2:
                    top = min(top, ceiling)
            return top

        def bottom_at(x: float, mid: float) -> float:
            bottom = natural_bottom(x)
            if self.support_flat and sl < mid < sr:
                bottom = max(bottom, bearing_bottom)
            for centre, run, floor in self.bottom_clearances:
                if abs(mid - centre) < run / 2:
                    bottom = max(bottom, floor)
            return bottom

        m = Mesh(self.type_name)
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            ba, bb = bottom_at(a, mid), bottom_at(b, mid)
            ta, tb = top_at(a, mid), top_at(b, mid)
            if min(ta - ba, tb - bb) <= 1e-8:
                continue
            holes = [(cy - sy / 2, cy + sy / 2)
                     for cx, cy, sx, sy in self.vertical_channels
                     if abs(mid - cx) < sx / 2]
            for y0, y1 in solid_intervals(-self.width / 2,
                                          self.width / 2, holes):
                if abs(ba - bb) < 1e-9 and abs(ta - tb) < 1e-9:
                    m.add_box((b - a, y1 - y0, ta - ba),
                              (a, y0, ba))
                else:
                    m.add_prism_xz(
                        [(a, ba), (b, bb), (b, tb), (a, ta)], y0, y1,
                    )
        return m


@dataclass
class HuaTouZi(Component):
    """华头子 — wedge in the bearing dou's mouth under the ang's tail.

    Local origin at the wedge tip; steps rise toward the tip (两卷瓣),
    following the ang's underside. Heights are sized by the assembly.
    """

    h_base: float = 4.0    # mouth (ear-zone) fill height
    top_b: float = 7.5     # top of first petal (at the dou's inner face)
    top_c: float = 8.8     # top of second petal (4分 from the tip)
    protrude: float = 9.0  # 自斗口外长9分
    stub: float = 4.0      # stub into the mouth (up to the 瓜子栱 face)
    width: float = CAI_W

    def __post_init__(self) -> None:
        self.dims_fen = {
            "h_base": self.h_base, "top_b": self.top_b, "top_c": self.top_c,
            "protrude": self.protrude, "stub": self.stub,
        }

    def _build(self) -> Mesh:
        m = Mesh(self.type_name)
        L = self.protrude + self.stub
        h_base = min(self.h_base, self.top_b)   # 偷心造: ang sits low, thin wedge
        if h_base > 0.01:
            m.add_box((L, self.width, h_base), (0.0, -self.width / 2, 0.0))
        if self.top_b - h_base > 0.01:
            m.add_box((self.protrude, self.width, self.top_b - h_base),
                      (0.0, -self.width / 2, h_base))
        if self.top_c - self.top_b > 0.01:
            m.add_box((4.0, self.width, self.top_c - self.top_b),
                      (0.0, -self.width / 2, self.top_b))
        return m


@dataclass
class HuaTouZiHuaGong(Component):
    """外华头子内华栱 — one asymmetric, continuous worked timber.

    Local X=0 is the outer ang bearing.  The arm continues inward to the
    next inner jump and its outer head rises as the huatouzi bearing pad.
    ``notch_centers`` are computed from the lower cross-gong positions; the
    five-fen underside cuts give a true half-lap instead of overlapping it.
    """

    inner_reach: float = 60.0
    wedge_height: float = 21.0
    width: float = CAI_W
    body_height: float = CAI_H
    qi_height: float = 6.0
    tail: float = 6.0
    wedge_back: float = 10.0
    wedge_front: float = 14.0
    notch_centers: list[float] | None = None
    notch_width: float = 20.0
    notch_depth: float = 5.0
    top_notches: list[tuple[float, float, float]] | None = None
    ziyin_depth: float = 1.0
    head_seat_half: float = 9.0
    # (ang slope, ang-axis z relative to this timber's base, support back).
    # Behind the bearing shoulder the timber is cut to the ang underside.
    ang_tail_clearance: tuple[float, float, float] | None = None
    vertical_channels: list[tuple[float, float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.notch_centers is None:
            self.notch_centers = [0.0]
        if self.top_notches is None:
            self.top_notches = []
        self.dims_fen = {
            "inner_reach": self.inner_reach,
            "body_section": [self.body_height, self.width],
            "qi_spine": [self.qi_height, self.width - 2.0],
            "outer_huatouzi": [
                -self.wedge_back, self.wedge_front, self.wedge_height,
            ],
            "bottom_notches": [
                [x, self.notch_width, self.notch_depth]
                for x in self.notch_centers
            ],
            "top_notches": [list(row) for row in self.top_notches],
            "ziyin_depth": self.ziyin_depth,
            "ang_tail_clearance": self.ang_tail_clearance,
            "vertical_channels": self.vertical_channels,
        }

    def _bottom(self, x: float) -> float:
        tip = -self.inner_reach - self.tail
        run = 16.0
        if x <= tip + run:
            q = max(0.0, min(1.0, (x - tip) / run))
            # Same four-petal triangular control envelope as a huagong.
            return 9.0 * (1.0 - q) ** 2
        return 0.0

    def _tail_ceiling(self, x: float, fallback: float,
                      tail_side: bool | None = None) -> float:
        if self.ang_tail_clearance is None:
            return fallback
        slope, axis_local, support_back = self.ang_tail_clearance
        if tail_side is None:
            tail_side = x < -support_back
        if not tail_side:
            return fallback
        return min(fallback, axis_local - slope * x - HALF)

    def _build(self) -> Mesh:
        m = Mesh(self.type_name)
        x0, x1 = -self.inner_reach - self.tail, self.wedge_front
        pts = {x0, x0 + 1.6, x0 + 4.8, x0 + 9.6, x0 + 16.0,
               -self.inner_reach - self.tail / 2,
               -self.inner_reach + self.tail,
               -self.wedge_back, self.wedge_front, x1}
        for center in self.notch_centers:
            pts |= {center - self.notch_width / 2,
                    center + self.notch_width / 2}
        for center, width, _ceiling in self.top_notches:
            pts |= {center - width / 2, center + width / 2}
        if self.ang_tail_clearance is not None:
            slope, axis_local, support_back = self.ang_tail_clearance
            pts.add(-support_back)
            if slope > 1e-9:
                for height in (self.body_height,
                               self.body_height + self.qi_height):
                    pts.add((axis_local - HALF - height) / slope)
        for cx, _cy, sx, _sy in self.vertical_channels:
            pts |= {cx - sx / 2, cx + sx / 2}
        xs = sorted(x for x in pts if x0 <= x <= x1)
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            nbot = self.notch_depth if any(
                abs(mid - c) < self.notch_width / 2
                for c in self.notch_centers
            ) else 0.0
            top_limit = min(
                [self.body_height, *(
                    ceiling for center, width, ceiling in self.top_notches
                    if abs(mid - center) < width / 2
                )]
            )
            tail_side = self.ang_tail_clearance is not None and \
                mid < -self.ang_tail_clearance[2]
            top_a = self._tail_ceiling(a, top_limit, tail_side)
            top_b = self._tail_ceiling(b, top_limit, tail_side)
            ba, bb = max(self._bottom(a), nbot), max(self._bottom(b), nbot)
            # 華栱 bottom mouths have a one-fen 子陰 on each face.  Keeping
            # the crossing core eight fen wide is what lets it pass through
            # the eight-fen top mouth of the orthogonal gong.
            rebated = any(
                abs(mid - c) < self.notch_width / 2
                for c in self.notch_centers
            )
            width = self.width - 2 * self.ziyin_depth if rebated else self.width
            y0 = -width / 2
            holes = [(cy - sy / 2, cy + sy / 2)
                     for cx, cy, sx, sy in self.vertical_channels
                     if abs(mid - cx) < sx / 2]
            if min(top_a - ba, top_b - bb) > 1e-9:
                for sy0, sy1 in solid_intervals(y0, -y0, holes):
                    if abs(ba - bb) < 1e-9 and abs(top_a - top_b) < 1e-9:
                        m.add_box((b - a, sy1 - sy0, top_a - ba),
                                  (a, sy0, ba))
                    else:
                        m.add_prism_xz(
                            [(a, ba), (b, bb), (b, top_b), (a, top_a)],
                            sy0, sy1,
                        )
        # The inner qi spine is integral to the foot-cai huagong portion.
        # The qi begins only after the complete 18-fen head-dou bearing;
        # extending it from the decorative tail value intrudes into the
        # dou's widening lower body.
        qa = -self.inner_reach + self.head_seat_half
        qb = -self.wedge_back
        if qb > qa:
            qpts = {qa, qb}
            qpts |= {x for x in pts if qa < x < qb}
            qxs = sorted(qpts)
            qwidth = self.width - 2.0
            for a, b in zip(qxs, qxs[1:]):
                mid = (a + b) / 2
                limit = min(
                    [self.body_height + self.qi_height, *(
                        ceiling for center, width, ceiling in self.top_notches
                        if abs(mid - center) < width / 2
                    )]
                )
                tail_side = self.ang_tail_clearance is not None and \
                    mid < -self.ang_tail_clearance[2]
                ta = self._tail_ceiling(a, limit, tail_side)
                tb = self._tail_ceiling(b, limit, tail_side)
                if min(ta, tb) <= self.body_height + 1e-9:
                    continue
                holes = [(cy - sy / 2, cy + sy / 2)
                         for cx, cy, sx, sy in self.vertical_channels
                         if abs(mid - cx) < sx / 2]
                for y0, y1 in solid_intervals(-qwidth / 2, qwidth / 2, holes):
                    if abs(ta - tb) < 1e-9:
                        m.add_box((b - a, y1 - y0, ta - self.body_height),
                                  (a, y0, self.body_height))
                    else:
                        m.add_prism_xz(
                            [(a, self.body_height), (b, self.body_height),
                             (b, tb), (a, ta)], y0, y1,
                        )
        # The outer huatouzi is the same timber, not an anonymous extra part.
        if self.wedge_height > self.body_height:
            wx = {-self.wedge_back, self.wedge_front}
            for center, width, _ceiling in self.top_notches:
                wx |= {center - width / 2, center + width / 2}
            xs = sorted(x for x in wx
                        if -self.wedge_back <= x <= self.wedge_front)
            for a, b in zip(xs, xs[1:]):
                mid = (a + b) / 2
                ceiling = min(
                    [self.wedge_height, *(
                        value for center, width, value in self.top_notches
                        if abs(mid - center) < width / 2
                    )]
                )
                if ceiling > self.body_height:
                    holes = [(cy - sy / 2, cy + sy / 2)
                             for cx, cy, sx, sy in self.vertical_channels
                             if abs(mid - cx) < sx / 2]
                    for y0, y1 in solid_intervals(
                            -self.width / 2, self.width / 2, holes):
                        m.add_box((b - a, y1 - y0,
                                   ceiling - self.body_height),
                                  (a, y0, self.body_height))
        return m


def xiaang() -> XiaAng:
    return XiaAng(
        "xiaang", "下昂",
        "下昂 — sloping lever: carries the outer jump on its back (level seat "
        "cut for the head dou), tail jacked inside. 单材15×10; slope parametric "
        "(default 3/11); tip reach 23分. YZF j.4 飞昂. [ref §4]",
        source_ids=("YZF-J4-ANG", "YZF-J17-INVENTORY"),
    )


def charu_ang() -> XiaAng:
    return XiaAng(
        "charu_ang", "插昂",
        "Four-puzuo inserted ang (挣昂/矮昂), fixed at the first jump. "
        "Juan 17 records one 40-fen member; the plate-derived canonical "
        "slope is 3/5. [ref §4/§8]",
        source_ids=("YZF-J4-ANG", "YZF-J17-INVENTORY", "JAH-ANG-SLOPE"),
        jumps=1, run=30.0, tip_reach=10.0, slope=3.0 / 5.0,
        overall_length=40.0, rear_len=0.0,
    )


def huatouzi() -> HuaTouZi:
    return HuaTouZi(
        "huatouzi", "华头子",
        "华头子 — wedge in the bearing dou's mouth supporting the 下昂's "
        "underside; 自斗口外长9分, 两卷瓣. YZF j.4 飞昂. [ref §4]",
        source_ids=("YZF-J4-ANG",),
    )


def huatouzi_huagong() -> HuaTouZiHuaGong:
    return HuaTouZiHuaGong(
        "huatouzi_huagong", "外华头子内华栱",
        "One continuous timber with an exterior huatouzi bearing and an "
        "interior huagong arm. Juan 17 assigns it to a named chao layer "
        "and counts one in every 4–8-puzuo external-eave set. [ref §4/§8]",
        source_ids=("YZF-J4-ANG", "YZF-J17-INVENTORY", "YZF-PLATE-05-07"),
        evidence="plate-derived",
    )


ANG_TYPES = {
    "xiaang": xiaang,
    "charu_ang": charu_ang,
    "huatouzi": huatouzi,
    "huatouzi_huagong": huatouzi_huagong,
}
