"""Toy 'models' for the self-test (no network). They check the harness, not any real model.
- density  : mean gray 1-3 layers inside the face (a model that sees a thin dense crust)  -> expected PASS
- noise    : seeded random map                                                            -> expected FAIL E2
- any_edit : |stack - unpasted host| summed over layers (fires on ANY edit, ink or sham)    -> expected FAIL E1"""
import hashlib
import numpy as np
from .base import Adapter
from ..synthink.face import find_face, aligned


class Density(Adapter):
    name = 'toy-density'

    def predict(self, stack, ctx):
        v = stack.astype(np.float32); face, _ = find_face(v); return aligned(v, face, [-3, -2, -1]).mean(0)


class Noise(Adapter):
    name = 'toy-noise'

    def predict(self, stack, ctx):
        seed = int(hashlib.sha1(f"{ctx['host']}-{ctx['arm']}-{ctx.get('reversed')}".encode()).hexdigest()[:8], 16)
        return np.random.default_rng(seed).normal(size=stack.shape[1:]).astype(np.float32)


class AnyEdit(Adapter):
    name = 'toy-any-edit'

    def predict(self, stack, ctx):
        base = ctx['unpasted'][::-1] if ctx.get('reversed') else ctx['unpasted']
        return (np.abs(stack.astype(np.float32) - base.astype(np.float32)).sum(0)
                + np.random.default_rng(7).normal(0, 1e-3, stack.shape[1:])).astype(np.float32)
