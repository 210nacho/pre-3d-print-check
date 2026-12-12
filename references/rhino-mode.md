# Rhino mode

Use when the model is open in Rhino (7 or 8) and a Rhino MCP server is connected (tools such as object queries and script execution). The six steps and the verdict rules are the same as for STL; only the measuring changes.

## Ground rules

- **Don't change the user's model without asking.** Analyse on temporary copies (duplicate, transform, test, delete) inside a named undo record, and verify the copies are gone at the end. Don't create layers; if something must be shown, ask where to put it.
- **Prefer reading over guessing.** Identify parts by object name, layer and block names; confirm the mapping to the user's declared parts (Step 1) before measuring.
- **Write results to a file.** Some MCP servers don't return a script's printed output. Have scripts write JSON to a temporary file and read it back.
- **Keep scripts short.** Long operations (many booleans, high-resolution sweeps) can time out the MCP call. Split them into setup / measure / cleanup calls, and wrap each in try/except that logs the error to the file.

## Step mapping

| Step | In Rhino |
|---|---|
| 2. Printability | Check each part is a closed solid (`Brep.IsSolid`; open polysurfaces print unpredictably). Mesh it for printing (`Mesh.CreateFromBrep` with a fine setting) and run the same checks as for STL, or export each part to STL by script and use the STL scripts. Bounding box vs bed. |
| 3a. Locate joints | Read faces directly: cylindrical faces give exact axis and radius (`BrepFace.TryGetCylinder`), planar faces give exact normals and offsets. Match to declared joints. |
| 3b. Orientation | Same criteria as the STL flow; compute candidate orientations from the large planar faces. |
| 4. Clearances | Exact radius differences for coaxial cylinders; `Brep.ClosestPoint` / `Curve`–`Brep` distances for facing surfaces; interference via `Brep.CreateBooleanIntersection` — a non-empty result with volume > 0 is a collision. |
| 5. Sweeps | Duplicate the moving part, rotate the duplicate in steps about the exact axis, test intersection volume and minimum distance against the fixed parts at each step, delete the duplicate. |

## Reliability pitfalls

- **Booleans**: verify every boolean result (`IsSolid`, volume, number of lumps). Booleans on large multi-lump bodies can drop lumps silently; coplanar faces often make unions fail or leave internal faces.
- **Replacing geometry**: object replace calls can silently fail. If you ever apply an approved fix, add the new geometry and delete the old one, then verify.
- **Ray shooting** (`Intersect.RayShoot`) can report false hits on complex polysurfaces. To measure distances along a line, intersect a line curve with the Brep (`Intersect.CurveBrep`) instead.
- **Point containment** (`IsPointInside`) is unreliable on Breps with internal faces — check `IsSolid` and rebuild if needed.
- **Importing STL into Rhino** through the UI can open an options dialog or hang on large meshes. To compare a Rhino model with an STL, analyse the STL with the Python scripts outside Rhino instead.
- **Extrusions**: an extrusion's path may run along an edge rather than the centre; use the bounding box centre or the cylinder axis, not the path, as the reference.
- **Tolerances**: check the document's absolute tolerance (`doc.ModelAbsoluteTolerance`). With a coarse tolerance (e.g., 0.01 mm or larger) booleans and distances lose the precision needed for 0.05 mm clearance decisions — say so in the report.

## Exporting for print

If the user asks for STL output after the review, mesh each closed solid with a fine setting, check the mesh is closed (heal small naked edges if needed and re-check), and write the file by script. Don't include temporary analysis copies or reference objects in the export.
