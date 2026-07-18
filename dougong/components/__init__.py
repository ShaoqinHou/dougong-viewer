"""Component library: every dougong part type, registered by name.

The registry (`TYPES`) is the extension point for the future palace
generator: new architectural component families (columns, beams, roof)
register themselves the same way.
"""
from __future__ import annotations

from .ang import ANG_TYPES
from .dou import DOU_TYPES
from .fang import FANG_TYPES
from .gong import GONG_TYPES
from .joinery import JOINERY_TYPES

TYPES = {**DOU_TYPES, **GONG_TYPES, **FANG_TYPES, **ANG_TYPES, **JOINERY_TYPES}


def create(type_name: str, **overrides):
    """Instantiate a registered component type by name."""
    if type_name not in TYPES:
        raise KeyError(f"unknown component type {type_name!r}; have {sorted(TYPES)}")
    comp = TYPES[type_name]()
    for k, v in overrides.items():
        if not hasattr(comp, k):
            raise AttributeError(f"{type_name} has no parameter {k!r}")
        setattr(comp, k, v)
    post = getattr(comp, "__post_init__", None)
    if callable(post):
        post()
    return comp
