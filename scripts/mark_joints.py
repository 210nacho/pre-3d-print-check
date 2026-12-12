"""Optional: render parts with numbered features, to confirm joints with the user.

    python mark_joints.py part1.stl [part2.stl ...] --features features.json --out joints.png
    python mark_joints.py lid.stl --features features.json --only lid/C1 lid/C2 X1 --out lid.png

Draws an isometric and a top view (light grey parts; holes blue, pins orange, contact zones
red) with the ids from `fit_check.py locate`. Requires matplotlib (optional dependency:
without it the skill works, only this image is unavailable).
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))  # works under python -I too

import argparse
import json
from pathlib import Path

import numpy as np

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
except ImportError:  # pragma: no cover
    raise SystemExit("Optional dependency missing: pip install matplotlib")

from fit_check import load_parts

MAX_FACES = 60000
LIGHT = np.array([0.3, -0.5, 0.8]) / np.linalg.norm([0.3, -0.5, 0.8])
COLORS = {"hole": "#1f6fd1", "pin": "#e07b00", "contact": "#d1242f"}


def _poly(ax, mesh, rng):
    faces = np.arange(len(mesh.faces))
    if len(faces) > MAX_FACES:
        faces = rng.choice(faces, MAX_FACES, replace=False)
    tris = mesh.triangles[faces]
    shade = 0.55 + 0.4 * np.clip(mesh.face_normals[faces] @ LIGHT, 0, 1)
    col = np.column_stack([shade, shade, shade, np.full(len(shade), 0.35)])
    pc = Poly3DCollection(tris, facecolors=col, edgecolors="none")
    ax.add_collection3d(pc)


def _marker(ax, p, num, color):
    ax.scatter(*p, color=color, s=28, depthshade=False, zorder=10)
    ax.text(*p, f" {num}", color="black", fontsize=9, fontweight="bold", zorder=11,
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=color, lw=1, alpha=0.9))


def _collect(features, parts, only):
    """List of (num, point(s), color, legend text)."""
    items = []
    for pname, pdata in (features or {}).get("parts", {}).items():
        if pname not in parts:
            continue
        for c in pdata["cylinders"]:
            if only and c["id"] not in only:
                continue
            a, p0 = np.array(c["axis"]), np.array(c["axis_point"])
            p1 = p0 + a * c["depth"]
            hint = f" ({c['hardware_hint'][0]})" if c.get("hardware_hint") else ""
            cov = "" if c["arc_coverage"] > 0.9 else f", arc {int(c['arc_coverage'] * 100)}%"
            items.append({"seg": (p0, p1), "pt": (p0 + p1) / 2, "color": COLORS[c["kind"]],
                          "text": f"{c['id']}  {c['kind']} Ø{c['diameter']} × {c['depth']}{cov}{hint}"})
    for x in (features or {}).get("contacts", []):
        if (only and x["id"] not in only) or not set(x["parts"]) <= set(parts):
            continue
        items.append({"seg": None, "pt": np.array(x["centroid"]), "color": COLORS["contact"],
                      "text": f"{x['id']}  {x['parts'][0]} ↔ {x['parts'][1]}  gap {x['gap_min']}–"
                              f"{x['gap_median']} mm, ~{x['area_mm2_approx']} mm²"})
    for i, it in enumerate(items):
        it["num"] = i + 1
    return items


def render(files, features, only, out, title=None):
    parts = load_parts(files)
    rng = np.random.default_rng(0)
    allb = np.array([m.bounds for m in parts.values()])
    lo, hi = allb[:, 0].min(axis=0), allb[:, 1].max(axis=0)
    ext = np.maximum(hi - lo, 1e-6)
    items = _collect(features, parts, only)
    fig = plt.figure(figsize=(15, 6.5))
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 0.75])
    for k, (elev, azim, name) in enumerate([(28, -55, "isometric"), (90, -90, "top view")]):
        ax = fig.add_subplot(gs[0, k], projection="3d", computed_zorder=False)
        if k == 1:
            ax.set_proj_type("ortho")
        for mesh in parts.values():
            _poly(ax, mesh, rng)
        for it in items:
            if it["seg"] is not None:
                ax.plot(*np.vstack(it["seg"]).T, color=it["color"], lw=2, zorder=9)
            _marker(ax, it["pt"], it["num"], it["color"])
        ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_zlim(lo[2], hi[2])
        ax.set_box_aspect(ext)
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(name, fontsize=10)
        ax.set_xlabel("X"); ax.set_ylabel("Y")
        if k == 1:
            ax.set_zticks([])
        else:
            ax.set_zlabel("Z")
    lax = fig.add_subplot(gs[0, 2]); lax.axis("off")
    lines = [f"{it['num']:>2}.  {it['text']}" for it in items] or ["(no features)"]
    lax.text(0, 1, "\n".join(lines), va="top", ha="left", fontsize=8.5, family="monospace", wrap=True)
    lax.text(0, 0.02, "blue = hole · orange = pin · red = contact zone", fontsize=8)
    fig.suptitle(title or ", ".join(parts), fontsize=11)
    fig.tight_layout()
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--features", help="features.json from fit_check.py locate")
    ap.add_argument("--only", nargs="*", help="feature ids to show (default: all)")
    ap.add_argument("--title")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    feats = json.loads(Path(args.features).read_text(encoding="utf-8-sig")) if args.features else None
    print(render(args.files, feats, set(args.only or []), args.out, args.title))


if __name__ == "__main__":
    main()
