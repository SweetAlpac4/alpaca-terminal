# Linux build capacity

The native job uses an x64 Ubuntu 24.04 hosted runner with an Ubuntu
26.04 container. The successful runs and the failed attempts share
runner application version 2.338.2 and hosted image 20261129.29.1.
The private repository currently has no registered self-hosted runner.

| Run and stage | CPUs | Available RAM (MiB) | Swap free (MiB) | Disk free (MiB) | Result |
|---|---:|---:|---:|---:|---|
| [50804467797](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50804467797), pinned Ghostty build | 4 | 14,466 | 3,071 | 88,085 | Passed, two jobs |
| [50825308599](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/50825308599), alpha VT and C test build | 4 | 14,776 | 3,071 | 84,749 | Passed, one job |
| Same alpha run, app build | 4 | 14,945 | 3,071 | 83,118 | Passed, two jobs |
| [51038784483](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51038784483), attempt 1, VT guard | 2 | 6,924 | 3,071 | 10,353 | Stopped before compile |
| Same run, attempt 2, VT guard | 2 | 6,819 | 3,071 | 10,353 | Stopped before compile |
| [51043754255](https://github.com/SweetAlpac4/alpaca-terminal/actions/runs/51043754255), capacity-only probe | 2 | 6,998 | 3,071 | 12,035 | Container resource report |

The current standard VM showed 7.75 GiB physical memory. Its container had
unlimited cgroup memory and CPU quota with affinity to two CPUs. Its
474.8 MiB cgroup high-water mark covers checkout, installation and reporting.
There was no compiler in the probe. Prior full job logs contain pre-stage
availability and runtime results. They do not provide a compiler peak.
The earlier one-job N100 OOM recorded 5,443,020 KiB anonymous RSS for the
killed Zig process. That is neither peak tree memory nor a measurement of
the current hosted runner. [Capacity report](../benchmarks/n100-20261222/ci-capacity.json)

The observed VM sizes agree with GitHub's documented standard public
and private runner sizes. Changing the Ubuntu tag on the private job
does not provide the missing RAM. The guard still requires at least
9,216 MiB available and 6,144 MiB free disk for native compilation. Native
VT tests use Zig 0.17.0 in debug with `-j1 -Dcpu=baseline`. The GTK
build uses release-fast, baseline CPU, both display backends and the existing
system-library flags. It uses two jobs only when the RAM and CPU thresholds
in build.sh allow it. Swap does not satisfy the guard.
[GitHub-hosted runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

The existing cache restores zig-pkg and Zig's global cache. The passing
reference job missed the key. The alpha job and both failed private
attempts hit the same key. Splitting VT and app builds across standard
8 GB hosts preserves coverage but does not fix either guarded compile.
Splitting compilation and runtime testing can be useful once a provisioned
builder produces a checksummed artifact from the exact revision and flags.
The Rust-only workflow can consume the verified pinned SDK for offline
experiments. Its result qualifies the SDK test scope.

The new `resources_only` dispatch checks the same label and container
without starting native or SDK builds. Future full jobs log available
memory, swap, disk, CPU affinity and cgroup limits around each guarded
stage. The child RSS high-water mark describes the largest child, while
the cgroup high-water mark includes other work in that cgroup. Neither is
a measurement of simultaneous compiler-tree peak. A lower-memory build
proposal still needs matched stage measurements under the same flags
and complete test results.

The remaining no-new-service path is an already available, authorized
Linux builder with at least 9,216 MiB usable headroom. Run the normal
guards and exact-revision checks there. No matching builder is currently
registered or available in this workspace. A larger GitHub-hosted runner
requires an eligible plan and is billed. Keep the branch isolated until
the native gate can run. Avoid repeated native retries on the current
standard private VM.
[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
