"""Inventory tests: every preset must contain exactly the members the YZF
layer sequences prescribe (REFERENCES.md §6) — not just clean geometry,
but the right parts."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import PuzuoParams, build_preset, build_puzuo


def expected_counts(p: PuzuoParams) -> dict[str, int]:
    """Member counts derived from the documented layer rules (ref §5–§6)."""
    J, ij, miao, ang = p.jumps, p.inner_jumps, p.miao, p.ang
    cross_jumps = (J - 1) + (ij - 1) if p.jixin else 0   # 计心 jumps both sides
    return {
        "ludou": 1,                                        # 栌斗
        "nidaogong": 1,                                    # 泥道栱 (正心)
        "mangong": 1 + cross_jumps,                        # 慢栱: 正心 + 跳头
        "huagong": 1 + max(miao - 1, 0) + max(ij - miao, 0),  # 华栱1 + 杪 + 里跳抄
        "xiaang": ang,                                     # 下昂 per 制度
        "huatouzi": (1 if (ang >= 1 and p.jixin) else 0),  # 华头子 under first ang
        "guazigong": cross_jumps,                          # 瓜子栱 (计心造)
        "linggong": 2,                                     # 令栱: 外跳末 + 里跳末
        "jiaohudou": J + ij,                               # 交互斗 per jump head
        "shuaitou": 1, "chenfangtou": 1, "timu": 1,
        "liaoyanfang": 1, "算桯方": 1, "柱头方": 1,
        "罗汉方": cross_jumps,
    }


def _counts(bs) -> dict[str, int]:
    """Counts by type_name, except the fang family which is positional
    (柱头方/罗汉方/算桯方 all share type sufang) — count those by hanzi."""
    got: dict[str, int] = {}
    for p in bs.parts:
        key = p.component.hanzi if p.component.type_name == "sufang" \
            else p.component.type_name
        got[key] = got.get(key, 0) + 1
    return got


def test_preset_inventories_match_yzf_sequences():
    for n in (4, 5, 6, 7, 8):
        bs = build_preset(n)
        got = _counts(bs)
        for tname, want in expected_counts(bs.params).items():
            assert got.get(tname, 0) == want, \
                f"{n}铺作 {tname}: got {got.get(tname, 0)}, want {want}"


def test_touxin_drops_the_cross_gongs():
    # 偷心造: 逐跳上不安栱 — no 瓜子栱/慢栱/罗汉方 on the jumps (ref §5)
    bs = build_puzuo(PuzuoParams(miao=1, ang=1, jixin=False))
    got = bs.meta()["parts_by_type"]
    assert got.get("guazigong", 0) == 0
    assert got["mangong"] == 1                    # 正心慢栱 stays
    assert got.get("luohanfang", 0) == 0
    assert got["xiaang"] == 1                     # the ang is still there
    assert got.get("huatouzi", 0) == 0            # 偷心: ang sits on the 斗口


def test_key_members_present_in_every_set():
    # the structural spine of any 铺作 (ref §6–§7)
    key = ["ludou", "nidaogong", "huagong", "linggong", "shuaitou",
           "chenfangtou", "timu", "liaoyanfang", "柱头方", "算桯方"]
    for n in (4, 5, 6, 7, 8):
        got = _counts(build_preset(n))
        for tname in key:
            assert got.get(tname, 0) >= 1, f"{n}铺作 missing {tname}"
