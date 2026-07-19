"""First-class joinery members recorded by the Song inventory.

These are not metadata decorations.  闇栔 fills the prescribed gong-eye
bands; 昂栓 is a removable timber restraint with its own receiving path.
Both appear as counted members in *Yingzao Fashi* juan 17.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..component import Component
from ..mesh import Mesh, solid_intervals


@dataclass
class AnQi(Component):
    """闇栔 — independent qi strip joining two single-cai gongs.

    Juan 17 records stock lengths 46/76 fen.  Plate 14-2 shows the installed
    clear spans as 42/72 fen between the dou seats, with two concealed fen at
    each end.  ``length`` is the counted stock length; the rendered beam is
    the exposed span and its end engagement remains explicit in ``dims_fen``.
    The two 2×4×14 hidden pins shown in the plate are interfaces, not merged
    into this timber: they are generated as first-class ``anqi_pin`` parts.
    """

    length: float = 46.0
    exposed_length: float | None = None
    height: float = 6.0
    width: float = 4.0
    end_engagement: float = 2.0
    pin_positions: tuple[float, float] | None = None
    pin_size_x: float = 4.0
    pin_size_y: float = 2.0
    slots: list = field(default_factory=list)  # (x, width, local-z0, local-z1)
    # Piecewise reciprocal ang mouths, using Gong.ang_fits' bounded schema.
    # This is required when a four-puzuo inserted ang crosses the upper
    # 76-fen concealed qi: the qi remains one continuous strip above the
    # worked ang face instead of occupying the same volume.
    ang_fits: list[tuple] = field(default_factory=list)
    vertical_channels: list[tuple[float, float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.exposed_length is None:
            self.exposed_length = self.length - 2 * self.end_engagement
        if self.pin_positions is None:
            half_spacing = 10.0 if self.length <= 46.0 else 20.0
            self.pin_positions = (-half_spacing, half_spacing)
        self.dims_fen = {
            "stock_length": self.length,
            "exposed_length": self.exposed_length,
            "height": self.height,
            "width": self.width,
            "end_engagement_each": self.end_engagement,
            "pin_positions": list(self.pin_positions),
            "pin_section_local": [self.pin_size_x, self.pin_size_y],
            "slots": self.slots,
            "ang_fits": self.ang_fits,
            "vertical_channels": self.vertical_channels,
        }

    def build(self) -> Mesh:
        mesh = Mesh(self.type_name)
        L = float(self.exposed_length)
        inner = L / 2 - self.end_engagement

        # Plate 14-2's worked ends occupy the space left by the concave dou
        # qi: full 42/72-fen span at the bottom, withdrawing to the 38/68-fen
        # clear span at the top of the four-fen qi.  The controls deliberately
        # use the same three-segment 曲欹 rule as Dou.build, so the surfaces
        # mate instead of crossing.  Above the qi, only the clear-span core
        # remains.
        # Match the documented half-fen 欹𥘅 concavity of the receiving
        # small dous.  Both profiles use the same three analytic segments,
        # making this a coincident worked interface rather than a visually
        # approximate end hidden inside the dou.
        qh, bow, segments = 4.0, 0.5, 3
        edge = []
        for i in range(segments + 1):
            t = i / segments
            # Inner face of a 14-fen sandou whose bottom is 10 fen wide.
            retreat = 2.0 * t - bow * math.sin(math.pi * t)
            edge.append((L / 2 - retreat, qh * t))
        right = [(inner, 0.0), *edge[:-1], (inner, qh)]
        left = [(-x, z) for x, z in reversed(right)]

        # Split the central core around the two concealed pin voids.
        cuts = {-inner, inner}
        for x in self.pin_positions:
            cuts |= {
                max(-inner, x - self.pin_size_x / 2),
                min(inner, x + self.pin_size_x / 2),
            }
        for x, width, _z0, _z1 in self.slots:
            cuts |= {max(-inner, x - width / 2), min(inner, x + width / 2)}
        for row in self.ang_fits:
            cuts |= {max(-inner, row[0] - row[1] / 2),
                     min(inner, row[0] + row[1] / 2)}
        for x, _y, sx, _sy in self.vertical_channels:
            cuts |= {max(-inner, x - sx / 2), min(inner, x + sx / 2)}
        xs = sorted(cuts)
        for a, b in zip(xs, xs[1:]):
            mid = (a + b) / 2
            if b > a:
                active = [(z0, z1) for x, width, z0, z1 in self.slots
                          if abs(mid - x) < width / 2]
                active_ang_fits = [row for row in self.ang_fits
                                   if abs(mid - row[0]) < row[1] / 2]
                holes_y = [(y - sy / 2, y + sy / 2)
                           for x, y, sx, sy in self.vertical_channels
                           if abs(mid - x) < sx / 2]
                if any(abs(mid - x) < self.pin_size_x / 2
                       for x in self.pin_positions):
                    holes_y.append((-self.pin_size_y / 2,
                                    self.pin_size_y / 2))
                if active_ang_fits:
                    if active:
                        raise ValueError(
                            f"{self.type_name}: ang fit must replace, not "
                            "stack with, a through slot"
                        )

                    def span(row) -> tuple[float, float]:
                        return (-self.width / 2, self.width / 2) \
                            if len(row) == 5 else (row[3], row[4])

                    def face(row, y: float) -> float:
                        if len(row) == 5:
                            ya, yb, za, zb = (-self.width / 2,
                                              self.width / 2,
                                              row[3], row[4])
                        else:
                            ya, yb, za, zb = row[3], row[4], row[5], row[6]
                        q = (y - ya) / (yb - ya) if yb > ya + 1e-12 else 0.5
                        return za + (zb - za) * q

                    for sy0, sy1 in solid_intervals(
                            -self.width / 2, self.width / 2, holes_y):
                        ycuts = {sy0, sy1}
                        for row in active_ang_fits:
                            ycuts |= set(span(row))
                        # Clamp near-equal fit endpoints to the surviving
                        # interval.  Floating-point evaluations can otherwise
                        # create zero-thickness sliver solids at its boundary.
                        ys = sorted({min(sy1, max(sy0, y)) for y in ycuts
                                     if sy0 - 1e-9 <= y <= sy1 + 1e-9})
                        for y0, y1 in zip(ys, ys[1:]):
                            if y1 - y0 <= 1e-9:
                                continue
                            ym = (y0 + y1) / 2
                            rows = [row for row in active_ang_fits
                                    if span(row)[0] - 1e-9 < ym <
                                    span(row)[1] + 1e-9]
                            lo0 = max([0.0, *(face(row, y0) for row in rows
                                             if row[2] == "bottom")])
                            lo1 = max([0.0, *(face(row, y1) for row in rows
                                             if row[2] == "bottom")])
                            hi0 = min([self.height, *(face(row, y0)
                                                     for row in rows
                                                     if row[2] == "top")])
                            hi1 = min([self.height, *(face(row, y1)
                                                     for row in rows
                                                     if row[2] == "top")])
                            if min(hi0 - lo0, hi1 - lo1) > 1e-9:
                                mesh.add_prism_yz(
                                    [(y0, lo0), (y1, lo1),
                                     (y1, hi1), (y0, hi0)], a, b,
                                )
                    continue
                cuts_z = {0.0, self.height}
                for z0, z1 in active:
                    cuts_z |= {max(0.0, z0), min(self.height, z1)}
                zs = sorted(cuts_z)
                for z0, z1 in zip(zs, zs[1:]):
                    if z1 <= z0 + 1e-9 or any(
                            a0 < (z0 + z1) / 2 < a1 for a0, a1 in active):
                        continue
                    for y0, y1 in solid_intervals(
                            -self.width / 2, self.width / 2, holes_y):
                        mesh.add_box((b - a, y1 - y0, z1 - z0),
                                     (a, y0, z0))
        mesh.add_prism_xz(right, -self.width / 2, self.width / 2)
        mesh.add_prism_xz(left, -self.width / 2, self.width / 2)
        return mesh


@dataclass
class AnQiPin(Component):
    """闇栔暗销 — concealed 4×2×14 registration pin (plate 14-2).

    Plate 14-2 establishes the 2×4 section.  The 2-fen side crosses the
    four-fen qi thickness, retaining one-fen wood cheeks on both sides;
    rotating it the other way would sever the qi at every pin.
    """

    length: float = 14.0
    size_x: float = 4.0
    size_y: float = 2.0
    embed_below: float = 4.0

    def __post_init__(self) -> None:
        self.dims_fen = {
            "section": [self.size_x, self.size_y],
            "length": self.length,
            "embed_below_anqi": self.embed_below,
        }

    def build(self) -> Mesh:
        mesh = Mesh(self.type_name)
        mesh.add_box(
            (self.size_x, self.size_y, self.length),
            (-self.size_x / 2, -self.size_y / 2, -self.embed_below),
        )
        return mesh


@dataclass
class AngShuan(Component):
    """昂栓 — long removable pin restraining one-to-three ang bodies."""

    length: float = 80.0
    width: float = 4.0
    thickness: float = 2.0

    def __post_init__(self) -> None:
        self.dims_fen = {
            "length": self.length,
            "width": self.width,
            "thickness": self.thickness,
            "axis": "vertical",
        }

    def build(self) -> Mesh:
        mesh = Mesh(self.type_name)
        mesh.add_box((self.width, self.thickness, self.length),
                     (-self.width / 2, -self.thickness / 2, 0.0))
        return mesh


def anqi() -> AnQi:
    return AnQi(
        "anqi",
        "闇栔",
        "Hidden qi filler in a gong eye. YZF j.4: qi section 6×4; "
        "j.17 counts stock lengths 46 and 76 fen; plate 14-2 resolves "
        "installed spans 42/72 and concealed pins. [ref §1/§8]",
        source_ids=("YZF-J4-CAI", "YZF-J17-INVENTORY", "YZF-PLATE-14-2"),
    )


def anqi_pin() -> AnQiPin:
    return AnQiPin(
        "anqi_pin", "暗销",
        "Concealed registration pin fixing an 闇栔 to the gongs above and "
        "below; plate 14-2 reconstruction measures 2×4×14 fen. [ref §8]",
        source_ids=("YZF-PLATE-14-2",),
        evidence="plate-derived",
        inventory_units=0.0,
    )


def angshuan() -> AngShuan:
    return AngShuan(
        "angshuan",
        "昂栓",
        "Removable restraint pin through the ang stack. YZF j.4: width 4–5, "
        "thickness 2, penetrating upward through the ang backs and downward "
        "into a gong body; j.17 prescribes two pins and puzuo-specific lengths. "
        "[ref §4/§8]",
        source_ids=("YZF-J4-ANG", "YZF-J17-INVENTORY"),
    )


JOINERY_TYPES = {
    "anqi": anqi,
    "anqi_pin": anqi_pin,
    "angshuan": angshuan,
}
