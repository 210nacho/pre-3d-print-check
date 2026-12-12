# Intake sheet

The user's declaration is the basis of the whole review: joints are verified against what the user says they should do. Fill this sheet from the conversation first, show it back, and ask only for missing items. Ask in the user's language.

## Sheet

```
OBJECT
  What it is / what it does:
  Files and input mode (A assembled / B loose / C plate / D merged):

PARTS
  <file or body>  →  what it is
  ...

ASSEMBLY
  Order of assembly (step by step):
  Anything glued, heat-staked or permanently fixed?

MOTION
  <part>  →  rotates / slides / flexes, around/along what, range of motion
  ...

JOINTS (one line each)
  J1: <part A feature>  ↔  <part B feature or hardware>  →  intended fit
  ...
  Intended fit options: press · snug/locating · removable (friction) · sliding ·
  rotating · free/loose · snap-fit (single use / repeated) · print-in-place ·
  screw-into-plastic · heat-set insert · captive nut · glued

HARDWARE (real measured sizes if possible) — status: IN HAND / TO BUY
  e.g. M3x10 button head (in hand) · bearing 625 (5x16x5, OD measured 15.95) (in hand)
       · magnet 8x3 (to buy)

PRINTING CONTEXT
  Material(s) per part:
  Printer / bed size:
  Nozzle:
  Slicer + hole/contour compensation (if changed from 0):
  Known calibration (measured clearances, if any):
  Visible/aesthetic faces (optional):
  Service conditions (heat > 40 °C, sustained load, outdoor) (optional):
```

## Downloaded or third-party models

When the user brings a published model (Printables, Thingiverse, a printer's official parts) and doesn't know its design intent, don't invent joints. Use the published hardware list if the user has it, treat dimensions as the designer's intent, and judge them against the declared material and press style (a proven design may use a heavy tool press or PETG compliance). Flag only what contradicts the user's own setup (bed size, material, hardware they actually have) and real printability problems; present the rest as information.

## Minimum to proceed

You need at least: what the object is, which file is which part, the intended fit of each joint the user cares about, and the **printer's build volume**.

**Always confirm the build volume (X × Y × Z) with the user** before running the scripts — it decides bed fit and constrains the orientation proposal. If the user names a printer but doesn't know its build volume, look up the manufacturer's specification (web search, official product page), tell the user the value you found and its source, and continue with it. Don't guess it from memory without saying so.

Everything else has a default — state the defaults you used:

| Missing item | Default |
|---|---|
| Material | PLA |
| Printer class | calibrated desktop FDM, 0.4 mm nozzle, 0.2 mm layers |
| Slicer compensation | 0 |
| Calibration | none — use `tolerances.md` defaults |

## Example (filled)

```
OBJECT
  Small box with a snap-on lid for an Arduino Nano, with a rotating knob on top.
  Files: box.stl, lid.stl, knob.stl — mode A (exported assembled)

PARTS
  box.stl  → body, open on top
  lid.stl  → lid with 4 snap hooks
  knob.stl → knob on a printed shaft through the lid

ASSEMBLY
  1. Screw the Nano to the box bosses (2× M2x6 into plastic)
  2. Insert the knob shaft through the lid from above
  3. Snap the lid onto the box

MOTION
  knob → rotates freely around its vertical axis, 360°
  lid hooks → flex outward when snapping (repeated assembly)

JOINTS
  J1: lid hooks ↔ box rim lip            → snap-fit, repeated
  J2: knob shaft Ø6 ↔ lid hole           → rotating
  J3: box bosses ↔ M2 screws             → screw-into-plastic
  J4: lid outline ↔ box inner wall       → removable

HARDWARE
  2× M2x6 pan head (to buy)

PRINTING CONTEXT
  PLA, Bambu P1S (256×256×256), 0.4 nozzle, Bambu Studio default (compensation 0)
  Visible face: lid top
```

## Hardware dependence (warning)

Fastener availability varies by country and store, and an uncommon size or exact length (e.g., M5×25) can be hard to find. This skill does not manage purchases; it only warns when a joint **depends too tightly on one specific piece of hardware**, so the user can confirm it before spending filament. Raise a WARNING when:

- the joint only works with an exact length or size (no margin: e.g., a screw whose tip ends < 1 mm from another part, so a longer one won't fit and a shorter one won't engage);
- the hardware is marked TO BUY (or unknown) and the part's geometry is built around it;
- the size is unusual for its type (very long/short for its diameter, odd bearing series);
- the fit relies on nominal dimensions of parts that often differ in reality (magnets, bearings, screw heads) and the user has not measured the real part.

Keep it to one line per joint, e.g.: "J3 depends on an exact M5×25 (tip 0.8 mm from the servo). Confirm you can get this exact screw before printing, or consider a slot/counterbore that tolerates other lengths." Don't list alternatives or build a shopping list unless asked.

## Handling what the user did not declare

During Step 4, the scripts may find features the sheet does not mention. Present each as a question, never as a conclusion:

> I also found a Ø3.4 mm through-hole in `box.stl` near the corner (matches an M3 clearance hole). Is this a joint? If so, what goes in it and how tight should it be?
