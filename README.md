[README.md](https://github.com/user-attachments/files/36268460/README.md)
# pre-3d-print-check

**A Claude skill that reviews 3D-printable models before you spend filament.**

You tell Claude what the object is, which file is which part, and how each joint should fit. The skill measures the geometry (STL files, or a model open in Rhino) and checks it against FDM tolerances for PLA, PETG and TPU. It reports a single verdict:

| Verdict | Meaning |
|---|---|
| 🟢 **GO** | Everything checked is fine |
| 🟡 **TEST COUPON FIRST** | Nothing blocks the print, but a fit is uncertain. Print a small variant plate of just that joint first |
| 🔴 **FIX FIRST** | Something will not work. The report gives the CAD change with numbers |

## What it checks

- **Design-level printability.** It looks only for problems the slicer can't fix:
  - broken meshes
  - features thinner than the nozzle can form
  - support that would land inside a joint
  - horizontal holes that will print oval
  - load-bearing features stressed across layers
  - parts that don't fit the bed
- **Print orientation per part.** It proposes and justifies an orientation:
  - precision bores print vertical and round;
  - load paths run along the layers;
  - clearance holes for screws can print slightly oval;
  - when these goals conflict, it shows the trade-offs.
- **Joints and clearances.** It compares the declared intent against measured geometry for:
  - press, snug, removable, sliding, rotating, snap-fit and print-in-place joints;
  - screws, heat-set inserts, nuts, bearings, magnets and pins.

  Every clearance is reported **per side or diametral**, with a confidence level.
- **Assembly and motion.** It checks:
  - insertion paths, tool access and screw length;
  - whether lids can be removed and moving parts are retained;
  - whether a joint depends on one specific piece of hardware.

  It also **sweeps** moving parts through their declared range to find collisions and the exact angle where they start.

The skill never assumes what a joint is for. You declare it, the skill verifies it, and anything undeclared is asked about.

## Install

**Claude Code:** copy the folder to your skills directory:

```bash
git clone <this repo> ~/.claude/skills/pre-3d-print-check
```

**Claude.ai / Desktop:** zip the skill folder (without `evals/`) and upload it under *Settings → Capabilities → Skills*. Use it in an environment with code execution.

**Python dependencies** (Python 3.9+):

```bash
pip install numpy trimesh manifold3d rtree scipy
pip install matplotlib   # optional: numbered-feature pictures
```

## Use

Just ask, for example:

> "I'm printing a box with a snap-on lid and a rotating knob. box.stl, lid.stl and knob.stl are exported in assembled position. The lid should come off by hand and the knob should turn freely. PLA, Bambu A1, 0.4 nozzle. Will it work?"

Recommended input: **one STL per part, exported in the assembled position** (don't move the parts before exporting). Loose parts and print plates also work, with fewer checks.

## How it works

1. **Intake.** You declare the model. Claude fills in what you already said and asks only for what's missing. The printer's build volume is always confirmed.
2. **`scripts/review.py`.** One command runs the automatic checks: mesh, bed fit, thin features, holes and pins, orientation candidates, contact gaps between parts, and weight. It prints a compact summary in a few seconds.
3. **Orientation.** Claude proposes and justifies one, and you confirm it.
4. **Joints.** Each one is measured and compared with `references/tolerances.md`.
5. **Assembly and motion.** Logic checks, plus `scripts/sweep_check.py` for moving parts.
6. **Verdict and report.** A short chat reply, plus a Markdown report saved next to your model.

## Tolerance data

`references/tolerances.md` condenses a literature and community review. Sources include:
- manufacturer and print-service guides;
- slicer documentation;
- material datasheets;
- academic studies on FDM fits, shrinkage and stress relaxation;
- measured community tests.

Every value carries a confidence level (●●● / ●●○ / ●○○). Low-confidence values trigger a test-coupon recommendation instead of a confident answer. **Your own calibration always wins:** tell Claude what fits on your printer and it will use that.

## Limitations (v1)

- Hole detection finds cylinders. Polygonal "polyholes", holes cut by clamp slits, hex nut pockets and countersinks are measured on request rather than detected automatically.
- Self-intersections inside a single shell are not checked.
- Tolerances assume desktop FDM with a 0.4 mm nozzle. Other nozzles and TPU fits have little published data, so the skill says so.
- Fusion 360 support is planned.

## Tests

`evals/` holds the test cases used to develop the skill. Each case has a prompt, an expected outcome and graders. Its synthetic STL fixtures have known, measured defects. Regenerate the fixtures with:

```bash
python evals/make_fixtures.py
```

With Claude Code you can run them with `claude plugin eval . --scaffold`.

## License

MIT. See [LICENSE](LICENSE).

---

## En español

**Una skill para Claude que revisa modelos 3D antes de gastar filamento.**

Le dices qué es el objeto, qué archivo es cada pieza y cómo debe ajustar cada unión. La skill mide la geometría (STL o un modelo abierto en Rhino), la compara con tolerancias FDM para PLA, PETG y TPU, y da un veredicto:

- 🟢 **imprimir**
- 🟡 **imprimir primero una placa de prueba** de la unión dudosa
- 🔴 **corregir antes**, con los cambios concretos en milímetros

Revisa cuatro cosas:
- problemas de diseño que el laminador no resuelve;
- la orientación de impresión de cada pieza, justificada;
- las holguras de cada unión, siempre indicando si son **por lado o diametrales**;
- el armado y los mecanismos en movimiento, con barridos de giro o deslizamiento.

Nunca asume para qué es una unión: tú la declaras y la skill la verifica.

**Instalación:**
1. Copia la carpeta en `~/.claude/skills/`.
2. Instala las dependencias con `pip install numpy trimesh manifold3d rtree scipy`.

**Uso recomendado:** un STL por pieza, exportado **en posición armada**. Si ya calibraste tu impresora, dile a Claude qué holguras te funcionan y las usará por sobre las tablas genéricas.
