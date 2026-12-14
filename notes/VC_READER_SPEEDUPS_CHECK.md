# CHECK: vc_reader speed-up branches against current villa main (2026-12-14, ~17:15-17:45 UTC)

Box: shared Ubuntu 24.04 Linux, 4 cores (CPU flags include `avx2` and `sha_ni`), 15 GB RAM, git 2.43.0,
GCC 13.3.0, Clang 18.1.3. All git access was anonymous over HTTPS. The GitHub API was not used.
The scratch clone is at /tmp/villa-check (blob:none partial clone) and the harness is at /tmp/shacheck.
Nothing was pushed or posted, and the fork branches were not changed.

## 1. Refs

    git ls-remote https://github.com/ScrollPrize/villa refs/heads/main
      2546c088cca73607fcbfd2a657177c39524183cf  refs/heads/main
    git ls-remote https://github.com/daskaersan/villa 'refs/heads/vc-reader-*'
      e848a42a9040b990bb29123a25108dcc61560f21  refs/heads/vc-reader-avx2-row-sampler
      87c6c0edadfef502c62195ba0293f9e11ab9015a  refs/heads/vc-reader-sha256-cpu-instructions
    git ls-remote https://github.com/ScrollPrize/villa 'refs/pull/*/head'   -> 2,695 PR heads
      no PR head equals e848a42a or 87c6c0ed; refs/pull/2837/head = a8ace2662c0c4407577e0352255b813cedd764bb

## 2. What changed upstream since f182f60

    git init -q; git fetch --filter=blob:none https://github.com/ScrollPrize/villa main:refs/remotes/up/main
    git fetch --filter=blob:none https://github.com/daskaersan/villa \
        vc-reader-avx2-row-sampler:refs/remotes/fork/avx2 vc-reader-sha256-cpu-instructions:refs/remotes/fork/sha
    git merge-base up/main fork/avx2 ; git merge-base up/main fork/sha     -> f182f60bde29... (both)
    git rev-list --count f182f60..up/main                                 -> 1
    git log f182f60..up/main  -> 2546c088 2026-12-14 "vc_object_store: vc_object_sync ... (#2930)"
    git diff --name-only f182f60 up/main  -> 37 files: 33 vc_object_store/, 3 spiral-fitting/, .github/workflows/vc3d-ci.yml
    git diff --stat f182f60 up/main -- vc_reader                          -> (empty)

Result: nothing under vc_reader/ changed, including grid.cpp and sigv4.hpp.

## 3. Rebase and git am

    git checkout -B rb-avx2 fork/avx2 && git rebase up/main   -> OK, 98f85808 (+72 -17 grid.cpp vs main)
    git checkout -B rb-sha  fork/sha  && git rebase up/main   -> OK, d6abdf79 (+108 -12 sigv4.hpp vs main)
    git range-diff f182f60..fork/avx2 up/main..rb-avx2        -> 1: 5b2f578a = 168fb92a, 2: e848a42a = 98f85808
    git range-diff f182f60..fork/sha  up/main..rb-sha         -> 1: 36892412 = 2d1c041b, 2: 87c6c0ed = d6abdf79
    git checkout -B amtest  up/main && git am pr-final/patches/0001* 0002*  -> OK, tree == rb-avx2
    git checkout -B amtest2 up/main && git am pr-final/patches/0003* 0004*  -> OK, tree == rb-sha

(The rebased commits above exist only in the scratch clone. The committer identity there is a placeholder.)

`git patch-id --stable` (first 12 hex characters) matches for the fork commits, the pr-final patches and the
older patches/ copies that the Linux measurements used:
0001 10234dbdb529, 0002 91d47fbcf7f8, 0003 1abc34923d4b, 0004 3870dd6c8ca9. So the code that was measured is
the code on the fork branches.

## 4. Upstream PRs touching the same files

    awk '... PR number >= 2600 ...' -> 378 refspecs; git fetch --filter=blob:none <villa> +refs/pull/N/head:refs/prs/N ...
    for each: git diff --name-only $(git merge-base up/main refs/prs/N) refs/prs/N -- vc_reader/src/cpp/grid/grid.cpp vc_reader/src/cpp/sigv4.hpp

| PR | head | file | merged into main? | last commit |
|---|---|---|---|---|
| #2639 | 6bb746bf0 | grid.cpp | no | 2026-11-25 bound bicubic context to one vertex ring |
| #2647 | 05be52852 | grid.cpp | no | 2026-11-29 fix the build with CUDA 13.3 |
| #2690 | 90017d7d2 | grid.cpp | no | 2026-11-30 drop the per-lane coverage recheck on AVX2 lanes |
| #2837 | a8ace2662 | grid.cpp | no | 2026-12-06 merge main into neon-row-sampler (NEON row sampler) |
| #2848 | d6aae165e | sigv4.hpp | no | 2026-12-02 sign S3 requests with their header names lowercased |
| #2971 | 99d361f03 | grid.cpp | no | 2026-12-12 render_surface samples every channel of ZYXC and CZYX volumes |

Git cannot tell open from closed PRs, so this table only covers "not merged". None of these PRs adds
per-axis point loading, vector chunk-edge cells or SHA-256 instructions; #2837 is the related arm64 work.
PR heads below #2600 were not scanned.

Trial merges (`git merge-tree --write-tree`, blobs fetched on demand):
- avx2 branch x #2837: conflict in grid.cpp. Main x #2837 has no conflict, so the conflict comes from
  commit 0001, as recorded on 2026-12-12.
- avx2 branch x #2848 and #2971: clean.
- sha branch x #2837, #2848, #2971: clean.
- #2639, #2647 and #2690 already conflict with main itself. The conflicting files are the same with or
  without either branch, so they are stale against main and the branches add no conflict.

## 5. Re-runs

The changed files did not change upstream, so the heavy render and tracer runs were not repeated. The
existing evidence in tool-speedups/villa-cpp/ is relied on.

One light check was run because it costs seconds. The SHA-256 digest check ran against the rebased
branch head, with the current main's sigv4.hpp as the reference:

    cd /tmp/shacheck
    cp <villa-cpp>/scripts/phase2/sha_harness.cpp .
    git -C /tmp/villa-check show rb-sha:vc_reader/src/cpp/sigv4.hpp > sigv4.hpp
    git -C /tmp/villa-check show up/main:vc_reader/src/cpp/sigv4.hpp \
      | sed -e 's/^namespace vcr {/namespace vcr_ref {/' -e 's|}  // namespace vcr$|}  // namespace vcr_ref|' > sigv4_ref.hpp
    nice g++ -std=c++20 -O2 -I. sha_harness.cpp -o h -lcrypto && ./h check
        -> check: 16812 cases, 0 mismatches   (objdump: 2 sha256rnds2)
    nice g++ -std=c++20 -O3 -march=x86-64-v3 -I. sha_harness.cpp -o h -lcrypto && ./h check
        -> check: 16812 cases, 0 mismatches   (objdump: 32 sha256rnds2)
    nice clang++ -std=c++20 -O2 -I. sha_harness.cpp -o hc -lcrypto && ./hc check
        -> check: 16812 cases, 0 mismatches   (objdump: 2 sha256rnds2)

The 16,812 cases are 4 NIST vectors x 2 implementations, plus 4,201 lengths x 4 split patterns, each compared
patched == main == OpenSSL 3.0.13. This box has sha_ni, so the new path ran at runtime.

Preprocessor equivalence of the arm64 commit on x86:

    git show 36892412:vc_reader/src/cpp/sigv4.hpp > a/sigv4.hpp ; git show 87c6c0ed:... > b/sigv4.hpp
    echo '#include "sigv4.hpp"' > tu.cpp ; g++ -std=c++20 -O2 -E -P -I{a,b} tu.cpp
    -> a.i and b.i IDENTICAL, 3,089,761 bytes

No timing was run today. Peak RAM was far below 6 GB (only single-file harness compiles).

## 6. SHA256SUMS

Inputs used today:

    82baa6df4d676114c7f968ce41700c6a6ee0a354c7e7b32eced86e94ee4675ee  pr-final/patches/0001-vc_reader-the-AVX2-row-sampler-loads-a-tile-s-points.patch
    ce4bd9b8412052098b87223951282d3a3b20dc284c5f16b1ee5ff7be51f2d86d  pr-final/patches/0002-vc_reader-the-AVX2-row-sampler-takes-cells-across-a-.patch
    8a9e87df5292fc89a384e20607d5798c9fca04ccf7ce3834d408c4ce8dc26e4d  pr-final/patches/0003-vc_reader-SHA-256-uses-the-x86-SHA-extensions-where-.patch
    507b72f0c05fe4d7284d5f9b50deaa29c91e7d3a12459b13b901dd6787bb9274  pr-final/patches/0004-vc_reader-SHA-256-uses-the-Armv8-SHA-2-instructions-.patch
    f4abae609a0ecbdb07b9d495b9c34f649f472d455b4575beecb89e94d7665ff1  /tmp/shacheck/sha_harness.cpp
    0e4224fe74834eb5a0b7fe630795be8fda5b7180b61ddbacb17112c60f710954  /tmp/shacheck/sigv4.hpp (rebased sha branch)
    4d157b1eff9c0a17ec0e73b2d5ae1c906a8817f1edef2eacbf3241d36141dc3d  /tmp/shacheck/sigv4_ref.hpp (main, namespace renamed)

Files written today in roadmaps/r2/speedups/:

    2a1dd7af92fcc3963be074f18f09ba52ceaccf76b49fdfa42ff648df53bef293  SPEEDUPS.md

The checksum of CHECK.md itself cannot be listed inside it. To get it, run `sha256sum CHECK.md`.
