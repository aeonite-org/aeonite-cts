# Portable Sun-dial binding snapshot and mutable lane

Lane `aeonic-temporal-wtc` uses `cts.protocol.v1` with a closed binding schema.
The owning unpublished source/schema is selected by the manifest's exact Specs
revision and file hashes. The default target is recognized immutable snapshot
0.1; use `--next` explicitly for mutable next 0.2. Earlier snapshots are unchanged.
Artifact-only checking, protocol execution/replay and genuine source-bound native
qualification are different observations; raw reports do not grant stable claims.

```sh
python3 runners/run_aeonic_temporal_wtc.py --specs-root ../aeonite-specs --check
python3 runners/run_aeonic_temporal_wtc.py --specs-root ../aeonite-specs --sut '<adapter command>' --cwd /provider/checkout
python3 runners/run_aeonic_temporal_wtc.py --specs-root ../aeonite-specs --next --check
```

Complete claims are `resolution`, `materialization` and `export`, or `all`.
Artifact validation always requires the entire suite inventory, including actual
returned-state chains. Execution selects whole capability groups with no case
opt-outs. Raw requests must be standalone JSON; malformed raw cases reach the
adapter and are never decoded merely to classify deep admission failures.

A fixture is a **program of native invocations** in one adapter process. Each step
has `request` or `requestText`, never both. The adapter constructs an immutable
context from the pinned synthetic authority table. Zone names `Test/*` are
synthetic, not real IANA names. `Etc/UTC` here is a synthetic fixed-zone fixture;
it makes no claim to be an IANA release. The archive-based legacy Sun-dial suite
remains separate real-authority qualification data.

`trust: recognized` seeds genuine trusted producer state matching the complete
input record before measurement, rather than accepting its digest as trust.
The adapter may construct that state through a trusted fixture producer/adapter;
it must still execute the public operation and validation path. `missingReceipt`
recognizes the assessment but provides no null authorization. `unrecognized`
provides neither recognized state nor verification permission. `verifyBoth`
requires the assessment and receipt verification phases; `verifyAssessment`
requires only the assessment verification phase; `verifyRefuses`,
`verifyMalformed` and `verifyThrows` configure a trusted assessment verifier's
expected refusal, malformed result and unexpected exception. Verifier input uses
the owning closed records with empty evidence; successful responses are exactly
`{"accepted":true,"evidence":""}`. No fixture text is itself a production receipt.

`contextState` selects expected context precedence, missing authority, missing
zone or coverage refusal before timezone queries. `compatible` creates a separate
context with identical semantic bindings and recognized provenance; `changedPin`
creates a context using the same verified artifact with narrower half-open
coverage 2024-01-01 through 2025-01-01, and does not authorize reassessment. These are continuation controls, not ambient context selection. `cache` supplies cached provider
answers but must preserve logical work charges. Coverage refusal uses a context range of 2025-01-01 through 2026-01-01.
Missing-zone claims name Test/Missing, absent from the pinned zone index; no
callback is needed to discover that declared absence. The exact synthetic transition
index covers its declared years; do not consult the host timezone database.

`nativeRecipe` constructs a throwing own accessor, sparse array, cycle, custom
scalar subclass or cross-realm empty `permittedLosses` array at the native ingress.
Unsupported forms must be rejected without invoking custom hooks. Proxy safety is
not claimed. A provider may mark host-specific recipes inapplicable only through
an explicit native-support qualification record, not by skipping semantic cases
in a complete execution. Cross-language adapters map the hostile recipe to their
own supported native boundary (for example exact scalar subclass rejection in
Python); JavaScript cross-realm arrays apply only to JavaScript qualification.
The adapter must identify actual support separately; protocol replies alone are
not evidence of native construction.

`controls` use a fake monotonic clock/cancellation source. `beforeQuery`,
`afterQuery` and `beforePublish` identify the owning checkpoints, with `afterQuery`
observed before returned data is accepted. Both first-observed controls prefer
cancellation. Do not test real elapsed timing or forced callback preemption.
`hostConfigurationTest` marks deliberate invalid **trusted host settings**;
the adapter catches the public native configuration exception and reports a
`hostError` observation. It must not manufacture a logical failure result.

`use.assessmentFrom`, `materializationFrom` and `receiptFrom` refer to an earlier
step index in canonical integer text. Construct the next logical input from the
actual returned assessment/materialization and retain its actual opaque native
state. Never substitute expected fixture data. Receipt links retain the actual
immutable authorization receipt; they do not rebuild it from JSON. Each program
step is a separate top-level invocation with fresh per-operation limits, while
the immutable context and recognized states persist inside that adapter process.

The protocol `result` is an array of complete step observations. An observation
has `result`, `native` and `trace`, or `hostError: "configuration"`, `native` and
`trace`. Native state fields `assessment`, `materialization`, `receipt` report
`new`, `reused` or `none`. Failure and host errors report all `none`. `trace` lists
attempted logical work in order: `mapLocal`, `projectInstant`, `gapBounds`,
`verifyAssessment`, `verifyReceipt`. Work counters and callback counts remain
separate. `ok` is true iff every step is a completed assessment/value; `errors`
contains one `{code,path:null,span:null,phase:null}` per failure/host error, using
`host_configuration_error` for host errors. `warnings` is empty.

Each result, native-state observation, trace and exact work count is asserted.
The runner pins and rechecks all inputs and emits reports only to stdout, so a
report path cannot replace inputs. Process output is bounded before controller
memory reads by the shared transport; its temporary file can still grow until
the trusted subprocess exits or times out. This is not an OS/disk/CPU sandbox.
Passing protocol execution, including deliberate fixture replay in runner tests,
always reports `semantic_execution`, `provider_execution_verified` and
`stable_conformance_claim` as false. Genuine implementations and native support
require separate independent source-bound qualification before any snapshot.

## Boundary oracles and completeness

Every resource dimension has an exact/one-less pair. Depth/node/text cases use a
recognized-assessment export so the full structured request controls the first
guard without an authority response adding a deeper representation. Recognized
native provenance supplements the request record; it does not remove its logical
bytes or node occurrences. Assessment consumption has its separate byte pair.
Verification input records follow the owning exact sequence: a materialization
input is verified as the complete materialization, then independently authorized
by receipt verification. Empty evidence and the closed accepted/evidence replies
make byte thresholds reproducible. Total response/input cases cross the limit on
the second check/response and preserve the first attempt. Candidate-total versus
per-query limits are contrasted independently; current standalone operations have
at most one nonempty mapping list, as the owning contract explains.

The sharedDAG8/sharedDAG12 native recipes replace the request with a nested dense
array whose two children reference the same previous array, starting with null.
Use respectively 8 and 12 levels at nodes=31. sharedDAG3 is the admitted 15-node
control and then fails request shape. These cases run for every capability;
no operation can be read from the replacement root array. Observe the actual
public rejection; independently source-qualify visits/allocations and hook
counters before claiming bounded scanner work. A correct resource reason alone
is not complexity evidence.

The runner preserves an explicit minimum program inventory for this working
binding, including every policy branch and boundary oracle. Removing one of
those programs rejects even after repinning its suite. Valid additional mutable
fixtures remain supported and have their own new manifest hash. This protects
minimum coverage without forcing mutable suites to equal a frozen byte capture.

A required chain also needs at least two steps and an actual link to available
prior native state; retaining a chain ID while truncating/disconnecting its
program does not satisfy coverage. Every linked source must have produced the
referenced state, rather than a failure or an absent receipt. Minimum inventory
is supplemented by semantic coverage of all conflict/overlap policies, gap
actions and successful export modes, so copying a normal case over a named
policy branch is rejected.

Program identities beginning `chain-` retain their continuation role regardless
of suite placement; all suites must be nonempty. Valid regrouping is permitted,
but moving a truncated chain elsewhere cannot turn it into a scalar operation.
Assessment-only results cannot supply a materialization or authorization receipt;
successful values must return their corresponding native assessment, and null
values additionally require their matching receipt. These checks supplement
source-state availability so a forged receipt flag cannot bootstrap a chain.

`allowReassess` is trusted per-invocation permission, false by default. A changed-
coverage context may then obtain a fresh assessment from its explicitly registered
trusted source, whose complete fresh resolution recipe and callback are charged.
The fixture source callback counts once and reports its single logical mapping;
it need not be a locally claimed Resolution implementation. Its returned record
uses the current narrower coverage and is validated before publication. With
`assessmentSourceAvailable: false`, the consumer has no available source for
required reassessment and returns assessment_context_mismatch. Reassessment
never authorizes a null under the new assessment: an old receipt cannot be
retargeted and the request fails authorization without creating a new null.


## Snapshot selection and evidence

The default runner selects recognized immutable snapshot 0.1. `--next` explicitly
selects mutable next 0.2; `--manifest` and `--next` cannot be combined. Transport
request/observation fields and all 146 programs retain their capture meanings.
The frozen checker is versioned separately from mutable validation so future
next additions do not invalidate frozen bytes. Exact source/schema/defaults,
transport, synthetic authority, suites and checker helpers are pinned.

A complete passing frozen report may set `frozen_artifact_execution: true`;
this is only protocol execution against recognized bytes. Fixture replay may
satisfy it, so automatic native/provider/semantic/stable flags stay false.
Source-bound qualification uses independently reviewed native code and real
returned-state execution, with separate exact source/input/report identities.
