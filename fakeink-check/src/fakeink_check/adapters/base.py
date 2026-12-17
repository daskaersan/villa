"""Model plugin interface.

An adapter turns one host stack into one 2D ink map. That is all fakeink-check needs from a model.

    class MyAdapter(Adapter):
        name = 'my-model'
        native_um = 2.4                       # voxel size the model was trained at (informational)
        def load(self): ...                   # build the network, load weights (called once per worker process)
        def predict(self, stack, ctx): ...    # stack: uint8 (109, H, W) -> float32 (H, W), larger = more ink

The stack convention (the same for every host and arm):
- 2.4 um surface volume, 109 layers, H x W = 1216 x 896 (2.215 um for PHerc0500P2, 2.399/2.401 um for the others);
- papyrus at LOW layer index, the written face near layer 54-71 (find_face ~ 53-71), air beyond it at high index;
- the layer axis points toward the scroll centre (the usual "recto up" render).
For the reversed-stack control the harness passes stack[::-1] (and ctx['reversed'] = True); an adapter must not undo it.

A 3D model that outputs a volume should return the max over the shell around the face (e.g. find_face(stack) - 12 ..
+ 6 layers); a 9 um model must resample the stack itself (see adapters/reader9um.py for the recipe used here) and
return the map on the host's H x W grid.

ctx carries: host (int), arm ('unpasted' | 'ink' | 'sham'), reversed (bool), tile_cache (dict or None: an adapter may
store exact per-tile outputs there, keyed by the tile bytes, so identical tiles of the three arms are run once).
Toy adapters may also read ctx['unpasted'] (the unpasted host stack) to emulate a model that reacts to any edit.

Load your own adapter with  --model path/to/file.py:ClassName  (the file is imported, so only use code you trust).
"""
import hashlib
import numpy as np


class Adapter:
    name = 'adapter'
    native_um = 2.4
    description = ''

    def __init__(self, **opts):
        self.opts = opts

    def load(self):
        pass

    def predict(self, stack, ctx):
        raise NotImplementedError

    def info(self):
        return dict(name=self.name, native_um=self.native_um, description=self.description, opts=self.opts)


def tile_key(*arrays):
    h = hashlib.sha1()
    for a in arrays: h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def cached(cache, key, fn):
    """exact reuse: identical input bytes -> stored output"""
    if cache is None: return fn()
    if key not in cache: cache[key] = fn()
    return cache[key]
