"""Song 栱 arms with source-driven seats, eyes, rebates and juansha.

A foot-cai gong is not a 21-fen rectangular plank.  Its dou seats remain
15 fen high; the six-fen qi survives only as an eight-fen spine across the
gong-eye bands and crossing cores.  That distinction is essential to final
fit: placing a dou on a 21-fen bounding block creates the false tower and
clipping that motivated the strict rebuild.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..component import Component
from ..mesh import Mesh, solid_intervals
from ..units import CAI_H, CAI_W, ZUCAI_H

PETAL_DROP = 9.0


@dataclass
class Gong(Component):
    length: float = 62.0
    height: float = CAI_H
    width: float = CAI_W
    tail: float = 5.0
    center_notch: str | None = None
    center_notch_w: float = 8.0
    center_notch_depth: float = 10.0
    notch_x: float = 0.0
    notches: list = field(default_factory=list)
    petals: int = 4
    petal_run: float = 14.0
    petal_drop: float = PETAL_DROP
    # Some named asymmetric members retain juansha at only one stock end.
    # The ordinary five gong types use ``both``; the eight-puzuo fourth
    # inner chao has only its 25-fen inner tail carved this way.
    petal_sides: str = "both"
    seats: bool = True
    seat_half: float = 5.0
    # Source-driven shuaitou head profile(s).  A five-value row is
    # (start_x, end_x, ridge_drop, platform_run, platform_drop).
    # The legacy two-value (start_x, constant_drop) form stays readable.
    beak: tuple | list[tuple] | None = None
    eyes: bool = True
    eye_depth: float = 3.0
    center_seat_half: float = 6.0
    seat_centers: list[float] | None = None
    ziyin: bool = False
    ziyin_depth: float = 1.0
    ziyin_band: float = 10.0
    # (x, "top"|"bottom", size_x, size_y, depth).  Used only for the
    # plate-attested hidden pins of anqi; the fit compiler supplies them.
    mortises: list = field(default_factory=list)
    # Through-voids made by the assembly fit compiler:
    # (local-x centre, width, local-z bottom, local-z top).
    slots: list = field(default_factory=list)
    # Reciprocal ang mouths across an orthogonal gong.  Each row is
    # (local-x centre, along-stock width, "bottom"|"top", local-y0,
    #  local-y1, local-z@y0, local-z@y1).  The bounded Y interval is
    # essential where a level bearing pad creates a kink in the ang's
    # underside: one diagonal across the whole gong would either overlap
    # the ang or leave only line contact.  Legacy five-value rows spanning
    # the complete width remain readable for serialized models.
    ang_fits: list[tuple] = field(default_factory=list)
    # Worked underside controls for 放过昂身 and other plate-attested
    # sloping clearances.  Values are local (x, minimum-z).
    fit_bottom_controls: list[tuple[float, float]] = field(default_factory=list)
    # Bounded worked intervals (x0, x1, z0, z1).  Unlike a single global
    # control polyline these can represent the vertical shoulder at an ang
    # end without interpolating a phantom cut across the clear stock beyond.
    fit_bottom_spans: list[tuple[float, float, float, float]] = field(default_factory=list)
    # Worked upper envelope, expressed as local (x, maximum-z) controls.
    # This is used by the documented 八铺作第四抄内华栱 whose outer portion
    # follows the underside of the first ang for a 78-fen sloping length.
    fit_top_controls: list[tuple[float, float]] = field(default_factory=list)
    # Face-bounded upper worked intervals, analogous to
    # ``fit_bottom_spans``.  They let the inner half of a split shuaitou stay
    # below a rising ang without extending that cut through otherwise full
    # stock at either end.
    fit_top_spans: list[tuple[float, float, float, float]] = field(default_factory=list)
    # Complete worked side-profile segments for members whose surviving
    # timber follows an ang rather than a horizontal rectangular stock.
    # Rows are (x0, x1, bottom@x0, bottom@x1, top@x0, top@x1), all local.
    # When present they are the physical solid, not a cosmetic clipping
    # mask.  The two split 耍头 pieces use this representation: juan 17
    # requires them to follow the upper/lower ang trends, and the juan 30
    # plate depicts head-anchored wedges instead of wall-to-head blocks.
    solid_profile_spans: list[
        tuple[float, float, float, float, float, float]
    ] = field(default_factory=list)
    vertical_channels: list[tuple[float, float, float, float]] = field(default_factory=list)
    # True when the member's surviving profile and mouths come directly from
    # a named source rule/plate control grid.  Assembly collision passes may
    # validate this geometry but must never mutate it to make a clash vanish.
    source_profile_locked: bool = False

    def __post_init__(self) -> None:
        self.dims_fen = {
            "length": self.length,
            "height": self.height,
            "width": self.width,
            "tail": self.tail,
            "center_notch": [self.center_notch, self.center_notch_w,
                             self.center_notch_depth, self.notch_x],
            "notches": self.notches,
            "juansha": [self.petals, self.petal_run, self.petal_drop],
            "gong_eye": [self.eyes, self.eye_depth, self.center_seat_half],
            "seat_centers": self.effective_seat_centers(),
            "ziyin": [self.ziyin, self.ziyin_depth, self.ziyin_band],
            "mortises": self.mortises,
            "slots": self.slots,
            "ang_fits": self.ang_fits,
            "fit_bottom_controls": self.fit_bottom_controls,
            "fit_bottom_spans": self.fit_bottom_spans,
            "fit_top_controls": self.fit_top_controls,
            "fit_top_spans": self.fit_top_spans,
            "solid_profile_spans": self.solid_profile_spans,
            "petal_sides": self.petal_sides,
            "vertical_channels": self.vertical_channels,
            "beak": self.beak,
            "source_profile_locked": self.source_profile_locked,
        }

    def _beak_profiles(self) -> tuple[tuple[float, ...], ...]:
        if not self.beak:
            return ()
        value = self.beak
        if isinstance(value[0], (int, float)):
            return (tuple(float(q) for q in value),)  # type: ignore[arg-type]
        return tuple(tuple(float(q) for q in row) for row in value)  # type: ignore[union-attr]

    def _beak_breaks(self) -> set[float]:
        points: set[float] = set()
        for row in self._beak_profiles():
            points.add(row[0])
            if len(row) >= 3:
                start, end = row[:2]
                points.add(end)
                if len(row) >= 5 and row[3] > 0:
                    points.add(end - math.copysign(min(row[3], abs(end - start)),
                                                   end - start))
        return points

    def _beak_drop(self, x: float) -> float:
        drops: list[float] = []
        for row in self._beak_profiles():
            if len(row) == 2:
                drops.append(row[1] if x > row[0] else 0.0)
                continue
            start, end, drop = row[:3]
            span = end - start
            if abs(span) <= 1e-12:
                continue
            q = (x - start) / span
            if q <= 0:
                drops.append(0.0)
                continue
            q = min(1.0, q)
            value = drop * q
            if len(row) >= 5 and row[3] > 0:
                run, extra = min(row[3], abs(span)), row[4]
                travelled = min(abs(span), abs(x - start))
                value += extra * max(0.0, min(1.0,
                    (travelled - (abs(span) - run)) / run))
            drops.append(value)
        return max(drops, default=0.0)

    def seat_x(self) -> float:
        return self.length / 2 - self.tail

    def effective_seat_centers(self) -> list[float]:
        if self.seat_centers is not None:
            return sorted(float(x) for x in self.seat_centers)
        if not self.seats:
            return []
        s = self.seat_x()
        return [-s, 0.0, s]

    def _all_notches(self) -> list:
        out = list(self.notches)
        if self.center_notch:
            out.append((self.notch_x, self.center_notch,
                        self.center_notch_w, self.center_notch_depth))
        return out

    def _bottom_controls(self) -> list[tuple[float, float]]:
        """Triangular-number petal controls reconstructed from the plate."""

        if not self.petals or self.petal_run <= 0 or self.petal_drop <= 0:
            return [(-self.length / 2, 0.0), (self.length / 2, 0.0)]
        n = self.petals
        den = n * (n + 1)
        left: list[tuple[float, float]] = []
        for k in range(n + 1):
            along = self.petal_run * k * (k + 1) / den
            rise = self.petal_drop * (n - k) * (n - k + 1) / den
            left.append((-self.length / 2 + along, rise))
        right = [(-x, z) for x, z in reversed(left)]
        if self.petal_sides == "left":
            return left + [(self.length / 2, 0.0)]
        if self.petal_sides == "right":
            return [(-self.length / 2, 0.0)] + right
        if self.petal_sides == "none":
            return [(-self.length / 2, 0.0), (self.length / 2, 0.0)]
        if self.petal_sides != "both":
            raise ValueError(f"unknown petal_sides: {self.petal_sides!r}")
        return left[:-1] + [(left[-1][0], 0.0), (right[0][0], 0.0)] + right[1:]

    @staticmethod
    def _linear(controls: list[tuple[float, float]], x: float) -> float:
        for (x0, y0), (x1, y1) in zip(controls, controls[1:]):
            if x <= x1 + 1e-9:
                if abs(x1 - x0) < 1e-9:
                    return max(y0, y1)
                t = max(0.0, min(1.0, (x - x0) / (x1 - x0)))
                return y0 + (y1 - y0) * t
        return controls[-1][1]

    def _eye_intervals(self) -> list[tuple[float, float]]:
        centers = self.effective_seat_centers()
        out: list[tuple[float, float]] = []
        for left, right in zip(centers, centers[1:]):
            a, b = left + self.seat_half, right - self.seat_half
            if b > a:
                out.append((a, b))
        return out

    def _outer_eye_top(self, x: float, body_h: float) -> float:
        if not self.eyes:
            return body_h
        r = self.eye_depth
        for a, b in self._eye_intervals():
            if a - 1e-9 <= x <= b + 1e-9:
                d = min(x - a, b - x)
                if d >= r:
                    return body_h - r
                d = max(0.0, d)
                return body_h - math.sqrt(max(0.0, r * r - (d - r) ** 2))
        return body_h

    def _notch_state(self, x: float) -> tuple[float, float, bool]:
        bottom, ceiling, rebate = 0.0, self.height, False
        for nx, kind, width, depth in self._all_notches():
            if abs(x - nx) <= width / 2 + 1e-9:
                if kind == "bottom":
                    bottom = max(bottom, depth)
                else:
                    ceiling = min(ceiling, self.height - depth)
            if self.ziyin and kind == "bottom" and \
                    abs(x - nx) <= self.ziyin_band / 2 + 1e-9:
                rebate = True
        return bottom, ceiling, rebate

    def _fit_bottom(self, x: float) -> float:
        values: list[float] = []
        controls = sorted(self.fit_bottom_controls)
        if controls and controls[0][0] <= x <= controls[-1][0]:
            values.append(self._linear(controls, x))
        for x0, x1, z0, z1 in self.fit_bottom_spans:
            if x0 - 1e-9 <= x <= x1 + 1e-9:
                q = 0.0 if abs(x1 - x0) < 1e-12 else \
                    max(0.0, min(1.0, (x - x0) / (x1 - x0)))
                values.append(z0 + (z1 - z0) * q)
        return max(values, default=0.0)

    def _fit_top(self, x: float) -> float:
        values: list[float] = []
        controls = sorted(self.fit_top_controls)
        if controls and controls[0][0] <= x <= controls[-1][0]:
            values.append(self._linear(controls, x))
        for x0, x1, z0, z1 in self.fit_top_spans:
            if x0 - 1e-9 <= x <= x1 + 1e-9:
                q = 0.0 if abs(x1 - x0) < 1e-12 else \
                    max(0.0, min(1.0, (x - x0) / (x1 - x0)))
                values.append(z0 + (z1 - z0) * q)
        return min(values, default=self.height)

    @staticmethod
    def _add_slab(mesh: Mesh, x0: float, x1: float, y0: float, y1: float,
                  b0: float, b1: float, t0: float, t1: float) -> None:
        if min(t0 - b0, t1 - b1) <= 1e-9 or y1 <= y0 + 1e-9:
            return
        if abs(b0 - b1) < 1e-9 and abs(t0 - t1) < 1e-9:
            mesh.add_box((x1 - x0, y1 - y0, t0 - b0), (x0, y0, b0))
        else:
            mesh.add_prism_xz([(x0, b0), (x1, b1), (x1, t1), (x0, t0)], y0, y1)

    @classmethod
    def _add_slab_with_slots(
        cls, mesh: Mesh, x0: float, x1: float, y0: float, y1: float,
        b0: float, b1: float, t0: float, t1: float,
        slots: list[tuple[float, float]],
        channels: list[tuple[float, float]] | None = None,
    ) -> None:
        """Add a slab minus full-width vertical slot intervals."""

        channels = channels or []
        if not slots:
            for sy0, sy1 in solid_intervals(y0, y1, channels):
                cls._add_slab(mesh, x0, x1, sy0, sy1, b0, b1, t0, t1)
            return
        cuts = {min(b0, b1), max(t0, t1)}
        for z0, z1 in slots:
            cuts |= {max(min(b0, b1), z0), min(max(t0, t1), z1)}
        zs = sorted(cuts)
        for za, zb in zip(zs, zs[1:]):
            if zb <= za + 1e-9:
                continue
            mid = (za + zb) / 2
            if any(z0 < mid < z1 for z0, z1 in slots):
                continue
            for sy0, sy1 in solid_intervals(y0, y1, channels):
                cls._add_slab(
                    mesh, x0, x1, sy0, sy1,
                    max(b0, za), max(b1, za), min(t0, zb), min(t1, zb),
                )

    def _build_solid_profile(self) -> Mesh:
        """Build an explicit worked X-Z timber profile.

        Ordinary gong mouths are measured from a horizontal stock face.
        A split 耍头 is different: its stock is worked to an ang slope first,
        so a five-fen bottom mouth is five fen *from that worked underside*.
        Applying it as an absolute Z=5 cut is the topology bug which severed
        the eight-puzuo inner member.  This builder keeps those operations in
        their physical order and emits the same analytic prisms used by the
        strict verifier.
        """

        m = Mesh(self.type_name)
        spans = sorted(self.solid_profile_spans)
        cuts = {value for row in spans for value in row[:2]}
        notches = self._all_notches()
        for nx, _side, width, _depth in notches:
            cuts |= {nx - width / 2, nx + width / 2}
            if self.ziyin:
                cuts |= {nx - self.ziyin_band / 2,
                         nx + self.ziyin_band / 2}
        for cx, _cy, sx, _sy in self.vertical_channels:
            cuts |= {cx - sx / 2, cx + sx / 2}
        cuts |= {x for x, _z in self.fit_bottom_controls}
        cuts |= {value for row in self.fit_bottom_spans
                 for value in row[:2]}
        cuts |= {x for x, _z in self.fit_top_controls}
        cuts |= {value for row in self.fit_top_spans
                 for value in row[:2]}
        cuts |= self._beak_breaks()

        def value(row, index0: int, index1: int, x: float) -> float:
            x0, x1 = row[:2]
            q = 0.0 if abs(x1 - x0) < 1e-12 else \
                max(0.0, min(1.0, (x - x0) / (x1 - x0)))
            return row[index0] + (row[index1] - row[index0]) * q

        xs = sorted(cuts)
        for x0, x1 in zip(xs, xs[1:]):
            if x1 <= x0 + 1e-9:
                continue
            mid = (x0 + x1) / 2
            active = [row for row in spans
                      if row[0] - 1e-8 < mid < row[1] + 1e-8]
            if not active:
                continue
            # The compiler emits disjoint segments.  max/min also makes the
            # representation safe if two adjacent source faces overlap at a
            # numerical boundary.
            b0 = max(value(row, 2, 3, x0) for row in active)
            b1 = max(value(row, 2, 3, x1) for row in active)
            t0 = min(value(row, 4, 5, x0) for row in active)
            t1 = min(value(row, 4, 5, x1) for row in active)

            # A complete worked profile is the stock, but later reciprocal
            # nodes can still impose an absolute floor/ceiling on a bounded
            # interval.  This is deliberately different from a mouth depth:
            # the latter is measured from the already-worked face, whereas
            # a dou top remains a level assembly datum.  Do not call the
            # legacy helpers here because their default 0/H values would
            # incorrectly clamp legitimate negative local coordinates in a
            # sloping split-shuaitou profile.
            def bottom_fit(x: float) -> float | None:
                values: list[float] = []
                controls = sorted(self.fit_bottom_controls)
                if controls and controls[0][0] <= x <= controls[-1][0]:
                    values.append(self._linear(controls, x))
                for xa, xb, za, zb in self.fit_bottom_spans:
                    if xa - 1e-9 <= x <= xb + 1e-9:
                        q = 0.0 if abs(xb - xa) < 1e-12 else \
                            max(0.0, min(1.0, (x - xa) / (xb - xa)))
                        values.append(za + (zb - za) * q)
                return max(values) if values else None

            def top_fit(x: float) -> float | None:
                values: list[float] = []
                controls = sorted(self.fit_top_controls)
                if controls and controls[0][0] <= x <= controls[-1][0]:
                    values.append(self._linear(controls, x))
                for xa, xb, za, zb in self.fit_top_spans:
                    if xa - 1e-9 <= x <= xb + 1e-9:
                        q = 0.0 if abs(xb - xa) < 1e-12 else \
                            max(0.0, min(1.0, (x - xa) / (xb - xa)))
                        values.append(za + (zb - za) * q)
                return min(values) if values else None

            fb0, fb1 = bottom_fit(x0), bottom_fit(x1)
            ft0, ft1 = top_fit(x0), top_fit(x1)
            if fb0 is not None:
                b0 = max(b0, fb0)
            if fb1 is not None:
                b1 = max(b1, fb1)
            if ft0 is not None:
                t0 = min(t0, ft0)
            if ft1 is not None:
                t1 = min(t1, ft1)

            bottom_depth = max((depth for nx, side, width, depth in notches
                                if side == "bottom" and
                                abs(mid - nx) < width / 2), default=0.0)
            top_depth = max((depth for nx, side, width, depth in notches
                             if side == "top" and
                             abs(mid - nx) < width / 2), default=0.0)
            b0 += bottom_depth
            b1 += bottom_depth
            t0 -= top_depth
            t1 -= top_depth
            t0 = max(b0, t0 - self._beak_drop(x0))
            t1 = max(b1, t1 - self._beak_drop(x1))
            if max(t0 - b0, t1 - b1) <= 1e-9:
                continue

            rebate = self.ziyin and any(
                side == "bottom" and
                abs(mid - nx) < self.ziyin_band / 2
                for nx, side, _width, _depth in notches
            )
            half_width = self.width / 2 - (self.ziyin_depth if rebate else 0.0)
            channels = [(cy - sy / 2, cy + sy / 2)
                        for cx, cy, sx, sy in self.vertical_channels
                        if abs(mid - cx) < sx / 2]
            for y0, y1 in solid_intervals(-half_width, half_width, channels):
                polygon = [(x0, b0), (x1, b1), (x1, t1), (x0, t0)]
                clean: list[tuple[float, float]] = []
                for point in polygon:
                    if not clean or abs(clean[-1][0] - point[0]) > 1e-9 or \
                            abs(clean[-1][1] - point[1]) > 1e-9:
                        clean.append(point)
                if len(clean) > 1 and \
                        abs(clean[0][0] - clean[-1][0]) < 1e-9 and \
                        abs(clean[0][1] - clean[-1][1]) < 1e-9:
                    clean.pop()
                if len(clean) >= 3:
                    m.add_prism_xz(clean, y0, y1)
        return m

    def build(self) -> Mesh:
        if self.solid_profile_spans:
            return self._build_solid_profile()
        m = Mesh(self.type_name)
        L, H, W = self.length, self.height, self.width
        body_h = H if not self.eyes else min(H, CAI_H)
        controls = self._bottom_controls()
        notches = self._all_notches()
        pts = {-L / 2, L / 2, *(x for x, _ in controls)}
        for center in self.effective_seat_centers():
            pts |= {center - self.seat_half, center + self.seat_half}
        if self.eyes:
            r = self.eye_depth
            offsets = (0.0, r * (1 - math.cos(math.pi / 6)),
                       r * (1 - math.cos(math.pi / 3)), r)
            for a, b in self._eye_intervals():
                for d in offsets:
                    pts |= {a + d, b - d}
        for nx, kind, w, _depth in notches:
            pts |= {nx - w / 2, nx + w / 2}
            if self.ziyin and kind == "bottom":
                pts |= {nx - self.ziyin_band / 2, nx + self.ziyin_band / 2}
        for mx, _side, sx, _sy, _depth in self.mortises:
            pts |= {mx - sx / 2, mx + sx / 2}
        for sx, sw, _z0, _z1 in self.slots:
            pts |= {sx - sw / 2, sx + sw / 2}
        for row in self.ang_fits:
            pts |= {row[0] - row[1] / 2, row[0] + row[1] / 2}
        for cx, _cy, sx, _sy in self.vertical_channels:
            pts |= {cx - sx / 2, cx + sx / 2}
        pts |= {x for x, _z in self.fit_bottom_controls}
        for x0, x1, _z0, _z1 in self.fit_bottom_spans:
            pts |= {x0, x1}
        pts |= {x for x, _z in self.fit_top_controls}
        for x0, x1, _z0, _z1 in self.fit_top_spans:
            pts |= {x0, x1}
        pts |= self._beak_breaks()

        qi_spans: list[tuple[float, float]] = []
        if H > body_h + 1e-9 and self.eyes:
            for a, b in self._eye_intervals():
                if b - a > 6:
                    # The qi withdraws to the full 18-fen head-dou face,
                    # three fen beyond the six-fen nominal seat shoulder.
                    qi_spans.append((a + 3, b - 3))
            for nx, kind, _w, _d in notches:
                if kind == "bottom":
                    qi_spans.append((nx - self.ziyin_band / 2,
                                     nx + self.ziyin_band / 2))
            for a, b in qi_spans:
                pts |= {a, b}

        xs = sorted({x for x in pts if -L / 2 < x < L / 2} | {-L / 2, L / 2})
        core_half = max(0.0, W / 2 - self.ziyin_depth) if self.eyes else W / 2
        for x0, x1 in zip(xs, xs[1:]):
            xc = (x0 + x1) / 2
            cb0, cb1 = self._linear(controls, x0), self._linear(controls, x1)
            notch_b, ceiling, rebate = self._notch_state(xc)
            b0 = max(cb0, notch_b, self._fit_bottom(x0))
            b1 = max(cb1, notch_b, self._fit_bottom(x1))
            core_t0 = min(body_h, ceiling, self._fit_top(x0))
            core_t1 = min(body_h, ceiling, self._fit_top(x1))
            side_t0 = min(self._outer_eye_top(x0, body_h), ceiling,
                          self._fit_top(x0))
            side_t1 = min(self._outer_eye_top(x1, body_h), ceiling,
                          self._fit_top(x1))
            core_t0 = max(b0, core_t0 - self._beak_drop(x0))
            core_t1 = max(b1, core_t1 - self._beak_drop(x1))
            side_t0 = max(b0, side_t0 - self._beak_drop(x0))
            side_t1 = max(b1, side_t1 - self._beak_drop(x1))

            width_core = W - 2 * self.ziyin_depth if (self.eyes or rebate) else W
            cy0, cy1 = -width_core / 2, width_core / 2
            active = [row for row in self.mortises if abs(xc - row[0]) < row[2] / 2]
            active_slots = [(row[2], row[3]) for row in self.slots
                            if abs(xc - row[0]) < row[1] / 2]
            active_ang_fits = [row for row in self.ang_fits
                               if abs(xc - row[0]) < row[1] / 2]
            active_channels = [(row[1] - row[3] / 2,
                                row[1] + row[3] / 2)
                               for row in self.vertical_channels
                               if abs(xc - row[0]) < row[2] / 2]
            if active_ang_fits:
                if active or active_slots or self.eyes:
                    raise ValueError(
                        f"{self.type_name}: ang fit must replace, not stack with, "
                        "a pin mortise, through slot, or gong-eye profile"
                    )
                if max(abs(b0 - b1), abs(core_t0 - core_t1)) > 1e-7:
                    raise ValueError(
                        f"{self.type_name}: ang fit band crosses a longitudinal "
                        "profile break; split the band before compiling it"
                    )
                def span(row) -> tuple[float, float]:
                    return (-W / 2, W / 2) if len(row) == 5 else \
                        (float(row[3]), float(row[4]))

                def face(row, y: float) -> float:
                    if len(row) == 5:
                        y0, y1, za, zb = -W / 2, W / 2, row[3], row[4]
                    else:
                        y0, y1, za, zb = row[3], row[4], row[5], row[6]
                    q = (y - y0) / (y1 - y0) if y1 > y0 + 1e-12 else 0.5
                    return za + (zb - za) * q

                if any(row[2] not in {"bottom", "top"}
                       for row in active_ang_fits):
                    raise ValueError("unknown ang-fit side")
                # Multiple stacked angs can cross the same wall-line timber.
                # The surviving solid is bounded by the upper envelope of
                # every bottom fit and lower envelope of every top fit.
                # Insert all line intersections so max/min remain exactly
                # linear in every emitted Y-Z prism.
                for sy0, sy1 in solid_intervals(cy0, cy1, active_channels):
                    ycuts = {sy0, sy1}
                    for row in active_ang_fits:
                        ya, yb = span(row)
                        if sy0 < ya < sy1:
                            ycuts.add(ya)
                        if sy0 < yb < sy1:
                            ycuts.add(yb)
                    funcs = [(None, b0, sy0, sy1),
                             (None, core_t0, sy0, sy1)]
                    funcs += [(row, None, *span(row))
                              for row in active_ang_fits]
                    for i, (ra, ca, aya, ayb) in enumerate(funcs):
                        for rb, cb, bya, byb in funcs[i + 1:]:
                            ya, yb = max(sy0, aya, bya), min(sy1, ayb, byb)
                            if yb <= ya + 1e-12:
                                continue
                            a0 = ca if ra is None else face(ra, ya)
                            a1 = ca if ra is None else face(ra, yb)
                            b_0 = cb if rb is None else face(rb, ya)
                            b_1 = cb if rb is None else face(rb, yb)
                            d0, d1 = a0 - b_0, a1 - b_1
                            if d0 * d1 < -1e-12:
                                ycuts.add(ya + (yb - ya) * (-d0) / (d1 - d0))
                    ys = sorted({min(sy1, max(sy0, y)) for y in ycuts
                                 if sy0 - 1e-9 <= y <= sy1 + 1e-9})
                    for y0, y1 in zip(ys, ys[1:]):
                        if y1 - y0 <= 1e-9:
                            continue
                        ym = (y0 + y1) / 2
                        rows = [row for row in active_ang_fits
                                if span(row)[0] - 1e-9 < ym <
                                span(row)[1] + 1e-9]
                        lo0 = max([b0, *(face(row, y0)
                                       for row in rows
                                       if row[2] == "bottom")])
                        lo1 = max([b0, *(face(row, y1)
                                       for row in rows
                                       if row[2] == "bottom")])
                        hi0 = min([core_t0, *(face(row, y0)
                                            for row in rows
                                            if row[2] == "top")])
                        hi1 = min([core_t0, *(face(row, y1)
                                            for row in rows
                                            if row[2] == "top")])
                        if min(hi0 - lo0, hi1 - lo1) > 1e-9:
                            m.add_prism_yz(
                                [(y0, lo0), (y1, lo1),
                                 (y1, hi1), (y0, hi0)], x0, x1,
                            )
            elif not active:
                self._add_slab_with_slots(
                    m, x0, x1, cy0, cy1, b0, b1, core_t0, core_t1,
                    active_slots, active_channels,
                )
            else:
                # Pin mortises are rectangular, central and occur only in a
                # flat gong band.  Multiple coincident definitions take the
                # deepest cut, preserving an exact void for the pin solid.
                sy = max(row[3] for row in active)
                hy0, hy1 = -sy / 2, sy / 2
                top_d = max((row[4] for row in active if row[1] == "top"), default=0.0)
                bot_d = max((row[4] for row in active if row[1] == "bottom"), default=0.0)
                lower0, lower1 = b0 + bot_d, b1 + bot_d
                upper0, upper1 = core_t0 - top_d, core_t1 - top_d
                self._add_slab_with_slots(
                    m, x0, x1, cy0, cy1,
                    lower0, lower1, upper0, upper1,
                    active_slots, active_channels,
                )
                for y0, y1 in ((cy0, hy0), (hy1, cy1)):
                    self._add_slab_with_slots(
                        m, x0, x1, y0, y1, b0, b1, core_t0, core_t1,
                        active_slots, active_channels,
                    )

            if self.eyes and not rebate:
                for y0, y1 in ((-W / 2, -core_half), (core_half, W / 2)):
                    self._add_slab_with_slots(
                        m, x0, x1, y0, y1, b0, b1,
                        max(b0, side_t0), max(b1, side_t1), active_slots,
                        active_channels,
                    )

        for a, b in qi_spans:
            qpts = {a, b}
            for nx, _kind, nw, _depth in notches:
                qpts |= {max(a, nx - nw / 2), min(b, nx + nw / 2)}
            for sx, sw, _z0, _z1 in self.slots:
                qpts |= {max(a, sx - sw / 2), min(b, sx + sw / 2)}
            for cx, _cy, sx, _sy in self.vertical_channels:
                qpts |= {max(a, cx - sx / 2), min(b, cx + sx / 2)}
            qxs = sorted(x for x in qpts if a <= x <= b)
            for x0, x1 in zip(qxs, qxs[1:]):
                xc = (x0 + x1) / 2
                active_slots = [(row[2], row[3]) for row in self.slots
                                if abs(xc - row[0]) < row[1] / 2]
                active_channels = [(row[1] - row[3] / 2,
                                    row[1] + row[3] / 2)
                                   for row in self.vertical_channels
                                   if abs(xc - row[0]) < row[2] / 2]
                _nb, ceiling, _rebate = self._notch_state(xc)
                qt0 = min(H, ceiling, self._fit_top(x0))
                qt1 = min(H, ceiling, self._fit_top(x1))
                self._add_slab_with_slots(
                    m, x0, x1, -core_half, core_half,
                    body_h, body_h, qt0, qt1,
                    active_slots, active_channels,
                )
        return m


def huagong() -> Gong:
    return Gong(
        "huagong", "华栱",
        "Foot-cai projecting gong: 72×10, 足材 21 high, bottom mouth "
        "深5 广20 for the cross half-lap. [ref §3]",
        source_ids=("YZF-J4-GONG", "YZF-J4-JOINERY"),
        length=72, height=ZUCAI_H, tail=6, seat_half=6,
        center_notch="bottom", center_notch_w=20,
        center_notch_depth=5, seats=False, eyes=False, petals=0,
    )


def dancai_huagong() -> Gong:
    return Gong(
        "huagong", "单材华栱",
        "Common external-eave intermediate-set huagong. Juan 17 explicitly "
        "specifies 单材; omitted by four-puzuo insert-ang work. [ref §3/§8]",
        source_ids=("YZF-J4-GONG", "YZF-J17-INVENTORY"),
        length=72, height=CAI_H, tail=6, seat_half=6,
        center_notch="bottom", center_notch_w=20,
        center_notch_depth=5, seats=False, eyes=False, petals=0,
    )


def huatouzi_huagong() -> Gong:
    return Gong(
        "huatouzi_huagong", "外华头子内华栱",
        "One worked timber whose outer head bears the ang as 华头子 and "
        "whose inner end continues as 华栱; Juan 17 counts one in every "
        "4–8-puzuo external-eave set. [ref §4/§8]",
        source_ids=("YZF-J4-ANG", "YZF-J17-INVENTORY", "YZF-PLATE-05-07"),
        evidence="plate-derived", length=102, height=ZUCAI_H, tail=6,
        seat_half=6, center_notch=None, seats=False, eyes=False, petals=0,
    )


def fourth_inner_huagong() -> Gong:
    """八铺作第四抄内华栱, parametrically fitted by the assembly compiler.

    Juan 17 names this as a distinct stock and prescribes an outer portion
    following the ang/chuan slope for 78 fen.  Its length and worked upper
    controls therefore come from the selected ang slope at assembly time.
    """

    return Gong(
        "fourth_inner_huagong", "第四抄内华栱",
        "Eight-puzuo fourth inner chao: a 25-fen inner gong tail whose "
        "outer continuation follows the first ang underside for 78 fen. "
        "[ref §8]",
        source_ids=("YZF-J17-INVENTORY", "YZF-PLATE-07-2", "YZF-J4-ANG"),
        evidence="plate-derived", inventory_type="huagong",
        length=100.0, height=ZUCAI_H, tail=5.0, center_notch=None,
        petals=4, petal_run=16.0, petal_sides="left", ziyin=True,
    )


def nidaogong() -> Gong:
    return Gong(
        "nidaogong", "泥道栱",
        "Central 62-fen gong, top mouth 10×10 (广 per the 随所用 fit "
        "rule, ref §3-note 2) and four-petal 14-fen juansha. [ref §3]",
        source_ids=("YZF-J4-GONG", "YZF-J4-JOINERY"),
        length=62, tail=5, center_notch="top", center_notch_w=10,
        center_notch_depth=10, seats=False, eyes=False, petals=0,
    )


def guazigong() -> Gong:
    return Gong(
        "guazigong", "瓜子栱",
        "Jump-head 62-fen gong, top mouth 10×10 and four-petal 16-fen "
        "juansha. [ref §3]",
        source_ids=("YZF-J4-GONG", "YZF-J4-JOINERY"),
        length=62, tail=5, center_notch="top", center_notch_w=10,
        center_notch_depth=10, seats=False, eyes=False, petals=0,
    )


def linggong() -> Gong:
    return Gong(
        "linggong", "令栱",
        "Terminal 72-fen gong, top mouth 10×10 and five-petal 20-fen "
        "juansha. [ref §3]",
        source_ids=("YZF-J4-GONG", "YZF-J4-JOINERY"),
        length=72, tail=6, center_notch="top", center_notch_w=10,
        center_notch_depth=10, seats=False, eyes=False, petals=0,
    )


def mangong() -> Gong:
    return Gong(
        "mangong", "慢栱",
        "Upper 92-fen gong, top mouth 10×10 and four-petal 12-fen "
        "juansha. [ref §3]",
        source_ids=("YZF-J4-GONG", "YZF-J4-JOINERY"),
        length=92, tail=5, center_notch="top", center_notch_w=10,
        center_notch_depth=10, seats=False, eyes=False, petals=0,
    )


GONG_TYPES = {
    "huagong": huagong,
    "dancai_huagong": dancai_huagong,
    "huatouzi_huagong": huatouzi_huagong,
    "fourth_inner_huagong": fourth_inner_huagong,
    "nidaogong": nidaogong,
    "guazigong": guazigong,
    "linggong": linggong,
    "mangong": mangong,
}
