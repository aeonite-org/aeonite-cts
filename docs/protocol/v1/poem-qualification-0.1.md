# Public POEM CTS qualification for snapshot 0.1

The public gate runs an implementation through the public adapter cases.
Use the reviewed CTS runner, Python 3.12 or later on POSIX, a local
`aeonite-specs` Git checkout containing the pinned specification, and
trusted IPv4 loopback. Install
[`requirements-poem-websocket.txt`](../../../runners/requirements-poem-websocket.txt)
for the full scope. The runner verifies the [stable snapshot manifest](../../../cts/poem/v1/poem-cts.v1.snapshot-0.1.json),
all frozen assets, and the specification before starting the adapter.

```sh
python3 runners/run_poem.py --specs-root ../aeonite-specs \
  --snapshot poem-cts-v1-snapshot-0.1 --qualify full \
  --sut 'python3 qualification_adapter.py' --cwd /path/to/implementation \
  --implementation-revision "$IMPLEMENTATION_REVISION" \
  --adapter-revision "$ADAPTER_REVISION" > poem-qualification.json
```

Set each revision to the full lowercase 40-hex Git commit ID or 64-hex
SHA-256 of the tested source or artifact. These are invoker-supplied
identifiers. Keep the exact adapter and implementation inputs, the
command, and the receipt together so the run can be reproduced. The
runner records the declared revisions without including the adapter
command or environment overrides in the receipt.

The same adapter command handles every selected profile. Each case gets
a fresh process and uses the existing adapter protocol for its profile.
An adapter can dispatch on the input command and `case_id`. Use actual
native operations for wire I/O, clock and expiry controls, store reads,
worker observations, and client outcomes. Staged cases depend on those
observations as defined in their adapter contracts. The runner enforces
its own deadline per case, 10 seconds by default and configurable up to
60 seconds with `--timeout`.

[Reference receipts and runnable read example](poem-qualification-results-0.1.md)

## Required cases and allowed skips

The [qualification plan](../../../cts/poem/v1/qualification/0.1.json)
lists all 59 exact case IDs in five profiles. Those IDs and selections
are pinned independently of the frozen snapshot assets.

| Profile | Cases | Required behavior |
| --- | ---: | --- |
| [HTTP vectors](poem-http-adapter.md) | 22 | Frozen decoder cases, HTTP listener responses, protected effects, mutation, and one-way admission. |
| [HTTP staged](poem-http-staged-adapter.md) | 13 | Both policies at the client deadline, timer-first handling, invalid completion, and loss after real commitment or admission. |
| [WebSocket vectors](poem-websocket-adapter.md) | 8 | Listener and initiator exchanges, exact wire kinds and bytes, reciprocal read, and handoff replies. |
| [WebSocket staged](poem-websocket-staged-adapter.md) | 11 | Both policies at the client deadline, timer-first handling, reconnect, and loss after real commitment or admission. |
| [WebSocket session](poem-websocket-session-adapter.md) | 5 | Out-of-order replies, correlation across sockets, replay, and listener-wide FIFO saturation with active work. |

- **`full`** requires all 59 cases and allows zero skips.
- **`http-only`** requires all 35 HTTP cases. Its only allowed skips
  are the 24 WebSocket cases, recorded individually as `skipped` with
  reason `outside-scope`. This scope can run without the WebSocket
  dependency. Use `--qualify http-only` to select it explicitly.

A missing dependency or adapter capability, timeout, or failed case
blocks any scope that requires the affected case. A required profile
must return one result for each listed case ID. Missing, duplicate,
unexpected, and invalid results prevent qualification even if every
reported case passes. The runner neither downgrades the scope on failure
nor accepts per-case waivers.

## Qualification receipt

A completed gate prints one JSON receipt and returns exit zero only when
every required case passes and the profile inventories match.
`status` is `qualification-passed` or `qualification-failed`. A scoped
HTTP-only pass keeps `acceptanceQualification: false`. A full pass sets
`acceptanceQualification: true` for this public gate and snapshot.
Individual profile invocations and the separate reference replay keep
their existing receipt status and interpretation.

`qualificationScope`, `coverage`, and the manifest and plan SHA-256
fields identify the selection. `runnerSourcesSha256` fingerprints the
launcher, qualification code, all five profile runners, shared adapter
code, and WebSocket requirements file. Its input is the ordered list of
runner filenames in the qualification module, each followed by a NUL
and its 32-byte SHA-256 digest. The receipt also records the specification
revision and the original `referenceRevision` from the frozen snapshot.
The declared `implementationRevision` and `adapterRevision` identify
the inputs to the qualification run.

The `summary` counts required, passed, failed, not-run, and skipped
cases. Each case has its coverage profile, case ID, required flag and
status. `mismatch` and `adapter-error` count as failed. `not-run` lists
required cases without usable observations. `profileErrors` gives the
reasons for missing dependencies or invalid inventories, including
unexpected results that do not correspond to any planned case. A failed
gate exits one. Invalid CLI options exit two. Pin or setup errors before
execution also exit one and report a diagnostic on stderr.

A qualification result applies to the declared scope and these
specific snapshot 0.1 cases on trusted loopback. It supplies portable
evidence for the declared implementation and adapter, while the separate
reference replay exercises its own additional interop matrix.
