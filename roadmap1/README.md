# Roadmap 1: making traced sheets trustworthy (December 2026)

This folder collects one round of work on traced papyrus sheets (`tifxyz` meshes): a hole-filling tool, score cards
for spiral fits, side-by-side pictures against villa's tracer Inpaint, and one detector that did not work.
It sits beside villa main e1fc3e4 for convenience; nothing in villa itself is changed on this branch. The VC3D
switch that calls the tool is a separate branch, `r1-holefill-switch` (two commits on the same base).

## What passed
- **`solver-cli/tool/` = `vc-holefill`** (MIT). Fills holes in a traced sheet with a global solver that fits all
  sheets around the hole at once. On holes punched into public traces (truth known) it put fewer filled cells on the
  wrong sheet than villa's tracer Inpaint: 2.7% vs 6.5% on 55 holes, 4.3% vs 8.0% on 46 further holes. It reproduces
  the research code exactly and passes its frozen self-test and sanity checks on PHerc0139, 0814, 0841 and 1451.
  Every filled point is marked; a built-in check flags doubtful fills as code 4.
- **`scorecard/publish/`**: per-winding score cards for three spiral fits (Paris 4 gen-19, PHerc0211, PHerc0826):
  how much of each winding sits on papyrus, and, where text-segment truth exists, how much is on the wrong sheet.
  The off-papyrus flag (S1) is validated only on Paris 4 (AUC 0.92); see the README there for what it cannot see.
- **VC3D switch** (branch `r1-holefill-switch`): an optional setting that lets VC3D run `vc-holefill` on the selected
  surface. Off by default; with it off the surface menu is unchanged. Built and tested on Linux; Mac result below.

## What failed
- **`hop-detector/RESULT.md`**: a short-window wrong-sheet hop detector scored AUC 0.62 on a fresh Paris 4 text segment
  (pass bar 0.80). Its controls behaved (scrambled 0.50, planted one-sheet hops 0.97), so this is a real negative: it
  catches sharp one-sheet jumps but not the slow drift that real wrong-sheet stretches show.

## Limits (read before using any of this)
- Claims hold only for **readable, loosely wound scrolls** (PHerc0139, 0814, 0500P2) **and PHerc1451** at 2.4 um.
  **Not established for PHerc1203 and PHerc0800** (tightly wound; there the tool did not beat the tracer and the public
  truth traces are themselves unreliable).
- **Code-4 fills are unusable.** Treat any point the tool flags as code 4 as wrong.
- **On real holes the fill is not clearly better than tracer Inpaint.** `side-by-side/` shows 6 real holes and 1
  punched hole: the methods agree on 2, disagree by about a sheet on 2 with no way to tell which is right, our flagged
  fill looks worse on 1, and both fail on a torn input on 1. The measured advantage is only on punched holes.
- Truth in all tests is a public machine or human trace, not a hand count of sheets. Nothing here reads letters.
- Paths inside configs and scripts (`/home/user/...`) are those of the machine the work was done on.

## Mac result (VC3D switch)
Built on a Mac mini M4 (macOS 26.7, clang 23, Qt 6.12): the 7 related VC3D tests pass, and with the switch on VC3D
ran the real tool on two public traces with exactly the same result as on Linux and as the tool run by hand
(PHerc0139: 8 cells filled, 0 flagged; PHerc0814: 915 filled, 114 flagged; 0.0 voxel difference; traced cells
unchanged). The tool needed one small fix to run on macOS at all (it read memory use from `/proc`, which macOS lacks);
that fix is included here. Not done: a person clicking through the VC3D window (menu, settings field, overlay).

## Licences and credit
- `vc-holefill`: MIT (`solver-cli/tool/LICENSE`).
- PHerc0826 fit: rodriguescarson, Hugging Face `rodriguescarson/eligible-scroll-spiral-fits`, **CC BY-NC 4.0**. Only
  derived numbers and per-cell maps are included (no mesh geometry); non-commercial use, credit rodriguescarson.
- PHerc0211 fit: Armando Gaona de Stefani (MIT). Paris 4 fit, text segments, CT and m7 predictions: Vesuvius Challenge
  open data (organisers' terms).
