"""Full physical-integrity report for every canonical bracket set:
final-fit interpenetration, disassembly path collisions, support contacts.

Usage (from project root):  python scripts/verify_report.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import build_preset
from dougong.verify import contacts, verify, verify_paths


def main() -> None:
    ok = True
    for n in (4, 5, 6, 7, 8):
        bs = build_preset(n)
        clips = verify(bs)
        paths = verify_paths(bs, spacing=6.0)
        rep = contacts(bs)
        floating = [pid for pid, lst in rep.items()
                    if not lst and not pid.endswith("ludou")]
        status = []
        status.append("fit CLEAN" if not clips else f"fit {len(clips)} CLIPS")
        status.append("paths CLEAN" if not paths else f"paths {len(paths)} ISSUES")
        status.append("supported" if not floating else f"FLOATING {floating}")
        print(f"{bs.name}: {len(bs.parts)} parts — {' | '.join(status)}")
        for a, b, v in clips[:10]:
            ok = False
            print(f"    fit: {a} × {b}  {v} fen³")
        for a, b, d, v in paths[:10]:
            ok = False
            print(f"    path: {a} × {b}  at {d} fen  {v} fen³")
        if floating:
            ok = False
    print("\nall bracket sets physically consistent"
          if ok else "\nISSUES FOUND")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
