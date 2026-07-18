"""Sanity tests for the component library: identity, params, mesh validity."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.components import TYPES, create


def test_every_registered_type_builds_a_valid_mesh():
    for name in TYPES:
        comp = create(name)
        m = comp.build()
        assert m.vertices, f"{name}: empty mesh"
        n = len(m.vertices)
        for f in m.faces:
            assert all(0 <= i < n for i in f), f"{name}: bad face index"


def test_part_identity_and_params():
    comp = create("ludou")
    assert comp.hanzi == "栌斗" and comp.type_name == "ludou"
    assert comp.dims_fen["face_l"] == 32.0
    assert "斗" in comp.role or "block" in comp.role


def test_dou_dimensions_per_yzf():
    # 栌斗: 方32, 耳8+平4+欹8 = 高20, 底杀4 → 底24
    m = create("ludou").build()
    (x0, y0, z0), (x1, y1, z1) = m.bounds()
    assert (x1 - x0, y1 - y0, z1 - z0) == (32.0, 32.0, 20.0)
    assert x0 == -16.0 and z0 == 0.0
    # small dous: 耳4+平2+欹4 = 高10
    for name, h in {"jiaohudou": 10.0, "qixindou": 10.0, "sandou": 10.0}.items():
        (_, _, z0), (_, _, z1) = create(name).build().bounds()
        assert z1 - z0 == h, f"{name} height {z1 - z0} != {h}"


def test_gong_lengths_per_yzf():
    # YZF j.4: 华栱72 / 泥道栱62 / 瓜子栱62 / 令栱72 / 慢栱92
    expected = {"huagong": 72.0, "nidaogong": 62.0, "guazigong": 62.0,
                "linggong": 72.0, "mangong": 92.0}
    for name, length in expected.items():
        (x0, _, _), (x1, _, _) = create(name).build().bounds()
        assert x1 - x0 == length, f"{name}: {x1 - x0} != {length}"


def test_gong_sections():
    # 华栱 足材 21 high (柱头铺作); cross-gongs 单材 15; all 10 wide
    assert create("huagong").dims_fen["height"] == 21.0
    for name in ("nidaogong", "guazigong", "linggong", "mangong"):
        comp = create(name)
        assert comp.dims_fen["height"] == 15.0
        assert comp.dims_fen["width"] == 10.0


def test_parametric_variants():
    small = create("sandou")
    big = create("sandou", face_l=20.0, face_w=18.0)
    (a0, _, _), (a1, _, _) = small.build().bounds()
    (b0, _, _), (b1, _, _) = big.build().bounds()
    assert (b1 - b0) - (a1 - a0) == 4.0
