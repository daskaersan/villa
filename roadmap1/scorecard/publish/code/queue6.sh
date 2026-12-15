#!/bin/bash
# resume of queue5 step 4 after a second machine restart (~00:10 UTC): 0211 w081-w129 from checkpoint
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
C=/home/user/r1/scorecard/code; R=/home/user/r1/scorecard/runs
CT2=PHerc0211/volumes/20250821151803-9.362um-1.2m-113keV-masked.zarr/0
PR2=PHerc0211/representations/predictions/surfaces/20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr/0
python3 $C/sc_s1.py /home/user/r1/scorecard/data/ag/meshes $CT2 $PR2 $R/0211x w081-w129 >> $R/0211x.out 2>&1; echo STEP4DONE >> $R/q6.out
rm -rf /home/user/r1/scorecard/cache/PHerc0211_volumes_*
echo Q6DONE >> $R/q6.out
