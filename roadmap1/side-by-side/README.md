# Side-by-side: villa tracer Inpaint vs vc-holefill on the same real holes (2026-12-15)

## In plain words
Since villa commit e1fc3e4 (14 Dec) the progress-prize page asks for side-by-side pictures against existing methods on
real data, including an XY cross-section showing the surface does not jump between sheets. This folder has them:
the same 6 real holes plus 1 test hole filled by villa's tracer Inpaint (the existing method) and by our vc-holefill
(solver A), shown side by side.

- **Combined figure:** `figures/side_by_side_all.png` (one row per hole, 0.9 MB).
- **Full-size per hole:** `figures/1_...png` to `figures/7_...png` (0.5-0.6 MB each). Each one shows: CT on the input
  trace with the hole, CT on the tracer fill, CT on our fill (and, for hole 7, on the truth). Below them is the CT
  cross-section through the hole, shown once on its own and once with the lines drawn (green = input trace,
  orange = tracer, cyan = vc-holefill, magenta = truth). Every panel has a 1 mm scale bar.
- **Real holes have no truth.** For rows 1-6 the pictures show what each method did, not which one is right. Only
  row 7 (a hole cut into a complete trace) has a known answer.

## What the pictures show (honest reading)
| # | hole | picked as | cells | fills > 8 vox apart | jump check tracer / ours | what you see |
|---|---|---|---|---|---|---|
| 1 | PHerc0814 20251001060526 h10 | largest unflagged | 755 | 40% | 1.4% / 0.5% | the two fills split by about one sheet over the lower half of the cross-section; no truth, so we cannot say which one is right |
| 2 | PHerc0814 20250929040153 h6 | random unflagged | 42 | 0% | 0% / 0% | same answer |
| 3 | PHerc0814 20250929040153 h4 | random flagged (code 4) | 2 | 0% | 43% / 57% | the input trace is already torn here; both fills fail the jump check the same way |
| 4 | PHerc1451 02702 h43 | largest unflagged | 439 | 31% | 0% / 0.2% | at a sharp fold the two fills take different paths around the apex; no truth |
| 5 | PHerc1451 02702 h263 | random unflagged | 245 | 0% | 0% / 0.4% | same answer |
| 6 | PHerc1451 02702 h71 | random flagged (code 4) | 173 | 5% | 1.3% / 5.2% | our fill shows ring patterns (cuts across sheets) near one corner; the tracer's fill looks cleaner there. Our code-4 flag catches this; by the same rule the tracer's fill would not be flagged |
| 7 | PHerc0814 20250929040153, punched, radius 25 | known truth | 1,961 | 6% | 0% / 0% | **wrong layer (> 8 vox from truth): tracer 2.3%, vc-holefill 1.0%**; median distance to truth: tracer 0.9 vox, ours 1.8 vox. Both are close to the truth on this hole |

"Fills > 8 vox apart" = share of hole cells where the two fills differ by more than 8 voxels along our fill's
normal. "Jump check" = vc-holefill's code-4 rule (share of neighbour pairs touching the fill that are more than
2 grid steps apart; above 5% means flagged), applied the same way to both fills. Numbers: `figures/numbers.json`.

The pictures do **not** show vc-holefill as clearly better on real holes. On 2 of the 6 real holes the methods agree,
on 2 they disagree by about a sheet with no way to tell which is right, on 1 our flagged fill looks worse than the
tracer's, and on 1 both are wrong in the same way (torn input). On the punched hole both are good; ours has fewer
wrong-layer cells, while the tracer's surface is closer to the truth on average. One hole is an example, not a
measurement; the measured comparison is still the punched-hole tables (101 holes: 2.7% vs 6.5% and 4.3% vs 8.0%).

## How the holes were picked (fixed before any tracer run or picture: SELECTION.md, sha256 in SELECTION.sha256)
Pool: all holes vc-holefill filled in step 2 in the 3 public PHerc0814 traces and the 2 PHerc1451 traces (2.4 um scan).
Per scroll: (1) the unflagged hole with the most filled cells, (2) a random unflagged hole with >= 30 cells,
(3) a random code-4 (flagged) hole, using numpy `default_rng(20261215)` over candidates sorted by (trace, hole id),
draws in the order 0814-pick2, 0814-pick3, 1451-pick2, 1451-pick3. Candidate counts: 0814 29 unflagged (>= 30 cells)
and 7 flagged; 1451 152 and 14. No pick was replaced (`code/pick.py`, result `picks.json`). Two of six are code-4
holes, so the set is not limited to the good cases. The punched hole: `vc-holefill punch --radius 25 --n 1 --seed
20261215 --avoid-holes`; no space for it on 20250925212701 so the next 0814 trace was used (DEVIATIONS.md no. 1).

## How each method was run (same input)
- vc-holefill: the existing step-2 outputs (/home/user/r1/solver-cli/out/, not rerun). Punched hole: `vc-holefill
  fill --scroll PHerc0814 --only-mask <punchmask>` (463 s, 1 core).
- villa tracer Inpaint: villa main **e1fc3e4** build (/home/user/r1/vc3d-switch/build/bin/vc_grow_seg_from_seed),
  the command of opt5/step3 run_tracer6.sh (`--resume <in> --inpaint`, `{"generations": 0}`, same CT and normal
  grids; 1451 at `#vc-base-scale=2`) plus `--rng-seed 1` (`code/run_tracer7.sh`). Each run used a crop of the input
  trace: the hole plus 40 cells on each side, with meta.json scale = 1/measured spacing (the known trap). Every run
  finished (23 s to 23 min). Its output keeps the crop grid, and the script checks that traced cells are unchanged.
  Note: the punched-hole tables were made with villa f182f60; this figure uses the newer e1fc3e4.
  The tracer only sees the crop, not the whole trace (as in opt5 step 3, deviation 11).
- Drawing (`code/sbs.py`, the same for every hole): flattened views = mean CT of 5 samples (-2..+2 vox along the
  normal) on the cell grid upsampled 8x, with one contrast stretch per row taken from the input trace. Cross-section = CT plane
  z = z0 (median z of the input cells on the hole's centre row next to the hole). Each surface's line is its exact
  intersection with that plane (marching squares on the mesh grid). Combined figure: `code/combine.py`.
  Drawing changes made after the first test pictures are listed in DEVIATIONS.md no. 2-3.

## What the progress-prize rules ask for that the drafts (../drafts/) still lack
Source: villa e1fc3e4 `scrollprize.org/docs/34_prizes.md`, section "Progress Prizes" (shallow clone at
/home/user/r1/vc3d-switch/villa, HEAD = e1fc3e4).
1. **Side-by-side images in the submission itself** ("as images, for example in your submission's README"). Done here,
   but the figure still has to go into the public tool README (`tool/README.md`) and into the villa PR body
   (VILLA_PR_TEXT.md proof item 3 is still a placeholder). PRIZE_FORM_DEC31.md now points to it.
2. **"Output surface covering a significant area, with papyrus fibers visible."** Our panels show hole-sized areas
   (up to ~1 cm). The drafts have no large-area render: for example, a whole filled trace (PHerc0814 20251001060526,
   23 holes) next to the same trace filled by the tracer, with fibres visible.
3. **"Diverse real data, not one cherry-picked region."** Here we show 2 scrolls (0814, 1451) on 3 traces. PHerc0139
   and 0500P2 (used in the punched tables) have no side-by-side yet; 0139's public traces have only 1-6-cell holes.
4. **"Released or open-sourced early" and "actually get used".** The tool is still not public and there are no
   community signals (users, questions, Annotation Team comments). The drafts list publishing as a to-do but name
   no plan for getting it used (e.g. posting the tool and this figure on Discord or in the villa issue tracker).
5. **"Demonstrate significant advantages over existing solutions"** (core requirement 1). The evidence is modest:
   3.8 points fewer wrong-layer cells on punched holes, and the real-hole pictures here are mixed (see above). The
   form text should not claim more than that. "Clear implementation path and a demonstration of its use": the
   VC3D screenshot/Mac run is still a [THREAD] placeholder.
6. **"Improve results quantitatively on real data ... evaluated on our public datasets"** (for surface-prediction work).
   Hole filling is not surface prediction, so this may not apply. But the drafts do not use the 2026-07 public
   surface labels at all, and reviewers may ask about them. The fibre-trace / winding-model comparison applies
   only to spiral-fit inputs, so it does not apply here.
7. **"We discourage standalone analytic, auditing or evaluation tools."** The submission should be framed as an
   unwrapping tool (the fill). The code-4 QA flag and the failed hop detector are limits, not the contribution.
   The current draft already does this; keep it that way.
8. Bundling ("closely coupled" pieces as one entry) and documentation/usage examples are already covered in the drafts.

## Files
- `SELECTION.md` + `SELECTION.sha256` (frozen rule), `DEVIATIONS.md`, `picks.json` (picks, crops, spacing).
- `figures/` 7 per-hole PNGs, `side_by_side_all.png`, `numbers.json`.
- `code/` pick.py, prep.py (crops, punch crop), run_tracer7.sh, run_all.sh, sbs.py (pictures + numbers), combine.py.
- `logs/` tail of each tracer log, vc-holefill punched-hole log, punch.json.
- Scratch (not copied, ephemeral): /home/user/r1/side-by-side/work/ (crops, tracer fill.tifxyz per hole, punched
  meshes), ngcache/ (3.2 GB normal grids).
