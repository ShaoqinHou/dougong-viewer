"""Yingzao Fashi (营造法式, 1103 CE) cai-fen 材分 modular units.

All dougong dimensions in this project are expressed in fen 分:

    1 cai 材 = 15 fen high (广) x 10 fen thick (厚)
    1 qi  栔 = 6 fen high x 4 fen thick
    full cai 足材 = cai + qi = 21 fen high

The absolute size of 1 fen is fixed by the building's grade (deng 等):
1 fen = (grade cai height in cun) / 15.

Ref: Yingzao Fashi juan 4, 材 (`YZF-J4-CAI`) — see
references/REFERENCES.md and references/sources.json.
"""
from __future__ import annotations

from dataclasses import dataclass

CAI_H = 15.0               # fen, cai height (广)
CAI_W = 10.0               # fen, cai thickness (厚)
QI_H = 6.0                 # fen, qi 栔 height
QI_W = 4.0                 # fen, qi 栔 thickness
ZUCAI_H = CAI_H + QI_H     # 足材 full cai = 21 fen

# Conventional display approximation only. It never drives fen geometry,
# fitting, contact measurement or motion verification; REFERENCES.md records
# the modern-conversion uncertainty explicitly.
SONG_CUN_MM = 31.2


@dataclass(frozen=True)
class CaiGrade:
    """One of the eight grades (deng 等) of the cai-fen system."""

    deng: int
    cai_h_cun: float       # 材广 in cun
    cai_w_cun: float       # 材厚 in cun
    usage: str             # building type the grade is meant for

    @property
    def fen_in_cun(self) -> float:
        return self.cai_h_cun / CAI_H

    def to_cun(self, fen: float) -> float:
        """Convert a fen measurement to Song cun for this grade."""
        return fen * self.fen_in_cun

    def to_mm(self, fen: float) -> float:
        return self.to_cun(fen) * SONG_CUN_MM


# 八等材 — YZF juan 4, 材 (YZF-J4-CAI lines 137–153)
GRADES: tuple[CaiGrade, ...] = (
    CaiGrade(1, 9.00, 6.00, "殿身九间至十一间"),
    CaiGrade(2, 8.25, 5.50, "殿身五间至七间"),
    CaiGrade(3, 7.50, 5.00, "殿身三间至殿五间、堂七间"),
    CaiGrade(4, 7.20, 4.80, "殿三间、厅堂五间"),
    CaiGrade(5, 6.60, 4.40, "殿小三间、厅堂大三间"),
    CaiGrade(6, 6.00, 4.00, "亭榭、小厅堂"),
    CaiGrade(7, 5.25, 3.50, "小殿及亭榭"),
    CaiGrade(8, 4.50, 3.00, "殿内藻井、小亭榭铺作"),
)


def grade(deng: int) -> CaiGrade:
    """Look up a cai grade by number (1–8)."""
    if not 1 <= deng <= 8:
        raise ValueError(f"cai grade must be 1..8, got {deng}")
    return GRADES[deng - 1]
