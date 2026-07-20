"""Fast semantic joinery regressions independent of the solid/path matrix."""
from __future__ import annotations

import pytest

from dougong.assembly import _Builder, _compile_dou_clearances
from dougong.components import create
from dougong.joint_features import (
    JointFeatureError,
    feature_validation_issues,
    inspect_joint_features,
)
from dougong.verify import _pair_overlap, part_prims


def _directional_pair(*, slot_axis: str = "y", member_x: float = 0.0,
                      member_width: float = 10.0, unsafe: bool = True):
    builder = _Builder(unsafe=unsafe)
    receiver = builder.add(
        create("sandou", slot_axis=slot_axis), "receiver",
        (0.0, 26.0, 15.0),
    )
    member = builder.add(
        create("mangong", width=member_width), "member",
        (member_x, 0.0, 21.0), rz=90,
    )
    builder.joint(
        member, receiver, "dou-mouth", min_area=30.0, axis=2,
        sources=("YZF-J4-DOU",),
    )
    joint = builder.joints[-1]
    parts = {part.instance_id: part for part in builder.parts}
    return builder, receiver, member, joint, inspect_joint_features(joint, parts)


def test_directional_dou_factories_encode_distinct_primary_text_mouths():
    assert create("qixindou").slot_axis == "x"  # 顺身开口
    assert create("sandou").slot_axis == "y"    # 横开口


def test_dou_mouth_frame_accepts_axis_centerline_and_width_together():
    _builder, _receiver, _member, _joint, check = _directional_pair()
    assert check is not None and check["ok"]
    assert check["mouth_axis_local"] == "y"
    assert check["axis_error_degrees"] == 0.0
    assert check["centerline_offset_fen"] == 0.0
    assert check["width_gap_fen"] == 0.0
    assert check["expected_width_gap_fen"] == 0.0
    assert check["checks"] == {
        "definition": True, "axis": True, "centerline": True, "width": True,
    }


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"slot_axis": "x"}, "joint-feature-axis-mismatch"),
        ({"member_x": 1.0}, "joint-feature-centerline-mismatch"),
        ({"member_width": 11.0}, "joint-feature-width-mismatch"),
    ],
)
def test_each_independent_mouth_frame_error_is_machine_readable(kwargs, code):
    _builder, _receiver, _member, joint, check = _directional_pair(**kwargs)
    assert check is not None and not check["ok"]
    assert code in {issue.code for issue in feature_validation_issues(joint, check)}


def test_strict_builder_rejects_wrong_axis_when_joint_is_declared():
    with pytest.raises(JointFeatureError, match="axes differ by 90"):
        _directional_pair(slot_axis="x", unsafe=False)


def test_unsafe_wrong_axis_remains_a_collision_and_cannot_be_cut_to_green():
    builder, receiver, member, _joint, check = _directional_pair(slot_axis="x")
    assert check is not None and not check["ok"]
    before_notches = list(member.component.notches)
    before_overlap, _exact = _pair_overlap(
        part_prims(receiver), part_prims(member),
    )
    assert before_overlap > 0.01

    _compile_dou_clearances(builder)

    after_overlap, _exact = _pair_overlap(
        part_prims(receiver), part_prims(member),
    )
    assert member.component.notches == before_notches
    assert after_overlap == pytest.approx(before_overlap)
