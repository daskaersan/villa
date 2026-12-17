"""Built-in adapters. Use --model <name> or --model path/to/file.py:ClassName for your own."""
import importlib, importlib.util, os

BUILTIN = {
    'ink_canonical_2um': ('fakeink_check.adapters.r152', 'R152'),
    'hecate-2.4um': ('fakeink_check.adapters.hecate', 'Hecate'),
    'reader-v3': ('fakeink_check.adapters.reader9um', 'ReaderV3'),
    'reader-v3-DR': ('fakeink_check.adapters.reader9um', 'ReaderV3DR'),
    'reader-v3-DR_SL_5050': ('fakeink_check.adapters.reader9um', 'ReaderV3DR5050'),
    'reader-v4': ('fakeink_check.adapters.reader9um', 'ReaderV4'),
    'ink_9um-seed42': ('fakeink_check.adapters.reader9um', 'Ink9umS42'),
    'ink_9um-seed43': ('fakeink_check.adapters.reader9um', 'Ink9umS43'),
    'reader-v2': ('fakeink_check.adapters.reader9um', 'ReaderV2'),
    'reader-pu-deconly-soup50': ('fakeink_check.adapters.reader9um', 'ReaderPU'),
    'ink9um-dense': ('fakeink_check.adapters.reader9um', 'Dense9um'),
    'hecate-9.6um': ('fakeink_check.adapters.hecate', 'Hecate96'),
    'nestorvfx-A': ('fakeink_check.adapters.reader9um', 'NestorA'),
    'nestorvfx-B': ('fakeink_check.adapters.reader9um', 'NestorB'),
    'nestorvfx-C': ('fakeink_check.adapters.reader9um', 'NestorC'),
    'nestorvfx-D': ('fakeink_check.adapters.nestor', 'NestorD'),
    'nestorvfx-D1': ('fakeink_check.adapters.nestor', 'NestorD1'),
    'v8-in': ('fakeink_check.adapters.v8in', 'V8in'),
    'toy-density': ('fakeink_check.adapters.toy', 'Density'),
    'toy-noise': ('fakeink_check.adapters.toy', 'Noise'),
    'toy-any-edit': ('fakeink_check.adapters.toy', 'AnyEdit'),
}


def get_adapter(spec, opts=None):
    """spec: a built-in name, 'package.module:Class', or 'path/to/file.py:Class'"""
    opts = opts or {}
    if spec in BUILTIN:
        mod, cls = BUILTIN[spec]; return getattr(importlib.import_module(mod), cls)(**opts)
    if ':' not in spec: raise SystemExit(f'unknown model {spec!r}; built-ins: {", ".join(BUILTIN)}; or give file.py:Class')
    path, cls = spec.rsplit(':', 1)
    if path.endswith('.py') and os.path.exists(path):
        s = importlib.util.spec_from_file_location('fakeink_user_adapter', path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    else: m = importlib.import_module(path)
    return getattr(m, cls)(**opts)
