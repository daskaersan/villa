# Result: are the PHerc1447 donor traces w058 / w060 / w062 on their papyrus sheet?

2026-12-03. Cloud only, public data, nothing posted. No claim about letters or ink. Pre-registration: `PREREG.md` (hash in `SHA256SUMS`, amendment A1 logged).

## Short answer
- **Pre-registered test: VOID, twice.** At 8.64 µm in this compressed scroll (one wrap ≈ 14 vox ≈ 120 µm, sheet ≈ 8-10 vox), my per-point (v1) and per-patch (v2) "distance to the CT sheet peak" metrics did not move when I planted ±3 / ±6 vox shifts. A metric that can't see a planted shift can't clear or convict a trace, so I don't use them for the verdict.
- **Exploratory evidence (labelled as such, with controls and planted shifts built in).** All three traces sit on their own sheet *on average*. There is no systematic parallel offset (best global shift +0 to +1.5 vox) and they do not touch each other (wrong wrap not seen). **But their depth inside the sheet drifts across the trace.** Over regions a centimetre or more across, the trace sits on the inner side of the sheet in some places and on the outer face or just off it in others: about ±4-6 vox (35-50 µm). The auto-grown 1447 traces sit at one fixed depth; the donors do not.
- **In the labelled regions the donors were cut from, they are better than the whole-trace average:** the CT sheet peak is within 4 vox of the trace in 86% (w058) and 94% (w060) of 1.7 × 2.9 mm windows. The whole traces score 70-73%.
- **Consequence for the pasted-ink tests (pre-registered rule A1): WEAKENED, not compromised.** The paste builders' "sheet peak within ±4 layers" rule finds an interior peak in 77% of ink-donor windows (w058 72.5%, w060 82.5%; 143 windows). The bar for "unaffected" was ≥ 90%. Sham windows do worse on w058 (54%) than ink windows (72.5%), so ink and sham donors are not centred equally well.

## Verdict per trace
| Trace | Pre-registered | Exploratory verdict | Sheet peak within 4 vox, whole trace (published render, 95% CI*) | Within 4 vox in labelled mask (HF render) | Best global shift vs m7 |
|---|---|---|---|---|---|
| w058 | VOID | on its sheet, no global offset, depth wanders | 0.73 (0.71-0.74) | 0.86 (258 windows) | +1.5 vox |
| w060 | VOID | same | 0.71 (0.69-0.73) | 0.94 (164 windows) | +1.5 vox |
| w062 | VOID | same (has no labels, so it is not a donor) | 0.70 (0.68-0.72) | n/a | 0.0 vox |
| 1447 auto-grown controls (4) | n/a | reference | 0.99, 0.93, 0.94, 0.71 | n/a | 0 to +0.5 |
| 0841 w00 (hand-made, reads at AUC 0.89) | n/a | reference | 0.76 (0.74-0.79) | n/a | −1.0 |

*Windows overlap, so these CIs are optimistic. If a trace's depth were random, about 0.57 of windows would score (wrap ≈ 14 vox).

Other numbers (`results.json`):
- **Whole-trace mean profile.** In the controls the trace-aligned window profile shows a sheet peak 1.8-3.0 vox outward of the trace and a gap 4-5 vox inward, with 20-35 gray of contrast. In the donors it is almost flat (4-5 gray), because regions with opposite offsets cancel (`fig/fig_profiles_shiftscan.png` left; maps in `fig/fig_window_offset_maps.png`). In the labelled mask the donors show the same shape as the controls (peak about −2 vox, gap +4.5 vox).
- **Share of patches with the m7 ridge within 2 vox.** Donors 0.29-0.38; auto-grown controls 0.90-0.96; 0841 w00 0.39. Planted ±3 / ±6 vox shifts lower the donors' share (for example w060: 0.38 falls to 0.13-0.27), so the published position is the best one, not an offset one.
- **Neighbouring wrap.** Points within 4 vox of another donor trace: 0.04%, 0.04% and 0.19%. Median distance between donors is 24-27 vox, about two wraps (w059 and w061 lie between them).
- **surfcheck 0.1.0** (`surfcheck_runs/`):
  - frame: PASS on all three (|cos| 0.98 / 0.98 / 0.97).
  - orient: PASS on all three. NS = −1, and the published layers run toward the centre. The HF geometry also gives NS = −1.
  - labels on w058 / w060: size PASS, coverage PASS (100%), offset WARN, because the v8-in prediction's correlation peak is too weak for that test.

## Why the old ridge test failed w058 / w060 / w062
I re-ran `hole-filling/improve/code/align.py` exactly as written (20 random 8×8 patches, ridge ≥ 100 within ±2 of ±6, 60% gate).
- With the right 1447 prediction, the auto-grown controls score 79-94% and the donors 23-48%.
- The wrong-prediction hypothesis (its default `pred()` is PHerc0814) can't explain the result: the 0814 prediction gives 5-20% for every trace, controls included. The plateau tie-break changes results by ≤ 0.1.

So the test reported something real, but it measured "was this trace grown on the m7 prediction". The auto-grown traces were grown on that prediction, so they pass by construction. The hand-made 0841 w00, a readable segment, scores like the donors. That is a false FAIL as an on-papyrus test. What the donors really show is depth drift within the sheet, not an offset of the whole trace.

## What it means for the pasted-ink tests
- The donors' labels are not displaced sideways. An offset along the normal does not move a label in the plane, and no wrap swap was found.
- What is degraded is the depth centring of the pasted slab. In about a quarter of ink-donor windows the peak search hits its ±4 edge, so the slab is centred up to ~4 vox from the sheet peak. The ±10 vox slab (full weight to ±8) still contains the trace layer, so the ink material is moved. It may be moved off-centre in depth relative to the host's sheet.
- Practical effect: a method that misses pasted 1447 ink may partly be reacting to depth mis-centring. Shams on w058 are mis-centred more often than ink windows, so ink-vs-sham comparisons from w058 carry a small confound.
- Cheap fixes for future sets:
  - Re-centre each donor window on its own window-mean CT peak, searched within ±7 rather than ±4.
  - Or take donors only from windows where the ±4 peak is interior. That is 72-83% of the current pool, chosen by label and CT only, with no model scores.
- I checked the fold-in rule (`fold-in/code/paste_build.py`). The referee's v5 / v6c / v7 builders are described the same way ("±10 vox slab around the donor's sheet peak"), but I did not open their code or keys.

## Caveats
- Both pre-registered rules were void, and everything in the verdict is exploratory. Its design was chosen after the v1 numbers were seen; the controls and the planted shifts are what keep it honest.
- "Sheet peak" means the brightest structure in a window-mean CT profile. At 8.64 µm two touching wraps can merge, so a peak ±6-7 vox away could belong to the neighbouring wrap.
- The 1447 controls are auto-grown, so they flatter any measure based on m7.

## Files
- `PREREG.md`, `results.json`, `fig/`, `surfcheck_runs/`
- `code/`:
  - profiles.py: sampling
  - analyze.py: v1
  - analyze_v2.py: v2
  - shiftscan.py
  - svcheck.py, rectcheck.py: window level
  - pastecheck.py: A1 consequence
  - ridgetest.py
  - figs.py
  - zr.py
- `SHA256SUMS`
