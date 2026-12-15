# Spiral-fit score cards (S1 off-papyrus flag + text-segment truth)

A spiral fit turns a scroll scan into a stack of windings (one mesh per turn). Before anyone renders or reads a fit,
it helps to know, turn by turn, how much of it actually lies on papyrus and how often it jumps to the wrong sheet.
This folder gives that as a **score card per fit**, made by one script that works the same way for any fit.

## What the three cards say (short)

| fit | windings with S1 | on papyrus | likely off | truth: right sheet / off papyrus / wrong sheet |
|---|---|---|---|---|
| Paris 4 gen-19 (validated S1) | 5 of 126 (w018-w022) | 78-82% | 6-11% | 5753 + v14 rows: 66-77% / 10-12% / 12-22%; v8, v2 rows (doubtful truth): 32-35% / 9-11% / 54-59% |
| PHerc0211 armando-gaona (S1 set here) | 120 of 120 | 59% (w010-w099); 0.5% (w100-w129) | 24%; 34% | w037-w040: 31-81% / 6-45% / 14-35% |
| PHerc0826 rodriguescarson (S1 not validated) | 89 of 89 | 42% (inner w001-w030: 9%) | 26% (inner: 63%) | no truth: unknown |

## How to read a card

Each winding gets four shares that add up to 100% of its cells:

| colour | class | plain meaning |
|---|---|---|
| blue | **on papyrus** (ok) | the stretch of mesh around this cell sits on a papyrus surface |
| yellow | check | in between; look before trusting it |
| red | **likely off papyrus** | the stretch sits in a gap, air or mush, not on a sheet |
| gray | can't tell | no predicted papyrus surface within 40 voxels, so the flag has nothing to compare |

The flag is **S1** (from next-steps/opt2, round 2): for each mesh cell it looks along the mesh normal in the organisers'
m7 surface prediction and asks "is there a sheet right here, compared with the 40 voxels around it?", averaged over the
cells of the same stretch. The cut points (check above the 80th, likely off above the 90th percentile of S1 on
right-sheet cells) were set once on PHerc0211 and are the same for every fit.

**What S1 can and cannot see.** S1 finds mesh that is **off papyrus**. It is **blind to mesh that sits on papyrus but on
the wrong sheet** (a hop onto the neighbouring turn). So "on papyrus" is not "on the right sheet". A fit that hops
cleanly from sheet to sheet can score 100% on papyrus.

**Where the numbers come from, per fit (be careful with the difference):**
- **PHercParis4 (Scroll 1) gen-19 fit:** S1 is a *validated* off-papyrus measure here: on windings it had never seen it
  ranked off-papyrus cells against right-sheet cells with AUC 0.92 (1.0 = perfect, 0.5 = coin toss). Computed for the
  five windings with Scroll 1 text-segment truth that S1 can be run on cheaply (w018-w022); w035 and w041 have truth
  rows but no S1; the other ~119 windings are not computed (about 1 h per 5 windings on one core).
- **PHerc0211 (armando-gaona fit):** the cut points were *set* on this fit (w037-w040), so here they are a rule carried
  over, not an independent check; the truth rows are in-sample.
- **PHerc0826 (rodriguescarson fit):** cut points carried over from PHerc0211 (same scanner settings), **not validated on
  0826**: no text-bearing segment overlaps the fitted window. The per-cell S1 values are reused from opt2.

**Hop rates (only where truth exists).** Where the organisers have traced a text-bearing sheet (letters visible in its
ink map) through the fit, every mesh cell near that sheet is labelled. The card then gives, per winding:
- *right sheet*: the cell is on the text sheet, on the turn the winding mostly follows;
- *off papyrus*: off the text sheet and no papyrus surface within 3 voxels;
- *wrong sheet*: either on the text sheet one turn off (known), or off the text sheet but on some other papyrus (probable);
- and how many of each S1 flags (it should flag the off-papyrus ones and not the right ones; it is not expected to flag
  wrong-sheet ones).
Where no truth exists the wrong-sheet share is **unknown**, and the card says so.
"Wrong sheet, probable" is a per-cell test (some predicted papyrus surface within 3 voxels). The prediction also marks
sheet edges and crushed papyrus, so this share can include cells right next to a gap; treat it as an upper estimate.
The truth itself can be wrong too (a re-traced text sheet can sit slightly off its papyrus); each card lists the known doubts.

## Files

```
code/make_card.py       THE script: config -> card (card.csv, card.json, CARD.md, figure, per-winding maps)
code/sc_s1.py           computes S1 for any fit's windings from the public S3 volumes (+ tpoint, vol, tx, flags, f3,
                        s1, dv_src, features: the opt2 code, see code/README.txt)
code/sc_prof.py         m7 profiles only (for truth windings without S1)
code/truth_gen.py       truth labels from a text-bearing segment (opt2 truth.py rules, unchanged)
code/repro_auc.py       reproduction check: S1 on the exact fit cells gives opt2's AUCs again
code/assemble_vc3d.py   copies the fit's own x/y/z.tif + meta.json next to the layers -> VC3D-loadable tifxyz folders
code/configs/<fit>.json the inputs used for each card (paths are those of the build machine)
<fit>/CARD.md           the card: summary, caveats, truth table, per-winding table, figure
<fit>/card.csv          one row per winding (and per truth segment where a winding has two)
<fit>/card.json         same, plus pooled shares, thresholds, caveats, licence and attribution
<fit>/share_vs_winding.png
<fit>/maps/wNNN/        wrap_class.tif (0 none, 1 ok, 2 check, 3 likely off, 4 can't tell), s1_score.tif (-1000 = none),
                        mask_ok.tif (255 where ok), truth_class_<segment>.tif (0 none, 1 right, 2 wrong sheet known,
                        3 wrong sheet probable, 4 off papyrus). Same grid as the fit's own tifxyz.
```

**Ready to open in VC3D:** the truth windings PHerc0211 w037-w040 and Paris 4 w018-w022 ship with their x/y/z.tif +
meta.json already in `<fit>/maps/wNNN/` (small; both fits' licences allow it). PHerc0826 maps carry no geometry (CC BY-NC
fit: get the meshes from Hugging Face and run the line below).

To view any other winding in VC3D: `python3 code/assemble_vc3d.py <fit>/maps --tifxyz-root <folder with the fit's wNNN tifxyz>`
(PHerc0211, PHerc0826) or `--gen19 <folder with gen-19 tifxyz_normalized x/y/z.tif, meta.json and spiral-fit/windings.tif>`
(Paris 4), then open `<fit>/maps/wNNN` as a surface. Copy mask_ok.tif to mask.tif to show only the "ok" cells.
Whether VC3D lists the other tifs as extra channels depends on its version (not checked); any tool can read them.

To make a card for another fit: run `code/sc_s1.py MESHDIR CTKEY PRKEY OUTDIR w001-w089` (zarr keys on the public bucket:
the CT volume level matching the mesh frame and the m7 surface prediction), write a config like configs/*.json
(add truth_units if a text segment crosses it; truth from opt2 truth.py / truth_gen.py), then
`python3 code/make_card.py config.json OUTDIR`. Cost: about 1 s per 128^3 block of volume the fit passes through, on one core.

## Licences and credit
- PHerc0826 fit: rodriguescarson, Hugging Face `rodriguescarson/eligible-scroll-spiral-fits`, **CC BY-NC 4.0**. Only
  derived per-winding numbers and per-cell maps are here, no mesh geometry; non-commercial use, credit rodriguescarson.
- PHerc0211 fit: Armando Gaona de Stefani, github `armando-gaona/pherc0211-first-letters-free-compute`, MIT.
- Paris 4 fit, text segments, CT and m7 predictions: Vesuvius Challenge open data (organisers' terms).
- S1, the score card code: this project (next-steps/opt2, roadmaps/r1/scorecard).
