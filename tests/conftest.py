"""Shared canonical assemblies for the physical regression suite.

Path planning itself runs continuous collision tests, so rebuilding the same
five sets in every test hid failures behind unnecessary minutes of duplicate
work.  These session fixtures keep every assertion on the same immutable
compiled assemblies.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import PuzuoParams, build_preset, build_puzuo
from dougong.verify import audit


@pytest.fixture(scope="session")
def canonical_sets():
    return {n: build_preset(n) for n in range(4, 9)}


@pytest.fixture(scope="session")
def canonical_audits(canonical_sets):
    return {n: audit(bs) for n, bs in canonical_sets.items()}


@pytest.fixture(scope="session")
def room_fit_eight():
    return build_puzuo(PuzuoParams(
        miao=2, ang=3, runs=[30, 25, 24, 23, 22],
        inner_runs=[27, 25, 24, 22], ang_slope=0.3,
        grade=8, fang_length=180,
    ))


@pytest.fixture(scope="session")
def room_fit_eight_audit(room_fit_eight):
    return audit(room_fit_eight)
