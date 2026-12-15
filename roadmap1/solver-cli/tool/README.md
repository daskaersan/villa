# vc-holefill

Fill the holes in a traced papyrus sheet (a Vesuvius Challenge `tifxyz` mesh) with a **global** solver that fits all
sheets in the neighbourhood at once, instead of growing the surface inward from the hole edge.

On holes punched into public traces (so the right answer is known), this solver ("solver A") put fewer filled cells on
the wrong papyrus sheet than the local tracer in villa (`vc_grow_seg_from_seed --inpaint`):

| test (holes punched into public traces, truth = the unpunched trace) | solver A | villa local tracer |
|---|---|---|
| 55 holes, PHerc0139 / 0814 / 0500P2, 9.4 um scans | **2.7%** wrong sheet | 6.5% (difference 3.8 points, 95% CI 1.3-6.7) |
| 46 new holes, PHerc0139 / 0814 / 1451 | **4.3%** | 8.0% |
| of which PHerc1451, 2.4 um scan read at ~9.6 um (15 holes) | **4.6%** | 6.9% (CI of difference -4.4 to -0.6 points) |
| small holes (disk radius 12 cells, ~4.6 mm across) | 1.3% | 3.5% |
| large holes (radius 25 cells, ~9.6 mm across) | 6.7% | 11.6% |

"Wrong sheet" = the filled point is more than 8 voxels from the true sheet along its normal, or no fill. Details,
controls and caveats: [docs/EVIDENCE.md](docs/EVIDENCE.md).

**Limits (read before use)**
- Established only on loosely wound, readable scrolls (PHerc0139, 0814, 0500P2) and on PHerc1451 at 2.4 um.
  **Not established on the tightly wound PHerc1203 and PHerc0800** (there it did not beat the local tracer, and the
  public truth traces are themselves unreliable). PHerc0841: only a small check (4 holes punched into one public
  trace: A 7.3% wrong sheet vs 41.3% for plain rim interpolation); not compared with the local tracer there.
- Tested hole sizes: round holes up to 1,961 cells (radius 25 cells, about 1 cm). Larger or very elongated holes are
  skipped by default (`--max-cells`, `--max-unknowns`) and listed in `holes.json`.
- Truth in all tests was a public machine/human trace, not a hand count of sheets.
- It needs the CT volume and the public surface prediction (m7) around every hole; it downloads them chunk by chunk
  into a cache (`--cache`, default `~/.cache/vc-holefill`) that only grows: about 2 MB per chunk, a 1 cm hole touches
  50-100 chunks. Delete the cache when done.
- Each hole is solved independently from the input mesh.
- Cost: ~1-2 min per small hole and ~10 min / 4 GB RAM per 1 cm hole on one CPU core. Tiny holes take seconds.
- Nothing here reads letters; it only places the surface.

## Install

```bash
python -m venv venv && . venv/bin/activate
pip install .            # numpy, scipy, pyamg, tifffile, requests, numcodecs  (pillow for `render`)
pip install pytest && pytest -q tests/     # offline tests, ~1 min
```

## Use

```bash
# list the holes and what would be done (no solving)
vc-holefill fill  segment.tifxyz filled.tifxyz --scroll PHerc0139 --dry-run
# fill (2 processes; big holes run one at a time)
vc-holefill fill  segment.tifxyz filled.tifxyz --scroll PHerc0139 --workers 2
# your own volume / prediction (OME-Zarr v2 uint8; URL, s3:// URL, public-bucket key or local folder)
vc-holefill fill  segment.tifxyz filled.tifxyz --volume https://.../volume.zarr --volume-level 0 \
                  --pred https://.../surface-prediction.zarr --pred-level 0
# pictures: CT on the mesh before/after, and a CT slice with the mesh row drawn on it
vc-holefill render filled.tifxyz holes.png --scroll PHerc0139
# self-test on public data (punch 6 holes into 2 public segments, fill, score; ~10 min on 2 cores, ~1 GB download)
vc-holefill selftest
```

Presets (`--scroll`): PHerc0139, PHerc0814, PHerc0500P2, PHerc0841 (punched-hole sanity check only), PHerc1451L2 (2.4 um scan at level 2:
convert the public raw traces first with `examples/fetch_1451_l2.py`), PHerc1203 / PHerc0800 (not established).
The mesh must be in the voxel frame of the chosen CT level.

### Output (`filled.tifxyz/`)
- `x.tif y.tif z.tif`: same grid, same dtype; filled cells get coordinates, everything else is unchanged (-1 = invalid).
- `holefill.tif` (uint8 per cell): 0 = untouched, 1 = filled by solver A, 2 = hole cell where the solver found no
  surface (left -1), 3 = hole cell in a skipped hole (left -1), 4 = filled by solver A but the hole failed the
  geometric QA below (treat as suspect; drop these cells if in doubt).
- every other per-cell layer of the input is copied unchanged.
- `meta.json`: the input meta with **`scale` = 1 / measured grid spacing** (columns, rows) and a recomputed `bbox`.
  villa's tracer and viewer read `scale` as the grid spacing; several public meshes carry a wrong value
  (e.g. meta saying 5.1 voxels on meshes whose real spacing is 20, or 22.3 voxels after a frame change where it is 17.7), which silently breaks downstream tools.
  The input value is kept under `vc_holefill.input_scale`.
- `holes.json`: every enclosed hole with size, bounding box, status (`filled`, `skipped` + reason, `not_selected`,
  `error`), solver statistics and cells filled.

A hole = a 4-connected region of invalid cells that does not touch the border of the grid (fully enclosed).

### Geometric QA flag (not validated against truth)
For every filled hole, `holes.json` gives `qa_jump_frac`: the share of neighbouring cell pairs (filled-filled and
filled-rim) that are more than 2 grid spacings apart in 3D. A fill that stays on one sheet keeps neighbours about one
spacing apart. On punched test holes this share was 0-0.1%. Holes above 5% (`--qa-jump`) are marked
`qa_discontinuous` and get layer code 4. `qa_rim_jump_frac` gives the same measure on the input mesh in a 2-cell ring
around the hole: many real holes (especially the 1-6 cell ones) sit on a tear or fold of the original trace, where no
fill can join both sides smoothly. This is a plain geometric check; how well it separates right from wrong fills has
not been measured. On the 2026-12-14 real-hole runs (below) the flagged fills we looked at were visibly wrong (the
fill loops across sheets, or the trace around the hole is already on two different sheets), and the unflagged ones we
looked at were plausible; that is an eyeball check of 14 holes (8 flagged, 6 not), not a measured error rate.

Real holes are harder than punched ones: they sit where the original tracer gave up (damage, folds, unclear sheets),
and their rims can be irregular. The published error rates above come from punched holes in clean areas.

### No per-cell confidence layer (on purpose)
A second solver (B3, prediction-only graph cut) agrees with A on 94-95% of cells, but where they disagree A was wrong on
only 8.8% of cells (vs 2.4% where they agree), and the disagreement flag caught only 16% of A's wrong cells (post hoc,
40,975 cells). That is not good enough to call a confidence measure, so this version does not write one.

## How it works (short)
Around each hole a block is resampled in a frame that follows a smooth interpolation of the hole rim (S0), with columns
along its normal (+-64 or +-96 voxels). In that block, sheet normals come from a structure tensor of CT + surface
prediction. Solver A finds one scalar field whose gradient follows those normals everywhere (sparse least squares,
algebraic-multigrid CG). Its level sets cannot cross, so all sheets in the block are fitted together, and the fill is
the level set that matches the rim. Nothing inside the hole is used except CT and the prediction.

### Difference from the research code
The research driver built the hole's frame with every other invalid cell in the hole's box (neighbouring holes,
segment edge) pinned at coordinate (0,0,0), which bends the frame when such cells lie within 2 cells of the hole.
That never happens for punched test holes (they keep a valid 2-cell ring), so the published numbers are unaffected,
but it does on real holes. vc-holefill treats those cells as free unknowns. `--legacy-frame` reproduces the research
code exactly.

## Real holes in public traces (2026-12-14)
Run on every enclosed hole (up to the size/budget limits) of 14 public traces. Real holes have no truth, so the only
quality signals are the punched-hole sanity check on the same traces and the geometric QA flag.

| scroll | traces | holes found | filled | cells filled | QA-flagged (code 4): holes / cells | punched-hole check (4 holes): A / rim interpolation / shuffled normals |
|---|---|---|---|---|---|---|
| PHerc0139 (9.4 um) | 9 | 14 | 13 (1 outside CT) | 25 | 10 of 13 / 15 of 25 (60%) | 1.4% / 33.6% / 34.2% wrong: pass |
| PHerc0814 (9.4 um) | 3 | 42 | 42 | 4,258 | 7 of 42 / 650 of 4,258 (15%) | 0.5% / 38.5% / 40.1%: pass |
| PHerc0841 | 3 | 0 (no enclosed holes) | - | - | - | 7.3% / 41.3% / 41.0%: pass |
| PHerc1451 (2.4 um, level 2) | 2 | 1,023 | 445 (holes <= 441 cells; rest not run, budget) | 27,469 | 14 of 445 / 1,560 of 27,469 (5.7%) | 0.0% / 12.7% / 13.4%: pass |

PHerc0139's public traces have almost no holes; the few there are 1-4 cells sitting on tears of the original trace,
which is why most are flagged. Solver time: tiny holes seconds, a 400-cell hole ~1-2 min, one core each.

## Tests
- `pytest tests/` - offline: hole detection, meta scale, local zarr reader, synthetic end-to-end fill (~1 min).
- `vc-holefill selftest` - public data, frozen pass rule (A within 3 points of the published 1.3% small-hole rate and
  S0 at least 10 points worse). Result on 2026-12-14: PASS, A 0.7%, S0 18.6% (6 holes, 2,646 cells).
- The fill is identical to the research driver it was cut from on 3 already-scored holes (wrong-sheet 25.9%, 5.2%,
  6.9%, all reproduced exactly; median fill-point difference 0.00004-0.00007 voxel, largest 0.0003 voxel).
- Offline tests: 2 passed (14 s).

## Licence
MIT (see LICENSE), the same licence as ScrollPrize/villa. Scroll data are subject to the Vesuvius Challenge data terms.
