"""Release-level physical integrity: solids, contacts, paths, and evidence."""
from __future__ import annotations

from dougong.assembly import PuzuoParams, build_puzuo
from dougong.verify import audit, segment_collision


def test_continuous_path_kernel_ignores_only_proved_sub_tolerance_seams():
    moving = [("box", ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)))]
    # One-millionth-fen overlap in one axis: even the swept AABB proves the
    # whole upward withdrawal stays far below the 0.01-fen³ solid tolerance.
    seam = [("box", ((1.0 - 1e-6, 0.0, 0.0), (2.0, 1.0, 1.0)))]
    assert segment_collision(moving, seam, (0.0, 0.0, 0.0),
                             (0.0, 0.0, 10.0)) is None


def test_continuous_path_kernel_catches_between_keyframe_collision():
    moving = [("box", ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)))]
    obstacle = [("box", ((2.0, 0.0, 0.0), (3.0, 1.0, 1.0)))]
    interval = segment_collision(moving, obstacle, (0.0, 0.0, 0.0),
                                 (4.0, 0.0, 0.0))
    assert interval is not None
    assert 0.24 < interval[0] < 0.26
    assert 0.74 < interval[1] < 0.76


def test_every_canonical_set_passes_the_complete_release_audit(
        canonical_sets, canonical_audits):
    for n, bs in canonical_sets.items():
        report = canonical_audits[n]
        assert report.ok, [issue.to_dict() for issue in report.errors[:10]]
        assert report.errors == [] and report.warnings == []
        assert report.inventory["ok"]
        assert len(report.joints) == len(bs.joints)
        assert all(row["ok"] for row in report.joints)
        assert all(row["contact_ok"] for row in report.joints)
        assert all(row["contact_dimension"] in {-1, 0, 1, 2}
                   for row in report.joints)
        assert all(row["required_contact_dimension"] in {0, 1, 2}
                   for row in report.joints)
        assert all("load_bearing" in row for row in report.joints)
        assert report.paths == []
        assert report.proof["parts_checked"] == len(bs.parts)
        assert report.proof["motion_paths_checked"] == len(bs.parts)
        assert report.proof["motion_segments_checked"] == sum(
            len(part.assembly_path) - 1 for part in bs.parts
        )
        assert report.proof["solid_pairs_checked"] == len(bs.parts) * (len(bs.parts) - 1) // 2
        assert report.proof["volume_tolerance_fen3"] == 0.01
        assert report.proof["contact_tolerance_fen"] == 0.05


def test_every_canonical_dou_mouth_has_a_passing_semantic_feature_frame(
        canonical_sets, canonical_audits):
    """A zero-overlap cut may never substitute for aligned mating features."""

    for n, bracket_set in canonical_sets.items():
        assert all(
            part.component.slot_axis == "y"
            for part in bracket_set.parts
            if part.component.type_name == "sandou"
        )
        rows = [row for row in canonical_audits[n].joints
                if row["kind"] == "dou-mouth"]
        assert rows
        assert len(rows) == canonical_audits[n].proof[
            "feature_contracts_checked"
        ]
        for row in rows:
            proof = row["feature_alignment"]
            assert row["feature_ok"] and proof["ok"]
            assert proof["axis_error_degrees"] <= 0.1
            assert proof["centerline_offset_fen"] <= proof["tolerance_fen"]
            assert abs(
                proof["width_gap_fen"] - proof["expected_width_gap_fen"]
            ) <= proof["tolerance_fen"]

    # Regression for the reported eight-puzuo outer-o2 Mangong: the old
    # perpendicular sandou mouths made the fitter invent ±26-fen bottom cuts
    # in this member. Correct mouth frames need no such destructive relief.
    target = next(
        part for part in canonical_sets[8].parts
        if part.instance_id.endswith("mangong_o2")
    )
    assert not [
        row for row in target.component.notches
        if row[1] == "bottom" and abs(abs(row[0]) - 26.0) <= 1e-6
    ]

    # Six-puzuo's special inner terminal Linggong is intentionally carried
    # by all three blocks in its upper stack, not just the central qixin.
    inner_ling = next(
        part for part in canonical_sets[6].parts
        if part.instance_id.endswith("linggong_i")
    )
    receivers = [
        joint for joint in canonical_sets[6].joints
        if joint.kind == "dou-mouth" and joint.part_id == inner_ling.instance_id
    ]
    assert len(receivers) == 3


def test_room_fit_variant_passes_identical_strict_contracts(
        room_fit_eight, room_fit_eight_audit):
    report = room_fit_eight_audit
    assert report.ok, [issue.to_dict() for issue in report.errors[:10]]
    assert report.inventory["ok"]
    assert report.paths == []
    assert report.proof["parts_checked"] == len(room_fit_eight.parts)
    assert report.proof["motion_paths_checked"] == len(room_fit_eight.parts)


def test_infeasible_room_fit_is_detected_instead_of_trimmed_or_loaded(monkeypatch):
    """A one-fen room change must not silently manufacture a fake joint.

    With this slope, a 23-fen fourth inner run places the second xiaang
    through the full depth of the high inner anqi.  There is no connected
    top/bottom corridor in which to cut a documented 随所用 mouth.  The exact
    solid pass therefore has to flag the proposal; source-locked parts may
    not be collision-trimmed merely to make arbitrary parameters green.
    """

    import dougong.assembly as assembly

    monkeypatch.setattr(assembly._Builder, "plan_paths", lambda _self: [])
    failed = build_puzuo(PuzuoParams(
        miao=2, ang=3, runs=[30, 25, 24, 23, 22],
        inner_runs=[27, 25, 24, 23], ang_slope=0.3,
        grade=8, fang_length=180,
    ))
    report = audit(failed, check_paths=False)
    by_id = {part.instance_id: part.component.type_name
             for part in failed.parts}
    overlaps = [
        {by_id[part_id] for part_id in issue.parts}
        for issue in report.errors if issue.code == "solid-overlap"
    ]

    assert not report.ok
    assert {"xiaang", "anqi"} in overlaps
    assert any("no connected top/bottom stock remains" in row
               for row in failed.unresolved)


def test_load_support_is_face_based_and_line_or_point_is_never_inferred(
        canonical_sets, canonical_audits):
    for n, bs in canonical_sets.items():
        by_id = {p.instance_id: p for p in bs.parts}
        load_contracts = {joint.joint_id: joint for joint in bs.joints
                          if joint.load_bearing}
        rows = {row["id"]: row for row in canonical_audits[n].joints}
        assert load_contracts
        for joint_id, contract in load_contracts.items():
            row = rows[joint_id]
            assert contract.contact_dimension == 2, (
                f"{n}-puzuo {joint_id} would rely on a line/point support"
            )
            assert row["unit"] == "fen²"
            assert row["contact_dimension"] == 2
            assert row["required_contact_dimension"] == 2
            assert row["load_bearing"] is True
            assert row["measure"] >= row["minimum"]
            assert row["source_ids"]
            assert row["part"] in by_id and row["mate"] in by_id


def test_key_ang_interfaces_are_positive_measured_faces(
        canonical_sets, canonical_audits):
    bs = canonical_sets[5]
    report = canonical_audits[5]
    ang_id = next(p.instance_id for p in bs.parts
                  if p.component.type_name == "xiaang")
    required_kinds = {"bearing", "ang-worked-mouth",
                      "shuaitou-ang-bearing"}
    qixindou_kinds = {
        "qixindou-on-ang-open-mouth", "ang-on-qixindou-open-mouth",
        "counted-ang-dou-seat", "counted-ang-dou-top-bridge",
        "counted-ang-dou-bottom-bridge",
    }
    found = set()
    found_qixindou = False
    for row in report.joints:
        if ang_id not in (row["part"], row["mate"]):
            continue
        if row["kind"] in required_kinds or row["kind"] in qixindou_kinds:
            found.add(row["kind"])
            found_qixindou |= row["kind"] in qixindou_kinds
            assert row["contact_dimension"] == 2
            assert row["measure"] > 0
            assert row["ok"]
    assert required_kinds <= found
    assert found_qixindou
