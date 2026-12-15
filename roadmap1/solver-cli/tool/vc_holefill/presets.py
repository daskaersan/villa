"""Volume + surface-prediction presets (public Vesuvius Challenge open-data bucket). Mesh coordinates must be in the voxel
frame of the CT volume at the given level. 'tested' = used in the hole tests behind the published numbers."""
_P = 'representations/predictions/surfaces/'
PRESETS = {
    'PHerc0139': dict(ct='PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr', ct_level=0,
                      pred='PHerc0139/' + _P + '20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr', pred_level=0,
                      mesh_suffix='-on-20250728140407-9.362um-t2.tifxyz', tested=True),
    'PHerc0814': dict(ct='PHerc0814/volumes/20250804134230-9.362um-1.2m-113keV-masked.zarr', ct_level=0,
                      pred='PHerc0814/' + _P + '20250804134230-surface-20260413222639-surface-m7-L0-th0.2.zarr', pred_level=0,
                      mesh_suffix='-on-20250804134230-9.362um.tifxyz', tested=True),
    'PHerc0500P2': dict(ct='PHerc0500P2/volumes/20250820143440-9.362um-1.2m-113keV-masked.zarr', ct_level=0,
                        pred='PHerc0500P2/' + _P + '20250820143440-surface-20260413222639-surface-m7-L0-th0.2.zarr', pred_level=0,
                        mesh_suffix='-on-20250820143440-9.362um-t2.tifxyz', tested=True),
    'PHerc0841': dict(ct='PHerc0841/volumes/20250821151531-9.366um-1.2m-113keV-masked.zarr', ct_level=0,
                      pred='PHerc0841/' + _P + '20250821151531-surface-20260413222639-surface-m7-L0-th0.2.zarr', pred_level=0,
                      mesh_suffix='-on-20250821151531-9.366um.tifxyz', tested=False),
    # PHerc1451 2.4 um 78 keV scan read at level 2 (~9.6 um voxels); meshes must first be mapped into this frame
    # (examples/fetch_1451_l2.py: project affine 116 keV 8.64 um -> 78 keV 2.4 um, then /4).
    'PHerc1451L2': dict(ct='PHerc1451/volumes/20260319101107-2.399um-0.2m-78keV-masked.zarr', ct_level=2,
                        pred='PHerc1451/' + _P + '20260319101107-surface-20260413222639-surface-m7-L2-th0.2.zarr', pred_level=0,
                        mesh_suffix=None, tested=True),
    # NOT established (tight scrolls; tested, solver A did not beat the local tracer there; truth traces unreliable)
    'PHerc1203': dict(ct='PHerc1203/volumes/20250820131727-9.362um-1.2m-113keV-masked.zarr', ct_level=0,
                      pred='PHerc1203/' + _P + '20250820131727-surface-20260413222639-surface-m7-L0-th0.2.zarr', pred_level=0,
                      mesh_suffix=None, tested=False),
    'PHerc0800': dict(ct='PHerc0800/volumes/20250521135224-8.640um-1.2m-116keV-masked.zarr', ct_level=0,
                      pred='PHerc0800/' + _P + '20250521135224-surface-20260413222639-surface-m7-L0-th0.2.zarr', pred_level=0,
                      mesh_suffix=None, tested=False),
}
