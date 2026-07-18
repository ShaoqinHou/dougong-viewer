"""Tests for the explode/reassemble API semantics."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.component import Component, PartInstance
from dougong.explode import DEFAULT_GAP, ordered, placements, progress_of
from dougong.mesh import Mesh, Transform


class BoxPart(Component):
    def build(self) -> Mesh:
        m = Mesh(self.type_name)
        m.add_box((10, 10, 10))
        return m


def make_stack(n: int, layer_h: float = 15.0) -> list[PartInstance]:
    parts = []
    for i in range(n):
        c = BoxPart(f"dou_demo{i}", f"斗{i}", "test block")
        parts.append(
            PartInstance(c, f"step{i:02d}_b{i}", i, Transform((0, 0, layer_h * i)))
        )
    return parts


def test_progress_windows():
    # N=4: part i arrives during [i/4, (i+1)/4]
    assert progress_of(0, 4, 0.0) == 0.0
    assert progress_of(0, 4, 0.25) == 1.0
    assert progress_of(1, 4, 0.25) == 0.0
    assert progress_of(1, 4, 0.375) == 0.5
    assert progress_of(3, 4, 1.0) == 1.0


def test_assembled_state_is_home():
    parts = make_stack(5)
    pl = placements(parts, 1.0)
    for p in parts:
        assert pl[p.instance_id] == p.transform


def test_fully_exploded_offsets():
    parts = make_stack(4)
    pl = placements(parts, 0.0)
    for i, p in enumerate(ordered(parts)):
        home = p.transform.offset
        got = pl[p.instance_id].offset
        assert got[2] - home[2] == (i + 1) * DEFAULT_GAP


def test_parts_never_cross():
    # With homes stacked 15 fen apart and gap 25, z-order must be
    # strictly preserved for every t.
    parts = make_stack(6)
    k = 0
    while k <= 20:
        t = k / 20
        zs = [pl.offset[2] for pl in placements(ordered(parts), t).values()]
        assert all(b > a for a, b in zip(zs, zs[1:])), f"crossing at t={t}"
        k += 1


def test_arrival_order_is_assembly_order():
    # At any t, the set of fully-arrived parts is a prefix of step order.
    parts = make_stack(6)
    k = 0
    while k <= 20:
        t = k / 20
        arrived = [
            p.instance_id
            for p in ordered(parts)
            if placements(ordered(parts), t)[p.instance_id] == p.transform
        ]
        expected = [p.instance_id for p in ordered(parts)][: len(arrived)]
        assert arrived == expected, f"out-of-order arrival at t={t}"
        k += 1
