# Score card: PHerc0211 spiral fit (armando-gaona), z 8000-9000

Fit: github armando-gaona/pherc0211-first-letters-free-compute @ 7b63279f, meshes/w010-w129 (120 windings); volume 20250821151803 (9.362 um)  
License: fit meshes MIT (Armando Gaona de Stefani). Spiral fit by Armando Gaona de Stefani. Truth from the organisers' text-bearing segment PHerc0211/segments/20261028201525-crop1711-lines123-v9 (via next-steps/opt2/overlay).

**What the share on papyrus means here:** the S1 thresholds were SET on this fit (80th/90th percentile of S1 on right-wrap cells of w037-w040, opt2 dev), so the S1 numbers here are a carried-over rule, not an independent validated measure; the truth rows for w037-w040 are in-sample for S1. S1 does not see hops onto a neighbouring sheet.

- Reproduction check (same code, exact fit cells): S1 AUC off-papyrus-hop vs right on w037-w040 pooled 0.866 (opt2 dev reported 0.87); per winding 0.91/0.86/0.90/0.76. In-sample: this is where S1 was chosen.
- On w038 and w040 S1 also flags 42% and 88% of the right-sheet cells: the cut points were set on the fit's own 'right-wrap' cells (opt2 drift flag), not on these text-truth labels, and these two windings sit in a stretch where the predicted papyrus signal is weak everywhere. There the classes say 'poor papyrus signal here', not 'this cell is off'.
- Outer windings w100-w129 (42% of all cells): 0.5% on papyrus, 64% 'can't tell' (no predicted papyrus surface within 40 vx), 34% likely off. The fit very likely runs past the papyrus there (or the m7 prediction has no coverage; not checked which). w010-w099 alone: on papyrus 59%, check 15%, likely off 24%, can't tell 3%.
- Truth exists only for w037-w040 (one text segment, 1.5 turns, z 8000-9000 region). For the other 116 windings the wrong-sheet share is unknown and the share on papyrus is the carried-over rule only.
- S1 for w081-w129 was computed in a second run (same code and thresholds) after a disk-full abort of the first run; w010-w080 resumed from a checkpoint after a machine restart.

Windings with an S1 value: 120 of 120, 1,914,187 cells. Pooled: on papyrus 34%, check 9%, likely off papyrus 28%, can't tell 28%.

![share on papyrus vs winding](share_vs_winding.png)

## Measured against text-bearing segments (truth)

| text segment : winding | labelled cells | right sheet | hop | off papyrus | wrong sheet (known + probable) | S1 flags off-papyrus hops | S1 flags right cells | S1 flags wrong-sheet hops |
|---|---|---|---|---|---|---|---|---|
| crop1711-lines123-v9 : w037 | 6,431 | 81% | 19% | 6% | 14% (0% + 14%) | 44% | 0% | 3% |
| crop1711-lines123-v9 : w038 | 4,729 | 39% | 61% | 45% | 17% (12% + 5%) | 96% | 42% | 81% |
| crop1711-lines123-v9 : w039 | 5,543 | 47% | 53% | 18% | 35% (21% + 13%) | 85% | 1% | 56% |
| crop1711-lines123-v9 : w040 | 5,245 | 31% | 69% | 38% | 31% (25% + 6%) | 97% | 88% | 58% |

Wrong sheet known = on the text sheet but one turn off; probable = off the text sheet but sitting on some other papyrus (m7 surface within 3 vx), a per-cell test: m7 also marks sheet edges and mush, so "probable" can include cells next to a gap, and S1 (a stretch average over ~25 cells) does flag a part of them. Empty S1 columns = S1 not computed for that winding.

## Per winding

| winding | cells | on papyrus | check | likely off | can't tell |
|---|---|---|---|---|---|
| w010 | 2,384 | 14% | 23% | 60% | 2% |
| w011 | 2,625 | 49% | 25% | 25% | 2% |
| w012 | 2,870 | 58% | 21% | 19% | 2% |
| w013 | 3,071 | 18% | 42% | 39% | 1% |
| w014 | 3,316 | 21% | 27% | 52% | 1% |
| w015 | 3,517 | 58% | 27% | 15% | 0% |
| w016 | 3,767 | 73% | 16% | 11% | 0% |
| w017 | 3,967 | 10% | 7% | 83% | 0% |
| w018 | 4,212 | 22% | 41% | 36% | 0% |
| w019 | 4,410 | 86% | 7% | 6% | 0% |
| w020 | 4,656 | 45% | 21% | 33% | 0% |
| w021 | 4,904 | 17% | 12% | 71% | 0% |
| w022 | 5,102 | 30% | 34% | 36% | 0% |
| w023 | 5,354 | 67% | 10% | 23% | 0% |
| w024 | 5,554 | 10% | 17% | 73% | 0% |
| w025 | 5,804 | 1% | 2% | 97% | 0% |
| w026 | 6,001 | 18% | 25% | 56% | 0% |
| w027 | 6,250 | 90% | 4% | 6% | 0% |
| w028 | 6,499 | 10% | 24% | 65% | 0% |
| w029 | 6,693 | 70% | 14% | 15% | 0% |
| w030 | 6,938 | 62% | 25% | 13% | 0% |
| w031 | 7,136 | 48% | 9% | 43% | 0% |
| w032 | 7,377 | 78% | 8% | 14% | 0% |
| w033 | 7,567 | 19% | 33% | 48% | 0% |
| w034 | 7,809 | 87% | 12% | 2% | 0% |
| w035 | 8,004 | 92% | 5% | 3% | 0% |
| w036 | 8,254 | 97% | 2% | 2% | 0% |
| w037 | 8,503 | 96% | 1% | 2% | 0% |
| w038 | 8,705 | 22% | 20% | 58% | 0% |
| w039 | 8,959 | 56% | 8% | 35% | 0% |
| w040 | 9,166 | 14% | 12% | 74% | 0% |
| w041 | 9,419 | 21% | 24% | 55% | 0% |
| w042 | 9,620 | 89% | 6% | 5% | 0% |
| w043 | 9,870 | 44% | 19% | 37% | 0% |
| w044 | 10,122 | 93% | 4% | 3% | 0% |
| w045 | 10,323 | 24% | 20% | 56% | 0% |
| w046 | 10,572 | 79% | 14% | 6% | 0% |
| w047 | 10,770 | 43% | 8% | 49% | 0% |
| w048 | 11,017 | 57% | 21% | 23% | 0% |
| w049 | 11,208 | 45% | 7% | 48% | 0% |
| w050 | 11,450 | 68% | 17% | 15% | 0% |
| w051 | 11,692 | 8% | 24% | 68% | 0% |
| w052 | 11,891 | 85% | 10% | 5% | 0% |
| w053 | 12,131 | 42% | 2% | 55% | 0% |
| w054 | 12,316 | 92% | 5% | 3% | 0% |
| w055 | 12,549 | 82% | 15% | 4% | 0% |
| w056 | 12,729 | 75% | 21% | 4% | 0% |
| w057 | 12,980 | 60% | 10% | 30% | 0% |
| w058 | 13,167 | 90% | 9% | 1% | 0% |
| w059 | 13,414 | 72% | 22% | 6% | 0% |
| w060 | 13,646 | 29% | 20% | 51% | 0% |
| w061 | 13,837 | 89% | 9% | 1% | 0% |
| w062 | 14,080 | 59% | 24% | 17% | 0% |
| w063 | 14,279 | 94% | 5% | 1% | 0% |
| w064 | 14,533 | 97% | 2% | 1% | 0% |
| w065 | 14,718 | 61% | 33% | 5% | 0% |
| w066 | 14,963 | 39% | 30% | 30% | 0% |
| w067 | 15,203 | 82% | 16% | 1% | 0% |
| w068 | 15,387 | 90% | 9% | 1% | 0% |
| w069 | 15,638 | 59% | 23% | 18% | 0% |
| w070 | 15,823 | 52% | 14% | 34% | 0% |
| w071 | 16,059 | 54% | 11% | 35% | 0% |
| w072 | 16,260 | 51% | 9% | 40% | 0% |
| w073 | 16,505 | 50% | 9% | 41% | 0% |
| w074 | 16,689 | 50% | 17% | 33% | 0% |
| w075 | 16,945 | 68% | 27% | 5% | 0% |
| w076 | 17,178 | 68% | 25% | 7% | 0% |
| w077 | 17,370 | 89% | 9% | 2% | 0% |
| w078 | 17,611 | 86% | 9% | 6% | 0% |
| w079 | 17,810 | 67% | 19% | 15% | 0% |
| w080 | 18,043 | 64% | 25% | 11% | 0% |
| w081 | 18,244 | 44% | 41% | 14% | 0% |
| w082 | 18,486 | 31% | 43% | 26% | 0% |
| w083 | 18,703 | 73% | 17% | 10% | 0% |
| w084 | 18,888 | 56% | 14% | 30% | 0% |
| w085 | 19,147 | 80% | 14% | 6% | 0% |
| w086 | 19,329 | 93% | 6% | 1% | 0% |
| w087 | 19,565 | 54% | 17% | 29% | 0% |
| w088 | 19,753 | 13% | 24% | 63% | 0% |
| w089 | 19,981 | 87% | 10% | 3% | 0% |
| w090 | 20,145 | 89% | 10% | 1% | 0% |
| w091 | 20,358 | 47% | 12% | 41% | 0% |
| w092 | 20,583 | 71% | 9% | 16% | 4% |
| w093 | 20,799 | 18% | 7% | 58% | 16% |
| w094 | 21,070 | 33% | 12% | 38% | 17% |
| w095 | 21,290 | 47% | 9% | 28% | 16% |
| w096 | 21,572 | 65% | 8% | 11% | 17% |
| w097 | 21,794 | 42% | 5% | 35% | 17% |
| w098 | 22,073 | 42% | 3% | 35% | 20% |
| w099 | 22,450 | 43% | 2% | 30% | 25% |
| w100 | 22,762 | 1% | 2% | 61% | 36% |
| w101 | 23,149 | 0% | 0% | 51% | 48% |
| w102 | 23,428 | 1% | 1% | 42% | 57% |
| w103 | 23,743 | 0% | 1% | 35% | 64% |
| w104 | 24,017 | 0% | 0% | 32% | 68% |
| w105 | 24,309 | 0% | 0% | 29% | 71% |
| w106 | 24,568 | 0% | 0% | 27% | 73% |
| w107 | 24,862 | 0% | 0% | 25% | 75% |
| w108 | 25,137 | 0% | 1% | 25% | 75% |
| w109 | 25,362 | 0% | 0% | 25% | 75% |
| w110 | 25,640 | 0% | 1% | 25% | 74% |
| w111 | 25,863 | 0% | 1% | 26% | 73% |
| w112 | 26,143 | 0% | 1% | 27% | 72% |
| w113 | 26,355 | 0% | 1% | 28% | 71% |
| w114 | 26,616 | 1% | 1% | 28% | 70% |
| w115 | 26,885 | 1% | 2% | 28% | 70% |
| w116 | 27,101 | 1% | 2% | 28% | 69% |
| w117 | 27,384 | 1% | 2% | 29% | 68% |
| w118 | 27,600 | 1% | 2% | 30% | 67% |
| w119 | 27,863 | 1% | 2% | 31% | 66% |
| w120 | 28,077 | 1% | 2% | 32% | 65% |
| w121 | 28,351 | 1% | 2% | 34% | 64% |
| w122 | 28,578 | 1% | 2% | 36% | 62% |
| w123 | 28,850 | 1% | 1% | 37% | 61% |
| w124 | 29,114 | 1% | 3% | 37% | 60% |
| w125 | 29,325 | 0% | 3% | 38% | 58% |
| w126 | 29,581 | 1% | 4% | 40% | 56% |
| w127 | 29,790 | 0% | 3% | 43% | 54% |
| w128 | 30,051 | 0% | 2% | 46% | 52% |
| w129 | 30,262 | 0% | 2% | 48% | 50% |

Maps: maps/wNNN/ (wrap_class.tif 0 none / 1 ok / 2 check / 3 likely off / 4 can't tell; s1_score.tif, -1000 = none; mask_ok.tif; truth_class_<segment>.tif 0 none / 1 right / 2 wrong sheet known / 3 wrong sheet probable / 4 off papyrus). Same grid as the fit's own tifxyz; see ../README.md to make them VC3D-loadable.
