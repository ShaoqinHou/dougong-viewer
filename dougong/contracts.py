"""Explicit geometry, evidence and assembly contracts.

The old generator could report a visually implausible assembly as "clean"
because it only asked whether coarse primitive bounds overlapped.  A Song
bracket set needs stronger semantics: every intentional meeting is named,
has a minimum real face area, cites the rule that created it, and states how
the moving part enters or leaves the joint.

Contracts deliberately live beside the pure geometry core.  Viewers consume
their serialized results, but never invent structural relationships.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .mesh import Vec

EvidenceGrade = Literal[
    "prescribed",       # stated numerically/textually in Yingzao Fashi
    "plate-derived",    # reconstructed from an identified historical plate
    "mechanical",       # forced by the prescribed mating geometry
    "comparative",      # corroborated by an independent reconstruction
    "unresolved",       # insufficient evidence: strict mode must reject
]

JointKind = Literal[
    "bearing",          # horizontal load-bearing face
    "dou-mouth",        # member seated in a dou mouth
    "half-lap",         # crossing gong/arm lap
    "rebate",           # 子阴 / retaining-rebate engagement
    "riding-notch",     # 骑槽 / 斜开镫口
    "butt",             # intended end-face meeting
    "pin",              # mechanical restraint, not a gravity support
    "external-port",    # column/beam/roof system attaches here
]

MotionKind = Literal[
    "lift",             # withdraw vertically
    "slide-x",          # withdraw along transverse axis after clearance
    "slide-y",          # withdraw along longitudinal axis
    "ang-slide",        # withdraw back/up along the ang inclination
    "pin-slide",        # withdraw along the pin axis
]

InstallOrder = Literal[
    "mate-before-part",  # ordinary bearing / member lowered onto its mate
    "part-before-mate",  # receiver first, inserted member follows its guide
    "motion-solved",     # no hard order; continuous sweep chooses safely
]


@dataclass(frozen=True)
class JointContract:
    """One intended relationship between two first-class parts.

    ``part_id`` is the carried/installed member and ``mate_id`` is the member
    it meets.  ``axis`` restricts the measured face contact (0=X, 1=Y,
    2=Z); ``None`` accepts any planar face.  A half-lap normally has several
    faces, while a bearing contract should explicitly use axis 2.
    """

    joint_id: str
    part_id: str
    mate_id: str
    kind: JointKind
    min_area: float
    source_ids: tuple[str, ...]
    evidence: EvidenceGrade = "prescribed"
    axis: int | None = None
    # 2 = face/surface area (fen²), 1 = intentional edge/line bearing
    # (fen), 0 = registered point.  Lower-dimensional support is accepted
    # only when the contract cites it explicitly; it is never inferred from
    # a visually close bounding box.
    contact_dimension: Literal[0, 1, 2] = 2
    max_gap: float = 0.05
    load_bearing: bool = True
    note: str = ""
    # Contact geometry and installation order are related but not identical.
    # A through-passage may have no resting contact yet still require its
    # receiver to exist before the inserted timber.  Keeping this explicit
    # prevents the scheduler from guessing sequence from overlap ownership.
    install_order: InstallOrder = "motion-solved"
    # Expected total lateral clearance between a directional dou mouth and
    # its carried member. Ordinary gong/fang fits are zero. A deliberately
    # narrow concealed qi must declare its prescribed six-fen gap instead of
    # teaching the validator a component-name exception.
    expected_mouth_width_gap: float = 0.0


@dataclass(frozen=True)
class InventoryContract:
    """Source-backed member quantities for one generated set."""

    counts: dict[str, float]
    source_ids: tuple[str, ...]
    scope: str
    # When closed, every generated inventory-bearing member must occur in
    # ``counts``.  External roof/building interface objects opt out with zero
    # inventory units rather than leaking through this check.
    closed: bool = True


@dataclass(frozen=True)
class ValidationIssue:
    """Machine-readable diagnostic used by the API and viewer."""

    code: str
    severity: Literal["error", "warning"]
    message: str
    parts: tuple[str, ...] = ()
    joint_id: str | None = None
    metric: float | None = None
    source_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "parts": list(self.parts),
            "joint_id": self.joint_id,
            "metric": self.metric,
            "source_ids": list(self.source_ids),
        }


@dataclass
class AuditReport:
    """Complete strict-mode result; no single green badge hides limitations."""

    issues: list[ValidationIssue] = field(default_factory=list)
    contacts: list[dict] = field(default_factory=list)
    joints: list[dict] = field(default_factory=list)
    paths: list[dict] = field(default_factory=list)
    inventory: dict = field(default_factory=dict)
    proof: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def errors(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "issues": [issue.to_dict() for issue in self.issues],
            "contacts": self.contacts,
            "joints": self.joints,
            "paths": self.paths,
            "inventory": self.inventory,
            "proof": self.proof,
            "counts": {
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "contacts": len(self.contacts),
                "joints": len(self.joints),
                "path_issues": len(self.paths),
                "paths_checked": self.proof.get("motion_paths_checked", 0),
                "path_segments_checked": self.proof.get(
                    "motion_segments_checked", 0
                ),
            },
        }


def path_points(*points: Vec) -> tuple[Vec, ...]:
    """Validate and freeze relative disassembly waypoints."""

    if not points or points[0] != (0.0, 0.0, 0.0):
        raise ValueError("an assembly path must start at the seated transform")
    return tuple(tuple(float(v) for v in point) for point in points)  # type: ignore[return-value]
