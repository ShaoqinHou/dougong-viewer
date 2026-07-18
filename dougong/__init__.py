"""Procedural Song-dynasty dougong (斗拱) component system.

Implements the Yingzao Fashi (营造法式, 1103 CE) cai-fen 材分 modular
system: every bracket-set part is a named, typed, parametrically
generated object with real proportions and an explicit assembly position.
"""

__version__ = "0.1.0"

from . import component, mesh, units  # noqa: F401
