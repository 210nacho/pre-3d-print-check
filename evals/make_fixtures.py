"""Generate the synthetic STL fixtures for the eval cases (known, measured defects).

    python evals/make_fixtures.py

Writes into evals/<case>/files/. All parts are exported in their assembled position (mode A).
"""
from pathlib import Path
import math

import trimesh
from trimesh.creation import box, cylinder
from trimesh.boolean import difference, union

ROOT = Path(__file__).parent
SEG = 64  # circle segments (fine enough: faceting loss < 0.01 mm on these sizes)


def save(case, name, mesh):
    out = ROOT / case / "files"
    out.mkdir(parents=True, exist_ok=True)
    assert mesh.is_watertight, f"{case}/{name} not watertight"
    mesh.export(out / name)


def at(m, x=0, y=0, z=0):
    m = m.copy()
    m.apply_translation((x, y, z))
    return m


def rot_x(m, deg=90):
    m = m.copy()
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(deg), (1, 0, 0)))
    return m


def rot_y(m, deg=90):
    m = m.copy()
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(deg), (0, 1, 0)))
    return m


# --- Case 1: box + lid with lip (removable, 0.175/side OK) + knob shaft Ø6.00 in Ø6.10 hole
#     (rotating, 0.05/side -> TIGHT; target 0.15-0.25)
def case_rotating_knob():
    c = "rotating-knob-too-tight"
    body = difference([at(box((60, 40, 25)), z=12.5), at(box((56, 36, 25)), z=14.5)])  # wall 2, floor 2
    save(c, "box.stl", body)
    plate = at(box((60, 40, 3)), z=26.5)                       # lid sits on the rim (z 25..28)
    lip = at(box((55.65, 35.65, 4)), z=23.0)                   # lip goes 4 mm into the box
    hollow = at(box((51.65, 31.65, 4.2)), z=22.9)
    lid = difference([union([plate, lip]), hollow, at(cylinder(radius=3.05, height=20, sections=SEG), z=26)])
    save(c, "lid.stl", lid)
    cap = at(cylinder(radius=10, height=6, sections=SEG), z=28.5 + 3)    # 0.5 mm above the lid
    shaft = at(cylinder(radius=3.0, height=12, sections=SEG), z=28.5 - 6 + 0.01)
    save(c, "knob.stl", union([cap, shaft]))


# --- Case 2: L bracket, two M3 clearance holes Ø3.4 in the upright (horizontal in the
#     natural orientation) -> should propose lying on the upright's back face
def case_bracket():
    c = "bracket-orientation-m3"
    base = at(box((40, 20, 4)), x=0, z=2)
    upright = at(box((4, 20, 34)), x=-18, z=17)
    holes = [at(rot_y(cylinder(radius=1.7, height=10, sections=SEG)), x=-18, y=y, z=24) for y in (-5, 5)]
    save(c, "bracket.stl", difference([union([base, upright])] + holes))


# --- Case 3: arm on a Ø5 metal pin between two ears; declared free swing 0..90° down;
#     a cable boss on the base plate blocks the arm mid-travel
def case_arm():
    c = "arm-sweep-collision"
    pivot_z = 30.0
    plate = at(box((40, 70, 4)), y=-25, z=-2)
    ears = [at(box((4, 12, 36)), x=sx * 5.5, z=18) for sx in (-1, 1)]
    frame = union([plate] + ears)
    pin_hole = at(rot_y(cylinder(radius=2.625, height=30, sections=SEG)), z=pivot_z)   # Ø5.25 in ears
    boss = at(box((10, 8, 18)), y=-18, z=9)                                             # the hidden obstacle
    save(c, "frame.stl", difference([union([frame, boss]), pin_hole]))
    arm = at(box((6, 31, 6)), y=-12.5, z=pivot_z)                                       # pivot to tip 28 mm
    arm = difference([arm, at(rot_y(cylinder(radius=2.7, height=10, sections=SEG)), z=pivot_z)])  # Ø5.40
    save(c, "arm.stl", arm)
    save(c, "pin.stl", at(rot_y(cylinder(radius=2.5, height=18, sections=SEG)), z=pivot_z))      # Ø5.00


# --- Case 4: simple single part, no joints (pen holder)
def case_simple():
    c = "simple-pen-holder"
    cup = difference([at(cylinder(radius=35, height=90, sections=128), z=45),
                      at(cylinder(radius=32, height=90, sections=128), z=48)])
    save(c, "pen_holder.stl", cup)


if __name__ == "__main__":
    case_rotating_knob()
    case_bracket()
    case_arm()
    case_simple()
    print("fixtures written")
