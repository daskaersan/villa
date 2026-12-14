# Notes, December 2026

Working notes about [ScrollPrize/villa](https://github.com/ScrollPrize/villa), kept on this fork. They were
prepared with AI assistance (Claude, an AI coding assistant) and are offered as-is. They are not villa's
official documentation and have not been reviewed by the villa maintainers.

| page | what it covers |
|---|---|
| [APPLE_SILICON_BUILD.md](APPLE_SILICON_BUILD.md) | Building VC3D and the `vc_*` tools from source on an Apple Silicon Mac, checked on 2026-12-14 against villa main `2546c088cca7`; which old workarounds are no longer needed; using the Python bindings together with PyTorch (one OpenMP runtime) |
| [VC_READER_SPEEDUPS.md](VC_READER_SPEEDUPS.md) | Two `vc_reader` speed-up branches on this fork (`vc-reader-avx2-row-sampler`, `vc-reader-sha256-cpu-instructions`), with byte-identical output |
| [VC_READER_SPEEDUPS_CHECK.md](VC_READER_SPEEDUPS_CHECK.md) | The checks of those two branches against villa main repeated on 2026-12-14 |

Note: `VC_READER_SPEEDUPS_CHECK.md` lists a SHA-256 checksum for the speed-up page under its original file
name `SPEEDUPS.md`. The copy here differs from that file only in three links that now point to
`VC_READER_SPEEDUPS_CHECK.md`, so its checksum is different.
