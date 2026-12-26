# M2 promotion readiness

Review starting point `912d7b97a`. The retained GTK comparison uses
develop `1c5641488` and instrumented application source `038b0421b`.
The production cleanup at `485be5306` removes the benchmark modes.

## Feature branch audit

The application diff is confined to `Surface.writeScreenFile`,
`PageListFormatter`, and a metadata-only page backing length accessor.
The remainder of the branch adds tests, raw measurements, the opt-in
offline Zig benchmark target and Rust SDK fixtures. The Rust harness,
its C shim and the FUSE fixture build as standalone developer tools.

- **Snapshot and ownership.** Selection ordering, endpoint normalization,
  active screen and palette lookups run under the renderer-state mutex.
  The same mutex serializes PTY writes to terminal state, reflow,
  pruning and compression. Each resident borrow ends under this lock.
  Decoded pages borrow the formatter's aligned scratch mapping and
  release their view before the mapping is reused. Trailing format
  state carries scalar row and cell counts.
- **Allocation and failure.** Resident-only captures allocate no decode
  buffer. A compressed page grows scratch lazily if needed, frees the
  earlier mapping before replacement, and reuses the resulting capacity.
  The upper bound is the largest compressed page encountered, plus the
  existing 4 KiB writer and fixed action state. The retained test fixture
  formats two compressed pages with one successful scratch allocation.
  Allocation refusal and writer failure unwind the page view, lock,
  file handle and temporary directory in that order.
- **Publication and lifetime.** Temporary files have private permissions
  and the final flush occurs before publication. The open, clipboard and
  paste actions continue to take the existing completed file path. A
  successful delivery retains the file for its consumer. Cleanup after
  failure uses the existing temporary-directory teardown and depends on
  the filesystem accepting removal. Forced process termination has no
  graceful cleanup guarantee.
- **Experimental surface.** The benchmark executable provides a live
  formatter control, lock timestamps and a failing allocator. The source
  cleanup leaves the default preserved traversal, lock and writer intact
  and removes that environment-variable policy and timing from the app.
  For future comparisons use the existing sealed artifact or build
  `038b0421b` in a detached worktree with the same toolchain and flags.
- **SDK and tooling.** The Rust checker owns its terminal and format
  handles and confines formatter borrows to a synchronous call. The
  callback bounds its output, contains panics and keeps context alive
  through return. The allocated SDK baseline remains an offline fixture.
  Its physical-page experiment showed the fidelity issue with separately
  formatted windows. The native traversal uses one continuous formatter.

## Review criteria

| Criterion | Status | Evidence |
|---|---|---|
| Output and capture parity | Pass for tested fixtures | Native byte parity across wraps, styles, wide glyphs, scope, resize, pruning and concurrent overwrite. The interleaved append capture can vary with the point at which the mutex was acquired. |
| Bounded ownership and failure cleanup | Pass for tested paths | Focused Zig tests, archive-level OOM and file-limit injection, private file permissions, and no partial publication. |
| Native rendering and PTY workflow | Pass for tested workflows | The clean build passed Xvfb smoke, identity and input, plus private Wayland export parity. The instrumented build also passed native Kitty and teardown on both backends. |
| Resident input tail | Blocks integration | The clean build repeated a p95 increase during export. The earlier instrumented study remains inconclusive. See the exact-source follow-up. |
| Slow-sink parity and cleanup | Pass for tested paths | Direct-I/O FUSE delay held the mutex for about 2.8 s on both formatter paths. The exact snapshot matched and both error types cleaned up after a partial write. |
| Responsive quit during a stalled export | Fail, inherited | The queued quit waited about 3 s on both archives. User-triggered interruption would require a cancellable capture or delivery phase. |
| Exact cleaned-source artifact | Pass | Guarded build and sealed app at `7d91a961c`, with 40 focused engine tests and 12 matching SDK tests. |
| Promotion approval | Pending | Evidence and source remain on the feature branch for owner review. |

## Day 3 exact-source follow-up

The verified app at `7d91a961c37f16abbcf3442468cdfa85d80ff62b` has
SHA-256 `70b53e1420bd3e1ebf783cfe42e8fb8fb3041e7c023fee45971d9f05e25d4fe5`.
The paired develop app at `1c5641488` has SHA-256
`8979e6ba4fe3fc08be5641eed01610f74480a895fb1b629a3782bf9192e90ee5`.
Source, upstream, manifest and archive digests matched. The
[provenance and samples](../benchmarks/n100-20261223/m2-promotion)
cover the guarded build and both runtime sessions.

- Selection, screen and history export passed byte parity across
  HTML, plain text and VT, including resize, pruning, reflow,
  alternate-screen handling and concurrent PTY overwrite.
  Wayland peak incremental PSS for compressed history was
  47.09 → 0.37 MiB over two pairs.
- The clean app handled the 4 KiB file limit and direct-I/O FUSE
  `EIO` and `ECANCELED` faults, removed incomplete exports and
  accepted the next key. The aligned decode allocation-refusal
  coverage comes from the focused engine fixture and earlier
  instrumented native app. The clean binary has no refusal hook.
- Slow-sink queued quit took 2,985.05 ms on develop and 2,985.23 ms
  on the clean app. Both produced the same 5,055,630-byte snapshot.
  This preserves the inherited synchronous writer limitation.
- In 16 alternating resident-history pairs, median export time was
  78.88 → 82.33 ms. Key delivery p95 was 95.41 → 114.10 ms.
  The paired bootstrap interval for the p95 difference was
  [+1.69, +24.86] ms. At this sample size the empirical p95 is the
  maximum, and the shared N100 had high I/O pressure. The earlier
  instrumentation-based interval crossed zero. Together the trials
  leave resident-tail non-regression unestablished. Keep the source
  on the feature branch while that gate is open.

Use the existing export fixture with the probe arguments omitted for the
clean build. The longer resident series used this command.

```sh
taskset -c 0,1 scripts/alpaca/x11.sh python3 -B benchmarks/export-action.py \
  "$REFERENCE" "$OUT/resident.jsonl" --candidate "$CLEAN_M2" \
  --host-samples --app-cpus 2,3 --pairs 16 --recovery 0
python3 -B benchmarks/summarize-native-export.py "$OUT" --input-uncertainty
```

## VT batching review

`perf/m2-vt-runs` branches from the M2 evidence tip `1127515da`.
The application at `c0f15be0f` changes the shared VT formatter. The
[paired follow-up](../BENCHMARK.md#m2-resident-vt-export-follow-up)
compares the new build against both the prior M2 binary and the original
develop control. The historical maximum occurred mostly before path
receipt. The trial did not isolate a root cause in the preserved reader.
Resident-only captures already avoid decode allocation.

The new implementation reduces the number of per-cell checks for long
ASCII runs. Mixed text and frequent style changes can still require
per-cell work. The original 4 KiB writer, lock scope and cancellation
behavior are unchanged. The [compatibility record](../COMPATIBILITY.md#m2-vt-batching-candidate)
covers the new fixture, input and file failure checks.

**Keep integration blocked.** The direct EPYC comparison has a lower
median CPU cost but a higher observed input p95 with a wide interval.
The original develop control on the shared N100 also leaves a possible
tail regression. Do not pool hosts or use the older control as a proxy
for the current cursor-enabled build. Repeat the direct comparison on
a quiet N100 with a larger prespecified sample, including mixed text,
before validating the combined source against current develop.
Revert `c0f15be0f` to restore the prior M2 formatter.

## Bounded alternatives

A writer thread with a fixed queue drains output concurrently until the
queue fills. The producer would then wait while it still borrows pages
and holds the renderer lock. A queue alone leaves the measured
backpressure problem. Dropping or skipping queued bytes would violate
snapshot fidelity.

A private local spool could preserve a single capture with the existing
bounded writer. A worker could then copy from that completed file to
the slow destination, honor cancellation during delivery, and publish
only after success. That moves destination backpressure away from the
renderer mutex. It needs an explicit trusted spool location, bounded
disk budget, two-stage cleanup and a GTK completion/lifetime contract.
The initial capture still holds the lock while formatting and writing
the spool. Ownership and path-delivery semantics need their own gate.

The measured slowdown belongs to both current paths on the artificial
mount. Keep the bounded preserved exporter and prioritize a spool
experiment only if matched real-filesystem measurements demonstrate a
user-impacting stall. [Slow sink evidence](../BENCHMARK.md#slow-and-backpressured-export-writes)

The project keeps the existing validated application as rollback. To
roll back the source, revert `485be5306`, `038b0421b` and `a1cbbd824`
in that order. Archived test artifacts remain in private prefixes.
