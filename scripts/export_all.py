"""Export all canonical bracket sets + variants: viewer data + OBJ/JSON.

Usage (from project root):  python scripts/export_all.py [puzuo]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import build_preset
from dougong.export.jsonview import write_json, write_viewer_data
from dougong.export.obj import write_obj
from dougong.verify import audit, support_edges

import datetime

ABOUT = {
    4: "四铺作单杪：出一跳（一抄）。最简单的出跳铺作——栌斗 → 一跳华栱 → 跳头交互斗 → 令栱+耍头 → 替木 → 撩檐方。铺作数 = 出跳数 + 3（栌斗、耍头、衬方头各计一铺）。",
    5: "五铺作单杪单下昂：出两跳——一跳华栱（抄）+ 一根下昂。下昂是杠杆：外端挑檐，昂尾挑斡于屋内，以一跳之距起两跳之檐。里转两抄（卷头），逐跳计心。",
    6: "六铺作单杪双下昂：出三跳——一抄两昂。两根下昂逐跳接力，里转两抄并计心。",
    7: "七铺作双杪双下昂：出四跳——两抄两昂，外跳 30+26+26+26 分，里转三抄并计心。高等级殿堂外檐铺作。",
    8: "八铺作双杪三下昂：出五跳（制度上限）——两抄三昂，《营造法式》记载的最高等级铺作。",
}


def _verification(bs, report) -> dict:
    """Compact badge data; the complete strict audit is exported separately."""

    return {
        "status": "strict-pass" if report.ok else "strict-fail",
        "ok": report.ok,
        "errors": len(report.errors),
        "warnings": len(report.warnings),
        "joints": len(report.joints),
        "motion_paths": report.proof.get("motion_paths_checked", 0),
        "motion_segments": report.proof.get("motion_segments_checked", 0),
        "solid_pairs": report.proof.get("solid_pairs_checked", 0),
        "n_parts": len(bs.parts),
        "checked": datetime.date.today().isoformat(),
        "scope": report.inventory.get("scope", bs.params.placement),
        "proof": report.proof,
    }


def _meta(bs, about: str, report) -> dict:
    m = bs.meta()
    m["about"] = about
    m["support_edges"] = support_edges(bs)
    m["verification"] = _verification(bs, report)
    return m


def main() -> None:
    which = [int(sys.argv[1])] if len(sys.argv) > 1 else [4, 5, 6, 7, 8]
    built = {}
    for n in which:
        bs = build_preset(n)
        report = audit(bs)
        if not report.ok:
            raise RuntimeError(
                f"refusing to export {n}-puzuo: {len(report.errors)} strict errors"
            )
        meta = _meta(bs, ABOUT[n], report)
        write_viewer_data(bs.parts, f"viewer/data_puzuo{n}.js",
                          meta=meta, audit=report)
        write_json(bs.parts, f"exports/puzuo{n}.json",
                   meta=meta, audit=report)
        write_obj(bs.parts, f"exports/puzuo{n}.obj", t=1.0)
        write_obj(bs.parts, f"exports/puzuo{n}_exploded.obj", t=0.0)
        print(f"{n}铺作: {meta['n_parts']} parts -> viewer/data_puzuo{n}.js, exports/")
        built[n] = (bs, report, meta)

    # default viewer dataset: the canonical 五铺作
    if 5 in which:
        bs, report, meta = built[5]
        write_viewer_data(bs.parts, "viewer/data.js", meta=meta, audit=report)
        print("viewer/data.js <- 五铺作 (default)")


if __name__ == "__main__":
    main()
