"""Independently cross-check the exact triangle meshes shipped to the viewer.

The primary release proof operates on the generator's analytic primitives and
checks motion continuously.  This second implementation deliberately starts
from ``viewer/data_puzuo*.js`` instead: it proves every exported part is one
positive-volume boundary representation (not merely a collection of closed
primitive shells), runs Manifold CSG on every broad-phase final-state pair,
and samples every interior assembly-path segment against the exact rendered
triangles.

The sampled stage is a renderer/regression cross-check, not a replacement for
the continuous dynamic-SAT proof in :mod:`dougong.verify`.

Usage::

    pip install -r requirements-audit.txt
    python scripts/verify_render_meshes.py --write
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

try:
    import numpy as np
    import trimesh
except ImportError as exc:  # pragma: no cover - exercised in bare deployments
    raise SystemExit(
        "render-mesh audit dependencies are missing; run "
        "`pip install -r requirements-audit.txt`"
    ) from exc


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "references" / "render_mesh_audit.json"
MATERIAL_TOL = 0.01  # fen^3; identical to dougong.verify.TOL
REPORT_FLOOR = 1e-8


def _payload(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8").strip()
    prefix = "window.ASSEMBLY = "
    if not raw.startswith(prefix) or not raw.endswith(";"):
        raise ValueError(f"{path} is not an exported viewer payload")
    return json.loads(raw[len(prefix):-1])


def _triangles(faces: list[list[int]]) -> np.ndarray:
    out: list[tuple[int, int, int]] = []
    for face in faces:
        for k in range(1, len(face) - 1):
            out.append((face[0], face[k], face[k + 1]))
    return np.asarray(out, dtype=np.int64)


def _local_mesh(part: dict) -> trimesh.Trimesh:
    return trimesh.Trimesh(
        vertices=np.asarray(part["mesh"]["vertices"], dtype=np.float64),
        faces=_triangles(part["mesh"]["faces"]),
        process=False,
        validate=False,
    )


def _matrix(part: dict, path_offset: list[float] | tuple[float, ...]) -> np.ndarray:
    """Three.js ``ZYX`` Euler placement: R = Rz * Ry, then translation."""

    transform = part["transform"]
    ry = math.radians(float(transform.get("ry", 0.0)))
    rz = math.radians(float(transform.get("rz", 0.0)))
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    rotation_y = np.asarray([
        [cy, 0.0, sy, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [-sy, 0.0, cy, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ])
    rotation_z = np.asarray([
        [cz, -sz, 0.0, 0.0],
        [sz, cz, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ])
    matrix = rotation_z @ rotation_y
    home = transform["offset"]
    matrix[:3, 3] = [home[i] + float(path_offset[i]) for i in range(3)]
    return matrix


def _placed(local: trimesh.Trimesh, part: dict,
            offset: list[float] | tuple[float, ...]) -> trimesh.Trimesh:
    mesh = local.copy()
    mesh.apply_transform(_matrix(part, offset))
    return mesh


def _broad_overlap(a: trimesh.Trimesh, b: trimesh.Trimesh) -> bool:
    depth = np.minimum(a.bounds[1], b.bounds[1]) - np.maximum(a.bounds[0], b.bounds[0])
    return bool(np.all(depth > 1e-10))


def _intersection_volume(a: trimesh.Trimesh, b: trimesh.Trimesh) -> float:
    result = trimesh.boolean.intersection(
        [a, b], engine="manifold", check_volume=False,
    )
    if result is None:
        return 0.0
    if isinstance(result, trimesh.Scene):
        return float(sum(abs(g.volume) for g in result.geometry.values()))
    return float(abs(result.volume))


def _overlap_record(part_a: dict, part_b: dict, volume: float, **extra) -> dict:
    return {
        "a": part_a["id"], "b": part_b["id"],
        "volume_fen3": round(volume, 9),
        "classification": "material" if volume > MATERIAL_TOL else "numeric-epsilon",
        **extra,
    }


def audit_set(puzuo: int, samples_per_segment: int) -> dict:
    path = ROOT / "viewer" / f"data_puzuo{puzuo}.js"
    data = _payload(path)
    parts = sorted(data["parts"], key=lambda p: (p["step"], p["id"]))
    locals_ = [_local_mesh(part) for part in parts]
    topology = []
    topology_errors = []
    for part, mesh in zip(parts, locals_):
        row = {
            "part": part["id"],
            "watertight": bool(mesh.is_watertight),
            "winding_consistent": bool(mesh.is_winding_consistent),
            "positive_volume": bool(mesh.is_volume and mesh.volume > 0.0),
            "triangles": int(len(mesh.faces)),
            "shells": int(len(mesh.split(only_watertight=False))),
        }
        topology.append(row)
        if not row["watertight"] or not row["winding_consistent"] or \
                not row["positive_volume"] or row["shells"] != 1:
            topology_errors.append(row)

    zero = (0.0, 0.0, 0.0)
    home = [_placed(local, part, zero) for local, part in zip(locals_, parts)]
    parked = [
        _placed(local, part, part["assembly_path"][-1])
        for local, part in zip(locals_, parts)
    ]

    final_broad = 0
    final_boolean = 0
    final_hits: list[dict] = []
    boolean_errors: list[dict] = []
    for i, mesh_a in enumerate(home):
        for j in range(i + 1, len(home)):
            mesh_b = home[j]
            if not _broad_overlap(mesh_a, mesh_b):
                continue
            final_broad += 1
            try:
                volume = _intersection_volume(mesh_a, mesh_b)
                final_boolean += 1
            except Exception as exc:  # an unresolved boolean blocks release
                boolean_errors.append({
                    "stage": "final", "a": parts[i]["id"], "b": parts[j]["id"],
                    "error": f"{type(exc).__name__}: {exc}",
                })
                continue
            if volume > REPORT_FLOOR:
                final_hits.append(_overlap_record(parts[i], parts[j], volume))

    motion_segments = 0
    sampled_states = 0
    motion_broad = 0
    motion_boolean = 0
    motion_hits: list[dict] = []
    # During disassembly, lower-index parts remain seated and higher-index
    # parts are already parked. Reversing these same states is assembly.
    for i, (part, local) in enumerate(zip(parts, locals_)):
        points = part["assembly_path"]
        obstacles = [*home[:i], *parked[i + 1:]]
        obstacle_parts = [*parts[:i], *parts[i + 1:]]
        for segment, (a, b) in enumerate(zip(points, points[1:])):
            motion_segments += 1
            for sample in range(1, samples_per_segment + 1):
                q = sample / (samples_per_segment + 1)
                offset = [a[k] + (b[k] - a[k]) * q for k in range(3)]
                moving = _placed(local, part, offset)
                sampled_states += 1
                for obstacle, other in zip(obstacles, obstacle_parts):
                    if not _broad_overlap(moving, obstacle):
                        continue
                    motion_broad += 1
                    try:
                        volume = _intersection_volume(moving, obstacle)
                        motion_boolean += 1
                    except Exception as exc:
                        boolean_errors.append({
                            "stage": "motion", "moving": part["id"],
                            "other": other["id"], "segment": segment,
                            "sample_fraction": round(q, 6),
                            "error": f"{type(exc).__name__}: {exc}",
                        })
                        continue
                    if volume > REPORT_FLOOR:
                        motion_hits.append(_overlap_record(
                            part, other, volume, segment=segment,
                            sample_fraction=round(q, 6),
                        ))

    material_hits = [
        row for row in [*final_hits, *motion_hits]
        if row["volume_fen3"] > MATERIAL_TOL
    ]
    max_final = max((row["volume_fen3"] for row in final_hits), default=0.0)
    max_motion = max((row["volume_fen3"] for row in motion_hits), default=0.0)
    return {
        "puzuo": puzuo,
        "payload": str(path.relative_to(ROOT)).replace("\\", "/"),
        "parts": len(parts),
        "topology": {
            "watertight_parts": len(parts) - len(topology_errors),
            "winding_consistent_parts": sum(row["winding_consistent"] for row in topology),
            "positive_volume_parts": sum(row["positive_volume"] for row in topology),
            "single_solid_parts": sum(row["shells"] == 1 for row in topology),
            "parts": topology,
            "errors": topology_errors,
        },
        "final": {
            "pairs": len(parts) * (len(parts) - 1) // 2,
            "broad_phase_candidates": final_broad,
            "boolean_pairs": final_boolean,
            "reported_epsilon_hits": final_hits,
            "max_overlap_fen3": max_final,
        },
        "motion": {
            "segments": motion_segments,
            "samples_per_segment": samples_per_segment,
            "sampled_interior_states": sampled_states,
            "broad_phase_candidates": motion_broad,
            "boolean_pairs": motion_boolean,
            "reported_epsilon_hits": motion_hits,
            "max_overlap_fen3": max_motion,
        },
        "boolean_errors": boolean_errors,
        "material_overlap_errors": material_hits,
        "ok": not topology_errors and not boolean_errors and not material_hits,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the checked JSON artifact")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--samples-per-segment", type=int, default=10)
    parser.add_argument("--sets", type=int, nargs="*", default=[4, 5, 6, 7, 8])
    args = parser.parse_args()
    if args.samples_per_segment < 1:
        parser.error("--samples-per-segment must be positive")

    sets = [audit_set(n, args.samples_per_segment) for n in args.sets]
    total_parts = sum(row["parts"] for row in sets)
    total_pairs = sum(row["final"]["pairs"] for row in sets)
    total_segments = sum(row["motion"]["segments"] for row in sets)
    total_states = sum(row["motion"]["sampled_interior_states"] for row in sets)
    all_final_hits = [hit for row in sets for hit in row["final"]["reported_epsilon_hits"]]
    all_motion_hits = [hit for row in sets for hit in row["motion"]["reported_epsilon_hits"]]
    report = {
        "schema": "dougong.render-mesh-audit.v2",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "method": {
            "input": "exact triangulated viewer payload meshes",
            "topology": (
                "per-part single connected shell, positive volume, watertight "
                "boundary and consistent winding"
            ),
            "final": "AABB broad phase followed by Manifold exact CSG intersection",
            "motion": (
                "ten evenly spaced interior samples per exported path segment; "
                "independent renderer regression cross-check, not the continuous proof"
            ),
            "continuous_authority": (
                "dougong.verify continuous swept bounds plus dynamic SAT on analytic primitives"
            ),
        },
        "versions": {
            "python": sys.version.split()[0],
            "trimesh": trimesh.__version__,
            "manifold3d": "3.1.1",
        },
        "thresholds": {
            "material_overlap_fen3": MATERIAL_TOL,
            "reported_numeric_epsilon_floor_fen3": REPORT_FLOOR,
        },
        "sets": sets,
        "totals": {
            "parts": total_parts,
            "final_pairs": total_pairs,
            "motion_segments": total_segments,
            "sampled_interior_states": total_states,
            "max_final_overlap_fen3": max(
                (hit["volume_fen3"] for hit in all_final_hits), default=0.0),
            "max_motion_overlap_fen3": max(
                (hit["volume_fen3"] for hit in all_motion_hits), default=0.0),
            "topology_errors": sum(len(row["topology"]["errors"]) for row in sets),
            "boolean_errors": sum(len(row["boolean_errors"]) for row in sets),
            "material_overlap_errors": sum(len(row["material_overlap_errors"]) for row in sets),
        },
        "ok": all(row["ok"] for row in sets),
    }

    for row in sets:
        print(
            f"{row['puzuo']}-puzuo: {row['parts']} watertight parts | "
            f"{row['final']['pairs']} final pairs, max {row['final']['max_overlap_fen3']:.6g} fen^3 | "
            f"{row['motion']['segments']} segments / {row['motion']['sampled_interior_states']} states, "
            f"max {row['motion']['max_overlap_fen3']:.6g} fen^3 | "
            f"{'PASS' if row['ok'] else 'FAIL'}"
        )
    print(
        f"TOTAL: {total_pairs} final pairs; {total_segments} segments / {total_states} sampled states; "
        f"{report['totals']['material_overlap_errors']} material errors"
    )
    if args.write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {args.output}")
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
