"""Canonical boundary-representation meshes for rendering and interchange.

The dependency-free generator intentionally keeps every convex cell used by
the exact analytic verifier.  Concatenating those closed cells, however,
leaves coplanar/internal faces and overlapping shells in a renderer.  This
module performs the missing CSG union and enforces the physical invariant for
one component instance: exactly one positive-volume, consistently wound,
watertight solid.

``trimesh`` and ``manifold3d`` are release/runtime dependencies for mesh
serialization (see ``requirements-audit.txt``); the parametric core and its
analytic proof remain dependency-free.
"""
from __future__ import annotations

from functools import lru_cache

from .mesh import Mesh


class SolidMeshError(RuntimeError):
    """A generated component could not be certified as one render solid."""


def _triangles(faces: tuple[tuple[int, ...], ...]) -> tuple[tuple[int, int, int], ...]:
    return tuple(
        (face[0], face[k], face[k + 1])
        for face in faces
        for k in range(1, len(face) - 1)
    )


def _union_pairwise(shells, *, reverse: bool = False):
    import trimesh

    queue = list(reversed(shells)) if reverse else list(shells)
    result = queue[0]
    for shell in queue[1:]:
        result = trimesh.boolean.union(
            [result, shell], engine="manifold", check_volume=False,
        )
    return result


def _union_balanced(shells):
    import trimesh

    queue = list(shells)
    while len(queue) > 1:
        next_queue = []
        for index in range(0, len(queue), 2):
            if index + 1 == len(queue):
                next_queue.append(queue[index])
            else:
                next_queue.append(trimesh.boolean.union(
                    [queue[index], queue[index + 1]],
                    engine="manifold", check_volume=False,
                ))
        queue = next_queue
    return queue[0]


def _validated_component(result, name: str):
    """Return the sole material component, ignoring zero-volume CSG dust."""

    import trimesh

    if result is None or isinstance(result, trimesh.Scene):
        return None, "Boolean union did not return one triangle mesh"
    result.process(validate=True)
    # Manifold's float boundary can emit closed, coplanar zero-volume tetrahedra
    # at exact multi-cell tangencies.  They are not material and are removed;
    # every positive-volume island remains a hard failure.
    components = [
        component
        for component in result.split(only_watertight=False)
        if abs(float(component.volume)) > 1e-7
    ]
    if len(components) != 1:
        volumes = [round(abs(float(component.volume)), 9)
                   for component in components]
        return None, f"{len(components)} positive-volume islands {volumes}"
    solid = components[0]
    # ``result`` was already processed before it was split.  Processing the
    # extracted component a second time re-runs Trimesh's vertex weld; on a
    # fitted oblique dou edge it can merge two distinct boundary vertices only
    # ~3e-8 fen apart, collapse the intervening face, and manufacture a hole in
    # an otherwise watertight Manifold result.  Keep the certified component's
    # boundary exactly as returned by the first validation pass.
    if not solid.is_watertight:
        return None, "boundary is not watertight"
    if not solid.is_winding_consistent:
        return None, "face winding is inconsistent"
    if not solid.is_volume or float(solid.volume) <= 0.0:
        return None, "boundary does not define one outward positive volume"
    if len(solid.split(only_watertight=False)) != 1:
        return None, "boundary contains more than one connected shell"
    solid.remove_unreferenced_vertices()
    return solid, None


@lru_cache(maxsize=1024)
def _canonical_data(
    name: str,
    vertices: tuple[tuple[float, float, float], ...],
    faces: tuple[tuple[int, ...], ...],
) -> tuple[tuple[tuple[float, float, float], ...],
           tuple[tuple[int, int, int], ...]]:
    try:
        import numpy as np
        import trimesh
    except ImportError as exc:  # pragma: no cover - bare environment guard
        raise SolidMeshError(
            "canonical mesh dependencies are missing; run "
            "`pip install -r requirements-audit.txt`"
        ) from exc

    raw = trimesh.Trimesh(
        vertices=np.asarray(vertices, dtype=np.float64),
        faces=np.asarray(_triangles(faces), dtype=np.int64),
        process=False,
        validate=False,
    )
    shells = list(raw.split(only_watertight=False))
    if not shells:
        raise SolidMeshError(f"{name}: component generated no closed cells")
    bad_inputs = [index for index, shell in enumerate(shells)
                  if not shell.is_volume]
    if bad_inputs:
        raise SolidMeshError(
            f"{name}: analytic cells are not closed positive volumes: {bad_inputs}"
        )

    # Exact tangencies can be sensitive to CSG tree order.  Try a short,
    # deterministic strategy list and accept only a fully certified result.
    # Failure is never downgraded to the original shell soup.
    strategies = (
        ("pairwise", lambda: _union_pairwise(shells)),
        ("batch", lambda: trimesh.boolean.union(
            shells, engine="manifold", check_volume=False)),
        ("balanced", lambda: _union_balanced(shells)),
        ("pairwise-reverse", lambda: _union_pairwise(shells, reverse=True)),
    )
    failures: list[str] = []
    solid = None
    for label, operation in strategies:
        try:
            candidate, error = _validated_component(operation(), name)
        except Exception as exc:  # pragma: no cover - retained in diagnostic
            failures.append(f"{label}: {type(exc).__name__}: {exc}")
            continue
        if candidate is not None:
            solid = candidate
            break
        failures.append(f"{label}: {error}")
    if solid is None:
        raise SolidMeshError(f"{name}: canonical solid failed; " + "; ".join(failures))

    raw_bounds = raw.bounds
    if np.max(np.abs(solid.bounds - raw_bounds)) > 1e-4:
        raise SolidMeshError(
            f"{name}: Boolean boundary changed component extents "
            f"from {raw_bounds.tolist()} to {solid.bounds.tolist()}"
        )
    out_vertices = tuple(tuple(float(value) for value in row)
                         for row in solid.vertices)
    out_faces = tuple(tuple(int(value) for value in row) for row in solid.faces)
    return out_vertices, out_faces


def canonical_mesh(mesh: Mesh) -> Mesh:
    """Compile one analytic component mesh into a certified render solid."""

    vertices = tuple(tuple(float(value) for value in row) for row in mesh.vertices)
    faces = tuple(tuple(int(value) for value in row) for row in mesh.faces)
    out_vertices, out_faces = _canonical_data(mesh.name, vertices, faces)
    return Mesh(name=mesh.name, vertices=list(out_vertices), faces=list(out_faces))
