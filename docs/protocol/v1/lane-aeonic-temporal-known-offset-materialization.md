# Exact known-offset materialization snapshots and next

Lane `aeonic-temporal-known-offset-materialization` uses `cts.protocol.v1`.
The default target is recognized immutable snapshot 0.1:
`cts/aeonic-temporal-known-offset-materialization/v1/aeonic-temporal-known-offset-materialization-cts.v1.snapshot-0.1.json`.
Mutable next 0.2 requires explicit selection of the sibling `.next.json` file.
Each manifest pins the owning source/schema, binding, six suites and seven
checker helpers. Frozen assets live at isolated snapshot paths. Modified or
re-encoded immutable manifests reject, including next relabeled as frozen.
All pinned input bytes are rechecked after execution and preserved on CRLF clients.

The complete `Aeonic.Operations.Temporal.KnownOffset.Materialization` capability
requires `materialize` with explicit profile
`aeonic.operations.temporal.known-offset-materialization.v1`, date granularity
and clock form. Both `all` and `materialization` select the same complete
capability; no case opt-outs or producer capabilities are required.

The logical request, seven-stage diagnostic ordering, exact matching recipe,
closed results and portable resource counts are owned by `aeonite-specs`.
A success contains the exact canonical `literal` alongside the complete framed
bundle in `value`, preserving frame spelling, original offset, origins and sticky
histories. Diagnostics contain no value; optional scalar message wording is not
an assertion. Offset conversion remains separate. The ordinary coordinate model
makes no physical UTC, timescale or elapsed-time claim.

The binding supplies `fixture.request` or `fixture.requestText`, never both.
Trusted `policy.resourceLimits` is a closed object with the ten explicitly
selected allowances. Request profiles do not grant trusted capabilities. Raw
JSON preserves numeric token spelling and duplicate-key checks. The scalar JSON
request domain and native host mapping remain separate contracts.

```sh
python3 runners/run_aeonic_temporal_known_offset_materialization.py --specs-root ../aeonite-specs --check
python3 runners/run_aeonic_temporal_known_offset_materialization.py --specs-root ../aeonite-specs --manifest cts/aeonic-temporal-known-offset-materialization/v1/aeonic-temporal-known-offset-materialization-cts.v1.next.json --check
```

For execution replace `--check` with `--sut '<adapter command>'` and choose the
provider working directory with `--cwd`. Every operation and actual-returned-value
chain must execute. Frozen 0.1 has 248 operation vectors and ten chains, producing
268 calls and 268 assertions. Nine chains assert full-result idempotence across
all selectors; one asserts an incompatible selector with no result. Artifact-only,
failed, missing/filtered execution, mutable runs and replay cannot establish a
stable implementation claim. Even real replay subprocesses can pass protocol
checks; raw `stable_conformance_claim`, `semantic_execution` and
`provider_execution_verified` always remain false.

The [capture record](../../conformance/known-offset-materialization-snapshot-0.1.md)
retains separate source-bound author qualification of genuine merged providers,
actual reports, runtime identity and native capacity controls. It is distinct
from independent review of these new snapshot/runner changes. Native guard
controls are per operation/dimension and do not establish whole-chain, framing,
OS/process/heap/browser or combined capacity. The existing protected report
writer is reused unchanged.

The generator writes mutable suites/binding/manifest only. Snapshot projection
and suite hashes are fixed at capture, so next may add valid fixtures without
rewriting frozen files or forcing equality. Consumer command/claim adoption
follows owning snapshot merge. Specification publication stays disabled.

Historical next reports bind to the archived `mutable-manifest-at-capture.json`
inside the capture record, not the current live next manifest/source/schema.
That manifest is retained for exact-byte audit only, not as an executable lane.
Fresh next validation and immutable capture checks remain independent when valid
next-only fixtures are added.
