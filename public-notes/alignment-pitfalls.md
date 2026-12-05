# Three alignment pitfalls in scroll data

**Short version.** Three bookkeeping errors each made a working ink model return a blank, or made good public data look broken. We made the first two ourselves and withdrew results because of them. The third is about some public traces that belong to a scan frame that is not published. A fourth is geometric: on one scroll, smooth traces made at ~9 µm cross several thin sub-layers when read at 2.4 µm. Each is cheap to check, and a small open checker tool (surfcheck, MIT) runs the checks on public data, with regression cases for every number below.

## Pitfall 1: layer order

An ink model fed its layer stack in reversed depth order loses the ink. Nothing errors. The map just looks blank, or worse, still looks busy.

| Model and data | Forward order | Layers reversed |
|---|---|---|
| Organisers' `ink_canonical_2um` on PHerc0841 w00 (letters MO, against human labels) | AUC 0.960 | AUC 0.529 |
| v8-in on pasted human-labelled letters, PHerc0800 (8 patches, letter-shape AUC) | 0.782 | 0.491 |
| v8-in on pasted letters, PHerc1203 (6 patches) | 0.725 | 0.465 |
| v8-in on pasted letters, PHerc1451 (10 patches) | 0.688 | 0.486 |

The reversed check also works the other way, as a control. On a PHerc1203 region, `ink_canonical_2um` flagged 64% of the sheet as ink in forward order and 69% with the layers reversed, and the two maps were correlated (r 0.57). On PHerc0841 the same model gave 24% vs 4% (r 0.02). A model that "finds" as much ink with the layers reversed is reading sheet texture, not ink.

**How we hit it.** Our first "no letters on PHerc1203" result came from an orientation rule that was inverted, so every stack went in upside down. We voided the result.

**The rule.** On three segments with published layer stacks (PHerc0814, PHerc0139 w023, PHerc0841 w00), the published layer index runs along the negative mesh normal, toward the scroll centre. To orient a new trace, dot the mesh normal with the outward radial direction from the scroll centre (the published umbilicus, or an estimated centre). On those three segments this rule agreed with the published order, with the sign consistent on 96.5 to 100% of mesh cells.

**It changes from trace to trace.** On the 22 public PHerc1203 raw traces, the mesh normal points inward on 18 and outward on 4. No single setting is right for a whole scroll; work out the sign per trace. We do not recommend the sign of local curvature as a shortcut; in our checks it was often ambiguous.

**If unsure, run both orders** and report both. On a labelled segment the right order is obvious. On an unread scroll, a model whose output does not change when the layers are reversed is not reading ink.

## Pitfall 2: mapping between scans by image-size ratio

Moving labels or positions between two scans of the same surface by the ratio of image sizes put them about 100 µm off on PHerc0500P2. That is enough to invalidate any ink comparison built on transferred labels.

Median distance from the true point, moving positions from the 2.215 µm scan's surface canvas to the other scans of segment 20250825181859:

| How positions are mapped | To the 9.362 µm scan | To the 4.317 µm scan |
|---|---|---|
| Canvas index times image-size ratio | 101.8 µm | 41.1 µm |
| Best linear canvas map fitted between the two meshes | 4.6 µm | 8.5 µm |
| Mesh A through the published scan-to-scan transform, nearest point on mesh B | 3.8 µm | 5.4 µm |
| Same index on the "-t2" meshes, which share one grid | 3.3 µm | not tested |

**Why.** A mesh grid node sits at the centre of its cell, not at its corner. With a size ratio r between two grids, index i on one grid lands at about r·(i + 0.5) − 0.5 on the other, not at r·i. The offset grows across the canvas. Separately made meshes can also have their own grid origin, so for those only a fitted map or a 3D mapping is safe.

**How we hit it.** We reported that the published PHerc0500P2 meshes were displaced by about 100 µm between scans, and built a "long-gap scans lose ink" finding on labels moved this way. Both were our mapping error. Through the published transform the meshes agree to a few µm. We withdrew both claims. The ink comparison has not been redone with the correct mapping, so we make no claim about it.

**It is not specific to one scroll.** The same shortcut put PHerc0841 w00 labels 96.8 µm off in 3D when moved from the 2.403 µm to the 9.366 µm canvas. A correlation of the moved labels against the published prediction on that canvas peaks 62 µm away from zero (less than 97 µm because the prediction is blurred), which is a quick way to catch it. Our first PHerc1203 mapping between the 113 keV (9.362 µm) and 77 keV (2.403 µm) scans, a pixel-size ratio plus a hand offset, was off by 138 µm (median over 8 boxes); a refit from box phase correlation brought it to 9 µm.

**The rule.** Never map between scans by image-size ratio. Go through the meshes in 3D, or use traces that share one grid. Then check a nearest-point residual before using any transferred label. A few µm is expected; tens of µm means the mapping is wrong.

## Pitfall 3: traces in another scan frame

Eleven public PHerc1447 traces do not fit the only public PHerc1447 volume. They are not bad traces. They appear to belong to a reconstruction that is not published.

The volume is 20250521151220 (8.64 µm), scanned 2025-05-09. The eleven traces were created on 2025-05-02, a week before that scan, and up to 18.8% of their points lie beyond the last slice.

| Trace group | Traces | Trace normal vs sheet normal in the volume (median \|cos\|) | Reading |
|---|---|---|---|
| Created 2025-05-02 | 11 | 0.32 to 0.80 | does not fit this volume |
| Created 2025-07-02 and 07-03 | 3 | 0.99 | aligned |
| Created 2025-11-05 | 1 | 0.99 | aligned |
| Created 2026-09-28 (w058, w060, w062) | 3 | 0.97 to 0.98 | aligned |

A random direction gives about 0.5. The sheet normal is measured from the volume's own structure, so this test needs no labels.

**Two lessons.** First, check that a trace's creation date and coordinate range match the volume before rendering from it. Second, test your test on known-good traces: an earlier check of ours (does the trace land on a bright sheet ridge?) wrongly failed the good 2026 traces. The sheet-normal comparison above separates the groups cleanly.

**Open question for the data owners:** which reconstruction do the May 2025 PHerc1447 traces belong to, and is there a transform to the published volume?

## Pitfall 4: a smooth trace is not one sheet face at higher resolution

A trace made on a ~9 µm scan can look fine there and still not follow any single papyrus face when the same region is read at 2.4 µm. On PHerc1451 this was the likely root cause of our failed reads.

At 2.4 µm (78 keV scan), 1451's sheets are split into thin, wavy sub-layers (attached slices `p1451_E_slice.jpg` and `p1451_H_slice.jpg`, old trace in red). Our existing 1451 surfaces, traced on the 8.64 and 9.6 µm scans, are smooth curves through these layers.

| Surface, measured on the 2.4 µm scan | Share of points on one layer |
|---|---|
| Existing smooth traces (three surfaces) | 16 to 39% within 19 µm of a band centre (chance about 21%) |
| Same traces, re-centred block by block on the CT | 31 to 50% |
| A face tracker run on the 2.4 µm scan itself | 71 to 92% on one papyrus face (seams between sub-layer patches 7 to 15%) |

**What it does.** An ink model reads layers along the trace normal. If the trace crosses sub-layers, the stack mixes faces, and ink on any one face is diluted or replaced by the papyrus/air geometry of whatever the trace passes through. On real 1451 windows, even after face tracking, the organisers' 2.4 µm model marked on average 11% of the sheet as ink in normal layer order and 59% with the layers reversed (19 windows); on PHerc0841 the same numbers are 24% and 4%. A response that is larger with the layers reversed is a warning that the model is reading geometry.

**Why paste tests miss it.** A pasted-ink test transplants the donor's own slab, so the donor's ink sits on a clean face whatever the host trace does. A model can pass a paste test and still be unable to read the host's native surface.

**The rule.** Before reading a scroll that has a sharper scan, check on that scan what share of your trace lies on one face (for example, distance from each trace point to the nearest air-to-papyrus step along the normal). A share near chance means the stack is not one face.

## Checks to run before trusting a blank ink map

A blank map on an unread scroll means something only after these checks pass. surfcheck runs the first three.

1. **Frame check.** Trace date and extent fit the volume, and the trace normal agrees with the sheet normal in the volume (pitfall 3).
2. **Orientation check.** Compute the mesh normal against the outward radial direction and state which way the layer index runs. Run the model in both orders and report both (pitfall 1).
3. **Transfer check.** For any label or position taken from another scan, report the 3D nearest-point residual between the two meshes (pitfall 2).
4. **One-face check.** Where a sharper scan exists, measure how much of the trace stays on one papyrus face there (pitfall 4). Not in surfcheck 0.1.0.
5. **Known-ink check.** Run the same pipeline, unchanged, on a segment with human labels, and confirm the expected score before reading anything into the unread scroll. Better still, paste labelled ink into the unread scroll itself and check it comes back (see our blind pasted-ink test note).

## Files

surfcheck 0.1.0 (MIT): checks for orientation, transfer, registration, frame and labels, plus `cases/` with the eight regression cases behind the numbers above (all run on public data) and their saved outputs. Pitfall 4 numbers: `p1451_layer_coherence.json` (share on one layer per surface) and the 1451 result files attached to the blind-test note; slices `p1451_E_slice.jpg`, `p1451_H_slice.jpg`. The reversed-layer numbers come from separate saved score files: `ink_canonical_2um` results in `reversed-layer/` here, v8-in results with the blind pasted-ink test note.

## Credits

The organisers' scans, traces, labels, published transforms and the `ink_canonical_2um` model; the v8-in model (`YoussefMoNader/ink-8um-v8in`); PHerc1447 and PHerc0841 human ink labels.
