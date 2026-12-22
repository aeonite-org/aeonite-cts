# POEM v1 CTS snapshot 0.1

The default POEM CTS target is `poem-cts-v1-snapshot-0.1`. It freezes
the approved intake at `fe178b15ca6a6a495c192ef74e0740f892e2b656`
and aligns with the wire specification at
`7949e346e83a3ba7d378664ef2444c69ef12b3ae`. That specification source retains
`lifecycle=draft` and `publish=false`.
[Approved intake](https://github.com/aeonite-org/aeonite-cts/pull/108) · [POEM v1 wire source](https://github.com/aeonite-org/aeonite-specs/blob/7949e346e83a3ba7d378664ef2444c69ef12b3ae/sources/poem/v1/poem-wire-v1.aeon)

The stable manifest pins two original fixture manifests, 16 distinct files,
and the original MIT license. The 22 fixture entries include six shared
files. The frozen corpus lives under `cts/poem/v1/snapshots/0.1/corpus/`.
Paths in its HTTP manifest are relative to `vectors/http/` in that corpus.
Paths in its WebSocket manifest are relative to `vectors/`.
[Stable manifest](../../../cts/poem/v1/poem-cts.v1.snapshot-0.1.json) · [MIT notice](../../../cts/poem/v1/snapshots/0.1/corpus/LICENSE)

## Verify the portable corpus

Use Python 3.12 or later and Git. Point `--specs-root` at a local
`aeonite-specs` Git checkout with the pinned commit and source blob already
available. The verifier reads the specification from the pinned Git object,
so the current branch and working copy can differ.

```sh
python3.14 runners/run_poem.py --check --specs-root ../aeonite-specs
```

Pass `--snapshot poem-cts-v1-snapshot-0.1` to pin the selection explicitly.
The runner requires the exact stable manifest SHA-256
`faf696d04e9f8c881b1a0a70e688cd36b2cbe491f5a65469de2e16076b15a2f2`.
It verifies the exact specification bytes and every corpus length and
digest, including the entries selected by both fixture manifests.
The command reports a JSON receipt with
`status=assets-verified`, `referenceExecuted=false`, and
`acceptanceQualification=false`. No implementation or network is required.

## Experimental canonical headers

Use `--snapshot poem-next-cts-v1-snapshot-0.2` with `--check` or
`--reference-root` for the active HTTP and WebSocket binding. Both require
`header=$.poem`. The old root names a different literal member and fails
POEM admission. The experimental manifest pins the updated specification,
reference and corpus. Next results carry `defaultSelection=exclude`.
Public adapter qualification still targets the immutable 0.1 snapshot.
[Experimental intake manifest](../../../cts/poem/v1/poem-cts.v1.next.json)

## Public HTTP adapter

Use `--sut` to exercise an independent implementation against all 12 frozen
HTTP decoder fixtures and 10 live HTTP listener cases. The runner drives the
wire exchange and checks the service effects reported by the adapter.
[Adapter invocation, contract and coverage](poem-http-adapter.md)

## Public staged HTTP client adapter

Add `--staged` with `--transport http` for 13 initiator lifecycle cases.
They cover matching-response and timer-first deadlines in both policies,
duplicate or conflicting terminals, a malformed handoff acknowledgement,
and a lost reply after a real commit or queue admission.
[Staged HTTP client adapter contract](poem-http-staged-adapter.md)

## Public WebSocket adapter

Use `--sut` with `--transport websocket` for eight live listener and initiator
scenarios using all ten frozen WebSocket payloads. The runner checks message
type and bytes, including a reciprocal read on the same socket and exact
one-way acknowledgement handling.
[Adapter invocation, contract and coverage](poem-websocket-adapter.md)

## Public staged WebSocket adapter

Add `--staged` with `--transport websocket` to exercise eleven lifecycle
cases. The adapter controls the initiator clock and expiry scheduling
for matching-message and timer-first deadline boundaries. The runner drives explicit reconnect and deliberately
withholds a commit reply or handoff acknowledgement after service action.
[Staged adapter contract](poem-websocket-staged-adapter.md)

## Public WebSocket session adapter

Add `--session` with `--transport websocket` for five cases covering
out-of-order replies, results on the wrong socket, inbound and outbound
identifier replay, and shared FIFO saturation with an active job.
[Session adapter contract](poem-websocket-session-adapter.md)

## Public qualification gate

Run `--qualify full` with one adapter command to require all 59 public
cases. The explicit `http-only` scope requires all 35 HTTP cases and
records 24 WebSocket skips. The public gate checks the exact case
inventory and records the selected scope and revisions.
[Qualification commands, required cases and skip policy](poem-qualification-0.1.md)

## Reference replay

Use a local clone of the public POEM repository containing commit
`a8077c3487584eda509e35e635ed8918f9e0c05f` to run the snapshot against both
reference peers. That sanitized commit has the same source tree as the
original commit pinned in the snapshot. Use Node.js 24 or later, npm,
Rust/Cargo 1.93.1 or later, a POSIX shell, a C toolchain for bundled SQLite,
and trusted IPv4 loopback.
[Pinned public reference source](https://github.com/AltoPelago/poem/tree/a8077c3487584eda509e35e635ed8918f9e0c05f)

```sh
python3.14 runners/run_poem.py --specs-root ../aeonite-specs --reference-root "$POEM_REFERENCE_ROOT"
```

Set `POEM_REFERENCE_ROOT` to the local POEM repository path. The runner
stages the pinned Git blobs for the implementation and tests in scratch, installs
the locked TypeScript packages there, stages the exact CTS corpus bytes as
the replay's vectors, and invokes the pinned
`tests/run-conformance-v1.sh`. It leaves both source checkouts untouched.
The replay overrides Node and npm test selection options. It checks the test
totals emitted by both runtimes before issuing a successful receipt.
Use `--offline` with populated npm and Cargo caches. Child output goes to
stderr and the JSON receipt goes to stdout.

The replay runs 120 TypeScript and 42 Rust tests, plus 28 HTTP and 44
WebSocket checks. The WebSocket total includes two harness checks. All
four language pairings are exercised across the live matrices. The
reference mode reports `reference-replay-passed` only after the pinned
runner succeeds, and retains `acceptanceQualification=false`. The receipt
keeps the frozen manifest's `referenceRevision` and records the public
commit it ran in `referenceReplayRevision`. A checkout containing only
the original snapshot commit can still replay that source.

| Surface | Observation |
| --- | --- |
| HTTP fixture decoder and request cases | Compare the decoded message or rejection, then compare available status, media type, exact terminal bytes, lookups, queue effects and reopened counter revision in the ten request cases. |
| WebSocket binary Telex | Correlate overlapping reads and mutations on their original socket and direction. Reconnect, wrong socket, wrong policy and duplicate cases check the scope. An HTTP one-way fixture without a UUID receives zero handoff acknowledgements or admissions. |
| WebSocket text acknowledgements | Compare the exact `accepted` and `full` payloads. A trailing LF or a binary message carrying the acknowledgement text cannot settle the waiter. |
| Loss after admission or commit | Verify admission or an observable committed revision before dropping the reply. The sender reports unknown, with zero automatic retry. |
| Transport and time bounds | Use the pinned framing, upgrade and lifecycle scenarios. Exact before/at/after controlled cutoff cases cover HTTP. The WebSocket cases include timeout, late input, disconnect and reconnect. |

## Coverage and claims

A portable check can run from public repositories. The public adapters
run supplied implementations and record their case results. The pinned
reference replay covers the TypeScript and Rust peers on trusted IPv4 loopback
and requires access to their source. The SQLite cases observe a visible
commit and reopening the database. ADTP stays on hold.
