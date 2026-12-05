# readers-v6c: new public 9 um readers on the spent v6c paste stacks (plan fixed 2026-12-03 ~10:35 UTC, before any candidate map exists)
Source of the test and pass rule: our internal tool-scout notes. Run on CPU.

Models: reader-v3 (baseline, rev 39f626e), reader-v3-DR, reader-v3-DR_SL_5050, reader-v4 (rider), nestorvfx C, D, D1 (as far as loadable).
Data: real-read/xfer e2e stacks (v6c pastes inside the real windows; sha256 verified; xyz_face sha matches dev_keys). Keys: shape-cand/dev_keys (released 2026-12-02). No unreleased set is touched.
v8-in baseline: not re-run here (maps are on the Mac; 8 h/map on this CPU). Recorded values from shape-cand/RESULT_dev.md are used: window AUC 0.58 (0.57-0.59) on 1203, 0.72-0.77 on 0800; label px above background p99 0-6%.

## Gate (PHerc0841 w00, published 28-layer surface volume, labels level 2 mapped as reading-judge/A/code/s1_0841.py)
- AUC in supervision; 8 shifted-label controls (label+supervision rolled 150 and 300 px in each axis = 1.4 / 2.8 mm, >= 0.77 mm); reversed layer order.
- Reader family passes if AUC >= (reader-v3 measured here) - 0.02, AUC - max shifted >= 0.20, reversed AUC at least 0.15 below forward.
- nestorvfx trained on 0841: pipeline check only (AUC >= 0.85 and same two controls).

## Main test definitions (same as shape-cand/code/diag2.py)
- Sheet mask m = valid & inner (PAD 192) & |recentre shift| < 4. Boxes = all 9/11 patch boxes dilated 40 px. Background = m minus boxes. Label px = m & pasted-ink mask.
- Maps per model and scroll: real, reversed layer order (= z-flip for the reader family), shift+9, shift-9, (phase-randomised if cheap).
- "AUC" = label px vs background px (this is the number quoted as 0.58 / 0.72-0.77 for v8-in), at Gaussian smoothing sigma 0, 10, 20, 35 px; the model's value is its best sigma, compared with v8-in's best (0.59 / 0.77).
- "Share" = % of label px above the background 99th percentile of the same map, best sigma (chance 1%).
- Sham share = % of sham-box px above the same threshold. Reversed share = the same statistic computed on the reversed-stack map (its own background p99, same sigma).
- Secondary: per-patch in-box AUC (label vs non-label px inside each ink box), mean over patches, real and reversed.

## Pass rule (per scroll; fixed)
- nestorvfx C/D/D1 and reader-v4: AUC >= v8-in + 0.08 (1203: >= 0.67; 0800: >= 0.85) AND share >= 15% AND reversed share <= half of the real share AND sham share < label share.
- DR models: AUC >= reader-v3's AUC (measured here, same definition) - 0.03 AND share >= 15% AND the reversed map is not the loudest control (fraction of sheet px > 0.5 on reversed is below at least one of shift+9/shift-9/phase, and below real).
- Fail: anything else (within noise of v8-in, shams as high as ink, or forward ink vanishing with the background). A model goes to the next stage for a scroll only if it passes on that scroll.
- No threshold tuning after numbers; no reading of blobs as letters.
