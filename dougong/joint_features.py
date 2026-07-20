"""Semantic feature-frame checks for generated joinery.

Solid overlap and face-area tests answer whether two finished meshes collide
or touch.  They cannot answer whether a timber is aimed through the mouth it
is supposed to occupy.  In particular, a later clearance pass could cut a
wrongly oriented member until the volume test became green.  This module
keeps those two questions separate and validates the declared manufacturing
features before any reciprocal cuts are allowed.

The inspector registry is intentionally small and extensible.  ``dou-mouth``
is the first fully specified feature contract; half-laps, pins and oblique
riding beds can add inspectors without coupling their rules to the assembly
compiler or viewer.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from typing import Any

from .component import PartInstance
from .components.dou import Dou
from .contracts import JointContract, ValidationIssue

PLAN_AXIS_TOL_DEG = 0.1


class JointFeatureError(ValueError):
    """Raised when strict generation declares impossible mating features."""


def _plan_unit(vector: tuple[float, float, float]) -> tuple[float, float] | None:
    length = math.hypot(vector[0], vector[1])
    if length <= 1e-9:
        return None
    return (vector[0] / length, vector[1] / length)


def _dou_mouth_check(
    joint: JointContract,
    part: PartInstance,
    mate: PartInstance,
) -> dict[str, Any]:
    """Compare a dou mouth frame with the carried timber's grain frame."""

    dous = [candidate for candidate in (part, mate)
            if isinstance(candidate.component, Dou)]
    if len(dous) != 1:
        return {
            "kind": "dou-mouth",
            "applicable": True,
            "ok": False,
            "checks": {"definition": False},
            "reason": "a dou-mouth contract must contain exactly one Dou",
        }

    receiver = dous[0]
    member = mate if receiver is part else part
    dou = receiver.component
    member_width = getattr(member.component, "width", None)
    # Component's project-wide frame contract defines local X as the timber
    # grain/length axis even for asymmetric worked members whose reach is not
    # stored under a literal ``length`` attribute.
    if not isinstance(member_width, (int, float)):
        return {
            "kind": "dou-mouth",
            "applicable": True,
            "ok": False,
            "receiver": receiver.instance_id,
            "member": member.instance_id,
            "checks": {"definition": False},
            "reason": "the carried part has no declared cross-grain width",
        }

    local_axes = (("x", (1.0, 0.0, 0.0)),
                  ("y", (0.0, 1.0, 0.0))) if dou.cross_notch else (
                      (dou.slot_axis,
                       (1.0, 0.0, 0.0) if dou.slot_axis == "x" else
                       (0.0, 1.0, 0.0)),
                  )
    member_axis_3d = member.transform.apply_dir((1.0, 0.0, 0.0))
    member_axis = _plan_unit(member_axis_3d)
    candidates: list[tuple[float, str, tuple[float, float]]] = []
    if member_axis is not None:
        for label, local_axis in local_axes:
            mouth_axis = _plan_unit(receiver.transform.apply_dir(local_axis))
            if mouth_axis is not None:
                alignment = abs(
                    mouth_axis[0] * member_axis[0] +
                    mouth_axis[1] * member_axis[1]
                )
                candidates.append((alignment, label, mouth_axis))

    if not candidates:
        return {
            "kind": "dou-mouth",
            "applicable": True,
            "ok": False,
            "receiver": receiver.instance_id,
            "member": member.instance_id,
            "checks": {"definition": False},
            "reason": "mouth or member has no horizontal plan axis",
        }

    alignment, mouth_label, mouth_axis = max(candidates, key=lambda row: row[0])
    axis_error = math.degrees(math.acos(max(-1.0, min(1.0, alignment))))
    delta_x = member.transform.offset[0] - receiver.transform.offset[0]
    delta_y = member.transform.offset[1] - receiver.transform.offset[1]
    # Signed distance from the member origin to the infinite mouth centreline.
    # When the axes are parallel this is their exact lateral misregistration;
    # for a perpendicular error it remains a useful second diagnostic.
    centre_offset = abs(-mouth_axis[1] * delta_x + mouth_axis[0] * delta_y)
    mouth_width = float(dou.notch_w)
    width_gap = mouth_width - float(member_width)
    expected_width_gap = float(joint.expected_mouth_width_gap)

    axis_ok = axis_error <= PLAN_AXIS_TOL_DEG
    centre_ok = centre_offset <= joint.max_gap + 1e-9
    width_ok = abs(width_gap - expected_width_gap) <= joint.max_gap + 1e-9
    checks = {
        "definition": True,
        "axis": axis_ok,
        "centerline": centre_ok,
        "width": width_ok,
    }
    return {
        "kind": "dou-mouth",
        "applicable": True,
        "ok": all(checks.values()),
        "receiver": receiver.instance_id,
        "member": member.instance_id,
        "receiver_feature": "cross-mouth" if dou.cross_notch else
                            f"{mouth_label}-mouth",
        "member_feature": "local-x-grain-axis",
        "mouth_axis_local": mouth_label,
        "mouth_axis_world": [round(mouth_axis[0], 6),
                             round(mouth_axis[1], 6), 0.0],
        "member_axis_world": [round(member_axis[0], 6),
                              round(member_axis[1], 6), 0.0],
        "axis_alignment": round(alignment, 6),
        "axis_error_degrees": round(axis_error, 6),
        "centerline_offset_fen": round(centre_offset, 6),
        "mouth_width_fen": round(mouth_width, 6),
        "member_width_fen": round(float(member_width), 6),
        "width_gap_fen": round(width_gap, 6),
        "expected_width_gap_fen": round(expected_width_gap, 6),
        "tolerance_fen": joint.max_gap,
        "checks": checks,
    }


Inspector = Callable[[JointContract, PartInstance, PartInstance], dict[str, Any]]
_INSPECTORS: dict[str, Inspector] = {"dou-mouth": _dou_mouth_check}


def inspect_joint_features(
    joint: JointContract,
    parts: dict[str, PartInstance],
) -> dict[str, Any] | None:
    """Return the semantic feature proof for one supported joint kind."""

    inspector = _INSPECTORS.get(joint.kind)
    if inspector is None:
        return None
    part = parts.get(joint.part_id)
    mate = parts.get(joint.mate_id)
    if part is None or mate is None:
        return None
    return inspector(joint, part, mate)


def feature_validation_issues(
    joint: JointContract,
    check: dict[str, Any] | None,
) -> list[ValidationIssue]:
    """Translate a feature proof into stable machine-readable diagnostics."""

    if check is None or check.get("ok", True):
        return []
    pair = (joint.part_id, joint.mate_id)
    checks = check.get("checks", {})
    issues: list[ValidationIssue] = []
    if not checks.get("definition", True):
        issues.append(ValidationIssue(
            "joint-feature-definition-missing", "error",
            f"{joint.joint_id}: {check.get('reason', 'missing feature frame')}",
            pair, joint.joint_id, source_ids=joint.source_ids,
        ))
        return issues
    if not checks.get("axis", True):
        error = float(check["axis_error_degrees"])
        issues.append(ValidationIssue(
            "joint-feature-axis-mismatch", "error",
            f"{joint.joint_id} mouth and carried timber axes differ by "
            f"{error:.3f}°",
            pair, joint.joint_id, metric=error, source_ids=joint.source_ids,
        ))
    if not checks.get("centerline", True):
        offset = float(check["centerline_offset_fen"])
        issues.append(ValidationIssue(
            "joint-feature-centerline-mismatch", "error",
            f"{joint.joint_id} member misses the mouth centreline by "
            f"{offset:.3f} fen",
            pair, joint.joint_id, metric=offset, source_ids=joint.source_ids,
        ))
    if not checks.get("width", True):
        gap = float(check["width_gap_fen"])
        expected = float(check["expected_width_gap_fen"])
        issues.append(ValidationIssue(
            "joint-feature-width-mismatch", "error",
            f"{joint.joint_id} mouth/member width difference is {gap:.3f} "
            f"fen; contract requires {expected:.3f} fen",
            pair, joint.joint_id, metric=gap, source_ids=joint.source_ids,
        ))
    return issues


def strict_feature_failures(
    joints: Iterable[JointContract],
    parts: dict[str, PartInstance],
) -> list[tuple[JointContract, dict[str, Any], list[ValidationIssue]]]:
    """Return all applicable failed feature contracts for generation gates."""

    failures = []
    for joint in joints:
        check = inspect_joint_features(joint, parts)
        issues = feature_validation_issues(joint, check)
        if check is not None and issues:
            failures.append((joint, check, issues))
    return failures
