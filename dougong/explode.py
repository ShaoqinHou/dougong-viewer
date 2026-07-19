"""Explode / reassemble API.

Drives documentary-style take-apart and piece-by-piece reassembly from a
single progress parameter t in [0, 1]: t = 1 is fully assembled,
t = 0 is fully exploded.

Semantics (the assembly order and paths are generated and proved, not
cosmetic):

- Parts install bottom-up in `step` order (0 = first, the 栌斗).
- Each generated part carries a reversible multi-segment `assembly_path`.
  It follows the fitted withdrawal (lift, grain slide, ang incline, or pin
  slide), crosses a clear staging plane, and descends into a compact,
  non-overlapping parking cell outside the eave.
- Exactly one part travels in each global progress window.  Every complete
  segment is checked with continuous dynamic SAT against both still-seated
  parts and already parked parts.  Legacy third-party instances without a
  generated path retain the old `explode_dir` fallback.
"""
from __future__ import annotations

import math

from .component import PartInstance
from .mesh import Transform

DEFAULT_GAP = 25.0  # fen of travel per assembly step


def ordered(parts: list[PartInstance]) -> list[PartInstance]:
    """Parts sorted into real installation order."""
    return sorted(parts, key=lambda p: (p.step, p.instance_id))


def progress_of(index: int, n: int, t: float) -> float:
    """Local assembly progress u in [0,1] of part `index` (of n) at global t."""
    if not 0.0 <= t <= 1.0:
        raise ValueError(f"progress t must be in [0, 1], got {t}")
    return min(1.0, max(0.0, t * n - index))


def exploded_transform(
    part: PartInstance, index: int, n: int, t: float, gap: float = DEFAULT_GAP
) -> Transform:
    """The part's transform at progress t (its final transform when t = 1).

    Path: parts with `clearance` (half-lapped members) first rise straight
    up by that amount to clear the lap, then slide along explode_dir —
    the physically possible removal sequence.
    """
    u = progress_of(index, n, t)
    return part.transform.translated(path_offset(part, 1.0 - u, index, gap))


def disassembly_path(part: PartInstance, index: int,
                     gap: float = DEFAULT_GAP) -> tuple[tuple[float, float, float], ...]:
    """Relative home→exploded waypoints for a part.

    New assemblies provide a collision-checked multi-segment path.  The
    fallback preserves the legacy lift-then-slide semantics for third-party
    ``PartInstance`` callers and tests.
    """

    if len(part.assembly_path) > 1:
        return part.assembly_path
    total = (index + 1) * gap
    lift = min(part.clearance, total)
    slide = total - lift
    dx, dy, dz = part.explode_dir
    points = [(0.0, 0.0, 0.0)]
    if lift > 0:
        points.append((0.0, 0.0, lift))
    points.append((dx * slide, dy * slide, dz * slide + lift))
    return tuple(points)


def path_offset(part: PartInstance, disassembly_progress: float, index: int,
                gap: float = DEFAULT_GAP) -> tuple[float, float, float]:
    """Arc-length interpolation on a reversible disassembly path."""

    q = min(1.0, max(0.0, disassembly_progress))
    points = disassembly_path(part, index, gap)
    if q <= 0:
        return points[0]
    if q >= 1:
        return points[-1]
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    total = sum(lengths)
    if total <= 1e-12:
        return points[-1]
    target = q * total
    walked = 0.0
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        if target <= walked + length or length <= 1e-12:
            s = 0.0 if length <= 1e-12 else (target - walked) / length
            return tuple(a[i] + (b[i] - a[i]) * s for i in range(3))
        walked += length
    return points[-1]


def placements(
    parts: list[PartInstance], t: float, gap: float = DEFAULT_GAP
) -> dict[str, Transform]:
    """Map instance_id -> transform at progress t, for the whole bracket set."""
    ps = ordered(parts)
    n = len(ps)
    return {p.instance_id: exploded_transform(p, i, n, t, gap) for i, p in enumerate(ps)}


def placed_parts(
    parts: list[PartInstance], t: float, gap: float = DEFAULT_GAP
) -> list[tuple[PartInstance, Transform]]:
    """[(part, transform at t)] in installation order — the viewer-facing API."""
    ps = ordered(parts)
    n = len(ps)
    return [(p, exploded_transform(p, i, n, t, gap)) for i, p in enumerate(ps)]
