#!/bin/bash
# replaces queue4 after its step 1 started (pid $1 = 0211 w010-w080 resume). Paris 4 S1 for w018-w022 as PREREG says
# (earlier queues had w018-w020 only), m7 profiles w035/w041, then 0211 w081-w129.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
C=/home/user/r1/scorecard/code; R=/home/user/r1/scorecard/runs; D=/home/user/r1/scorecard/data/p4/prep/wind
CT2=PHerc0211/volumes/20250821151803-9.362um-1.2m-113keV-masked.zarr/0
PR2=PHerc0211/representations/predictions/surfaces/20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr/0
P4CT=PHercParis4/volumes/20260411134726-2.400um-0.2m-78keV-masked.zarr/2
P4PR=PHercParis4/representations/predictions/surfaces/20260411134726-surface-20260413222639-surface-m7-L2-th0.2.zarr/0
while kill -0 $1 2>/dev/null; do sleep 20; done; echo STEP1DONE >> $R/q5.out
rm -rf /home/user/r1/scorecard/cache/PHerc0211_volumes_*
python3 $C/sc_s1.py $D $P4CT $P4PR $R/p4 w018-w022 > $R/p4c.out 2>&1; echo STEP2DONE >> $R/q5.out
rm -rf /home/user/r1/scorecard/cache/PHercParis4_volumes_*
python3 $C/sc_prof.py $D $P4PR $R/p4prof w035 w041 > $R/p4prof.out 2>&1; echo STEP3DONE >> $R/q5.out
python3 $C/sc_s1.py /home/user/r1/scorecard/data/ag/meshes $CT2 $PR2 $R/0211x w081-w129 > $R/0211x.out 2>&1; echo STEP4DONE >> $R/q5.out
rm -rf /home/user/r1/scorecard/cache/PHerc0211_volumes_*
echo Q5DONE >> $R/q5.out
