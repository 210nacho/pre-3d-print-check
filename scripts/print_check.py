"""Design-level printability checks, orientation candidates and filament estimate.

    python print_check.py scan   part.stl [...] --material PLA --nozzle 0.4 --bed 256 256 256 --out scan.json
    python print_check.py orient part.stl --bed 256 256 256 --out orient_part.json
    python print_check.py weight part.stl [...] --material PLA [--crop x0 y0 z0 x1 y1 z1] --out weight.json

scan    mesh validity, bed fit (any orientation), walls thinner than the nozzle can form,
        tiny pins/holes. Only design problems — supports, infill and brim are slicer work.
orient  scores candidate orientations (resting on each large flat face + the 6 axis-aligned
        ones). It reports numbers only; Claude picks and justifies the orientation.
        Cylinder ids match `fit_check.py locate` when the same files are used.
weight  solid weight (upper bound) of whole parts or of a cropped box (test coupon).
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
from scipy.spatial import cKDTree

from stl_load import load_mesh, validity_report, write_json, to_manifold, manifold_volume
from fit_check import load_parts, find_cylinders

DENSITY = {"PLA": 1.24, "PETG": 1.27, "TPU": 1.21, "ABS": 1.04, "ASA": 1.07, "PA": 1.14}
WALL_LIMITS = {"TPU": (0.6, 0.8)}          # (error below, warning below), mm
DEFAULT_WALL = (0.8, 1.0)                    # PLA / PETG and others, 0.4 nozzle
SUPPORT_ANGLE = 45.0                         # degrees from vertical
SMALL_THIN_AREA = 15.0                       # mm²: thin regions smaller than this are WARNING, not ERROR


# ---------------------------------------------------------------- scan

def bed_fit(mesh: trimesh.Trimesh, bed) -> dict:
    """Does the part fit the bed in some orientation? Uses the minimum oriented box."""
    if bed is None:
        return {"checked": False}
    obb = np.sort(mesh.bounding_box_oriented.primitive.extents)[::-1]
    bx, by, bz = bed
    best = None
    for h_idx in range(3):                      # which OBB side stands vertical
        h = obb[h_idx]
        a, b = [obb[k] for k in range(3) if k != h_idx]
        if h > bz:
            continue
        for deg in range(0, 91):                # rotate footprint on the bed
            t = math.radians(deg)
            w = a * math.cos(t) + b * math.sin(t)
            d = a * math.sin(t) + b * math.cos(t)
            margin = min(bx - w, by - d)
            if margin < 0:
                continue
            # prefer the lowest standing height, then axis-aligned placement, then XY margin
            diagonal = deg not in (0, 90)
            key = (round(h, 2), diagonal, -margin)
            if best is None or key < best["_key"]:
                best = {"_key": key, "height_mm": round(h, 2), "footprint_rotation_deg": deg,
                        "xy_margin_mm": round(margin, 2), "diagonal_only": diagonal}
    if best:
        best.pop("_key")
        if best["diagonal_only"]:
            best["note"] = "fits only rotated on the bed — keep margin for brim/skirt"
        elif best["xy_margin_mm"] < 5:
            best["note"] = "less than 5 mm margin to the bed edge"
    return {"checked": True, "fits": best is not None, "best": best,
            "oriented_extents": np.round(obb, 2).tolist(), "bed": list(bed)}


def thin_walls(mesh: trimesh.Trimesh, err: float, warn: float, max_rays: int = 4000) -> list[dict]:
    """Local thickness by casting rays inward from sampled surface points.
    ~4000 rays is enough to find thin regions of meaningful area (≥ 2 mm²) on desktop parts."""
    if not mesh.is_watertight:
        return [{"skipped": "mesh not closed — thickness is meaningless until fixed"}]
    n = int(min(max_rays, max(1500, mesh.area / 1.0)))
    pts, fidx = trimesh.sample.sample_surface_even(mesh, n)
    nrm = mesh.face_normals[fidx]
    origins = pts - nrm * 1e-3
    locs, ray_idx, tri_idx = mesh.ray.intersects_location(origins, -nrm, multiple_hits=False)
    if len(ray_idx) == 0:
        return []
    thick = np.full(len(pts), np.inf)
    dist = np.linalg.norm(locs - origins[ray_idx], axis=1)
    # count only truly opposed faces (a wall); chamfers and corners give oblique hits
    # that underestimate thickness and were the main source of false alarms on real parts
    facing = np.einsum("ij,ij->i", nrm[ray_idx], mesh.face_normals[tri_idx]) < -0.95
    thick[ray_idx[facing]] = dist[facing]
    area_per = mesh.area / len(pts)
    thin = np.where(thick < warn)[0]
    if len(thin) == 0:
        return []
    tree = cKDTree(pts[thin])
    # link samples a few spacings apart so one thin wall stays one region
    link = max(1.5, 3.0 * math.sqrt(mesh.area / len(pts)))
    pairs = tree.query_pairs(link, output_type="ndarray")
    groups = trimesh.graph.connected_components(pairs, nodes=np.arange(len(thin)), min_len=1)
    out = []
    for g in groups:
        idx = thin[np.asarray(g)]
        area = len(idx) * area_per
        if area < 2.0:                          # isolated triangles: noise
            continue
        tmin = float(thick[idx].min())
        med = float(np.median(thick[idx]))
        # Small thin features are often intentional (sacrificial/breakaway walls, slits) or CAD
        # slivers; proven parts have them. Only a thin region of meaningful area blocks the print.
        small = area < SMALL_THIN_AREA
        out.append({
            "level": "ERROR" if (med < err and not small) else "WARNING",
            "min_mm": round(tmin, 2),
            "median_mm": round(med, 2),
            "area_mm2": round(area, 1),
            "location": np.round(pts[idx].mean(axis=0), 1).tolist(),
            "note": ("small thin feature — check whether it is intentional (sacrificial layer, slit, "
                     "breakaway wall) or a CAD sliver" if small and med < err else None),
        })
    return sorted(out, key=lambda r: (r["level"] != "ERROR", -r["area_mm2"] if r["level"] == "ERROR" else r["median_mm"]))


def small_features(mesh: trimesh.Trimesh) -> list[dict]:
    out = []
    for c in find_cylinders(mesh):
        d = c["diameter"]
        if c["kind"] == "pin" and c["arc_coverage"] > 0.7:
            if d < 1.0:
                out.append({"level": "ERROR", "what": f"pin Ø{d} < 1 mm will not form", "at": c["axis_point"]})
            elif d < 3.0:
                out.append({"level": "WARNING", "what": f"thin pin Ø{d} (1–3 mm): fragile", "at": c["axis_point"]})
        if c["kind"] == "hole" and d < 1.0:
            out.append({"level": "ERROR", "what": f"hole Ø{d} < 1 mm will close", "at": c["axis_point"]})
    return out


def cmd_scan(args):
    err, warn = WALL_LIMITS.get(args.material.upper(), DEFAULT_WALL)
    scale = args.nozzle / 0.4
    err, warn = err * scale, warn * scale
    result = {"material": args.material, "nozzle": args.nozzle,
              "wall_limits_mm": {"error_below": round(err, 2), "warning_below": round(warn, 2)},
              "parts": {}}
    for f in args.files:
        name = Path(f).stem
        try:
            mesh = load_mesh(f)
            result["parts"][name] = {
                "validity": validity_report(mesh),
                "bed_fit": bed_fit(mesh, args.bed),
                "thin_walls": thin_walls(mesh, err, warn),
                "small_features": small_features(mesh),
            }
        except Exception as e:
            result["parts"][name] = {"error": str(e)}
    write_json(result, args.out)


# ---------------------------------------------------------------- orient

def _candidate_downs(mesh: trimesh.Trimesh, max_candidates: int = 12) -> list[np.ndarray]:
    downs = [np.array(v, float) for v in
             [(0, 0, -1), (0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]]
    hull = mesh.convex_hull
    if len(hull.facets):
        areas = hull.facets_area
        order = np.argsort(areas)[::-1]
        for k in order[:max_candidates]:
            if areas[k] < 0.05 * areas[order[0]]:
                break
            downs.append(hull.facets_normal[k])
    uniq = []
    for d in downs:
        d = d / np.linalg.norm(d)
        if all(np.dot(d, u) < 0.995 for u in uniq):
            uniq.append(d)
    return uniq


def _rotation_down(d: np.ndarray) -> np.ndarray:
    return trimesh.geometry.align_vectors(d, np.array([0.0, 0.0, -1.0]))


def _evaluate(mesh, cyl, down, bed):
    T = _rotation_down(down)
    m = mesh.copy()
    m.apply_transform(T)
    m.apply_translation([0, 0, -m.bounds[0][2]])
    R = T[:3, :3]
    up = np.array([0, 0, 1.0])
    fn = m.face_normals
    fc = m.triangles_center
    on_bed = (fn[:, 2] < -0.99) & (fc[:, 2] < 0.05)
    footprint = float(m.area_faces[on_bed].sum())
    overhang = (fn[:, 2] < -math.cos(math.radians(SUPPORT_ANGLE))) & ~on_bed
    pts2 = m.vertices[:, :2]
    try:
        fp_ext = np.sort(trimesh.bounds.oriented_bounds_2D(pts2)[1])[::-1]
    except Exception:  # degenerate footprint (part seen edge-on): fall back to axis extents
        fp_ext = np.sort(m.extents[:2])[::-1]
    fits = None
    if bed is not None:
        bx, by, bz = sorted(bed[:2])[::-1] + [bed[2]]
        fits = bool(fp_ext[0] <= bx and fp_ext[1] <= by and m.extents[2] <= bz)
    holes, pins = [], []
    joint_support = 0.0
    for c in cyl:
        ax = R @ np.array(c["axis"])
        cosz = abs(float(ax @ up))
        angle_to_z = round(math.degrees(math.acos(min(1.0, cosz))), 1)
        faces = np.asarray(c["_faces"], int)
        sup = float(m.area_faces[faces][overhang[faces]].sum())
        joint_support += sup
        entry = {"id": c["id"], "diameter": c["diameter"], "axis_angle_to_z_deg": angle_to_z,
                 "support_area_mm2": round(sup, 1)}
        if c["kind"] == "hole":
            entry["prints"] = ("vertical (round)" if angle_to_z < 15 else
                               "horizontal (oval top, consider teardrop)" if angle_to_z > 75 else "inclined")
            holes.append(entry)
        else:
            entry["standing_thin"] = bool(c["diameter"] < 5 and angle_to_z < 30 and c["arc_coverage"] > 0.7)
            pins.append(entry)
    return {
        "down_vector_in_part_coords": np.round(down, 3).tolist(),
        "height_mm": round(float(m.extents[2]), 2),
        "footprint_contact_mm2": round(footprint, 1),
        "footprint_extents_mm": np.round(fp_ext, 2).tolist(),
        "fits_bed": fits,
        "holes": holes,
        "pins": pins,
        "joint_surface_support_mm2": round(joint_support, 1),
        "total_overhang_area_mm2": round(float(m.area_faces[overhang].sum()), 1),
    }


def cmd_orient(args):
    parts = load_parts([args.file])
    out = {"file": Path(args.file).name, "parts": {}}
    for name, mesh in parts.items():
        cyl = find_cylinders(mesh)
        for k, c in enumerate(cyl):
            c["id"] = f"{name}/C{k + 1}"
        cands = []
        for i, d in enumerate(_candidate_downs(mesh)):
            ev = _evaluate(mesh, cyl, d, args.bed)
            ev["candidate"] = i + 1
            cands.append(ev)
        cands.sort(key=lambda e: (e["fits_bed"] is False, e["joint_surface_support_mm2"],
                                  -e["footprint_contact_mm2"]))
        out["parts"][name] = {"candidates": cands,
                              "note": "Sorted only by bed fit, joint support, footprint. "
                                      "Choose with the SKILL.md criteria; check holes/pins per candidate."}
    write_json(out, args.out)


# ---------------------------------------------------------------- weight

def cmd_weight(args):
    dens = DENSITY.get(args.material.upper(), 1.24)
    res = {"material": args.material, "density_g_cm3": dens, "parts": {},
           "note": "Solid weight = upper bound; the real weight depends on walls and infill "
                   "(the slicer gives the exact figure). Use it to compare coupon vs full print."}
    total = 0.0
    for f in args.files:
        mesh = load_mesh(f)
        m = to_manifold(mesh)
        if m is None:
            res["parts"][Path(f).stem] = {"error": "mesh not closed — cannot compute volume"}
            continue
        if args.crop:
            import manifold3d as m3d
            x0, y0, z0, x1, y1, z1 = args.crop
            box = m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
            m = m ^ box
        vol = manifold_volume(m)
        g = vol / 1000.0 * dens
        total += g
        res["parts"][Path(f).stem] = {"volume_mm3": round(vol, 1), "solid_g": round(g, 1)}
    res["total_solid_g"] = round(total, 1)
    if args.crop:
        res["crop"] = args.crop
    write_json(res, args.out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("files", nargs="+")
    s.add_argument("--material", default="PLA"); s.add_argument("--nozzle", type=float, default=0.4)
    s.add_argument("--bed", type=float, nargs=3); s.add_argument("--out")
    o = sub.add_parser("orient"); o.add_argument("file")
    o.add_argument("--bed", type=float, nargs=3); o.add_argument("--out")
    w = sub.add_parser("weight"); w.add_argument("files", nargs="+")
    w.add_argument("--material", default="PLA"); w.add_argument("--crop", type=float, nargs=6)
    w.add_argument("--out")
    args = ap.parse_args(argv)
    {"scan": cmd_scan, "orient": cmd_orient, "weight": cmd_weight}[args.cmd](args)


if __name__ == "__main__":
    main()
