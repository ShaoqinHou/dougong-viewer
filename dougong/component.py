"""Component model: every dougong part is a first-class object.

A Component is a parametric part *type* (e.g. 栌斗 ludou). Its `dims_fen`
holds the Yingzao Fashi dimensions (in fen 分) that drive `build()`.

A PartInstance is one placed occurrence of a Component inside a bracket
set: it carries identity (unique id, name), the assembly order step, the
local->assembly transform, and the real disassembly direction used by the
explode/reassemble API.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import EvidenceGrade, MotionKind
from .mesh import Mesh, Transform, Vec, UP


@dataclass
class Component:
    """A parametric dougong component type.

    Subclasses implement `_build()` returning the part mesh in local
    coordinates (length along +X, width +Y, height +Z; see mesh.py).
    """

    type_name: str          # e.g. "ludou"
    hanzi: str              # e.g. "栌斗"
    role: str               # structural role, with proportion source
    dims_fen: dict = field(default_factory=dict)   # YZF dimensions in fen
    source_ids: tuple[str, ...] = ()
    evidence: EvidenceGrade = "prescribed"
    limitations: tuple[str, ...] = ()
    # Juan 17 sometimes counts one worked timber that is installed as two
    # physical pieces (the split two-ended shuaitou).  Inventory identity is
    # therefore explicit instead of being guessed from the render type.
    inventory_type: str | None = None
    inventory_units: float = 1.0

    @property
    def display_name(self) -> str:
        return f"{self.hanzi} {self.type_name}"

    @property
    def inventory_key(self) -> str:
        return self.inventory_type or self.type_name

    def build(self) -> Mesh:
        """Final part mesh in local coordinates: subclass geometry, with
        face winding unified outward (see Mesh.unify_winding).  This is the
        single choke point every consumer goes through — viewer payloads,
        OBJ export, verify — so all of them get consistent solids."""
        mesh = self._build()
        mesh.unify_winding()
        return mesh

    def _build(self) -> Mesh:
        raise NotImplementedError


@dataclass
class PartInstance:
    """A placed component occurrence inside a bracket-set assembly."""

    component: Component
    instance_id: str            # unique in assembly, e.g. "step00_ludou"
    step: int                   # assembly order: 0 = installed first
    transform: Transform        # local -> assembly space
    explode_dir: Vec = UP       # real disassembly direction (assembly space)
    note: str = ""
    clearance: float = 0.0      # half-lap clearance: lift this far (UP) before
                                # sliding along explode_dir (see explode.py)
    motion_kind: MotionKind = "lift"
    # Relative disassembly waypoints.  (0,0,0) is the final seated transform;
    # the last point is the fully exploded parking transform.  The same path
    # in reverse is the assembly motion.
    assembly_path: tuple[Vec, ...] = ((0.0, 0.0, 0.0),)

    @property
    def name(self) -> str:
        return self.component.display_name

    def mesh(self) -> Mesh:
        return self.component.build().transformed(self.transform)
