"""Procedural external-eave intermediate Song bracket-set compiler.

The strict presets implement the closed member inventories in *Yingzao
Fashi* juan 17 (lines 149–185), with geometry and interfaces from juan 4
and the identified plates.  Placement is solved from named bearing seats;
no part is positioned from another part's display bounding box.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

from .component import PartInstance
from .components import create
from .contracts import InventoryContract, JointContract, path_points
from .explode import DEFAULT_GAP, placements
from .joint_features import (
    JointFeatureError,
    feature_validation_issues,
    inspect_joint_features,
)
from .mesh import Transform, UP, Vec

LUDOU_SEAT = 12.0
SMALL_DOU_SEAT = 6.0
CAI = 15.0
QI = 6.0
ZUCAI = 21.0

_CN_NUM = {4: "四", 5: "五", 6: "六", 7: "七", 8: "八"}
# Juan 17 explicitly reduces the inner side by one puzuo: eight-puzuo uses
# a seven-puzuo inner side and seven-puzuo uses six-puzuo.  Because
# ``puzuo = jumps + 3``, the canonical eight-puzuo inner side has four
# spatial jumps.  Plate 07-2 in the TJ Hsieh reconstruction is labelled as
# the separate reduced "inner six-puzuo / three-miao" proposal; it is useful
# comparison evidence but must not silently replace the primary inventory.
_INNER = {4: 1, 5: 2, 6: 2, 7: 3, 8: 4}
_SLOPE = {4: 3 / 5, 5: 3 / 8, 6: 3 / 8, 7: 3 / 11, 8: 3 / 11}
_OUTER_RUNS = {
    4: [30.0], 5: [30.0, 30.0], 6: [30.0, 30.0, 30.0],
    7: [30.0, 26.0, 26.0, 26.0],
    8: [30.0, 26.0, 26.0, 26.0, 26.0],
}
_INNER_RUNS = {
    4: [30.0], 5: [30.0, 30.0], 6: [30.0, 30.0],
    7: [28.0, 26.0, 26.0], 8: [28.0, 26.0, 26.0, 26.0],
}
_ANG_LENGTHS = {
    # Juan 17 lists the lower-ang stocks from the longest/later member back
    # toward the short first member.  ``ang_parts`` is generated in the
    # opposite spatial order (first inner tip to last outer tip), so the
    # lengths must be reversed here.  At eight-puzuo this places the
    # 300-fen stock at the 159-fen outer tip; its 289.43-fen projection then
    # leaves the independently reconstructed 125-fen inner reach.
    4: [40.0], 5: [120.0], 6: [150.0, 240.0],
    7: [170.0, 270.0], 8: [170.0, 270.0, 300.0],
}

# Canonical head-dou bases read from the puzuo control grids/plates.  These
# are assembly datums: horizontal gongs must align at the jump heads, so a
# subsequent ang is not positioned by accumulating its raw slope drop.
_ANG_HEAD_BASES = {
    5: [48.0],
    6: [48.0, 60.0],
    7: [67.0, 82.0],
    8: [67.0, 82.0, 96.0],
}

# Plate-normalized terminal Shuai extents.  Coordinates are relative to the
# terminal Linggong centre: the decorative head is always 25 fen beyond that
# centre; the worked rear reach stops where the appropriate ang face enters
# the stock.  These are control dimensions, not collision-derived trims.
_SHUAI_OUTER_REACH = {5: 68.1646, 6: 68.1646, 7: 83.4194, 8: 56.9915}
_SHUAI_INNER_REACH = {5: 65.5, 6: 65.5, 7: 75.0, 8: 75.0}
_SHUAI_OUTER_TAPER_END = {5: -10.481, 6: -10.481,
                           7: -13.871, 8: -13.871}
_SHUAI_INNER_TAPER_START = {5: 8.0, 6: 8.0,
                             7: 23.0398, 8: 23.0398}
_ANGSHUAN_LENGTH = {4: 50.0, 5: 80.0, 6: 95.0, 7: 115.0, 8: 130.0}
_CHENFANG_LENGTH = {4: 60.0, 5: 90.0, 6: 90.0, 7: 120.0, 8: 120.0}
_COUNT = {
    "huagong": {4: 0, 5: 1, 6: 1, 7: 2, 8: 3},
    "guazigong": {4: 0, 5: 2, 6: 4, 7: 5, 8: 7},
    "mangong": {4: 1, 5: 3, 6: 5, 7: 6, 8: 8},
    "xiaang": {4: 1, 5: 1, 6: 2, 7: 2, 8: 3},
    "jiaohudou": {4: 2, 5: 4, 6: 5, 7: 7, 8: 9},
    "qixindou": {4: 3, 5: 5, 6: 5, 7: 10, 8: 12},
    "sandou": {4: 8, 5: 16, 6: 20, 7: 28, 8: 36},
    "anqi": {4: 2, 5: 2, 6: 2, 7: 4, 8: 4},
}


def _canonical_pair(puzuo: int) -> tuple[int, int]:
    return {4: (0, 1), 5: (1, 1), 6: (1, 2),
            7: (2, 2), 8: (2, 3)}[puzuo]


@dataclass
class PuzuoParams:
    miao: int = 1
    ang: int = 1
    inner_jumps: int | None = None
    runs: list[float] | None = None
    inner_runs: list[float] | None = None
    jixin: bool = True
    ang_slope: float | None = None
    grade: int = 3
    fang_length: float = 150.0
    placement: str = "external_intermediate"
    unsafe: bool = False

    def __post_init__(self) -> None:
        if self.puzuo not in range(4, 9):
            raise ValueError("external intermediate presets are 4..8 puzuo")
        expected = _canonical_pair(self.puzuo)
        if (self.miao, self.ang) != expected and not self.unsafe:
            raise ValueError(
                f"{self.puzuo}-puzuo requires miao/ang={expected}; "
                "set unsafe=True to inspect a non-canonical proposal"
            )
        if self.placement != "external_intermediate" and not self.unsafe:
            raise ValueError("strict presets currently prove external_intermediate only")
        if not self.jixin and not self.unsafe:
            raise ValueError("the closed juan 17 presets are 重栱计心; 偷心 requires unsafe=True")
        if self.inner_jumps is None:
            self.inner_jumps = _INNER[self.puzuo]
        elif self.inner_jumps != _INNER[self.puzuo] and not self.unsafe:
            raise ValueError(
                f"{self.puzuo}-puzuo closed inventory requires "
                f"inner_jumps={_INNER[self.puzuo]}"
            )
        if self.runs is None:
            self.runs = list(_OUTER_RUNS[self.puzuo])
        if self.inner_runs is None:
            self.inner_runs = list(_INNER_RUNS[self.puzuo])
        if len(self.runs) != self.jumps or len(self.inner_runs) != self.inner_jumps:
            raise ValueError("one run is required for every outer/inner jump")
        if any(not math.isfinite(run) or run <= 0 or run > 30
               for run in [*self.runs, *self.inner_runs]):
            raise ValueError("juan 4 limits every jump centre run to at most 30 fen")
        if self.ang_slope is None:
            self.ang_slope = _SLOPE[self.puzuo]
        if not math.isfinite(self.ang_slope) or not 0.15 <= self.ang_slope <= 0.65:
            raise ValueError("ang_slope is outside the documented/reconstructed range")
        if not 1 <= self.grade <= 8:
            raise ValueError("cai grade must be 1..8")
        if not math.isfinite(self.fang_length) or self.fang_length <= 0:
            raise ValueError("fang_length must be a positive finite fen value")

    @property
    def jumps(self) -> int:
        return self.miao + self.ang

    @property
    def puzuo(self) -> int:
        return self.jumps + 3

    @property
    def type_name(self) -> str:
        if self.puzuo == 4:
            outer = "插昂"
        else:
            outer = f"{self.miao}杪{self.ang}下昂"
        return f"{_CN_NUM[self.puzuo]}铺作外檐补间重栱计心（{outer}）"


@dataclass
class BracketSet:
    name: str
    params: PuzuoParams
    parts: list[PartInstance]
    joints: list[JointContract] = field(default_factory=list)
    inventory_contract: InventoryContract | None = None
    unresolved: list[str] = field(default_factory=list)
    external_interfaces: list[dict] = field(default_factory=list)

    def placements(self, t: float, gap: float = DEFAULT_GAP):
        return placements(self.parts, t, gap)

    def audit(self):
        from .verify import audit
        return audit(self)

    def meta(self) -> dict:
        counts: dict[str, int] = defaultdict(int)
        for part in self.parts:
            counts[part.component.type_name] += 1
        return {
            "name": self.name,
            "scope": self.params.placement,
            "puzuo": self.params.puzuo,
            "jumps": self.params.jumps,
            "miao": self.params.miao,
            "ang": self.params.ang,
            "inner_jumps": self.params.inner_jumps,
            "jixin": self.params.jixin,
            "grade": self.params.grade,
            "unsafe": self.params.unsafe,
            "n_parts": len(self.parts),
            "parts_by_type": dict(sorted(counts.items())),
            "validation": {
                "status": "run audit() or consume the exported audit report",
                "strict": not self.params.unsafe,
            },
            "external_interfaces": self.external_interfaces,
        }


def _cumsum(values: list[float], sign: float = 1.0) -> list[float]:
    total, out = 0.0, []
    for value in values:
        total += value
        out.append(sign * total)
    return out


class _Builder:
    def __init__(self, unsafe: bool = False) -> None:
        self.parts: list[PartInstance] = []
        self.joints: list[JointContract] = []
        self._joint_count = 0
        self.unsafe = unsafe

    def add(self, component, suffix: str, offset: Vec, rz: float = 0.0,
            note: str = "", motion_kind: str = "lift") -> PartInstance:
        step = len(self.parts)
        part = PartInstance(
            component, f"part{step:03d}_{suffix}", step,
            Transform(offset, rz), UP, note, 0.0, motion_kind,
        )
        self.parts.append(part)
        return part

    def joint(self, part: PartInstance, mate: PartInstance, kind: str,
              *, min_area: float = 4.0, axis: int | None = 2,
              dimension: int = 2, load: bool = True,
              evidence: str = "mechanical", sources: tuple[str, ...] = (),
              note: str = "", install_order: str | None = None,
              mouth_width_gap: float = 0.0) -> None:
        self._joint_count += 1
        contract = JointContract(
            f"joint{self._joint_count:03d}_{kind}",
            part.instance_id, mate.instance_id, kind, min_area,
            sources or ("YZF-J4-SEQUENCE",), evidence, axis,
            dimension, 0.05, load, note,
            install_order or ("mate-before-part" if load else "motion-solved"),
            mouth_width_gap,
        )
        # Fail before any collision-driven clearance pass can carve a wrong
        # orientation into an apparently non-overlapping assembly.  Unsafe
        # inspection retains the bad contract so the audit/viewer can expose
        # it, but it can never become release-valid.
        check = inspect_joint_features(
            contract, {candidate.instance_id: candidate for candidate in self.parts}
        )
        issues = feature_validation_issues(contract, check)
        if issues and not self.unsafe:
            self._joint_count -= 1
            details = "; ".join(issue.message for issue in issues)
            raise JointFeatureError(details)
        self.joints.append(contract)

    def _topological_steps(self, extra_edges=()) -> list[str]:
        """Assign installation steps from mechanical dependencies."""

        old = {p.instance_id: p.step for p in self.parts}
        by_id = {p.instance_id: p for p in self.parts}
        outgoing: dict[str, set[str]] = {pid: set() for pid in by_id}
        incoming: dict[str, int] = {pid: 0 for pid in by_id}
        for joint in self.joints:
            order = joint.install_order
            if order == "motion-solved":
                continue
            before, after = (joint.mate_id, joint.part_id) \
                if order == "mate-before-part" else \
                (joint.part_id, joint.mate_id)
            if before == after or after in outgoing[before]:
                continue
            outgoing[before].add(after)
            incoming[after] += 1
        for before, after in extra_edges:
            if before == after or after in outgoing[before]:
                continue
            outgoing[before].add(after)
            incoming[after] += 1
        ready = sorted((pid for pid, count in incoming.items() if count == 0),
                       key=lambda pid: (old[pid], pid))
        result: list[str] = []
        while ready:
            pid = ready.pop(0)
            result.append(pid)
            for other in sorted(outgoing[pid], key=lambda q: (old[q], q)):
                incoming[other] -= 1
                if incoming[other] == 0:
                    ready.append(other)
                    ready.sort(key=lambda q: (old[q], q))
        if len(result) != len(self.parts):
            cyclic = sorted(pid for pid, count in incoming.items() if count > 0)
            return cyclic
        for step, pid in enumerate(result):
            by_id[pid].step = step
        return []

    def plan_paths(self) -> list[str]:
        """Schedule and prove reversible removal paths from the real geometry.

        Load and pin contracts define hard precedence.  Fitted mouths and
        clearances do *not*: among mechanically eligible parts, the first one
        with a continuously collision-free prescribed withdrawal is removed.
        Reversing that schedule is the generated installation order.
        """

        if not self.parts:
            return []
        from .verify import part_prims, segment_collision

        by_id = {part.instance_id: part for part in self.parts}
        old_step = {part.instance_id: part.step for part in self.parts}
        home = {pid: part_prims(part) for pid, part in by_id.items()}
        bounds = {pid: part.mesh().bounds() for pid, part in by_id.items()}
        all_lo = tuple(min(lo[i] for lo, _hi in bounds.values()) for i in range(3))
        all_hi = tuple(max(hi[i] for _lo, hi in bounds.values()) for i in range(3))

        # These are true assembly constraints.  Registration/relief contacts
        # describe a fitted interface but leave their reversible order to the
        # swept motion proof below.
        outgoing: dict[str, set[str]] = {pid: set() for pid in by_id}
        incoming: dict[str, int] = {pid: 0 for pid in by_id}
        for joint in self.joints:
            order = joint.install_order
            if order == "motion-solved":
                continue
            before, after = (joint.mate_id, joint.part_id) \
                if order == "mate-before-part" else \
                (joint.part_id, joint.mate_id)
            if before == after or after in outgoing[before]:
                continue
            outgoing[before].add(after)
            incoming[after] += 1

        # Prove the hard graph itself is acyclic before motion scheduling.
        queue = sorted((pid for pid, count in incoming.items() if count == 0),
                       key=lambda pid: (old_step[pid], pid))
        seen: list[str] = []
        counts = dict(incoming)
        while queue:
            pid = queue.pop(0)
            seen.append(pid)
            for after in outgoing[pid]:
                counts[after] -= 1
                if counts[after] == 0:
                    queue.append(after)
                    queue.sort(key=lambda q: (old_step[q], q))
        if len(seen) != len(by_id):
            cyclic = sorted(pid for pid, count in counts.items() if count > 0)
            return ["mechanical dependency cycle: " + ", ".join(cyclic)]

        margin = 30.0
        max_h = max(hi[2] - lo[2] for lo, hi in bounds.values())
        # Removed pieces remain visible, so their parking transforms are part
        # of the physical motion contract too.  Pack their *actual transformed
        # footprints* in deterministic shelves beyond the eave.  A square
        # cell matrix made one long tie widen an entire column and one long
        # arm deepen an entire row: the n=8 gallery consequently occupied
        # about 1,700 x 1,500 fen and appeared blank when framed.  Best-fit
        # decreasing-height shelves waste only the unused tail of each row,
        # while the margin around every rectangle remains an exact disjoint
        # cell.  Motion still uses one clear staging plane, crosses above the
        # parked gallery, then descends vertically into its own cell.
        footprints: dict[str, tuple[float, float]] = {}
        total_footprint_area = 0.0
        max_footprint_w = margin
        for pid, (lo, hi) in bounds.items():
            width = hi[0] - lo[0] + margin
            height = hi[1] - lo[1] + margin
            footprints[pid] = (width, height)
            total_footprint_area += width * height
            max_footprint_w = max(max_footprint_w, width)

        target_width = max(
            max_footprint_w,
            math.sqrt(total_footprint_area) * 1.15,
        )
        shelf_rows: list[dict] = []
        gallery_slot: dict[str, tuple[int, float, float]] = {}
        pack_order = sorted(
            by_id,
            key=lambda pid: (
                -footprints[pid][1], -footprints[pid][0],
                old_step[pid], pid,
            ),
        )
        for pid in pack_order:
            width, height = footprints[pid]
            candidates = [
                (target_width - (row["used"] + width), index)
                for index, row in enumerate(shelf_rows)
                if height <= row["height"] + 1e-9
                and row["used"] + width <= target_width + 1e-9
            ]
            if candidates:
                _remaining, row_index = min(candidates)
                row = shelf_rows[row_index]
            else:
                row_index = len(shelf_rows)
                row = {"height": height, "used": 0.0}
                shelf_rows.append(row)
            x_in_row = row["used"]
            row["used"] += width
            gallery_slot[pid] = (row_index, x_in_row, width)

        total_gallery_y = sum(row["height"] for row in shelf_rows)
        gallery_left = all_hi[0] + margin
        gallery_bottom_y = (
            all_lo[1] + all_hi[1] - total_gallery_y
        ) / 2
        row_bottoms: list[float] = []
        cursor = gallery_bottom_y
        for row in shelf_rows:
            row_bottoms.append(cursor)
            cursor += row["height"]
        gallery_centres: dict[str, tuple[float, float]] = {}
        for pid, (row_index, x_in_row, width) in gallery_slot.items():
            _part_width, part_height = footprints[pid]
            row = shelf_rows[row_index]
            gallery_centres[pid] = (
                gallery_left + x_in_row + width / 2,
                row_bottoms[row_index]
                + (row["height"] - part_height) / 2
                + part_height / 2,
            )
        gallery_bottom = all_hi[2] + margin
        transit_bottom = gallery_bottom + max_h + margin
        remaining = set(by_id)
        removal_order: list[str] = []
        chosen_paths: dict[str, tuple[Vec, ...]] = {}

        def finish_path(part: PartInstance, escape: tuple[Vec, ...], lane: int):
            """Route an already-cleared member to a compact disjoint cell."""

            lo, hi = bounds[part.instance_id]
            del lane  # cell identity is stable even if the removal schedule changes
            centre_x = (lo[0] + hi[0]) / 2
            centre_y = (lo[1] + hi[1]) / 2
            target_x, target_y = gallery_centres[part.instance_id]
            dx = target_x - centre_x
            dy = target_y - centre_y
            transit_dz = transit_bottom - lo[2]
            park_dz = gallery_bottom - lo[2]
            points = list(escape)
            ex, ey, _ez = points[-1]
            for point in ((ex, ey, transit_dz),
                          (ex, dy, transit_dz),
                          (dx, dy, transit_dz),
                          (dx, dy, park_dz)):
                if math.dist(points[-1], point) > 1e-9:
                    points.append(point)
            return path_points(*points)

        def raw_candidates(part: PartInstance, lane: int):
            """Prescribed home-to-clearance motions, before gallery parking."""

            lo, hi = bounds[part.instance_id]
            origin = (0.0, 0.0, 0.0)
            up = (0.0, 0.0, all_hi[2] + margin - lo[2])
            result: list[tuple[Vec, ...]] = []
            ctype = part.component.type_name

            if part.motion_kind == "pin-slide":
                return [finish_path(part, (origin, up), lane)]

            if part.motion_kind == "ang-slide":
                slope = float(getattr(part.component, "slope", 0.0))
                # 下昂 is lowered from above (自上一材下出); where the
                # receiver has an open-top 随所用 mouth, vertical hoisting is
                # the exact reverse and preserves the worked contact faces.
                result.append(finish_path(part, (origin, up), lane))
                # Both senses stay exactly on the ang's worked inclination.
                # Exterior/down is preferred for an inserted ang; rear/up is
                # retained for longer lever arms when their inner tail clears.
                for dx in (all_hi[0] + margin - lo[0],
                           all_lo[0] - margin - hi[0]):
                    escape = (dx, 0.0, -slope * dx)
                    result.append(finish_path(part, (origin, escape), lane))
                return result

            # 耍头/衬方头 can have a worked face that is explicitly cut
            # ``随昂势`` / ``放过昂身``.  A generic vertical unseat is not
            # reversible for that geometry: after a few fen it runs into the
            # rising ang tail.  Derive the guide vector from the generated
            # face itself, so every permitted parameter variant follows its
            # own fitted incline rather than a preset-specific animation.
            if ctype in {"shuaitou", "chenfangtou"}:
                # Finished split-Shuai faces live primarily in
                # ``solid_profile_spans``; the later reciprocal operations
                # recorded in fit_bottom/top_spans are often level shoulders.
                # The old planner looked only at the latter and consequently
                # offered no sloping withdrawal for the most tightly fitted
                # eight-puzuo member.  Rank every non-level finished face by
                # its real run and try the dominant generated inclinations.
                gradient_weights: dict[float, float] = defaultdict(float)
                for attr in ("fit_bottom_spans", "fit_top_spans"):
                    for x0, x1, z0, z1 in getattr(part.component, attr, ()):
                        if x1 <= x0 + 1e-9 or abs(z1 - z0) <= 1e-6:
                            continue
                        gradient = (z1 - z0) / (x1 - x0)
                        gradient_weights[round(gradient, 10)] += x1 - x0
                for x0, x1, b0, b1, t0, t1 in getattr(
                        part.component, "solid_profile_spans", ()):
                    if x1 <= x0 + 1e-9:
                        continue
                    for z0, z1 in ((b0, b1), (t0, t1)):
                        if abs(z1 - z0) <= 1e-6:
                            continue
                        gradient = (z1 - z0) / (x1 - x0)
                        gradient_weights[round(gradient, 10)] += x1 - x0
                gradients = [row[0] for row in sorted(
                    gradient_weights.items(), key=lambda row: (-row[1], row[0])
                )[:3]]
                if gradients:
                    theta = math.radians(part.transform.rz)
                    ux, uy = math.cos(theta), math.sin(theta)
                    for gradient in gradients:
                        for local_sign in (1.0, -1.0):
                            dxu, dyu = ux * local_sign, uy * local_sign
                            if abs(dxu) >= abs(dyu):
                                distance = (all_hi[0] + margin - lo[0]) if dxu > 0 \
                                    else (hi[0] - all_lo[0] + margin)
                            else:
                                distance = (all_hi[1] + margin - lo[1]) if dyu > 0 \
                                    else (hi[1] - all_lo[1] + margin)
                            guided = (
                                dxu * distance,
                                dyu * distance,
                                gradient * local_sign * distance,
                            )
                            result.append(finish_path(
                                part, (origin, guided), lane,
                            ))

            # Dous and small bearing blocks are lifted from their mouths.
            result.append(finish_path(part, (origin, up), lane))
            if hasattr(part.component, "face_l"):
                return result

            # Long ties may instead withdraw along their own grain.  This is
            # essential for anqi end engagements and for a lower member in a
            # reciprocal half-lap whose upper crossing remains seated.
            theta = math.radians(part.transform.rz)
            ux, uy = math.cos(theta), math.sin(theta)
            directions = ((ux, uy), (-ux, -uy))
            for dxu, dyu in directions:
                if abs(dxu) >= abs(dyu):
                    distance = (all_hi[0] + margin - lo[0]) if dxu > 0 \
                        else (hi[0] - all_lo[0] + margin)
                else:
                    distance = (all_hi[1] + margin - lo[1]) if dyu > 0 \
                        else (hi[1] - all_lo[1] + margin)
                lateral = (dxu * distance, dyu * distance, 0.0)
                result.append(finish_path(part, (origin, lateral), lane))
                # A five/ten-fen unseat matches the documented reciprocal
                # mouth depths before the same grain-wise withdrawal.
                for lift in (5.0, 10.0):
                    if lift >= up[2] - 1e-9:
                        continue
                    raised = (0.0, 0.0, lift)
                    shifted = (lateral[0], lateral[1], lift)
                    result.append(finish_path(
                        part, (origin, raised, shifted), lane,
                    ))
            # Anqi is a concealed longitudinal tie; prefer its grain-wise
            # route over a display-friendly lift whenever both are valid.
            if ctype == "anqi":
                result = result[1:] + result[:1]
            return result

        collision_cache: dict[tuple, tuple[float, float] | None] = {}

        def first_collision(part: PartInstance, path, obstacles):
            for segment, (a, b) in enumerate(zip(path, path[1:])):
                for other_id in sorted(obstacles):
                    # A pair's fixed-orientation swept result is independent
                    # of which other parts have already been removed.  Cache
                    # it across scheduler rounds; this preserves the exact
                    # continuous SAT proof while making large sets usable by
                    # an interactive parametric frontend.
                    key = (part.instance_id, other_id, a, b)
                    if key not in collision_cache:
                        collision_cache[key] = segment_collision(
                            home[part.instance_id], home[other_id], a, b,
                        )
                    hit = collision_cache[key]
                    if hit is not None:
                        return other_id, segment, hit[0]
            return None

        while remaining:
            # Diagnostics describe this exact seated configuration.  Keeping
            # failures from earlier rounds both obscures the live blockers
            # and turns large sets into an accidental quadratic log sink.
            diagnostics: dict[str, list[str]] = defaultdict(list)
            # In disassembly, no still-seated dependent may remain above the
            # candidate.  Among eligible parts, actual motion decides order.
            eligible = [
                pid for pid in remaining
                if not (outgoing[pid] & remaining)
            ]
            eligible.sort(key=lambda pid: (-old_step[pid], pid))
            selected = None
            lane = len(removal_order)
            for pid in eligible:
                part = by_id[pid]
                obstacles = remaining - {pid}
                for candidate_index, path in enumerate(raw_candidates(part, lane)):
                    collision = first_collision(part, path, obstacles)
                    if collision is None:
                        selected = pid, path
                        break
                    other_id, segment, at = collision
                    diagnostics[pid].append(
                        f"c{candidate_index}/s{segment}@{at:.3f}:{other_id}"
                    )
                if selected is not None:
                    break
            if selected is None:
                detail = "; ".join(
                    f"{pid} attempts [{', '.join(diagnostics[pid])}]"
                    for pid in eligible
                )
                residue = ", ".join(
                    f"{pid}[{by_id[pid].component.type_name}]"
                    for pid in sorted(remaining, key=lambda q: (old_step[q], q))
                )
                return [
                    f"procedural disassembly deadlock after "
                    f"{len(removal_order)}/{len(by_id)} removals; "
                    f"remaining: {residue}; eligible: {detail}"
                ]
            pid, path = selected
            chosen_paths[pid] = path
            removal_order.append(pid)
            remaining.remove(pid)

        install_order = list(reversed(removal_order))
        for step, pid in enumerate(install_order):
            by_id[pid].step = step
            by_id[pid].assembly_path = chosen_paths[pid]
        return []


def _fit_baoer(member: PartInstance, dou: PartInstance) -> None:
    """Cut the documented 隔口包耳 pockets in a through member.

    Four-ear dous retain two 1.5×2-fen barriers in the 顺跳 mouth (double
    for a ludou).  A longitudinal gong crossing that mouth needs matching
    bottom pockets; otherwise a nominally assembled model contains the
    exact 60/240-fen³ collisions those barriers create.  The centres and
    sizes below are solved from the dou parameters, not preset constants.
    """

    dc, mc = dou.component, member.component
    if not getattr(dc, "cross_notch", False) or not hasattr(mc, "notches"):
        return
    # In the straight external-intermediate grammar the baoer walls run
    # across local X and obstruct a member running along the dou's local Y.
    relative = (member.transform.rz - dou.transform.rz) % 180.0
    if abs(relative - 90.0) > 1e-6:
        return
    # Transform the dou centre into the member's local length coordinate.
    dx = dou.transform.offset[0] - member.transform.offset[0]
    dy = dou.transform.offset[1] - member.transform.offset[1]
    theta = math.radians(member.transform.rz)
    centre = math.cos(theta) * dx + math.sin(theta) * dy
    offset = dc.notch_w / 2 + dc.baoer_t / 2
    for sign in (-1.0, 1.0):
        row = (centre + sign * offset, "bottom", dc.baoer_t, dc.baoer_h)
        if row not in mc.notches:
            mc.notches.append(row)
    mc.__post_init__()


_ORTHOGONAL_TIMBERS = {
    "huagong", "nidaogong", "guazigong", "linggong", "mangong",
    "huatouzi_huagong", "fourth_inner_huagong",
    "shuaitou", "timu", "sufang", "zhutoufang", "luohanfang",
    "suantifang", "liaoyanfang", "chenfangtou",
}

_PRESCRIBED_GONG_LAP = {
    "huagong", "dancai_huagong", "fourth_inner_huagong",
    "huatouzi_huagong", "nidaogong", "guazigong", "linggong",
    "mangong",
}


def _local_length_coordinate(part: PartInstance, point: Vec) -> float:
    dx = point[0] - part.transform.offset[0]
    dy = point[1] - part.transform.offset[1]
    theta = math.radians(part.transform.rz)
    return math.cos(theta) * dx + math.sin(theta) * dy


def _local_width_coordinate(part: PartInstance, point: Vec) -> float:
    """World point expressed on a placed member's local cross-stock axis."""

    dx = point[0] - part.transform.offset[0]
    dy = point[1] - part.transform.offset[1]
    theta = math.radians(part.transform.rz)
    return -math.sin(theta) * dx + math.cos(theta) * dy


def _compile_orthogonal_timber_fits(B: _Builder) -> None:
    """Compile the juan-4 crossing-mouth rule into actual reciprocal cuts.

    This is intentionally a closed grammar: only named gong/fang timbers at
    a 90-degree crossing qualify.  It cannot silently bless arbitrary model
    collisions.  Gong-to-gong crossings retain the prescribed 20×5 bottom
    mouth, 8×10 top mouth and one-fen 子陰; other recorded ``隨所用``
    crossings split their real overlap at a deterministic seam.
    """

    from .verify import _combined, _pair_overlap, part_prims

    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    for i, a in enumerate(B.parts):
        if a.component.type_name not in _ORTHOGONAL_TIMBERS:
            continue
        for b in B.parts[i + 1:]:
            if b.component.type_name not in _ORTHOGONAL_TIMBERS:
                continue
            delta = abs((a.transform.rz - b.transform.rz) % 180.0)
            delta = min(delta, 180.0 - delta)
            if abs(delta - 90.0) > 1e-6:
                continue
            aprims, bprims = part_prims(a), part_prims(b)
            volume, _exact = _pair_overlap(aprims, bprims)
            if volume <= 1e-4:
                continue
            transverse, longitudinal = (
                (a, b) if abs(a.transform.rz % 180.0) < 1e-6 else (b, a)
            )
            tc, lc = transverse.component, longitudinal.component
            # Plate-derived profiles are finished manufacturing geometry.
            # A generic collision pass must never make a new mouth in them:
            # if their authored joints do not fit, the strict audit must fail
            # and the source profile/placement must be corrected explicitly.
            if getattr(tc, "source_profile_locked", False) or \
                    getattr(lc, "source_profile_locked", False):
                continue
            # A split Shuai's explicit worked profile is already the final
            # timber, not a rectangular placeholder.  Its multi-member
            # nodes are compiled transactionally after Ang fitting; adding
            # another generic square mouth here can sever that one-fen web.
            if getattr(tc, "solid_profile_spans", []) or \
                    getattr(lc, "solid_profile_spans", []):
                continue
            hybrid_pair = hasattr(tc, "notch_centers") and hasattr(lc, "notches")
            if (not hasattr(tc, "notches") and not hybrid_pair) or \
                    not hasattr(lc, "notches"):
                continue
            tb, lb = transverse.mesh().bounds(), longitudinal.mesh().bounds()
            # Solve the seam from the *actual intersecting primitives*, not
            # whole-part bounds.  At a three-member ang/gong/shuaitou node,
            # a prior sloped mouth raises the local overlap several fen above
            # the stock base; a nominal seam there would erase one member.
            cells: list[tuple[float, float]] = []
            for ap in aprims:
                aa = _combined([ap])
                for bp in bprims:
                    cell_volume, _ = _pair_overlap([ap], [bp])
                    if cell_volume <= 1e-6:
                        continue
                    bb = _combined([bp])
                    cells.append((max(aa[0][2], bb[0][2]),
                                  min(aa[1][2], bb[1][2])))
            if not cells:
                continue
            # A constant horizontal half-lap must lie inside every local
            # overlap cell.  Where no common interval exists, this grammar
            # cannot safely manufacture a stepped seam.
            zlo, zhi = max(row[0] for row in cells), \
                min(row[1] for row in cells)
            if zhi <= zlo + 1e-6:
                continue

            gong_pair = transverse.component.type_name in _PRESCRIBED_GONG_LAP and \
                longitudinal.component.type_name in _PRESCRIBED_GONG_LAP
            preferred = transverse.transform.offset[2] + 5.0
            # One side of a canonical 5/10-fen gong crossing is often
            # already authored by its component factory.  The residual
            # overlap then ends *at* the prescribed seam.  Treat that exact
            # boundary as the missing reciprocal mouth, not as evidence for
            # an invented 2.5/12.5 split.
            prescribed_boundary = gong_pair and \
                zlo - 1e-6 <= preferred <= zhi + 1e-6
            seam = preferred if prescribed_boundary or \
                zlo + 1e-6 < preferred < zhi - 1e-6 else (zlo + zhi) / 2
            theight = float(getattr(tc, "height", getattr(tc, "body_height", 0.0)))
            crossing = (longitudinal.transform.offset[0],
                        transverse.transform.offset[1], seam)
            tx = _local_length_coordinate(transverse, crossing)
            lx = _local_length_coordinate(longitudinal, crossing)
            if gong_pair:
                tdepth = seam - transverse.transform.offset[2]
                ldepth = longitudinal.transform.offset[2] + lc.height - seam
                if not (0 < tdepth < theight and 0 < ldepth < lc.height):
                    continue
                trow = (tx, "bottom", 20.0, tdepth)
                lrow = (lx, "top", 8.0, ldepth)
                if hasattr(tc, "ziyin"):
                    tc.ziyin = True
            else:
                # Plain ties and the shuaitou/timu system are assigned by
                # elevation, not by X/Y orientation: the lower stock loses
                # material from its top, the upper stock from its bottom.
                # The previous orientation-only rule cut 18 fen out of an
                # outer shuaitou merely because a timu crossed above it,
                # destroying the intended shuaitou/linggong bearing.
                tbase, ttop = transverse.transform.offset[2], \
                    transverse.transform.offset[2] + theight
                lbase, ltop = longitudinal.transform.offset[2], \
                    longitudinal.transform.offset[2] + lc.height
                # Juan 5 defines 衬方头 as the packing tie on the Shuai's
                # back.  At an equal-elevation crossing it is therefore the
                # carried/upper stock and must open from its underside.  The
                # prior <= tie-break cut its top, after which the Ang-following
                # underside erased the remaining web in five-puzuo.
                if tc.type_name == "chenfangtou":
                    td, ld = seam - tbase, ltop - seam
                    trow = (tx, "bottom", float(lc.width), td)
                    lrow = (lx, "top", float(tc.width), ld)
                elif lc.type_name == "chenfangtou":
                    td, ld = ttop - seam, seam - lbase
                    trow = (tx, "top", float(lc.width), td)
                    lrow = (lx, "bottom", float(tc.width), ld)
                elif (tbase + ttop) <= (lbase + ltop):
                    td, ld = ttop - seam, seam - lbase
                    trow = (tx, "top", float(lc.width), td)
                    lrow = (lx, "bottom", float(tc.width), ld)
                else:
                    td, ld = seam - tbase, ltop - seam
                    trow = (tx, "bottom", float(lc.width), td)
                    lrow = (lx, "top", float(tc.width), ld)
                if not (0 < td < theight and 0 < ld < lc.height):
                    continue
            if hybrid_pair:
                # The asymmetric 华头子/华栱 stock has two different cut
                # representations: its documented 20×5 underside mouths
                # live in ``notch_centers`` while fitted upper mouths carry
                # an explicit ceiling.  Respect the solved face instead of
                # always writing an underside notch.  The latter left both
                # members' upper cores coincident in the N7/N8 wall stack.
                _cx, face, width, depth = trow
                if face == "bottom":
                    if abs(width - tc.notch_width) > 1e-6 or \
                            abs(depth - tc.notch_depth) > 1e-6:
                        # This stock grammar currently has only the
                        # prescribed 20×5 underside mouth.  Do not silently
                        # manufacture a different cut.
                        continue
                    if tx not in tc.notch_centers:
                        tc.notch_centers.append(tx)
                else:
                    row = (tx, width, theight - depth)
                    if row not in tc.top_notches:
                        tc.top_notches.append(row)
            elif trow not in tc.notches:
                tc.notches.append(trow)
            if lrow not in lc.notches:
                lc.notches.append(lrow)
            tc.__post_init__()
            lc.__post_init__()
            pair = frozenset((transverse.instance_id, longitudinal.instance_id))
            if pair not in existing:
                # The member cut from its underside is physically above the
                # member cut from its top.  Installation and disassembly
                # therefore follow the solved faces, not an arbitrary X/Y
                # preference: lower stock first, upper stock second.
                carried, mate = (
                    (transverse, longitudinal)
                    if trow[1] == "bottom"
                    else (longitudinal, transverse)
                )
                B.joint(
                    carried, mate, "crossing-registration",
                    min_area=0.0, axis=None, dimension=0, load=False,
                    evidence="mechanical",
                    sources=("YZF-J4-JOINERY",),
                    note=("reciprocal mouth compiled from the placed timbers; "
                          "incidental crossings do not establish a gravity path"),
                )
                existing.add(pair)


def _ang_band(prims, x0: float, x1: float) -> tuple[float, float] | None:
    """Exact Z envelope of an ang's recorded primitives over an X band."""

    lows, highs = [], []
    for kind, prim in prims:
        if kind == "box":
            lo, hi = prim
            if min(x1, hi[0]) <= max(x0, lo[0]) + 1e-9:
                continue
            lows.append(lo[2]); highs.append(hi[2])
        elif kind == "xtrap":
            xa, xb, _y0, _y1, b0, b1, t0, t1 = prim
            lo, hi = max(x0, xa), min(x1, xb)
            if hi <= lo + 1e-9:
                continue
            def value(v0, v1, x):
                return v0 if abs(xb - xa) < 1e-9 else \
                    v0 + (v1 - v0) * (x - xa) / (xb - xa)
            lows.extend((value(b0, b1, lo), value(b0, b1, hi)))
            highs.extend((value(t0, t1, lo), value(t0, t1, hi)))
    return (min(lows), max(highs)) if lows else None


def _ang_at(prims, x: float) -> tuple[float, float] | None:
    """Exact lower/upper ang envelope at one world-X coordinate."""

    lows, highs = [], []
    for kind, prim in prims:
        if kind == "box":
            lo, hi = prim
            if lo[0] - 1e-7 <= x <= hi[0] + 1e-7:
                lows.append(lo[2]); highs.append(hi[2])
        elif kind == "xtrap":
            xa, xb, _y0, _y1, b0, b1, t0, t1 = prim
            if xa - 1e-7 <= x <= xb + 1e-7:
                q = 0.0 if abs(xb - xa) < 1e-12 else \
                    max(0.0, min(1.0, (x - xa) / (xb - xa)))
                lows.append(b0 + (b1 - b0) * q)
                highs.append(t0 + (t1 - t0) * q)
    return (min(lows), max(highs)) if lows else None


def _ang_envelope_segments(prims, x0: float, x1: float) -> list[tuple]:
    """Piecewise-linear outside envelope of an ang across a world-X band.

    The first-ang bearing pad intentionally puts a kink in the natural
    sloping underside.  Sampling just the two ends turns that real surface
    into one false diagonal.  This routine retains every primitive boundary
    and every lower/upper-envelope switch, so the generated receiver mouth
    is face-coincident over its complete width.
    """

    specs: list[tuple[float, float, float, float, float, float]] = []
    for kind, prim in prims:
        if kind == "box":
            lo, hi = prim
            a, b = max(x0, lo[0]), min(x1, hi[0])
            if b > a + 1e-9:
                specs.append((a, b, lo[2], lo[2], hi[2], hi[2]))
        elif kind == "xtrap":
            xa, xb, _y0, _y1, b0, b1, t0, t1 = prim
            a, b = max(x0, xa), min(x1, xb)
            if b <= a + 1e-9:
                continue

            def at(v0, v1, x):
                return v0 if abs(xb - xa) < 1e-12 else \
                    v0 + (v1 - v0) * (x - xa) / (xb - xa)

            specs.append((a, b, at(b0, b1, a), at(b0, b1, b),
                          at(t0, t1, a), at(t0, t1, b)))
    if not specs:
        return []

    def value(spec, upper: bool, x: float) -> float:
        a, b = spec[0], spec[1]
        v0, v1 = spec[4:6] if upper else spec[2:4]
        q = 0.0 if b <= a + 1e-12 else (x - a) / (b - a)
        return v0 + (v1 - v0) * q

    cuts = {x0, x1}
    for spec in specs:
        cuts |= {spec[0], spec[1]}
    for i, left in enumerate(specs):
        for right in specs[i + 1:]:
            a, b = max(left[0], right[0]), min(left[1], right[1])
            if b <= a + 1e-12:
                continue
            for upper in (False, True):
                d0 = value(left, upper, a) - value(right, upper, a)
                d1 = value(left, upper, b) - value(right, upper, b)
                if d0 * d1 < -1e-12:
                    cuts.add(a + (b - a) * (-d0) / (d1 - d0))

    result: list[tuple] = []
    xs = sorted(x for x in cuts if x0 - 1e-9 <= x <= x1 + 1e-9)
    for a, b in zip(xs, xs[1:]):
        if b <= a + 1e-9:
            continue
        mid = (a + b) / 2
        active = [spec for spec in specs
                  if spec[0] - 1e-9 < mid < spec[1] + 1e-9]
        if not active:
            continue
        result.append((
            a, b,
            min(value(spec, False, a) for spec in active),
            min(value(spec, False, b) for spec in active),
            max(value(spec, True, a) for spec in active),
            max(value(spec, True, b) for spec in active),
        ))
    return result


def _compile_source_bounded_ang_nodes(
        B: _Builder, ang_parts: list[PartInstance]
) -> tuple[list[str], set[frozenset[str]]]:
    """Compile counted-heart crossings without sacrificing the ang stock.

    Juan 4 prescribes a two-fen square/oblique mouth in the ang body and a
    one-fen side rebate.  The former implementation instead chose whichever
    *full-width* top/bottom subtraction left the larger remnant.  On the first
    eight-puzuo ang that removed up to fourteen of the fifteen fen and then
    let a zero-overlap test certify the result.  This pass makes the historical
    ownership explicit: the ang receives only the two-fen mouth, while the
    orthogonal member receives the reciprocal remainder.

    The returned pair set is fail-closed: the legacy fitter must not rescue a
    rejected source-bounded proposal with its old material-maximising rule.
    """

    from .verify import (_pair_overlap, pair_contact_axes, part_prims,
                         solid_component_count)

    issues: list[str] = []
    protected: set[frozenset[str]] = set()
    declared = {
        frozenset((joint.part_id, joint.mate_id)): index
        for index, joint in enumerate(B.joints)
    }

    def replace_or_add(part: PartInstance, mate: PartInstance, kind: str,
                       area: float, axis: int | None, *, load: bool,
                       dimension: int, note: str,
                       evidence: str = "prescribed",
                       install_order: str | None = None) -> None:
        pair = frozenset((part.instance_id, mate.instance_id))
        index = declared.get(pair)
        sources = ("YZF-J4-ANG", "YZF-PLATE-14-1")
        if index is None:
            B.joint(
                part, mate, kind, min_area=area, axis=axis,
                dimension=dimension, load=load, evidence=evidence,
                sources=sources, note=note, install_order=install_order,
            )
            declared[pair] = len(B.joints) - 1
            return
        B.joints[index] = replace(
            B.joints[index], part_id=part.instance_id,
            mate_id=mate.instance_id, kind=kind, min_area=area, axis=axis,
            contact_dimension=dimension, load_bearing=load,
            evidence=evidence, source_ids=sources, note=note,
            install_order=install_order or (
                "mate-before-part" if load else "motion-solved"
            ),
        )

    for ang in ang_parts:
        # Four-puzuo's 插昂 is the explicit Juan-4 exception: it is clamped
        # between 华头子 and 耍头, not introduced as another counted-heart
        # 下昂 tier.  Its three-member open-mouth grammar is compiled by the
        # legacy/specialized pass below; applying the two-fen lower-Ang rule
        # here produced mutually incompatible Mangong and Shuai cuts.
        if ang.component.type_name == "charu_ang":
            continue
        for other in B.parts:
            if other is ang or other in ang_parts:
                continue
            if getattr(other.component, "source_profile_locked", False):
                continue
            same_axis = abs((other.transform.rz - ang.transform.rz) % 180.0) < 1e-6
            # Parallel worked Shuai/chenfang faces are solved by the dedicated
            # plate-profile transaction later in ``_compile_ang_fits``.
            if same_axis:
                continue
            pair = frozenset((ang.instance_id, other.instance_id))
            existing_index = declared.get(pair)
            existing_joint = B.joints[existing_index] \
                if existing_index is not None else None
            # Named huatouzi/head-dou and successive riding-dou seats already
            # own explicit generated geometry; they are not incidental
            # counted-heart crossings.
            if existing_joint is not None and existing_joint.kind in {
                    "bearing", "riding-notch"}:
                continue

            aprims = part_prims(ang)
            volume, _exact = _pair_overlap(aprims, part_prims(other))
            if volume <= 1e-4:
                continue

            oc = other.component
            abounds, obounds = ang.mesh().bounds(), other.mesh().bounds()
            x0 = max(abounds[0][0], obounds[0][0])
            x1 = min(abounds[1][0], obounds[1][0])
            if x1 <= x0 + 1e-7:
                continue
            band = _ang_band(aprims, x0, x1)
            if band is None:
                continue
            # Juan 4's two-fen counted-heart mouth belongs to the gong/dou
            # jump grammar.  Longitudinal tie fangs such as luohanfang are
            # not counted jump members; their incidental tail proximity is
            # handled by the receiver-only 随所用 fit below.  Treating every
            # object with an ``ang_fits`` field as a counted gong was the
            # source of false failures and unnecessary ang cuts.
            if hasattr(oc, "ang_fits") and \
                    oc.type_name not in _PRESCRIBED_GONG_LAP:
                continue
            protected.add(pair)

            if hasattr(oc, "ang_fits") and \
                    abs(other.transform.rz % 180.0 - 90.0) < 1e-6:
                old_mouths = list(getattr(ang.component, "counted_mouths", []))
                old_center = getattr(oc, "center_notch", None)
                old_notches = list(getattr(oc, "notches", []))
                old_slots = list(getattr(oc, "slots", []))
                old_fits = list(oc.ang_fits)

                centre = (x0 + x1) / 2 - ang.transform.offset[0]
                run = x1 - x0
                ang_mid = sum(band) / 2
                receiver_mid = (max(obounds[0][2], band[0]) +
                                min(obounds[1][2], band[1])) / 2
                mouth_side = "top" if receiver_mid >= ang_mid else "bottom"
                mouth = (centre, run, mouth_side, 2.0)
                if mouth not in ang.component.counted_mouths:
                    ang.component.counted_mouths.append(mouth)
                ang.component.__post_init__()
                fitted_ang = part_prims(ang)

                local_x = _local_length_coordinate(
                    other, (ang.transform.offset[0], ang.transform.offset[1], 0.0)
                )
                receiver_run = float(ang.component.width)

                def overlaps_station(center: float, width: float) -> bool:
                    return min(center + width / 2,
                               local_x + receiver_run / 2) > max(
                                   center - width / 2,
                                   local_x - receiver_run / 2,
                               ) + 1e-7

                if old_center and overlaps_station(
                        float(getattr(oc, "notch_x", 0.0)),
                        float(getattr(oc, "center_notch_w", 0.0))):
                    oc.center_notch = None
                oc.notches = [
                    row for row in old_notches
                    if not overlaps_station(float(row[0]), float(row[2]))
                ]
                oc.slots = [
                    row for row in old_slots
                    if not overlaps_station(float(row[0]), float(row[1]))
                ]

                spans = _ang_envelope_segments(fitted_ang, obounds[0][0],
                                               obounds[1][0])
                fit_side = "bottom" if mouth_side == "top" else "top"
                base = other.transform.offset[2]
                fits = []
                for wx0, wx1, low0, low1, high0, high1 in spans:
                    y0 = _local_width_coordinate(
                        other, (wx0, other.transform.offset[1], 0.0),
                    )
                    y1 = _local_width_coordinate(
                        other, (wx1, other.transform.offset[1], 0.0),
                    )
                    za, zb = (high0, high1) if fit_side == "bottom" else \
                        (low0, low1)
                    if y1 < y0:
                        y0, y1, za, zb = y1, y0, zb, za
                    fits.append((local_x, receiver_run, fit_side, y0, y1,
                                 za - base, zb - base))
                oc.ang_fits.extend(row for row in fits if row not in oc.ang_fits)
                oc.__post_init__()

                try:
                    residual, _ = _pair_overlap(part_prims(ang), part_prims(other))
                    connected = solid_component_count(ang) == 1 and \
                        solid_component_count(other) == 1
                except ValueError:
                    residual, connected = float("inf"), False
                axes = pair_contact_axes(ang, other) if connected and \
                    residual <= 1e-4 else {}
                structural = {axis: area for axis, area in axes.items()
                              if axis in {2, 3} and area >= 1.0 - 1e-6}
                if connected and residual <= 1e-4 and not structural:
                    replace_or_add(
                        other, ang, "counted-ang-clearance", 0.0, None,
                        load=False, dimension=0,
                        note=("source-bounded two-fen counted-heart passage "
                              "clears one connected receiver; its independent "
                              "dou stack carries the load"),
                        install_order="motion-solved",
                    )
                    continue
                if not connected or residual > 1e-4 or not structural:
                    ang.component.counted_mouths = old_mouths
                    ang.component.__post_init__()
                    oc.center_notch = old_center
                    oc.notches = old_notches
                    oc.slots = old_slots
                    oc.ang_fits = old_fits
                    oc.__post_init__()
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: the "
                        "source-bounded 2-fen counted-heart mouth cannot "
                        f"produce one connected reciprocal joint; residual="
                        f"{residual:.4f} fen³"
                    )
                    continue

                axis, area = max(structural.items(), key=lambda item: item[1])
                if mouth_side == "top":
                    carried, mate = other, ang
                    sequence = "ang precedes the member lowered onto its upper mouth"
                else:
                    carried, mate = ang, other
                    sequence = "lower member precedes and carries the ang"
                replace_or_add(
                    carried, mate, f"counted-ang-{mouth_side}-mouth",
                    min(20.0, area), axis, load=True, dimension=2,
                    note=("逐跳计心: ang cut is body-parallel and exactly "
                          f"2 fen deep; reciprocal cut belongs to "
                          f"{other.instance_id}; {sequence}"),
                )
                continue

            if hasattr(oc, "face_l") and hasattr(oc, "bottom_reliefs"):
                # A qixindou above an ang receives an underside-open oblique
                # seat.  It is *not* a through-channel: the latter split the
                # dou into two visual blocks and was the direct cause of the
                # step-52 defect.  Compile the finished ang's exact upper
                # envelope into the dou, retaining its upper ear/ping bridge.
                old_reliefs = list(oc.bottom_reliefs)
                old_channels = list(oc.vertical_channels)
                old_bridges = list(oc.oblique_bridges)
                old_mouths = list(getattr(ang.component, "counted_mouths", []))
                world_x = (max(abounds[0][0], obounds[0][0]),
                           min(abounds[1][0], obounds[1][0]))
                world_y = (max(abounds[0][1], obounds[0][1]),
                           min(abounds[1][1], obounds[1][1]))
                corners = [
                    (_local_length_coordinate(other, (x, y, 0.0)),
                     _local_width_coordinate(other, (x, y, 0.0)))
                    for x in world_x for y in world_y
                ]
                xs, ys = zip(*corners)
                local_x0, local_x1 = min(xs), max(xs)
                envelope = _ang_envelope_segments(
                    part_prims(ang), world_x[0], world_x[1],
                )
                reliefs = []
                for wx0, wx1, _low0, _low1, high0, high1 in envelope:
                    y0 = _local_width_coordinate(
                        other, (wx0, other.transform.offset[1], 0.0),
                    )
                    y1 = _local_width_coordinate(
                        other, (wx1, other.transform.offset[1], 0.0),
                    )
                    # One ten-thousandth fen is below every documented
                    # dimension and far below the verifier's 0.05-fen face
                    # tolerance.  It prevents adjacent analytic cells from
                    # double-counting their shared fitted boundary as a tiny
                    # positive volume; it is manufacturing clearance, not a
                    # change to the historical proportion.
                    z0 = high0 - other.transform.offset[2] + 1e-4
                    z1 = high1 - other.transform.offset[2] + 1e-4
                    if y1 < y0:
                        y0, y1, z0, z1 = y1, y0, z1, z0
                    if y1 <= y0 + 1e-8:
                        continue
                    reliefs.append((
                        (local_x0 + local_x1) / 2,
                        (y0 + y1) / 2,
                        local_x1 - local_x0,
                        y1 - y0,
                        (z0 + z1) / 2,
                        (z1 - z0) / (y1 - y0),
                    ))
                if not reliefs:
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: no exact "
                        "ang envelope exists for the bounded dou seat"
                    )
                    continue
                oc.bottom_reliefs.extend(
                    row for row in reliefs if row not in oc.bottom_reliefs
                )
                oc.__post_init__()
                try:
                    residual, _ = _pair_overlap(part_prims(ang), part_prims(other))
                    connected = solid_component_count(other) == 1
                except ValueError:
                    residual, connected = float("inf"), False
                axes = pair_contact_axes(other, ang) if connected and \
                    residual <= 1e-4 else {}
                structural = {axis: area for axis, area in axes.items()
                              if axis in {2, 3} and area >= 1.0 - 1e-6}
                if structural:
                    axis, area = max(structural.items(), key=lambda item: item[1])
                    replace_or_add(
                        other, ang, "counted-ang-dou-seat",
                        min(20.0, area), axis,
                        load=True, dimension=2, evidence="plate-derived",
                        note=("plate-derived underside-open oblique dou seat "
                              "retains the upper bridge; ang precedes the dou"),
                        install_order="mate-before-part",
                    )
                    continue
                # If the ang fills the complete dou height, a one-sided
                # relief cannot retain an upper bridge.  Juan 4 supplies the
                # reciprocal construction: a two-fen square/oblique mouth in
                # the ang and one connected bridge through the receiver.
                # Roll back the seat and compile that bounded joint instead.
                oc.bottom_reliefs = old_reliefs
                oc.__post_init__()
                base = other.transform.offset[2]
                # Candidate screening uses the complete dou height; the Dou
                # generator clips the bridge to its exact qi taper and
                # directional ear stock before the transaction is accepted.
                core_top = base + float(oc.height)
                preferred = "top" if (
                    (obounds[0][2] + obounds[1][2]) / 2 >= sum(band) / 2
                ) else "bottom"

                def bridge_values(row, side):
                    _wx0, _wx1, low0, low1, high0, high1 = row
                    if side == "bottom":
                        return low0, low1
                    return high0 - 2.0, high1 - 2.0

                def clipped_bridge_area(side):
                    area = 0.0
                    for row in envelope:
                        z0, z1 = bridge_values(row, side)
                        run = row[1] - row[0]
                        cuts = {0.0, 1.0}
                        if abs(z1 - z0) > 1e-12:
                            for boundary in (
                                    base, core_top, base - 2.0,
                                    core_top - 2.0):
                                q = (boundary - z0) / (z1 - z0)
                                if 1e-9 < q < 1.0 - 1e-9:
                                    cuts.add(q)

                        def retained(q):
                            value = z0 + (z1 - z0) * q
                            return max(0.0, min(value + 2.0, core_top) -
                                       max(value, base))

                        points = sorted(cuts)
                        area += sum(
                            (retained(a) + retained(b)) / 2 * (b - a) * run
                            for a, b in zip(points, points[1:])
                        )
                    return area

                candidates = [preferred,
                              "bottom" if preferred == "top" else "top"]
                scores = {side: clipped_bridge_area(side)
                          for side in candidates}
                feasible = sorted(
                    (side for side in candidates
                     if scores[side] >= 1.0 - 1e-6),
                    key=lambda side: (-scores[side],
                                      0 if side == preferred else 1),
                )
                if not feasible:
                    # At a shallow dou-corner encounter there may be less than
                    # one square fen available for a reciprocal bridge.  Juan
                    # 4's two-fen Ang mouth can still supply the complete
                    # clearance without inventing a floating sliver in the
                    # dou.  Try both prescribed open faces transactionally;
                    # retain one only when the Ang stays connected and the
                    # exact interference is eliminated.
                    clearance_side = None
                    for side in candidates:
                        ang.component.counted_mouths = list(old_mouths)
                        trial = (
                            (world_x[0] + world_x[1]) / 2 -
                            ang.transform.offset[0],
                            world_x[1] - world_x[0], side, 2.0,
                        )
                        if trial not in ang.component.counted_mouths:
                            ang.component.counted_mouths.append(trial)
                        ang.component.__post_init__()
                        trial_residual, _ = _pair_overlap(
                            part_prims(ang), part_prims(other),
                        )
                        if solid_component_count(ang) == 1 and \
                                trial_residual <= 1e-4:
                            clearance_side = side
                            break
                    if clearance_side is not None:
                        replace_or_add(
                            other, ang, "counted-ang-dou-clearance",
                            0.0, None, load=False, dimension=0,
                            evidence="prescribed",
                            note=("shallow dou-corner encounter is cleared by "
                                  f"the source-bounded two-fen Ang "
                                  f"{clearance_side} mouth; no disconnected "
                                  "receiver bridge is fabricated"),
                            install_order="motion-solved",
                        )
                        continue
                    ang.component.counted_mouths = old_mouths
                    ang.component.__post_init__()
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: neither "
                        "source-bounded two-fen reciprocal bridge fits inside "
                        "the dou qi+ping core"
                    )
                    continue
                mouth_side = feasible[0]
                mouth = (
                    (world_x[0] + world_x[1]) / 2 - ang.transform.offset[0],
                    world_x[1] - world_x[0], mouth_side, 2.0,
                )
                if mouth not in ang.component.counted_mouths:
                    ang.component.counted_mouths.append(mouth)
                ang.component.__post_init__()
                fitted_envelope = _ang_envelope_segments(
                    part_prims(ang), world_x[0], world_x[1],
                )
                channel = (
                    (local_x0 + local_x1) / 2,
                    (min(ys) + max(ys)) / 2,
                    local_x1 - local_x0,
                    max(ys) - min(ys),
                )
                if channel not in oc.vertical_channels:
                    oc.vertical_channels.append(channel)
                bridge_rows = []
                for row in fitted_envelope:
                    wx0, wx1 = row[0], row[1]
                    if mouth_side == "bottom":
                        # The final fitted lower face is the *top* of the
                        # two-fen void.  Existing overlapping mouths may
                        # already have raised it, so derive from the finished
                        # ang instead of adding another two fen to stale stock.
                        z0, z1 = row[2] - 2.0, row[3] - 2.0
                    else:
                        # Conversely, the final fitted upper face is the
                        # bottom of the top-mouth void.
                        z0, z1 = row[4], row[5]
                    y0 = _local_width_coordinate(
                        other, (wx0, other.transform.offset[1], 0.0),
                    )
                    y1 = _local_width_coordinate(
                        other, (wx1, other.transform.offset[1], 0.0),
                    )
                    if y1 < y0:
                        y0, y1, z0, z1 = y1, y0, z1, z0
                    if mouth_side == "top":
                        # Move the receiver a numerical hair away from the
                        # newly exposed ang ceiling; face tolerance still
                        # measures the intended bearing without overlap.
                        z0 += 1e-4
                        z1 += 1e-4
                    bridge_rows.append((
                        channel[0], (y0 + y1) / 2, channel[2], y1 - y0,
                        (z0 + z1) / 2 - base,
                        (z1 - z0) / (y1 - y0), 2.0 - 1e-4,
                    ))
                oc.oblique_bridges.extend(
                    row for row in bridge_rows if row not in oc.oblique_bridges
                )
                oc.__post_init__()
                try:
                    residual, _ = _pair_overlap(
                        part_prims(ang), part_prims(other),
                    )
                    connected = solid_component_count(other) == 1 and \
                        solid_component_count(ang) == 1
                    axes = pair_contact_axes(other, ang) if connected and \
                        residual <= 1e-4 else {}
                except ValueError:
                    residual, connected, axes = float("inf"), False, {}
                structural = {axis: area for axis, area in axes.items()
                              if axis in {2, 3} and area >= 1.0 - 1e-6}
                if not connected or residual > 1e-4 or not structural:
                    ang.component.counted_mouths = old_mouths
                    ang.component.__post_init__()
                    oc.vertical_channels = old_channels
                    oc.oblique_bridges = old_bridges
                    oc.__post_init__()
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: the "
                        "source-bounded two-fen dou bridge cannot form one "
                        f"connected reciprocal joint; residual={residual:.4f} fen³"
                    )
                    continue
                axis, area = max(structural.items(), key=lambda item: item[1])
                if mouth_side == "bottom":
                    carried, mate = ang, other
                    sequence = "dou precedes and carries the ang"
                else:
                    carried, mate = other, ang
                    sequence = "ang precedes and carries the dou"
                replace_or_add(
                    carried, mate, f"counted-ang-dou-{mouth_side}-bridge",
                    min(20.0, area), axis, load=True, dimension=2,
                    evidence="plate-derived",
                    note=("juan-4 two-fen ang mouth receives one connected "
                          f"oblique dou bridge; {sequence}"),
                    install_order="mate-before-part",
                )
                continue

            issues.append(
                f"{other.instance_id} × {ang.instance_id}: no source-bounded "
                "ang interface generator is registered for this crossing"
            )

    return issues, protected


def _compile_ang_fits(B: _Builder, ang_parts: list[PartInstance]) -> list[str]:
    """Cut continuous, explicit passages wherever a documented ang crosses.

    Longitudinal gongs receive the documented ``随所用`` replacement mouth:
    a reciprocal sloping top or underside which is face-coincident with the
    ang.  It replaces the ordinary square half-lap at that station instead
    of stacking a through slot on it.  Dous, which cannot be severed into
    anonymous solids, receive a fitted ang face.  Parallel
    shuaitou/chenfang timbers are handled by the documented 放过昂身 profile.
    """

    from .verify import (
        _combined,
        _pair_overlap,
        pair_contact_axes,
        part_prims,
        solid_component_count,
    )

    if not ang_parts:
        return []
    issues, source_bounded_pairs = _compile_source_bounded_ang_nodes(
        B, ang_parts,
    )
    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    declared = {
        frozenset((joint.part_id, joint.mate_id)): joint
        for joint in B.joints
    }
    deferred: dict[str, list[PartInstance]] = defaultdict(list)
    for ang in ang_parts:
        aprims = part_prims(ang)
        abounds = ang.mesh().bounds()
        for other in B.parts:
            if other is ang or other in ang_parts:
                continue
            # Locked profiles are invisible to generic fitters.  The named
            # Shuai/Ang rule is the exception: Juan 17 explicitly generates
            # these two pieces from the Ang trends, and the deferred compiler
            # below is their manufacturing definition rather than a repair.
            if getattr(other.component, "source_profile_locked", False) and \
                    other.component.type_name not in {"shuaitou", "chenfangtou"}:
                continue
            obounds = other.mesh().bounds()
            same_axis = abs((other.transform.rz - ang.transform.rz) % 180.0) < 1e-6
            # The split Shuai is *defined* from the complete Ang family, so
            # it must enter the deferred manufacturing pass even when its
            # initial stock happens to clear one Ang.  Collision-gated
            # deferral left the outer half as an unrelated horizontal block
            # and prevented its reciprocal dou/gong mouths from compiling.
            if same_axis and other.component.type_name == "shuaitou":
                if min(abounds[1][0], obounds[1][0]) > \
                        max(abounds[0][0], obounds[0][0]) + 1e-7:
                    deferred[other.instance_id].append(ang)
                continue
            volume, _exact = _pair_overlap(aprims, part_prims(other))
            if volume <= 1e-4:
                continue
            if same_axis and other.component.type_name in {"shuaitou", "chenfangtou"}:
                deferred[other.instance_id].append(ang)
                continue
            x0, x1 = max(abounds[0][0], obounds[0][0]), \
                min(abounds[1][0], obounds[1][0])
            band = _ang_band(aprims, x0, x1)
            if band is None:
                continue
            az0, az1 = band
            oc = other.component
            pair = frozenset((ang.instance_id, other.instance_id))
            if pair in source_bounded_pairs:
                continue
            if hasattr(oc, "ang_fits") and \
                    abs(other.transform.rz % 180.0 - 90.0) < 1e-6:
                # Replace an ordinary square crossing with a complete
                # face-open fitted mouth.  At a three-member dou/gong/Ang
                # node the gong's ordinary dou mouth must remain; removing it
                # would put the gong back through the dou.  If that mouth has
                # left only the prescribed two-fen web, keep it and shape its
                # exposed face to the Ang rather than boring a closed tunnel
                # through either intact timber.
                preserve_ordinary_mouth = False
                if hasattr(oc, "center_notch"):
                    cells = []
                    for ap in aprims:
                        aa = _combined([ap])
                        for op in part_prims(other):
                            cell_volume, _ = _pair_overlap([ap], [op])
                            if cell_volume <= 1e-6:
                                continue
                            oo = _combined([op])
                            cells.append((
                                tuple(max(aa[0][axis], oo[0][axis])
                                      for axis in range(3)),
                                tuple(min(aa[1][axis], oo[1][axis])
                                      for axis in range(3)),
                            ))
                    if cells:
                        world_lo = tuple(min(row[0][axis] for row in cells)
                                         for axis in range(3))
                        world_hi = tuple(max(row[1][axis] for row in cells)
                                         for axis in range(3))
                        web_depth = world_hi[2] - world_lo[2]
                        if web_depth <= 2.0 + 1e-6:
                            preserve_ordinary_mouth = True
                            axis_x, _axis_y, axis_z = ang.transform.offset
                            centre = (world_lo[0] + world_hi[0]) / 2 - axis_x
                            mouth_run = world_hi[0] - world_lo[0]
                            old_top = list(ang.component.top_clearances)
                            old_bottom = list(ang.component.bottom_clearances)
                            proposals = sorted((
                                (az1 - world_hi[2], "bottom",
                                 world_hi[2] - axis_z),
                                (world_lo[2] - az0, "top",
                                 world_lo[2] - axis_z),
                            ), reverse=True)
                            accepted = None
                            for _web, mouth_side, value in proposals:
                                ang.component.top_clearances = list(old_top)
                                ang.component.bottom_clearances = list(old_bottom)
                                target = ang.component.bottom_clearances \
                                    if mouth_side == "bottom" else \
                                    ang.component.top_clearances
                                row = (centre, mouth_run, value)
                                if row not in target:
                                    target.append(row)
                                ang.component.__post_init__()
                                residual, _ = _pair_overlap(
                                    part_prims(ang), part_prims(other),
                                )
                                axes = pair_contact_axes(ang, other)
                                structural = {
                                    axis: area for axis, area in axes.items()
                                    if axis in {2, 3}
                                }
                                if solid_component_count(ang) == 1 and \
                                        residual <= 1e-4 and structural:
                                    contact_axis, area = max(
                                        structural.items(),
                                        key=lambda item: item[1],
                                    )
                                    if area >= 1.0 - 1e-6:
                                        accepted = mouth_side, contact_axis, area
                                        break
                            if accepted is not None:
                                mouth_side, contact_axis, area = accepted
                                aprims = part_prims(ang)
                                abounds = ang.mesh().bounds()
                                if mouth_side == "bottom":
                                    carried, mate = ang, other
                                    sequence = "gong and its dou precede the Ang"
                                else:
                                    carried, mate = other, ang
                                    sequence = "Ang precedes the crossing gong"
                                note = (
                                    "逐跳计心造: face-open square/oblique Ang "
                                    f"mouth receives the {web_depth:.3f}-fen "
                                    f"surviving gong web; {sequence}"
                                )
                                replacement = next((
                                    index for index, joint in enumerate(B.joints)
                                    if frozenset((joint.part_id,
                                                  joint.mate_id)) == pair
                                ), None)
                                if replacement is not None:
                                    B.joints[replacement] = replace(
                                        B.joints[replacement],
                                        part_id=carried.instance_id,
                                        mate_id=mate.instance_id,
                                        kind="ang-square-open-mouth",
                                        min_area=1.0, axis=contact_axis,
                                        contact_dimension=2,
                                        load_bearing=True,
                                        evidence="prescribed",
                                        source_ids=("YZF-J4-ANG",),
                                        note=note,
                                    )
                                else:
                                    B.joint(
                                        carried, mate,
                                        "ang-square-open-mouth",
                                        min_area=1.0, axis=contact_axis,
                                        dimension=2, load=True,
                                        evidence="prescribed",
                                        sources=("YZF-J4-ANG",), note=note,
                                    )
                                    existing.add(pair)

                                # In this counted-heart sandwich the Gong web
                                # occupies the central sloping dou bed.  The
                                # dou still laterally registers the Ang, but
                                # the vertical load path is dou -> gong -> Ang.
                                # Record that explicit three-member topology
                                # instead of demanding two solids occupy the
                                # same central support surface.
                                for index, joint in enumerate(B.joints):
                                    if joint.kind != "riding-notch" or \
                                            ang.instance_id not in {
                                                joint.part_id, joint.mate_id}:
                                        continue
                                    dou_id = joint.mate_id if \
                                        joint.part_id == ang.instance_id else \
                                        joint.part_id
                                    dou = next((part for part in B.parts
                                                if part.instance_id == dou_id),
                                               None)
                                    if dou is None:
                                        continue
                                    db = dou.mesh().bounds()
                                    if min(db[1][0], world_hi[0]) <= \
                                            max(db[0][0], world_lo[0]) + 1e-6:
                                        continue
                                    supporting_pair = frozenset((
                                        dou.instance_id, other.instance_id,
                                    ))
                                    if not any(
                                        j.load_bearing and
                                        frozenset((j.part_id, j.mate_id)) ==
                                        supporting_pair for j in B.joints
                                    ):
                                        issues.append(
                                            f"{ang.instance_id}: counted-heart "
                                            "Gong web has no load-bearing dou"
                                        )
                                        continue
                                    registration = pair_contact_axes(ang, dou)
                                    if registration:
                                        reg_axis, reg_area = max(
                                            registration.items(),
                                            key=lambda item: item[1],
                                        )
                                        dimension, minimum = 2, min(4.0, reg_area)
                                    else:
                                        reg_axis, dimension, minimum = None, 0, 0.0
                                    B.joints[index] = replace(
                                        joint,
                                        kind="riding-dou-registration",
                                        min_area=minimum, axis=reg_axis,
                                        contact_dimension=dimension,
                                        load_bearing=False,
                                        note=("counted-heart Gong web occupies "
                                              "the central sloping bed; load "
                                              "path is dou→gong→Ang"),
                                    )
                                continue

                            ang.component.top_clearances = old_top
                            ang.component.bottom_clearances = old_bottom
                            ang.component.__post_init__()

                local_x = _local_length_coordinate(
                    other, (ang.transform.offset[0], ang.transform.offset[1], 0.0)
                )
                run = float(ang.component.width)
                receiver_x0, receiver_x1 = obounds[0][0], obounds[1][0]
                envelope_spans = _ang_envelope_segments(
                    aprims, receiver_x0, receiver_x1,
                )
                if not envelope_spans or any(
                            right[0] > left[1] + 1e-6
                            for left, right in zip(envelope_spans,
                                                   envelope_spans[1:])
                        ):
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: ang envelope "
                        "is discontinuous inside the actual crossing band"
                    )
                    continue

                base = other.transform.offset[2]
                height = float(getattr(
                    oc, "height", obounds[1][2] - obounds[0][2],
                ))
                top_face = [value - base for span in envelope_spans
                            for value in span[4:6]]
                bottom_face = [value - base for span in envelope_spans
                               for value in span[2:4]]
                bottom_web = min(height - value for value in top_face)
                top_web = min(bottom_face)
                viable = []
                if bottom_web > 0.05:
                    viable.append((bottom_web, "bottom"))
                if top_web > 0.05:
                    viable.append((top_web, "top"))
                if not viable:
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: no connected "
                        "top/bottom stock remains for a 随所用 ang mouth"
                    )
                    continue
                # Usually only one face is physically possible.  If a very
                # shallow intersection permits both, retain the larger web;
                # this is a deterministic material-preservation rule, not a
                # display heuristic.
                _web, side = max(viable, key=lambda row: row[0])

                old_center = getattr(oc, "center_notch", None)
                old_notches = list(getattr(oc, "notches", []))
                old_slots = list(getattr(oc, "slots", []))
                old_fits = list(oc.ang_fits)

                def overlaps(center: float, width: float) -> bool:
                    return min(center + width / 2, local_x + run / 2) > \
                        max(center - width / 2, local_x - run / 2) + 1e-7

                if not preserve_ordinary_mouth and old_center and overlaps(
                        float(getattr(oc, "notch_x", 0.0)),
                        float(getattr(oc, "center_notch_w", 0.0))):
                    oc.center_notch = None
                if not preserve_ordinary_mouth:
                    oc.notches = [
                        row for row in old_notches
                        if not overlaps(float(row[0]), float(row[2]))
                    ]
                    oc.slots = [
                        row for row in old_slots
                        if not overlaps(float(row[0]), float(row[1]))
                    ]
                fits = []
                for wx0, wx1, low0, low1, high0, high1 in envelope_spans:
                    y0 = _local_width_coordinate(
                        other, (wx0, other.transform.offset[1], 0.0),
                    )
                    y1 = _local_width_coordinate(
                        other, (wx1, other.transform.offset[1], 0.0),
                    )
                    z0, z1 = (high0, high1) if side == "bottom" else \
                        (low0, low1)
                    if y1 < y0:
                        y0, y1, z0, z1 = y1, y0, z1, z0
                    fits.append((local_x, run, side, y0, y1,
                                 z0 - base, z1 - base))
                for fit in fits:
                    if fit not in oc.ang_fits:
                        oc.ang_fits.append(fit)
                oc.__post_init__()

                if solid_component_count(other) != 1:
                    oc.center_notch = old_center
                    oc.notches = old_notches
                    oc.slots = old_slots
                    oc.ang_fits = old_fits
                    oc.__post_init__()
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: fitted ang "
                        "mouth would disconnect the receiver"
                    )
                    continue
                residual, _exact = _pair_overlap(part_prims(other), aprims)
                if residual > 1e-4:
                    oc.center_notch = old_center
                    oc.notches = old_notches
                    oc.slots = old_slots
                    oc.ang_fits = old_fits
                    oc.__post_init__()
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: fitted ang "
                        f"mouth leaves {residual:.4f} fen³ interference"
                    )
                    continue
                if side == "bottom":
                    carried, mate = other, ang
                    sequence = "gong lifted from fitted ang back"
                else:
                    carried, mate = ang, other
                    sequence = "ang hoisted from fitted gong mouth"
                axes = {
                    axis: area for axis, area in
                    pair_contact_axes(other, ang).items()
                    if axis in {2, 3}
                }
                if not axes or max(axes.values()) < 1.0 - 1e-6:
                    issues.append(
                        f"{other.instance_id} × {ang.instance_id}: "
                        "worked mouth clears the solids but leaves no "
                        "positive face registration"
                    )
                    continue
                contact_axis, contact_area = max(
                    axes.items(), key=lambda row: row[1]
                )
                note = (
                    "随所用 reciprocal face compiled from the placed ang, "
                    "including level bearing shoulders where the plate "
                    f"profile kinks; exact face {contact_area:.3f} fen²; "
                    f"{sequence}"
                )
                replacement = next((
                    index for index, joint in enumerate(B.joints)
                    if frozenset((joint.part_id, joint.mate_id)) == pair
                ), None)
                if replacement is not None:
                    B.joints[replacement] = replace(
                        B.joints[replacement],
                        part_id=carried.instance_id,
                        mate_id=mate.instance_id,
                        kind="ang-worked-mouth", min_area=1.0,
                        axis=contact_axis, contact_dimension=2,
                        load_bearing=True, evidence="prescribed",
                        source_ids=("YZF-J4-ANG", "YZF-J4-JOINERY"),
                        note=note,
                    )
                else:
                    B.joint(
                        carried, mate, "ang-worked-mouth", min_area=1.0,
                        axis=contact_axis, dimension=2, load=True,
                        evidence="prescribed",
                        sources=("YZF-J4-ANG", "YZF-J4-JOINERY"),
                        note=note,
                    )
                    existing.add(pair)
                continue

            # A named head/bearing dou already owns a generated seat on the
            # ang; do not reinterpret that load interface as a collision.
            # At an incidental counted-heart qixin crossing the ang receives
            # an OPEN square/oblique mouth from the appropriate face.  Juan 4
            # says ``于昂身开方斜口``; it does not describe a closed internal
            # hole around an already seated dou.  The latter may look clear
            # when assembled but is mechanically impossible to insert or
            # withdraw as one timber.
            if hasattr(oc, "face_l"):
                if pair in existing:
                    joint = declared.get(pair)
                    if joint is not None and joint.kind == "bearing" and \
                            joint.part_id == other.instance_id:
                        centre = (x0 + x1) / 2 - ang.transform.offset[0]
                        run = x1 - x0
                        row = (centre, run,
                               obounds[0][2] - ang.transform.offset[2])
                        old_rows = list(ang.component.top_clearances)
                        if row not in ang.component.top_clearances:
                            ang.component.top_clearances.append(row)
                        ang.component.__post_init__()
                        residual, _ = _pair_overlap(
                            part_prims(ang), part_prims(other),
                        )
                        if solid_component_count(ang) != 1 or residual > 1e-4:
                            ang.component.top_clearances = old_rows
                            ang.component.__post_init__()
                            issues.append(
                                f"{ang.instance_id} × {other.instance_id}: "
                                "level head-dou seat disconnects the ang or "
                                f"leaves {residual:.4f} fen³ interference"
                            )
                        else:
                            aprims = part_prims(ang)
                            abounds = ang.mesh().bounds()
                    continue
                axis_x, _axis_y, axis_z = ang.transform.offset
                centre = (x0 + x1) / 2 - axis_x
                run = x1 - x0
                old_top = list(ang.component.top_clearances)
                old_bottom = list(ang.component.bottom_clearances)

                # Score by the smallest nominal web left on the opposite
                # face.  Every proposal is still checked against the exact
                # generated solid, so a taper that pinches out is rejected.
                candidates = sorted((
                    (az1 - obounds[1][2], "bottom",
                     obounds[1][2] - axis_z),
                    (obounds[0][2] - az0, "top",
                     obounds[0][2] - axis_z),
                ), reverse=True)
                accepted = None
                for _web, side, value in candidates:
                    ang.component.top_clearances = list(old_top)
                    ang.component.bottom_clearances = list(old_bottom)
                    target = ang.component.bottom_clearances \
                        if side == "bottom" else ang.component.top_clearances
                    row = (centre, run, value)
                    if row not in target:
                        target.append(row)
                    ang.component.__post_init__()
                    residual, _ = _pair_overlap(
                        part_prims(ang), part_prims(other),
                    )
                    axes = pair_contact_axes(ang, other)
                    area = axes.get(2, 0.0)
                    if solid_component_count(ang) == 1 and \
                            residual <= 1e-4 and area >= 4.0 - 1e-6:
                        accepted = side, area
                        break

                if accepted is None:
                    ang.component.top_clearances = old_top
                    ang.component.bottom_clearances = old_bottom
                    ang.component.__post_init__()
                    residual, _ = _pair_overlap(
                        part_prims(ang), part_prims(other),
                    )
                    issues.append(
                        f"{ang.instance_id} × {other.instance_id}: no open "
                        "connected ang/dou mouth eliminates the crossing; "
                        f"residual={residual:.4f} fen³"
                    )
                    continue

                side, area = accepted
                aprims = part_prims(ang)
                abounds = ang.mesh().bounds()
                if side == "bottom":
                    carried, mate = ang, other
                    kind = "ang-on-qixindou-open-mouth"
                    sequence = "qixindou seated before ang is lowered"
                else:
                    carried, mate = other, ang
                    kind = "qixindou-on-ang-open-mouth"
                    sequence = "ang seated before qixindou is lowered"
                B.joint(
                    carried, mate, kind, min_area=min(16.0, area),
                    axis=2, dimension=2, load=True,
                    evidence="prescribed",
                    sources=("YZF-J4-ANG", "YZF-J4-DOU",
                             "YZF-J4-SEQUENCE"),
                    note=("open square/oblique counted-heart mouth compiled "
                          "from the placed dou; both parts remain connected; "
                          + sequence),
                )
                existing.add(pair)

    # Sloping worked faces for 耍头/衬方头.  The two halves of the two-ended
    # shuaitou occupy opposite sides of the ang: the inner half is cut down
    # *under* the rising ang tail, while the outer half is cut up *over* the
    # descending ang body.  Treating both as an underside cut erased most of
    # the inner member in seven/eight-puzuo.  Four-puzuo is the documented
    # exception: its one unsplit 耍头 sits wholly above the short 插昂
    # (the ang is 夹于华头子与耍头间), so its underside follows the ang on
    # both sides of the wall line.  Switching faces inside one timber severs
    # it.  Chenfangtou likewise remains an underside fit.
    by_id = {p.instance_id: p for p in B.parts}
    for pid, obstacles in deferred.items():
        receiver = by_id[pid]
        rb = receiver.mesh().bounds()
        split_shuai = receiver.component.type_name == "shuaitou" and not (
            receiver.transform.offset[0] - receiver.component.length / 2 < 0.0 <
            receiver.transform.offset[0] + receiver.component.length / 2
        )
        # The explicit solid-profile compiler is reintroduced only after the
        # reciprocal dou/linggong node is solved as one transaction.  Running
        # it here, before the fixed-point mouth passes, lets later generic
        # clearances cut the finished timber a second time.  Until that node
        # compiler owns both sides, use the conservative span-bounded worked
        # faces below (which still undergo topology and overlap validation).
        # Plate 14-1 keeps both the inner and outer Shuaitou inside an exact
        # 21-fen full-cai stock envelope.  ``斜殺，放過昂身`` is subtractive
        # work on that level stock; it does not bend the member into an Ang-
        # following band or create timber above/below the stock.  The legacy
        # explicit-profile proposal below is retained temporarily for diff
        # isolation but must never originate a canonical member.
        if split_shuai:
            # Juan 17 says the nominal two-ended shuaitou is made as two
            # physical pieces following the upper/lower ang trends.  Juan 30
            # depicts these as head-anchored worked wedges/bands, not as two
            # horizontal blocks with an ang-shaped tunnel removed.  Compile
            # the surviving timber itself from the placed ang faces.
            from .verify import (pair_contact_axes, _pair_overlap, part_prims,
                                 solid_component_count)

            rc = receiver.component
            old_notches = list(rc.notches)
            old_profile = list(getattr(rc, "solid_profile_spans", []))
            old_bottom_controls = list(rc.fit_bottom_controls)
            old_bottom_spans = list(rc.fit_bottom_spans)
            old_top_controls = list(rc.fit_top_controls)
            old_top_spans = list(rc.fit_top_spans)
            # 开口与华栱同 prescribes the 20×5 underside mouth at the
            # terminal linggong.  Earlier generic fixed-point passes may
            # have proposed extra dou/gong reliefs against the imaginary
            # rectangular stock; discard those before solving the real
            # worked profile.  Residual meetings are compiled again from the
            # finished solid later and cannot be silently ignored.
            rc.notches = [
                row for row in rc.notches
                if row[1] == "bottom" and
                abs(float(row[2]) - 20.0) < 1e-7 and
                abs(float(row[3]) - 5.0) < 1e-7
            ]
            worked_notches = list(rc.notches)

            centre = receiver.transform.offset[0]
            world_left = centre - rc.length / 2
            world_right = centre + rc.length / 2
            base = receiver.transform.offset[2]
            height = float(rc.height)
            # Use the complete ang family, not only members which happened
            # to overlap the initial rectangular placeholder.  A worked
            # wedge can move into the next ang's elevation even when that
            # ang did not touch the placeholder, and every final face still
            # has to be checked.
            ranked = sorted(ang_parts, key=lambda part: (
                part.transform.offset[2], part.step, part.instance_id,
            ))

            cuts = {world_left, world_right}
            for nx, _side, width, _depth in rc.notches:
                cuts |= {
                    max(world_left, centre + nx - float(width) / 2),
                    min(world_right, centre + nx + float(width) / 2),
                }
            obstacle_profiles = {part.instance_id: part_prims(part)
                                 for part in ranked}
            for prims in obstacle_profiles.values():
                for span in _ang_envelope_segments(
                        prims, world_left, world_right):
                    cuts |= {span[0], span[1]}

            inner = world_right <= 1e-7
            if inner:
                # The two split pieces follow opposite sides of the Ang
                # family: the outer Shuai rides its upper face, while the
                # inner Shuai stays below the *lowest* Ang.  Plate 14-1's
                # inner member has a level lower datum and worked upper
                # outline; putting it between Ang tiers truncated N6/N7
                # before the terminal Linggong.
                # "Below the Ang" means below the pointwise lowest underside
                # of the complete Ang family.  Choosing the first-created Ang
                # only was not invariant under stock length or jump count and
                # left a real intersection with the second Ang in N8.
                finished_inner = []
                raw_inner = []
                for lower_ang in ranked:
                    lower_prims = obstacle_profiles[lower_ang.instance_id]
                    finished_inner.extend(_ang_envelope_segments(
                        lower_prims, world_left, world_right,
                    ))
                    ac = lower_ang.component
                    if not all(hasattr(ac, name) for name in (
                            "effective_rear", "front_x", "top_z", "height")):
                        continue
                    lo = max(world_left, lower_ang.transform.offset[0] -
                             float(ac.effective_rear))
                    hi = min(world_right, lower_ang.transform.offset[0] +
                             float(ac.front_x))
                    if hi > lo + 1e-9:
                        raw_inner.append((
                            lo, hi,
                            lower_ang.transform.offset[2] + ac.top_z(
                                lo - lower_ang.transform.offset[0]) -
                            float(ac.height),
                            lower_ang.transform.offset[2] + ac.top_z(
                                hi - lower_ang.transform.offset[0]) -
                            float(ac.height),
                        ))

                for spec in finished_inner:
                    cuts |= {spec[0], spec[1]}
                for spec in raw_inner:
                    cuts |= {spec[0], spec[1]}
                inner_faces = [*raw_inner, *finished_inner]

                def lower_value(spec, x, *, raw=False):
                    a, b = spec[:2]
                    if raw:
                        v0, v1 = spec[2:4]
                    else:
                        v0, v1 = spec[2:4]
                    q = 0.0 if b <= a + 1e-12 else (x - a) / (b - a)
                    return v0 + (v1 - v0) * q

                def inner_depth(world_x):
                    return max((float(row[3]) for row in rc.notches
                                if row[1] == "bottom" and
                                abs(world_x - (centre + row[0])) <=
                                  float(row[2]) / 2 + 1e-9), default=0.0)

                # Insert every switch of the pointwise minimum underside so
                # each emitted face remains one exact plane and a real Ang
                # face is retained instead of a chord cut below two lines.
                for index, left_spec in enumerate(inner_faces):
                    for right_spec in inner_faces[index + 1:]:
                        xa = max(left_spec[0], right_spec[0])
                        xb = min(left_spec[1], right_spec[1])
                        if xb <= xa + 1e-12:
                            continue
                        d0 = lower_value(left_spec, xa) - \
                            lower_value(right_spec, xa)
                        d1 = lower_value(left_spec, xb) - \
                            lower_value(right_spec, xb)
                        if d0 * d1 < -1e-12:
                            cuts.add(xa + (xb - xa) * (-d0) / (d1 - d0))

                # Split exactly where the Ang underside reaches the level
                # 21-fen back or the one-fen post-mouth topology floor.
                probe = sorted(x for x in cuts
                               if world_left - 1e-9 <= x <=
                               world_right + 1e-9)
                for xa, xb in zip(probe, probe[1:]):
                    mid = (xa + xb) / 2
                    # Follow the continuous analytic stock underside across
                    # mortises and seats.  A Shuai does not jump between the
                    # disconnected faces left by holes in the Ang; finished
                    # primitives are only a fallback outside that raw line.
                    active = [spec for spec in inner_faces
                              if spec[0] - 1e-9 < mid < spec[1] + 1e-9]
                    for spec in active:
                        for target0, target1 in (
                                (base + height, base + height),
                                (base + inner_depth(xa) + 1.0,
                                 base + inner_depth(xb) + 1.0)):
                            d0 = lower_value(spec, xa) - target0
                            d1 = lower_value(spec, xb) - target1
                            if d0 * d1 < -1e-12:
                                cuts.add(xa + (xb - xa) *
                                         (-d0) / (d1 - d0))

                spans = []
                xs = sorted(x for x in cuts
                            if world_left - 1e-9 <= x <=
                            world_right + 1e-9)
                for xa, xb in zip(xs, xs[1:]):
                    if xb <= xa + 1e-9:
                        continue
                    mid = (xa + xb) / 2
                    active = [spec for spec in inner_faces
                              if spec[0] - 1e-9 < mid < spec[1] + 1e-9]
                    if active:
                        face0 = min(lower_value(spec, xa)
                                    for spec in active)
                        face1 = min(lower_value(spec, xb)
                                    for spec in active)
                        t0, t1 = min(base + height, face0), \
                            min(base + height, face1)
                    else:
                        t0 = t1 = base + height
                    # Plate 14-1 gives the inner Shuai a level lower datum.
                    # Once the descending Ang underside leaves no timber above
                    # that datum (including a prescribed bottom mouth), the
                    # physical split stock ends; it must not be pulled down
                    # into the fourth-Huagong layer merely to preserve a web.
                    b0 = b1 = base
                    web0 = t0 - b0 - inner_depth(xa)
                    web1 = t1 - b1 - inner_depth(xb)
                    if min(web0, web1) <= 1e-7:
                        continue
                    spans.append((
                        xa - centre, xb - centre,
                        b0 - base, b1 - base, t0 - base, t1 - base,
                    ))

                rc.fit_bottom_controls = []
                rc.fit_bottom_spans = []
                rc.fit_top_controls = []
                rc.fit_top_spans = []
                rc.solid_profile_spans = spans
                rc.__post_init__()
                residual = {
                    obstacle.instance_id: _pair_overlap(
                        part_prims(receiver), part_prims(obstacle),
                    )[0]
                    for obstacle in ranked
                }
                candidate_islands = solid_component_count(receiver)
                terminal_ling = None
                by_candidate_id = {part.instance_id: part for part in B.parts}
                for joint in B.joints:
                    if receiver.instance_id not in {
                            joint.part_id, joint.mate_id}:
                        continue
                    other_id = joint.mate_id if \
                        joint.part_id == receiver.instance_id else joint.part_id
                    other = by_candidate_id.get(other_id)
                    if other is not None and \
                            other.component.type_name == "linggong":
                        terminal_ling = other
                        break
                terminal_meet = False
                if terminal_ling is not None:
                    terminal_volume, _ = _pair_overlap(
                        part_prims(receiver), part_prims(terminal_ling),
                    )
                    terminal_meet = terminal_volume > 1e-4 or bool(
                        pair_contact_axes(receiver, terminal_ling)
                    )
                valid = bool(spans) and candidate_islands == 1 and \
                    terminal_meet and \
                    all(value <= 1e-4 for value in residual.values())
                if not valid:
                    # Fall through to the alternate between-Ang candidate
                    # with the same source-prescribed mouth set, not with
                    # stale placeholder cuts from the pre-profile pass.
                    rc.notches = list(worked_notches)
                    rc.fit_bottom_controls = list(old_bottom_controls)
                    rc.fit_bottom_spans = list(old_bottom_spans)
                    rc.fit_top_controls = list(old_top_controls)
                    rc.fit_top_spans = list(old_top_spans)
                    rc.solid_profile_spans = old_profile
                    rc.__post_init__()
                else:
                    for obstacle in ranked:
                        pair = frozenset((receiver.instance_id,
                                          obstacle.instance_id))
                        axes = pair_contact_axes(receiver, obstacle)
                        slope_area = axes.get(3, 0.0)
                        if pair in existing or slope_area <= 1e-6:
                            continue
                        B.joint(
                            receiver, obstacle,
                            "shuaitou-ang-worked-face",
                            min_area=min(5.0, slope_area), axis=3,
                            dimension=2, load=False,
                            evidence="plate-derived",
                            sources=("YZF-J17-INVENTORY",
                                     "YZF-PLATE-14-1"),
                            note=("inner split Shuai upper face follows the "
                                  "lowest Ang underside"),
                        )
                        existing.add(pair)
                    continue
            if inner and len(ranked) < 2:
                # A single-ang inner piece is already handled correctly by
                # the ordinary face rule below; its lower-side shape is not
                # enough evidence to invent a second boundary.
                rc.notches = old_notches
                rc.solid_profile_spans = old_profile
                rc.__post_init__()
            else:
                if inner:
                    lower_prims = obstacle_profiles[ranked[0].instance_id]
                    upper_prims = obstacle_profiles[ranked[1].instance_id]
                    # Insert every exact place where the six-fen corridor
                    # opens/closes.  This makes the point/shoulder at the
                    # worked end an analytic vertex rather than a sample.
                    initial = sorted(cuts)
                    for xa, xb in zip(initial, initial[1:]):
                        if xb <= xa + 1e-9:
                            continue
                        epsilon = (xb - xa) * 1e-7
                        la = _ang_at(lower_prims, xa + epsilon)
                        lb = _ang_at(lower_prims, xb - epsilon)
                        ua = _ang_at(upper_prims, xa + epsilon)
                        ub = _ang_at(upper_prims, xb - epsilon)
                        if None in (la, lb, ua, ub):
                            continue
                        d0, d1 = ua[0] - la[1], ub[0] - lb[1]
                        if d0 * d1 < -1e-12:
                            cuts.add(xa + (xb - xa) * (-d0) / (d1 - d0))
                    # The overlapping Ang corridor can end before the
                    # terminal Linggong.  Juan 4 still requires a 25-fen
                    # Shuai head at that terminal; omitting every interval
                    # with only one/no Ang truncated N6/N7 at the wall side.
                    inner_corridor_start = world_right
                    probe = sorted(x for x in cuts
                                   if world_left - 1e-9 <= x <=
                                   world_right + 1e-9)
                    for xa, xb in zip(probe, probe[1:]):
                        mid = (xa + xb) / 2
                        ma = _ang_at(lower_prims, mid)
                        mb = _ang_at(upper_prims, mid)
                        if ma is not None and mb is not None and \
                                mb[0] > ma[1] + 1e-7:
                            inner_corridor_start = min(inner_corridor_start,
                                                       xa)
                    inner_transition_start = inner_corridor_start
                    inner_join = None
                    inner_transition_origin = (base, base + height)
                    if inner_corridor_start < world_right - 1e-8:
                        lower_join = _ang_at(lower_prims,
                                             inner_corridor_start)
                        upper_join = _ang_at(upper_prims,
                                             inner_corridor_start)
                        if lower_join is not None and upper_join is not None:
                            inner_join = (lower_join[1], upper_join[0])
                            separation = max(
                                0.0,
                                base - inner_join[1],
                                inner_join[0] - (base + height),
                            )
                            slope = max((float(getattr(part.component,
                                                       "slope", 0.0))
                                         for part in ranked), default=0.0)
                            if separation > 1e-8 and slope > 1e-8:
                                inner_transition_start = max(
                                    world_left,
                                    inner_corridor_start - separation / slope,
                                )
                                cuts.add(inner_transition_start)
                            lower_origin = _ang_at(
                                lower_prims, inner_transition_start,
                            )
                            origin_bottom = base if lower_origin is None else \
                                max(base, lower_origin[1])
                            origin_depth = max((
                                float(row[3]) for row in rc.notches
                                if row[1] == "bottom" and
                                abs(inner_transition_start -
                                    (centre + row[0])) <=
                                float(row[2]) / 2 + 1e-9
                            ), default=0.0)
                            inner_transition_origin = (
                                origin_bottom,
                                max(base + height,
                                    origin_bottom + origin_depth + 1.0),
                            )
                else:
                    face_prims = [primitive
                                  for values in obstacle_profiles.values()
                                  for primitive in values]
                    # A Shuai follows the continuous Ang *stock trend*, not
                    # the holes subsequently cut through that stock.  Exact
                    # finished envelopes preserve pads and shoulders, while
                    # the natural analytic top lines bridge mortises which
                    # would otherwise split one Shuai into several islands.
                    finished_outer = _ang_envelope_segments(
                        face_prims, world_left, world_right,
                    )
                    raw_outer = []
                    for obstacle in ranked:
                        ac = obstacle.component
                        if not all(hasattr(ac, name) for name in (
                                "effective_rear", "front_x", "top_z")):
                            continue
                        lo = max(world_left, obstacle.transform.offset[0] -
                                 float(ac.effective_rear))
                        hi = min(world_right, obstacle.transform.offset[0] +
                                 float(ac.front_x))
                        if hi <= lo + 1e-9:
                            continue
                        raw_outer.append((
                            lo, hi, 0.0, 0.0,
                            obstacle.transform.offset[2] + ac.top_z(
                                lo - obstacle.transform.offset[0]),
                            obstacle.transform.offset[2] + ac.top_z(
                                hi - obstacle.transform.offset[0]),
                        ))
                    outer_faces = [*finished_outer, *raw_outer]
                    for spec in outer_faces:
                        cuts |= {spec[0], spec[1]}
                    for nx, _side, width, _depth in rc.notches:
                        cuts |= {centre + nx - width / 2,
                                 centre + nx + width / 2}

                    def mouth_depth(world_x):
                        return max((float(row[3]) for row in rc.notches
                                    if row[1] == "bottom" and
                                    abs(world_x - (centre + row[0])) <=
                                    float(row[2]) / 2 + 1e-9),
                                   default=0.0)

                    def outer_value(spec, x):
                        a, b, _lo0, _lo1, hi0, hi1 = spec
                        q = 0.0 if b <= a + 1e-12 else (x - a) / (b - a)
                        return hi0 + (hi1 - hi0) * q

                    # Insert every switch of the max-envelope.  This keeps
                    # each generated prism exactly planar rather than
                    # approximating a max of two slopes across one span.
                    for i, left in enumerate(outer_faces):
                        for right in outer_faces[i + 1:]:
                            xa, xb = max(left[0], right[0]), \
                                min(left[1], right[1])
                            if xb <= xa + 1e-12:
                                continue
                            d0 = outer_value(left, xa) - outer_value(right, xa)
                            d1 = outer_value(left, xb) - outer_value(right, xb)
                            if d0 * d1 < -1e-12:
                                cuts.add(xa + (xb - xa) * (-d0) / (d1 - d0))

                    initial = sorted(x for x in cuts
                                     if world_left - 1e-9 <= x <=
                                     world_right + 1e-9)
                    for xa, xb in zip(initial, initial[1:]):
                        if xb <= xa + 1e-9:
                            continue
                        mid = (xa + xb) / 2
                        active = [spec for spec in finished_outer
                                  if spec[0] - 1e-9 < mid <
                                  spec[1] + 1e-9]
                        if not active:
                            active = [spec for spec in raw_outer
                                      if spec[0] - 1e-9 < mid <
                                      spec[1] + 1e-9]
                        for target0, target1 in (
                                (base, base),
                                (base + height - mouth_depth(xa),
                                 base + height - mouth_depth(xb))):
                            for spec in active:
                                d0 = outer_value(spec, xa) - target0
                                d1 = outer_value(spec, xb) - target1
                                if d0 * d1 < -1e-12:
                                    cuts.add(xa + (xb - xa) *
                                             (-d0) / (d1 - d0))

                spans = []
                profile_cuts = sorted(x for x in cuts
                                      if world_left - 1e-9 <= x <=
                                      world_right + 1e-9)
                for xa, xb in zip(profile_cuts, profile_cuts[1:]):
                    if xb <= xa + 1e-9:
                        continue
                    mid = (xa + xb) / 2

                    def endpoint(prims, x):
                        value = _ang_at(prims, x)
                        if value is None:
                            value = _ang_at(prims, x + (mid - x) * 1e-7)
                        return value

                    if inner:
                        ma, mb = _ang_at(lower_prims, mid), \
                            _ang_at(upper_prims, mid)
                        if ma is None or mb is None or mb[0] <= ma[1] + 1e-7:
                            if mid >= inner_corridor_start - 1e-7:
                                continue
                            if inner_join is not None and \
                                    mid >= inner_transition_start - 1e-7 and \
                                    inner_corridor_start > \
                                    inner_transition_start + 1e-9:
                                def join_value(start_value, end_value, x):
                                    q = (x - inner_transition_start) / \
                                        (inner_corridor_start -
                                         inner_transition_start)
                                    return start_value + \
                                        (end_value - start_value) * q
                                b0 = join_value(inner_transition_origin[0],
                                                inner_join[0], xa)
                                b1 = join_value(inner_transition_origin[0],
                                                inner_join[0], xb)
                                t0 = join_value(inner_transition_origin[1],
                                                inner_join[1], xa)
                                t1 = join_value(inner_transition_origin[1],
                                                inner_join[1], xb)
                            elif ma is None:
                                b0 = b1 = base
                            else:
                                la, lb = endpoint(lower_prims, xa), \
                                    endpoint(lower_prims, xb)
                                if la is None or lb is None:
                                    continue
                                # Beyond the two-Ang corridor, the Shuai
                                # head continues above the surviving lower
                                # Ang on the same worked face.
                                b0, b1 = max(base, la[1]), max(base, lb[1])
                            if not (inner_join is not None and
                                    mid >= inner_transition_start - 1e-7 and
                                    inner_corridor_start >
                                    inner_transition_start + 1e-9):
                                def inner_mouth_depth(world_x):
                                    return max((float(row[3])
                                                for row in rc.notches
                                                if row[1] == "bottom" and
                                                abs(world_x -
                                                    (centre + row[0])) <=
                                                float(row[2]) / 2 + 1e-9),
                                               default=0.0)
                                t0 = max(base + height,
                                         b0 + inner_mouth_depth(xa) + 1.0)
                                t1 = max(base + height,
                                         b1 + inner_mouth_depth(xb) + 1.0)
                        else:
                            la, lb = endpoint(lower_prims, xa), \
                                endpoint(lower_prims, xb)
                            ua, ub = endpoint(upper_prims, xa), \
                                endpoint(upper_prims, xb)
                            if None in (la, lb, ua, ub):
                                continue
                            b0, b1, t0, t1 = la[1], lb[1], ua[0], ub[0]
                    else:
                        active = [spec for spec in finished_outer
                                  if spec[0] - 1e-9 < mid <
                                  spec[1] + 1e-9]
                        if not active:
                            active = [spec for spec in raw_outer
                                      if spec[0] - 1e-9 < mid <
                                      spec[1] + 1e-9]
                        b0 = max([base, *(outer_value(spec, xa)
                                          for spec in active)])
                        b1 = max([base, *(outer_value(spec, xb)
                                          for spec in active)])
                        # Plate 14-1 and juan 5 keep the Shuai back level for
                        # the chenfangtou; only its underside follows the Ang.
                        t0 = t1 = base + height
                    if max(t0 - b0, t1 - b1) <= 1e-8:
                        continue
                    spans.append((
                        xa - centre, xb - centre,
                        b0 - base, b1 - base, t0 - base, t1 - base,
                    ))

                rc.fit_bottom_controls = []
                rc.fit_bottom_spans = []
                rc.fit_top_controls = []
                rc.fit_top_spans = []
                rc.solid_profile_spans = spans
                rc.__post_init__()
                residual = {
                    obstacle.instance_id: _pair_overlap(
                        part_prims(receiver), part_prims(obstacle),
                    )[0]
                    for obstacle in ranked
                }
                candidate_islands = solid_component_count(receiver)
                valid = bool(spans) and candidate_islands == 1 \
                    and all(value <= 1e-4 for value in residual.values())
                if not valid:
                    rc.notches = old_notches
                    rc.fit_bottom_controls = list(old_bottom_controls)
                    rc.fit_bottom_spans = list(old_bottom_spans)
                    rc.fit_top_controls = list(old_top_controls)
                    rc.fit_top_spans = list(old_top_spans)
                    rc.solid_profile_spans = old_profile
                    rc.__post_init__()
                    issues.append(
                        f"{receiver.instance_id}: plate-derived split-shuaitou "
                        "profile is not one collision-free timber "
                        f"(spans={len(spans)}, islands="
                        f"{candidate_islands}, residual="
                        f"{ {key: round(value, 4) for key, value in residual.items() if value > 1e-4} })"
                    )
                else:
                    for obstacle in ranked:
                        pair = frozenset((receiver.instance_id,
                                          obstacle.instance_id))
                        axes = pair_contact_axes(receiver, obstacle)
                        slope_area = axes.get(3, 0.0)
                        if pair in existing or slope_area <= 1e-6:
                            continue
                        B.joint(
                            receiver, obstacle, "shuaitou-ang-worked-face",
                            min_area=min(5.0, slope_area), axis=3,
                            dimension=2, load=False,
                            evidence="plate-derived",
                            sources=("YZF-J17-INVENTORY",
                                     "YZF-PLATE-14-1"),
                            note=("split Shuai solid follows the upper/lower "
                                  "ang trend; analytic face contact, not a "
                                  "display overlap"),
                        )
                        existing.add(pair)
                continue
        cuts = {rb[0][0], rb[1][0]}
        if rb[0][0] < 0.0 < rb[1][0]:
            cuts.add(0.0)
        obstacle_prims = []
        for obstacle in obstacles:
            prims = part_prims(obstacle)
            obstacle_prims.extend(prims)
            for xa, xb, lo0, lo1, hi0, hi1 in \
                    _ang_envelope_segments(prims, rb[0][0], rb[1][0]):
                cuts |= {xa, xb}
                # Add the exact entry/exit points where the ang envelope
                # crosses a receiver face.  Midpoint classification alone
                # misses a small triangular interference when that crossing
                # falls inside one verifier trapezoid (seen at the far tail
                # of the seven-puzuo first ang).
                for v0, v1, target in (
                        (lo0, lo1, rb[1][2]),
                        (hi0, hi1, rb[0][2])):
                    d0, d1 = v0 - target, v1 - target
                    if d0 * d1 < -1e-12:
                        cuts.add(xa + (xb - xa) * (-d0) / (d1 - d0))
        xs = sorted(x for x in cuts if rb[0][0] <= x <= rb[1][0])
        bottom_spans: list[tuple[float, float, float, float]] = []
        top_spans: list[tuple[float, float, float, float]] = []
        for a, b in zip(xs, xs[1:]):
            if b <= a + 1e-9:
                continue
            mid = (a + b) / 2
            active = []
            for obstacle in obstacles:
                prims = part_prims(obstacle)
                envelope = _ang_at(prims, mid)
                if envelope is not None and \
                        envelope[1] > rb[0][2] + 1e-6 and \
                        envelope[0] < rb[1][2] - 1e-6:
                    active.append(prims)
            if not active:
                continue
            # The split inner shuaitou remains below the rising ang tail;
            # the outer half and chenfangtou remain above it.  This is a
            # stock-side decision, not a "widest leftover" heuristic: the
            # latter can jump sides and silently split one timber into two.
            unsplit_shuaitou = receiver.component.type_name == "shuaitou" and \
                rb[0][0] < 0.0 < rb[1][0]
            preserve_below = receiver.component.type_name == "shuaitou" and \
                not unsplit_shuaitou and mid < 0.0
            values = []
            for x in (a, b):
                local = _local_length_coordinate(receiver, (x, 0.0, 0.0))
                envelopes = [env for prims in active
                             if (env := _ang_at(prims, x)) is not None]
                if not envelopes:
                    # Sample infinitesimally inside the active interval at a
                    # plumb stock end, while keeping the recorded breakpoint
                    # itself as the exact vertical shoulder.
                    inside = x + (mid - x) * 1e-7
                    envelopes = [env for prims in active
                                 if (env := _ang_at(prims, inside)) is not None]
                if not envelopes:
                    break
                base = receiver.transform.offset[2]
                height = float(receiver.component.height)
                if preserve_below:
                    worked = max(0.0, min(
                        height,
                        min(lo for lo, _hi in envelopes) - base,
                    ))
                else:
                    worked = max(0.0, min(
                        height,
                        max(hi for _lo, hi in envelopes) - base,
                    ))
                values.append((local, worked))
            if len(values) == 2:
                (x0, z0), (x1, z1) = sorted(values)
                target = top_spans if preserve_below else bottom_spans
                target.append((x0, x1, z0, z1))
        if bottom_spans or top_spans:
            receiver.component.fit_bottom_controls = []
            receiver.component.fit_bottom_spans = bottom_spans
            if hasattr(receiver.component, "fit_top_spans"):
                receiver.component.fit_top_spans = top_spans
            receiver.component.__post_init__()
            from .verify import pair_contact_axes
            for obstacle in obstacles:
                pair = frozenset((receiver.instance_id, obstacle.instance_id))
                if pair not in existing:
                    slope_area = pair_contact_axes(receiver, obstacle).get(3, 0.0)
                    B.joint(
                        receiver, obstacle, "slope-clearance", min_area=0.0,
                        axis=3 if slope_area > 0.0 else None,
                        dimension=2 if slope_area > 0.0 else 0,
                        load=False, evidence="prescribed",
                        sources=("YZF-J4-SHUAITOU",),
                        note=("worked face follows the ang envelope to 放过昂身; "
                              "the text does not make this a gravity support"),
                    )
                    existing.add(pair)

    # A one-fen gong-eye or a level shoulder can become face-coincident with
    # an ang only after all reciprocal fits have been applied.  Those contacts
    # are not accidental: juan 4's 随所用 rule explicitly makes the crossing
    # member follow the placed ang.  Register every such final, orthogonal
    # gong/fang face so the strict audit distinguishes it from an undeclared
    # clip, while keeping it non-load-bearing.
    cross_types = {
        "nidaogong", "guazigong", "mangong", "linggong",
        "sufang", "zhutoufang", "luohanfang", "suantifang",
        "timu", "anqi",
    }
    for ang in ang_parts:
        for other in B.parts:
            if other is ang or other.component.type_name not in cross_types:
                continue
            pair = frozenset((ang.instance_id, other.instance_id))
            if pair in existing:
                continue
            if abs((other.transform.rz - ang.transform.rz) % 180.0 - 90.0) > 1e-6:
                continue
            axes = pair_contact_axes(other, ang)
            if not axes:
                continue
            contact_axis, contact_area = max(axes.items(), key=lambda row: row[1])
            if contact_area < 1.0 - 1e-6:
                continue
            B.joint(
                other, ang, "ang-worked-registration", min_area=1.0,
                axis=contact_axis, dimension=2, load=False,
                evidence="mechanical",
                sources=("YZF-J4-ANG", "YZF-J4-JOINERY"),
                note=("final positive face created by the prescribed 随所用 "
                      "crossing fit; registration only, not a gravity path"),
            )
            existing.add(pair)

    return issues


def _member_span_for_bounds(member: PartInstance, bounds) -> tuple[float, float]:
    values = [
        _local_length_coordinate(member, (x, y, 0.0))
        for x in (bounds[0][0], bounds[1][0])
        for y in (bounds[0][1], bounds[1][1])
    ]
    return min(values), max(values)


def _compile_dou_clearances(B: _Builder, _remaining: int = 4) -> None:
    """Resolve dou/timber interfaces to a geometric fixed point.

    One fitted cut can expose a smaller residual against an adjacent sloped
    profile, so the closed grammar is iterated (with a hard bound) until no
    new row is emitted.
    """

    from .verify import _pair_overlap, part_prims, solid_component_count

    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    by_id = {part.instance_id: part for part in B.parts}
    # Never let the geometric fitter turn a semantically wrong mouth into a
    # zero-overlap false positive.  Strict builders reject these at contract
    # declaration; unsafe diagnostic builds preserve the collision and the
    # feature error for the audit/viewer.
    invalid_mouth_pairs = {
        frozenset((joint.part_id, joint.mate_id))
        for joint in B.joints
        if joint.kind == "dou-mouth" and
        feature_validation_issues(
            joint, inspect_joint_features(joint, by_id)
        )
    }
    changed_any = False
    dous = [p for p in B.parts if hasattr(p.component, "face_l")]
    bounds_cache = {}
    prims_cache = {}

    def bounds(part: PartInstance):
        if part.instance_id not in bounds_cache:
            bounds_cache[part.instance_id] = part.mesh().bounds()
        return bounds_cache[part.instance_id]

    def prims(part: PartInstance):
        if part.instance_id not in prims_cache:
            prims_cache[part.instance_id] = part_prims(part)
        return prims_cache[part.instance_id]

    def invalidate(part: PartInstance) -> None:
        bounds_cache.pop(part.instance_id, None)
        prims_cache.pop(part.instance_id, None)

    for dou in dous:
        db = bounds(dou)
        for member in B.parts:
            if member is dou:
                continue
            if frozenset((dou.instance_id, member.instance_id)) in \
                    invalid_mouth_pairs:
                continue
            mc = member.component
            if getattr(mc, "source_profile_locked", False):
                continue
            if not (hasattr(mc, "notches") or hasattr(mc, "top_notches")):
                continue
            if getattr(mc, "solid_profile_spans", []):
                continue
            mb = bounds(member)
            if not all(
                    min(db[1][axis], mb[1][axis]) >
                    max(db[0][axis], mb[0][axis]) + 1e-7
                    for axis in range(3)):
                continue
            dprims, mprims = prims(dou), prims(member)
            volume, _exact = _pair_overlap(dprims, mprims)
            if volume <= 1e-4:
                continue
            # Fit only the actual interference projection.  Using the dou's
            # entire 16-fen face erased the two 3-fen ping bearing bands on
            # a guazigong merely because the central riding-ang bed occupied
            # ten fen.  Primitive intersections preserve those real seats.
            spans = []
            from .verify import _combined
            for dp in dprims:
                da = _combined([dp])
                for mp in mprims:
                    overlap, _ = _pair_overlap([dp], [mp])
                    if overlap <= 1e-4:
                        continue
                    ma = _combined([mp])
                    ib = (
                        tuple(max(da[0][i], ma[0][i]) for i in range(3)),
                        tuple(min(da[1][i], ma[1][i]) for i in range(3)),
                    )
                    spans.append(_member_span_for_bounds(member, ib))
            if not spans:
                continue
            lo, hi = min(row[0] for row in spans), max(row[1] for row in spans)
            centre, width = (lo + hi) / 2, hi - lo
            full_lo, full_hi = _member_span_for_bounds(member, db)
            bands = [(centre, width)]
            full_band = ((full_lo + full_hi) / 2, full_hi - full_lo)
            if abs(full_band[0] - centre) > 1e-7 or \
                    abs(full_band[1] - width) > 1e-7:
                bands.append(full_band)
            row = None
            if hasattr(mc, "notches"):
                local_dou_bottom = db[0][2] - member.transform.offset[2]
                local_dou_top = db[1][2] - member.transform.offset[2]
                candidates = []
                if 0 < local_dou_bottom < mc.height:
                    depth = mc.height - local_dou_bottom
                    if 0 < depth < mc.height:
                        candidates += [(cx, "top", band_width, depth)
                                       for cx, band_width in bands]
                if 0 < local_dou_top < mc.height:
                    candidates += [(cx, "bottom", band_width, local_dou_top)
                                   for cx, band_width in bands]
                if mc.type_name == "chenfangtou":
                    candidates.sort(key=lambda row: row[1] != "bottom")
                old_notches = list(mc.notches)
                for candidate in candidates:
                    mc.notches = list(old_notches)
                    if candidate not in mc.notches:
                        mc.notches.append(candidate)
                    mc.__post_init__()
                    invalidate(member)
                    current_prims = prims(member)
                    residual, _ = _pair_overlap(
                        prims(dou), current_prims,
                    )
                    if solid_component_count(
                            member, primitives=current_prims) == 1 and \
                            residual <= 1e-4:
                        row = candidate
                        changed_any |= candidate not in old_notches
                        break
                if row is None:
                    mc.notches = old_notches
                    mc.__post_init__()
                    invalidate(member)
            elif hasattr(mc, "top_notches") and \
                    member.transform.offset[2] < db[0][2] < mb[1][2] + 1e-6:
                ceiling = db[0][2] - member.transform.offset[2]
                row = (centre, width, ceiling)
                if row not in mc.top_notches:
                    mc.top_notches.append(row)
                    mc.__post_init__()
                    invalidate(member)
                    changed_any = True
            if row is None:
                continue
            pair = frozenset((dou.instance_id, member.instance_id))
            if pair not in existing:
                B.joint(
                    dou, member, "dou-relief", min_area=0.0, axis=None,
                    dimension=0, load=False, evidence="prescribed",
                    sources=("YZF-J4-DOU",),
                    note="clearance solved from the oriented dou face",
                )
                existing.add(pair)

    if changed_any and _remaining > 1:
        _compile_dou_clearances(B, _remaining - 1)


def _repair_disconnected_dou_reliefs(B: _Builder) -> list[str]:
    """Flip an earlier dou relief when a later primary fit removes its web.

    Dou reliefs are initially compiled before ang faces so riding-dou/gong
    nodes remain visible to the fit kernel.  A later 放过昂身 cut can remove
    the very side that an earlier relief preserved.  This post-pass examines
    only declared dou-relief pairs, replaces the attributable top/bottom row
    transactionally, and accepts it only when the member is one solid and
    the dou interference remains zero.
    """

    from .verify import _pair_overlap, part_prims, solid_component_count

    by_id = {part.instance_id: part for part in B.parts}
    issues: list[str] = []
    for member in B.parts:
        if solid_component_count(member) == 1 or \
                not hasattr(member.component, "notches"):
            continue
        reliefs = [joint for joint in B.joints
                   if joint.kind == "dou-relief" and
                   member.instance_id in (joint.part_id, joint.mate_id)]
        repaired = False
        current_islands = solid_component_count(member)
        for joint in reliefs:
            other_id = joint.mate_id if joint.part_id == member.instance_id \
                else joint.part_id
            dou = by_id[other_id]
            if not hasattr(dou.component, "face_l"):
                continue
            db = dou.mesh().bounds()
            lo, hi = _member_span_for_bounds(member, db)
            centre, width = (lo + hi) / 2, hi - lo
            base = member.transform.offset[2]
            height = float(member.component.height)
            candidates = []
            if 0 < db[0][2] - base < height:
                candidates.append((centre, "top", width,
                                   base + height - db[0][2]))
            if 0 < db[1][2] - base < height:
                candidates.append((centre, "bottom", width,
                                   db[1][2] - base))
            old = list(member.component.notches)
            attributable = [row for row in old if len(row) >= 4 and
                            abs(float(row[0]) - centre) < 1e-5 and any(
                                row[1] == candidate[1] and
                                abs(float(row[3]) - candidate[3]) < 1e-5
                                for candidate in candidates
                            )]
            for prior in attributable:
                baseline = list(old)
                baseline.remove(prior)
                for candidate in candidates:
                    if candidate[1] == prior[1]:
                        continue
                    member.component.notches = list(baseline)
                    member.component.notches.append(candidate)
                    member.component.__post_init__()
                    residual, _ = _pair_overlap(
                        part_prims(dou), part_prims(member),
                    )
                    islands = solid_component_count(member)
                    # A no-worse zero-overlap flip can open the vertical
                    # corridor that the following ang-stack solver needs,
                    # even when this single edit cannot yet join all islands.
                    if islands <= current_islands and residual <= 1e-4:
                        repaired = True
                        current_islands = islands
                        break
                if repaired:
                    break
            if repaired:
                break
            member.component.notches = old
            member.component.__post_init__()
    return issues


def _repair_sloped_corridors(B: _Builder) -> list[str]:
    """Find one continuous timber corridor through parallel ang envelopes.

    A fixed "inner-below / outer-above" rule is sufficient for one or two
    angs, but eight-puzuo places the inner shuaitou between the second and
    third ang.  This solver treats the side elevation as a parametric 2-D
    arrangement: at every exact profile interval it enumerates the clear
    vertical gaps, then uses dynamic programming to select a gap sequence
    whose boundary sections overlap by positive height.  The selected lower
    and upper faces become bounded sloped spans.  The generated 3-D timber
    still has to be one solid and zero-overlap before the repair is accepted.
    """

    from .verify import _pair_overlap, part_prims, solid_component_count

    by_id = {part.instance_id: part for part in B.parts}
    issues: list[str] = []
    slope_pairs: dict[str, list[PartInstance]] = defaultdict(list)
    for joint in B.joints:
        if joint.kind != "slope-clearance":
            continue
        part = by_id[joint.part_id]
        mate = by_id[joint.mate_id]
        receiver, obstacle = (part, mate) if \
            part.component.type_name in {"shuaitou", "chenfangtou"} else \
            (mate, part)
        slope_pairs[receiver.instance_id].append(obstacle)

    for pid, obstacles in slope_pairs.items():
        receiver = by_id[pid]
        if getattr(receiver.component, "source_profile_locked", False):
            has_overlap = any(_pair_overlap(
                part_prims(receiver), part_prims(obstacle),
            )[0] > 1e-4 for obstacle in obstacles)
            if has_overlap:
                issues.append(
                    f"{receiver.instance_id}: source-locked plate profile "
                    "intersects its placed Ang stack; automatic corridor "
                    "carving is prohibited"
                )
            continue
        has_overlap = any(_pair_overlap(
            part_prims(receiver), part_prims(obstacle),
        )[0] > 1e-4 for obstacle in obstacles)
        if solid_component_count(receiver) == 1 and not has_overlap:
            continue

        rc = receiver.component
        old_bottom_controls = list(getattr(rc, "fit_bottom_controls", []))
        old_bottom_spans = list(getattr(rc, "fit_bottom_spans", []))
        old_top_controls = list(getattr(rc, "fit_top_controls", []))
        old_top_spans = list(getattr(rc, "fit_top_spans", []))
        rc.fit_bottom_controls = []
        rc.fit_bottom_spans = []
        if hasattr(rc, "fit_top_controls"):
            rc.fit_top_controls = []
        if hasattr(rc, "fit_top_spans"):
            rc.fit_top_spans = []
        rc.__post_init__()

        raw_prims = part_prims(receiver)
        obstacle_prims = [part_prims(obstacle) for obstacle in obstacles]
        rb = receiver.mesh().bounds()
        cuts = {rb[0][0], rb[1][0]}
        for prims in [raw_prims, *obstacle_prims]:
            for span in _ang_envelope_segments(prims, rb[0][0], rb[1][0]):
                cuts |= {span[0], span[1]}

        # Split again wherever any two profile boundaries exchange order.
        initial = sorted(cuts)
        for xa, xb in zip(initial, initial[1:]):
            if xb <= xa + 1e-9:
                continue
            mid = (xa + xb) / 2
            active = [("rlo", raw_prims, 0), ("rhi", raw_prims, 1)]
            for index, prims in enumerate(obstacle_prims):
                if _ang_at(prims, mid) is not None:
                    active += [(f"o{index}l", prims, 0),
                               (f"o{index}h", prims, 1)]
            for i, (_na, pa, ia) in enumerate(active):
                ea0, ea1 = _ang_at(pa, xa), _ang_at(pa, xb)
                if ea0 is None or ea1 is None:
                    continue
                for _nb, pb, ib in active[i + 1:]:
                    eb0, eb1 = _ang_at(pb, xa), _ang_at(pb, xb)
                    if eb0 is None or eb1 is None:
                        continue
                    d0, d1 = ea0[ia] - eb0[ib], ea1[ia] - eb1[ib]
                    if d0 * d1 < -1e-12:
                        cuts.add(xa + (xb - xa) * (-d0) / (d1 - d0))

        def candidates(xa: float, xb: float):
            mid = (xa + xb) / 2
            raw_mid = _ang_at(raw_prims, mid)
            raw_a, raw_b = _ang_at(raw_prims, xa), _ang_at(raw_prims, xb)
            if raw_mid is None or raw_a is None or raw_b is None:
                return []
            active = []
            for index, prims in enumerate(obstacle_prims):
                em = _ang_at(prims, mid)
                ea, eb = _ang_at(prims, xa), _ang_at(prims, xb)
                if em is None or ea is None or eb is None or \
                        em[1] <= raw_mid[0] + 1e-7 or \
                        em[0] >= raw_mid[1] - 1e-7:
                    continue
                active.append((index, em, ea, eb))
            active.sort(key=lambda row: row[1][0])

            # Merge vertically overlapping ang intervals.  Boundary-order
            # crossings were inserted above, so the same source remains the
            # lower/upper union face throughout this X interval.
            groups = []
            for row in active:
                if not groups or row[1][0] >= groups[-1][-1][1][1] - 1e-7:
                    groups.append([row])
                else:
                    groups[-1].append(row)

            def lower(group, endpoint):
                return min(group, key=lambda row: row[endpoint][0])[endpoint][0]

            def upper(group, endpoint):
                return max(group, key=lambda row: row[endpoint][1])[endpoint][1]

            out = []
            for gap in range(len(groups) + 1):
                if gap == 0:
                    b0, b1 = raw_a[0], raw_b[0]
                else:
                    b0, b1 = upper(groups[gap - 1], 2), \
                        upper(groups[gap - 1], 3)
                if gap == len(groups):
                    t0, t1 = raw_a[1], raw_b[1]
                else:
                    t0, t1 = lower(groups[gap], 2), lower(groups[gap], 3)
                b0, b1 = max(b0, raw_a[0]), max(b1, raw_b[0])
                t0, t1 = min(t0, raw_a[1]), min(t1, raw_b[1])
                if min(t0 - b0, t1 - b1) > 0.05:
                    out.append((xa, xb, b0, b1, t0, t1))
            return out

        xs = sorted(cuts)
        ranges = [(a, b) for a, b in zip(xs, xs[1:])
                  if b > a + 1e-9]
        layers = [candidates(a, b) for a, b in ranges]
        if not layers or any(not layer for layer in layers):
            chosen = []
        else:
            states: list[dict[int, tuple[tuple[float, float], int | None]]] = []
            first = {}
            for index, row in enumerate(layers[0]):
                thickness = min(row[4] - row[2], row[5] - row[3])
                first[index] = ((thickness,
                                 (row[1] - row[0]) * thickness), None)
            states.append(first)
            for layer_index in range(1, len(layers)):
                current = {}
                for ci, row in enumerate(layers[layer_index]):
                    thickness = min(row[4] - row[2], row[5] - row[3])
                    best = None
                    for pi, (score, _parent) in states[-1].items():
                        prior = layers[layer_index - 1][pi]
                        overlap = min(prior[5], row[4]) - \
                            max(prior[3], row[2])
                        if overlap <= 0.05:
                            continue
                        candidate_score = (
                            min(score[0], thickness, overlap),
                            score[1] + (row[1] - row[0]) * thickness,
                        )
                        if best is None or candidate_score > best[0]:
                            best = (candidate_score, pi)
                    if best is not None:
                        current[ci] = best
                states.append(current)
                if not current:
                    break
            if len(states) != len(layers) or not states[-1]:
                chosen = []
            else:
                index = max(states[-1], key=lambda key: states[-1][key][0])
                chosen = []
                for layer_index in range(len(layers) - 1, -1, -1):
                    chosen.append(layers[layer_index][index])
                    index = states[layer_index][index][1]
                    if index is None and layer_index:
                        chosen = []
                        break
                chosen.reverse()

        base = receiver.transform.offset[2]
        bottom_spans, top_spans = [], []
        for xa, xb, b0, b1, t0, t1 in chosen:
            x0 = _local_length_coordinate(receiver, (xa, 0.0, 0.0))
            x1 = _local_length_coordinate(receiver, (xb, 0.0, 0.0))
            if x1 < x0:
                x0, x1, b0, b1, t0, t1 = x1, x0, b1, b0, t1, t0
            bottom_spans.append((x0, x1, b0 - base, b1 - base))
            top_spans.append((x0, x1, t0 - base, t1 - base))

        if chosen:
            rc.fit_bottom_spans = bottom_spans
            if hasattr(rc, "fit_top_spans"):
                rc.fit_top_spans = top_spans
            rc.__post_init__()
        valid = bool(chosen) and solid_component_count(receiver) == 1 and all(
            _pair_overlap(part_prims(receiver), part_prims(obstacle))[0] <= 1e-4
            for obstacle in obstacles
        )
        if not valid:
            rc.fit_bottom_controls = old_bottom_controls
            rc.fit_bottom_spans = old_bottom_spans
            if hasattr(rc, "fit_top_controls"):
                rc.fit_top_controls = old_top_controls
            if hasattr(rc, "fit_top_spans"):
                rc.fit_top_spans = old_top_spans
            rc.__post_init__()
            if not chosen:
                empty = next((index for index, layer in enumerate(layers)
                              if not layer), None)
                detail = (f"empty clear section at X={ranges[empty][0]:.3f}.."
                          f"{ranges[empty][1]:.3f}") if empty is not None else \
                    "clear sections do not connect"
            else:
                overlaps = [
                    obstacle.instance_id for obstacle in obstacles
                    if _pair_overlap(part_prims(receiver),
                                     part_prims(obstacle))[0] > 1e-4
                ]
                detail = (f"3-D validation failed; residual={overlaps}, "
                          f"islands={solid_component_count(receiver)}")
            issues.append(
                f"{receiver.instance_id}: no continuous positive-area timber "
                f"corridor exists through the placed ang stack ({detail})"
            )
    return issues


def _compile_split_shuaitou_nodes(B: _Builder) -> list[str]:
    """Finish the reciprocal nodes around a plate-derived split 耍头.

    Juan 17 makes the two-ended shuaitou two physical timbers following the
    upper/lower Ang trends; juan 4 still requires the terminal Linggong mouth
    and says obstructing stock is worked to ``放过昂身``.  Once the surviving
    sloping timber has been generated, a rectangular-stock relief is no
    longer meaningful: the other half of each node has to be solved from the
    finished face.  This pass performs those reciprocal operations and accepts
    each one only when both solids remain connected and their exact overlap is
    zero.
    """

    from .verify import (_combined, _pair_overlap, pair_contact_axes, part_prims,
                         solid_component_count)

    issues: list[str] = []
    # Node operations are deliberately transactional, but a failed early
    # proposal can be made unnecessary by a later reciprocal seam at the same
    # three-member node.  Keep those failures paired with their solids and
    # report only overlaps that still exist on the finished assembly.
    pending_overlaps: list[tuple[PartInstance, PartInstance, str]] = []
    # ``source_profile_locked`` excludes generic collision carving, not this
    # named manufacturing grammar.  Juan 17 requires the split pieces to
    # follow the Ang trends and Juan 4 specifies their reciprocal mouths; the
    # source-specific compiler below is therefore the only pass authorised to
    # finish a locked Shuai after its Ang-derived stock profile is generated.
    shuais = [part for part in B.parts
              if part.component.type_name == "shuaitou" and
              getattr(part.component, "solid_profile_spans", [])]
    if not shuais:
        return issues

    bounds_cache = {}
    prims_cache = {}

    def bounds(part: PartInstance):
        if part.instance_id not in bounds_cache:
            bounds_cache[part.instance_id] = part.mesh().bounds()
        return bounds_cache[part.instance_id]

    def prims(part: PartInstance):
        if part.instance_id not in prims_cache:
            prims_cache[part.instance_id] = part_prims(part)
        return prims_cache[part.instance_id]

    def invalidate(*parts: PartInstance) -> None:
        for part in parts:
            bounds_cache.pop(part.instance_id, None)
            prims_cache.pop(part.instance_id, None)

    def inverse_xy(part: PartInstance, world_x: float,
                   world_y: float) -> tuple[float, float]:
        angle = math.radians(part.transform.rz)
        c, s = math.cos(angle), math.sin(angle)
        dx = world_x - part.transform.offset[0]
        dy = world_y - part.transform.offset[1]
        return c * dx + s * dy, -s * dx + c * dy

    def set_joint(carried: PartInstance, mate: PartInstance, kind: str,
                  area: float, *, load: bool = True,
                  note: str, install_order: str | None = None) -> None:
        pair = frozenset((carried.instance_id, mate.instance_id))
        axes = pair_contact_axes(carried, mate, prims={
            carried.instance_id: prims(carried),
            mate.instance_id: prims(mate),
        })
        if axes:
            axis, measured = max(axes.items(), key=lambda row: row[1])
            minimum = min(area, measured)
            dimension = 2
        else:
            axis, minimum, dimension = None, 0.0, 0
        for index, joint in enumerate(B.joints):
            if frozenset((joint.part_id, joint.mate_id)) != pair:
                continue
            changes = dict(
                part_id=carried.instance_id, mate_id=mate.instance_id,
                kind=kind, min_area=max(0.0, minimum), axis=axis,
                contact_dimension=dimension, load_bearing=load,
                evidence="plate-derived",
                source_ids=("YZF-J4-SHUAITOU", "YZF-J17-INVENTORY",
                            "YZF-PLATE-14-1"),
                note=note,
            )
            if install_order is not None:
                changes["install_order"] = install_order
            B.joints[index] = replace(joint, **changes)
            return
        B.joint(
            carried, mate, kind, min_area=max(0.0, minimum), axis=axis,
            dimension=dimension, load=load, evidence="plate-derived",
            sources=("YZF-J4-SHUAITOU", "YZF-J17-INVENTORY",
                     "YZF-PLATE-14-1"), note=note,
            install_order=install_order,
        )

    def world_segments(part: PartInstance, lo: float, hi: float):
        return _ang_envelope_segments(prims(part), lo, hi)

    def volume_bounds_overlap(left: PartInstance,
                              right: PartInstance) -> bool:
        """Cheap rejection before the exact solid integral.

        The split-Shuai compiler formerly integrated its 40+ generated profile
        cells against every member in the bracket set, even when the members
        were hundreds of fen apart.  Only a strict three-axis envelope
        intersection can contain positive material overlap; face-only meetings
        are classified later without entering a manufacturing proposal.
        """

        lb, rb = bounds(left), bounds(right)
        return all(
            min(lb[1][axis], rb[1][axis]) >
            max(lb[0][axis], rb[0][axis]) + 1e-7
            for axis in range(3)
        )

    def raise_shuai_over_dou(shuai: PartInstance,
                             dou: PartInstance) -> bool:
        """Retain a thin continuous Shuai web on a level dou top."""

        component = shuai.component
        old = list(component.fit_bottom_spans)
        db = bounds(dou)
        sb = bounds(shuai)
        xa, xb = max(db[0][0], sb[0][0]), min(db[1][0], sb[1][0])
        if xb <= xa + 1e-8:
            return False
        x0 = _local_length_coordinate(shuai, (xa, 0.0, 0.0))
        x1 = _local_length_coordinate(shuai, (xb, 0.0, 0.0))
        if x1 < x0:
            x0, x1 = x1, x0
        floor = db[1][2] - shuai.transform.offset[2]
        component.fit_bottom_spans = [*old, (x0, x1, floor, floor)]
        component.__post_init__()
        invalidate(shuai)
        shuai_prims = prims(shuai)
        residual, _ = _pair_overlap(shuai_prims, prims(dou))
        valid = solid_component_count(
            shuai, primitives=shuai_prims) == 1 and residual <= 1e-4
        if not valid:
            component.fit_bottom_spans = old
            component.__post_init__()
            invalidate(shuai)
            return False
        axes = pair_contact_axes(shuai, dou, prims={
            shuai.instance_id: shuai_prims,
            dou.instance_id: prims(dou),
        })
        set_joint(
            shuai, dou, "shuaitou-dou-bearing",
            min(20.0, max(axes.values(), default=0.0)),
            note=("finished Shuai underside rises to the level qixindou top; "
                  "the accepted web is one exact solid"),
        )
        return True

    def undercut_dou_over_shuai(shuai: PartInstance,
                                dou: PartInstance) -> bool:
        """Keep a qixindou's upper bridge above the sloping Shuai."""

        component = dou.component
        if not hasattr(component, "bottom_reliefs"):
            return False
        old = list(component.bottom_reliefs)
        db, sb = bounds(dou), bounds(shuai)
        xa, xb = max(db[0][0], sb[0][0]), min(db[1][0], sb[1][0])
        if xb <= xa + 1e-8:
            return False

        # The radial Shuai width becomes local X in a 90-degree qixindou.
        local_x = [inverse_xy(dou, dou.transform.offset[0], y)[0]
                   for y in (sb[0][1], sb[1][1])]
        cx, sx = sum(local_x) / 2, abs(local_x[1] - local_x[0])
        rows = []
        for wx0, wx1, _lo0, _lo1, hi0, hi1 in world_segments(
                shuai, xa, xb):
            ya = inverse_xy(dou, wx0, 0.0)[1]
            yb = inverse_xy(dou, wx1, 0.0)[1]
            za = hi0 - dou.transform.offset[2]
            zb = hi1 - dou.transform.offset[2]
            if yb < ya:
                ya, yb, za, zb = yb, ya, zb, za
            if yb <= ya + 1e-8:
                continue
            cy, sy = (ya + yb) / 2, yb - ya
            slope_y = (zb - za) / sy
            rows.append((cx, cy, sx, sy, (za + zb) / 2, slope_y))
        if not rows:
            return False
        component.bottom_reliefs = [*old, *rows]
        component.__post_init__()
        invalidate(dou)
        try:
            dou_prims = prims(dou)
            residual, _ = _pair_overlap(prims(shuai), dou_prims)
            valid = solid_component_count(
                dou, primitives=dou_prims) == 1 and residual <= 1e-4
        except ValueError:
            valid = False
        if not valid:
            component.bottom_reliefs = old
            component.__post_init__()
            invalidate(dou)
            return False
        axes = pair_contact_axes(dou, shuai, prims={
            dou.instance_id: dou_prims,
            shuai.instance_id: prims(shuai),
        })
        set_joint(
            dou, shuai, "dou-over-shuaitou",
            min(12.0, max(axes.values(), default=0.0)),
            note=("qixindou underside is obliquely relieved over the finished "
                  "Shuai while its upper ear bridge remains connected"),
            install_order="motion-solved",
        )
        # The earlier Ang pass may have recorded a face on the unrelieved
        # dou.  Once this compound passage is opened, the Ang and dou are
        # intentionally separated by the Shuai-shaped void.  Preserve that
        # mechanical relationship as an explicit zero-contact clearance;
        # never ask the validator to measure an obsolete intermediate face.
        for index, joint in enumerate(B.joints):
            if joint.load_bearing or joint.kind != "ang-dou-mortise":
                continue
            if dou.instance_id not in {joint.part_id, joint.mate_id}:
                continue
            other_id = joint.mate_id if joint.part_id == dou.instance_id \
                else joint.part_id
            other = next((part for part in B.parts
                          if part.instance_id == other_id), None)
            if other is None or other.component.type_name not in {
                    "xiaang", "charu_ang"}:
                continue
            if pair_contact_axes(dou, other):
                continue
            B.joints[index] = replace(
                joint, kind="compound-shuaitou-ang-clearance",
                min_area=0.0, axis=None, contact_dimension=0,
                note=(joint.note + "; finished qixindou/Shuai passage "
                      "supersedes the intermediate Ang face"),
            )
        return True

    def fit_shuai_below_gong(shuai: PartInstance,
                             gong: PartInstance) -> bool:
        """Work a thin connected Shuai web below an obstructing Linggong.

        At the highest inner node the five-fen Shuai mouth already leaves
        its underside below the Linggong stock.  Cutting the Linggong down to
        that face would divide it into two pieces.  Juan 4 instead directs
        obstructed Shuai stock to follow the Ang trend (``斜杀，放过昂身``),
        and the plate records one-fen 子荫 work.  Cap the Shuai at the
        finished Linggong underside and accept that operation only if the
        radial member retains one continuous positive-thickness web.
        """

        component = shuai.component
        if not hasattr(component, "fit_top_spans"):
            return False
        old = list(component.fit_top_spans)
        gb, sb = bounds(gong), bounds(shuai)
        xa, xb = max(gb[0][0], sb[0][0]), min(gb[1][0], sb[1][0])
        if xb <= xa + 1e-8:
            return False
        x0 = _local_length_coordinate(shuai, (xa, 0.0, 0.0))
        x1 = _local_length_coordinate(shuai, (xb, 0.0, 0.0))
        if x1 < x0:
            x0, x1 = x1, x0
        ceiling = gb[0][2] - shuai.transform.offset[2]
        component.fit_top_spans = [*old, (x0, x1, ceiling, ceiling)]
        component.__post_init__()
        invalidate(shuai)
        try:
            shuai_prims = prims(shuai)
            residual, _ = _pair_overlap(shuai_prims, prims(gong))
            valid = solid_component_count(
                shuai, primitives=shuai_prims) == 1 and residual <= 1e-4
        except ValueError:
            valid = False
        if not valid:
            component.fit_top_spans = old
            component.__post_init__()
            invalidate(shuai)
            return False
        axes = pair_contact_axes(gong, shuai, prims={
            gong.instance_id: prims(gong),
            shuai.instance_id: shuai_prims,
        })
        if gong.component.type_name in {"timu", "suantifang"}:
            # These terminal ties have their own three-fen bottom mouth over
            # the Linggong.  The capped Shuai ends at the Linggong top while
            # the recessed centre of the tie remains deliberately clear; a
            # fabricated load face here would double-count its real support.
            set_joint(
                gong, shuai, "shuaitou-under-tie-clearance", 0.0,
                load=False,
                note=("finished Shuai clears the recessed centre of the "
                      "terminal tie; the adjacent Linggong carries that tie"),
            )
        else:
            set_joint(
                gong, shuai, "linggong-on-worked-shuaitou",
                min(20.0, max(axes.values(), default=0.0)),
                note=("highest inner Shuai retains a connected worked web "
                      "below the intact Linggong; their finished faces meet "
                      "exactly"),
            )
        return True

    def cap_shuai_under_dou(shuai: PartInstance,
                            dou: PartInstance) -> bool:
        """Finish the Shuai top at the underside of a carried qixindou.

        At a crowded inner three-member node there may be no connected ear
        bridge left for another oblique dou relief.  Juan 4 places the Shuai
        at the qixindou/linggong node, so the mechanically valid reciprocal
        is a bounded horizontal Shuai shoulder directly under the intact
        dou—not a generic gong cut applied to a dou-shaped component.
        """

        component = shuai.component
        if not hasattr(component, "fit_top_spans"):
            return False
        old = list(component.fit_top_spans)
        db, sb = bounds(dou), bounds(shuai)
        xa, xb = max(db[0][0], sb[0][0]), min(db[1][0], sb[1][0])
        if xb <= xa + 1e-8:
            return False
        # A compound counted-ang qixindou can have no material at its global
        # AABB bottom inside the radial crossing—the real lower face there is
        # its generated oblique bridge.  Derive the Shuai ceiling from that
        # finished analytic envelope, not from ``db[0].z``.  This is the
        # eight-puzuo three-member node that the old box rule could never
        # clear without clipping or disconnecting a part.
        rows = []
        for wx0, wx1, low0, low1, _high0, _high1 in world_segments(
                dou, xa, xb):
            x0 = _local_length_coordinate(shuai, (wx0, 0.0, 0.0))
            x1 = _local_length_coordinate(shuai, (wx1, 0.0, 0.0))
            z0 = low0 - shuai.transform.offset[2] - 1e-4
            z1 = low1 - shuai.transform.offset[2] - 1e-4
            if x1 < x0:
                x0, x1, z0, z1 = x1, x0, z1, z0
            if x1 > x0 + 1e-8:
                rows.append((x0, x1, z0, z1))
        if not rows:
            return False
        component.fit_top_spans = [*old, *rows]
        component.__post_init__()
        invalidate(shuai)
        try:
            shuai_prims = prims(shuai)
            residual, _ = _pair_overlap(shuai_prims, prims(dou))
            valid = solid_component_count(
                shuai, primitives=shuai_prims) == 1 and residual <= 1e-4
        except ValueError:
            valid = False
        if not valid:
            component.fit_top_spans = old
            component.__post_init__()
            invalidate(shuai)
            return False
        axes = pair_contact_axes(dou, shuai, prims={
            dou.instance_id: prims(dou),
            shuai.instance_id: shuai_prims,
        })
        set_joint(
            dou, shuai, "dou-on-worked-shuaitou",
            min(20.0, max(axes.values(), default=0.0)),
            note=("finished qixindou/bridge lower envelope is carried on "
                  "the bounded matching shoulder of one connected Shuai"),
            install_order="motion-solved",
        )
        return True

    def fit_gong_below_shuai(shuai: PartInstance,
                             gong: PartInstance) -> bool:
        """Work an orthogonal timber top to the finished Shuai underside.

        This is the ordinary ordering at intermediate jump stacks: the
        transverse gong/fang remains below and the radial Shuai is carried
        over it.  The highest inner Linggong is the inverse edge case; this
        proposal then disconnects the gong and is rolled back so
        ``fit_shuai_below_gong`` can solve the opposite ordering.
        """

        component = gong.component
        if not hasattr(component, "ang_fits"):
            return False
        old = list(component.ang_fits)
        gb, sb = bounds(gong), bounds(shuai)
        xa, xb = max(gb[0][0], sb[0][0]), min(gb[1][0], sb[1][0])
        if xb <= xa + 1e-8:
            return False
        local_x = [inverse_xy(gong, gong.transform.offset[0], y)[0]
                   for y in (sb[0][1], sb[1][1])]
        cx, width = sum(local_x) / 2, abs(local_x[1] - local_x[0])
        rows = []
        for wx0, wx1, lo0, lo1, _hi0, _hi1 in world_segments(
                shuai, xa, xb):
            ya = inverse_xy(gong, wx0, 0.0)[1]
            yb = inverse_xy(gong, wx1, 0.0)[1]
            za = lo0 - gong.transform.offset[2]
            zb = lo1 - gong.transform.offset[2]
            if yb < ya:
                ya, yb, za, zb = yb, ya, zb, za
            if yb <= ya + 1e-8:
                continue
            rows.append((cx, width, "top", ya, yb, za, zb))
        if not rows:
            return False
        component.ang_fits = [*old, *rows]
        component.__post_init__()
        invalidate(gong)
        try:
            gong_prims = prims(gong)
            residual, _ = _pair_overlap(prims(shuai), gong_prims)
            valid = solid_component_count(
                gong, primitives=gong_prims) == 1 and residual <= 1e-4
        except ValueError:
            valid = False
        if not valid:
            component.ang_fits = old
            component.__post_init__()
            invalidate(gong)
            return False
        axes = pair_contact_axes(shuai, gong, prims={
            shuai.instance_id: prims(shuai),
            gong.instance_id: gong_prims,
        })
        set_joint(
            shuai, gong, "shuaitou-on-worked-gong",
            min(20.0, max(axes.values(), default=0.0)),
            note=("orthogonal timber top follows the finished underside of "
                  "the carried Shuai; both members remain connected"),
        )
        return True

    def half_lap_gong_shuai(shuai: PartInstance,
                            gong: PartInstance) -> bool:
        """Solve a reciprocal seam when both timbers share one Ang seat."""

        sc, gc = shuai.component, gong.component
        if not hasattr(sc, "fit_bottom_spans") or \
                not hasattr(gc, "ang_fits"):
            return False
        cells = []
        for sp in prims(shuai):
            sa = _combined([sp])
            for gp in prims(gong):
                volume, _ = _pair_overlap([sp], [gp])
                if volume <= 1e-6:
                    continue
                ga = _combined([gp])
                cells.append((
                    max(sa[0][2], ga[0][2]),
                    min(sa[1][2], ga[1][2]),
                ))
        if not cells:
            return False
        zlo = max(row[0] for row in cells)
        zhi = min(row[1] for row in cells)
        if zhi <= zlo + 0.2:
            return False
        seam = (zlo + zhi) / 2

        sb, gb = bounds(shuai), bounds(gong)
        xa, xb = max(sb[0][0], gb[0][0]), min(sb[1][0], gb[1][0])
        if xb <= xa + 1e-8:
            return False
        sx0 = _local_length_coordinate(shuai, (xa, 0.0, 0.0))
        sx1 = _local_length_coordinate(shuai, (xb, 0.0, 0.0))
        if sx1 < sx0:
            sx0, sx1 = sx1, sx0

        local_x = [inverse_xy(gong, gong.transform.offset[0], y)[0]
                   for y in (sb[0][1], sb[1][1])]
        cx, width = sum(local_x) / 2, abs(local_x[1] - local_x[0])
        ya = inverse_xy(gong, xa, 0.0)[1]
        yb = inverse_xy(gong, xb, 0.0)[1]
        if yb < ya:
            ya, yb = yb, ya

        old_floor = list(sc.fit_bottom_spans)
        old_fits = list(gc.ang_fits)
        # ``solid_profile_spans`` describe the worked Shuai stock first; its
        # prescribed five-fen mouth is then measured from that face by the
        # Gong builder.  Feed the pre-mouth floor here so the *finished*
        # surface lands on ``seam`` exactly.  The former code wrote the final
        # seam as the pre-mouth floor and therefore raised the member by the
        # mouth depth a second time, producing the visible gap/clipping pair.
        station = (sx0 + sx1) / 2
        bottom_depth = max((
            depth for nx, side, width, depth in sc._all_notches()
            if side == "bottom" and abs(station - nx) < width / 2
        ), default=0.0)
        pre_mouth_floor = seam - shuai.transform.offset[2] - bottom_depth
        sc.fit_bottom_spans = [
            *old_floor,
            (sx0, sx1, pre_mouth_floor, pre_mouth_floor),
        ]
        gc.ang_fits = [
            *old_fits,
            (cx, width, "top", ya, yb,
             seam - gong.transform.offset[2],
             seam - gong.transform.offset[2]),
        ]
        sc.__post_init__()
        gc.__post_init__()
        invalidate(shuai, gong)
        try:
            shuai_prims, gong_prims = prims(shuai), prims(gong)
            residual, _ = _pair_overlap(shuai_prims, gong_prims)
            valid = solid_component_count(
                shuai, primitives=shuai_prims) == 1 and \
                solid_component_count(
                    gong, primitives=gong_prims) == 1 and residual <= 1e-4
        except ValueError:
            valid = False
        if not valid:
            sc.fit_bottom_spans = old_floor
            gc.ang_fits = old_fits
            sc.__post_init__()
            gc.__post_init__()
            invalidate(shuai, gong)
            return False
        axes = pair_contact_axes(shuai, gong, prims={
            shuai.instance_id: shuai_prims,
            gong.instance_id: gong_prims,
        })
        set_joint(
            shuai, gong, "reciprocal-shuaitou-half-lap",
            min(20.0, max(axes.values(), default=0.0)),
            note=("both timbers share an Ang seat; their exact common solid "
                  "interval is divided at one reciprocal analytic seam"),
            install_order="motion-solved",
        )
        return True

    def cap_shuai_under_parallel(shuai: PartInstance,
                                 upper: PartInstance) -> bool:
        """Keep a parallel packing timber on the finished Shuai top."""

        component = shuai.component
        old = list(component.fit_top_spans)
        sb, ub = bounds(shuai), bounds(upper)
        xa, xb = max(sb[0][0], ub[0][0]), min(sb[1][0], ub[1][0])
        if xb <= xa + 1e-8:
            return False
        x0 = _local_length_coordinate(shuai, (xa, 0.0, 0.0))
        x1 = _local_length_coordinate(shuai, (xb, 0.0, 0.0))
        if x1 < x0:
            x0, x1 = x1, x0
        ceiling = ub[0][2] - shuai.transform.offset[2]
        component.fit_top_spans = [*old, (x0, x1, ceiling, ceiling)]
        component.__post_init__()
        invalidate(shuai)
        try:
            shuai_prims = prims(shuai)
            residual, _ = _pair_overlap(shuai_prims, prims(upper))
            valid = solid_component_count(
                shuai, primitives=shuai_prims) == 1 and residual <= 1e-4
        except ValueError:
            valid = False
        if not valid:
            component.fit_top_spans = old
            component.__post_init__()
            invalidate(shuai)
            return False
        axes = pair_contact_axes(upper, shuai, prims={
            upper.instance_id: prims(upper),
            shuai.instance_id: shuai_prims,
        })
        set_joint(
            upper, shuai, "packing-timber-on-shuaitou",
            min(30.0, max(axes.values(), default=0.0)),
            note=("parallel packing timber remains level on a bounded "
                  "finished Shuai top face"),
        )
        return True

    for shuai in shuais:
        sb = bounds(shuai)
        inner = sb[1][0] <= 1e-6

        # Resolve bearing blocks first; changing the Shuai floor can remove
        # a downstream gong overlap without any second cut.
        for dou in [part for part in B.parts
                    if part is not shuai and hasattr(part.component, "face_l")]:
            if not volume_bounds_overlap(shuai, dou):
                continue
            volume, _ = _pair_overlap(prims(shuai), prims(dou))
            if volume <= 1e-4:
                continue
            # Relative height, not "inner/outer" naming, decides which
            # member receives the passage.  Prefer the textually described
            # dou-over-Shuai relief; if it cannot retain the dou's upper
            # bridge, transactionally roll it back and try a level dou seat
            # under the Shuai instead.
            solved = undercut_dou_over_shuai(shuai, dou)
            if not solved:
                solved = raise_shuai_over_dou(shuai, dou)
            if not solved:
                solved = cap_shuai_under_dou(shuai, dou)
            if not solved:
                pending_overlaps.append((
                    shuai, dou,
                    f"{shuai.instance_id} × {dou.instance_id}: no connected "
                    "reciprocal Shuai/dou relief eliminates the exact overlap",
                ))

        # Remaining orthogonal timber intersections receive a bounded
        # tunnel in the carried gong.  Parallel Angs are handled below.
        for other in B.parts:
            if other is shuai or other.component.type_name in {
                    "xiaang", "charu_ang", "angshuan", "anqi_pin"}:
                continue
            # Dous have already gone through the two dedicated connected-
            # solid proposals above.  Treating one as a generic gong here
            # can overwrite the semantic dou contract and mislabel a late
            # three-member resolution as a Linggong/Shuai joint.
            if hasattr(other.component, "face_l"):
                continue
            if not volume_bounds_overlap(shuai, other):
                continue
            volume, _ = _pair_overlap(prims(shuai), prims(other))
            if volume <= 1e-4:
                continue
            solved = False
            angle = abs((other.transform.rz - shuai.transform.rz) % 180.0)
            if abs(angle - 90.0) < 1e-6:
                if other.component.type_name in {"timu", "suantifang"}:
                    solved = fit_shuai_below_gong(shuai, other)
                if not solved:
                    solved = half_lap_gong_shuai(shuai, other)
                if not solved:
                    solved = fit_gong_below_shuai(shuai, other)
                if not solved:
                    solved = fit_shuai_below_gong(shuai, other)
            elif min(angle, 180.0 - angle) < 1e-6 and \
                    other.component.type_name == "chenfangtou":
                solved = cap_shuai_under_parallel(shuai, other)
            if not solved:
                pending_overlaps.append((
                    shuai, other,
                    f"{shuai.instance_id} × {other.instance_id}: finished "
                    f"split-Shuai node retains {volume:.3f} fen³",
                ))

        # A reciprocal gong seam can expose a valid Shuai shoulder that did
        # not exist during the first dou proposal.  Re-run only the dedicated
        # dou grammar on any exact residual; this is a deterministic fixed
        # point, not a generic component-type fallback.
        for dou in [part for part in B.parts
                    if part is not shuai and hasattr(part.component, "face_l")]:
            if not volume_bounds_overlap(shuai, dou):
                continue
            volume, _ = _pair_overlap(prims(shuai), prims(dou))
            if volume <= 1e-4:
                continue
            solved = undercut_dou_over_shuai(shuai, dou)
            if not solved:
                solved = cap_shuai_under_dou(shuai, dou)
            if not solved:
                pending_overlaps.append((
                    shuai, dou,
                    f"{shuai.instance_id} × {dou.instance_id}: final "
                    "Shuai/dou fixed-point pass cannot retain two connected "
                    "solids",
                ))

        # The lower worked face is a real bearing on the Ang whose upper
        # envelope generated it; upper-envelope meetings remain registered
        # clearances.  Determine direction from the finished analytic faces,
        # never from part names or bounding-box height.
        supported = False
        for ang in [part for part in B.parts
                    if part.component.type_name in {"xiaang", "charu_ang"}]:
            axes = pair_contact_axes(shuai, ang, prims={
                shuai.instance_id: prims(shuai),
                ang.instance_id: prims(ang),
            })
            if axes.get(3, 0.0) > 1e-4:
                ab, current = bounds(ang), bounds(shuai)
                xa, xb = max(ab[0][0], current[0][0]), \
                    min(ab[1][0], current[1][0])
                lower = False
                if xb > xa + 1e-8:
                    cuts = {xa, xb}
                    for cells in (prims(shuai), prims(ang)):
                        for row in _ang_envelope_segments(cells, xa, xb):
                            cuts |= {row[0], row[1]}
                    ordered = sorted(cuts)
                    samples = [
                        (left + right) / 2
                        for left, right in zip(ordered, ordered[1:])
                        if right > left + 1e-8
                    ]
                    for x in samples:
                        se = _ang_at(prims(shuai), x)
                        ae = _ang_at(prims(ang), x)
                        if se is not None and ae is not None and \
                                abs(se[0] - ae[1]) <= 5e-4:
                            lower = True
                            break
                if lower:
                    set_joint(
                        shuai, ang, "shuaitou-ang-bearing",
                        min(30.0, axes[3]),
                        note=("lower worked Shuai face is generated from and "
                              "bears on this Ang envelope"),
                    )
                    supported = True
            if inner and axes.get(0, 0.0) >= 20.0:
                # Plate 14-1 separates the inner Shuai as its own physical
                # stock following the lower-Ang trend.  Its level-backed
                # profile terminates at the rear plane of the entering first
                # Ang: this broad vertical face registers the two members but
                # carries no gravity load.  The sloping faces against later
                # Angs are independently declared above and remain the actual
                # worked restraint/bearing interfaces.
                set_joint(
                    shuai, ang, "shuaitou-ang-end-registration",
                    min(20.0, axes[0]), load=False,
                    note=("inner split Shuai terminates on the first-Ang rear "
                          "plane; positive-area end registration is distinct "
                          "from its separately measured sloping Ang faces"),
                )
        if not supported and inner:
            # The plate-derived below-Ang candidate is restrained by the Ang
            # above but carried at its terminal Linggong/dou node.  Accept a
            # real positive face from an existing load contract; do not
            # mislabel the upper Ang clearance as gravity support.
            by_id = {part.instance_id: part for part in B.parts}
            for joint in B.joints:
                if not joint.load_bearing or shuai.instance_id not in {
                        joint.part_id, joint.mate_id}:
                    continue
                other_id = joint.mate_id if \
                    joint.part_id == shuai.instance_id else joint.part_id
                other = by_id.get(other_id)
                if other is None:
                    continue
                axes = pair_contact_axes(shuai, other, prims={
                    shuai.instance_id: prims(shuai),
                    other.instance_id: prims(other),
                })
                if max(axes.values(), default=0.0) >= \
                        max(1e-4, joint.min_area - 1e-6):
                    supported = True
                    break
        if not supported:
            issues.append(
                f"{shuai.instance_id}: finished split Shuai has no positive-"
                "area lower Ang bearing"
            )

        shuai_islands = solid_component_count(
            shuai, primitives=prims(shuai))
        if shuai_islands != 1:
            issues.append(
                f"{shuai.instance_id}: reciprocal node split the Shuai into "
                f"{shuai_islands} solid islands"
            )

    for first, second, message in pending_overlaps:
        residual, _ = _pair_overlap(prims(first), prims(second))
        if residual > 1e-4:
            issues.append(f"{message}; final residual={residual:.3f} fen³")
    return issues


def _compile_anqi_crossings(B: _Builder) -> list[str]:
    """Compile connected anqi crossings from the finished nearby solids.

    Ordinarily the six-fen concealed qi stays whole and the crossing timber
    receives a top mouth.  At the four-puzuo ang/shuaitou/anqi node that
    full-depth rule would sever the already worked shuaitou.  There the two
    surviving webs receive a reciprocal seam inside their *actual* common
    solid interval.  Both outcomes are transactional: disconnected timber
    or residual volume is rejected rather than blessed as joinery.
    """

    from .verify import (_combined, _pair_overlap, part_prims,
                         solid_component_count)

    issues: list[str] = []
    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    anqis = [p for p in B.parts if p.component.type_name == "anqi"]
    for qi in anqis:
        qb = qi.mesh().bounds()
        for member in B.parts:
            if member is qi or member.component.type_name in {
                    "anqi", "anqi_pin", "angshuan", "xiaang", "charu_ang"}:
                continue
            mc = member.component
            if getattr(mc, "source_profile_locked", False):
                continue
            if not (hasattr(mc, "notches") or hasattr(mc, "top_notches")):
                continue
            volume, _exact = _pair_overlap(part_prims(qi), part_prims(member))
            if volume <= 1e-4:
                continue
            mb = member.mesh().bounds()
            lo, hi = _member_span_for_bounds(member, qb)
            centre, width = (lo + hi) / 2, hi - lo
            changed = False
            old_notches = list(getattr(mc, "notches", []))
            old_top_notches = list(getattr(mc, "top_notches", []))
            old_qi_fits = list(getattr(qi.component, "ang_fits", []))
            if hasattr(mc, "notches") and mb[0][2] < qb[0][2] < mb[1][2]:
                depth = member.transform.offset[2] + mc.height - qb[0][2]
                if 0 < depth < mc.height:
                    row = (centre, "top", width, depth)
                    if row not in mc.notches:
                        mc.notches.append(row); changed = True
            elif hasattr(mc, "top_notches") and mb[0][2] < qb[0][2] < mb[1][2]:
                row = (centre, width, qb[0][2] - member.transform.offset[2])
                if row not in mc.top_notches:
                    mc.top_notches.append(row); changed = True
            if not changed:
                continue
            mc.__post_init__()
            residual, _ = _pair_overlap(part_prims(qi), part_prims(member))
            valid = solid_component_count(member) == 1 and residual <= 1e-4

            if not valid and hasattr(mc, "notches") and \
                    hasattr(qi.component, "ang_fits"):
                # Roll back the unilateral six-fen opening and solve a
                # reciprocal half-lap inside every primitive intersection.
                mc.notches = old_notches
                mc.__post_init__()
                cells = []
                for qp in part_prims(qi):
                    qa = _combined([qp])
                    for mp in part_prims(member):
                        cell_volume, _ = _pair_overlap([qp], [mp])
                        if cell_volume <= 1e-6:
                            continue
                        ma = _combined([mp])
                        cells.append((max(qa[0][2], ma[0][2]),
                                      min(qa[1][2], ma[1][2])))
                if cells:
                    zlo = max(row[0] for row in cells)
                    zhi = min(row[1] for row in cells)
                else:
                    zlo = zhi = 0.0
                if zhi > zlo + 0.1:
                    seam = (zlo + zhi) / 2
                    member_depth = member.transform.offset[2] + mc.height - seam
                    member_row = (centre, "top", width, member_depth)
                    qi_x = _local_length_coordinate(
                        qi, (member.transform.offset[0],
                             member.transform.offset[1], 0.0),
                    )
                    qi_width = float(qi.component.width)
                    qi_value = seam - qi.transform.offset[2]
                    qi_row = (
                        qi_x, float(getattr(mc, "width", 10.0)), "bottom",
                        -qi_width / 2, qi_width / 2, qi_value, qi_value,
                    )
                    mc.notches.append(member_row)
                    if qi_row not in qi.component.ang_fits:
                        qi.component.ang_fits.append(qi_row)
                    mc.__post_init__()
                    qi.component.__post_init__()
                    residual, _ = _pair_overlap(
                        part_prims(qi), part_prims(member),
                    )
                    valid = solid_component_count(member) == 1 and \
                        solid_component_count(qi) == 1 and residual <= 1e-4

            if not valid:
                if hasattr(mc, "notches"):
                    mc.notches = old_notches
                if hasattr(mc, "top_notches"):
                    mc.top_notches = old_top_notches
                if hasattr(qi.component, "ang_fits"):
                    qi.component.ang_fits = old_qi_fits
                mc.__post_init__()
                qi.component.__post_init__()
                issues.append(
                    f"{qi.instance_id} × {member.instance_id}: no connected "
                    "reciprocal anqi crossing can be compiled"
                )
                continue
            pair = frozenset((qi.instance_id, member.instance_id))
            if pair not in existing:
                B.joint(
                    qi, member, "anqi-crossing", min_area=0.0, axis=None,
                    dimension=0, load=False, evidence="plate-derived",
                    sources=("YZF-PLATE-14-2", "YZF-J4-CAI"),
                )
                existing.add(pair)
    return issues


def _compile_pin_channels(B: _Builder) -> list[str]:
    """Subtract exact 4×2 vertical channels for every angshuan crossing."""

    from .verify import _pair_overlap, part_prims

    issues: list[str] = []
    pins = [p for p in B.parts if p.component.type_name == "angshuan"]
    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    for pin in pins:
        pb = pin.mesh().bounds()
        for member in B.parts:
            if member is pin or member.component.type_name == "angshuan":
                continue
            mc = member.component
            if getattr(mc, "source_profile_locked", False):
                continue
            mb = member.mesh().bounds()
            envelope_crossing = all(
                min(pb[1][axis], mb[1][axis]) >
                max(pb[0][axis], mb[0][axis]) + 1e-6
                for axis in range(3)
            )
            volume, _exact = _pair_overlap(part_prims(pin), part_prims(member))
            # Another fitted void (notably an ang passage through an anqi)
            # can hide this pin/member crossing from a final solid-overlap
            # query.  The pin still needs its own full-height withdrawal
            # channel through every generator envelope it penetrates.
            if volume <= 1e-4 and not (
                    envelope_crossing and hasattr(mc, "vertical_channels")):
                continue
            if not hasattr(mc, "vertical_channels"):
                issues.append(
                    f"{pin.instance_id} crosses {member.instance_id}, whose generator "
                    "does not expose a vertical channel"
                )
                continue
            theta = math.radians(member.transform.rz)
            local = []
            for x in (pb[0][0], pb[1][0]):
                for y in (pb[0][1], pb[1][1]):
                    dx = x - member.transform.offset[0]
                    dy = y - member.transform.offset[1]
                    local.append((math.cos(theta) * dx + math.sin(theta) * dy,
                                  -math.sin(theta) * dx + math.cos(theta) * dy))
            xs, ys = zip(*local)
            row = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                   max(xs) - min(xs), max(ys) - min(ys))
            if row not in mc.vertical_channels:
                mc.vertical_channels.append(row)
                mc.__post_init__()
            pair = frozenset((pin.instance_id, member.instance_id))
            if pair not in existing:
                B.joint(
                    pin, member, "pin-channel", min_area=0.0, axis=None,
                    dimension=0, load=False, evidence="plate-derived",
                    sources=("YZF-J4-ANG", "YZF-PLATE-14-1"),
                )
                existing.add(pair)
    return issues


def _declare_closed_final_contacts(B: _Builder) -> None:
    """Declare only historically/mechanically permitted residual contacts.

    Fit compilers already declare every cut they create.  Some prescribed
    members merely arrive at a coincident face (rather than beginning as an
    overlap), so they need a final semantic pass.  This is deliberately a
    closed type-pair grammar: an unknown contact remains an audit error.
    """

    from .verify import (pair_boundary_meeting, pair_contact_axes,
                         pair_line_contact, part_prims)

    # mode, evidence sources.  ``stack`` becomes a gravity bearing only when
    # there is a real horizontal face; otherwise it is a side registration.
    rules = {
        frozenset(("anqi", "huagong")): ("registration", ("YZF-PLATE-14-2",)),
        frozenset(("anqi", "huatouzi_huagong")): ("registration", ("YZF-PLATE-14-2",)),
        frozenset(("anqi", "sandou")): ("end-engagement", ("YZF-PLATE-14-2",)),
        frozenset(("anqi", "chenfangtou")): ("registration", ("YZF-J5-CHENFANGTOU", "YZF-PLATE-14-2")),
        frozenset(("anqi", "angshuan")): ("pin-guide", ("YZF-PLATE-14-1", "YZF-PLATE-14-2")),
        frozenset(("angshuan", "qixindou")): ("pin-guide", ("YZF-PLATE-14-1",)),
        frozenset(("chenfangtou", "qixindou")): ("stack", ("YZF-J5-CHENFANGTOU", "YZF-J4-DOU")),
        frozenset(("huatouzi_huagong", "mangong")): ("stack", ("YZF-J4-SEQUENCE",)),
        frozenset(("huatouzi_huagong", "zhutoufang")): ("registration", ("YZF-J4-SEQUENCE", "YZF-J4-JOINERY")),
        frozenset(("huatouzi_huagong", "shuaitou")): ("stack", ("YZF-J4-SHUAITOU",)),
        frozenset(("huagong", "huatouzi_huagong")): ("stack", ("YZF-J4-SEQUENCE",)),
        frozenset(("huagong", "mangong")): ("stack", ("YZF-J4-SEQUENCE",)),
        frozenset(("huagong", "zhutoufang")): ("registration", ("YZF-J4-SEQUENCE", "YZF-J4-JOINERY")),
        frozenset(("huatouzi_huagong", "qixindou")): ("stack", ("YZF-J4-DOU",)),
        frozenset(("fourth_inner_huagong", "huatouzi_huagong")): ("stack", ("YZF-J17-INVENTORY", "YZF-PLATE-07-2")),
        frozenset(("fourth_inner_huagong", "xiaang")): ("slope", ("YZF-J17-INVENTORY", "YZF-PLATE-07-2")),
        frozenset(("jiaohudou", "xiaang")): ("registration", ("YZF-J4-ANG", "YZF-PLATE-07-2")),
        frozenset(("guazigong", "jiaohudou")): ("stack", ("YZF-J4-DOU", "YZF-PLATE-07-2")),
        frozenset(("guazigong", "shuaitou")): ("registration", ("YZF-J4-SHUAITOU", "YZF-PLATE-07-2")),
        frozenset(("guazigong", "xiaang")): ("registration", ("YZF-J4-ANG", "YZF-J4-SEQUENCE")),
        frozenset(("luohanfang", "xiaang")): ("registration", ("YZF-J4-ANG",)),
        frozenset(("luohanfang", "shuaitou")): ("registration", ("YZF-J4-SHUAITOU", "YZF-PLATE-07-2")),
        frozenset(("mangong", "xiaang")): ("registration", ("YZF-J4-ANG",)),
        frozenset(("mangong", "shuaitou")): ("registration", ("YZF-J4-SHUAITOU",)),
        frozenset(("qixindou", "shuaitou")): ("registration", ("YZF-J4-SHUAITOU", "YZF-PLATE-14-1")),
        frozenset(("shuaitou", "zhutoufang")): ("registration", ("YZF-J4-SHUAITOU", "YZF-J4-SEQUENCE")),
        frozenset(("shuaitou", "shuaitou")): ("registration", ("YZF-J17-INVENTORY", "YZF-PLATE-14-1")),
        frozenset(("shuaitou", "suantifang")): ("stack", ("YZF-J4-SHUAITOU", "YZF-J4-SEQUENCE")),
        frozenset(("shuaitou", "timu")): ("stack", ("YZF-J4-SHUAITOU", "YZF-J5-TIMU")),
        frozenset(("chenfangtou", "mangong")): ("registration", ("YZF-J5-CHENFANGTOU",)),
    }
    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    prims = {part.instance_id: part_prims(part) for part in B.parts}
    for index, a in enumerate(B.parts):
        for b in B.parts[index + 1:]:
            pair = frozenset((a.instance_id, b.instance_id))
            if pair in existing:
                continue
            rule = rules.get(frozenset((a.component.type_name,
                                        b.component.type_name)))
            if rule is None:
                continue
            mode, sources = rule
            axes = pair_contact_axes(a, b, prims=prims)
            if sum(axes.values()) > 0.5:
                axis = max(axes, key=axes.get)
                area = axes[axis]
                load = False
                kind = mode
                minimum = 4.0
                if mode == "slope":
                    if axes.get(3, 0.0) < 20.0:
                        continue
                    axis, minimum, load, kind = 3, 20.0, True, "slope-bearing"
                elif mode == "stack" and axes.get(2, 0.0) >= 20.0:
                    axis, minimum, load, kind = 2, 20.0, True, "bearing"
                elif area < minimum:
                    continue

                # For gravity contacts, the higher stock is the
                # installed/carried member.  Registrations keep deterministic
                # creation order.
                type_pair = frozenset((a.component.type_name,
                                       b.component.type_name))
                if mode == "slope" and type_pair == frozenset((
                        "fourth_inner_huagong", "xiaang")):
                    carried = a if a.component.type_name == "xiaang" else b
                    mate = b if carried is a else a
                elif load:
                    ab, bb = a.mesh().bounds(), b.mesh().bounds()
                    carried, mate = ((a, b) if ab[0][2] >= bb[0][2]
                                     else (b, a))
                else:
                    carried, mate = ((a, b) if a.step >= b.step else (b, a))
                B.joint(
                    carried, mate, kind, min_area=minimum, axis=axis,
                    dimension=2, load=load, evidence="mechanical",
                    sources=sources,
                    note=("closed final-contact grammar; unknown type pairs "
                          "remain errors"),
                )
                existing.add(pair)
                continue

            # Positive-area contacts are the only candidates for gravity.  A
            # few prescribed sequential nodes meet exactly at an edge/corner
            # after their fitted openings are cut.  Keep those visible as
            # explicit non-load boundary registrations, but only for the same
            # closed type/source grammar.
            line = pair_line_contact(a, b, prims=prims)
            if line > 1e-6:
                dimension, minimum, measured = 1, min(1.0, line), line
            elif pair_boundary_meeting(a, b, prims=prims):
                dimension, minimum, measured = 0, 0.0, 0.0
            else:
                continue
            carried, mate = (a, b) if a.step >= b.step else (b, a)
            B.joint(
                carried, mate, "boundary-registration",
                min_area=minimum, axis=None, dimension=dimension, load=False,
                evidence="mechanical", sources=sources,
                note=("closed final-contact grammar; exact lower-dimensional "
                      f"meeting ({measured:.3f} {'fen' if dimension == 1 else 'point'}); "
                      "never counted as gravity support"),
            )
            existing.add(pair)


def _reconcile_finished_zero_relations(B: _Builder) -> None:
    """Bind provisional zero-dimensional labels to the finished geometry.

    Fit passes can turn an initial crossing into a face, a line/point, or a
    real gap.  The old audit reported all four as ``point / clearance``.  This
    pass upgrades measured registrations and renames separated ones so the
    contract and viewer describe the final state rather than an intermediate
    construction state.
    """

    from .verify import (pair_boundary_meeting, pair_contact_axes,
                         pair_line_contact, part_prims)

    by_id = {part.instance_id: part for part in B.parts}
    prims = {part.instance_id: part_prims(part) for part in B.parts}
    for index, joint in enumerate(B.joints):
        if joint.load_bearing or joint.contact_dimension != 0:
            continue
        if "clearance" in joint.kind or joint.kind == "dou-relief":
            continue
        part, mate = by_id[joint.part_id], by_id[joint.mate_id]
        axes = pair_contact_axes(part, mate, prims=prims)
        if sum(axes.values()) > 0.5:
            axis, area = max(axes.items(), key=lambda row: row[1])
            minimum = min(1.0, area)
            if joint.kind == "fourth-chao-qixin-worked-passage" and \
                    axes.get(3, 0.0) >= 20.0:
                axis, area, minimum = 3, axes[3], 20.0
            B.joints[index] = replace(
                joint, axis=axis, min_area=minimum,
                contact_dimension=2,
                note=(joint.note +
                      f"; finished relationship is a {area:.3f} fen² face"),
            )
            continue
        line = pair_line_contact(part, mate, prims=prims)
        if line > 1e-6:
            B.joints[index] = replace(
                joint, axis=None, min_area=min(1.0, line),
                contact_dimension=1,
                note=(joint.note +
                      f"; finished relationship is a {line:.3f}-fen line"),
            )
            continue
        if pair_boundary_meeting(part, mate, prims=prims):
            B.joints[index] = replace(
                joint, axis=None, min_area=0.0, contact_dimension=0,
                note=(joint.note +
                      "; finished relationship is lower-dimensional boundary contact"),
            )
            continue
        kind = joint.kind.replace("registration", "clearance")
        if "clearance" not in kind:
            kind = f"{kind}-clearance"
        B.joints[index] = replace(
            joint, kind=kind, axis=None, min_area=0.0,
            contact_dimension=0,
            note=(joint.note +
                  "; later fitted work leaves a verified clear gap"),
        )


def _reconcile_finished_nonload_faces(B: _Builder) -> list[str]:
    """Bind worked-mouth contracts to the *finished* generated surfaces.

    Ang fitting is followed by reciprocal dou, anqi and pin-channel passes.
    Those passes may split a sloping contact into a level shoulder or side
    face without changing the intended non-load registration.  A contract
    recorded before them would measure the obsolete intermediate mesh.  This
    final pass therefore rebinds only the two non-load worked-mouth kinds to
    the strongest real face on the completed solids; it never repairs or
    relaxes a gravity-bearing joint.
    """

    from .verify import _pair_overlap, pair_contact_axes, part_prims

    by_id = {part.instance_id: part for part in B.parts}
    issues: list[str] = []
    kinds = {"ang-worked-mouth", "ang-worked-registration"}
    for index, joint in enumerate(B.joints):
        if joint.kind not in kinds:
            continue
        if joint.load_bearing:
            # Load-bearing fitted mouths are reconciled separately and may
            # become clearance only after another proven support path has
            # replaced them.
            continue
        part = by_id[joint.part_id]
        mate = by_id[joint.mate_id]
        axes = pair_contact_axes(part, mate)
        if not axes or max(axes.values()) < 1.0 - 1e-6:
            residual, _ = _pair_overlap(part_prims(part), part_prims(mate))
            if residual <= 1e-4:
                # A later Ang tier can deepen the opposite face of the same
                # transverse member, changing an earlier shallow registration
                # into a bounded pass-through corridor.  Preserve that exact
                # final relationship as clearance; do not demand a fictitious
                # face from the obsolete intermediate mesh.
                B.joints[index] = replace(
                    joint, kind="superseded-ang-clearance", min_area=0.0,
                    axis=None, contact_dimension=0, load_bearing=False,
                    note=(joint.note + "; later fitted Ang tier leaves an "
                          "intentional exact zero-overlap corridor"),
                )
                continue
            issues.append(
                f"{part.instance_id} × {mate.instance_id}: final worked ang "
                f"registration retains {residual:.3f} fen³ but has no "
                "positive face"
            )
            continue
        axis, area = max(axes.items(), key=lambda row: row[1])
        B.joints[index] = replace(
            joint,
            axis=axis,
            min_area=1.0,
            note=(joint.note +
                  f"; rebound to finished analytic face {area:.3f} fen²"),
        )
    return issues


def _reconcile_finished_load_mouths(B: _Builder) -> list[str]:
    """Keep final Ang-mouth load paths explicit after later tier work.

    A denser preset can add a second Ang or counted-heart Gong at the same
    station after an earlier open mouth was recorded.  If that later member
    replaces the first support face, the old relation may become a side
    registration or a true clearance—but only when the formerly carried part
    has another measured load-bearing contract.  This prevents a stale joint
    from failing while also preventing the compiler from silently orphaning a
    structural member.
    """

    from .verify import _pair_overlap, pair_contact_axes, part_prims

    fixed_kinds = {
        "ang-worked-mouth", "ang-square-open-mouth",
        "ang-on-qixindou-open-mouth", "qixindou-on-ang-open-mouth",
        "riding-notch",
    }
    by_id = {part.instance_id: part for part in B.parts}
    issues: list[str] = []

    def measured(joint: JointContract) -> float:
        part = by_id[joint.part_id]
        mate = by_id[joint.mate_id]
        axes = pair_contact_axes(part, mate)
        if joint.contact_dimension != 2:
            return 0.0
        if joint.axis is not None:
            return axes.get(joint.axis, 0.0)
        return max(axes.values(), default=0.0)

    for index, joint in enumerate(B.joints):
        if not joint.load_bearing or not (
                joint.kind in fixed_kinds or
                joint.kind.startswith("counted-ang-")):
            continue
        part = by_id[joint.part_id]
        mate = by_id[joint.mate_id]
        axes = pair_contact_axes(part, mate)
        structural = {
            axis: area for axis, area in axes.items() if axis in {2, 3}
        }
        if structural:
            axis, area = max(structural.items(), key=lambda item: item[1])
        else:
            axis, area = None, 0.0
        if area + 1e-9 >= joint.min_area:
            B.joints[index] = replace(
                joint, axis=axis,
                note=(joint.note +
                      f"; final structural face {area:.3f} fen²"),
            )
            continue

        alternative = next((
            candidate for candidate in B.joints
            if candidate is not joint and candidate.load_bearing and
            candidate.part_id == joint.part_id and
            measured(candidate) + 1e-9 >= candidate.min_area
        ), None)
        residual, _ = _pair_overlap(part_prims(part), part_prims(mate))
        if alternative is None or residual > 1e-4:
            issues.append(
                f"{part.instance_id} × {mate.instance_id}: final "
                f"{joint.kind} has {area:.3f} fen² structural contact and "
                f"{residual:.3f} fen³ overlap; no alternate proven support"
            )
            continue

        if axes and max(axes.values()) >= 4.0 - 1e-6:
            reg_axis, reg_area = max(axes.items(), key=lambda item: item[1])
            kind, dimension, minimum = \
                "superseded-ang-registration", 2, 4.0
        else:
            reg_axis, reg_area = None, 0.0
            kind, dimension, minimum = \
                "superseded-ang-clearance", 0, 0.0
        B.joints[index] = replace(
            joint, kind=kind, min_area=minimum, axis=reg_axis,
            contact_dimension=dimension, load_bearing=False,
            install_order="motion-solved",
            note=(joint.note + "; later tier supersedes this load face; "
                  f"{alternative.joint_id} carries the part; final "
                  f"registration {reg_area:.3f} fen²"),
        )
    return issues


def _reconcile_finished_shuaitou_faces(B: _Builder) -> list[str]:
    """Re-measure split-Shuai contracts on the final analytic solids.

    These contracts are first created while the reciprocal node is being
    compiled.  Subsequent pin channels and neighbouring three-member seams
    may trim that same face.  The final contract therefore keeps a documented
    nominal minimum and is rebound to its intended face direction; it is not
    relaxed to whatever incidental contact happens to survive.

    The 9.5-fen² dou threshold represents the one-fen 子荫 working face shown
    on the Shuai plate across nominal ten-fen stock, with only the verifier's
    analytic tolerance.  Other thresholds retain the compiler's established
    face-area contracts.
    """

    from .verify import _pair_overlap, pair_contact_axes, part_prims

    # kind: (intended face axis, required finished area).  ``None`` selects
    # the strongest generated relief face: depending on its station, a dou
    # can bear on the oblique passage itself or on its horizontal shoulders.
    requirements = {
        "shuaitou-dou-bearing": (2, 9.5),
        "dou-over-shuaitou": (None, 9.5),
        "dou-on-worked-shuaitou": (2, 20.0),
        "reciprocal-shuaitou-half-lap": (2, 20.0),
        "linggong-on-worked-shuaitou": (2, 20.0),
        "shuaitou-on-worked-gong": (2, 20.0),
        "packing-timber-on-shuaitou": (2, 30.0),
        "shuaitou-ang-bearing": (3, 30.0),
    }
    by_id = {part.instance_id: part for part in B.parts}
    issues: list[str] = []
    for index, joint in enumerate(B.joints):
        requirement = requirements.get(joint.kind)
        if requirement is None:
            continue
        intended_axis, minimum = requirement
        part = by_id[joint.part_id]
        mate = by_id[joint.mate_id]
        axes = pair_contact_axes(part, mate)
        if intended_axis is None and axes:
            intended_axis, area = max(axes.items(), key=lambda row: row[1])
        else:
            area = axes.get(intended_axis, 0.0)
        B.joints[index] = replace(
            joint, axis=intended_axis, contact_dimension=2,
            min_area=minimum,
            note=(joint.note +
                  f"; final intended face measures {area:.3f} fen²"),
        )
        if area + 1e-9 < minimum:
            alternative = None
            for candidate in B.joints:
                if candidate is joint or not candidate.load_bearing or \
                        candidate.part_id != part.instance_id:
                    continue
                candidate_mate = by_id[candidate.mate_id]
                candidate_axes = pair_contact_axes(part, candidate_mate)
                candidate_area = candidate_axes.get(
                    candidate.axis, 0.0,
                ) if candidate.axis is not None else sum(
                    candidate_axes.values(),
                )
                if candidate_area + 1e-9 >= candidate.min_area:
                    alternative = candidate
                    break
            residual, _ = _pair_overlap(part_prims(part), part_prims(mate))
            if alternative is not None and residual <= 1e-4:
                B.joints[index] = replace(
                    B.joints[index],
                    kind="superseded-shuaitou-clearance", min_area=0.0,
                    axis=None, contact_dimension=0, load_bearing=False,
                    install_order="motion-solved",
                    note=(B.joints[index].note + "; provisional node face "
                          f"is absent after reciprocal finishing; "
                          f"{alternative.joint_id} supplies verified support"),
                )
                continue
            issues.append(
                f"{part.instance_id} × {mate.instance_id}: finished "
                f"{joint.kind} face is {area:.3f} fen²; documented contract "
                f"requires {minimum:.3f} fen²"
            )
    return issues

def _inventory(n: int) -> InventoryContract:
    counts = {
        "huagong": _COUNT["huagong"][n],
        "huatouzi_huagong": 1,
        "nidaogong": 1,
        "linggong": 2,
        "shuaitou": 1,
        "chenfangtou": 1,
        "ludou": 1,
        "anqi": _COUNT["anqi"][n],
        "angshuan": 2,
        "guazigong": _COUNT["guazigong"][n],
        "mangong": _COUNT["mangong"][n],
        "xiaang": _COUNT["xiaang"][n],
        "jiaohudou": _COUNT["jiaohudou"][n],
        "qixindou": _COUNT["qixindou"][n],
        "sandou": _COUNT["sandou"][n],
    }
    return InventoryContract(
        counts, ("YZF-J17-INVENTORY",),
        "殿阁外檐补间铺作；四至八铺作；内外重栱计心；外跳下昂",
    )


def _pin_set(B: _Builder, tag: str, x: float, z: float,
             lower: PartInstance, anqi: PartInstance, upper: PartInstance,
             positions: tuple[float, float]) -> None:
    for index, local_y in enumerate(positions):
        pin = B.add(create("anqi_pin"), f"anqi_pin_{tag}_{index}",
                    (x, local_y, z), rz=90, motion_kind="pin-slide")
        B.joint(pin, anqi, "pin", min_area=8, axis=None, load=False,
                evidence="plate-derived", sources=("YZF-PLATE-14-2",))
        B.joint(pin, lower, "pin", min_area=4, axis=None, load=False,
                evidence="plate-derived", sources=("YZF-PLATE-14-2",))
        # The pin is driven into the lower stack first; the upper gong is
        # then lowered over its exposed tenon.  Reversing this edge would
        # require the pin to pass through an already seated upper member.
        B.joint(upper, pin, "pin", min_area=4, axis=None, load=False,
                evidence="plate-derived", sources=("YZF-PLATE-14-2",))


def _gong_stack(B: _Builder, lower: PartInstance, x: float, lower_z: float,
                tag: str, fang_type: str, fang_length: float,
                *, central: bool = False, make_fang: bool = True) -> dict:
    # Two end dous sit on the documented ±26-fen lower-gong seats.
    lower_dous = []
    for side in (-1, 1):
        dou = B.add(create("sandou"), f"sandou_{tag}_lower_{side:+d}",
                    (x, side * 26.0, lower_z + CAI))
        B.joint(dou, lower, "bearing", min_area=20, axis=2,
                sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
        lower_dous.append(dou)

    upper_comp = create("mangong")
    short_anqi = None
    if central:
        lower.component.mortises += [(-10.0, "top", 4.0, 2.0, 4.0),
                                     (10.0, "top", 4.0, 2.0, 4.0)]
        upper_comp.mortises += [(-10.0, "bottom", 4.0, 2.0, 4.0),
                                (10.0, "bottom", 4.0, 2.0, 4.0)]
        short_anqi = B.add(
            create("anqi", length=46.0, exposed_length=42.0,
                   pin_positions=(-10.0, 10.0)),
            f"anqi_{tag}_46", (x, 0.0, lower_z + CAI), rz=90,
        )
        B.joint(short_anqi, lower, "bearing", min_area=80, axis=2,
                evidence="plate-derived",
                sources=("YZF-J17-INVENTORY", "YZF-PLATE-14-2"))

    upper = B.add(upper_comp, f"mangong_{tag}",
                  (x, 0.0, lower_z + ZUCAI), rz=90)
    for dou in lower_dous:
        B.joint(upper, dou, "dou-mouth", min_area=30, axis=2,
                sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
    if short_anqi is not None:
        B.joint(upper, short_anqi, "bearing", min_area=80, axis=2,
                evidence="plate-derived",
                sources=("YZF-J17-INVENTORY", "YZF-PLATE-14-2"))
        _pin_set(B, f"{tag}_46", x, lower_z + CAI,
                 lower, short_anqi, upper, (-10.0, 10.0))

    upper_dous = []
    for side in (-1, 1):
        dou = B.add(create("sandou"), f"sandou_{tag}_upper_{side:+d}",
                    (x, side * 41.0, lower_z + ZUCAI + CAI))
        B.joint(dou, upper, "bearing", min_area=20, axis=2,
                sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
        upper_dous.append(dou)

    qixin = None
    long_anqi = None
    if not central:
        qixin = B.add(create("qixindou"), f"qixindou_{tag}",
                      (x, 0.0, lower_z + ZUCAI + CAI), rz=90)
        B.joint(qixin, upper, "bearing", min_area=16, axis=2,
                sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
    else:
        upper.component.mortises += [(-20.0, "top", 4.0, 2.0, 4.0),
                                     (20.0, "top", 4.0, 2.0, 4.0)]
        long_anqi = B.add(
            create("anqi", length=76.0, exposed_length=72.0,
                   pin_positions=(-20.0, 20.0)),
            f"anqi_{tag}_76", (x, 0.0, lower_z + ZUCAI + CAI), rz=90,
        )
        B.joint(long_anqi, upper, "bearing", min_area=160, axis=2,
                evidence="plate-derived",
                sources=("YZF-J17-INVENTORY", "YZF-PLATE-14-2"))

    fang = None
    if make_fang:
        fang_comp = create(fang_type, length=fang_length)
        if central:
            fang_comp.mortises += [(-20.0, "bottom", 4.0, 2.0, 4.0),
                                   (20.0, "bottom", 4.0, 2.0, 4.0)]
        fang = B.add(fang_comp, f"{fang_type}_{tag}",
                     (x, 0.0, lower_z + 2 * ZUCAI), rz=90)
        for dou in upper_dous:
            B.joint(fang, dou, "dou-mouth", min_area=30, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))
        if qixin is not None:
            B.joint(fang, qixin, "dou-mouth", min_area=20, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))
        if long_anqi is not None:
            B.joint(fang, long_anqi, "bearing", min_area=160, axis=2,
                    evidence="plate-derived",
                    sources=("YZF-J17-INVENTORY", "YZF-PLATE-14-2"))
            _pin_set(B, f"{tag}_76", x, lower_z + ZUCAI + CAI,
                     upper, long_anqi, fang, (-20.0, 20.0))

    return {
        "upper": upper, "upper_dous": upper_dous, "qixin": qixin,
        "fang": fang, "upper_top": lower_z + ZUCAI + CAI,
    }


def build_puzuo(params: PuzuoParams) -> BracketSet:
    p, n = params, params.puzuo
    B = _Builder(unsafe=p.unsafe)
    xo = _cumsum(p.runs)
    xi = _cumsum(p.inner_runs, -1.0)
    head_base: dict[tuple[str, int], float] = {}
    head_dou: dict[tuple[str, int], PartInstance] = {}
    trans_at: dict[tuple[str, int], PartInstance] = {}
    fourth_inner: PartInstance | None = None
    unresolved: list[str] = []
    if p.unsafe:
        if (p.miao, p.ang) != _canonical_pair(n):
            unresolved.append("non-canonical miao/ang proposal has no closed juan 17 inventory")
        if not p.jixin:
            unresolved.append("偷心 variant is outside the strict external-eave inventory")

    ludou = B.add(
        create("ludou"), "ludou", (0.0, 0.0, 0.0),
        note="阑额 lan'e external-support port",
    )
    nidao = B.add(create("nidaogong"), "nidaogong",
                  (0.0, 0.0, LUDOU_SEAT), rz=90)
    _fit_baoer(nidao, ludou)
    B.joint(nidao, ludou, "dou-mouth", min_area=60, axis=2,
            sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))

    ang_parts: list[PartInstance] = []
    if n == 4:
        target = LUDOU_SEAT + CAI
        slope, run = p.ang_slope, p.runs[0]
        axis_z = target + slope * (run + 8.0) - 7.5
        bearing_bottom = axis_z - 7.5
        hybrid = B.add(
            create("huatouzi_huagong", inner_reach=abs(xi[0]),
                   wedge_height=bearing_bottom - LUDOU_SEAT,
                   notch_centers=[0.0],
                   top_notches=[(0.0, 10.0, CAI)]),
            "huatouzi_huagong_1", (0.0, 0.0, LUDOU_SEAT),
        )
        B.joint(hybrid, ludou, "dou-mouth", min_area=30, axis=2,
                sources=("YZF-J4-SEQUENCE", "YZF-J17-INVENTORY"))
        B.joint(hybrid, nidao, "half-lap", min_area=30, axis=2,
                sources=("YZF-J4-JOINERY",))
        ang = B.add(create("charu_ang", slope=slope, run=run,
                           overall_length=_ANG_LENGTHS[n][0],
                           support_back=10.0, support_front=14.0),
                    "charu_ang_1", (0.0, 0.0, axis_z),
                    motion_kind="ang-slide")
        ang.component.inventory_type = "xiaang"
        B.joint(ang, hybrid, "bearing", min_area=80, axis=2,
                sources=("YZF-J4-ANG", "YZF-J17-INVENTORY"))
        ang_parts.append(ang)
        head_base[("i", 1)] = LUDOU_SEAT + CAI
        head_base[("o", 1)] = target
        for side, x, dtype in (("i", xi[0], "jiaohudou"),
                               ("o", xo[0], "jiaohudou_ang")):
            dou = B.add(create(dtype), f"jiaohudou_{side}1",
                        (x, 0.0, head_base[(side, 1)]),
                        rz=90 if dtype == "jiaohudou_ang" else 0)
            B.joint(dou, hybrid if side == "i" else ang, "bearing",
                    min_area=40, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J4-ANG"))
            head_dou[(side, 1)] = dou
    else:
        center = (xo[0] + xi[0]) / 2
        common = B.add(
            create("dancai_huagong", length=72.0,
                   seat_centers=[xi[0] - center, xo[0] - center],
                   notch_x=-center),
            "huagong_1", (center, 0.0, LUDOU_SEAT),
        )
        B.joint(common, ludou, "dou-mouth", min_area=40, axis=2,
                sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
        B.joint(common, nidao, "half-lap", min_area=30, axis=2,
                sources=("YZF-J4-JOINERY",))
        for side, x in (("i", xi[0]), ("o", xo[0])):
            head_base[(side, 1)] = LUDOU_SEAT + CAI
            dou = B.add(create("jiaohudou"), f"jiaohudou_{side}1",
                        (x, 0.0, head_base[(side, 1)]))
            B.joint(dou, common, "bearing", min_area=40, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
            head_dou[(side, 1)] = dou

        # The prescribed second chao of seven/eight-puzuo is a full-cai gong.
        if p.miao == 2:
            base = head_base[("o", 1)] + SMALL_DOU_SEAT
            center = (xo[1] + xi[1]) / 2
            notches = [
                (xo[0] - center, "bottom", 20.0, 5.0),
                (xi[0] - center, "bottom", 20.0, 5.0),
            ]
            second = B.add(
                create("huagong", length=xo[1] - xi[1] + 12.0,
                       seat_centers=[xi[1] - center, xi[0] - center,
                                     xo[0] - center, xo[1] - center],
                       center_notch=None, notches=notches),
                "huagong_2", (center, 0.0, base),
            )
            trans_at[("o", 1)] = second
            trans_at[("i", 1)] = second
            for side, x in (("i", xi[1]), ("o", xo[1])):
                head_base[(side, 2)] = base + CAI
                dou = B.add(create("jiaohudou"), f"jiaohudou_{side}2",
                            (x, 0.0, head_base[(side, 2)]))
                B.joint(dou, second, "bearing", min_area=40, axis=2,
                        sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
                head_dou[(side, 2)] = dou

        # Combined outer huatouzi / inner huagong at the first ang layer.
        level = p.miao
        bearing_x = xo[level - 1]
        inner_head_x = xi[level]
        base = head_base[("o", level)] + SMALL_DOU_SEAT
        run = p.runs[level]
        target = _ANG_HEAD_BASES[n][0]
        axis_z = target + p.ang_slope * (run + 8.0) - 7.5
        raw_bottom = axis_z - 7.5
        desired_bottom = max(base + CAI, raw_bottom)
        bearing_lift = desired_bottom - raw_bottom
        notch_centres = [0.0, -bearing_x]
        if level <= p.inner_jumps:
            notch_centres.append(xi[level - 1] - bearing_x)
        hybrid = B.add(
            create("huatouzi_huagong", inner_reach=bearing_x - inner_head_x,
                   wedge_height=desired_bottom - base,
                   notch_centers=sorted(set(notch_centres)),
                   top_notches=[(-bearing_x, 10.0, CAI)],
                   ang_tail_clearance=(p.ang_slope, axis_z - base, 10.0)),
            f"huatouzi_huagong_{level + 1}", (bearing_x, 0.0, base),
        )
        trans_at[("o", level)] = hybrid
        if level <= p.inner_jumps:
            trans_at[("i", level)] = hybrid
        head_base[("i", level + 1)] = base + CAI
        idou = B.add(create("jiaohudou"), f"jiaohudou_i{level + 1}",
                     (inner_head_x, 0.0, head_base[("i", level + 1)]))
        B.joint(idou, hybrid, "bearing", min_area=40, axis=2,
                sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
        head_dou[("i", level + 1)] = idou

        ang = B.add(
            create("xiaang", slope=p.ang_slope, run=run, jumps=1,
                   overall_length=_ANG_LENGTHS[n][0],
                   bearing_lift=bearing_lift,
                   # The continuous outer 华头子 head spans ten fen behind
                   # and fourteen fen in front of the bearing centre.  Its
                   # whole worked pad receives the first ang; limiting the
                   # level underside to the generic 0..9 projection made
                   # the ang pass through both shoulders of that same pad.
                   support_back=10.0, support_front=14.0),
            "xiaang_1", (bearing_x, 0.0, axis_z), motion_kind="ang-slide",
        )
        B.joint(ang, hybrid, "bearing", min_area=40, axis=3,
                sources=("YZF-J4-ANG", "YZF-J17-INVENTORY"))
        ang_parts.append(ang)
        outer_index = level + 1
        head_base[("o", outer_index)] = target
        odou = B.add(create("jiaohudou_ang"), f"jiaohudou_o{outer_index}",
                     (xo[outer_index - 1], 0.0, target), rz=90)
        B.joint(odou, ang, "bearing", min_area=40, axis=2,
                sources=("YZF-J4-ANG", "YZF-PLATE-03-2-4"))
        head_dou[("o", outer_index)] = odou

        # Each further ang bears on the solved 骑昂 pad of the previous dou.
        for ang_index in range(1, p.ang):
            current = p.miao + ang_index
            next_index = current + 1
            run = p.runs[next_index - 1]
            target = _ANG_HEAD_BASES[n][ang_index]
            axis_z = target + p.ang_slope * (run + 8.0) - 7.5
            bearing_bottom = axis_z - 7.5
            carrier = head_dou[("o", current)]
            riding_height = bearing_bottom - carrier.transform.offset[2]
            carrier.component.riding_pad_top = riding_height
            carrier.component.riding_bed = (p.ang_slope, riding_height)
            # The previous Ang carries this dou on its level head platform.
            # The *next* Ang enters through a downward-open oblique mouth;
            # plate 03-2-4 shows that face across the complete 14-fen radial
            # band.  The swapped local axes map local Y to world X at rz=90.
            # This must be a top relief: cutting upward from the underside
            # erases the previous Ang/dou bearing and leaves a collision wedge
            # inside the new Ang.
            carrier.component.top_reliefs = [
                # The receiving mouth traverses the full 18-fen radial face;
                # the 14-fen figure belongs to the tapered *bottom footprint*
                # of the dou, not to the opening at the ear face.  Limiting
                # this cut to 14 left a real two-fen collision wedge at the
                # outer ear of the third Ang receiver.
                (0.0, 0.0, 10.0, 18.0,
                 riding_height, p.ang_slope),
            ]
            carrier.component.__post_init__()
            ang = B.add(
                create("xiaang", slope=p.ang_slope, run=run, jumps=1,
                       overall_length=_ANG_LENGTHS[n][ang_index],
                       support_flat=False),
                f"xiaang_{ang_index + 1}",
                (xo[current - 1], 0.0, axis_z), motion_kind="ang-slide",
            )
            B.joint(ang, carrier, "riding-notch", min_area=24, axis=3,
                    sources=("YZF-J4-ANG", "YZF-PLATE-03-2-4"))
            ang_parts.append(ang)
            head_base[("o", next_index)] = target
            dou = B.add(create("jiaohudou_ang"),
                        f"jiaohudou_o{next_index}",
                        (xo[next_index - 1], 0.0, target), rz=90)
            B.joint(dou, ang, "bearing", min_area=40, axis=2,
                    sources=("YZF-J4-ANG", "YZF-PLATE-03-2-4"))
            head_dou[("o", next_index)] = dou

        # Eight-puzuo alone adds the fourth inner chao.  In the canonical
        # Juan 17 topology it bridges from the third inner support to a
        # distinct fourth head; it must not be stacked through the third
        # head at the same X.  TJ Hsieh plate 07-2 deliberately illustrates
        # a reduced inner-six-puzuo / three-miao proposal, so its component
        # profile is comparison evidence, not permission to collapse the
        # primary text's fourth spatial station.
        if n == 8:
            support_index = 3
            head_index = 4 if p.inner_jumps >= 4 else 3
            base = head_base[("i", support_index)] + SMALL_DOU_SEAT
            support = xi[support_index - 1]
            head = xi[head_index - 1]
            # Juan 17 gives the *sloping* outer stock length as 78 fen.
            # Resolve its horizontal projection from the selected ang slope;
            # this gives 75.25 fen at the canonical 3/11 slope and agrees
            # with the -105..-5 gross extent in plate 07-2.
            outer_projection = 78.0 / math.sqrt(1.0 + p.ang_slope ** 2)
            left, right = head - 25.0, head + outer_projection
            center = (left + right) / 2
            head_local = head - center
            right_local = right - center
            first_ang = ang_parts[0]
            first = first_ang.component

            def first_ang_bottom(world_x: float) -> float:
                local_x = world_x - first_ang.transform.offset[0]
                return (first_ang.transform.offset[2]
                        - first.slope * local_x - 7.5)

            inner = B.add(
                create("fourth_inner_huagong", length=right - left,
                       seat_centers=[head_local, right_local],
                       # Like every successive chao, this timber is opened
                       # over the preceding head, then carries the new dou
                       # at its own head.  Cutting at the new head instead
                       # was the exact resting-position collision reported
                       # by the user.
                       notches=[(support - center, "bottom", 20.0, 5.0)],
                       fit_top_controls=[
                           (head_local, first_ang_bottom(head) - base),
                           (right_local, first_ang_bottom(right) - base),
                       ]),
                "huagong_inner_4", (center, 0.0, base),
            )
            fourth_inner = inner
            trans_at[("i", support_index)] = inner
            head_base[("i", 4)] = base + CAI
            dou = B.add(create("jiaohudou"), "jiaohudou_i4",
                        (head, 0.0, head_base[("i", 4)]))
            B.joint(dou, inner, "bearing", min_area=40, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
            head_dou[("i", 4)] = dou

    # Central wall-line 重栱 stack, including both plate-attested anqi.
    central_stack = _gong_stack(
        B, nidao, 0.0, LUDOU_SEAT, "central", "zhutoufang",
        p.fang_length, central=True,
    )
    central_port = B.add(create("qixindou"), "qixindou_central_port",
                         (0.0, 0.0, LUDOU_SEAT + 2 * ZUCAI + CAI), rz=90)
    B.joint(central_port, central_stack["fang"], "bearing", min_area=20, axis=2,
            sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))

    # All nonterminal jump heads receive guazi + mangong stacks.
    stack_by: dict[tuple[str, int], dict] = {}
    lower_gongs: dict[tuple[str, int], PartInstance] = {}
    for side, coords, limit in (("o", xo, p.jumps),
                                ("i", xi, p.inner_jumps)):
        # Only the explicitly unsafe reduced plate variant stacks the fourth
        # chao over the same third station.  The canonical eight-puzuo uses
        # four coordinates and therefore follows the ordinary nonterminal
        # loop with no exceptional duplicate stack.
        reduced_eight = n == 8 and side == "i" and p.inner_jumps == 3
        stack_stop = limit + (1 if reduced_eight else 0)
        for jump in range(1, stack_stop):
            z = head_base[(side, jump)] + SMALL_DOU_SEAT
            gong = B.add(create("guazigong"), f"guazigong_{side}{jump}",
                         (coords[jump - 1], 0.0, z), rz=90)
            _fit_baoer(gong, head_dou[(side, jump)])
            B.joint(gong, head_dou[(side, jump)], "dou-mouth",
                    min_area=30, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
            if (side, jump) in trans_at:
                B.joint(trans_at[(side, jump)], gong, "half-lap",
                        min_area=30, axis=2,
                        sources=("YZF-J4-JOINERY", "YZF-J4-SEQUENCE"))
            lower_gongs[(side, jump)] = gong
            stack_by[(side, jump)] = _gong_stack(
                B, gong, coords[jump - 1], z,
                f"{side}{jump}", "luohanfang", p.fang_length,
                make_fang=not (n == 8 and side == "i" and jump == 3),
            )
            if reduced_eight and jump == 3:
                # Juan 17's fourth inner chao supplies the centre dou at the
                # same tier as the two ordinary end sandou.  Plate 07-2 shows
                # all three mouths carrying the slow gong.  The old topology
                # left this real centre support undeclared, then placed a
                # second terminal stack through both members.
                B.joint(
                    stack_by[(side, jump)]["upper"],
                    head_dou[("i", 4)],
                    "dou-mouth", min_area=20, axis=2,
                    sources=("YZF-J17-INVENTORY", "YZF-PLATE-07-2",
                             "YZF-J4-DOU"),
                )

    if fourth_inner is not None and p.inner_jumps >= 4:
        # Canonical eight-puzuo has a distinct fourth inner station.  The
        # source-derived fourth Huagong passes the earlier i2 qixindou on a
        # matched oblique face (registration only), then provides horizontal
        # beds for the i3 Mangong and the level-backed inner Shuai.  These are
        # named station contracts—not type-pair auto-approval—so an unexpected
        # contact elsewhere remains an audit error.
        prior_qixin = stack_by[("i", 2)]["qixin"]
        prior_mangong = stack_by[("i", 3)]["upper"]
        B.joint(
            prior_qixin, fourth_inner,
            "fourth-chao-qixin-worked-passage", min_area=0.0, axis=None,
            dimension=0, load=False, evidence="plate-derived",
            sources=("YZF-J17-INVENTORY", "YZF-PLATE-07-2",
                     "YZF-J4-DOU"),
            note=("earlier qixindou retains its own Mangong support while its "
                  "finished oblique face registers the passing fourth chao"),
        )
        B.joint(
            prior_mangong, fourth_inner,
            "fourth-chao-mangong-bearing", min_area=40.0, axis=2,
            dimension=2, load=True, evidence="plate-derived",
            sources=("YZF-J17-INVENTORY", "YZF-PLATE-07-2",
                     "YZF-J4-SEQUENCE"),
            note=("third inner Mangong rests on the positive-area level face "
                  "of the distinct fourth inner chao"),
        )

    # Six-puzuo's inventory requires one additional inner terminal guazi;
    # its qixin carries the inner linggong rather than a luohanfang.
    special_inner = None
    if n == 6:
        jump = p.inner_jumps
        z = head_base[("i", jump)] + SMALL_DOU_SEAT
        gong = B.add(create("guazigong"), "guazigong_i_terminal",
                     (xi[-1], 0.0, z), rz=90)
        _fit_baoer(gong, head_dou[("i", jump)])
        B.joint(gong, head_dou[("i", jump)], "dou-mouth",
                min_area=30, axis=2,
                sources=("YZF-J17-INVENTORY", "YZF-PLATE-06-2"))
        special_inner = _gong_stack(
            B, gong, xi[-1], z, "i_terminal", "luohanfang",
            p.fang_length, make_fang=False,
        )

    # Terminal linggongs and their roof/ceiling interfaces.
    terminal: dict[str, dict] = {}
    for side, x, jump in (("o", xo[-1], p.jumps),
                          ("i", xi[-1], p.inner_jumps)):
        if n == 6 and side == "i":
            carrier = special_inner["qixin"]
            z = special_inner["upper_top"] + SMALL_DOU_SEAT
        elif n == 8 and side == "i" and p.inner_jumps == 3:
            # The inner third jump is nonterminal at its lower guazi layer:
            # the unique fourth-inner-chao work continues through a complete
            # guazi/mangong stack.  The inner Linggong is the terminal member
            # above that stack, not a duplicate occupying the guazigong's
            # 75-fen bed.
            inner_stack = stack_by[("i", jump)]
            carrier = inner_stack["qixin"]
            z = inner_stack["upper_top"] + SMALL_DOU_SEAT
        else:
            carrier = head_dou[(side, jump)]
            z = head_base[(side, jump)] + SMALL_DOU_SEAT
        ling = B.add(create("linggong"), f"linggong_{side}",
                     (x, 0.0, z), rz=90)
        _fit_baoer(ling, carrier)
        B.joint(ling, carrier, "dou-mouth", min_area=30, axis=2,
                sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
        if n == 6 and side == "i":
            # The special inner terminal stack is emitted without a fang
            # because its qixin *and both upper sandou* directly receive this
            # linggong.  Declaring only the centre qixin left the two genuine
            # end-mouth surfaces anonymous; the corrected transverse sandou
            # frames exposed that topology omission immediately.
            for dou in special_inner["upper_dous"]:
                B.joint(
                    ling, dou, "dou-mouth", min_area=20, axis=2,
                    evidence="plate-derived",
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY",
                             "YZF-PLATE-06-2"),
                    note=("six-puzuo inner terminal linggong is carried by "
                          "the centre qixin and both end sandou"),
                )
        info = {"ling": ling, "z": z, "dous": []}
        if n != 6:
            for y in (-30.0, 30.0):
                dou = B.add(create("sandou"), f"sandou_{side}_ling_{int(y)}",
                            (x, y, z + CAI))
                B.joint(dou, ling, "bearing", min_area=16, axis=2,
                        sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
                info["dous"].append(dou)
            qixin = B.add(create("qixindou"), f"qixindou_{side}_terminal",
                          (x, 0.0, z + CAI), rz=90)
            B.joint(qixin, ling, "bearing", min_area=12, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
            info["qixin"] = qixin
            tie_z = z + ZUCAI
        else:
            tie_z = z + CAI
        if side == "o":
            tie = B.add(create("timu"), "timu", (x, 0.0, tie_z), rz=90)
        else:
            tie = B.add(create("suantifang", length=p.fang_length),
                        "suantifang", (x, 0.0, tie_z), rz=90)
        if n != 6:
            B.joint(tie, info["qixin"], "dou-mouth", min_area=20, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))
            for dou in info["dous"]:
                B.joint(tie, dou, "dou-mouth", min_area=20, axis=2,
                        sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))
        else:
            B.joint(tie, ling, "bearing", min_area=40, axis=2,
                    sources=("YZF-J4-SEQUENCE", "YZF-PLATE-06-2"))
        info["tie"] = tie
        if side == "o":
            lyf = B.add(create("liaoyanfang", length=p.fang_length),
                        "liaoyanfang", (x, 0.0, tie_z + 12.0), rz=90)
            B.joint(lyf, tie, "bearing", min_area=80, axis=2,
                    sources=("YZF-J5-LIAOYANFANG",))
            info["top_tie"] = lyf
            info["top_z"] = tie_z + 42.0
        else:
            info["top_tie"] = tie
            info["top_z"] = tie_z + CAI
        terminal[side] = info

    # Seven/eight-puzuo add two bay-width hidden qi and two qixin ports.
    if n >= 7:
        for side in ("i", "o"):
            carrier = terminal[side]["top_tie"]
            x = carrier.transform.offset[0]
            base = terminal[side]["top_z"]
            qixin = B.add(create("qixindou"), f"qixindou_{side}_high",
                          (x, 0.0, base), rz=90)
            B.joint(qixin, carrier, "bearing", min_area=20, axis=2,
                    sources=("YZF-J17-INVENTORY", "YZF-J4-DOU"))
            qi = B.add(create("anqi", length=p.fang_length,
                              exposed_length=p.fang_length - 4.0,
                              pin_positions=()),
                       f"anqi_{side}_bay", (x, 0.0, base + SMALL_DOU_SEAT), rz=90)
            B.joint(qi, qixin, "dou-mouth", min_area=20, axis=2,
                    sources=("YZF-J17-INVENTORY",), evidence="prescribed",
                    mouth_width_gap=6.0,
                    note=("the four-fen concealed qi is centred in the "
                          "ten-fen qixin mouth; six fen total side clearance"))

    # Two-ended Shuaitou.  Four-puzuo retains the single inserted-ang stock;
    # the larger sets use the two physical upper/lower pieces prescribed in
    # juan 17.  Their extents and one ang-following face come directly from
    # the matching assembly plates, never from a post-placement collision.
    shuai_parts: list[PartInstance] = []
    if n == 4:
        left, right = xi[-1] - 25.0, xo[-1] + 25.0
        center = (left + right) / 2
        z = terminal["o"]["z"]
        comp = create("shuaitou", length=right - left, center_notch=None,
                      eyes=False, ziyin=True,
                      beak=[(xi[-1] - center, left - center, 6.0, 5.0, 2.0),
                            (xo[-1] - center, right - center, 6.0, 5.0, 2.0)],
                      notches=[
                          (0.0 - center, "bottom", 20.0, 5.0),
                          (xi[-1] - center, "bottom", 20.0, 5.0),
                          (xo[-1] - center, "bottom", 20.0, 5.0),
                      ])
        part = B.add(comp, "shuaitou", (center, 0.0, z))
        for side in ("i", "o"):
            B.joint(part, terminal[side]["ling"], "half-lap",
                    min_area=30, axis=2, sources=("YZF-J4-SHUAITOU",))
        shuai_parts.append(part)
    else:
        ranges = {
            # Juan 17 counts one two-ended stock but explicitly manufactures
            # it as two physical pieces following the inner/outer Ang trends.
            # Plate-normalized rear reaches are therefore upper bounds, never
            # permission for the halves to cross through one another at the
            # wall.  The Ang-profile compiler may end either piece earlier.
            "i": (xi[-1] - 25.0,
                  min(0.0, xi[-1] + _SHUAI_INNER_REACH[n])),
            "o": (max(0.0, xo[-1] - _SHUAI_OUTER_REACH[n]),
                  xo[-1] + 25.0),
        }
        for side in ("i", "o"):
            left, right = ranges[side]
            center = (left + right) / 2
            # The split pieces terminate against their respective linggong;
            # unlike the unsplit four-puzuo stock they do not cross the wall
            # line.  Their one prescribed 华栱-style mouth is therefore at
            # that terminal crossing, not at a fictitious X=0 crossing.
            terminal_x = terminal[side]["ling"].transform.offset[0]
            shuai_notches = [
                (terminal_x - center, "bottom", 20.0, 5.0),
            ]
            fit_bottom_spans = []
            fit_top_spans = []
            if side == "o":
                taper_end = terminal_x + _SHUAI_OUTER_TAPER_END[n]
                floor_at_left = min(
                    ZUCAI,
                    p.ang_slope * max(0.0, taper_end - left),
                )
                fit_bottom_spans.append((
                    left - center, taper_end - center,
                    floor_at_left, 0.0,
                ))
                # Counted crossings visible in the source profiles: a
                # two-fen upper mouth at the previous outer station, and in
                # seven/eight-puzuo a second such mouth one jump further in.
                previous = list(reversed(xo[:-1]))
                for station in previous[:2 if n >= 7 else 1]:
                    if left + 5.0 < station < right - 5.0:
                        shuai_notches.append(
                            (station - center, "top", 10.0, 2.0)
                        )
            else:
                taper_start = terminal_x + _SHUAI_INNER_TAPER_START[n]
                top_at_right = max(
                    0.0,
                    ZUCAI - p.ang_slope * max(0.0, right - taper_start),
                )
                fit_top_spans.append((
                    taper_start - center, right - center,
                    ZUCAI, top_at_right,
                ))
                previous = list(reversed(xi[:-1]))
                for index, station in enumerate(previous[:2]):
                    if left + 5.0 < station < right - 5.0:
                        # The first counted crossing in seven/eight-puzuo is
                        # the deep fourth-chao passage shown in plates 07-1/2;
                        # the next retains the ordinary five-fen mouth.
                        depth = 15.0 if n >= 7 and index == 0 else 5.0
                        shuai_notches.append(
                            (station - center, "bottom", 10.0, depth)
                        )
            head_profile = (
                terminal[side]["ling"].transform.offset[0] - center,
                (left if side == "i" else right) - center,
                6.0, 5.0, 2.0,
            )
            comp = create(
                "shuaitou", length=right - left, center_notch=None,
                eyes=False, ziyin=True, inventory_units=0.5,
                beak=head_profile,
                notches=shuai_notches,
                fit_bottom_spans=fit_bottom_spans,
                fit_top_spans=fit_top_spans,
                source_profile_locked=True,
            )
            part = B.add(comp, f"shuaitou_{side}",
                         (center, 0.0, terminal[side]["z"]))
            B.joint(part, terminal[side]["ling"], "half-lap",
                    min_area=30, axis=2,
                     sources=("YZF-J4-SHUAITOU", "YZF-J17-INVENTORY"))
            if side == "i" and fourth_inner is not None and \
                    p.inner_jumps >= 4:
                B.joint(
                    part, fourth_inner,
                    "inner-shuaitou-fourth-chao-bearing",
                    min_area=40.0, axis=2, dimension=2, load=True,
                    evidence="plate-derived",
                    sources=("YZF-J4-SHUAITOU", "YZF-J17-INVENTORY",
                             "YZF-PLATE-14-1"),
                    note=("level underside of the inner split Shuai bears on "
                          "the fourth inner Huagong before its Ang-following "
                          "upper profile terminates"),
                )
            shuai_parts.append(part)

    # Juan 5 fixes the chenfangtou longitudinally: its front end reaches the
    # outer liaoyanfang and its rear end reaches the ang back.  Juan 17 gives
    # the complete stock length.  Therefore its outer end, not its midpoint,
    # is the stable placement datum.  Centering every stock length at X=0 was
    # a serious topology error for five- through eight-puzuo.
    outer_shuai = shuai_parts[-1]
    cf_base = outer_shuai.transform.offset[2] + ZUCAI
    cf_length = _CHENFANG_LENGTH[n]
    eave_x = terminal["o"]["top_tie"].transform.offset[0]
    cf_center = eave_x - cf_length / 2
    chen = B.add(create("chenfangtou", length=cf_length),
                 "chenfangtou", (cf_center, 0.0, cf_base))
    B.joint(chen, outer_shuai, "bearing", min_area=30, axis=2,
            sources=("YZF-J5-CHENFANGTOU", "YZF-J17-INVENTORY"))

    _compile_orthogonal_timber_fits(B)
    _compile_dou_clearances(B)
    unresolved.extend(_compile_ang_fits(B, ang_parts))
    # Re-solve coincident three-member nodes from the finished ang faces.
    # The first pass establishes ordinary gong/fang mouths; ang fitting may
    # replace one at the same station, after which the surviving timbers need
    # a new seam inside their actual residual overlap.
    _compile_orthogonal_timber_fits(B)
    _compile_dou_clearances(B)
    unresolved.extend(_compile_anqi_crossings(B))
    unresolved.extend(_repair_disconnected_dou_reliefs(B))
    unresolved.extend(_repair_sloped_corridors(B))
    unresolved.extend(_compile_split_shuaitou_nodes(B))

    # 昂栓 are solved against the *finished* ang solids.  Earlier placement
    # used their raw stock bounds; subsequent worked clearances could remove
    # that tail band and leave a declared pin floating beside the first ang.
    # Juan 4 requires the two pins to penetrate all ang backs, while juan 17
    # supplies the exact puzuo-specific stock length.
    if ang_parts:
        from .verify import part_prims
        common_lo = max(part.mesh().bounds()[0][0] for part in ang_parts)
        common_hi = min(part.mesh().bounds()[1][0] for part in ang_parts)
        if common_hi - common_lo < 4.02:
            unresolved.append("finished ang backs have no common 4-fen angshuan band")
        else:
            candidates = [common_lo + 2.01 + i *
                          (common_hi - common_lo - 4.02) / 40.0
                          for i in range(41)]
            # A feasible Ang band is not sufficient: the old "first band"
            # rule placed the pins 0.01 fen from the generated inner-Shuai end,
            # which the exact contact tolerance correctly classified as a
            # spurious full end-face meeting.  Source-locked worked members
            # cannot receive a generic pin channel, so retain a positive
            # manufacturing clearance from them while searching the common
            # Ang back.  Other crossed gongs are opened explicitly below.
            pin_obstacles = [part for part in B.parts
                             if part not in ang_parts]

            def pin_station_clear(pin_x: float, pin_bottom: float,
                                  pin_top: float, gap: float = 0.05) -> bool:
                for obstacle in pin_obstacles:
                    ob = obstacle.mesh().bounds()
                    for side_y in (-4.0, 4.0):
                        lo = (pin_x - 2.0, side_y - 1.0, pin_bottom)
                        hi = (pin_x + 2.0, side_y + 1.0, pin_top)
                        deltas = [min(hi[axis], ob[1][axis]) -
                                  max(lo[axis], ob[0][axis])
                                  for axis in range(3)]
                        if not all(delta >= -gap for delta in deltas):
                            continue
                        positive = all(delta > 1e-7 for delta in deltas)
                        channelable = hasattr(
                            obstacle.component, "vertical_channels",
                        ) and not getattr(
                            obstacle.component, "source_profile_locked", False,
                        )
                        # A genuine penetration is allowed only when the
                        # receiving generator can emit its exact channel.
                        # Face-only/tolerance meetings have no mechanical role
                        # and are rejected by moving to the next common band.
                        if not (positive and channelable):
                            return False
                return True

            pin_choice = None
            for x in candidates:
                bands = [
                    _ang_band(part_prims(part), x - 2.0, x + 2.0)
                    for part in ang_parts
                ]
                if any(band is None for band in bands):
                    continue
                top = max(band[1] for band in bands if band is not None)
                bottom = top - _ANGSHUAN_LENGTH[n]
                if pin_station_clear(x, bottom, top):
                    pin_choice = (x, bands, bottom, top)
                    break
            if pin_choice is None:
                unresolved.append("no solid common ang-back interval accepts both angshuan")
            else:
                pin_x, pin_bands, pin_bottom, pin_top = pin_choice
                for side_y in (-4.0, 4.0):
                    pin = B.add(create("angshuan", length=_ANGSHUAN_LENGTH[n]),
                                f"angshuan_{'left' if side_y < 0 else 'right'}",
                                (pin_x, side_y, pin_bottom), motion_kind="pin-slide")
                    for ang in ang_parts:
                        B.joint(pin, ang, "pin", min_area=8, axis=None,
                                dimension=2, load=False,
                                evidence="plate-derived",
                                sources=("YZF-J4-ANG", "YZF-J17-INVENTORY",
                                         "YZF-PLATE-14-1"))
    unresolved.extend(_compile_pin_channels(B))
    unresolved.extend(_reconcile_finished_nonload_faces(B))
    unresolved.extend(_reconcile_finished_load_mouths(B))
    unresolved.extend(_reconcile_finished_shuaitou_faces(B))
    _reconcile_finished_zero_relations(B)
    _declare_closed_final_contacts(B)
    unresolved.extend(B.plan_paths())
    return BracketSet(
        p.type_name, p, B.parts, B.joints, _inventory(n), unresolved,
        external_interfaces=[
            {"id": "lane_architrave", "part": ludou.instance_id,
             "face": "ludou_bottom", "source_ids": ["YZF-J4-SEQUENCE"]},
            {"id": "roof_eave", "part": terminal["o"]["top_tie"].instance_id,
             "face": "top", "source_ids": ["YZF-J5-LIAOYANFANG"]},
            {"id": "inner_roof", "part": terminal["i"]["top_tie"].instance_id,
             "face": "top", "source_ids": ["YZF-J4-SEQUENCE"]},
        ],
    )


PUZUO_PRESETS: dict[int, PuzuoParams] = {
    n: PuzuoParams(miao=_canonical_pair(n)[0], ang=_canonical_pair(n)[1])
    for n in range(4, 9)
}


def build_preset(puzuo: int, **overrides) -> BracketSet:
    if puzuo not in PUZUO_PRESETS:
        raise ValueError(f"preset must be 4..8, got {puzuo}")
    miao, ang = _canonical_pair(puzuo)
    values = {"miao": miao, "ang": ang, **overrides}
    return build_puzuo(PuzuoParams(**values))
