# Score card: PHercParis4 (Scroll 1) spiral fit gen-19, windings with text-segment truth

Fit: organisers' atlas segment PHercParis4/segments/20260926044226-spiral-output-generation-19 (tifxyz_normalized + spiral-fit/windings.tif, per-winding crops as opt2 p4_prep.py); level 2 (9.6 um) of volume 20260411134726  
License: Vesuvius Challenge open data (organisers' terms); only derived per-winding numbers and per-cell maps are published here. Spiral fit: Vesuvius Challenge organisers (generation 19). Truth from the organisers' 2026 re-traces of Scroll 1 text segments 5753_-3/_-2/_-1/_0 and 20230702185753_v14, 20231005123336_v2, 20231210121321_v8.

**What the share on papyrus means here:** validated off-papyrus measure here: S1 ranked off-papyrus cells vs right-sheet cells with AUC 0.92 on never-scored windings w018-w020 (opt2 round 2; control 0.49). The ok/check/likely-off cut points come from PHerc0211; with them S1 flags few right cells but misses part of the off-papyrus cells (see the S1 columns of the truth table). S1 does not see hops onto a neighbouring sheet. S1 computed for w018-w022 only (compute budget); w035/w041 have truth but no S1 (m7 profiles only, for the off-papyrus/wrong-sheet split).

- Reproduction check (same code, exact fit cells): S1 AUC off-papyrus-hop vs right on w018/w019/w020 = 0.926/0.940/0.904, identical to opt2's confirmatory result; w021 0.867 (5753_0) / 0.816 (v14), w022 0.888.
- The 5753 rows are four neighbouring turns of one 2023 segment family; they are not independent samples of the whole scroll.
- v8 (w035) and v2 (w041): opt2's audit found no clear papyrus peak along these two re-traced text sheets (possible misregistration). Their high wrong-sheet shares (54-59%) may partly be errors of the reference, not the fit. Read them as upper bounds.
- Extra context, not part of this card's frozen units: the hop-detector step (roadmaps/r1/hop-detector) used Scroll 1 text segment 20231007101619 as truth on gen-19 w036-w040: 49,780 wrong-sheet vs 343,226 right-sheet cells among on-papyrus cells (about 13% wrong sheet; off-papyrus cells were excluded there).
- Wrong-sheet share is known only on the 7 truth windings above; for the other ~119 windings of this fit it is unknown.

Windings with an S1 value: 5 of 126, 456,655 cells. Pooled: on papyrus 80%, check 11%, likely off papyrus 8%, can't tell 0%.

![share on papyrus vs winding](share_vs_winding.png)

## Measured against text-bearing segments (truth)

| text segment : winding | labelled cells | right sheet | hop | off papyrus | wrong sheet (known + probable) | S1 flags off-papyrus hops | S1 flags right cells | S1 flags wrong-sheet hops |
|---|---|---|---|---|---|---|---|---|
| 5753_-3 : w018 | 63,088 | 76% | 24% | 12% | 13% (0% + 12%) | 68% | 3% | 38% |
| 5753_-2 : w019 | 66,154 | 76% | 24% | 12% | 12% (0% + 12%) | 67% | 3% | 40% |
| 5753_-1 : w020 | 70,491 | 74% | 26% | 12% | 14% (0% + 14%) | 67% | 3% | 30% |
| 5753_0 : w021 | 75,209 | 77% | 23% | 10% | 14% (0% + 13%) | 74% | 4% | 34% |
| v14 : w021 | 64,502 | 66% | 34% | 12% | 22% (3% + 19%) | 70% | 6% | 30% |
| v14 : w022 | 69,316 | 71% | 29% | 12% | 17% (4% + 13%) | 71% | 4% | 47% |
| v8 : w035 | 92,753 | 35% | 65% | 11% | 54% (21% + 32%) |  |  |  |
| v2 : w041 | 87,365 | 32% | 68% | 9% | 59% (23% + 36%) |  |  |  |

Wrong sheet known = on the text sheet but one turn off; probable = off the text sheet but sitting on some other papyrus (m7 surface within 3 vx), a per-cell test: m7 also marks sheet edges and mush, so "probable" can include cells next to a gap, and S1 (a stretch average over ~25 cells) does flag a part of them. Empty S1 columns = S1 not computed for that winding.

## Per winding

| winding | cells | on papyrus | check | likely off | can't tell |
|---|---|---|---|---|---|
| w018 | 80,575 | 80% | 13% | 6% | 0% |
| w019 | 86,143 | 82% | 12% | 6% | 0% |
| w020 | 90,960 | 82% | 10% | 7% | 0% |
| w021 | 95,851 | 80% | 11% | 9% | 0% |
| w022 | 103,126 | 78% | 10% | 11% | 0% |

Maps: maps/wNNN/ (wrap_class.tif 0 none / 1 ok / 2 check / 3 likely off / 4 can't tell; s1_score.tif, -1000 = none; mask_ok.tif; truth_class_<segment>.tif 0 none / 1 right / 2 wrong sheet known / 3 wrong sheet probable / 4 off papyrus). Same grid as the fit's own tifxyz; see ../README.md to make them VC3D-loadable.
