"""Export all canonical bracket sets + variants: viewer data + OBJ/JSON.

Usage (from project root):  python scripts/export_all.py [puzuo]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import PuzuoParams, build_preset, build_puzuo
from dougong.export.jsonview import write_json, write_viewer_data
from dougong.export.obj import write_obj
from dougong.verify import contacts, support_edges, verify, verify_paths

import datetime

ABOUT = {
    4: "四铺作单杪：出一跳（一抄）。最简单的出跳铺作——栌斗 → 一跳华栱 → 跳头交互斗 → 令栱+耍头 → 替木 → 撩檐方。铺作数 = 出跳数 + 3（栌斗、耍头、衬方头各计一铺）。",
    5: "五铺作单杪单下昂：出两跳——一跳华栱（抄）+ 一根下昂。下昂是杠杆：外端挑檐，昂尾挑斡于屋内，以一跳之距起两跳之檐。里转两抄（卷头），逐跳计心。",
    6: "六铺作单杪双下昂：出三跳——一抄两昂。两根下昂逐跳接力，里转两抄并计心。",
    7: "七铺作双杪双下昂：出四跳——两抄两昂，外跳 30+26+26+26 分，里转三抄并计心。高等级殿堂外檐铺作。",
    8: "八铺作双杪三下昂：出五跳（制度上限）——两抄三昂，《营造法式》记载的最高等级铺作。",
}


def _verification(bs) -> dict:
    """Summary of the same three checks verify_report.py runs, embedded in
    meta so the viewer can show a verification status chip. Scope: box/box
    and trapezoid/box overlap analytic, trapezoid/trapezoid sampled against
    bounding boxes, contacts on primitive bounding boxes — a strong
    regression guard, not a general constructive-solid proof."""
    clips = verify(bs)
    paths = verify_paths(bs, spacing=6.0)
    rep = contacts(bs)
    floating = [pid for pid, lst in rep.items()
                if not lst and not pid.endswith("ludou")]
    return {
        "fit": "CLEAN" if not clips else f"{len(clips)} CLIPS",
        "paths": "CLEAN" if not paths else f"{len(paths)} ISSUES",
        "contacts": "supported" if not floating else f"FLOATING {len(floating)}",
        "ok": not clips and not paths and not floating,
        "n_parts": len(bs.parts),
        "checked": datetime.date.today().isoformat(),
        "scope": ("regression guard: analytic box/box + trapezoid/box overlap, "
                  "sampled trapezoid/trapezoid, bounding-box contacts"),
    }


def _meta(bs, about: str) -> dict:
    m = bs.meta()
    m["about"] = about
    m["support_edges"] = support_edges(bs)
    m["verification"] = _verification(bs)
    return m


def main() -> None:
    which = [int(sys.argv[1])] if len(sys.argv) > 1 else [4, 5, 6, 7, 8]
    for n in which:
        bs = build_preset(n)
        meta = _meta(bs, ABOUT[n])
        write_viewer_data(bs.parts, f"viewer/data_puzuo{n}.js", meta=meta)
        write_json(bs.parts, f"exports/puzuo{n}.json", meta=meta)
        write_obj(bs.parts, f"exports/puzuo{n}.obj", t=1.0)
        write_obj(bs.parts, f"exports/puzuo{n}_exploded.obj", t=0.0)
        print(f"{n}铺作: {meta['n_parts']} parts -> viewer/data_puzuo{n}.js, exports/")

    # variants -------------------------------------------------------------
    tx = build_puzuo(PuzuoParams(miao=1, ang=1, jixin=False))
    write_viewer_data(tx.parts, "viewer/data_touxin.js", meta=_meta(
        tx, "五铺作单杪单下昂·偷心造：逐跳上不安横栱（瓜子栱/慢栱），外观疏朗、用材更省。与计心造（每跳安栱）对比最直观。"))
    print("偷心造 variant -> viewer/data_touxin.js")

    sp = build_puzuo(PuzuoParams(miao=1, ang=2, ang_slope=0.3))
    write_viewer_data(sp.parts, "viewer/data_slope03.js", meta=_meta(
        sp, "六铺作单杪双下昂·昂斜率 0.3（实测值）：《营造法式》 deliberately 不定昂斜率——陈彤由角昂长反推的理想值为 3/11≈0.273，金代实测约 0.3。斜率是系统的参数，可在此切换对比。"))
    print("slope 0.3 variant -> viewer/data_slope03.js")

    # default viewer dataset: the canonical 五铺作
    if 5 in which:
        bs = build_preset(5)
        write_viewer_data(bs.parts, "viewer/data.js", meta=_meta(bs, ABOUT[5]))
        print("viewer/data.js <- 五铺作 (default)")


if __name__ == "__main__":
    main()
