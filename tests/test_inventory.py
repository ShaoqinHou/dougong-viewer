"""Source-backed inventory identity, including counted-vs-physical pieces."""
from __future__ import annotations

from collections import defaultdict


# Juan 17 closed external-intermediate inventories encoded independently of
# the compiler's generated list.  The less visible qixin/sandou/anqi members
# are important: a visually plausible stack can still have the wrong set.
EXPECTED_VARIABLE = {
    "huagong":    {4: 0, 5: 1, 6: 1, 7: 2, 8: 3},
    "guazigong":  {4: 0, 5: 2, 6: 4, 7: 5, 8: 7},
    "mangong":    {4: 1, 5: 3, 6: 5, 7: 6, 8: 8},
    "xiaang":     {4: 1, 5: 1, 6: 2, 7: 2, 8: 3},
    "jiaohudou":  {4: 2, 5: 4, 6: 5, 7: 7, 8: 9},
    "qixindou":   {4: 3, 5: 5, 6: 5, 7: 10, 8: 12},
    "sandou":     {4: 8, 5: 16, 6: 20, 7: 28, 8: 36},
    "anqi":       {4: 2, 5: 2, 6: 2, 7: 4, 8: 4},
}
EXPECTED_FIXED = {
    "huatouzi_huagong": 1, "nidaogong": 1, "linggong": 2,
    "shuaitou": 1, "chenfangtou": 1, "ludou": 1, "angshuan": 2,
}


def counted(parts):
    got = defaultdict(float)
    for part in parts:
        if part.component.inventory_units > 0:
            got[part.component.inventory_key] += part.component.inventory_units
    return dict(got)


def test_closed_preset_inventories_match_juan17(canonical_sets):
    for n, bs in canonical_sets.items():
        expected = dict(EXPECTED_FIXED)
        expected.update({name: rows[n] for name, rows in EXPECTED_VARIABLE.items()})
        assert bs.inventory_contract.closed
        assert bs.inventory_contract.source_ids == ("YZF-J17-INVENTORY",)
        assert bs.inventory_contract.counts == expected
        assert counted(bs.parts) == {key: value for key, value in expected.items()
                                     if value != 0}


def test_split_shuaitou_has_physical_and_inventory_identity(canonical_sets):
    for n, bs in canonical_sets.items():
        pieces = [p for p in bs.parts if p.component.type_name == "shuaitou"]
        assert len(pieces) == (1 if n == 4 else 2)
        assert sum(p.component.inventory_units for p in pieces) == 1
        assert all(p.component.inventory_key == "shuaitou" for p in pieces)
        if n > 4:
            assert {p.instance_id.rsplit("_", 1)[-1] for p in pieces} == {"i", "o"}


def test_every_inventory_member_has_a_source_identity(canonical_sets):
    for n, bs in canonical_sets.items():
        for part in bs.parts:
            if part.component.inventory_units <= 0:
                continue
            assert part.component.inventory_key in bs.inventory_contract.counts, (
                f"{n}-puzuo unexpected {part.component.inventory_key}"
            )
            assert part.component.source_ids
