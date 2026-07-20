"""Local dev server for the dougong viewer + parametric build API.

Serves the project root statically (same as `python -m http.server`, so
/viewer/index.html works) and adds a small JSON API:

    GET /api/health                     -> {"ok": true, ...}
    GET /api/build?<params>             -> build + verify a bracket set

/api/build query params (all optional; defaults = the 五铺作 preset):

    miao         杪 (华栱) outer jumps, int 0..2          (default 1)
    ang          下昂 outer jumps, int 0..3               (default 1)
    runs         per-jump spacing, comma list of fen      (default 30 per jump)
                 e.g. "30,26,26" — one entry per jump (杪+昂)
    inner_runs   per-inner-jump spacing, comma list of fen (preset default)
    jixin        closed release inventory requires 计心=1 (default 1)
    slope        昂 slope (rise/run)                      (default 3/8 = 0.375)
    grade        材等 cai grade, int 1..8                 (default 3)
    fang_length  longitudinal 方 length in fen            (default 150)
    allow_illegal=1   load a physical-audit failure for diagnosis (red state)

Total jumps (杪+昂) must be 1..5 (铺作 4..8).

Responses, always JSON:

- 200 {"ok": true,  "payload": <viewer payload>, "report": {...}, "errors": []}
      payload.meta matches the static datasets (name, puzuo, jumps, miao, ang,
      inner_jumps, jixin, grade, about, support_edges, parts_by_type, ...).
- 200 {"ok": false, "payload": null, "report": {...}, "errors": [...]}
      strict mode and the set fails physical verification (fit / disassembly
      paths / support contacts). The report carries per-rule failures.
- 400 {"ok": false, "error": "...", "violations": [...]}
      parameter validation failed — nothing was built.

Usage (from project root):

    python tools/serve.py [port]        # default port 8017
"""
from __future__ import annotations

import json
import math
import sys
import traceback
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dougong.assembly import PuzuoParams, build_puzuo            # noqa: E402
from dougong.components.ang import IDEAL_SLOPE                   # noqa: E402
from dougong.export.jsonview import assembly_payload             # noqa: E402
from dougong.verify import audit, support_edges  # noqa: E402

DEFAULT_PORT = 8017


# --------------------------------------------------------------------------
# Parameter parsing / validation — every problem lands in `violations` and
# nothing is built, so bad input can never crash the server.
# --------------------------------------------------------------------------

def _one(qs: dict, key: str) -> str | None:
    vals = qs.get(key)
    return vals[0] if vals else None


def _parse_int(qs, key, lo, hi, violations, label):
    raw = _one(qs, key)
    if raw is None or raw == "":
        return None
    try:
        v = int(raw)
    except ValueError:
        violations.append(f"{label} ({key}) must be an integer, got {raw!r}")
        return None
    if not lo <= v <= hi:
        violations.append(f"{label} ({key}) must be {lo}..{hi}, got {v}")
        return None
    return v


def _parse_float(qs, key, lo, hi, violations, label, lo_open=False):
    raw = _one(qs, key)
    if raw is None or raw == "":
        return None
    try:
        v = float(raw)
    except ValueError:
        violations.append(f"{label} ({key}) must be a number, got {raw!r}")
        return None
    bad = not math.isfinite(v) or ((v <= lo or v > hi) if lo_open else
                                   (v < lo or v > hi))
    if bad:
        rng = f"({lo}, {hi}]" if lo_open else f"[{lo}, {hi}]"
        violations.append(f"{label} ({key}) must be in {rng}, got {v}")
        return None
    return v


def parse_params(qs: dict) -> tuple[PuzuoParams | None, list[str]]:
    """Query dict -> (PuzuoParams, violations). Params is None on any error."""
    violations: list[str] = []
    miao = _parse_int(qs, "miao", 0, 2, violations, "杪 hua-gong jumps")
    ang = _parse_int(qs, "ang", 0, 3, violations, "昂 ang count")
    grade = _parse_int(qs, "grade", 1, 8, violations, "材等 cai grade")
    slope = _parse_float(qs, "slope", 0.0, 1.0, violations,
                         "昂 slope", lo_open=True)
    fang_length = _parse_float(qs, "fang_length", 0.0, 1000.0, violations,
                               "方 length fang_length", lo_open=True)

    jixin = True
    raw_jx = _one(qs, "jixin")
    if raw_jx not in (None, ""):
        if raw_jx in ("1", "0"):
            jixin = raw_jx == "1"
        else:
            violations.append(f"计心 jixin must be 1 (计心) or 0 (偷心), got {raw_jx!r}")

    miao = 1 if miao is None and "miao" not in qs else miao
    ang = 1 if ang is None and "ang" not in qs else ang
    jumps = (miao or 0) + (ang or 0)
    if not violations and not 1 <= jumps <= 5:
        violations.append(
            f"total jumps (杪+昂 miao+ang) must be 1..5 (铺作 4..8), got {jumps}")

    def parse_runs(key, expected, label):
        raw = _one(qs, key)
        if raw in (None, ""):
            return None
        try:
            values = [float(s) for s in raw.split(",")]
        except ValueError:
            violations.append(
                f"{label} ({key}) must be a comma-separated list of numbers, got {raw!r}")
            return None
        if any(not math.isfinite(value) or value <= 0 or value > 30
               for value in values):
            violations.append(
                f"{label} ({key}) entries must be in (0, 30] fen, got {raw!r}")
        elif expected is not None and len(values) != expected:
            violations.append(
                f"{label} ({key}) needs {expected} entries, got "
                f"{len(values)} in {raw!r}")
        return values

    runs = parse_runs("runs", jumps if 1 <= jumps <= 5 else None,
                      "outer jump runs")
    canonical_inner = {4: 1, 5: 2, 6: 2, 7: 3, 8: 4}.get(jumps + 3)
    inner_runs = parse_runs("inner_runs", canonical_inner, "inner jump runs")

    if violations:
        return None, violations
    kwargs: dict = {"miao": miao, "ang": ang, "jixin": jixin}
    if runs is not None:
        kwargs["runs"] = runs
    if inner_runs is not None:
        kwargs["inner_runs"] = inner_runs
    if slope is not None:
        kwargs["ang_slope"] = slope
    if grade is not None:
        kwargs["grade"] = grade
    if fang_length is not None:
        kwargs["fang_length"] = fang_length
    try:
        return PuzuoParams(**kwargs), []
    except ValueError as e:                     # core-side constraint
        return None, [str(e)]


# --------------------------------------------------------------------------
# Build + strict audit (the same proof used by release exports)
# --------------------------------------------------------------------------

def make_about(p: PuzuoParams) -> str:
    jj = "计心造（逐跳安横栱）" if p.jixin else "偷心造（逐跳上不安横栱，外观疏朗）"
    return (f"{p.type_name}：出{p.jumps}跳（杪{p.miao}、昂{p.ang}），{jj}。"
            f"铺作数 = 出跳数 + 3 = {p.puzuo}。昂斜率 {p.ang_slope:.4g}"
            f"（理想 3/11≈{IDEAL_SLOPE:.4g}），{p.grade}等材，"
            f"方长 {p.fang_length:g} 分。由 API 参数生成 · generated parametrically.")


def build_and_verify(params: PuzuoParams) -> dict:
    bs = build_puzuo(params)
    strict = audit(bs)
    report = strict.to_dict()
    errors = [issue.message for issue in strict.errors]

    meta = bs.meta()              # name/puzuo/jumps/.../parts_by_type
    meta["about"] = make_about(params)
    meta["support_edges"] = support_edges(bs)
    meta["verification"] = {
        "status": "strict-pass" if strict.ok else "strict-fail",
        "ok": strict.ok,
        "errors": len(strict.errors),
        "warnings": len(strict.warnings),
        "joints": len(strict.joints),
        "motion_paths": strict.proof.get("motion_paths_checked", 0),
        "motion_segments": strict.proof.get("motion_segments_checked", 0),
        "solid_pairs": strict.proof.get("solid_pairs_checked", 0),
        "scope": strict.inventory.get("scope", params.placement),
        "proof": strict.proof,
    }
    payload = assembly_payload(bs.parts, meta=meta, audit=strict)
    return {"payload": payload, "report": report, "errors": errors}


# --------------------------------------------------------------------------
# HTTP handler
# --------------------------------------------------------------------------

class Handler(SimpleHTTPRequestHandler):
    """Static files from the project root + the JSON API."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    # -- helpers -------------------------------------------------------------
    def _send_json(self, obj: dict, status: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # -- routing ---------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json({"ok": True, "service": "dougong-build",
                             "ideal_slope": IDEAL_SLOPE})
            return
        if path == "/api/build":
            self._handle_build()
            return
        if path.startswith("/api/"):
            self._send_json({"ok": False, "error": f"unknown endpoint {path}"},
                            status=404)
            return
        super().do_GET()

    def _handle_build(self) -> None:
        try:
            qs = parse_qs(urlparse(self.path).query)
            allow_illegal = _one(qs, "allow_illegal") in ("1", "true", "yes")
            params, violations = parse_params(qs)
            if violations:
                self._send_json(
                    {"ok": False,
                     "error": "invalid parameters 参数错误: " + "; ".join(violations),
                     "violations": violations},
                    status=400)
                return
            result = build_and_verify(params)
            if result["errors"] and not allow_illegal:
                # Strict mode: buildable, but one or more evidence/solid/
                # contact/inventory/continuous-motion contracts failed.
                self._send_json({"ok": False, "payload": None,
                                 "report": result["report"],
                                 "errors": result["errors"],
                                 "unsafe": False})
                return
            unsafe_loaded = bool(result["errors"])
            result["payload"]["meta"]["unsafe_loaded"] = unsafe_loaded
            self._send_json({"ok": True, "payload": result["payload"],
                             "report": result["report"],
                             "errors": result["errors"],
                             "unsafe": unsafe_loaded})
        except Exception as e:  # never crash on bad input — 400 + JSON
            traceback.print_exc()
            self._send_json({"ok": False,
                             "error": f"build failed 生成失败: {e}",
                             "violations": [str(e)]},
                            status=400)

    def log_message(self, fmt, *args):  # quieter logs: errors only
        if args and isinstance(args[1], str) and args[1].startswith(("4", "5")):
            super().log_message(fmt, *args)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"dougong dev server: http://127.0.0.1:{port}/viewer/index.html")
    print(f"build API:          http://127.0.0.1:{port}/api/build?miao=1&ang=1")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
