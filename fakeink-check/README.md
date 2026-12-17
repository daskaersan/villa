# fakeink-check

A false-alarm check for Vesuvius Challenge ink models. One command answers two questions about a model:

1. **Does it react to realistic thin ink?** (E2: "ink beats its sham")
2. **Does it stay quiet when papyrus is merely edited the same way, with no ink added?** (E1: "the sham looks untouched")

It says nothing about real ink on any scroll and claims no letters. It tests a model, not a scroll.

## How it works (plain words)

- 16 blank, unlabelled windows ("hosts") of public 2.4 um surface volumes from three scrolls: 5 on PHerc0500P2,
  5 on PHerc0139 (segment w044), 6 on PHerc1667 (segment w018). Each is 109 layers x 1216 x 896 px.
- Each host gets one random set of 8 pen-stroke shapes (fixed seeds) and three versions:
  - **unpasted**: the host as it is;
  - **ink**: the host plus what real labelled ink adds on top of its local papyrus (the "residual" of real ink,
    taken from 14 labelled PHerc0009B windows), laid along the strokes on the host's own written face;
  - **sham**: the host plus the residual of real *non-ink* papyrus, laid along the same strokes by the same machinery.
- Your model makes one 2D map per version (48 maps). Each map is scored against the stroke mask with a shape test
  (rank AUC; nulls = other hosts' masks in 4 flips + 300 far shifts).
- Bars (fixed on 2026-12-07 as "Amendment E", unchanged):
  - **E1** (sham looks untouched): |mean AUC sham - unpasted| <= 0.03; sham > unpasted in at most 75 % of hosts;
    sham shape-test passes <= unpasted passes + 2.
  - **E2** (sees thin ink): ink > its own sham in at least 13 of 16 hosts.
- Two extra controls (see `controls.py`, bars frozen before any model was scored):
  - **shifted label**: the stroke mask moved by half a window, off the strokes: the ink advantage must vanish;
  - **reversed layers**: the ink and sham stacks fed upside down: the ink advantage should shrink (applied as a bar only
    if the reference model meets it; otherwise reported as descriptive). Calibration result (2026-12-15): the reference
    ink_canonical_2um keeps a reversed gap of +0.033 vs +0.050 forward, so it does NOT meet the bar, and the reversed
    control is descriptive only for every model.

Everything is rebuilt from public data and checked with sha256: the 30 windows (14 donors + 16 hosts) and all 64 paired
arrays must match the reference build exactly, or the run stops.

## Install and run

```
pip install ./fakeink-check            # numpy, scipy, requests; torch for real models
fakeink-check selftest                 # synthetic data only, ~5 min, must print SELFTEST PASSED
fakeink-check run --model ink_canonical_2um --opt ckpt=/path/r152_3ddec_v2_l5_epoch13.ckpt
```

The first `run` downloads ~3.5 GB of public windows (Vesuvius Challenge open-data bucket, about 1 min on a fast line),
builds the ink / sham libraries (~6 min) and the 48 paired stacks (~6 min with 2 processes). All of that is cached
(~6.5 GB in `~/.cache/fakeink-check`, or `--cache`). Later runs go straight to inference. The result is
`fakeink-runs/<model>/RESULT.txt` and `RESULT.json` (all per-host numbers, timings), plus the 48 maps.

Runtime is set by your model. Measured on a 4-core cloud CPU (Intel Sapphire Rapids, no GPU), 4 worker processes x
1 thread, see RESULT.md in the project folder for the exact numbers:
- 9 um readers (reader-v3 family, ink_9um, nestorvfx): a few minutes for all 48 stacks;
- organisers' 2.4 um ink_canonical_2um: about 1.5-2 hours in exact fp32 (30 tiles of 62 x 256 x 256 per stack);
- Hecate 2.4 um at stride 256: 61 min; Hecate 9.6 um at its default stride 32: about 42 min.
The 1-hour laptop target is met for 9 um readers, not for the big 2.4 um models on a CPU in fp32.

## Your own model: a small adapter

```python
# my_adapter.py
import numpy as np
from fakeink_check.adapters.base import Adapter

class MyModel(Adapter):
    name = 'my-model'
    def load(self):                     # once per worker process
        self.net = ...                  # build + load weights (self.opts holds --opt key=value pairs)
    def predict(self, stack, ctx):      # stack: uint8 (109, 1216, 896), papyrus at low layer index,
        ...                             # written face near layers 54-71, air above; return float32 (1216, 896)
        return ink_map
```
`fakeink-check run --model my_adapter.py:MyModel --opt ckpt=...` (the file is imported: only use code you trust).
- A 3D model: return the max over the shell around the face (e.g. `find_face(stack)` - 12 .. + 6 layers).
- A 9 um model: resample inside the adapter and return the map on the 1216 x 896 grid. The built-in 9 um adapters
  mean-pool 4 x 4 x 4 (layers 20..87 -> 17 layers of ~9.6 um, the organisers' recipe for 2.4 um volumes) and
  upsample the map x4. The check was designed and calibrated at 2.4 um; at 9.6 um the pasted ink is about one voxel
  thick, so a 9 um FAIL E2 may simply mean the ink is below that model's resolution.
- Do not undo the layer order: for the reversed control the harness itself passes `stack[::-1]`.

Built-in adapters (`fakeink-check list-models`): ink_canonical_2um, hecate-2.4um, hecate-9.6um, reader-v2, reader-v3,
reader-v3-DR, reader-v3-DR_SL_5050, reader-v4, reader-pu-deconly-soup50, ink9um-dense, ink_9um-seed42/43,
nestorvfx-A/B/C/D/D1 and the three toy models. (`list-models` also prints v8-in, but its adapter file is not in 0.1.0;
`--model v8-in` stops with an import error.) Weights and
third-party network code are not bundled; each adapter's docstring says where they come from and which `--opt` it needs.

## Honest limits
- The ink library comes from one scroll (PHerc0009B, a strong crust). Ink on other scrolls may differ.
- 16 hosts is a small sample: a model whose ink beats sham in 81 % of windows passes E2 only ~65 % of the time.
  Shrinking the set makes it worse (8 hosts would triple the false-pass rate of a model that ignores ink), so the
  window set is fixed at 16.
- The reference model passes E2 exactly at the bar (13/16). Per window, it cannot tell real-strength thin ink from
  nothing; the effect only shows as a paired shift over many windows.
- A PASS means "responds to realistic thin ink and not to pasting" on these 16 windows. It does not validate a model
  for reading, and a FAIL does not prove a model cannot read real text.

## Licence
MIT (this package). The synthink stroke generator is the project's own code. Data: Vesuvius Challenge open data
(CC BY-NC 4.0). Model weights and model code belong to their authors (see each adapter).
