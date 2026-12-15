Score-card code (roadmaps/r1/scorecard). Python 3, numpy, scipy, tifffile, numcodecs, requests, matplotlib.

make_card.py   config.json OUTDIR -> card.csv, card.json, CARD.md, share_vs_winding.png, maps/   (the one card script)
sc_s1.py       MESHDIR CTKEY PRKEY OUTDIR wA-wB -> OUTDIR/wNNN.npz (s1, f1, maxpr, prmax3, v). Reads the public
               open-data bucket (vol.py, disk cache in $SC_CACHE, default /home/user/r1/scorecard/cache), checkpoints
               every 300 blocks and resumes. Tensors: tpoint.py (block-shared, numerically equal to opt2 flags.tensors2;
               check_equiv2.py). Then opt2 code unchanged: flags.f1_drift, f3.profiles, s1.s1 (s1.py sha be078c5e...).
               One change vs opt2: f3._sample splits very large boxes into pieces (same values, less memory; needed
               for Paris 4 windings that span the whole scroll height).
sc_prof.py     m7-only profiles (prmax3, maxpr) for truth windings without S1.
truth.py, truth_gen.py, umb.py   opt2 truth labels (ON 4, OFF 8, LAT 3, MAXD 60, ambiguity, 30% on, k*).
p4_prep.py     per-winding crops of the Paris 4 gen-19 tifxyz (as opt2 fresh/code/p4_prep.py).
assemble_vc3d.py  puts the fit's x/y/z.tif + meta.json next to the map layers (VC3D-loadable tifxyz folders).
repro_auc.py   reproduction check of S1 AUCs on the exact fit cells.
queue5.sh      the run order used for the published cards (after a machine restart).
s1_thresholds_0211.json  frozen cut points {"0.8": t80, "0.9": t90} from PHerc0211 dev (opt2).
Trap: meta.json "scale" is 1/grid spacing (0.05 = 20 vx per cell) for all three fits.
