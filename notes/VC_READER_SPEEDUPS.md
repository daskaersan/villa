# Two faster vc_reader paths with byte-identical output

Status as of 2026-12-14. This page describes two small branches of
[ScrollPrize/villa](https://github.com/ScrollPrize/villa) that are published on the fork
`daskaersan/villa`. Both make a hot spot in `vc_reader` (the C++ data reader used by
`vc_render_tifxyz`, the tracer and VC3D) cheaper, and both give exactly the same output bytes as
villa main.

**How these were made.** The code, the measurements and this page were prepared with AI assistance
(Claude, an AI coding assistant). The branches are offered as-is on the fork. They are **not**
upstream pull requests and have not been reviewed by the villa maintainers. villa's contribution
guidelines ask for human-written commentary on AI-assisted PRs; nobody has written that, so no PR
was opened.

| branch on daskaersan/villa | head commit | changes | what gets faster |
|---|---|---|---|
| `vc-reader-avx2-row-sampler` | `e848a42a9040` | `vc_reader/src/cpp/grid/grid.cpp` only, 2 commits, +72 -17 | 8-bit surface sampling on x86 CPUs with AVX2 (e.g. `vc_render_tifxyz`): 8-13% less CPU per render in our test |
| `vc-reader-sha256-cpu-instructions` | `87c6c0edadfe` | `vc_reader/src/cpp/sigv4.hpp` only, 2 commits, +108 -12 | SHA-256 hashing of cached files: 4.7x faster on an x86 server core, 5.7x on an Apple M4 core |

Both branches start from villa main `f182f60` (2026-12-12). On 2026-12-14 both rebase onto the
current villa main `2546c088cca7` with no conflicts, and the two files they change have not changed
upstream since `f182f60` (details in [Status on current villa main](#status-on-current-villa-main)).

Sources: the numbers below come from the measurement records kept with this project
(`tool-speedups/villa-cpp/`: `RESULT.md`, `NOTES.md`, `evidence/`, `mac-test/RESULT.txt`). Each
table names its file. The checks repeated today are listed in [VC_READER_SPEEDUPS_CHECK.md](VC_READER_SPEEDUPS_CHECK.md) next to this page.

---

## 1. `vc-reader-avx2-row-sampler`: faster surface rendering on x86

### What it changes

Two commits, both in `vc_reader/src/cpp/grid/grid.cpp`, both inside the existing
`#if defined(__x86_64__)` AVX2 code. Nothing else is touched. arm64 and other builds compile the
same code as before. On an M4 Mac, `grid.cpp` run through the preprocessor with its own compile
command gave byte-identical output with and without the commits (6,266,915 bytes;
`mac-test/RESULT.txt` section 2).

1. `5b2f578a` (+23 -10): *the AVX2 row sampler loads a tile's points by axis instead of gathering
   them for every layer.*
2. `e848a42a` (+49 -7): *the AVX2 row sampler takes cells across a chunk edge instead of handing
   them to the scalar path.*

### Why it is faster

The renderer samples the volume at every layer (for example 65 layers along the surface normal)
for each pixel. Before the change, the vector code re-collected the same surface points from
memory for every layer. It also sent any sample whose 2x2x2 voxel cell crosses a chunk boundary to
the slow one-at-a-time path, and that path alone took 11% of the CPU in a 65-layer render
(`PROFILE.md`, `NOTES.md`). Now each tile's points are rearranged once. Cells that cross a chunk
edge read their eight voxels one by one but stay in the vector arithmetic. The arithmetic, and the
order in which it is done, is unchanged, so the results are bit-for-bit the same.

### Speed

**Linux x86-64:** one core of a shared 4-core Intel Xeon (Sapphire Rapids, 2.3 GHz), Ubuntu 24.04,
GCC 13.3, Release `vc_reader`, `OMP_NUM_THREADS=1`, warm page cache. Builds were alternated run by
run, and the table gives the median with the range in brackets. Data: PHerc0139 segment w025 on the
9.362 um volume, a 2048x2048 crop, 65 layers.
Sources: `evidence/fin_zarr_times.txt`, `evidence/fin_tif_times.txt`, `evidence/final_stats.txt`.

| case | main `f182f60` | branch | change |
|---|---|---|---|
| zarr output, no pyramid, CPU time, n=7 | 3.79 s (3.64-3.99) | 3.30 s (3.20-3.67) | -12.9%, faster in 7 of 7 paired runs |
| zarr output, wall time, n=7 | 4.69 s (4.44-5.21) | 4.29 s (4.13-4.76) | -8.5% |
| LZW TIFF stack, CPU time, n=7 | 6.93 s (6.77-7.31) | 6.36 s (6.32-6.87) | -8.2%, faster in 7 of 7 |
| LZW TIFF stack, wall time, n=7 | 8.08 s (7.64-8.53) | 7.76 s (7.34-8.14) | -4.0% |
| 1 layer (`-n 1`), CPU time, n=5 | 0.38 s | 0.39 s | no gain, no measurable cost |

The TIFF case gains less because LZW compression in libtiff takes about 37% of a single-threaded
TIFF render, and this branch does not touch it (`RESULT.md`).

Noise caveats: the box is shared with other jobs. The ranges overlap, so trust the paired "7 of 7"
counts and the medians, not single runs. Only single-thread runs were timed. Multi-core scaling was
not measured.

**Apple M4 (arm64):** no speed change is expected or claimed. The changed code is x86-only, and
arm64 builds compile to the same code (see above).

### Identical output (evidence)

- Render outputs compared against main with 1 and 4 OpenMP threads: a 65-layer TIFF stack plus a
  zarr with pyramid, 415 files in all. TIFFs were compared as decoded pixels and zarr files byte for
  byte. All identical (`NOTES.md`, `RESULT.md`).
- 8 more settings, every file compared byte for byte, all identical: slice step 0.5 with flipped
  normals, scale 0.5, scale 2 with slice step 0.25, linear surface interpolation, 1 layer, mean
  accumulation, rotate 90 + flip, and a crop that runs past the stored chunks into fill values
  (`evidence/settings_final.txt`, made with `scripts/settings_check.sh`).
- Tests on Linux x86-64: all 60 registered vc_reader C++ tests pass (Release,
  `-DVC_READER_BUILD_NATIVE_TESTS=ON`; `test_native_sftp` needs `openssh-sftp-server`).
  `test_native_grid` passes on main, with commit 1 alone, and with both commits. An early draft of
  commit 2 failed it and was fixed before publishing (`evidence/test_native_grid_*.log`). Four
  volume-cartographer core tests that sample through `vcr::grid` also pass: `test_viewer_sampling`
  16/16 (CUDA part skipped), `test_surface_query_set` 4/4, `test_quadsurface_components` 7/7,
  `test_quadsurface_store` 6/6 (`evidence/phase2/coretest_*.log`). Note: these Linux tests ran on a
  tree with both branches' x86 commits applied together.
- Tests on macOS (M4): 53 of 60 vc_reader tests pass, including `test_native_grid`,
  `test_native_sampling`, `test_native_display` and `test_native_composite`. The other 7 fail or do
  not build **on unmodified main too**, with the same messages, for macOS reasons outside these
  files (`mac-test/RESULT.txt` section 1):
  - `benchmarks/cache_contention.cpp:86`: `std::max(uint64_t, size_t)` does not compile on macOS,
    so the 3 `test_cache_contention_*` tests do not run;
  - `tests/c/test_c_api.c:139`: `mkdtemp` is undeclared without `<unistd.h>`, so `test_c_api` does
    not run;
  - `test_native_sftp` and `test_native_zarr` fail because `tests/cpp/sftp_fixture.hpp:40` uses
    `/proc/self/exe`, which exists only on Linux;
  - `test_native_cache_adoption` fails with "disk cache entry outside its root" (probably the
    `/var` -> `/private/var` temp path).
- Tracer sanity check: `vc_grow_seg_from_seed --inpaint` gave byte-identical output tifs with the
  patched library (`evidence/tracer_identity.txt`). The tracer spends only 0.06% of its CPU in
  `libvc_reader_native.so`, so this only shows that the tracer's output is unchanged. It is not
  evidence of a speed-up.

### Overlap with villa PR #2837 (NEON row sampler for arm64)

PR #2837 also reworks the shared row loop in `grid.cpp`. It was checked on 2026-12-12 with #2837's
`grid.cpp` and its extended `test_native_grid` on `f182f60` (`evidence/phase2/pr2837_*.txt`):

- Commit 2 applies cleanly on top of #2837. Output is identical to #2837 alone and to main (zarr
  259 files, TIFF 65, zarr + pyramid at 4 threads 350 files), and #2837's test passes.
- Commit 1 conflicts textually with #2837. An x86-only adaptation (+29 -8, not on the fork branch)
  gave identical output on the same sets and the 8 extra settings.
- Timing on top of #2837, n=5, on a core shared with another job (so about 25% slower than the
  table above): #2837 4.95 s CPU, #2837 + commit 2 4.50 s (-9%), #2837 + commit 2 + adapted
  commit 1 4.15 s (-16%) (`evidence/phase2/pr2837_render_stats.txt`).
- Today (2026-12-14), #2837's head is `a8ace2662c0c` (last commit dated 2026-12-06), which is not
  in villa main. A trial merge of this branch with that head still conflicts in `grid.cpp`, as
  expected from commit 1.

### Limits

- x86-64 with AVX2 only, 8-bit volumes, trilinear sampling. Other data types and CPUs take the old
  paths.
- Cache-only requests (`Request::cachedOnly`, used for progressive display) deliberately keep the
  old path for chunk-edge cells, so that the order in which chunks arrive mid-frame is unchanged.
- The speed-up was measured single-threaded on one data set and one crop. Windows, CUDA and the
  Python tests were not run.

---

## 2. `vc-reader-sha256-cpu-instructions`: SHA-256 with the CPU's SHA instructions

### What it changes

Two commits, both in `vc_reader/src/cpp/sigv4.hpp`:

1. `36892412` (+77 -12): on x86, whole 64-byte blocks go through the SHA extensions
   (`sha256rnds2`, `sha256msg1`, `sha256msg2`) when CPUID reports them. The check runs once per
   process, the same way the AVX2 sampler checks for AVX2. Otherwise the old portable code runs.
2. `87c6c0edadfe` (+31 -0): on arm64, when the compiler targets the Armv8 crypto extension
   (`__ARM_FEATURE_SHA2`, which Apple clang sets for every arm64 Mac), the Armv8 SHA-2 intrinsics
   are used. Other arm64 builds keep the portable code.

### Why it is faster

`vc_reader` hashes every file it opens through its file cache with SHA-256, to give the file an
identity token (`EncodedFiles::identity`). The tracer opens its streamed normal-grid slices this
way. The portable C++ SHA-256 runs at about 155 MB/s on one x86 server core and about 390 MB/s on
one M4 core. Modern CPUs have dedicated SHA-256 instructions that are several times faster. It is
the same SHA-256, so every digest, and everything keyed by one, stays the same.

### Speed

All runs are single-threaded, on a warm page cache, and read the files with 64 KiB `pread`s, the
same way `identity()` does.

| machine | input | main | branch | change | source |
|---|---|---|---|---|---|
| Linux x86-64, one Sapphire Rapids core (2.3 GHz), GCC 13.3 | all 4,686 cached PHerc0139 m7 normal-grid files, 2.29 GB, n=3 | 14.64-14.80 s (~155 MB/s) | 3.02-3.17 s | 4.7x | `evidence/phase2/sha_micro_times.txt`, `NOTES.md` |
| same, OpenSSL EVP SHA-256, for reference | same | - | 3.06-3.21 s | as fast as OpenSSL | same |
| Apple M4 (arm64), Apple clang 21 | 4,378 cached PHerc0814 m7 normal-grid files, 3.00 GB, n=3 | 7.70-7.73 s (388-390 MB/s) | 1.34-1.35 s (2,226-2,237 MB/s) | 5.7x | `mac-test/RESULT.txt` section 5 |
| Apple M4 | 8 large files (checkpoints/arrays), 2.04 GB, n=3 | 389-391 MB/s | 2,291-2,337 MB/s | ~6.0x | `mac-test/RESULT.txt` section 4, `mac-test/timing.txt` |

Inside a real tracer run (Linux x86): a warm `vc_grow_seg_from_seed --inpaint` run on PHerc0139
w025 with 6 holes, 1 thread. perf attributes 7.16 s and 6.99 s of CPU to SHA-256 on main, against
1.27 s and 1.32 s with the branch, in two alternating pairs. That is 5.7 to 5.9 s less hashing out
of about 168 s CPU per run, about 3.5%. **No total tracer speed-up is claimed.** The total CPU
times (main 168.6 s and 167.4 s, branch 168.0 s and 168.0 s) are inside the roughly +-3% noise of
the shared core (`NOTES.md`, `evidence/phase2/tracer_perf_*.txt`).

Measurement trap: `Sha256` is inline code in a header. Its functions are emitted as weak symbols in
several libraries and in the tracer executable, and every call binds to the executable's copy.
Swapping only `libvc_reader_native.so` therefore still runs the old hashing. An A/A run showed this
(`evidence/phase2/tracer_AA_libswap_times.txt`). A normal full build of the branch has the new code
everywhere.

### Identical output (evidence)

- x86 (GCC 13 at -O2 and at -O3 `-march=x86-64-v3`, Clang 18): the standard test vectors (empty,
  "abc", the 448-bit message, one million "a") and 16,804 random inputs of 0-4,200 bytes, fed in
  random pieces and byte by byte below 300 bytes, give the same digests as main's code and as
  OpenSSL. All 4,686 real grid files give the same digests as coreutils `sha256sum`
  (`NOTES.md`, `evidence/phase2/grid_digests_*.txt.gz`).
- Tracer output (x/y/z, mask, generations, inpaint_support, growth_exclusions tifs) is
  byte-identical, and `meta.json` differs only in uuid and elapsed time
  (`evidence/phase2/tracer_identity_sha.txt`).
- Apple M4: 16,812 test cases with 0 mismatches. All 4,378 real grid files and the 8 large files
  give the same digests as `shasum -a 256` and as main's code. The binary contains the `sha256h`
  instruction, so the fast path really is compiled in (`mac-test/RESULT.txt` sections 3 and 5).
- Tests on Linux x86-64: all 60 vc_reader C++ tests pass, including `test_native_zarr_writer` (S3
  SigV4 signing uses SHA-256) and `test_native_sources` (`snapshotSha256`)
  (`evidence/phase2/ctest_*.log`, with the x86 commit).
- Tests on macOS (M4) with both commits: 53 of 60 pass, including `test_native_sources` and
  `test_native_zarr_writer`. The same 7 fail on unmodified main for the macOS reasons listed in
  section 1.
- arm64 was also checked under qemu-aarch64 with GCC 13 and Clang 18 (`RESULT.md`).
- Repeated today (2026-12-14) on this Linux box, against the rebased branch head and the current
  main's `sigv4.hpp`: the same test-vector and random-input check (16,812 cases) gave 0 mismatches
  with GCC 13.3 -O2, GCC 13.3 -O3 `-march=x86-64-v3` and Clang 18.1.3 -O2 (see [VC_READER_SPEEDUPS_CHECK.md](VC_READER_SPEEDUPS_CHECK.md)). On
  x86, the arm64 commit changes nothing: `sigv4.hpp` from commit 1 and from the branch head
  preprocess to the same 3,089,761 bytes.

### Limits

- The speed-up applies only to the hashing. Most tools spend little time there. In the tracer run
  above it was about 4% of the CPU.
- x86 needs a CPU with the SHA extensions. Intel and AMD have shipped them for years, but older
  CPUs fall back to the portable code. arm64 needs a compiler target with the crypto extension.
  This is always the case on Apple Silicon. On other arm64 builds it depends on `-march`.
- Not run: Windows, Python tests.

---

## How to try it

Either fetch the fork branch:

```
git clone https://github.com/ScrollPrize/villa && cd villa
git fetch https://github.com/daskaersan/villa vc-reader-avx2-row-sampler        # or vc-reader-sha256-cpu-instructions
git checkout -b try-speedup FETCH_HEAD
git rebase origin/main      # optional; clean on 2026-12-14 (main 2546c088cca7)
```

or apply the patches to your own checkout with `git am` (0001+0002 for the row sampler, 0003+0004
for SHA-256). On 2026-12-14 both pairs applied cleanly to main `2546c088cca7`, and the resulting
trees equal the rebased branches.

Build and test only `vc_reader` (this is how the macOS run was configured; see
`mac-test/RESULT.txt` section 1):

```
cmake -S vc_reader -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DVC_READER_BUILD_PYTHON=OFF -DVC_READER_BUILD_NATIVE_TESTS=ON
ninja -C build
cd build && ctest
```

To see the render speed-up, time `vc_render_tifxyz` on a 65-layer crop before and after, for
example:

```
vc_render_tifxyz -v PHerc0139/20250728140407-9.362um-1.2m-113keV-masked.zarr \
  -s 20250108000000-on-20250728140407-9.362um.tifxyz --scale 1 -g 0 -n 65 \
  --crop-x 2000 --crop-y 2000 --crop-width 2048 --crop-height 2048 --zarr-output out.zarr --pyramid false
```

For the SHA-256 branch, remember to rebuild the executables as well, not only the library (see the
measurement trap above).

## Status on current villa main

Checked on 2026-12-14 with anonymous git only (the full commands are in [VC_READER_SPEEDUPS_CHECK.md](VC_READER_SPEEDUPS_CHECK.md)):

- villa main is at `2546c088cca7`, one commit after `f182f60` (#2930, `vc_object_store`). That
  commit changes nothing under `vc_reader/`. `grid.cpp` and `sigv4.hpp` are unchanged since
  `f182f60`.
- `vc-reader-avx2-row-sampler` rebases onto `2546c088cca7` with no conflicts, and `git range-diff`
  shows both commits unchanged.
- `vc-reader-sha256-cpu-instructions` rebases the same way, also with both commits unchanged.
- Because the changed files and the rest of `vc_reader` are byte-for-byte the same as at `f182f60`,
  the earlier output-identity and timing evidence still applies. The heavy render and tracer runs
  were therefore not repeated.
- Nothing upstream does the same thing yet. Among villa PR heads numbered 2600 and above (378
  refs), six change `grid.cpp` or `sigv4.hpp`, and none of them is in main. Git alone cannot show
  whether a PR is open or closed.
  - #2837 is the NEON row sampler for arm64 (head `a8ace2662c0c`). It is related but targets arm64;
    see the overlap section above.
  - #2848 lowercases S3 header names in SigV4 signing. It is unrelated to hashing speed and merges
    with the SHA-256 branch without conflict.
  - #2639, #2647, #2690 and #2971 make other changes (bicubic context, a CUDA 13.3 build fix,
    coverage reporting, multi-channel volumes). None of them changes the AVX2 point gathering, the
    chunk-edge path or SHA-256.

## What is not claimed

- No total speed-up of the tracer.
- No speed change for the row-sampler branch on arm64 or with CUDA.
- No measurement on Windows or with multiple threads.
- The branches are offered as-is on the fork. They are not upstream PRs and have no maintainer
  review.
