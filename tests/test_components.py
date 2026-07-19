"""Sanity tests for the component library: identity, params, mesh validity."""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.components import TYPES, create
from dougong.render_solid import canonical_mesh


def assert_closed_outward_analytic_cells(mesh, label):
    """Prove that every analytic convex cell is closed and outward wound.

    Generating primitives retain separate vertex rings even when two solids
    meet geometrically, so every indexed surface edge must have exactly one
    oppositely directed mate.  Each connected shell must also have positive
    signed volume under the project's outward-winding convention.
    """

    edge_uses = defaultdict(list)
    adjacency = defaultdict(set)
    for face_index, face in enumerate(mesh.faces):
        assert len(face) >= 3, f"{label}: face {face_index} has <3 vertices"
        assert len(set(face)) == len(face), (
            f"{label}: face {face_index} repeats a vertex"
        )
        a = mesh.vertices[face[0]]
        for k in range(1, len(face) - 1):
            b, c = mesh.vertices[face[k]], mesh.vertices[face[k + 1]]
            ab = tuple(b[i] - a[i] for i in range(3))
            ac = tuple(c[i] - a[i] for i in range(3))
            cross = (
                ab[1] * ac[2] - ab[2] * ac[1],
                ab[2] * ac[0] - ab[0] * ac[2],
                ab[0] * ac[1] - ab[1] * ac[0],
            )
            assert sum(value * value for value in cross) > 1e-18, (
                f"{label}: face {face_index} contains a collapsed triangle"
            )
        for i, a in enumerate(face):
            b = face[(i + 1) % len(face)]
            edge_uses[tuple(sorted((a, b)))].append((a, b, face_index))
            adjacency[a].add(b)
            adjacency[b].add(a)

    for edge, uses in edge_uses.items():
        assert len(uses) == 2, f"{label}: edge {edge} has {len(uses)} uses"
        assert uses[0][0] == uses[1][1] and uses[0][1] == uses[1][0], (
            f"{label}: edge {edge} has inconsistent face winding {uses}"
        )

    remaining = set(adjacency)
    shells = []
    while remaining:
        seed = remaining.pop()
        shell = {seed}
        stack = [seed]
        while stack:
            vertex = stack.pop()
            for neighbour in adjacency[vertex]:
                if neighbour in remaining:
                    remaining.remove(neighbour)
                    shell.add(neighbour)
                    stack.append(neighbour)
        shells.append(shell)

    for shell_index, shell in enumerate(shells):
        volume6 = 0.0
        for face in mesh.faces:
            if face[0] not in shell:
                continue
            a = mesh.vertices[face[0]]
            for k in range(1, len(face) - 1):
                b, c = mesh.vertices[face[k]], mesh.vertices[face[k + 1]]
                volume6 += (
                    a[0] * (b[1] * c[2] - b[2] * c[1])
                    + a[1] * (b[2] * c[0] - b[0] * c[2])
                    + a[2] * (b[0] * c[1] - b[1] * c[0])
                )
        assert volume6 > 1e-8, (
            f"{label}: shell {shell_index} is inward or zero-volume ({volume6 / 6})"
        )


def test_every_registered_type_builds_a_valid_mesh():
    for name in TYPES:
        comp = create(name)
        m = comp.build()
        assert m.vertices, f"{name}: empty mesh"
        n = len(m.vertices)
        for f in m.faces:
            assert all(0 <= i < n for i in f), f"{name}: bad face index"
        assert_closed_outward_analytic_cells(m, name)


def test_every_canonical_part_has_closed_outward_analytic_cells(canonical_sets):
    checked = set()
    for puzuo, bracket_set in canonical_sets.items():
        for part in bracket_set.parts:
            signature = (part.component.type_name, repr(part.component.dims_fen))
            if signature in checked:
                continue
            checked.add(signature)
            assert_closed_outward_analytic_cells(
                part.component.build(), f"{puzuo}-puzuo:{part.instance_id}"
            )


def test_every_canonical_part_compiles_to_one_render_solid(canonical_sets):
    """The renderer receives one Boolean boundary, never a primitive soup."""

    checked = set()
    for puzuo, bracket_set in canonical_sets.items():
        for part in bracket_set.parts:
            raw = part.component.build()
            signature = (
                part.component.type_name,
                tuple(raw.vertices),
                tuple(raw.faces),
            )
            if signature in checked:
                continue
            checked.add(signature)
            solid = canonical_mesh(raw)
            assert solid.vertices and solid.faces, (
                f"{puzuo}-puzuo:{part.instance_id}: empty canonical solid"
            )
            # A canonical B-rep deliberately carries no analytic cell lists;
            # re-union and single-shell predicates are independently exercised
            # by scripts/verify_render_meshes.py on the serialized triangles.
            assert not solid.boxes and not solid.prisms and not solid.frustums


def test_part_identity_and_params():
    comp = create("ludou")
    assert comp.hanzi == "栌斗" and comp.type_name == "ludou"
    assert comp.dims_fen["face_l"] == 32.0
    assert "斗" in comp.role or "block" in comp.role
    assert "lan'e" in comp.role
    assert "flat-platform" in create("pupaifang").role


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
