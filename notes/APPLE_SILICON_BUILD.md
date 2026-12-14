# Building VC3D (volume-cartographer) from source on an Apple Silicon Mac

**Tested on 2026-12-14** with villa main `2546c088cca7`
(`git ls-remote https://github.com/ScrollPrize/villa refs/heads/main` returned
`2546c088cca73607fcbfd2a657177c39524183cf` that day), on an **Apple M4 Mac mini with 16 GB RAM, macOS 26.7.3
(build 25G342)**.

**How this was made.** The build, the checks and this page were prepared with AI assistance (Claude, an AI
coding assistant) on the machine above. The page is offered as-is. It is not part of villa's official
documentation and has not been reviewed by the villa maintainers. If something here disagrees with villa's
own `volume-cartographer/README.md`, trust the README.

If you only want to *use* VC3D, you do not need any of this: villa's GitHub releases have a ready-made
`VC3D-<version>-macos-arm64.dmg` (see the README). This page is for people who want to build the GUI and the
`vc_*` command-line tools themselves, for example to test a pull request.

## Short version

On today's villa main, the official helper script works on a current Homebrew with **no workarounds**:

```bash
git clone https://github.com/ScrollPrize/villa.git
cd villa/volume-cartographer
scripts/build_macos.sh --install-deps --jobs 4
```

The programs end up in `volume-cartographer/build-macos/bin/` (`VC3D`, `flatboi` and 20 `vc_*` tools). On the M4 with
`--jobs 4` the configure took 24 s and the compile 8.5 minutes (all dependencies were already installed;
installing them the first time takes longer and downloads several GB).

Two problems that earlier versions of these notes described are **fixed upstream** and no longer need a local
change (details below). One thing still needs care: using the Python bindings and PyTorch in the same Python
process (see "Python: PyTorch and the vc modules together").

## What you need

- An Apple Silicon Mac. Intel Macs were not tested.
- Free disk: about 1 GB for the source, about 4 GB for the build folder, about 2 GB for the optional Python
  environment, plus the Homebrew packages (several GB; about 30 formulae including LLVM, Qt, OpenCV, Boost and
  GCC).
- Memory: 16 GB was enough with `--jobs 4`. The largest single compile or link step used about 5 GB.
  `--jobs` defaults to the number of CPU cores; on a 16 GB machine a lower number is safer.
- The Xcode Command Line Tools (`xcode-select --install`). The full Xcode app is not needed; this test had
  only the Command Line Tools.
- [Homebrew](https://brew.sh/). Installing Homebrew needs an administrator password.

## Step by step

1. **Install the Command Line Tools and Homebrew** if you don't have them yet, then open a new terminal.

2. **Get the source.** A full clone is large. A shallow clone is enough to build:

   ```bash
   git clone --depth 1 https://github.com/ScrollPrize/villa.git
   cd villa/volume-cartographer
   ```

3. **Build.** The helper installs any missing Homebrew formulae (`--install-deps`), configures with Homebrew's
   LLVM clang (not Apple's clang), and builds with Ninja:

   ```bash
   scripts/build_macos.sh --install-deps --jobs 4
   ```

   Tip: `HOMEBREW_NO_AUTO_UPDATE=1` in front of the command stops Homebrew from updating itself (and possibly
   upgrading other packages) during the run. The script only installs formulae that are missing; it does not
   upgrade ones you already have.

4. **Check that it works.**

   ```bash
   build-macos/bin/vc_render_tifxyz --help
   build-macos/bin/vc_grow_seg_from_seed --help
   build-macos/bin/VC3D            # the GUI; quit it with Cmd-Q
   ```

   VC3D keeps its settings in `~/.VC3D` (or in the folder named by `VC3D_CONFIG_DIR`). Note: in our test the
   remote-volume cache still went to `~/.VC3D/remote_cache` even with `VC3D_CONFIG_DIR` set, so check that
   folder's size if your disk is small.

5. **Rebuild after pulling new code:**

   ```bash
   scripts/build_macos.sh --jobs 4
   ```

   (or just `ninja -C build-macos` if nothing in the CMake setup changed).

## Workarounds: what is still needed on 2026-12-14

| problem seen in November 2026 | still needed on `2546c088cca7`? | why it happened | fixed by |
|---|---|---|---|
| `vc_reader/src/cpp/publication.cpp` stops with *"calling 'current_exception' with incomplete return type 'exception_ptr'"* | **No** | Homebrew's LLVM 23 libc++ no longer declares `std::exception_ptr` through the headers that file included; it needed `#include <exception>` | villa PR #2488 (merged) |
| Homebrew's `opencv` is 5.x and `core/src/PlaneSurface.cpp` / `QuadSurface.cpp` do not compile; the old workaround was `brew install opencv@4` plus `-DOpenCV_DIR=.../opencv@4/...` | **No** | OpenCV 5 moved `getRotationMatrix2D` / `invertAffineTransform` to the new `geometry` module and removed the `Mat_` comma initializer | villa PR #2488 (code); `volume-cartographer/CMakeLists.txt` now also maps OpenCV 5's split modules |
| Two OpenMP runtimes in one process when the Python bindings and PyPI PyTorch are used together (*"OMP: Error #15"*) | **Yes**, for Python use only (see below) | the PyTorch wheel ships its own `libomp.dylib`; villa's code uses Homebrew's | not fixed in the code; discussed in villa #2839 |

The build in this test linked Homebrew's OpenCV **5.1.0** directly. `opencv@4` was installed on the machine
from earlier tests but was not used. If you followed the old notes and set `OpenCV_DIR` to `opencv@4` in an
existing build folder, start a fresh build folder (or remove that cache entry); the plain script now works.

The C++ programs themselves have no OpenMP clash: `VC3D`, `vc_render_tifxyz` and `vc_grow_seg_from_seed` all
load exactly one `libomp.dylib`, Homebrew's (`/opt/homebrew/opt/libomp/lib/libomp.dylib`). villa links that
copy on purpose (PR #2734), because OpenBLAS also loads it and two copies would crash.

## Python: PyTorch and the vc modules together

villa's Python package `vesuvius` builds the C++ bindings (`vc.volume`, `vc.fiber_trace`, `vc_object_store`)
with `uv sync`. Those load Homebrew's `libomp.dylib`. The PyTorch wheel from PyPI brings its own copy in
`torch/lib/libomp.dylib`. In one process the two copies clash.

What we ran (from `villa/vesuvius`, with the compiler settings from villa's macOS recipe: Homebrew LLVM clang
and `SDKROOT=$(xcrun --show-sdk-path)`):

```bash
uv sync --python 3.14 --extra models --extra tests      # about 15 minutes; builds the bindings
```

This installed PyTorch 2.12.1 (the version locked by villa) on Python 3.14.10.

Then the #2839 check: import torch and the vc modules **in both orders**, run threaded vc code
(`NormalSampler` with 4 and 1 threads, `vc.fiber_trace.trace_segment`), a small Fiber3D training step on CPU
and on the GPU (MPS), and 58 of villa's Python tests, while macOS lists every loaded library.

- **Plain `python ...`:** fails in both orders with `OMP: Error #15` (exit 134). Two `libomp.dylib` are
  loaded: torch's and Homebrew's.
- **With `DYLD_LIBRARY_PATH=/opt/homebrew/opt/libomp/lib` on the same command:** passes in both orders;
  4-thread and 1-thread results are equal; 58/58 tests pass; only **one** `libomp.dylib` is loaded
  (Homebrew libomp 23.1.7).

So, when you use the vc Python modules and PyTorch in one process, start Python like this:

```bash
DYLD_LIBRARY_PATH=/opt/homebrew/opt/libomp/lib python your_script.py
DYLD_LIBRARY_PATH=/opt/homebrew/opt/libomp/lib uv run python -m pytest tests
```

Put the variable on the same line as `python`. macOS drops `DYLD_*` variables whenever it starts a protected
system program (`/bin/sh`, `/bin/zsh`, `/bin/bash`, `/usr/bin/env`), so an `export` in your shell, a
`#!/usr/bin/env python3` script run as `./script.py`, `os.system` and `subprocess(..., shell=True)` lose it.
Python's own child processes started with an argument list (DataLoader workers, `multiprocessing`) keep it.

Do **not** use `KMP_DUPLICATE_LIB_OK=TRUE` instead: it hides the error, but with two runtimes the threaded
native code can crash or hang.

This is the approach proposed in the discussion of villa #2839. As of 2026-12-14 villa's README does not
describe it yet.

## Known macOS test failures (also on unmodified main)

These are not caused by your build. They were seen on this Mac on 2026-12-12/13 with villa main `f182f60`
when building `vc_reader`'s own C++ tests (`-DVC_READER_BUILD_NATIVE_TESTS=ON`): 53 of 60 tests pass (details in [VC_READER_SPEEDUPS.md](VC_READER_SPEEDUPS.md)). The
other 7 fail or do not build on unmodified main, for macOS-only reasons:

- `benchmarks/cache_contention.cpp:86`: `std::max(uint64_t, size_t)` does not compile on macOS, so the 3
  `test_cache_contention_*` tests do not run;
- `tests/c/test_c_api.c:139`: `mkdtemp` is undeclared without `<unistd.h>`, so `test_c_api` does not run;
- `test_native_sftp` and `test_native_zarr` fail because `tests/cpp/sftp_fixture.hpp:40` uses
  `/proc/self/exe`, which exists only on Linux;
- `test_native_cache_adoption` fails with "disk cache entry outside its root" (probably because macOS's
  temporary folder `/var/...` is really `/private/var/...`).

Those test files have not changed between `f182f60` and `2546c088cca7`, but the tests were not re-run on
`2546c088cca7`. In the vesuvius Python suite, `test_fiber_workflows.py::test_restored_modules_import` fails on
macOS because `triton` is a Linux-only dependency (seen on 2026-12-11 with villa `2448d492f`).

## What was not tested

- Intel Macs, other macOS versions, the full Xcode app, Python from python.org or conda.
- A first-time install of all Homebrew dependencies (they were already installed here).
- Real work in the GUI: VC3D was started, initialised its windows and was closed after 15 seconds. Opening
  data, rendering and tracing were not exercised in this run.
- Building a `.dmg`/`.app` bundle (`scripts/deploy_macos.py`).

## Versions used

| | version |
|---|---|
| macOS | 26.7.3 (25G342), arm64 |
| Command Line Tools | 26.6 (SDK 26.5, Apple clang 21.0.0); no Xcode app |
| Homebrew | 7.0.17 |
| LLVM clang / flang (Homebrew) | 23.1.6 / 23.1.6 |
| CMake / Ninja | 4.5.1 / 1.13.2 |
| Qt (`qtbase`) | 6.12.0 |
| OpenCV | 5.1.0 |
| libomp | 23.1.7 |
| OpenBLAS / Boost / Ceres / Eigen | 0.3.34 / 1.92.0 / 2.2.0 / 5.0.1 |
| Python / uv / PyTorch | 3.14.10 (Homebrew) / 0.13.10 / 2.12.1 (PyPI wheel) |
