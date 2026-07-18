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


def test_all_presets_build_and_have_identity():
    for n in (4, 5, 6, 7, 8):
        bs = build_preset(n)
        ids = [p.instance_id for p in bs.parts]
        assert len(ids) == len(set(ids)), f"{n}铺作: duplicate ids"
        assert [p.step for p in bs.parts] == list(range(len(bs.parts)))
        assert bs.parts[0].component.type_name == "ludou"   # 栌斗 installs first
        for p in bs.parts:                                   # identity on every part
            assert p.component.hanzi and p.component.role and p.name
            m = p.component.build()
            assert m.vertices and m.faces


def test_puzuo_counting_rule():
    # 铺作数 = 出跳数 + 3 (ref §5)
    for n in (4, 5, 6, 7, 8):
        assert build_preset(n).params.puzuo == n


def test_wupuzuo_vertical_arithmetic():
    # 五铺作单杪单下昂, 重栱计心造 — j.4 arithmetic (REFERENCES.md §6)
    bs = build_preset(5)
    z = lambda sfx: part(bs, sfx).transform.offset[2]
    x = lambda sfx: part(bs, sfx).transform.offset[0]
    assert z("ludou") == 0.0
    assert z("nidaogong") == 12.0            # 栌斗平顶 (欹8+平4)
    assert z("huagong_1") == 12.0            # 足材华栱 sits in the same mouth
    assert z("jiaohudou_o1") == 33.0         # 交互斗 on 华栱1 head (12+21)
    assert z("guazigong_o1") == 39.0         # 33 + dou seat 6
    assert z("mangong_o1") == 60.0           # 39+15 瓜子栱顶 + 6 闇栔
    assert z("luohanfang_o1") == 81.0        # 60+15 慢栱顶 + 6
    assert z("xiaang_1") == pytest.approx(51.5)   # 瓜子栱底39+5 半搭 + 7.5 轴
    assert x("xiaang_1") == 30.0             # 安枓处准一跳: bears at jump 1
    assert z("jiaohudou_o2") == pytest.approx(51.5 - 30 * 3 / 11 + 7.5)
    assert x("jiaohudou_o2") == 60.0         # 每跳30分
    assert z("linggong_o2") == pytest.approx(56.8182, abs=1e-3)
    assert z("shuaitou") == pytest.approx(56.8182, abs=1e-3)  # 与令栱相交
    assert z("timu") == pytest.approx(71.8182, abs=1e-3)
    assert z("liaoyanfang") == pytest.approx(83.8182, abs=1e-3)


def test_wupuzuo_inner_side():
    bs = build_preset(5)
    x = lambda sfx: part(bs, sfx).transform.offset[0]
    z = lambda sfx: part(bs, sfx).transform.offset[2]
    assert x("jiaohudou_i1") == -30.0 and z("jiaohudou_i1") == 33.0
    assert x("jiaohudou_i2") == -60.0 and z("jiaohudou_i2") == 60.0
    assert z("linggong_i2") == 66.0


def test_sipuzuo_is_shorter_and_miao_only():
    bs = build_preset(4)
    assert bs.meta()["parts_by_type"].get("xiaang", 0) == 0
    assert part(bs, "jiaohudou_o1").transform.offset[0] == 30.0


def test_explode_on_real_assembly():
    bs = build_preset(7)
    parts = bs.parts
    ps = ordered(parts)
    # t=1: every part exactly at its assembly transform
    pl = placements(parts, 1.0)
    for p in parts:
        assert pl[p.instance_id] == p.transform
    # t=0: every part offset along its path (clearance lift + slide),
    # path length increasing with step
    pl0 = placements(parts, 0.0)
    for i, p in enumerate(ps):
        off = pl0[p.instance_id].offset
        home = p.transform.offset
        d = (off[0] - home[0], off[1] - home[1], off[2] - home[2])
        mag = (d[0] ** 2 + d[1] ** 2 + d[2] ** 2) ** 0.5
        total = (i + 1) * 25.0
        lift = min(p.clearance, total)
        slide = total - lift
        assert mag == pytest.approx((slide ** 2 + lift ** 2) ** 0.5)
        assert d[2] == pytest.approx(p.explode_dir[2] * slide + lift)
    # mid-progress: arrived parts form a prefix of the install order
    plm = placements(parts, 0.5)
    arrived = [p.instance_id for p in ps if plm[p.instance_id] == p.transform]
    assert arrived == [p.instance_id for p in ps][: len(arrived)]


def test_parametric_variants_produce_different_sets():
    a = build_puzuo(PuzuoParams(miao=1, ang=1))                    # 五铺作
    b = build_puzuo(PuzuoParams(miao=1, ang=1, jixin=False))       # 偷心
    c = build_puzuo(PuzuoParams(miao=2, ang=2))                    # 七铺作(30s)
    assert a.meta()["n_parts"] > b.meta()["n_parts"]   # 偷心 drops cross gongs
    assert c.meta()["n_parts"] > a.meta()["n_parts"]
    assert a.meta()["parts_by_type"]["guazigong"] > \
           b.meta()["parts_by_type"].get("guazigong", 0)
