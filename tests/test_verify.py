"""Release-level physical integrity: solids, contacts, paths, and evidence."""
from __future__ import annotations


def test_every_canonical_set_passes_the_complete_release_audit(
        canonical_sets, canonical_audits):
    for n, bs in canonical_sets.items():
        report = canonical_audits[n]
        assert report.ok, [issue.to_dict() for issue in report.errors[:10]]
        assert report.errors == [] and report.warnings == []
        assert report.inventory["ok"]
        assert len(report.joints) == len(bs.joints)
        assert all(row["ok"] for row in report.joints)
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


def test_room_fit_variant_passes_identical_strict_contracts(
        room_fit_eight, room_fit_eight_audit):
    report = room_fit_eight_audit
    assert report.ok, [issue.to_dict() for issue in report.errors[:10]]
    assert report.inventory["ok"]
    assert report.paths == []
    assert report.proof["parts_checked"] == len(room_fit_eight.parts)
    assert report.proof["motion_paths_checked"] == len(room_fit_eight.parts)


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
    required_kinds = {
        "bearing", "qixindou-on-ang-open-mouth", "ang-worked-mouth",
        "shuaitou-ang-bearing",
    }
    found = set()
    for row in report.joints:
        if ang_id not in (row["part"], row["mate"]):
            continue
        if row["kind"] in required_kinds:
            found.add(row["kind"])
            assert row["contact_dimension"] == 2
            assert row["measure"] > 0
            assert row["ok"]
    assert found == required_kinds
