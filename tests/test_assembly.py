"""Assembly tests: bracket sets build per the YZF stacking arithmetic,
part identity/order invariants hold, and the explode API works on the
real assemblies."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import PuzuoParams, build_preset, build_puzuo
from dougong.explode import ordered, placements


def part(bs, suffix):
    hits = [p for p in bs.parts if p.instance_id.endswith("_" + suffix)
            or p.instance_id.split("_", 1)[1] == suffix]
    assert len(hits) == 1, f"{suffix}: {len(hits)} matches"
    return hits[0]


def test_all_presets_build_and_have_identity(canonical_sets):
    for n, bs in canonical_sets.items():
        ids = [p.instance_id for p in bs.parts]
        assert len(ids) == len(set(ids)), f"{n}铺作: duplicate ids"
        # The compiler keeps source/grouping order in ``parts`` while the
        # physical dependency solver assigns installation ``step``.
        assert sorted(p.step for p in bs.parts) == list(range(len(bs.parts)))
        assert ordered(bs.parts)[0].component.type_name == "ludou"
        for p in bs.parts:                                   # identity on every part
            assert p.component.hanzi and p.component.role and p.name
            assert p.component.source_ids
            assert p.assembly_path[0] == (0.0, 0.0, 0.0)
            assert len(p.assembly_path) >= 2
            m = p.component.build()
            assert m.vertices and m.faces


def test_puzuo_counting_rule(canonical_sets):
    # 铺作数 = 出跳数 + 3 (ref §5)
    for n in (4, 5, 6, 7, 8):
        assert canonical_sets[n].params.puzuo == n


def test_external_intermediate_base_is_lane_architrave(canonical_sets):
    """Juan 4 puts 补间铺作 on 阑额, not a column or 普拍方."""

    for bs in canonical_sets.values():
        base = [row for row in bs.external_interfaces
                if row["part"].endswith("_ludou")]
        assert len(base) == 1
        assert base[0]["id"] == "lane_architrave"
        assert base[0]["face"] == "ludou_bottom"
        assert "YZF-J4-SEQUENCE" in base[0]["source_ids"]
        assert all(p.component.type_name != "pupaifang" for p in bs.parts)


def test_wupuzuo_vertical_arithmetic(canonical_sets):
    # 五铺作单杪单下昂, 重栱计心造 — j.4 arithmetic (REFERENCES.md §6)
    bs = canonical_sets[5]
    z = lambda sfx: part(bs, sfx).transform.offset[2]
    x = lambda sfx: part(bs, sfx).transform.offset[0]
    assert z("ludou") == 0.0
    assert z("nidaogong") == 12.0            # 栌斗平顶 (欹8+平4)
    assert z("huagong_1") == 12.0            # 足材华栱 sits in the same mouth
    assert z("jiaohudou_o1") == 27.0         # on 15-fen working gong body
    assert z("guazigong_o1") == 33.0         # 27 + small-dou seat 6
    assert z("mangong_o1") == 54.0           # gong 15 + concealed qi 6
    assert z("luohanfang_o1") == 75.0
    # The part origin is an internal centreline datum.  The actual historical
    # control is the cut-down outer shoulder of its level head-dou seat:
    # 48 + (3/8) * (30 + 8) - 7.5 = 54.75, and that shoulder lands at Z=48.
    assert z("xiaang_1") == pytest.approx(54.75)
    assert z("xiaang_1") + part(bs, "xiaang_1").component.head_seat_z \
        == pytest.approx(z("jiaohudou_o2"))
    assert x("xiaang_1") == 30.0             # 安枓处准一跳: bears at jump 1
    assert z("jiaohudou_o2") == 48.0
    assert x("jiaohudou_o2") == 60.0         # 每跳30分
    assert z("linggong_o") == 54.0
    assert z("shuaitou_o") == 54.0            # physical outer half
    assert z("timu") == 75.0
    assert z("liaoyanfang") == 87.0


def test_wupuzuo_inner_side(canonical_sets):
    bs = canonical_sets[5]
    x = lambda sfx: part(bs, sfx).transform.offset[0]
    z = lambda sfx: part(bs, sfx).transform.offset[2]
    assert x("jiaohudou_i1") == -30.0 and z("jiaohudou_i1") == 27.0
    assert x("jiaohudou_i2") == -60.0 and z("jiaohudou_i2") == 48.0
    assert z("linggong_i") == 54.0


def test_sipuzuo_uses_the_documented_inserted_ang(canonical_sets):
    bs = canonical_sets[4]
    assert bs.meta()["parts_by_type"].get("charu_ang", 0) == 1
    assert part(bs, "jiaohudou_o1").transform.offset[0] == 30.0


def test_explode_on_real_assembly(canonical_sets):
    bs = canonical_sets[7]
    parts = bs.parts
    ps = ordered(parts)
    # t=1: every part exactly at its assembly transform
    pl = placements(parts, 1.0)
    for p in parts:
        assert pl[p.instance_id] == p.transform
    # t=0: every part is exactly at its generated, proof-checked parking
    # endpoint—not a second hand-authored explode transform.
    pl0 = placements(parts, 0.0)
    for p in ps:
        off = pl0[p.instance_id].offset
        home = p.transform.offset
        d = (off[0] - home[0], off[1] - home[1], off[2] - home[2])
        assert d == pytest.approx(p.assembly_path[-1])
    # The footprint-packed gallery is legible.  A linear lane per piece used
    # to exceed nine thousand fen; the later square-cell grid still inflated
    # n=8 to roughly 1,700 x 1,500 fen and looked blank in the real viewer.
    parked_world = [pl0[p.instance_id].offset for p in ps]
    assert max(q[0] for q in parked_world) - min(q[0] for q in parked_world) < 1000
    assert max(q[1] for q in parked_world) - min(q[1] for q in parked_world) < 1000
    # mid-progress: arrived parts form a prefix of the install order
    plm = placements(parts, 0.5)
    arrived = [p.instance_id for p in ps if plm[p.instance_id] == p.transform]
    assert arrived == [p.instance_id for p in ps][: len(arrived)]


def test_strict_topology_and_parametric_room_fit(canonical_sets, room_fit_eight):
    with pytest.raises(ValueError, match="requires miao/ang"):
        PuzuoParams(miao=0, ang=2)
    with pytest.raises(ValueError, match="偷心 requires unsafe"):
        PuzuoParams(miao=1, ang=1, jixin=False)
    with pytest.raises(ValueError, match="at most 30 fen"):
        PuzuoParams(miao=1, ang=1, runs=[31, 30])

    custom = room_fit_eight
    canonical = canonical_sets[8]
    assert custom.meta()["n_parts"] == canonical.meta()["n_parts"]
    custom_outer = max(p.transform.offset[0] for p in custom.parts)
    canonical_outer = max(p.transform.offset[0] for p in canonical.parts)
    assert custom_outer < canonical_outer
    assert custom.params.grade == 8 and custom.params.fang_length == 180
