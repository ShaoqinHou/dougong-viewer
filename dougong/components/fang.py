"""枋 (fang) ties, 替木 (timu) and 耍头 (shuaitou).

- 素方 (柱头方 / 罗汉方 / 算桯方): plain tie beam, section 一材 15×10 fen
  (inferred from the 材-counting clauses — REFERENCES.md §5). `notches`
  models the 绞口 cuts where transverse members pass through (随所用 clause);
  computed by the assembly, never guessed.
- 撩檐方: eave tie, double-height section ≈ 30×10 fen (YZF j.5).
- 替木: spreading timber on the outermost gong; 厚10, 高12 (上留8+下杀4 —
  the 四库本 reads 21, conflict documented in REFERENCES.md §6), length
  104 on 令栱 (96 单斗 / 126 重栱), end carving 3瓣 × 4分/瓣, drop 4.
- 耍头 (爵头): transverse head timber, 足材 21×10, crossing the outermost
  令栱; bottom notch as 华栱 (深5 广20); 自斗心出长25分, 随跳加长.
  Its documented 鹊台斜杀 (自上棱斜杀向下6分, from the 令栱's outer face to
  the tip) is modeled via `beak` — it is exactly what lets the 替木 sit
  flat on the 令栱. 龙牙口 remains unmodeled (text-only attestation).

Refs: REFERENCES.md §5–§6.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..component import Component
from ..mesh import Mesh, solid_intervals
from ..units import CAI_H, CAI_W, ZUCAI_H
from .gong import Gong


@dataclass
class Fang(Component):
    """Plain rectangular tie beam (素方 / 撩檐方 / 衬方头 / 普拍方)."""

    length: float = 150.0         # building/bay parameter
    height: float = CAI_H
    width: float = CAI_W
    # 绞口: (x, "bottom"|"top", width, depth).  The assembly fit compiler
    # writes these from the two members' real crossing geometry.
    notches: list = field(default_factory=list)
    mortises: list = field(default_factory=list)  # (x, side, sx, sy, depth)
    slots: list = field(default_factory=list)  # (x, width, local-z0, local-z1)
    # Reciprocal 随所用 ang mouths; same bounded piecewise schema as
    # Gong.ang_fits (legacy five-value full-width rows are also accepted).
    ang_fits: list[tuple] = field(default_factory=list)
    fit_bottom_controls: list[tuple[float, float]] = field(default_factory=list)
    fit_bottom_spans: list[tuple[float, float, float, float]] = field(default_factory=list)
    vertical_channels: list[tuple[float, float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.dims_fen = {
            "length": self.length, "height": self.height,
            "width": self.width, "notches": self.notches,
            "mortises": self.mortises,
            "slots": self.slots,
            "ang_fits": self.ang_fits,
            "fit_bottom_controls": self.fit_bottom_controls,
            "fit_bottom_spans": self.fit_bottom_spans,
            "vertical_channels": self.vertical_channels,
        }

    def _fit_bottom(self, x: float) -> float:
        values: list[float] = []
        controls = sorted(self.fit_bottom_controls)
        if controls and controls[0][0] <= x <= controls[-1][0]:
            for (x0, z0), (x1, z1) in zip(controls, controls[1:]):
                if x <= x1 + 1e-9:
                    if abs(x1 - x0) < 1e-9:
                        values.append(max(z0, z1))
                    else:
                        t = max(0.0, min(1.0, (x - x0) / (x1 - x0)))
                        values.append(z0 + (z1 - z0) * t)
                    break
            else:
                values.append(controls[-1][1])
        for x0, x1, z0, z1 in self.fit_bottom_spans:
            if x0 - 1e-9 <= x <= x1 + 1e-9:
                q = 0.0 if abs(x1 - x0) < 1e-12 else \
                    max(0.0, min(1.0, (x - x0) / (x1 - x0)))
                values.append(z0 + (z1 - z0) * q)
        return max(values, default=0.0)

    def build(self) -> Mesh:
        m = Mesh(self.type_name)
        L, H, W = self.length, self.height, self.width
        pts = {-L / 2, L / 2}
        for nx, _kind, w, _d in self.notches:
            pts |= {nx - w / 2, nx + w / 2}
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

        # A sloping underside can cross a constant notch floor between two
        # existing breakpoints.  Insert that crossing so the final profile is
        # the exact max(fitted envelope, prescribed notch), rather than a
        # stepped conservative approximation.
        extra: set[float] = set()
        coarse = sorted(pts)
        for x0, x1 in zip(coarse, coarse[1:]):
            xc = (x0 + x1) / 2
            floor = max(
                (depth for nx, kind, width, depth in self.notches
                 if kind == "bottom" and abs(xc - nx) < width / 2),
                default=0.0,
            )
            f0, f1 = self._fit_bottom(x0), self._fit_bottom(x1)
            d0, d1 = f0 - floor, f1 - floor
            if d0 * d1 < -1e-12:
                extra.add(x0 + (x1 - x0) * (-d0) / (d1 - d0))
        pts |= extra
        # Fit compilers may record a candidate channel just beyond a short
        # stock's end (the channel is then reported unresolved).  Such a
        # datum must never extend the timber itself: breakpoints are clipped
        # to its counted stock length before profiles are emitted.
        xs = sorted(x for x in pts if -L / 2 <= x <= L / 2)
        segments: list[tuple[float, float, float, float, float, float]] = []
        for x0, x1 in zip(xs, xs[1:]):
            xc = (x0 + x1) / 2
            floor = 0.0
            top = H
            for nx, kind, w, depth in self.notches:
                if abs(xc - nx) >= w / 2:
                    continue
                if kind == "bottom":
                    floor = max(floor, depth)
                elif kind == "top":
                    top = min(top, H - depth)
                else:
                    raise ValueError(f"unknown Fang notch side: {kind!r}")
            b0 = max(floor, self._fit_bottom(x0))
            b1 = max(floor, self._fit_bottom(x1))
            if top > min(b0, b1) + 1e-9:
                segments.append((x0, x1, b0, b1, top, top))

        def clip_z(poly: list[tuple[float, float]], value: float,
                   keep_above: bool) -> list[tuple[float, float]]:
            """Clip an X-Z polygon against one horizontal half-plane."""

            out: list[tuple[float, float]] = []
            for previous, current in zip(poly[-1:] + poly, poly):
                pin = previous[1] >= value - 1e-9 if keep_above \
                    else previous[1] <= value + 1e-9
                cin = current[1] >= value - 1e-9 if keep_above \
                    else current[1] <= value + 1e-9
                if pin != cin:
                    dz = current[1] - previous[1]
                    if abs(dz) > 1e-12:
                        t = (value - previous[1]) / dz
                        out.append((previous[0] + t *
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

        def add_cut_prism(x0, x1, y0, y1, b0, b1, t0, t1,
                          active_slots, active_channels):
            profile = [(x0, b0), (x1, b1), (x1, t1), (x0, t0)]
            low, high = min(b0, b1), max(t0, t1)
            for za, zb in solid_intervals(low, high, active_slots):
                clipped = clip_z(clip_z(profile, za, True), zb, False)
                if len(clipped) < 3:
                    continue
                for sy0, sy1 in solid_intervals(y0, y1, active_channels):
                    xs2 = {round(p[0], 9) for p in clipped}
                    zs2 = {round(p[1], 9) for p in clipped}
                    if len(clipped) == 4 and len(xs2) == 2 and len(zs2) == 2:
                        xa, xb = min(xs2), max(xs2)
                        zc, zd = min(zs2), max(zs2)
                        m.add_box((xb - xa, sy1 - sy0, zd - zc),
                                  (xa, sy0, zc))
                    else:
                        m.add_prism_xz(clipped, sy0, sy1)

        for x0, x1, b0, b1, top0, top1 in segments:
            xc = (x0 + x1) / 2
            active_slots = [(row[2], row[3]) for row in self.slots
                            if abs(xc - row[0]) < row[1] / 2]
            active_channels = [(row[1] - row[3] / 2,
                                row[1] + row[3] / 2)
                               for row in self.vertical_channels
                               if abs(xc - row[0]) < row[2] / 2]
            active = [row for row in self.mortises
                      if abs(xc - row[0]) < row[2] / 2]
            active_ang_fits = [row for row in self.ang_fits
                               if abs(xc - row[0]) < row[1] / 2]
            if active_ang_fits:
                if active or active_slots:
                    raise ValueError(
                        f"{self.type_name}: ang fit must replace, not stack with, "
                        "a pin mortise or through slot"
                    )
                if max(abs(b0 - b1), abs(top0 - top1)) > 1e-7:
                    raise ValueError(
                        f"{self.type_name}: ang fit band crosses a longitudinal "
                        "profile break; split the band before compiling it"
                    )
                def span(row) -> tuple[float, float]:
                    return (-W / 2, W / 2) if len(row) == 5 else \
                        (float(row[3]), float(row[4]))

                def face(row, y: float) -> float:
                    if len(row) == 5:
                        ya, yb, za, zb = -W / 2, W / 2, row[3], row[4]
                    else:
                        ya, yb, za, zb = row[3], row[4], row[5], row[6]
                    q = (y - ya) / (yb - ya) if yb > ya + 1e-12 else 0.5
                    return za + (zb - za) * q

                if any(row[2] not in {"bottom", "top"}
                       for row in active_ang_fits):
                    raise ValueError("unknown ang-fit side")
                ylo, yhi = -W / 2, W / 2
                for sy0, sy1 in solid_intervals(ylo, yhi, active_channels):
                    ycuts = {sy0, sy1}
                    for row in active_ang_fits:
                        ya, yb = span(row)
                        if sy0 < ya < sy1:
                            ycuts.add(ya)
                        if sy0 < yb < sy1:
                            ycuts.add(yb)
                    funcs = [(None, b0, sy0, sy1),
                             (None, top0, sy0, sy1)]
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
                    ys = sorted(ycuts)
                    for y0, y1 in zip(ys, ys[1:]):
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
                        hi0 = min([top0, *(face(row, y0)
                                         for row in rows
                                         if row[2] == "top")])
                        hi1 = min([top0, *(face(row, y1)
                                         for row in rows
                                         if row[2] == "top")])
                        if min(hi0 - lo0, hi1 - lo1) > 1e-9:
                            m.add_prism_yz(
                                [(y0, lo0), (y1, lo1),
                                 (y1, hi1), (y0, hi0)], x0, x1,
                            )
                continue
            if not active:
                add_cut_prism(x0, x1, -W / 2, W / 2,
                              b0, b1, top0, top1,
                              active_slots, active_channels)
                continue
            sy = max(row[3] for row in active)
            top_d = max((row[4] for row in active if row[1] == "top"), default=0.0)
            bot_d = max((row[4] for row in active if row[1] == "bottom"), default=0.0)
            if min(top0, top1) - top_d > min(b0, b1) + bot_d:
                add_cut_prism(x0, x1, -sy / 2, sy / 2,
                              b0 + bot_d, b1 + bot_d,
                              top0 - top_d, top1 - top_d,
                              active_slots, active_channels)
            for y0, y1 in ((-W / 2, -sy / 2), (sy / 2, W / 2)):
                if y1 > y0 and min(top0, top1) > min(b0, b1):
                    add_cut_prism(x0, x1, y0, y1,
                                  b0, b1, top0, top1,
                                  active_slots, active_channels)
        return m


def sufang(length: float = 150.0) -> Fang:
    return Fang(
        "sufang", "素方",
        "柱头方/罗汉方/算桯方 — longitudinal tie of one cai (15×10) stacked on "
        "泥道栱 (柱头方), jump-head 慢栱 (罗汉方) or inner 令栱 (算桯方). [ref §5]",
        source_ids=("YZF-J4-SEQUENCE",),
        length=length, height=CAI_H, width=CAI_W,
    )


def zhutoufang(length: float = 150.0) -> Fang:
    return Fang(
        "zhutoufang", "柱头方",
        "Wall-line tie above the central 泥道栱/慢栱 stack. Its one-cai "
        "section follows the three-cai/two-qi stacking rule. [ref §5]",
        source_ids=("YZF-J4-SEQUENCE",), length=length,
        inventory_units=0.0,
    )


def luohanfang(length: float = 150.0) -> Fang:
    return Fang(
        "luohanfang", "罗汉方",
        "One-cai longitudinal tie above a jump-head 慢栱 in 重栱计心造. "
        "[ref §5]",
        source_ids=("YZF-J4-SEQUENCE",), length=length,
        inventory_units=0.0,
    )


def suantifang(length: float = 150.0) -> Fang:
    return Fang(
        "suantifang", "算桯方",
        "Innermost longitudinal tie at the roof/ceiling interface. [ref §5]",
        source_ids=("YZF-J4-SEQUENCE",), length=length,
        inventory_units=0.0,
    )


def pupaifang(length: float = 150.0) -> Fang:
    return Fang(
        "pupaifang", "普拍方",
        "Continuous bearing timber for the flat-platform/pingzuo context. It "
        "is a registered building-system interface, but is not emitted below "
        "the external-eave intermediate set, whose ludou sits on 阑额. "
        "[refs §5, §6]",
        source_ids=("YZF-J4-SEQUENCE",), length=length,
        inventory_units=0.0,
    )


def liaoyanfang(length: float = 150.0) -> Fang:
    return Fang(
        "liaoyanfang", "撩檐方",
        "橑檐方 — eave tie on the outermost 替木, double-height section "
        "≈30×10 (加材一倍, YZF j.5). [ref §6]",
        source_ids=("YZF-J5-LIAOYANFANG",),
        length=length, height=30.0, width=CAI_W, inventory_units=0.0,
    )


def chenfangtou() -> Fang:
    return Fang(
        "chenfangtou", "衬方头",
        "衬方头 — transverse packing tie on the 耍头's back, 单材 15×10 "
        "(其厚广同材, YZF j.5); 前至檐方, 后至昂背. [ref §6]",
        source_ids=("YZF-J5-CHENFANGTOU", "YZF-J17-INVENTORY"),
        length=80.0, height=CAI_H, width=CAI_W,
    )


def timu() -> Gong:
    return Gong(
        "timu", "替木",
        "替木 — spreading timber on the outermost gong under the eave tie. "
        "YZF j.5: 厚10, 高12 (上留8/下杀4), 令栱上长104, 卷杀3瓣×4分. [ref §6]",
        source_ids=("YZF-J5-TIMU",),
        length=104.0, height=12.0, width=CAI_W,
        center_notch=None, seats=False, eyes=False, petals=0,
        inventory_units=0.0,
    )


def shuaitou() -> Gong:
    return Gong(
        "shuaitou", "耍头",
        "爵头 — transverse head timber, 足材 21×10, crossing the outermost "
        "令栱; 开口与华栱同 (底面深5广20). From each qixin-dou centre "
        "the 25-fen head falls 6 fen, then the last 5 fen falls a further "
        "2 fen as the 鹊台 (YZF j.4). [ref §6]",
        source_ids=("YZF-J4-SHUAITOU",),
        limitations=(
            "The two 5-fen side chamfers, lower 5-by-2-fen tip cuts, and "
            "half-fen dragon-tooth incisions are attested but not yet cut; "
            "they do not form an audited bearing interface.",
        ),
        length=120.0, height=ZUCAI_H, width=CAI_W,
        center_notch="bottom", center_notch_w=20.0, center_notch_depth=5.0,
        seats=False, petals=0,
        beak=[(-35.0, -60.0, 6.0, 5.0, 2.0),
              (35.0, 60.0, 6.0, 5.0, 2.0)],
    )


FANG_TYPES = {
    "sufang": sufang,
    "zhutoufang": zhutoufang,
    "luohanfang": luohanfang,
    "suantifang": suantifang,
    "pupaifang": pupaifang,
    "liaoyanfang": liaoyanfang,
    "chenfangtou": chenfangtou,
    "timu": timu,
    "shuaitou": shuaitou,
}
