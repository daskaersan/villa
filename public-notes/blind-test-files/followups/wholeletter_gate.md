# Dev gate for the whole-letter paste test on PHerc0800 (written 2026-12-02 17:27 UTC, before any v8-in map of the v7s dev stack exists)
Set: referee's v7s_dev (3 ink regions 4x7 mm from 1447 w058, no shams), trace 222030, stack rendered in the cloud (changes confined to the 3 boxes plus recentre effects on 10% of other pixels), v8-in stride 21 on the Mac: maps real and zflip.
Statistic (same as code/sim.py): z = robust z-score of the map over sheet pixels (valid, inner, |shift|<4, sheet-present); S = max over 12 orientations of an anisotropic Gaussian (sigma 10 px across, 70 px along) of z, minus Gaussian(sigma 80) of z.
Threshold T = maximum of S over sheet pixels of the zflip map of the same stack (control-anchored, no label used).
Candidate = connected region of S_real > T, area >= 200 px, on sheet-present pixels.
GATE PASS: candidates inside at least 2 of the 3 ink boxes AND at most 2 candidates outside all boxes (outside = more than 60 px from any box).
If FAIL: stop v8-in on 0800 for candidate finding, record it, no hidden set is built. Exploratory variations after a fail are labelled exploratory and cannot rescue the gate; if a variation looks promising it would need its own fresh dev set.
If PASS: freeze the rule (plus sheet veto and reversed-order veto), sha256 it, and ask the referee for the hidden set on two other 0800 traces.
Known weakness: no shams in this dev set, so a pass could be a paste-seam effect; the hidden set must include self-shams.
