# Roadmap 1, step 4: short-window wrong-sheet hop detector. RESULT (scored once, 2026-12-14 ~19:00 UTC)

## Plain answer
**FAIL. This detector does not find where the spiral fit sits on the wrong papyrus sheet.**
On a fresh Paris 4 text segment it separates wrong-sheet cells from right-sheet cells with **AUC 0.62 (95% CI 0.61-0.63)**.
The pass bar was 0.80 (CI low 0.75). Both controls behaved as they should, so this is a real negative, not a broken test:
- Scrambled input scores 0.50.
- Artificial one-sheet hops planted on the same surfaces are found almost perfectly (0.97).
The detector sees sharp, small, one-sheet jumps. The wrong-sheet stretches in the real fit are not like that, and it misses them.

An analogy for an energy engineer: the method is like a gauge that reliably catches a sudden step change in a signal but misses
slow drift. The real errors in this fit are mostly slow drift (or sit next to places where the reference trace itself is
unclear). Those are what we need to catch.

## What was tested
- **Fit:** the organisers' Paris 4 (Scroll 1) full-scroll spiral fit, generation 19. Windings w036-w040: 5 windings,
  all never scored before in this project.
- **Truth:** organisers' Scroll 1 text segment **20231007101619**, as published in the 2026 volume (20260411134726).
  It had never been used for trace or hop truth here. It passed a check that it lies on the organisers' predicted
  papyrus sheet (rule Q2 = 61.6, bar 15).
  - The labels used opt2's truth rules unchanged. A fit cell counts as "right" if it is within 4 vx of the text sheet
    at the winding's main turn. It counts as "wrong" if it is on another turn or 8 or more vx off.
  - The text sheet spans 5 turns, and each of w036-w040 lies on one of them.
  - Only on-papyrus cells were scored, because S1 already covers off-papyrus cells: 49,780 wrong-sheet cells vs 343,226 right-sheet cells.
- **Detector H1:**
  1. Along each fit cell's normal, find the nearest ridge of the organisers' m7 sheet prediction.
  2. Unwrap the offsets of neighbouring cells, using the sheet spacing (~13 vx), to get the fit's level in the sheet stack.
  3. Score each cell by how far its level is from the most common level within 600 vx.
  All choices were made on used data only: gen-19 w018-w022 against the Scroll 1 sheets 5753_* and v14.
- Preregistration: PREREG.md (sha256 2171e62a..., locked 18:28 UTC, before any truth on the test segment). Code hashes are
  in LOCK_code.sha256, and all frozen files still match.

## Numbers (results/score.json)
| | value | bar | verdict |
|---|---|---|---|
| AUC, wrong vs right sheet, on-papyrus cells | **0.624** [0.614, 0.634] | >= 0.80, CI low >= 0.75 | **FAIL** |
| control: profiles shuffled over cells | 0.503 | 0.40-0.60 | ok |
| positive control: 4 planted one-sheet hops (15x15 cells) per winding | AUC 0.974 (same cells unplanted 0.452); median score in planted cores +9.0 vx | AUC >= 0.75 and +4 vx | ok |
| position control (same score computed on the text sheet itself, no fit) | 0.735 | own - this >= 0.05 for "hop-specific" | not hop-specific |

Per winding (own / position control): w036 0.55 / 0.64, w037 0.70 / 0.80, w038 0.69 / 0.80, w039 0.68 / 0.83, w040 0.63 / 0.76.
Wrong cells that are 8 vx or more off the sheet: 0.58. Wrong cells on the sheet at another turn: 0.69.

## Why it fails (post hoc, no pass weight; results/posthoc.json, test_maps.png)
- The detector's level barely follows the truth offset on this segment: correlation -0.19 to -0.25. On the dev windings
  it was -0.5 to -0.6.
- On w036 a wide strip of the fit (~40 columns, ~800 vx) moves gradually 1-2 sheets off the text sheet. The level map
  shows nothing there. Two readings fit this, and these data cannot tell them apart:
  1. The fit drifts smoothly while the ridge tracking loses count.
  2. The 2023 trace (transformed, not re-traced) itself changes sheet while the fit stays on one predicted sheet.
- On w037-w039 the wrong cells are small scattered speckles: median patch ~100 cells, typical offset just over the 8 vx
  threshold. That is close to the truth's own noise.
- The same score computed on the text sheet itself predicts the fit's wrong cells better (0.73) than the fit's own score
  (0.62). Much of what any such score sees is "messy papyrus here", not "this fit hopped here". The dev data showed the
  same warning (0.70-0.74 vs 0.80-0.86).

## Dev history (no pass weight)
- Profile alignment of the m7 prediction (opt2 F3 style) barely tracks the truth offset (correlation -0.13).
- Density of ridge jumps reached 0.80-0.93 on dev, but another winding's map at the same angle and height scored the
  same. It measures position, not hops, so it was rejected.
- H1 on dev:
  - per unit 0.86 / 0.84 / 0.80 / 0.76 / 0.81, pooled 0.805
  - shuffled control 0.50
  - planted hops 0.83-0.95
  - window radius 20-60 cells changed the AUC by < 0.02

  Dev predicted a result near the bar; the test came out well below it.

## Deviations
None to the frozen run. The fallback segments were not needed, and no windings were excluded: w036-w040 were all fresh.
The window radius is 600 vx, wider than the "few hundred vx" first suggested. It was chosen on dev and stated in the prereg.

## What this means / what remains
- There is still **no validated way to flag on-papyrus wrong-sheet stretches** of a spiral fit. S1 (off-papyrus) is the only
  validated flag. Two dev searches (opt2 dev3, and this step) and one preregistered test now point the same way: local
  CT/prediction evidence around the fit mostly marks messy regions, not the fit's own sheet errors.
- What still works: H1 catches sharp one-sheet jumps (planted 0.97). It could serve as an "abrupt jump" warning, but it
  is not validated on real errors and should not be shipped as a hop map.
- To make progress, a test needs truth that is cleaner than a transformed 2023 trace (re-traced sheets, or hand-checked
  cross-sections). Different evidence is also likely needed: for example, sheet counting from the umbilicus with
  neighbouring windings held fixed, or the fit's own internal residuals. Still unused for hop truth: Paris 4 segments
  20231012184424, 20230929220926, 20231016151002, 20231022170901, 20231031143852, 20231106155351 and 20231221180251.
  All passed Q2, and some appear in r5's inventory for other uses. 20231007101619 is now USED.
- No letters, no reading claims.

## Files (this folder)
- PREREG.md (+ PREREG.sha256), LOCK_code.sha256, ruleq2.json
- results/: score.json (the one scoring), truth_summary_20231007101619.json, posthoc.json, near60.json, run_log.txt,
  dev_dryrun_w020.json
- test_maps.png (w038, w036: truth vs level vs score), dev_w020_crosssections.png
- code/: frozen pipeline (run_test.sh, hopdet.py, tstar.py, hop.py, prof.py, plant.py, run_unit.py, score_test.py,
  truth_gen.py + opt2 helpers), code/dev/ (dev scripts), code/posthoc/
- Big files (profiles ~1.5 GB, m7 cache) are in the ephemeral /home/user/r1/hop-detector/. Nothing needs the Mac copy.
