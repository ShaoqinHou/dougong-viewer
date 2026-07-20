"""昂 (ang) — sloping lever arms, and their 华头子 wedge.

下昂 geometry (YZF j.4 飞昂 section — REFERENCES.md §4):

- section 广厚如材: 单材 15×10 fen (modeled as ±7.5 fen vertical about
  the axis, so assembly heights in the 制度's vertical arithmetic hold
  exactly);
- YZF deliberately fixes NO slope — the component factory defaults to 3/11
  (陈彤's "ideal slope"), while canonical assemblies select the documented
  3/5, 3/8, or 3/11 plate reconstruction for their puzuo count;
- each ang's bearing-dou position corresponds to one jump
  (凡昂安枓处，高下及远近皆准一跳): `jumps * run` between the bearing dou
  and the head dou it carries;
- tip reach beyond the head dou's bottom centre: 23 fen; the tip is a
  plumb cut at that reach (the 昂尖 wedge proper — 留厚2, 中䫜2,
  琴面/批竹 styles — still needs the 图样 reconstruction, ref §4);
- the dou on the ang's back sits 归平 (level): a level seat is cut into
  the sloping top under the head dou's whole base (what the 斜开镫口 does
  in built examples; REFERENCES.md §4, §7). The seat is cut down to the
  natural top at its outer shoulder, so the complete platform is subtractive
  and coplanar with the dou bottom; no inner portion is filled above the
  prescribed 15-fen stock.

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
# Upper cells share their visible boundary with the 15-fen body.  A tiny
# buried overlap keeps the CSG tree topologically unambiguous without changing
# the exterior surface or any historical dimension.
CSG_STITCH = 1e-4


@dataclass
class XiaAng(Component):
    """下昂 — downward-sloping lever arm (批竹-style straight body)."""

    jumps: int = 1               # jumps spanned (bearing dou → head dou)
    run: float = JUMP_RUN
    tip_reach: float = TIP_REACH
    slope: float = IDEAL_SLOPE
    height: float = CAI_H
    width: float = CAI_W
    rear_len: float = 67.0       # horizontal 昂尾 reach when no stock length is known
    # Juan 17's 身长 is measured along the sloping timber, not as a plan/X
    # projection.  The assembly fixes the horizontal bearing/head stations;
    # the remaining prescribed stock therefore projects into ``effective_rear``.
    overall_length: float | None = 120.0  # sloping j.17 stock length
    # The head-dou 鐙口 is cut down from the 15-fen stock.  The 交互斗 bottom
    # is 14 fen in the radial direction; the reconstructed platform projects
    # one further fen on the outer side (academic reconstruction, fig. 6).
    # Keeping the two shoulders explicit prevents the old symmetric 18-fen
    # pad from inventing timber above the natural sloping stock.
    seat_back: float = 7.0
    seat_front: float = 8.0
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
    # Bounded square/oblique mouths through the ang body.  Rows are
    # (x centre, x run, y centre, y width, local-z bottom, local-z top).
    # Unlike a top/bottom clearance these retain timber before and after the
    # mouth, matching the counted-heart 深二分 ang opening in juan 4.
    mortises: list[tuple[float, float, float, float, float, float]] = \
        field(default_factory=list)
    # Counted-heart (逐跳计心) square/oblique mouths.  Juan 4 fixes the
    # worked depth at two fen; unlike ``top_clearances`` and
    # ``bottom_clearances`` these faces remain parallel to the ang body and
    # therefore preserve the prescribed 15-fen stock web.  Rows are
    # (local-x centre, run, face, depth), where face is ``top`` or ``bottom``.
    # The reciprocal member owns the rest of the crossing cut.
    counted_mouths: list[tuple[float, float, str, float]] = \
        field(default_factory=list)
    vertical_channels: list[tuple[float, float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.dims_fen = {
            "jumps": self.jumps, "run": self.run, "tip_reach": self.tip_reach,
            "slope": round(self.slope, 4), "section": [self.height, self.width],
            "rear_len": self.effective_rear,
            "overall_length": self.overall_length,
            "horizontal_projection": self.front_x + self.effective_rear,
            "head_seat": [
                self.head_x, self.seat_back, self.seat_front,
                self.head_seat_z,
            ],
            "support_seat": [-self.support_half, self.support_half, -HALF],
            "bearing_interface": [
                -self.support_back, self.support_front,
                -HALF + self.bearing_lift,
            ],
            "support_flat": self.support_flat,
            "tip_thickness": self.tip_thickness,
            "top_clearances": self.top_clearances,
            "bottom_clearances": self.bottom_clearances,
            "mortises": self.mortises,
            "counted_mouths": self.counted_mouths,
            "vertical_channels": self.vertical_channels,
        }

        for centre, run, side, depth in self.counted_mouths:
            if run <= 0:
                raise ValueError("counted-heart ang mouth run must be positive")
            if side not in {"top", "bottom"}:
                raise ValueError("counted-heart ang mouth face must be top/bottom")
            if depth <= 0 or depth > 2.0 + 1e-9:
                raise ValueError(
                    "YZF juan 4 limits counted-heart ang mouths to 2 fen"
                )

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
            horizontal = self.overall_length / math.sqrt(1.0 + self.slope ** 2)
            return max(0.0, horizontal - self.front_x)
        return self.rear_len

    @property
    def head_seat_z(self) -> float:
        """Lowest natural top across the cut-down level head-dou platform.

        A level seat can only be made by removing stock.  Taking the value at
        the outer shoulder keeps the entire platform at or below the natural
        sloping top.  The previous centre-line value filled the outer half
        with invented material and then relied on a later collision pass to
        cut the same 2--3 fen away again.
        """
        return self.top_z(self.head_x + self.seat_front)

    def top_z(self, x: float) -> float:
        """Top edge height at x (axis through local origin, ±7.5 vertical)."""
        return -self.slope * x + HALF

    def build(self) -> Mesh:
        s = self.slope
        xf, xr = self.front_x, -self.effective_rear
        xh = self.head_x
        seat = self.head_seat_z
        xl, xrr = xh - self.seat_back, xh + self.seat_front
        tip_start = min(xf, xh + self.tip_outer)
        tip_bottom = self.top_z(xf) - self.tip_thickness
        sr, sl = self.support_front, -self.support_back
        bearing_bottom = -HALF + self.bearing_lift

        breaks = {xr, xf, xl, xrr, tip_start, sl, sr}
        if self.support_flat and s > 1e-9:
            # The natural underside meets the level huatouzi bearing inside
            # the support band (at X=0 for the canonical zero lift).  Without
            # this breakpoint one trapezoid interpolates between the two
            # faces, changing both the rendered timber and its analytic
            # collision solid into a false shallow diagonal.
            support_crossing = -self.bearing_lift / s
            if sl < support_crossing < sr and support_crossing < tip_start:
                breaks.add(support_crossing)
        for centre, run, value in [*self.top_clearances,
                                   *self.bottom_clearances]:
            breaks |= {centre - run / 2, centre + run / 2}
            if s > 1e-9:
                # Natural top/bottom crossing the flat fitted surface.
                breaks |= {(HALF - value) / s, (-HALF - value) / s}
        for centre, run, _side, _depth in self.counted_mouths:
            breaks |= {centre - run / 2, centre + run / 2}
        for cx, _cy, sx, _sy in self.vertical_channels:
            breaks |= {cx - sx / 2, cx + sx / 2}
        for cx, sx, _cy, _sy, _z0, _z1 in self.mortises:
            breaks |= {cx - sx / 2, cx + sx / 2}
        xs = sorted(x for x in breaks if xr <= x <= xf)

        def natural_bottom(x: float) -> float:
            if x <= tip_start or xf <= tip_start + 1e-9:
                return -s * x - HALF
            t = (x - tip_start) / (xf - tip_start)
            return (-s * tip_start - HALF) * (1 - t) + tip_bottom * t

        def top_at(x: float, mid: float) -> float:
            top = self.top_z(x)
            if xl < mid < xrr:
                # 归平 is a cut-down platform.  Never add material above the
                # prescribed 15-fen sloping stock.
                top = min(top, seat)
            for centre, run, ceiling in self.top_clearances:
                if abs(mid - centre) < run / 2:
                    top = min(top, ceiling)
            for centre, run, side, depth in self.counted_mouths:
                if side == "top" and abs(mid - centre) < run / 2:
                    top = min(top, self.top_z(x) - depth)
            return top

        def bottom_at(x: float, mid: float) -> float:
            bottom = natural_bottom(x)
            if self.support_flat and sl < mid < sr:
                bottom = max(bottom, bearing_bottom)
            for centre, run, floor in self.bottom_clearances:
                if abs(mid - centre) < run / 2:
                    bottom = max(bottom, floor)
            for centre, run, side, depth in self.counted_mouths:
                if side == "bottom" and abs(mid - centre) < run / 2:
                    bottom = max(bottom, natural_bottom(x) + depth)
            return bottom

        m = Mesh(self.type_name)

        def clip_z(poly: list[tuple[float, float]], value: float,
                   keep_above: bool) -> list[tuple[float, float]]:
            out: list[tuple[float, float]] = []
            for previous, current in zip(poly[-1:] + poly, poly):
                pin = previous[1] >= value - 1e-9 if keep_above \
                    else previous[1] <= value + 1e-9
                cin = current[1] >= value - 1e-9 if keep_above \
                    else current[1] <= value + 1e-9
                if pin != cin:
                    dz = current[1] - previous[1]
                    if abs(dz) > 1e-12:
                        q = (value - previous[1]) / dz
                        out.append((previous[0] + q *
                                    (current[0] - previous[0]), value))
                if cin:
                    out.append(current)
            clean: list[tuple[float, float]] = []
            for point in out:
                if not clean or abs(clean[-1][0] - point[0]) > 1e-9 or \
                        abs(clean[-1][1] - point[1]) > 1e-9:
                    clean.append(point)
            if len(clean) > 1 and abs(clean[0][0] - clean[-1][0]) < 1e-9 \
                    and abs(clean[0][1] - clean[-1][1]) < 1e-9:
                clean.pop()
            return clean

        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            ba, bb = bottom_at(a, mid), bottom_at(b, mid)
            ta, tb = top_at(a, mid), top_at(b, mid)
            if min(ta - ba, tb - bb) <= 1e-8:
                continue
            active_mortises = [row for row in self.mortises
                                if abs(mid - row[0]) < row[1] / 2]
            profile = [(a, ba), (b, bb), (b, tb), (a, ta)]
            zcuts = {min(ba, bb), max(ta, tb)}
            for _cx, _sx, _cy, _sy, z0, z1 in active_mortises:
                zcuts |= {max(min(ba, bb), z0), min(max(ta, tb), z1)}
            for z0, z1 in zip(sorted(zcuts), sorted(zcuts)[1:]):
                if z1 <= z0 + 1e-9:
                    continue
                clipped = clip_z(clip_z(profile, z0, True), z1, False)
                if len(clipped) < 3:
                    continue
                zmid = (z0 + z1) / 2
                holes = [(cy - sy / 2, cy + sy / 2)
                         for cx, cy, sx, sy in self.vertical_channels
                         if abs(mid - cx) < sx / 2]
                holes += [(cy - sy / 2, cy + sy / 2)
                          for _cx, _sx, cy, sy, za, zb in active_mortises
                          if za < zmid < zb]
                for y0, y1 in solid_intervals(-self.width / 2,
                                              self.width / 2, holes):
                    xs2 = {round(point[0], 9) for point in clipped}
                    zs2 = {round(point[1], 9) for point in clipped}
                    if len(clipped) == 4 and len(xs2) == 2 and len(zs2) == 2:
                        xa, xb = min(xs2), max(xs2)
                        za, zb = min(zs2), max(zs2)
                        m.add_box((xb - xa, y1 - y0, zb - za),
                                  (xa, y0, za))
                    else:
                        m.add_prism_xz(clipped, y0, y1)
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

    def build(self) -> Mesh:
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

    def build(self) -> Mesh:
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
                stitch_z = self.body_height - CSG_STITCH
                for y0, y1 in solid_intervals(-qwidth / 2, qwidth / 2, holes):
                    if abs(ta - tb) < 1e-9:
                        m.add_box((b - a, y1 - y0, ta - stitch_z),
                                  (a, y0, stitch_z))
                    else:
                        m.add_prism_xz(
                            [(a, stitch_z), (b, stitch_z),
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
                        stitch_z = self.body_height - CSG_STITCH
                        m.add_box((b - a, y1 - y0,
                                   ceiling - stitch_z),
                                  (a, y0, stitch_z))
        return m


def xiaang() -> XiaAng:
    return XiaAng(
        "xiaang", "下昂",
        "下昂 — sloping lever: carries the outer jump on its back (level seat "
        "cut for the head dou), tail jacked inside. 单材15×10; slope parametric "
        "(canonical presets 3/5, 3/8, or 3/11); tip reach 23分. "
        "YZF j.4 飞昂. [ref §4]",
        source_ids=("YZF-J4-ANG", "YZF-J17-INVENTORY"),
        limitations=(
            "The tip is a straight worked profile retaining the prescribed "
            "2-fen point; rounded qinmian variants are not reconstructed and "
            "the tip is not used as a claimed bearing interface.",
        ),
    )


def charu_ang() -> XiaAng:
    return XiaAng(
        "charu_ang", "插昂",
        "Four-puzuo inserted ang (挣昂/矮昂), fixed at the first jump. "
        "Juan 17 records one 40-fen member. Its 30-fen jump plus one "
        "half-gong thickness at each end fixes the local extent at -5..35; "
        "the evidence-derived canonical slope is 3/5. [ref §4/§8]",
        source_ids=("YZF-J4-ANG", "YZF-J17-INVENTORY", "JAH-ANG-SLOPE"),
        limitations=(
            "The inserted-ang tip uses the same straight 2-fen-point "
            "reconstruction; decorative rounded variants are not claimed.",
        ),
        jumps=1, run=30.0, tip_reach=5.0, slope=3.0 / 5.0,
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
