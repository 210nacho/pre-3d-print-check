---
name: pre-3d-print-check
description: >-
  Pre-print functional review of FDM 3D-printable models (STL files, or Rhino models via MCP)
  before spending filament. The user first declares what the object is, its parts, joints and
  intended fits; the skill then checks critical printability problems, proposes and justifies a
  print orientation per part, verifies every joint's clearance against FDM tolerances for PLA,
  PETG and TPU (press, snug, sliding, rotating, snap-fit, print-in-place, screws, inserts,
  bearings, magnets), checks assembly logic and moving mechanisms, and returns a go / test-coupon
  / fix-first verdict. Use it whenever someone wants to know if a model will print or fit
  before printing, asks about clearances, tolerances, press fits, snap fits, print-in-place
  gaps, screw or insert holes, bearing seats or print orientation, or shares STL files of a
  multi-part assembly — even if they don't say "review".
---

# Pre-3D-print check

Decide, before any filament is spent, whether a print will work as intended — and if not, the cheapest way to find out or fix it.

## Principles

1. **The user declares, the skill verifies.** The same 0.15 mm gap is right for a sliding fit and wrong for a press fit, so a clearance means nothing without the intent. Start from the user's description of the object, parts and joints. Never decide on your own what a joint is or how tight it should be; when the geometry shows something undeclared (a hole sized like an M3 clearance, faces 0.2 mm apart, an overlap), ask.
2. **Declared intent vs measured geometry** is the core of the review. A mismatch ("press fit" declared, 0.30 mm per side measured) is the most important finding — report both numbers.
3. **Always state the convention** — *per side* or *diametral*. Mixing them silently doubles or halves a fit. Don't count corrections twice: default clearances already absorb typical hole shrinkage; subtract slicer hole/contour compensation if used.
4. **Be honest about confidence.** When a verdict rests on a low-confidence value (TPU, non-0.4 nozzles, PETG fits), say so and recommend a test coupon.
5. **The user's own calibration wins** over the generic tables; say which source you used.
6. **Prefer a small test over a full reprint** — a variant plate of just the joint, in the production orientation.
7. **Measure, don't eyeball.** Numbers come from the scripts.

## Keep it lean

The value is in correct numbers and judgement, not in running every possible check. Run the one-shot review script once, read its summary, and only reach for the detailed scripts when a question remains open. Don't sweep or re-measure what is already known. Keep the chat reply short (≈200 words) and the report to the sections that apply.

## Scale the review to the model

| Model | Intake | What to do |
|---|---|---|
| Single part, no joints | What it is, material, printer bed | Step 2 → orientation → verdict |
| Single part with hardware | + hardware and how tight | Steps 2–4 (hardware joints only) → verdict |
| Several static parts | + parts, joints, assembly order | Steps 2–5a → verdict |
| Moving parts (hinges, arms, latches, print-in-place) | Full intake | All steps, including 5b |

Say in one line which steps you skip and why. If something undeclared turns up, ask and extend.

## Step 1 — Intake

Get the user's declaration (full sheet and example in `references/intake.md`): what it is; which file is which part; how it assembles; what moves; each joint and its **intended fit** (press · snug · removable · sliding · rotating · free · snap-fit · print-in-place · screw-into-plastic · insert · captive nut); hardware with real measured sizes and whether it's in hand; material, nozzle, slicer compensation; input mode.

- Fill the sheet from what the user already said; ask only for what's missing.
- **Always confirm the printer's build volume (X × Y × Z).** If the user knows the model but not the size, look up the manufacturer's spec, tell them value and source, and continue.
- Defaults when unknown (say so): PLA, 0.4 mm nozzle, 0.2 mm layers, compensation 0.
- **Input mode:** recommend one STL per part exported in the **assembled position** (mode A). Loose parts (B) lose collision and motion checks; a single plate (C) or merged assembly (D) loses part identity — suggest re-exporting as A.
- No answer available (e.g. running unattended)? State the question and the assumption you use, then continue.

## Step 2 — Automatic review (one command)

```
python scripts/review.py <printed1.stl> [<printed2.stl> ...] [--reference <hardware.stl> ...] --bed X Y Z --material PLA --nozzle 0.4 --out-dir <dir>
```

Pass parts that are **not printed** (screws, bearings, electronics, purchased components) with `--reference`: they take part in contact and collision checks only, so their tiny pins and open meshes don't flood the summary with false errors.

It prints a compact summary per part: mesh validity, bed fit, walls thinner than the nozzle can form, tiny pins/holes, detected cylinders with ids (holes/pins: diameter, axis, hardware hints), orientation candidates, contact zones between parts **with their per-side gap**, overlaps, and solid weight. Full data goes to `<dir>/review.json` and feature ids to `<dir>/features.json`.

Report only **design problems the slicer can't fix** (meaning of each check and suggested fixes: `references/checks.md`): broken meshes, sub-nozzle features, support that would land inside a joint, horizontal holes that will come out oval, load-bearing features loaded across layers, parts that don't fit the bed. Supports, walls/infill and brim are the slicer's job — mention a setting only when it matters for a specific joint. ERROR blocks the print; WARNING is a risk; INFO is optional. STL has no units: if sizes look implausible, ask.

## Step 3 — Orientation (propose, justify, user confirms)

Match each declared joint to the detected features (ask if ambiguous; `scripts/mark_joints.py` draws numbered features if a picture helps). Then choose an orientation per part from the candidates in the summary, weighing:

- **Precision joints** — bores for rotating shafts, bearings, press fits, snug pins, print-in-place gaps: keep these holes **vertical** (round) and free of support.
- **Load paths** — pins, hooks, snap arms, bosses and corners that carry force should bend **along** the layers, not across them (interlayer strength ≈ 60 % of in-plane).
- **Clearance holes for screws** tolerate a slightly oval horizontal print (the screw still passes; ream if tight), so for them **strength wins** over roundness.
- Then: no support on joint surfaces, stable base and bed fit, less support overall, visible face off the supports.

When these conflict, don't resolve it silently: show the options with their cost (a short table), recommend one, and offer design fixes (teardrop hole, split the part, metal pin). Include the as-modelled orientation as reference.

## Step 4 — Joints

First ask about features that match no declared joint. If a declared joint is **missing from the detected cylinders** — polygonal "polyholes", holes cut by a clamp slit, hex pockets, countersinks — measure it directly (a section or a few ray casts with trimesh) rather than guessing. Then, for each confirmed joint:

1. **Measure.** In assembled mode the summary's contact zones already give per-side gaps for mating surfaces and coaxial shaft/hole pairs — use them. Use `scripts/fit_check.py measure` (see its `--help`) only for pairs not covered there, e.g. loose parts (mode B).
2. **Target.** From `references/tolerances.md` — read only the section you need (1 joint types, 2 hardware, 3 snap-fits). Add the material adjustment, subtract slicer compensation, add the small-hole correction only for vertical holes < 3 mm, expect horizontal holes 0.1–0.4 mm low. User calibration replaces the table.
3. **Classify:** OK · TIGHT · LOOSE · MISMATCH (a different fit class than declared — ask which is right) · UNCERTAIN (within ~0.05 mm of a window edge or low-confidence target → coupon) · COLLISION.
4. **Fix with numbers** for anything not OK: the new diameter or gap, landing in the middle of the target window.

Special cases: snap-fits — strain ε = h·y/(K·L²) vs the allowable (halved if bending across layers); print-in-place — XY and Z gaps separately, Z ≥ 2 layers; hardware — compare with section 2 using real sizes, and raise a one-line WARNING when a joint depends tightly on one specific item (exact length with no margin, unusual size, not in hand, unmeasured nominal size; see `references/intake.md`).

## Step 5 — Assembly and motion

**5a. Assembly** (static, from the declared order; questions in `references/checks.md` §8): can each part reach its place, does an earlier part block a later one, can the tool reach each screw, is the screw length right, do loads run along the layers, does a flexing part stay stressed (PLA relaxes). Also two practical checks users appreciate: **can a friction/snap lid actually be gripped and removed** (flush lids need a finger notch or lip), and **is a rotating or sliding part retained** where it needs to be.
Run an insertion sweep (`scripts/sweep_check.py translate`) only when a part is captured or its path is not obvious; a straight drop-in with measured clearance needs no sweep.

**5b. Motion** — only for parts the user declared as moving, sweep the declared range once:

```
python scripts/sweep_check.py rotate --moving <part.stl> --fixed <others...> --axis-point X Y Z --axis-dir dx dy dz --from 0 --to 90 --step 2 --out <dir>/sweep.json
```

Take the axis from the detected hole/shaft. The result gives the first contact (refined), free/colliding intervals and the tightest pass. Ask which contacts are intended (stops, latches) if not declared, and check latch engagement. A part spinning freely on a shaft whose clearance is already measured needs no rotation sweep. Sweeps need assembled positions (mode A).

## Step 6 — Verdict and report

| Verdict | When |
|---|---|
| 🔴 **FIX FIRST** | Any ERROR, any TIGHT / LOOSE / COLLISION / unresolved MISMATCH, or an assembly/motion step that can't work |
| 🟡 **TEST COUPON FIRST** | No blocker, but a joint is UNCERTAIN, low-confidence, or depends on unmeasured hardware |
| 🟢 **GO** | Everything checked is OK (warnings may remain) |

Write both the chat reply and the report file in the user's language. Reply in the chat short: verdict and reason, required changes with numbers, orientation, and at most a few warnings or questions. Save the full report next to the model (or where the user asks) as `pre-print-check_<model>_<date>.md` following `references/report-template.md`. For 🟡, specify the coupon (joint, region, variant steps, marking, how to read it) and its weight vs the full print (`print_check.py weight --crop ...`).

## Rhino mode

If the model is open in Rhino with an MCP connection, run the same steps on the exact CAD geometry — read `references/rhino-mode.md` first. Don't modify the user's model without asking; analyse temporary copies and delete them.

## Files

| File | Use |
|---|---|
| `references/intake.md` | Intake sheet, defaults, hardware-dependence warning |
| `references/tolerances.md` | Clearance windows, hardware sizes, snap-fit limits, printability thresholds, with confidence |
| `references/checks.md` | Meaning of each check, fixes, assembly questions |
| `references/report-template.md` | Report structure |
| `references/rhino-mode.md` | Only for Rhino |
| `scripts/review.py` | **Run first**: everything automatic in one pass, compact summary |
| `scripts/fit_check.py` | `locate` / `measure` for cases the summary doesn't cover |
| `scripts/sweep_check.py` | `translate` / `rotate` sweeps for declared motion |
| `scripts/print_check.py` | `scan` / `orient` per part, `weight` (incl. `--crop` for coupons) |
| `scripts/mark_joints.py` | Optional picture with numbered features (needs matplotlib) |

Requires Python 3.9+ with `numpy trimesh manifold3d rtree scipy` (`pip install ...`); `matplotlib` optional. Scripts work under `python -I`. If dependencies are missing, tell the user the install command rather than estimating by eye.
