"""Release evidence must stay complete and machine-checkable."""
from __future__ import annotations

import json
from pathlib import Path

from dougong.components import TYPES


ROOT = Path(__file__).resolve().parent.parent


def test_every_registered_type_is_in_the_comparison_matrix():
    matrix = (ROOT / "docs" / "COMPONENT_COMPARISON_MATRIX.md").read_text(
        encoding="utf-8"
    )
    missing = [name for name in sorted(TYPES) if f"`{name}`" not in matrix]
    assert missing == []


def test_current_competitor_capture_is_fingerprinted_and_non_authoritative():
    capture = json.loads((
        ROOT / "references" / "competitor_current_2026-07-19.json"
    ).read_text(encoding="utf-8"))
    assert capture["authority"].startswith("comparative-only")
    assert capture["matched_configuration"]["puzuo"] == 6
    assert capture["matched_configuration"]["placement"] == "Intermediate"
    assert len(capture["assets"]) == 3
    assert all(len(row["sha256"]) == 64 for row in capture["assets"].values())
    assert capture["motion"]["dynamic_collision_planning_observed"] is False


def test_independent_render_mesh_audit_is_a_clean_full_release_artifact():
    report = json.loads((
        ROOT / "references" / "render_mesh_audit.json"
    ).read_text(encoding="utf-8"))
    assert report["schema"] == "dougong.render-mesh-audit.v2"
    assert report["ok"] is True
    assert [row["puzuo"] for row in report["sets"]] == [4, 5, 6, 7, 8]
    assert report["totals"]["parts"] == 346
    assert report["totals"]["final_pairs"] == 13378
    assert report["totals"]["motion_segments"] == 1732
    assert report["totals"]["sampled_interior_states"] == 17320
    assert report["totals"]["topology_errors"] == 0
    assert report["totals"]["boolean_errors"] == 0
    assert report["totals"]["material_overlap_errors"] == 0
    assert report["totals"]["max_motion_overlap_fen3"] < 0.01
    for row in report["sets"]:
        assert row["topology"]["single_solid_parts"] == row["parts"]
        assert row["topology"]["positive_volume_parts"] == row["parts"]
        assert all(part["shells"] == 1 for part in row["topology"]["parts"])
