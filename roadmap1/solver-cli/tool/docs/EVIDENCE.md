# Evidence behind vc-holefill (solver A)

All tests: round holes punched into public traces; the unpunched trace is the truth; every hole cell is scored once.
Wrong sheet = filled point > 8 voxels from the truth along the truth normal, or no fill. Each test was preregistered
(rules and code hashes frozen before any run) and scored once. Source reports in the project archive:
`next-steps/opt5/RESULT.md` (test 1) and `next-steps/opt5/step3/RESULT.md` (test 2), with per-hole JSON files.

## Test 1 (2026-12-13): 55 fresh holes, 16 never-used traces (PHerc0139 32, PHerc0814 20, PHerc0500P2 3; 40,975 cells)
| method | wrong sheet | on sheet within 3 vox |
|---|---|---|
| straight rim interpolation (S0) | 38.4% | 35.6% |
| villa local tracer (`--inpaint`) | 6.5% | 74.4% |
| **solver A** | **2.7%** | **76.9%** |
| second solver B3 (prediction-only graph cut) | 8.1% | 73.0% |
| solver A with randomly shuffled normals (control) | 38.6% | |
A minus local = -3.8 points, 95% bootstrap CI [-6.7, -1.3]. A and B3 put 95% of cells on the same sheet.
Per scroll (local / A): 0139 7.6 / 3.3%; 0814 1.2 / 0.8%; 0500P2 (3 holes) 18.6 / 5.1%.

## Test 2 (2026-12-14): 46 new holes (PHerc0139 25, PHerc0814 6, PHerc1451 15; 35,486 cells)
| method | all | 0139 | 0814 | 1451 (2.4 um scan) |
|---|---|---|---|---|
| **solver A** | **4.3%** | 4.2% | 3.6% | **4.6%** |
| villa local tracer | 8.0% | 9.4% | 4.0% | 6.9% |
| S0 | 40.8% | | | |
A vs local on 1451: -2.3 points, CI [-4.4, -0.6]. Shuffled-normal control 41.1%. A/B3 agreement 93.8%.
Small holes (r = 12 cells) A 1.3% vs local 3.5%; large holes (r = 25) A 6.7% vs local 11.6%.
A combined global+local rule added nothing over A alone.
Note: the first scoring of test 2 was invalid for the local tracer on 5 traces because their meta.json `scale` did not
match the real grid spacing (villa reads it as the spacing). vc-holefill always writes scale = 1 / measured spacing.

## Not established
- PHerc1203 / PHerc0800 (tight scrolls, 50 holes): A 22.2% vs local 26.4%, CI [-11.8, +3.1] points - no shown benefit;
  the public 1203 traces sit on a predicted sheet only ~59% of the time, so the truth itself is weak there.

## This package (2026-12-14)
- Identical output to the research driver on 3 already-scored holes (0139 r12 25.9% wrong, 0814 r12 5.2%, 0139 r25
  6.9%): same wrong-sheet numbers, fill points within 0.0003 voxel.
- Self-test (frozen rule, new segments PHerc0139 w058 and PHerc0814 20250930083742, 6 r12 holes): A 0.7%, S0 18.6%: PASS.
- Punched-hole sanity check on one step-2 trace per scroll (4 r12 holes each, frozen rule A <= 10% and both controls
  >= 10 points worse): PHerc0139 1.4%, PHerc0814 0.5%, PHerc0841 7.3%, PHerc1451 (2.4 um) 0.0% wrong sheet; rim
  interpolation 12.7-41.3%, shuffled normals 13.4-41.0%. PASS on all four.
- Real holes (no truth): 500 holes filled in 14 public traces; geometric QA flags 10/13 holes in PHerc0139 (all 1-2
  cells on tears of the trace), 7/42 in PHerc0814 (15% of filled cells), 14/445 in PHerc1451 (5.7% of filled cells).
