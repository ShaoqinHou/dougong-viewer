"""Procedural external-eave intermediate Song bracket-set compiler.

The presets implement the closed member inventories in *Yingzao Fashi*
juan 17 (lines 149–185), with geometry and interfaces from juan 4 and the
identified plates.  Placement is solved from the documented stacking
arithmetic (REFERENCES.md §5–§7): dou seat +6 (欹+平), half-laps 深5/深10,
jump runs 30 (26/28 for the upper 七/八铺作 jumps), 铺作数 = 出跳数 + 3.
绞口/骑槽 notches are COMPUTED from the placed members, never hand-authored.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .component import PartInstance
from .components import create
from .contracts import InventoryContract, JointContract
from .explode import DEFAULT_GAP, placements
from .mesh import Transform, UP, Vec

LUDOU_SEAT = 12.0       # 栌斗 欹8 + 平4
SMALL_DOU_SEAT = 6.0    # small dou 欹4 + 平2
CAI = 15.0
QI = 6.0
ZUCAI = 21.0

_CN_NUM = {4: "四", 5: "五", 6: "六", 7: "七", 8: "八"}
_INNER = {4: 1, 5: 2, 6: 2, 7: 3, 8: 3}
_IDEAL_SLOPE = 3.0 / 11.0
_SLOPE = {n: _IDEAL_SLOPE for n in range(4, 9)}
_OUTER_RUNS = {
    4: [30.0], 5: [30.0, 30.0], 6: [30.0, 30.0, 30.0],
    7: [30.0, 26.0, 26.0, 26.0],
    8: [30.0, 26.0, 26.0, 26.0, 26.0],
}
_INNER_RUNS = {
    4: [30.0], 5: [30.0, 30.0], 6: [30.0, 30.0],
    7: [28.0, 26.0, 26.0], 8: [28.0, 26.0, 26.0],
}


def _canonical_pair(puzuo: int) -> tuple[int, int]:
    return {4: (1, 0), 5: (1, 1), 6: (1, 2),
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
        if self.miao < 1:
            raise ValueError("the external intermediate grammar needs at least one 杪")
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
        jumps = {1: "单杪", 2: "双杪"}[self.miao]
        if self.ang:
            jumps += {1: "单下昂", 2: "双下昂", 3: "三下昂"}[self.ang]
        jx = "计心" if self.jixin else "偷心"
        return f"{_CN_NUM[self.puzuo]}铺作重栱出{jumps}，里转{self.inner_jumps}抄，{jx}造"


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
            explode_dir: Vec = UP, clearance: float = 0.0, note: str = "",
            motion_kind: str = "lift") -> PartInstance:
        step = len(self.parts)
        part = PartInstance(
            component, f"step{step:02d}_{suffix}", step,
            Transform(offset, rz), explode_dir, note, clearance, motion_kind,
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


def _dou(name: str, **overrides):
    """A dou with the documented clear mouth and straight single 欹
    (REFERENCES §2: 隔口包耳 tabs and 欹𥘅 concavity documented but not
    modeled — the params are zeroed here, not in the registry)."""

    defaults = {"baoer_h": 0.0, "baoer_t": 0.0,
                "qi_concavity": 0.0, "qi_segments": 1}
    return create(name, **{**defaults, **overrides})


def _gong(name: str, **overrides):
    """A plain-section gong/timber: 单材/足材 box plus computed notches.
    栱眼/卷杀/子陰 refinements stay available in the registry but are not
    modeled in the presets (REFERENCES §3 + modeling decision 10)."""

    defaults = {"eyes": False, "petals": 0, "seats": False, "ziyin": False}
    return create(name, **{**defaults, **overrides})


def _ang(name: str, **overrides):
    """A 下昂 with the documented seats: flat bearing [0, 9] under the dou
    mouth zone and the 归平 level pad under the head dou's whole base."""

    defaults = {"support_back": 0.0, "support_front": 9.0, "seat_half": 9.0}
    return create(name, **{**defaults, **overrides})


def _sufang(hanzi: str, role: str, length: float, notches: list | None = None):
    """One positional 素方 member (柱头方/罗汉方/算桯方 share the section)."""

    return create("sufang", hanzi=hanzi, role=role, length=length,
                  notches=list(notches or []))


def _fit_undersides(members: list[PartInstance], obstacles: list[PartInstance]) -> None:
    """放过昂身: cut each member's underside to the obstacles' computed top
    envelope (REFERENCES.md decision 3/4 — the 骑槽 undersides ride over the
    昂 tails).  Where the envelope rises above the member's own top the
    segment vanishes — the real 相绞 outcome."""

    from .verify import part_prims

    if not obstacles:
        return
    prims = [prim for obstacle in obstacles for prim in part_prims(obstacle)]
    for member in members:
        comp = member.component
        if not hasattr(comp, "fit_bottom_controls"):
            continue
        mx, mz = member.transform.offset[0], member.transform.offset[2]
        half = comp.length / 2
        x0, x1 = mx - half, mx + half
        breaks = {x0, x1}
        for kind, prim in prims:
            if kind == "xtrap":
                breaks |= {max(x0, prim[0]), min(x1, prim[1])}
            elif kind == "box":
                breaks |= {max(x0, prim[0][0]), min(x1, prim[1][0])}
        controls: list[tuple[float, float]] = []
        for x in sorted(b for b in breaks if x0 <= b <= x1):
            top: float | None = None
            for kind, prim in prims:
                if kind == "xtrap":
                    px0, px1, _y0, _y1, _b0, _b1, t0, t1 = prim
                    if px0 - 1e-9 <= x <= px1 + 1e-9:
                        zt = t0 if abs(px1 - px0) < 1e-12 else \
                            t0 + (t1 - t0) * (x - px0) / (px1 - px0)
                        top = zt if top is None else max(top, zt)
                elif kind == "box":
                    lo, hi = prim
                    if lo[0] - 1e-9 <= x <= hi[0] + 1e-9:
                        top = hi[2] if top is None else max(top, hi[2])
            if top is not None:
                controls.append((x - mx, max(0.0, top - mz)))
        if controls:
            comp.fit_bottom_controls = controls
            comp.__post_init__()


def _compile_crossing_slots(B: _Builder) -> None:
    """绞口 (decision 3): wherever a transverse member's seated body passes
    through a longitudinal member above the dou mouths, cut the longitudinal
    member a bottom slot at the crossing corridor.  Hoisting members (昂,
    华头子, 耍头, 衬方头) travel the member's full height during removal →
    through-slot; sliding members (杪) get only their path band (seated band
    + 5分 lap clearance).  Slots are computed from the real remaining
    overlap, so designed half-laps never trigger a spurious cut; every
    corridor crossing is named whether or not it needs a cut."""

    from .verify import _pair_overlap, part_prims

    longitudinal = {"nidaogong", "guazigong", "linggong", "mangong",
                    "sufang", "timu", "liaoyanfang"}
    transverse = {"huagong", "xiaang", "huatouzi", "shuaitou", "chenfangtou"}
    sliders = {"huagong"}
    longs = [p for p in B.parts
             if p.component.type_name in longitudinal
             and abs(p.transform.rz % 180.0 - 90.0) < 1e-6]
    trans = [p for p in B.parts
             if p.component.type_name in transverse
             and abs(p.transform.rz % 180.0) < 1e-6]
    prims: dict[str, list] = {}

    def cached(part: PartInstance) -> list:
        if part.instance_id not in prims:
            prims[part.instance_id] = part_prims(part)
        return prims[part.instance_id]

    for fang in longs:
        fc = fang.component
        if not hasattr(fc, "notches"):
            continue
        fx, fz = fang.transform.offset[0], fang.transform.offset[2]
        fz1 = fz + float(fc.height)
        fprims = cached(fang)
        for member in trans:
            mb = member.mesh().bounds()
            if mb[1][0] < fx - 5.0 + 1e-9 or mb[0][0] > fx + 5.0 - 1e-9:
                continue
            if mb[0][2] >= fz1 - 1e-9 or mb[1][2] <= fz + 1e-9:
                continue
            B.joint(
                member, fang, "computed-passage", min_area=0.0,
                dimension=1, load=False, evidence="prescribed",
                sources=("YZF-J4-JOINERY",),
                note="绞口 slot compiled from the seated crossing",
            )
            volume, _exact = _pair_overlap(fprims, cached(member))
            if volume > 0.01:
                if member.component.type_name in sliders:
                    depth = min(float(fc.height), mb[1][2] + 5.0 - fz)
                else:
                    depth = float(fc.height)
                row = (0.0, "bottom", 10.0, depth)
                if row not in fc.notches:
                    fc.notches.append(row)
                    fc.__post_init__()
                    fprims = part_prims(fang)
                    prims[fang.instance_id] = fprims


def _declare_flush_butts(B: _Builder) -> None:
    """Name the incidental flush meetings of the stacking arithmetic: a
    transverse member's top/bottom face coplanar with a longitudinal
    member's bottom/top at a crossing.  These are not load paths, but the
    audit grammar requires every geometric meeting to be declared."""

    longitudinal = {"nidaogong", "guazigong", "linggong", "mangong",
                    "sufang", "timu", "liaoyanfang"}
    transverse = {"huagong", "xiaang", "huatouzi", "shuaitou", "chenfangtou"}
    longs = [p for p in B.parts
             if p.component.type_name in longitudinal
             and abs(p.transform.rz % 180.0 - 90.0) < 1e-6]
    trans = [p for p in B.parts
             if p.component.type_name in transverse
             and abs(p.transform.rz % 180.0) < 1e-6]
    declared = {frozenset((j.part_id, j.mate_id)) for j in B.joints}
    for fang in longs:
        fx, fz = fang.transform.offset[0], fang.transform.offset[2]
        fz1 = fz + float(fang.component.height)
        for member in trans:
            mb = member.mesh().bounds()
            if mb[1][0] < fx - 5.0 + 1e-9 or mb[0][0] > fx + 5.0 - 1e-9:
                continue
            flush = abs(mb[1][2] - fz) <= 0.05 or abs(mb[0][2] - fz1) <= 0.05
            pair = frozenset((member.instance_id, fang.instance_id))
            if not flush or pair in declared:
                continue
            B.joint(
                member, fang, "butt", min_area=0.0, dimension=2,
                load=False, evidence="mechanical",
                note="incidental flush meeting of the stacking arithmetic",
            )
            declared.add(pair)


def _inventory(p: PuzuoParams) -> InventoryContract:
    jumps, ij = p.jumps, p.inner_jumps
    cross_jumps = (jumps - 1) + (ij - 1) if p.jixin else 0
    counts = {
        "ludou": 1,
        "nidaogong": 1,
        "huagong": 1 + max(p.miao - 1, 0) + max(ij - p.miao, 0),
        "guazigong": cross_jumps,
        "mangong": 1 + cross_jumps,
        "xiaang": p.ang,
        "huatouzi": 1 if (p.ang >= 1 and p.jixin) else 0,
        "linggong": 2,
        "jiaohudou": jumps + ij,
        "shuaitou": 1,
        "chenfangtou": 1,
        "timu": 1,
        "liaoyanfang": 1,
        "sufang": 2 + cross_jumps,
        "sandou": 4 + 4 * cross_jumps + 2,
    }
    return InventoryContract(
        counts, ("YZF-J17-INVENTORY",),
        "殿阁外檐补间铺作；四至八铺作；外跳下昂，里转卷头",
    )


def build_puzuo(params: PuzuoParams) -> BracketSet:
    p, n = params, params.puzuo
    B = _Builder()
    xo = _cumsum(p.runs)
    xi = _cumsum(p.inner_runs, -1.0)
    J, ij, s = p.jumps, p.inner_jumps, p.ang_slope
    jixin = p.jixin
    unresolved: list[str] = []
    if (p.miao, p.ang) != _canonical_pair(n):
        unresolved.append(
            "non-canonical miao/ang proposal has no closed juan 17 inventory")

    head_base: dict[tuple[str, int], float] = {}
    head_dou: dict[tuple[str, int], PartInstance] = {}
    ang_parts: list[PartInstance] = []
    inner_arms: list[PartInstance] = []   # 里跳抄 backs the 耍头/衬方头 ride over

    # -- 栌斗 → 泥道栱 + 一跳华栱 (十字交入栌斗口) --------------------------
    ludou = B.add(_dou("ludou"), "ludou", (0.0, 0.0, 0.0), note="柱头")
    nidao = B.add(_gong("nidaogong"), "nidaogong", (0.0, 0.0, LUDOU_SEAT),
                  rz=90, explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
    cx1 = (xo[0] + xi[0]) / 2
    huagong_1 = B.add(
        _gong("huagong", length=(xo[0] - cx1 + 6.0) * 2),
        "huagong_1", (cx1, 0.0, LUDOU_SEAT),
        explode_dir=(1.0, 0.0, 0.0), clearance=5.0,
        note="一跳,足材", motion_kind="slide-x",
    )
    B.joint(nidao, ludou, "dou-mouth", min_area=60, axis=2,
            sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))
    B.joint(huagong_1, ludou, "dou-mouth", min_area=40, axis=2,
            sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))
    B.joint(huagong_1, nidao, "half-lap", min_area=30, axis=2,
            sources=("YZF-J4-JOINERY",))

    # -- 壁内重栱: 泥道栱上散斗+慢栱+柱头方 ---------------------------------
    zx_dous = []
    for index, yy in enumerate((-26.0, 26.0)):
        dou = B.add(_dou("sandou"), f"sandou_zx{index}",
                    (0.0, yy, LUDOU_SEAT + CAI), rz=90)
        B.joint(dou, nidao, "bearing", min_area=20, axis=2,
                sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
        zx_dous.append(dou)
    man_zx = B.add(_gong("mangong"), "mangong_zx",
                   (0.0, 0.0, LUDOU_SEAT + ZUCAI), rz=90,
                   explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
    for dou in zx_dous:
        B.joint(man_zx, dou, "dou-mouth", min_area=30, axis=2,
                sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
    B.joint(man_zx, huagong_1, "bearing", min_area=30, axis=2,
            sources=("YZF-J4-JOINERY",))
    zx_man_dous = []
    for index, yy in enumerate((-41.0, 41.0)):
        dou = B.add(_dou("sandou"), f"sandou_zx_man{index}",
                    (0.0, yy, LUDOU_SEAT + ZUCAI + CAI), rz=90)
        B.joint(dou, man_zx, "bearing", min_area=20, axis=2,
                sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
        zx_man_dous.append(dou)
    zhutou = B.add(
        _sufang("柱头方", "柱头方 — 泥道栱/慢栱上的壁内 longitudinal tie, "
                "一材 15×10. [ref §5]", p.fang_length),
        "zhutoufang", (0.0, 0.0, LUDOU_SEAT + 2 * ZUCAI), rz=90,
        explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y",
    )
    for dou in zx_man_dous:
        B.joint(zhutou, dou, "dou-mouth", min_area=30, axis=2,
                sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))

    # -- 一跳头交互斗 ---------------------------------------------------------
    head_base[("o", 1)] = LUDOU_SEAT + ZUCAI
    head_base[("i", 1)] = LUDOU_SEAT + ZUCAI
    for side, x in (("o", xo[0]), ("i", xi[0])):
        dou = B.add(_dou("jiaohudou"), f"jiaohudou_{side}1",
                    (x, 0.0, head_base[(side, 1)]))
        B.joint(dou, huagong_1, "bearing", min_area=40, axis=2,
                sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))
        head_dou[(side, 1)] = dou

    def gong_stack(tag: str, x: float, gz: float,
                   lower_gong: PartInstance) -> None:
        """重栱计心 stack above one jump-head 瓜子栱."""
        g_dous = []
        for index, yy in enumerate((-26.0, 26.0)):
            dou = B.add(_dou("sandou"), f"sandou_{tag}g{index}",
                        (x, yy, gz + CAI), rz=90)
            g_dous.append(dou)
        man = B.add(_gong("mangong"), f"mangong_{tag}",
                    (x, 0.0, gz + ZUCAI), rz=90,
                    explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
        for dou in g_dous:
            B.joint(dou, lower_gong, "bearing", min_area=20, axis=2,
                    sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
            B.joint(man, dou, "dou-mouth", min_area=30, axis=2,
                    sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
        m_dous = []
        for index, yy in enumerate((-41.0, 41.0)):
            dou = B.add(_dou("sandou"), f"sandou_{tag}m{index}",
                        (x, yy, gz + ZUCAI + CAI), rz=90)
            B.joint(dou, man, "bearing", min_area=20, axis=2,
                    sources=("YZF-J4-DOU", "YZF-PLATE-05-07"))
            m_dous.append(dou)
        fang = B.add(
            _sufang("罗汉方", "罗汉方 — 跳头慢栱上的 longitudinal tie, 一材 "
                    "15×10. [ref §5]", p.fang_length),
            f"luohanfang_{tag}", (x, 0.0, gz + 2 * ZUCAI), rz=90,
            explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y",
        )
        for dou in m_dous:
            B.joint(fang, dou, "dou-mouth", min_area=30, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))

    def inner_terminal() -> None:
        """最上里跳交互斗 → 令栱 → 散斗 → 算桯方."""
        lz = head_base[("i", ij)] + SMALL_DOU_SEAT
        ling = B.add(_gong("linggong"), f"linggong_i{ij}",
                     (xi[ij - 1], 0.0, lz), rz=90,
                     explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
        B.joint(ling, head_dou[("i", ij)], "dou-mouth", min_area=30, axis=2,
                sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
        l_dous = []
        for index, yy in enumerate((-30.0, 30.0)):
            dou = B.add(_dou("sandou"), f"sandou_i{ij}l{index}",
                        (xi[ij - 1], yy, lz + CAI), rz=90)
            B.joint(dou, ling, "bearing", min_area=16, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
            l_dous.append(dou)
        fang = B.add(
            _sufang("算桯方", "算桯方 — 里跳令栱上的 roof/ceiling interface "
                    "tie, 一材 15×10. [ref §5]", p.fang_length),
            "suantifang", (xi[ij - 1], 0.0, lz + ZUCAI), rz=90,
            explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y",
        )
        for dou in l_dous:
            B.joint(fang, dou, "dou-mouth", min_area=30, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J4-SEQUENCE"))

    # -- 出跳 layers ----------------------------------------------------------
    for j in range(1, J):
        # cross gongs (计心造): 瓜子栱 into the Y-slot before the transverse
        # member into the X-slot (install order decision 7)
        lower_gong = None
        if jixin:
            gz = head_base[("o", j)] + SMALL_DOU_SEAT
            lower_gong = B.add(_gong("guazigong"), f"guazigong_o{j}",
                               (xo[j - 1], 0.0, gz), rz=90,
                               explode_dir=(0.0, 1.0, 0.0),
                               motion_kind="slide-y")
            B.joint(lower_gong, head_dou[("o", j)], "dou-mouth",
                    min_area=30, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
        gong_i = None
        if jixin and j < ij:
            gz_i = head_base[("i", j)] + SMALL_DOU_SEAT
            gong_i = B.add(_gong("guazigong"), f"guazigong_i{j}",
                           (xi[j - 1], 0.0, gz_i), rz=90,
                           explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
            B.joint(gong_i, head_dou[("i", j)], "dou-mouth",
                    min_area=30, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))

        # outer 杪 at this level (双杪: huagong_2 spans both sides)
        if j + 1 <= p.miao:
            cx2 = (xo[j] + xi[j]) / 2
            notches = [(xo[j - 1] - cx2, "bottom", 20.0, 5.0),
                       (xi[j - 1] - cx2, "bottom", 20.0, 5.0)]
            huagong_2 = B.add(
                _gong("huagong", length=(xo[j] - cx2 + 6.0) * 2,
                      center_notch=None, notches=notches),
                f"huagong_{j + 1}",
                (cx2, 0.0, head_base[("o", j)] + SMALL_DOU_SEAT),
                explode_dir=(1.0, 0.0, 0.0), clearance=5.0,
                note=f"{j + 1}跳,足材", motion_kind="slide-x",
            )
            head_base[("o", j + 1)] = head_base[("o", j)] + SMALL_DOU_SEAT + ZUCAI
            head_base[("i", j + 1)] = head_base[("o", j + 1)]
            if jixin:
                B.joint(huagong_2, lower_gong, "half-lap", min_area=30,
                        axis=2, sources=("YZF-J4-JOINERY",))
                B.joint(huagong_2, gong_i, "half-lap", min_area=30,
                        axis=2, sources=("YZF-J4-JOINERY",))

        # inner 抄 at this level (里跳卷头)
        huagong_i = None
        if j + 1 <= ij and j >= p.miao:
            cx = (xi[j - 1] + xi[j]) / 2
            notches = [(xi[j - 1] - cx, "bottom", 20.0, 5.0)] if jixin else []
            huagong_i = B.add(
                _gong("huagong", length=(abs(xi[j] - cx) + 6.0) * 2,
                      center_notch=None, notches=notches),
                f"huagong_i{j + 1}",
                (cx, 0.0, head_base[("i", j)] + SMALL_DOU_SEAT),
                explode_dir=(-1.0, 0.0, 0.0), clearance=5.0,
                note=f"里跳{j + 1}抄", motion_kind="slide-x",
            )
            inner_arms.append(huagong_i)
            head_base[("i", j + 1)] = head_base[("i", j)] + SMALL_DOU_SEAT + ZUCAI
            if jixin:
                B.joint(huagong_i, gong_i, "half-lap", min_area=30, axis=2,
                        sources=("YZF-J4-JOINERY",))
            else:
                B.joint(huagong_i, head_dou[("i", j)], "bearing",
                        min_area=40, axis=2,
                        sources=("YZF-J4-DOU", "YZF-J4-JOINERY"))

        # 下昂 at this level (凡昂安枓处，高下及远近皆准一跳)
        if j >= p.miao:
            bearing_x = xo[j - 1]
            seat_z = head_base[("o", j)] + SMALL_DOU_SEAT
            if jixin:  # bears on the guazigong's top-notch floor (半搭 5)
                axis_z = seat_z + 5.0 + CAI / 2
            else:  # 偷心: the ang rests directly on the 斗口
                axis_z = seat_z + CAI / 2
            huatouzi = None
            if jixin and j == p.miao:
                huatouzi = B.add(
                    create("huatouzi",
                           top_b=(axis_z - CAI / 2 + 9.0 * s) - seat_z,
                           top_c=(axis_z - CAI / 2 + 14.0 * s) - seat_z),
                    f"huatouzi_{j}", (bearing_x - 18.0, 0.0, seat_z),
                    note="两卷瓣",
                )
                B.joint(huatouzi, head_dou[("o", j)], "bearing",
                        min_area=20, axis=2,
                        sources=("YZF-J4-ANG", "YZF-J4-DOU"))
                B.joint(huatouzi, lower_gong, "butt", min_area=0.0,
                        axis=0, load=False,
                        sources=("YZF-J4-ANG", "YZF-J4-JOINERY"))
            rear = bearing_x - xi[0] - 8.0
            ang = B.add(
                _ang("xiaang", jumps=1, run=p.runs[j], slope=s,
                     rear_len=rear, overall_length=None),
                f"xiaang_{j}", (bearing_x, 0.0, axis_z),
                note=f"第{j - p.miao + 1}昂", motion_kind="lift",
            )
            ang_parts.append(ang)
            if jixin:
                B.joint(ang, lower_gong, "bearing", min_area=40, axis=2,
                        sources=("YZF-J4-ANG", "YZF-J4-JOINERY"))
                if huatouzi is not None:
                    B.joint(ang, huatouzi, "riding-notch", min_area=0.0,
                            axis=None, dimension=1, load=False,
                            evidence="prescribed",
                            sources=("YZF-J4-ANG",))
            else:
                B.joint(ang, head_dou[("o", j)], "bearing", min_area=40,
                        axis=2, sources=("YZF-J4-ANG", "YZF-J4-DOU"))
            head_base[("o", j + 1)] = axis_z + CAI / 2 - s * p.runs[j]

        # inner terminal once the 里转 line is complete
        if j == ij:
            inner_terminal()

        # 计心 stacks on this jump's cross gongs
        if jixin:
            gong_stack(f"o{j}", xo[j - 1],
                       head_base[("o", j)] + SMALL_DOU_SEAT, lower_gong)
            if j < ij:
                gong_stack(f"i{j}", xi[j - 1],
                           head_base[("i", j)] + SMALL_DOU_SEAT, gong_i)

        # next-level head dous
        if j + 1 <= J:
            carrier = ang_parts[-1] if j >= p.miao else huagong_2
            dou = B.add(_dou("jiaohudou"), f"jiaohudou_o{j + 1}",
                        (xo[j], 0.0, head_base[("o", j + 1)]))
            B.joint(dou, carrier, "bearing", min_area=40, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J4-ANG"))
            head_dou[("o", j + 1)] = dou
        if j + 1 <= ij:
            inner_carrier = huagong_i if j >= p.miao else huagong_2
            dou = B.add(_dou("jiaohudou"), f"jiaohudou_i{j + 1}",
                        (xi[j], 0.0, head_base[("i", j + 1)]))
            B.joint(dou, inner_carrier, "bearing", min_area=40, axis=2,
                    sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
            head_dou[("i", j + 1)] = dou

    # -- terminal: 令栱 → 耍头 → 衬方头 → 替木 → 撩檐方 ----------------------
    lz_o = head_base[("o", J)] + SMALL_DOU_SEAT
    ling_o = B.add(_gong("linggong"), f"linggong_o{J}",
                   (xo[J - 1], 0.0, lz_o), rz=90,
                   explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
    B.joint(ling_o, head_dou[("o", J)], "dou-mouth", min_area=30, axis=2,
            sources=("YZF-J4-DOU", "YZF-J17-INVENTORY"))
    if ij == J:
        inner_terminal()

    s_left, s_right = xi[-1] + 14.0, xo[-1] + 25.0
    s_cx = (s_left + s_right) / 2
    shuaitou = B.add(
        _gong("shuaitou", length=s_right - s_left,
              notch_x=xo[-1] - s_cx,
              beak=(xo[-1] - 5.0 - s_cx, 6.0)),
        "shuaitou", (s_cx, 0.0, lz_o), note="与令栱相交",
    )
    B.joint(shuaitou, ling_o, "half-lap", min_area=30, axis=2,
            sources=("YZF-J4-SHUAITOU",))

    cf_left, cf_right = xi[-1] + 20.0, xo[-1] - 5.0
    cf_cx = (cf_left + cf_right) / 2
    chen = B.add(create("chenfangtou", length=cf_right - cf_left),
                 "chenfangtou", (cf_cx, 0.0, lz_o + ZUCAI))
    B.joint(chen, shuaitou, "bearing", min_area=30, axis=2,
            sources=("YZF-J5-CHENFANGTOU", "YZF-J17-INVENTORY"))

    timu = B.add(_gong("timu", inventory_units=1.0), "timu",
                 (xo[-1], 0.0, lz_o + CAI),
                 rz=90, explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
    B.joint(timu, ling_o, "bearing", min_area=80, axis=2,
            sources=("YZF-J5-TIMU",))
    lyf = B.add(create("liaoyanfang", length=p.fang_length,
                       inventory_units=1.0),
                "liaoyanfang", (xo[-1], 0.0, lz_o + CAI + 12.0), rz=90,
                explode_dir=(0.0, 1.0, 0.0), motion_kind="slide-y")
    B.joint(lyf, timu, "bearing", min_area=80, axis=2,
            sources=("YZF-J5-LIAOYANFANG",))
    # Incidental but documented interfaces: the 耍头's beak-dropped top under
    # the 替木, and the 衬方头's front face reaching the eave ties (前至檐方).
    B.joint(shuaitou, timu, "butt", min_area=0.0, axis=2, load=False,
            sources=("YZF-J4-SHUAITOU", "YZF-J5-TIMU"))
    B.joint(chen, timu, "butt", min_area=0.0, axis=0, load=False,
            sources=("YZF-J5-CHENFANGTOU", "YZF-J5-TIMU"))
    B.joint(chen, lyf, "butt", min_area=0.0, axis=0, load=False,
            sources=("YZF-J5-CHENFANGTOU", "YZF-J5-LIAOYANFANG"))

    # 放过昂身 undersides, then 绞口 slots — all computed, never authored
    riders = ang_parts + inner_arms
    _fit_undersides([shuaitou, chen], riders)
    for member in (shuaitou, chen):
        for obstacle in riders:
            B.joint(member, obstacle, "slope-clearance", min_area=0.0,
                    axis=None, dimension=1, load=False,
                    evidence="prescribed", sources=("YZF-J4-SHUAITOU",),
                    note="underside cut follows the computed ang envelope")
    _compile_crossing_slots(B)
    _declare_flush_butts(B)

    return BracketSet(
        p.type_name, p, B.parts, B.joints, _inventory(p), unresolved,
        external_interfaces=[
            {"id": "column_or_pupaifang", "part": ludou.instance_id,
             "face": "ludou_bottom", "source_ids": ["YZF-J4-SEQUENCE"]},
            {"id": "roof_eave", "part": lyf.instance_id,
             "face": "top", "source_ids": ["YZF-J5-LIAOYANFANG"]},
            {"id": "inner_roof", "part": "suantifang",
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
