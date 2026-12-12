"""Move a part along a path or around an axis and report clearance/collisions (Step 5).

    python sweep_check.py translate --moving lid.stl --fixed box.stl [...] \
        --direction 0 0 -1 --distance 30 --step 0.5 --out insert_lid.json
    python sweep_check.py rotate --moving arm.stl --fixed frame.stl [...] \
        --axis-point 0 -69 216 --axis-dir 1 0 0 --from 0 --to -90 --step 2 --out sweep_arm.json

translate: the part starts `distance` mm back along -direction and moves to its current
           (assembled) position. rotate: the part turns from --from to --to degrees about the
           axis (right-hand rule), starting from its current position = 0°.
Per step: overlap volume with each fixed part (exact, manifold3d) and the minimum clearance
(negative = interference depth, from surface samples). The summary gives the first contact
(refined by bisection), free intervals and the tightest pass. Claude decides which contacts
are intended (snap-fits, stops, latches) — the script only measures.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))  # works under python -I too

import argparse
import math
from pathlib import Path

import numpy as np
import trimesh

from stl_load import load_mesh, to_manifold, write_json, _bbox_overlap

OVERLAP_EPS = 1e-3   # mm³ below which an overlap is treated as touching
N_SAMPLES = 4000


class Sweep:
    def __init__(self, moving: trimesh.Trimesh, fixed: dict[str, trimesh.Trimesh]):
        self.moving = moving
        self.mm = to_manifold(moving)
        if self.mm is None:
            raise SystemExit("moving part is not a closed solid — fix the mesh first")
        self.fixed = fixed
        self.fm = {k: to_manifold(v) for k, v in fixed.items()}
        self.q = {k: trimesh.proximity.ProximityQuery(v) for k, v in fixed.items()}
        self.pts, _ = trimesh.sample.sample_surface_even(moving, N_SAMPLES)

    def at(self, T: np.ndarray) -> dict:
        pts = trimesh.transform_points(self.pts, T)
        # transform all 8 bbox corners (2 corners underestimate the box after rotation)
        corners = trimesh.transform_points(trimesh.bounds.corners(self.moving.bounds), T)
        bounds = np.array([corners.min(axis=0), corners.max(axis=0)])
        res = {"overlap_mm3": {}, "min_clearance": None, "closest_part": None}
        best = math.inf
        m_t = self.mm.transform(T[:3, :].tolist())
        for name, mesh in self.fixed.items():
            if not _bbox_overlap(bounds, mesh.bounds, pad=2.0):
                continue
            fm = self.fm[name]
            if fm is not None:
                v = float((m_t ^ fm).volume())
                if v > OVERLAP_EPS:
                    res["overlap_mm3"][name] = round(v, 3)
            near = np.all((pts >= mesh.bounds[0] - 2) & (pts <= mesh.bounds[1] + 2), axis=1)
            if not near.any():
                continue
            p = pts[near]
            _, d, _ = self.q[name].on_surface(p)
            if mesh.is_watertight:
                d = np.where(mesh.contains(p), -d, d)
            dmin = float(d.min())
            if dmin < best:
                best, res["closest_part"] = dmin, name
        if best < math.inf:
            res["min_clearance"] = round(best, 3)
        return res


def _collides(r: dict) -> bool:
    return bool(r["overlap_mm3"])


def _run(sweep: Sweep, values: list[float], make_T, unit: str, tol: float) -> dict:
    steps = []
    for v in values:
        r = sweep.at(make_T(v))
        r[unit] = round(v, 4)
        steps.append(r)
    # first contact, refined by bisection between the last free and first colliding step
    first = None
    for a, b in zip(steps, steps[1:]):
        if not _collides(a) and _collides(b):
            lo, hi = a[unit], b[unit]
            while abs(hi - lo) > tol:
                mid = (lo + hi) / 2
                if _collides(sweep.at(make_T(mid))):
                    hi = mid
                else:
                    lo = mid
            first = {unit: round(hi, 3), "with": list(b["overlap_mm3"])}
            break
    if first is None and steps and _collides(steps[0]):
        first = {unit: steps[0][unit], "with": list(steps[0]["overlap_mm3"]),
                 "note": "already colliding at the start"}
    # free / colliding intervals
    intervals, cur = [], None
    for s in steps:
        state = "collision" if _collides(s) else "free"
        if cur is None or cur["state"] != state:
            cur = {"state": state, "from": s[unit], "to": s[unit]}
            intervals.append(cur)
        else:
            cur["to"] = s[unit]
    free = [s for s in steps if not _collides(s) and s["min_clearance"] is not None]
    tight = min(free, key=lambda s: s["min_clearance"]) if free else None
    worst = max(steps, key=lambda s: sum(s["overlap_mm3"].values()) if s["overlap_mm3"] else 0)
    return {
        "first_contact": first,
        "intervals": intervals,
        "tightest_free_pass": ({unit: tight[unit], "clearance": tight["min_clearance"],
                                "with": tight["closest_part"]} if tight else None),
        "max_overlap": ({unit: worst[unit], "overlap_mm3": worst["overlap_mm3"],
                         "interference_depth_mm": (-worst["min_clearance"]
                                                   if worst["min_clearance"] and worst["min_clearance"] < 0 else None)}
                        if worst["overlap_mm3"] else None),
        "steps": steps,
    }


def _load_fixed(files):
    return {Path(f).stem: load_mesh(f) for f in files}


def cmd_translate(args):
    sw = Sweep(load_mesh(args.moving), _load_fixed(args.fixed))
    d = np.array(args.direction, float)
    d /= np.linalg.norm(d)
    n = int(math.ceil(args.distance / args.step))
    values = [args.distance - k * args.step for k in range(n)] + [0.0]

    def make_T(s):  # s = remaining distance to final position
        T = np.eye(4)
        T[:3, 3] = -d * s
        return T

    res = _run(sw, values, make_T, "remaining_mm", tol=0.05)
    res["setup"] = {"moving": Path(args.moving).name, "fixed": list(sw.fixed),
                    "direction": d.round(4).tolist(), "distance": args.distance, "step": args.step}
    write_json(res, args.out)


def cmd_rotate(args):
    sw = Sweep(load_mesh(args.moving), _load_fixed(args.fixed))
    axis = np.array(args.axis_dir, float)
    axis /= np.linalg.norm(axis)
    pt = np.array(args.axis_point, float)
    n = int(math.ceil(abs(args.to - args.frm) / args.step))
    sgn = 1 if args.to >= args.frm else -1
    values = [args.frm + sgn * k * args.step for k in range(n)] + [args.to]

    def make_T(deg):
        return trimesh.transformations.rotation_matrix(math.radians(deg), axis, pt)

    res = _run(sw, values, make_T, "angle_deg", tol=0.1)
    res["setup"] = {"moving": Path(args.moving).name, "fixed": list(sw.fixed),
                    "axis_point": pt.tolist(), "axis_dir": axis.round(4).tolist(),
                    "from": args.frm, "to": args.to, "step": args.step}
    write_json(res, args.out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("translate")
    t.add_argument("--moving", required=True); t.add_argument("--fixed", nargs="+", required=True)
    t.add_argument("--direction", type=float, nargs=3, required=True)
    t.add_argument("--distance", type=float, required=True); t.add_argument("--step", type=float, default=0.5)
    t.add_argument("--out")
    r = sub.add_parser("rotate")
    r.add_argument("--moving", required=True); r.add_argument("--fixed", nargs="+", required=True)
    r.add_argument("--axis-point", type=float, nargs=3, required=True)
    r.add_argument("--axis-dir", type=float, nargs=3, required=True)
    r.add_argument("--from", dest="frm", type=float, default=0.0); r.add_argument("--to", type=float, required=True)
    r.add_argument("--step", type=float, default=2.0); r.add_argument("--out")
    args = ap.parse_args(argv)
    {"translate": cmd_translate, "rotate": cmd_rotate}[args.cmd](args)


if __name__ == "__main__":
    main()
