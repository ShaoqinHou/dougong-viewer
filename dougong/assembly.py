"""Procedural external-eave intermediate Song bracket-set compiler.

The strict presets implement the closed member inventories in *Yingzao
Fashi* juan 17 (lines 149–185), with geometry and interfaces from juan 4
and the identified plates.  Placement is solved from named bearing seats;
no part is positioned from another part's display bounding box.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

from .component import PartInstance
from .components import create
from .contracts import InventoryContract, JointContract, path_points
from .explode import DEFAULT_GAP, placements
from .mesh import Transform, UP, Vec

LUDOU_SEAT = 12.0
SMALL_DOU_SEAT = 6.0
CAI = 15.0
QI = 6.0
ZUCAI = 21.0

_CN_NUM = {4: "四", 5: "五", 6: "六", 7: "七", 8: "八"}
_INNER = {4: 1, 5: 2, 6: 2, 7: 3, 8: 3}
_SLOPE = {4: 3 / 5, 5: 3 / 8, 6: 3 / 8, 7: 3 / 11, 8: 3 / 11}
_OUTER_RUNS = {
    4: [30.0], 5: [30.0, 30.0], 6: [30.0, 30.0, 30.0],
    7: [30.0, 26.0, 26.0, 26.0],
    8: [30.0, 26.0, 26.0, 26.0, 26.0],
}
_INNER_RUNS = {
    4: [30.0], 5: [30.0, 30.0], 6: [30.0, 30.0],
    7: [28.0, 26.0, 26.0], 8: [28.0, 26.0, 26.0],
}
_ANG_LENGTHS = {
    4: [40.0], 5: [120.0], 6: [240.0, 150.0],
    7: [270.0, 170.0], 8: [300.0, 270.0, 170.0],
}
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
        if self.runs is None:
            self.runs = list(_OUTER_RUNS[self.puzuo])
        if self.inner_runs is None:
            self.inner_runs = list(_INNER_RUNS[self.puzuo])
        if len(self.runs) != self.jumps or len(self.inner_runs) != self.inner_jumps:
            raise ValueError("one run is required for every outer/inner jump")
        if any(run <= 0 or run > 30 for run in [*self.runs, *self.inner_runs]):
            raise ValueError("juan 4 limits every jump centre run to at most 30 fen")
        if self.ang_slope is None:
            self.ang_slope = _SLOPE[self.puzuo]
        if not 0.15 <= self.ang_slope <= 0.65:
            raise ValueError("ang_slope is outside the documented/reconstructed range")
        if not 1 <= self.grade <= 8:
            raise ValueError("cai grade must be 1..8")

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
    def __init__(self) -> None:
        self.parts: list[PartInstance] = []
        self.joints: list[JointContract] = []
        self._joint_count = 0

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
              note: str = "") -> None:
        self._joint_count += 1
        self.joints.append(JointContract(
            f"joint{self._joint_count:03d}_{kind}",
            part.instance_id, mate.instance_id, kind, min_area,
            sources or ("YZF-J4-SEQUENCE",), evidence, axis,
            dimension, 0.05, load, note,
        ))

    def _topological_steps(self, extra_edges=()) -> list[str]:
        """Assign installation steps from mechanical dependencies."""

        old = {p.instance_id: p.step for p in self.parts}
        by_id = {p.instance_id: p for p in self.parts}
        outgoing: dict[str, set[str]] = {pid: set() for pid in by_id}
        incoming: dict[str, int] = {pid: 0 for pid in by_id}
        ordered_nonload = {
            "pin", "pin-channel",
        }
        for joint in self.joints:
            if not joint.load_bearing and joint.kind not in ordered_nonload:
                continue
            before, after = joint.mate_id, joint.part_id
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
        ordered_nonload = {"pin", "pin-channel"}
        outgoing: dict[str, set[str]] = {pid: set() for pid in by_id}
        incoming: dict[str, int] = {pid: 0 for pid in by_id}
        for joint in self.joints:
            if not joint.load_bearing and joint.kind not in ordered_nonload:
                continue
            before, after = joint.mate_id, joint.part_id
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
        max_y = max(hi[1] - lo[1] for lo, hi in bounds.values())
        z_lane = max_h + margin
        park_stride = max_y + margin
        remaining = set(by_id)
        removal_order: list[str] = []
        chosen_paths: dict[str, tuple[Vec, ...]] = {}

        def finish_path(part: PartInstance, escape: tuple[Vec, ...], lane: int):
            """Route an already-cleared member to a disjoint parking lane."""

            lo, hi = bounds[part.instance_id]
            lane_bottom = all_hi[2] + margin + (lane + 1) * z_lane
            dz = lane_bottom - lo[2]
            centre_y = (lo[1] + hi[1]) / 2
            park_y = all_hi[1] + margin + (lane + 1) * park_stride
            dy = park_y - centre_y
            points = list(escape)
            ex, ey, _ez = points[-1]
            for point in ((ex, ey, dz), (ex, dy, dz), (0.0, dy, dz)):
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
            spans = getattr(part.component, "fit_bottom_spans", ())
            if ctype in {"shuaitou", "chenfangtou"} and spans:
                gradients = sorted(
                    (z1 - z0) / (x1 - x0)
                    for x0, x1, z0, z1 in spans
                    if x1 > x0 + 1e-9 and abs(z1 - z0) > 1e-6
                )
                if gradients:
                    gradient = gradients[len(gradients) // 2]
                    theta = math.radians(part.transform.rz)
                    ux, uy = math.cos(theta), math.sin(theta)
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
                        result.append(finish_path(part, (origin, guided), lane))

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


def _compile_orthogonal_timber_fits(B: _Builder) -> None:
    """Compile the juan-4 crossing-mouth rule into actual reciprocal cuts.

    This is intentionally a closed grammar: only named gong/fang timbers at
    a 90-degree crossing qualify.  It cannot silently bless arbitrary model
    collisions.  Gong-to-gong crossings retain the prescribed 20×5 bottom
    mouth, 8×10 top mouth and one-fen 子陰; other recorded ``隨所用``
    crossings split their real overlap at a deterministic seam.
    """

    from .verify import _pair_overlap, part_prims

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
            volume, _exact = _pair_overlap(part_prims(a), part_prims(b))
            if volume <= 1e-4:
                continue
            transverse, longitudinal = (
                (a, b) if abs(a.transform.rz % 180.0) < 1e-6 else (b, a)
            )
            tc, lc = transverse.component, longitudinal.component
            hybrid_pair = hasattr(tc, "notch_centers") and hasattr(lc, "notches")
            if (not hasattr(tc, "notches") and not hybrid_pair) or \
                    not hasattr(lc, "notches"):
                continue
            tb, lb = transverse.mesh().bounds(), longitudinal.mesh().bounds()
            zlo, zhi = max(tb[0][2], lb[0][2]), min(tb[1][2], lb[1][2])
            if zhi <= zlo + 1e-6:
                continue

            gong_pair = transverse.component.type_name in _PRESCRIBED_GONG_LAP and \
                longitudinal.component.type_name in _PRESCRIBED_GONG_LAP
            preferred = transverse.transform.offset[2] + 5.0
            seam = preferred if zlo + 1e-6 < preferred < zhi - 1e-6 \
                else (zlo + zhi) / 2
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
                if (tbase + ttop) <= (lbase + ltop):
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


def _compile_ang_fits(B: _Builder, ang_parts: list[PartInstance]) -> None:
    """Cut continuous, explicit passages wherever a documented ang crosses.

    Longitudinal gongs/fangs receive a through passage driven by the real
    sloping envelope.  Dous, which cannot be severed into two anonymous
    solids, instead receive a flat bearing by cutting the adjacent top or
    bottom face of the ang.  Parallel shuaitou/chenfang timbers are handled
    by the documented 放过昂身 sloping underside profile.
    """

    from .verify import _pair_overlap, part_prims

    if not ang_parts:
        return
    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    deferred: dict[str, list[PartInstance]] = defaultdict(list)
    for ang in ang_parts:
        aprims = part_prims(ang)
        abounds = ang.mesh().bounds()
        for other in B.parts:
            if other is ang or other in ang_parts:
                continue
            volume, _exact = _pair_overlap(aprims, part_prims(other))
            if volume <= 1e-4:
                continue
            obounds = other.mesh().bounds()
            same_axis = abs((other.transform.rz - ang.transform.rz) % 180.0) < 1e-6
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
            if hasattr(oc, "slots") and abs(other.transform.rz % 180.0 - 90.0) < 1e-6:
                local_x = _local_length_coordinate(
                    other, (ang.transform.offset[0], ang.transform.offset[1], 0.0)
                )
                z0 = max(0.0, az0 - other.transform.offset[2])
                z1 = min(float(getattr(oc, "height", obounds[1][2] - obounds[0][2])),
                         az1 - other.transform.offset[2])
                if z1 > z0 + 1e-6:
                    row = (local_x, float(ang.component.width), z0, z1)
                    if row not in oc.slots:
                        oc.slots.append(row)
                        oc.__post_init__()
                    if pair not in existing:
                        receiver_height = float(getattr(
                            oc, "height", obounds[1][2] - obounds[0][2],
                        ))
                        # An open-top mouth permits the ang to be lowered
                        # after the receiver and hoisted out first.  An
                        # open-bottom mouth instead belongs to a later upper
                        # member, which must be removed before the ang.  This
                        # face-derived order avoids treating a fitted notch as
                        # a fictitious through-tunnel.
                        if z1 >= receiver_height - 1e-6:
                            carried, mate = ang, other
                            sequence = "open-top receiver; ang lowered/hoisted"
                        else:
                            carried, mate = other, ang
                            sequence = "open-bottom receiver; upper member removed first"
                        B.joint(
                            carried, mate, "ang-passage", min_area=0.0,
                            axis=None, dimension=0, load=False,
                            evidence="prescribed",
                            sources=("YZF-J4-ANG", "YZF-J4-JOINERY"),
                            note=("face-bounded ang mouth compiled from the placed "
                                  f"envelope; {sequence}"),
                        )
                        existing.add(pair)
                continue

            # A dou is retained whole; make a level receiving face on the
            # ang at the nearer side of the dou envelope.
            if hasattr(oc, "face_l"):
                centre = (x0 + x1) / 2 - ang.transform.offset[0]
                run = x1 - x0
                axis_z = ang.transform.offset[2]
                if obounds[0][2] > az0 + 1e-6:
                    row = (centre, run, obounds[0][2] - axis_z)
                    if row not in ang.component.top_clearances:
                        ang.component.top_clearances.append(row)
                elif obounds[1][2] < az1 - 1e-6:
                    row = (centre, run, obounds[1][2] - axis_z)
                    if row not in ang.component.bottom_clearances:
                        ang.component.bottom_clearances.append(row)
                else:
                    continue
                ang.component.__post_init__()
                aprims = part_prims(ang)
                abounds = ang.mesh().bounds()
                if pair not in existing:
                    # This is a fitted passage for a crossing member.  The
                    # named head-dou contracts carry the actual vertical
                    # load; treating every incidental ang crossing as a
                    # second bearing produced false support claims.
                    B.joint(
                        other, ang, "ang-passage", min_area=0.0,
                        axis=None, dimension=0, load=False,
                        evidence="prescribed", sources=("YZF-J4-ANG",),
                    )
                    existing.add(pair)

    # Sloping worked faces for 耍头/衬方头.  The two halves of the two-ended
    # shuaitou occupy opposite sides of the ang: the inner half is cut down
    # *under* the rising ang tail, while the outer half is cut up *over* the
    # descending ang body.  Treating both as an underside cut erased most of
    # the inner member in seven/eight-puzuo.  The four-puzuo unsplit stock
    # switches faces at the wall line.  Chenfangtou remains an underside fit.
    by_id = {p.instance_id: p for p in B.parts}
    for pid, obstacles in deferred.items():
        receiver = by_id[pid]
        rb = receiver.mesh().bounds()
        cuts = {rb[0][0], rb[1][0]}
        if rb[0][0] < 0.0 < rb[1][0]:
            cuts.add(0.0)
        obstacle_prims = []
        for obstacle in obstacles:
            prims = part_prims(obstacle)
            obstacle_prims.extend(prims)
            for kind, prim in prims:
                if kind == "box":
                    cuts |= {max(rb[0][0], prim[0][0]), min(rb[1][0], prim[1][0])}
                elif kind == "xtrap":
                    cuts |= {max(rb[0][0], prim[0]), min(rb[1][0], prim[1])}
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
            preserve_below = (
                receiver.component.type_name == "shuaitou" and mid < 0.0
            )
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

    from .verify import _pair_overlap, part_prims

    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    changed_any = False
    dous = [p for p in B.parts if hasattr(p.component, "face_l")]
    for dou in dous:
        db = dou.mesh().bounds()
        for member in B.parts:
            if member is dou:
                continue
            mc = member.component
            if not (hasattr(mc, "notches") or hasattr(mc, "top_notches")):
                continue
            dprims, mprims = part_prims(dou), part_prims(member)
            volume, _exact = _pair_overlap(dprims, mprims)
            if volume <= 1e-4:
                continue
            mb = member.mesh().bounds()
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
            row = None
            if hasattr(mc, "notches"):
                local_dou_bottom = db[0][2] - member.transform.offset[2]
                if 0 < local_dou_bottom < mc.height:
                    depth = mc.height - local_dou_bottom
                    if 0 < depth < mc.height:
                        row = (centre, "top", width, depth)
                elif db[0][2] <= member.transform.offset[2] < db[1][2]:
                    depth = db[1][2] - member.transform.offset[2]
                    if 0 < depth < mc.height:
                        row = (centre, "bottom", width, depth)
                if row is not None and row not in mc.notches:
                    mc.notches.append(row)
                    mc.__post_init__()
                    changed_any = True
            elif hasattr(mc, "top_notches") and \
                    member.transform.offset[2] < db[0][2] < mb[1][2] + 1e-6:
                ceiling = db[0][2] - member.transform.offset[2]
                row = (centre, width, ceiling)
                if row not in mc.top_notches:
                    mc.top_notches.append(row)
                    mc.__post_init__()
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


def _compile_anqi_crossings(B: _Builder) -> None:
    """Keep the six-fen anqi band while removing only the crossing qi."""

    from .verify import _pair_overlap, part_prims

    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    anqis = [p for p in B.parts if p.component.type_name == "anqi"]
    for qi in anqis:
        qb = qi.mesh().bounds()
        for member in B.parts:
            if member is qi or member.component.type_name in {
                    "anqi", "anqi_pin", "angshuan", "xiaang", "charu_ang"}:
                continue
            mc = member.component
            if not (hasattr(mc, "notches") or hasattr(mc, "top_notches")):
                continue
            volume, _exact = _pair_overlap(part_prims(qi), part_prims(member))
            if volume <= 1e-4:
                continue
            mb = member.mesh().bounds()
            lo, hi = _member_span_for_bounds(member, qb)
            centre, width = (lo + hi) / 2, hi - lo
            changed = False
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
            pair = frozenset((qi.instance_id, member.instance_id))
            if pair not in existing:
                B.joint(
                    qi, member, "anqi-crossing", min_area=0.0, axis=None,
                    dimension=0, load=False, evidence="plate-derived",
                    sources=("YZF-PLATE-14-2", "YZF-J4-CAI"),
                )
                existing.add(pair)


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

    from .verify import contact_pairs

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
        frozenset(("huatouzi_huagong", "shuaitou")): ("stack", ("YZF-J4-SHUAITOU",)),
        frozenset(("huagong", "huatouzi_huagong")): ("stack", ("YZF-J4-SEQUENCE",)),
        frozenset(("huagong", "mangong")): ("stack", ("YZF-J4-SEQUENCE",)),
        frozenset(("huatouzi_huagong", "qixindou")): ("stack", ("YZF-J4-DOU",)),
        frozenset(("fourth_inner_huagong", "huatouzi_huagong")): ("stack", ("YZF-J17-INVENTORY", "YZF-PLATE-07-2")),
        frozenset(("fourth_inner_huagong", "xiaang")): ("slope", ("YZF-J17-INVENTORY", "YZF-PLATE-07-2")),
        frozenset(("jiaohudou", "xiaang")): ("registration", ("YZF-J4-ANG", "YZF-PLATE-07-2")),
        frozenset(("guazigong", "jiaohudou")): ("stack", ("YZF-J4-DOU", "YZF-PLATE-07-2")),
        frozenset(("luohanfang", "xiaang")): ("registration", ("YZF-J4-ANG",)),
        frozenset(("mangong", "xiaang")): ("registration", ("YZF-J4-ANG",)),
        frozenset(("mangong", "shuaitou")): ("registration", ("YZF-J4-SHUAITOU",)),
        frozenset(("chenfangtou", "mangong")): ("registration", ("YZF-J5-CHENFANGTOU",)),
    }
    by_id = {p.instance_id: p for p in B.parts}
    existing = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    for row in contact_pairs(type("_Parts", (), {"parts": B.parts})()):
        pair = frozenset((row["a"], row["b"]))
        if pair in existing:
            continue
        a, b = by_id[row["a"]], by_id[row["b"]]
        rule = rules.get(frozenset((a.component.type_name,
                                    b.component.type_name)))
        if rule is None:
            continue
        mode, sources = rule
        axes = {int(k): float(v) for k, v in row["axes"].items()}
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

        # For gravity contacts, the higher stock is the installed/carried
        # member.  Registrations keep deterministic creation order.
        type_pair = frozenset((a.component.type_name, b.component.type_name))
        if mode == "slope" and type_pair == frozenset((
                "fourth_inner_huagong", "xiaang")):
            # 八铺作第四抄内华栱 is the unique rule whose worked *upper*
            # outer face follows the first ang.  Therefore the ang is the
            # carried member even though the long ang's bounding box begins
            # lower at its exterior tip; bounding-box bottoms cannot express
            # support direction on an inclined interface.
            carried = a if a.component.type_name == "xiaang" else b
            mate = b if carried is a else a
        elif load:
            ab, bb = a.mesh().bounds(), b.mesh().bounds()
            carried, mate = (a, b) if ab[0][2] >= bb[0][2] else (b, a)
        else:
            carried, mate = (a, b) if a.step >= b.step else (b, a)
        B.joint(
            carried, mate, kind, min_area=minimum, axis=axis,
            dimension=2, load=load, evidence="mechanical", sources=sources,
            note="closed final-contact grammar; unknown type pairs remain errors",
        )
        existing.add(pair)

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
    B = _Builder()
    xo = _cumsum(p.runs)
    xi = _cumsum(p.inner_runs, -1.0)
    head_base: dict[tuple[str, int], float] = {}
    head_dou: dict[tuple[str, int], PartInstance] = {}
    trans_at: dict[tuple[str, int], PartInstance] = {}
    unresolved: list[str] = []
    if p.unsafe:
        if (p.miao, p.ang) != _canonical_pair(n):
            unresolved.append("non-canonical miao/ang proposal has no closed juan 17 inventory")
        if not p.jixin:
            unresolved.append("偷心 variant is outside the strict external-eave inventory")

    ludou = B.add(create("ludou"), "ludou", (0.0, 0.0, 0.0), note="普拍方/柱 port")
    nidao = B.add(create("nidaogong"), "nidaogong",
                  (0.0, 0.0, LUDOU_SEAT), rz=90)
    _fit_baoer(nidao, ludou)
    B.joint(nidao, ludou, "dou-mouth", min_area=60, axis=2,
            sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))

    ang_parts: list[PartInstance] = []
    if n == 4:
        target = LUDOU_SEAT + CAI
        slope, run = p.ang_slope, p.runs[0]
        axis_z = target + slope * (run + 9.0) - 7.5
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
                        (x, 0.0, head_base[(side, 1)]))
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
        first_drop = 2.0 if n >= 7 else 0.0
        target = base + CAI - first_drop
        axis_z = target + p.ang_slope * (run + 9.0) - 7.5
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
                     (xo[outer_index - 1], 0.0, target))
        B.joint(odou, ang, "bearing", min_area=40, axis=2,
                sources=("YZF-J4-ANG", "YZF-PLATE-03-2-4"))
        head_dou[("o", outer_index)] = odou

        # Each further ang bears on the solved 骑昂 pad of the previous dou.
        for ang_index in range(1, p.ang):
            current = p.miao + ang_index
            next_index = current + 1
            run = p.runs[next_index - 1]
            # The next ang head rises by one foot-cai less the actual slope
            # rise over that jump.  A fixed ``-2`` accumulated nine fen of
            # vertical error by the fifth jump of eight-puzuo; plate 07-2
            # independently records the resulting 67/82/96-fen dou bases.
            target = head_base[("o", current)] + ZUCAI - p.ang_slope * run
            axis_z = target + p.ang_slope * (run + 9.0) - 7.5
            bearing_bottom = axis_z - 7.5
            carrier = head_dou[("o", current)]
            riding_height = bearing_bottom - carrier.transform.offset[2]
            carrier.component.riding_pad_top = riding_height
            carrier.component.riding_bed = (p.ang_slope, riding_height)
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
                        (xo[next_index - 1], 0.0, target))
            B.joint(dou, ang, "bearing", min_area=40, axis=2,
                    sources=("YZF-J4-ANG", "YZF-PLATE-03-2-4"))
            head_dou[("o", next_index)] = dou

        # Eight-puzuo alone adds a fourth inner *chao* at the third inner
        # jump, not a fictitious fourth spatial jump.  Plate 07-2 shows its
        # 100-fen stock from the 25-fen inner extension to the central
        # five-fen mouth shoulder; it raises the terminal head one layer at
        # the same X=-80 centre.
        if n == 8:
            current = 3
            base = head_base[("i", current)] + SMALL_DOU_SEAT
            head = xi[current - 1]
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
                       notches=[(head_local, "bottom", 20.0, 5.0)],
                       fit_top_controls=[
                           (head_local, first_ang_bottom(head) - base),
                           (right_local, first_ang_bottom(right) - base),
                       ]),
                "huagong_inner_4", (center, 0.0, base),
            )
            trans_at[("i", current)] = inner
            head_base[("i", 4)] = base + CAI
            dou = B.add(create("jiaohudou"), "jiaohudou_i4",
                        (xi[current - 1], 0.0, head_base[("i", 4)]))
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
        # The eight-puzuo inner third jump carries a normal counted stack
        # below the extra fourth-chao timber at the same horizontal centre.
        stack_stop = limit + (1 if n == 8 and side == "i" else 0)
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
            # The coincident fourth-chao 交互枓 is a separate head bearing;
            # it does not touch this third-jump 慢栱.  The latter remains on
            # its two documented 散枓, so no synthetic third support is added.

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
        if n == 8 and side == "i":
            jump = 4
        if n == 6 and side == "i":
            carrier = special_inner["qixin"]
            z = special_inner["upper_top"] + SMALL_DOU_SEAT
        elif n == 8 and side == "i":
            carrier = stack_by[("i", 3)]["qixin"]
            z = stack_by[("i", 3)]["upper_top"] + SMALL_DOU_SEAT
        else:
            carrier = head_dou[(side, jump)]
            z = head_base[(side, jump)] + SMALL_DOU_SEAT
        ling = B.add(create("linggong"), f"linggong_{side}",
                     (x, 0.0, z), rz=90)
        _fit_baoer(ling, carrier)
        B.joint(ling, carrier, "dou-mouth", min_area=30, axis=2,
                sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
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
                    sources=("YZF-J17-INVENTORY",), evidence="prescribed")

    # Two-ended shuaitou: one physical piece only in four-puzuo; otherwise
    # juan 17 explicitly orders it split along the ang slopes.
    shuai_parts: list[PartInstance] = []
    if n == 4:
        left, right = xi[-1] - 14.0, xo[-1] + 25.0
        center = (left + right) / 2
        z = terminal["o"]["z"]
        comp = create("shuaitou", length=right - left, center_notch=None,
                      eyes=False, ziyin=True, notches=[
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
            "i": (xi[-1] - 14.0, 0.0),
            "o": (0.0, xo[-1] + 25.0),
        }
        for side in ("i", "o"):
            left, right = ranges[side]
            center = (left + right) / 2
            comp = create(
                "shuaitou", length=right - left, center_notch=None,
                eyes=False, ziyin=True, inventory_units=0.5,
                notches=[
                    (0.0 - center, "bottom", 20.0, 5.0),
                    (terminal[side]["ling"].transform.offset[0] - center,
                     "bottom", 20.0, 5.0),
                ],
            )
            part = B.add(comp, f"shuaitou_{side}",
                         (center, 0.0, terminal[side]["z"]))
            if n == 8 and side == "i":
                # The third ang rises through this crossing; the split
                # shuaitou is carried by its fitted sloping face below.  The
                # linggong crossing is registered but is not a horizontal
                # bearing in this highest canonical stack.
                B.joint(part, terminal[side]["ling"], "crossing-registration",
                        min_area=0.0, axis=None, dimension=0, load=False,
                        sources=("YZF-J4-SHUAITOU", "YZF-J17-INVENTORY"))
            else:
                B.joint(part, terminal[side]["ling"], "half-lap",
                        min_area=30, axis=2,
                        sources=("YZF-J4-SHUAITOU", "YZF-J17-INVENTORY"))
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
    _compile_ang_fits(B, ang_parts)
    _compile_dou_clearances(B)
    _compile_anqi_crossings(B)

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
            pin_x = next((x for x in candidates if all(
                _ang_band(part_prims(part), x - 2.0, x + 2.0) is not None
                for part in ang_parts
            )), None)
            if pin_x is None:
                unresolved.append("no solid common ang-back interval accepts both angshuan")
            else:
                pin_bands = [
                    _ang_band(part_prims(part), pin_x - 2.0, pin_x + 2.0)
                    for part in ang_parts
                ]
                pin_top = max(band[1] for band in pin_bands if band is not None)
                pin_bottom = pin_top - _ANGSHUAN_LENGTH[n]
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
    _declare_closed_final_contacts(B)
    unresolved.extend(B.plan_paths())
    return BracketSet(
        p.type_name, p, B.parts, B.joints, _inventory(n), unresolved,
        external_interfaces=[
            {"id": "column_or_pupaifang", "part": ludou.instance_id,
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
