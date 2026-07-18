"""Physical-integrity tests: assembled bracket sets must be clip-free,
disassembly paths collision-free, and every part genuinely supported."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dougong.assembly import PuzuoParams, build_preset, build_puzuo
from dougong.verify import contacts, verify, verify_paths


def test_presets_are_clip_free():
    for n in (4, 5, 6, 7, 8):
        clips = verify(build_preset(n))
        assert clips == [], f"{n}铺作 clips: {clips[:5]}"


def test_touxin_variant_is_clip_free():
    clips = verify(build_puzuo(PuzuoParams(miao=1, ang=1, jixin=False)))
    assert clips == [], f"偷心造 clips: {clips[:5]}"


def test_steep_slope_variant_is_clip_free():
    # measured-examples slope ≈0.3 (ref §4): couplings must still hold
    clips = verify(build_puzuo(PuzuoParams(miao=1, ang=2, ang_slope=0.3)))
    assert clips == [], f"slope 0.3 clips: {clips[:5]}"


def test_disassembly_paths_are_collision_free():
    for n in (4, 5, 7):
        paths = verify_paths(build_preset(n), spacing=6.0)
        assert paths == [], f"{n}铺作 path collisions: {paths[:5]}"


def test_variant_paths_are_collision_free():
    bs = build_puzuo(PuzuoParams(miao=1, ang=1, jixin=False))
    assert verify_paths(bs, spacing=6.0) == []
    bs2 = build_puzuo(PuzuoParams(miao=1, ang=2, ang_slope=0.3))
    assert verify_paths(bs2, spacing=6.0) == []


def test_every_part_is_supported_and_key_seats_have_real_contact():
    bs = build_preset(5)
    rep = contacts(bs)
    floating = [pid for pid, lst in rep.items()
                if not lst and not pid.endswith("ludou")]  # ludou is the base
    assert floating == [], f"unsupported parts: {floating}"
    # the head dou sits on a level seat cut in the ang's back (归平):
    # real face contact, not a line
    ang_id = next(p.instance_id for p in bs.parts
                  if p.component.type_name == "xiaang")
    dou_id = next(p.instance_id for p in bs.parts
                  if p.instance_id.endswith("jiaohudou_o2"))
    area = next(a for oid, a in rep[dou_id] if oid == ang_id)
    assert area >= 100.0, f"head-dou seat contact only {area} fen²"
