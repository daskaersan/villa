# A blind pasted-ink test: when does a blank ink map mean anything?

**Short version.** An ink model run on an unread scroll often returns nothing. That blank can mean "no ink here" or "this model cannot see ink on this scroll". We built a referee-run test that tells the two apart: real, human-labelled letters are pasted into the unread scroll's own CT volume at places only a referee knows, and we check whether the unchanged model gets them back.

In a pre-registered run with label-only donors, the public v8-in model recovered the pasted letter shapes on PHerc0800 (6 of 8 patches) and PHerc1203 (4 of 6), and narrowly missed on PHerc1451 (5 of 10, bar 7). Its unpasted twins and reversed-layer runs stayed at chance on all three. The pre-registration needed all three scrolls, so v8-in is **not confirmed** as a detector on these scrolls. The same test then showed that a common candidate-picking step (a pixel threshold set from control maps) found **none** of the pasted letters that v8-in's map clearly carries. Later work (below) showed the v6c pass is **key-aided**: given the letter mask, v8-in's map agrees with it, but without the mask no rule we tried, including a classifier trained with the key and a whole-letter paste test, can find the pasted letters among the sheet's own texture. Six other public 9 µm readers did no better on the same sets. **No letters have been read, and nothing here says any scroll is blank.**

## Why the test is needed

If a model cannot recover real ink pasted into this scroll's own sheet, its blank on this scroll says nothing about whether ink is there. The closest public controls we know of are shifted-label and reversed-depth checks on a model's own training scroll. Those show a model is not reading noise. They do not show it can see ink on a different scroll.

## Recipe

Each element is here because an earlier version of the test failed without it.

| Element | What we do | Why |
|---|---|---|
| Donors | Human-labelled ink only (PHerc1447 windings w058 and w060). Rectangles are picked by the label alone, with a fixed random seed. | A donor filter that uses any tested model's scores biases the test toward that model (see Mistakes). |
| Paste | Rectangles of about 200 x 330 voxels (about 1.7 x 2.9 mm), a slab of ±10 voxels around the donor sheet centre, rescaled to the host's papyrus and air grey levels, blended with edge and depth tapers, placed on a traced host sheet at 1x amplitude. | Thinner slabs (±4) left the host's own sheet face in place. Small patches lose the context the models rely on. |
| Shams | Same size, slab, rescaling and seams, cut from donor sheet with zero labelled pixels. | A model that reacts to foreign material or seams would flag shams too. |
| Unpasted twin | The same windows scored on the untouched volume, with the same letter masks. | The letter-shape score there must be at chance, or the test is reading host texture. |
| Reversed layers | The pasted volume scored again with the layer stack in reverse depth order. | Ink sits on one face of the sheet. A model that still "finds" the letters with the layers reversed is reading something else. |
| Statistic | For each ink patch, the AUC of the model map against that patch's own donor letter mask, ranked against about 310 null AUCs from the same map (other patches' masks, flips, half-rolls and 300 random rolls). A patch counts if its rank p < 0.05. A patch-level permutation test on the mean AUC (100,000 draws) covers the set. | Pixel thresholds and candidate counts lose signal that the shape test keeps (see below). The permutation keeps each patch's own null, so it does not pretend the null AUCs are independent. |
| Key | A referee builds the sets and keeps an encrypted key, with its SHA-256 written down before any map exists. People running models never see placements. The bar is fixed before scoring. Each set is scored once. | Without this, placements and bars drift toward the result. |

## The pre-registered test (v6c)

Written down before the sets were built (2026-11-27), as an internal timestamped record, not a public one:

- New sets on PHerc1203 (trace 3217042), PHerc1451 (trace t1451_B) and PHerc0800 (trace 222030). Donors chosen by label only: ink rectangles with 15 to 35% labelled pixels, shams with exactly 0, seed 20261127. No model output read.
- Model: v8-in (`YoussefMoNader/ink-8um-v8in`), run unchanged, in forward and reversed layer order, plus the unpasted twin.
- A scroll **confirms** if (a) at least 2/3 of ink patches have p < 0.05, (b) the mean-AUC permutation p < 0.01, (c) the unpasted twin has permutation p > 0.05 and at most 1/3 of patches at p < 0.05, and (d) the reversed-layer map fails (a).
- v8-in counts as confirmed only if **all three** scrolls confirm. No rescoring and no recipe change after maps arrive.

### Result (scored once, 2026-11-28)

| Scroll | Ink patches | Pasted: mean AUC, patches p < 0.05 | Unpasted twin | Reversed layers | Verdict |
|---|---|---|---|---|---|
| PHerc0800 | 8 (+3 shams) | 0.782, **6 of 8** | 0.523, 0 of 8 (perm p 0.12) | 0.491, 1 of 8 (perm p 0.54) | confirms |
| PHerc1203 | 6 (+3 shams) | 0.725, **4 of 6** | 0.534, 1 of 6 (perm p 0.19) | 0.465, 0 of 6 (perm p 0.86) | confirms |
| PHerc1451 | 10 (+3 shams) | 0.688, **5 of 10** (bar 7) | 0.507, 0 of 10 (perm p 0.50) | 0.486, 1 of 10 (perm p 0.73) | does not confirm |

On all three pasted sets the mean-AUC permutation p was 1e-5, the smallest value 100,000 draws can give. Every number in the table can be recomputed from the attached score files.

**What this supports.** With donors picked by label only, v8-in's maps carry the pasted letter shapes on all three scrolls on average, and the signal disappears when the layers are reversed or nothing is pasted. Per patch, it recovers about two thirds of pasted letters on 0800 and 1203 and about half on 1451. Under our own pre-registration that is **not** a confirmed detector, and we report it that way.

**What it does not support.** It does not say any letter is present or absent on these scrolls. It also does not show that v8-in could *find* letters on these scrolls without being told where they are (follow-up 3). Pasted ink is not native ink (see Weaknesses).

## Two follow-ups since

**1. A pixel-threshold candidate rule throws the signal away.** We ran a real read of one window each on PHerc1203 and PHerc0800 with v8-in, plus a fresh blind paste of the same v6c letters into those same windows, run through the full pipeline. The candidate rule kept regions above the 99.5th percentile of pooled control maps (z-flipped, shifted and phase-randomised inputs), then filtered them by size. It returned **0 candidates** on both pasted runs: 0 of 6 letter patches found on 1203 and 0 of 8 on 0800, against a pre-set bar of at least half. On 1203 the z-flipped and reversed control maps had more pixels above threshold than the real map (1.35% and 1.28% vs 0.50%), so a control-anchored threshold sits above real letters. The real-window blanks are therefore not evidence either way. We then tried candidate rules that use letter shape (follow-up 3).

**2. PHerc1451 is harder for physical reasons.** We checked whether the 1451 miss came from the donors or from the test build. The same label-only donor rectangles pass at home in PHerc1447 on 78 to 88% of patches. Pasted into a 1451 trace with each donor rescaled to the local host sheet brightness (a more realistic build), v8-in found 7 of 17 patches (9 of 17 at best with label-free brightness fixes, which we then dropped because they missed a pre-set 80% bar). The loss follows the host: 1451's sheet there is thin and dim, so ink contrast is low. A v8-in blank on 1451 carries little weight.

**3. No candidate rule can find the pasted letters in v8-in's maps on PHerc1203 and PHerc0800.** After the v6c keys were released for development, we measured how far pasted-ink pixels stand out from the rest of the sheet in the same map. Pixel AUC of label pixels against all background sheet pixels was 0.58 on 1203 and 0.72 to 0.77 on 0800, and only 0 to 6% of label pixels rose above the background's 99th percentile at any smoothing scale (chance 1%). Forward-minus-reversed maps did not help (0.43 to 0.53). As an optimistic upper bound, a classifier trained *with the key* on one scroll and tested on the other reached pixel AUC 0.45 to 0.67 and put 1 to 3 of 6 to 8 ink patches above the background, with shams scoring as high. Trained and tested within one scroll, it learned the paste seam (shams at the 97th to 100th percentile). Because the v6c patches hold only fragments of letters, we then pasted three whole-letter regions (4 x 7 mm, human-labelled PHerc1447 letters) into a PHerc0800 trace and ran a stroke-shape detector with a gate written in advance (at least 2 of 3 regions found, at most 2 detections outside). It found 1 of 3, and three detections in unpasted background were stronger than anything inside the pasted regions. With the key, the map still agreed with the letter masks inside the regions (AUC 0.80 to 0.88). **So v8-in does respond to the pasted ink, but the response is no larger than the texture it produces everywhere on these sheets, and its blanks on 1203 and 0800 carry no weight.** A simulation suggests 1203 would need about 4 times the contrast.

**4. Six more public 9 µm readers fail on the same sets.** On the same spent v6c stacks we ran reader-v3 (baseline), reader-v3-DR, reader-v3-DR_SL_5050, reader-v4 and three nestorvfx models (C, D, D1), with a pass rule fixed in advance: at least 15% of label pixels above the background's 99th percentile, the reversed stack clearly below the real one, and pixel AUC at least 0.08 above v8-in (for the two DR models, which aim to clean the background rather than raise contrast: within 0.03 of reader-v3). All passed a pipeline check on PHerc0841 (AUC 0.90 to 0.99). All failed on both scrolls. On 1203 no model put any label pixels above the background percentile, and the reader family scored pasted boxes *below* the surrounding sheet (AUC 0.20 to 0.26). On 0800 the closest model (C) met the share bar (16.5%) but marked the same pixels more strongly with the layers reversed (30.6%) and in stacks taken 9 voxels off the sheet, so it is not responding to ink on the face. The DR models, trained to read reversed layers as empty, do clear most of the background, but pasted ink goes with it. Limits: one paste set per scroll, sub-letter patches, D1 run with 3 of its 20 views, D not run on 1203.

**5. On PHerc1451 the sharper scan helps detection but exposes a geometry problem.** At 2.4 µm, 1451's sheets are split into thin wavy sub-layers, and our traces (made on the 8.64 and 9.6 µm scans) cut across them (see the companion alignment-pitfalls note). With a new face tracker on the 2.4 µm scan and the organisers' `ink_canonical_2um` model, unchanged, a pre-registered paste test with 16 human-labelled PHerc0841 letter patches gave:

| Check | Bar | Result |
|---|---|---|
| Donors at home | ≥ 14/16 | 16/16, mean AUC 0.979 |
| Pasted, ±72 µm donor slab | ≥ 13/16 | **16/16**, mean AUC 0.914 |
| Unpasted twins | ≤ 2/19 | **5/19** (fail) |
| Shams | ≤ 1/3 | 1/3 |
| Reversed layer order | ≤ 3/16 | **5/16** (fail) |
| Pasted, ±24 µm slab only | ≥ 13/16 | 10/16 |

So the model finds every pasted patch (v8-in found about half), but the controls fail. On 19 real, unpasted 1451 windows it marked on average 11% of the sheet as ink in normal layer order and 59% with the layers reversed (on PHerc0841: 24% and 4%). It responds to which side of the surface the papyrus is on, not to ink. Hits or blanks from it on 1451 carry no weight yet.

## Mistakes we made, so others can avoid them

The test became trustworthy only after we audited our own record. Before the run above we had scored many maps on earlier paste sets. None of those count.

1. **The donor filter used a tested model.** An early rule kept donor rectangles where v8-in scored the ink highly. Every set built that way favours v8-in. Our first v8-in "pass" (0.82 mean AUC, 4 of 6 on an earlier 1203 set) came from such a set and is exploratory only.
2. **Bars moved after results were seen.** The switch from candidate counts to the letter-shape test, and its first bar, were written in the same log entry as the first result that met them.
3. **Sets were re-classified after they failed.** Early sets were declared invalid after their results came in. The reasons were sound (slabs too thin, donors circular), but the order of events matters.
4. **Many maps, few patches.** Many maps were scored on sets of 3 to 10 patches, and the next model was chosen after seeing earlier scores. One patch changes a verdict. On a second 1203 set built by a different pipeline, v8-in scored 4 of 8 and failed.
5. **Controls run but not saved.** Early unpasted-twin and reversed-layer scores were not written to files. For the v6c run they are.
6. **A pooled p-value that is too small.** A Mann-Whitney test on pooled null scores treats them as independent when they come from the same few masks. The patch-level permutation above replaces it.
7. **Forgetting our own veto.** In the real 0800 read we found three tiny spots and did not apply our pre-registered sheet-presence check before the next step. The referee did: the layers at all three spots were air (the trace ran along a sheet edge over a gap). Build such vetoes into the script.

Blind reading of the maps by eye did no better: two rounds of fresh readers scored pasted letters against controls at AUC 0.51 and 0.555 (bar 0.75).

## Known weaknesses of the test

- **Pasted ink is not native ink.** Donor papyrus, ink and scan settings differ from the host. Rescaling grey levels does not make them match.
- **Context matters to the models.** One reader model (reader-v3) scored the same PHerc0139 letters at AUC 0.996 in place (inflated: that sheet was in its training), 0.81 pasted as a 1.2 mm square into another scroll and 0.63 as a small irregular patch. A paste tests "letters in foreign context" and may understate sensitivity to native ink. Patches must stay large.
- **A pass would not prove a blank is ink-free.** It shows the model can recover this donor's ink in this host. A fail shows the blank is uninformative, which is the stronger direction of the test.
- **One donor scroll.** All human-labelled donors come from PHerc1447. Other hands and inks are untested. We do not know whether v8-in saw PHerc1447 during training; if it did, the donor ink is familiar to it, which would make the test easier, not harder.
- **Donor traces drift in depth.** A later check of the donor traces (PHerc1447 w058, w060) found them on their own sheet with no whole-trace offset and no contact with a neighbouring wrap, but the sheet's CT peak lies within 4 voxels of the trace in only 70 to 73% of patch-sized windows (86 and 94% in the labelled regions the donors come from; a random depth gives about 57%). A paste builder that looks for the sheet peak within ±4 layers found a proper peak in 77% of ink-donor windows and 54% of w058 sham windows, so ink and sham donors were not centred equally well. This check was exploratory: our pre-registered metric could not detect planted shifts at this resolution. Future sets should search a wider depth range or keep only windows with a clear peak.
- **The pre-registration was internal.** It was a timestamped file with the key hashes, not a public post. Next time we will post the hashes publicly before scoring.

## Files

Attached: per-patch score files for the v6c run (pasted, unpasted twin, reversed; three scrolls), the scoring script (`shape_perm.py` with its helper `vlib.py`), the per-scroll result records, and SHA-256 sums. For the follow-ups: `followups/wholeletter_gate.md` and `followups/wholeletter_gate_result.json` (follow-up 3), `followups/readers_plan.md` and `followups/readers_results.json` (follow-up 4), `followups/p1451_24um_result.json` and `followups/p1451_real_normal_vs_reversed.json` (follow-up 5). The exact v6c set-builder script was not kept; its SHA-256 (`7a822ef4…9d27`) is in our record, and it differs from the earlier builder only in picking donors by label. Keys and placements stay private while any set may be reused.

## Credits

PHerc1447 human ink labels, the v8-in model (`YoussefMoNader/ink-8um-v8in`), and the organisers' scans and traces.
