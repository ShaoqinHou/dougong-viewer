"""Release audit for all canonical external-intermediate Song bracket sets.

The command exits non-zero for *any* solid overlap, undeclared or insufficient
contact, unsupported member, inventory mismatch, unresolved historical rule,
or continuously detected motion-path collision.

Usage:  python scripts/verify_report.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import build_preset
from dougong.verify import audit


def main() -> None:
    failed = False
    for n in range(4, 9):
        bracket_set = build_preset(n)
        report = audit(bracket_set)
        proof = report.proof
        print(
            f"{n}-puzuo: {len(bracket_set.parts)} parts | "
            f"{len(report.joints)} joints | "
            f"{proof.get('solid_pairs_checked', 0)} solid pairs | "
            f"{proof.get('motion_paths_checked', 0)} paths / "
            f"{proof.get('motion_segments_checked', 0)} segments | "
            f"{len(report.errors)} errors / {len(report.warnings)} warnings"
        )
        if not report.ok or report.warnings:
            failed = True
            for issue in report.issues[:30]:
                print(f"    {issue.severity}: {issue.code}: {issue.message}")
    print("\nSTRICT RELEASE AUDIT PASSED" if not failed else
          "\nSTRICT RELEASE AUDIT FAILED")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
