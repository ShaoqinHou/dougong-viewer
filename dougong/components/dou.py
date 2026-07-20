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
from ..mesh import Mesh, solid_intervals
from ..units import CAI_W

NOTCH_W = CAI_W
BRIDGE_STITCH = 1e-4


@dataclass
class Dou(Component):
    """Parametric dou; local X is length, local Y is breadth."""

    face_l: float = 16.0
    face_w: float = 16.0
    # A riding dou is generated with swapped local axes so its exact oblique
    # relief can use the common Y-slope kernel, then installed at rz=90.
    # ``canonical_face`` preserves the historical radial×wall dimensions in
    # the public parameter record.
    canonical_face: tuple[float, float] | None = None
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
    # Plate-attested sloping passages cut downward from a dou's top.  The
    # row schema matches ``bottom_reliefs``; material is retained below the
    # oblique face.  A riding 交互斗 uses this for the next Ang while its
    # ordinary horizontal bottom remains seated on the previous Ang's level
    # platform.  Keeping the two directions distinct prevents a receiver
    # mouth from accidentally deleting its own support face.
    top_reliefs: list[
        tuple[float, float, float, float, float, float]
    ] = field(default_factory=list)
    # Reciprocal two-fen bridge through a bounded ang passage.  Rows are
    # (local-x centre, local-y centre, x width, y width,
    #  lower local-z at row centre, dz/dy, thickness).
    # The surrounding vertical channel removes the crossing core; this band
    # occupies the ang's prescribed two-fen mouth and keeps the dou one
    # connected timber instead of two side islands.
    oblique_bridges: list[
        tuple[float, float, float, float, float, float, float]
    ] = field(default_factory=list)

    def __post_init__(self) -> None:
        reported_l, reported_w = self.canonical_face or \
            (self.face_l, self.face_w)
        self.dims_fen = {
            "face_l": reported_l,
            "face_w": reported_w,
            "face": [reported_l, reported_w],
            "model_face": [self.face_l, self.face_w],
            "model_axis_swap": self.canonical_face is not None,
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
            "top_reliefs": self.top_reliefs,
            "oblique_bridges": self.oblique_bridges,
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
            for cx, cy, sx, sy, _z, _slope_y in [
                    *self.bottom_reliefs, *self.top_reliefs]:
                centre, size = (cx, sx) if axis == 0 else (cy, sy)
                values |= {max(lo, centre - size / 2),
                           min(hi, centre + size / 2)}
            if axis == 1:
                # A union of underside cuts retains material above the
                # highest active face.  When two fitted faces cross, that
                # envelope changes owner at the exact crossing station; the
                # partition must contain it or a midpoint choice would leave
                # a triangular collision sliver (or over-cut sound timber).
                relief_rows = [*self.bottom_reliefs, *self.top_reliefs]
                for index, left in enumerate(relief_rows):
                    for right in relief_rows[index + 1:]:
                        xlo = max(left[0] - left[2] / 2,
                                  right[0] - right[2] / 2)
                        xhi = min(left[0] + left[2] / 2,
                                  right[0] + right[2] / 2)
                        ylo = max(lo, left[1] - left[3] / 2,
                                  right[1] - right[3] / 2)
                        yhi = min(hi, left[1] + left[3] / 2,
                                  right[1] + right[3] / 2)
                        if xhi <= xlo + 1e-9 or yhi <= ylo + 1e-9:
                            continue
                        # z = zc + slope * (y - yc)
                        dl = left[4] - left[5] * left[1]
                        dr = right[4] - right[5] * right[1]
                        ds = left[5] - right[5]
                        if abs(ds) <= 1e-12:
                            continue
                        crossing = (dr - dl) / ds
                        if ylo + 1e-9 < crossing < yhi - 1e-9:
                            values.add(crossing)
            return sorted(v for v in values if lo <= v <= hi)

        def vertical_blocked(x: float, y: float) -> bool:
            return any(abs(x - cx) < sx / 2 and abs(y - cy) < sy / 2
                       for cx, cy, sx, sy in self.vertical_channels)

        def reliefs_at(x: float, y: float):
            return [row for row in self.bottom_reliefs
                    if abs(x - row[0]) < row[2] / 2 + 1e-9 and
                    abs(y - row[1]) < row[3] / 2 + 1e-9]

        def ceilings_at(x: float, y: float):
            return [row for row in self.top_reliefs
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
            if not active:
                return None
            # Removing several underside-open volumes leaves the intersection
            # of their retained half-spaces: material begins at the highest
            # active fitted face.  ``cuts(1, ...)`` adds every face crossing,
            # so this owner is stable throughout a generated cell.
            return max(active, key=lambda row: relief_floor(row, y))

        def ceiling_at(x: float, y: float):
            active = ceilings_at(x, y)
            if not active:
                return None
            # Several top-open cuts leave the intersection of their retained
            # lower half-spaces, hence the lowest active ceiling wins.
            return min(active, key=lambda row: relief_floor(row, y))

        def clip_to_relief(points, row, *, keep_above: bool):
            """Clip a Y-Z stock polygon against one fitted oblique plane."""

            def signed(point):
                y, z = point
                delta = z - relief_floor(row, y)
                return delta if keep_above else -delta

            out = []
            for previous, current in zip(points[-1:] + points, points):
                fp, fc = signed(previous), signed(current)
                pin, cin = fp >= -1e-9, fc >= -1e-9
                if pin != cin:
                    denominator = fp - fc
                    if abs(denominator) > 1e-12:
                        q = fp / denominator
                        out.append((
                            previous[0] + q * (current[0] - previous[0]),
                            previous[1] + q * (current[1] - previous[1]),
                        ))
                if cin:
                    out.append(current)
            clean = []
            for point in out:
                if not clean or max(abs(point[i] - clean[-1][i])
                                    for i in range(2)) > 1e-9:
                    clean.append(point)
            if len(clean) > 1 and max(abs(clean[0][i] - clean[-1][i])
                                      for i in range(2)) <= 1e-9:
                clean.pop()
            return clean

        def clip_above_relief(points, row):
            return clip_to_relief(points, row, keep_above=True)

        def clip_below_relief(points, row):
            return clip_to_relief(points, row, keep_above=False)

        def add_box_cut(x0, x1, y0, y1, z0, z1):
            xs, ys = cuts(0, x0, x1), cuts(1, y0, y1)
            for xa, xb in zip(xs, xs[1:]):
                for ya, yb in zip(ys, ys[1:]):
                    if xb <= xa + 1e-9 or yb <= ya + 1e-9:
                        continue
                    xm, ym = (xa + xb) / 2, (ya + yb) / 2
                    if vertical_blocked(xm, ym):
                        continue
                    lower = relief_at(xm, ym)
                    upper = ceiling_at(xm, ym)
                    if lower is None and upper is None:
                        m.add_box((xb - xa, yb - ya, z1 - z0),
                                  (xa, ya, z0))
                        continue
                    profile = [
                        (ya, z0), (yb, z0), (yb, z1), (ya, z1),
                    ]
                    if lower is not None:
                        profile = clip_above_relief(profile, lower)
                    if upper is not None:
                        profile = clip_below_relief(profile, upper)
                    if len(profile) < 3:
                        continue
                    m.add_prism_yz(profile, xa, xb)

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
                for cx, cy, sx, sy, _zc, _slope_y in [
                    *self.bottom_reliefs, *self.top_reliefs
                ]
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
            # Include fitted-face envelope switches for the tapered qi just
            # as ``add_box_cut`` does for the ping/ear zones.
            yedges = sorted(set(yedges) | {
                value for value in cuts(1, -max(by, ty), max(by, ty))
                if -max(by, ty) < value < max(by, ty)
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
                    lower = relief_at(mx, my)
                    upper = ceiling_at(mx, my)
                    if lower is not None or upper is not None:
                        # A bounded relief footprint lies inside the dou's
                        # narrowest X face (10-fen ang stock versus the
                        # qixindou's 12-fen qi base).  Its two X walls are
                        # therefore vertical even while the surrounding dou
                        # tapers.  The exact retained cell is a Y-Z prism:
                        # the stock quadrilateral clipped by the oblique
                        # underside face.  This is the missing analytic shape
                        # that previously forced either a split dou or an
                        # over-cut ang.
                        if max(abs(brect[0] - trect[0]),
                               abs(brect[1] - trect[1])) > 1e-7:
                            raise ValueError(
                                f"{self.type_name}: bottom-relief X footprint "
                                "must fit inside the narrowest tapered qi face"
                            )
                        profile = [
                            (brect[2], z0), (brect[3], z0),
                            (trect[3], z1), (trect[2], z1),
                        ]
                        if lower is not None:
                            profile = clip_above_relief(profile, lower)
                        if upper is not None:
                            profile = clip_below_relief(profile, upper)
                        if len(profile) >= 3:
                            m.add_prism_yz(profile, brect[0], brect[1])
                        continue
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
            bounded_footprints = [
                (cx, cy, sx, sy)
                for cx, cy, sx, sy in self.vertical_channels
            ] + [
                (cx, cy, sx, sy)
                for cx, cy, sx, sy, _zc, _slope_y in [
                    *self.bottom_reliefs, *self.top_reliefs
                ]
            ]
            for cx, cy, sx, sy in bounded_footprints:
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
            for _cx, cy, _sx, sy, zc, slope_y in self.top_reliefs:
                for y in (cy - sy / 2, cy + sy / 2):
                    value = zc + slope_y * (y - cy)
                    t = (value - z0) / (z1 - z0)
                    if 1e-9 < t < 1.0 - 1e-9:
                        ts.add(t)
            # Several independently derived cut events can describe the same
            # physical station to floating-point precision (for example a
            # channel entering the qi exactly where an oblique face meets it).
            # A 1e-7-normalized interval has no representable material volume
            # at the project tolerance, but emitting it creates needle-thin
            # frustums that destabilize the render Boolean.
            ordered = []
            for value in sorted(ts):
                if not ordered or value - ordered[-1] > 1e-7:
                    ordered.append(value)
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

        # Restore the source-prescribed two-fen connecting bridge inside a
        # through-channel.  This operation is deliberately limited to the
        # continuous qi+ping core.  The generated band is clipped to that
        # documented stock; it never invents material in a directional ear
        # mouth.
        def clip_z_band(points, value, keep_above):
            def signed(point):
                return point[1] - value if keep_above else value - point[1]

            out = []
            for previous, current in zip(points[-1:] + points, points):
                fp, fc = signed(previous), signed(current)
                pin, cin = fp >= -1e-9, fc >= -1e-9
                if pin != cin and abs(fp - fc) > 1e-12:
                    q = fp / (fp - fc)
                    out.append((
                        previous[0] + q * (current[0] - previous[0]),
                        previous[1] + q * (current[1] - previous[1]),
                    ))
                if cin:
                    out.append(current)
            return out

        for cx, cy, sx, sy, zc, slope_y, thickness in self.oblique_bridges:
            if thickness <= 0 or thickness > 2.0 + 1e-9:
                raise ValueError(
                    f"{self.type_name}: counted-ang bridge exceeds 2 fen"
                )
            y0, y1 = cy - sy / 2, cy + sy / 2
            x0, x1 = cx - sx / 2, cx + sx / 2
            ycuts = {y0, y1}
            # The qi side outline and a directional ear mouth both change
            # the available stock as the bridge crosses local Y.  Partition
            # at every exact boundary so each cell has one linear lower face
            # and one constant upper limit.
            for _sx_at_z, sy_at_z in sizes:
                half_y = sy_at_z / 2
                for edge in (-half_y, half_y):
                    if y0 + 1e-9 < edge < y1 - 1e-9:
                        ycuts.add(edge)
            if not self.cross_notch and self.slot_axis == "x":
                for edge in (-self.notch_w / 2, self.notch_w / 2):
                    if y0 + 1e-9 < edge < y1 - 1e-9:
                        ycuts.add(edge)
            ycuts |= {value for value in cuts(1, y0, y1)
                      if y0 + 1e-9 < value < y1 - 1e-9}
            for hcx, hcy, hsx, hsy in self.vertical_channels:
                # The bridge intentionally restores material inside its own
                # ang passage.  Smaller later channels (notably the two
                # angshuan pin holes) must still pass through it.
                owns_passage = hcx - hsx / 2 <= x0 + 1e-9 and \
                    hcx + hsx / 2 >= x1 - 1e-9 and \
                    hcy - hsy / 2 <= y0 + 1e-9 and \
                    hcy + hsy / 2 >= y1 - 1e-9
                if owns_passage:
                    continue
                for edge in (hcy - hsy / 2, hcy + hsy / 2):
                    if y0 + 1e-9 < edge < y1 - 1e-9:
                        ycuts.add(edge)

            for ya, yb in zip(sorted(ycuts), sorted(ycuts)[1:]):
                ym = (ya + yb) / 2
                holes = []
                for hcx, hcy, hsx, hsy in self.vertical_channels:
                    owns_passage = hcx - hsx / 2 <= x0 + 1e-9 and \
                        hcx + hsx / 2 >= x1 - 1e-9 and \
                        hcy - hsy / 2 <= y0 + 1e-9 and \
                        hcy + hsy / 2 >= y1 - 1e-9
                    if owns_passage or abs(ym - hcy) >= hsy / 2 - 1e-9:
                        continue
                    holes.append((hcx - hsx / 2, hcx + hsx / 2))
                za = zc + slope_y * (ya - cy)
                zb = zc + slope_y * (yb - cy)
                profile = [
                    (ya, za), (yb, zb),
                    (yb, zb + thickness), (ya, za + thickness),
                ]
                # At an end station the ang face can enter or leave the dou's
                # qi+ping core part-way across its width.  Clip the prescribed
                # two-fen band to the existing stock instead of rejecting it
                # or extending invented material beyond the dou.
                def qi_floor(y):
                    target = abs(y)
                    halves = [size[1] / 2 for size in sizes]
                    if target <= halves[0] + 1e-9:
                        return 0.0
                    for index, (left, right) in enumerate(
                            zip(halves, halves[1:])):
                        if target <= max(left, right) + 1e-9:
                            q = 0.0 if abs(right - left) <= 1e-12 else \
                                (target - left) / (right - left)
                            return self.qi_h * (index + q) / n
                    return self.qi_h

                floor_a, floor_b = qi_floor(ya), qi_floor(yb)
                floor_row = (
                    0.0, (ya + yb) / 2, 0.0, yb - ya,
                    (floor_a + floor_b) / 2,
                    0.0 if yb <= ya + 1e-12 else
                    (floor_b - floor_a) / (yb - ya),
                )
                profile = clip_above_relief(profile, floor_row)
                ear_stock = not self.cross_notch and \
                    self.slot_axis == "x" and \
                    abs(ym) > self.notch_w / 2 + 1e-9
                stock_top = self.height if ear_stock else self.seat_z
                profile = clip_z_band(profile, stock_top, False)
                if len(profile) < 3:
                    continue
                xcuts = {x0, x1}
                for rcx, rcy, rsx, rsy, _rzc, _rslope in [
                        *self.bottom_reliefs, *self.top_reliefs]:
                    if abs(ym - rcy) >= rsy / 2 - 1e-9:
                        continue
                    for edge in (rcx - rsx / 2, rcx + rsx / 2):
                        if x0 + 1e-9 < edge < x1 - 1e-9:
                            xcuts.add(edge)
                xsegments = []
                for solid_a, solid_b in solid_intervals(x0, x1, holes):
                    points = sorted({solid_a, solid_b, *(
                        value for value in xcuts
                        if solid_a < value < solid_b
                    )})
                    xsegments.extend(zip(points, points[1:]))
                for xa, xb in xsegments:
                    cell_profile = list(profile)
                    row = relief_at((xa + xb) / 2, ym)
                    if row is not None:
                        # A later Shuai/ang relief must also cut the restored
                        # reciprocal bridge.  Applying the active envelope
                        # here prevents construction order from refilling an
                        # already manufactured passage.
                        cell_profile = clip_above_relief(cell_profile, row)
                    ceiling = ceiling_at((xa + xb) / 2, ym)
                    if ceiling is not None:
                        cell_profile = clip_below_relief(
                            cell_profile, ceiling,
                        )
                    if len(cell_profile) < 3:
                        continue
                    # The bridge/channel walls are the same manufactured
                    # plane.  A microscopic buried stitch into the surviving
                    # side stock makes that shared face topologically
                    # unambiguous to both the analytic island graph and the
                    # render CSG, without changing the dou's exterior or any
                    # source dimension.  Never extend across a smaller pin
                    # hole partition.
                    if abs(xa - x0) <= 1e-9:
                        xa = max(-l / 2, xa - BRIDGE_STITCH)
                    if abs(xb - x1) <= 1e-9:
                        xb = min(l / 2, xb + BRIDGE_STITCH)
                    m.add_prism_yz(cell_profile, xa, xb)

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
            # A 骑昂交互斗's diagonal underside is generated as one bounded
            # ``bottom_reliefs`` face before the qi/ping/ear cells are made.
            # Do not refill its centre here: the former extra prism created a
            # tunnel-like block which the plate does not show and which could
            # interpenetrate the ang even after the final Boolean audit.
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
        # The component is modeled with its local axes swapped and installed
        # at rz=90.  That lets the general exact oblique-relief kernel express
        # the radial (world-X) riding face while preserving the canonical
        # world envelope 18×16 and bottom 14×12.
        face_l=16, face_w=18, canonical_face=(18, 16),
        cross_notch=True, riding_ang=True,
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
        "(corridor along local Y, perpendicular to its long face). [ref §2]",
        source_ids=("YZF-J4-DOU",), face_l=16, face_w=14, slot_axis="y",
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
