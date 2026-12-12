# Report template

Write in the user's language. Include only the sections that apply; keep each one tight — tables over prose. Every clearance states its convention (per side / diametral).

```markdown
# Pre-print check — <model> — <date>

## Verdict: 🔴 FIX FIRST | 🟡 TEST COUPON FIRST | 🟢 GO
<One or two sentences: the deciding reason.>
Filament: full print ≤ <g> solid · coupon ≈ <g> (estimates)

## Model
<Object, parts → role, material / printer bed / nozzle, input mode, defaults assumed — 3–5 lines.>

## Orientation
| Part | Orientation | Why | Cost |
|---|---|---|---|

## Design issues            ← omit if none
| Level | Part | Finding | Fix |
|---|---|---|---|

## Joints
| Joint | Intent | Measured | Target | Status | Fix |
|---|---|---|---|---|---|

## Assembly and motion      ← omit for single static parts
<Bullets: only findings — blocked paths, sweep collisions with angle/part/depth, tool access, removability, retention.>

## Required changes
1. <Concrete CAD change with numbers>

## Test coupon              ← only for 🟡 (or optional for a 🔴 fix you want to confirm)
Joint · region (joint + 3–5 mm wall, same orientation) · variants (e.g. 0.15/0.20/0.25 per side) marked with dots · how to read (press · held · sliding · free · fused) · weight vs full part.

## Warnings and questions   ← at most ~5 bullets; questions show the assumption used

## Not checked              ← one line
```

Guidance:
- Lead with the verdict; every non-OK joint gets a numeric fix landing mid-window.
- Separate measured facts from assumptions.
- No slicer tutorials, no shopping lists; hardware appears only as a dependence warning.
