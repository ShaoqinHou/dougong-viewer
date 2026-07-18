"""Serialize a bracket set for the three.js viewer.

The payload carries each part's LOCAL mesh plus its assembly placement
data (step, transform, explode_dir, clearance), its documented dims and
source links, and — in meta — the directed support graph (for the
load-path educational mode). The viewer recomputes explode positions
client-side with the same math as dougong.explode.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..component import PartInstance
from ..explode import DEFAULT_GAP, ordered

# Per-type documentation links (mirrors references/REFERENCES.md sections)
SOURCES: dict[str, list[tuple[str, str]]] = {
    "ludou": [("《营造法式》卷四·大木作制度一·枓", "http://ab.newdu.com/book/s244503.html"),
              ("daowen 铺作制度尺寸做法分析", "https://www.daowen.com/lilun/1905382.html")],
    "jiaohudou": [("《营造法式》卷四·枓", "http://ab.newdu.com/book/s244503.html"),
                  ("交互斗/齐心斗/散斗实测 (故宫)", "https://www.dpm.org.cn/Uploads/File/2022/01/14/u61e0e7b0d02a6.pdf")],
    "qixindou": [("《营造法式》卷四·枓", "http://ab.newdu.com/book/s244503.html")],
    "sandou": [("《营造法式》卷四·枓", "http://ab.newdu.com/book/s244503.html")],
    "huagong": [("《营造法式》卷四·栱", "http://ab.newdu.com/book/s244503.html"),
                ("古建中国: 栱长制度", "https://www.gujianchina.cn/news/show-8483.html")],
    "nidaogong": [("《营造法式》卷四·栱", "http://ab.newdu.com/book/s244503.html")],
    "guazigong": [("《营造法式》卷四·栱", "http://ab.newdu.com/book/s244503.html")],
    "linggong": [("《营造法式》卷四·栱", "http://ab.newdu.com/book/s244503.html"),
                 ("古建中国: 令栱长七十二分", "https://www.gujianchina.cn/news/show-8483.html")],
    "mangong": [("《营造法式》卷四·栱", "http://ab.newdu.com/book/s244503.html")],
    "xiaang": [("《营造法式》卷四·飞昂", "https://www.shidianguji.com/book/JZ004/chapter/1l6pcmq429k50"),
               ("陈彤: 下昂理想斜率 3/11 (建筑史学刊)", "https://www.jgcm.ac.cn/jah/cn/article/pdf/preview/10.12329/20969368.2022.01003.pdf")],
    "huatouzi": [("《营造法式》卷四·飞昂 (华头子)", "https://www.shidianguji.com/book/JZ004/chapter/1l6pcmq429k50")],
    "sufang": [("《营造法式》卷四·总铺作次序", "http://ab.newdu.com/book/s244503.html"),
               ("华严寺薄伽教藏殿壁藏实测 (高厚如材)", "http://www.dtgcbh.cn/dtgcbhxfyjh/wabs/201701/23851463a5554d17b0195e16cb9fc9eb.shtml")],
    "liaoyanfang": [("《营造法式》卷五·大木作制度二", "https://ctext.org/wiki.pl?if=gb&chapter=628125")],
    "chenfangtou": [("《营造法式》卷五 (衬方头, 厚广同材)", "https://ctext.org/wiki.pl?if=gb&chapter=628125")],
    "timu": [("《营造法式》卷五·柎 (替木)", "https://ctext.org/wiki.pl?if=gb&chapter=628125"),
             ("替木高十二分考证", "https://zhuanlan.zhihu.com/p/12254644108")],
    "shuaitou": [("《营造法式》卷四·爵头", "http://ab.newdu.com/book/s244503.html")],
}


def assembly_payload(
    parts: list[PartInstance], meta: dict | None = None, gap: float = DEFAULT_GAP
) -> dict:
    ps = ordered(parts)
    return {
        "meta": {
            "generator": "dougong",
            "units": "fen (15 fen = 1 cai)",
            "gap": gap,
            "n_parts": len(ps),
            "references": "references/REFERENCES.md",
            **(meta or {}),
        },
        "parts": [
            {
                "id": p.instance_id,
                "name": p.name,
                "type": p.component.type_name,
                "hanzi": p.component.hanzi,
                "role": p.component.role,
                "dims": p.component.dims_fen,
                "sources": [{"label": s[0], "url": s[1]}
                            for s in SOURCES.get(p.component.type_name, [])],
                "step": p.step,
                "transform": {
                    "offset": list(p.transform.offset),
                    "rz": p.transform.rz,
                    "ry": p.transform.ry,
                },
                "explode_dir": list(p.explode_dir),
                "clearance": p.clearance,
                "note": p.note,
                "mesh": p.component.build().to_dict(),
            }
            for p in ps
        ],
    }


def write_json(parts: list[PartInstance], path: str | Path, meta: dict | None = None,
               gap: float = DEFAULT_GAP) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(assembly_payload(parts, meta, gap), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return path


def write_viewer_data(
    parts: list[PartInstance], path: str | Path, meta: dict | None = None,
    gap: float = DEFAULT_GAP,
) -> Path:
    """Write viewer/data.js — plain script include, works from file://."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(assembly_payload(parts, meta, gap), ensure_ascii=False)
    path.write_text(f"window.ASSEMBLY = {payload};\n", encoding="utf-8")
    return path
