# Papyrus fingerprint across scrolls
Files for the villa discussion "Papyrus make differs between scrolls". MIT licence for the code.
- fingerprint_fine_scans.csv: per-scroll medians with 95% ranges (ax = strands along the scroll axis, ci = around it).
- fig_fingerprint.png, montage0.jpg, montage1.jpg: figures.
- fine_vols.json: the volumes used (open-data bucket paths, voxel size, energy, f32 window).
- code/: zv.py (bucket reader, set ZV_NOCACHE=1), pts.py (places), fp.py (cube, flatten, follow one sheet), meas.py (strand pair and counter),
  meas3.py (texture), run.py (`python run.py PHerc1667 40 4 1`), remeas.py, table.py, inject.py and rotctl.py (checks).
  Paths default to ./fpwork; fp.py reads ./fpwork/fine_vols.json.
