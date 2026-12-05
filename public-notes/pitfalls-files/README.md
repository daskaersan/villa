# surfcheck: pre-flight alignment checks before an ink run

A blank ink map on an unread scroll only means something if the surface, the volume, the layer order and the labels all line up. When one of them does not, nothing errors. The model just returns a blank map, or good data starts to look broken.

`surfcheck` runs five cheap checks before any ink run. Each one comes from a real mistake we made on public Vesuvius Challenge data, and each mistake is a regression case below.

| Check | Question it answers | The mistake behind it |
|---|---|---|
| `orient` | Which way must the layer index run for this trace? | The PHerc1203 face rule was inverted, so every stack went in upside down. A reversed stack drops reader-v3 from AUC 0.89 to 0.57 on held-out PHerc0841 w00. |
| `transfer` | Do points or labels moved between two scans land on the same 3D point? | PHerc0500P2 labels were moved between canvases by image-size ratio. That put them ~100 µm off and produced a false finding, which we withdrew. |
| `register` | Does an affine between two volumes really line up the image data? | Our home-made PHerc1203 113 keV → 77 keV mapping was off by ~130 µm. |
| `frame` | Does this trace belong to the volume it is rendered from? | 11 public PHerc1447 traces predate the only public scan and do not fit it. An earlier ridge test also failed good traces. |
| `labels` | Is a label image on the canvas it claims to be on? | This catches the same ratio slip from the label side, with an offset scan against a prediction. |

Each check prints `PASS`, `WARN`, `FAIL` or `SKIP` with its numbers and, when it fails, what to do. The exit code is 0 for pass, 1 for warn and 2 for fail, so you can gate a pipeline on it. `--json out.json` writes the full report.

## Install

```
pip install -e .            # numpy, scipy, tifffile, pillow
pip install zarr fsspec aiohttp   # only for zarr v3 label stores (bucket ink-labels/*.zarr)
```

Paths can be local, `https://…`, `s3://vesuvius-challenge-open-data/…`, or bare bucket keys such as `PHerc1203/segments/…`. Only the chunks that a check touches are read. They are cached under `~/.cache/surfcheck` (override with `SURFCHECK_CACHE`). The bucket catalogue (`metadata/history/<latest>/metadata.json`) supplies published affines, voxel sizes and scan, volume and trace dates.

## The checks

### orient: layer order

```
surfcheck orient --surface <tifxyz> [--umbilicus <json|txt>] [--volume <zarr|id>] [--ns ±1] [--layers <surface-volume zarr>]
```

* **Convention.** Published layer stacks have their index increasing **toward the scroll centre**. We confirmed this from the data on PHerc0814, PHerc0139 w023 and PHerc0841 w00. A renderer that samples `P + d·NS·n` for layer `d`, with `n = ∂P/∂col × ∂P/∂row`, therefore needs `NS = −sign(n · r_out)`.
* **Rule.** The check takes the mesh normal and dots it with the outward radial direction from the scroll axis. It uses the published umbilicus when there is one. Otherwise it estimates the axis from a coarse level of the volume and treats it as ±400 vox uncertain. The decision is made again with the centre moved by that uncertainty in 8 directions, and it must not flip.
* **Never use curvature.** The local curvature sign is reported only as a warning. On the 1203 traces it disagreed with the radial rule in 28–63% of blocks.
* **`--ns`** compares the NS your renderer uses against the rule, and FAILs if your stack would come out reversed.
* **`--layers`** renders our own layers from the volume and finds which way the published stack runs. This is an independent check from the data.

Fragments have no scroll axis. For them, use `--layers` or score both layer orders.

### transfer: moving positions between scans

```
surfcheck transfer --mesh-a <tifxyz on scan A> --mesh-b <tifxyz on scan B> [--affine <3x4 json>] [--map ratio|same-grid|a,b,c,d,e,f]
```

* The check maps every node of mesh A through the published affine (or yours) into scan B. It then measures the exact nearest-point distance to mesh B, using Gauss-Newton on the bilinear surface so there is no chord error from the coarse grid.
* It fits the best linear canvas map A→B and reports its coefficients and how far it lands from the true point.
* With `--map` it measures where your own mapping lands. `ratio` is the image-size-ratio rule. `same-grid` is for meshes that share one uv grid, such as the `-t2` meshes.
* Thresholds, in units of the coarser voxel: PASS up to 1.5 voxels, WARN up to 3, FAIL beyond.

### register: is an affine between two volumes right?

```
surfcheck register --vol-a <zarr L0> --vol-b <zarr> --level-b 2 [--affine <json>] [--surface <tifxyz in A>] [--boxes 8]
```

The check cuts 96³ boxes from A, either along a surface or on bright papyrus voxels of a coarse level. It resamples B through the affine onto the same grid and measures the residual shift with 3D phase correlation, refined to 1/16 voxel by NCC. PASS means a median residual of at most 1 voxel and a maximum of at most 2. When it does not pass, the check prints a least-squares corrected affine fitted from the box shifts. Verify that corrected affine with another run before you use it.

### frame: does the trace belong to this volume?

```
surfcheck frame --surface <tifxyz> [--volume <zarr|id>] [--patches 12]
```

* **dates**: a trace created before the scan of its volume cannot have been traced in it (FAIL). One created after the scan but before the volume export was traced on a preliminary reconstruction (WARN).
* **extent**: the fraction of trace points outside the volume.
* **sheet**: the papyrus sheet normal in the raw volume (the dominant eigenvector of the 3D structure tensor, with σ 1.5 / 4 vox) against the trace normal, over random patches of the trace.
  * A trace in this frame follows the sheets, giving |cos| ≈ 1 even when it sits a few voxels off the sheet centre.
  * A trace in another frame cuts across them, giving ~0.5.
  * PASS needs a median of at least 0.9. FAIL is a median below 0.75.
  * On PHerc1447 the 7 good traces score 0.97–0.99. The 11 May-2025 traces score 0.32–0.80: ten FAIL and one WARNs (0.80, from a single patch with data).

### labels: label canvas

```
surfcheck labels --labels <png|tif|zarr> --level <pyramid level> --surface <tifxyz> [--pred <prediction on the same canvas>] [--mask <supervision>]
```

* **size**: the label image matches the mesh's render canvas, within one grid step.
* **coverage**: ink pixels lie on valid mesh cells.
* **offset**: a masked, high-passed cross-correlation of labels against a prediction over shifts up to ±32 px. A correct canvas peaks at (0, 0). A peak elsewhere means the labels or the prediction were moved with the wrong mapping, and any score computed with them is invalid. Find the mapping error with `transfer` rather than shifting the labels by the peak. If the prediction carries too little ink signal for a clear peak, the check says so (WARN). The peak detects a slip but understates its size, because the prediction is blurred: on PHerc0841 w00 the ratio slip peaks at 62 µm, while `transfer` measures 96.8 µm. Quote `transfer` for the size of a mapping error.

`surfcheck.checks.labels.resample_to_canvas` moves a label image between canvases with the fitted map from `transfer`.

### preflight: all of it from one run spec

```json
{"surfaces": [{"surface": "PHerc1203/segments/raw/auto_grown_20250923163217042",
               "volume": "20250820131727",
               "umbilicus": "PHerc1203/representations/umbilicus/20250820131727-umbilicus-20260924035533.json",
               "ns": 1}],
 "transfers": [{"mesh_a": "…-on-20250526151718-2.215um.tifxyz", "mesh_b": "…-on-20250820143440-9.362um.tifxyz", "map": "ratio"}],
 "registrations": [{"vol_a": "…9.362um….zarr", "vol_b": "…2.403um….zarr", "level_b": 2, "affine": "my_affine.json"}]}
```

`surfcheck preflight run.json --json report.json`

## Regression cases (our real mistakes, public data)

`python cases/run_cases.py` runs them. It needs network access and reads a few hundred MB of chunks. `python -m pytest tests -q` runs the offline unit tests on synthetic data.

| Case | What happened | Checker |
|---|---|---|
| `orient-1203-inverted-rule` | PHerc1203 trace 3217042 (hand-oriented NS=+1, later confirmed). The old batch.py rule gave the opposite NS for every trace, so all its 1203 stacks went in upside down and the first "no letters on 1203" result was void. | as expected |
| `orient-1203-all-raw-traces` | All 22 public PHerc1203 raw traces with the published umbilicus: the rule gives a per-trace NS (both signs occur, so no single global NS is right). The old inverted rule fails every trace. | as expected |
| `orient-vs-published-stacks` | Ground truth for the convention: on three segments with published layer stacks, render our own layers and find which way the published index runs. The radial rule (automatic centre, no umbilicus) must predict it. | as expected |
| `register-1203-130um` | PHerc1203 113 keV (9.362 um) -> 77 keV (2.403 um). Our first mapping (pixel-size ratio + hand offset) was off ~130 um; M3 refitted it from box phase correlation. The checker must fail the old mapping and pass the refit. | as expected |
| `transfer-500P2-size-ratio` | PHerc0500P2: labels on the 2.215 um canvas were moved to the 9.362 and 4.317 um canvases by image-size ratio. That is ~100 / ~41 um off; we built (and withdrew) a "long-gap scans lose ink" finding on it. The published meshes agree through the published affine to 3-5 um. | as expected |
| `frame-1447-traces` | PHerc1447: 11 public traces from 2025-05-02 predate the only public scan (2025-05-09) and do not fit the volume; 7 later traces do. An earlier ridge test wrongly failed the good 2026 traces w058/w060/w062. | as expected |
| `labels-0841-transfer` | PHerc0841 w00: human labels on the 2.403 um canvas moved to the 9.366 um canvas, checked against the published reader-v3 prediction there. The fitted (3D) map must line up; the image-size ratio map must not. | as expected |
| `labels-500P2-own-canvas` | PHerc0500P2: published labels against the published prediction on the same 2.215 um canvas must peak at zero; the same labels moved by the ratio-map error (+7.6, +7.7 px on the 9.362 canvas = +32 px here) must fail. | as expected |

Full numbers per case: [cases/RESULTS.md](cases/RESULTS.md).

## Limits

* The radial rule needs a scroll axis, and it is only as good as the centre near the core. Inside the centre uncertainty radius the check SKIPs or WARNs. Supply the umbilicus there.
* The sheet test needs sheet structure. In crushed or fused regions the anisotropy is low and the check can WARN on a good trace. It reports the anisotropy so you can tell the two apart.
* The label offset test is only as sharp as the prediction. A prediction with no ink signal gives no peak (WARN), which is not a pass.
* `register` measures residuals where the boxes are. An affine fitted on one z range can drift outside it, so place boxes where you will render (`--surface`).

## License

MIT.
