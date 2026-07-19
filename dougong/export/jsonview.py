"""Serialize a bracket set for the three.js viewer.

The payload carries each part's LOCAL mesh plus its assembly placement
data (step, transform and generated assembly path), documented dimensions,
stable source IDs/links, limitations and inventory identity. The viewer
interpolates the exact audited waypoints exported by the Python core.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ..component import PartInstance
from ..explode import DEFAULT_GAP, disassembly_path, ordered
from ..render_solid import canonical_mesh

@lru_cache(maxsize=1)
def source_catalog() -> dict[str, dict]:
    """Load the canonical source-id ledger used by parts and joint proofs."""

    path = Path(__file__).resolve().parents[2] / "references" / "sources.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _audit_dict(audit) -> dict | None:
    if audit is None:
        return None
    return audit.to_dict() if hasattr(audit, "to_dict") else dict(audit)


def assembly_payload(
    parts: list[PartInstance], meta: dict | None = None, gap: float = DEFAULT_GAP,
    audit=None,
) -> dict:
    ps = ordered(parts)
    catalog = source_catalog()
    return {
        "meta": {
            "generator": "dougong",
            "units": "fen (15 fen = 1 cai)",
            "gap": gap,
            "n_parts": len(ps),
            "references": "references/REFERENCES.md",
            **(meta or {}),
        },
        "source_catalog": catalog,
        "audit": _audit_dict(audit),
        "parts": [
            {
                "id": p.instance_id,
                "name": p.name,
                "type": p.component.type_name,
                "hanzi": p.component.hanzi,
                "role": p.component.role,
                "dims": p.component.dims_fen,
                "evidence": p.component.evidence,
                "source_ids": list(p.component.source_ids),
                "sources": [
                    {"id": source_id, **catalog[source_id]}
                    for source_id in p.component.source_ids
                    if source_id in catalog
                ],
                "limitations": list(p.component.limitations),
                "inventory": {
                    "type": p.component.inventory_key,
                    "units": p.component.inventory_units,
                },
                "step": p.step,
                "transform": {
                    "offset": list(p.transform.offset),
                    "rz": p.transform.rz,
                    "ry": p.transform.ry,
                },
                "explode_dir": list(p.explode_dir),
                "clearance": p.clearance,
                "motion_kind": p.motion_kind,
                "assembly_path": [list(point) for point in
                                  disassembly_path(p, index, gap)],
                "note": p.note,
                "mesh": canonical_mesh(p.component.build()).to_dict(),
            }
            for index, p in enumerate(ps)
        ],
    }


def write_json(parts: list[PartInstance], path: str | Path, meta: dict | None = None,
               gap: float = DEFAULT_GAP, audit=None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(assembly_payload(parts, meta, gap, audit),
                   ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return path


def write_viewer_data(
    parts: list[PartInstance], path: str | Path, meta: dict | None = None,
    gap: float = DEFAULT_GAP, audit=None,
) -> Path:
    """Write viewer/data.js — plain script include, works from file://."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(assembly_payload(parts, meta, gap, audit),
                         ensure_ascii=False)
    path.write_text(f"window.ASSEMBLY = {payload};\n", encoding="utf-8")
    return path
