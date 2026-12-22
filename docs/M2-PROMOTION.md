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
| Native rendering and PTY workflow | Pass for retained instrumented build | Xvfb smoke/identity/input and private Intel Wayland/XWayland Kitty and child teardown. |
| Resident input tail | Unresolved for broader promotion | Fixed-size affinity-controlled follow-up narrows the earlier archive gap. Intervals include zero, and the host is a shared desktop with high I/O PSI. |
| Slow-sink parity and cleanup | Pass for tested paths | Direct-I/O FUSE delay held the mutex for about 2.8 s on both formatter paths. The exact snapshot matched and both error types cleaned up after a partial write. |
| Responsive quit during a stalled export | Fail, inherited | The queued quit waited about 3 s on both archives. User-triggered interruption would require a cancellable capture or delivery phase. |
| Exact cleaned-source artifact | Pending | Format, syntax and diff checks cover the hook removal. A guarded native build and smoke of the exact proposed source are still needed for promotion. |
| Promotion approval | Pending | Evidence and source remain on the feature branch for owner review. |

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
