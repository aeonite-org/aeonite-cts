# Known-offset coordinate arithmetic snapshots and next

Profile: `aeonic.operations.temporal.known-offset-arithmetic.v1`.
One complete capability, `Aeonic.Operations.Temporal.KnownOffset.Arithmetic`,
requires both `shiftClock` and `difference`. Shifts preserve the complete set and
its current frame; differences require singleton operands and return the existing
exact-number/history value bundle in coordinate seconds. This is the ordinary
86,400-second coordinate model, with no physical elapsed-time or UTC-authority claim.
Conversion/Relations and all existing frozen targets/defaults remain unchanged.

The default target is immutable snapshot 0.1:
`cts/aeonic-temporal-known-offset-arithmetic/v1/aeonic-temporal-known-offset-arithmetic-cts.v1.snapshot-0.1.json`.
The explicitly selected `.next.json` target advances to mutable 0.2 and keeps
`conformance.stable: false`. Each manifest pins an exact owning revision,
source/schema hashes, binding, fixture suites and checker/report dependencies.
The source/schema
are owned by `aeonite-specs`; regenerate with the pinned source checkout, not an
implementation's captured answers. Never edit an existing immutable target.

Use Python 3.9+ and `runners/requirements-aeonic-operations.txt`:

```sh
python3 runners/run_aeonic_temporal_known_offset_arithmetic.py --specs-root ../aeonite-specs --check
python3 runners/run_aeonic_temporal_known_offset_arithmetic.py --specs-root ../aeonite-specs --capability-set arithmetic --check
python3 -m unittest discover -s runners -p test_aeonic_temporal_known_offset_arithmetic_runner.py
```

The tests default to the sibling specs checkout; a different location uses
`AEONIC_KNOWN_OFFSET_ARITHMETIC_SPECS_ROOT`. For protocol execution, replace `--check`
with `--sut '<adapter command>'`; `--cwd` selects its working directory, `--timeout`
is a positive finite process timeout, and `--report` writes a protected atomic
report. Adapter launch failures have zero successful protocol executions. Reports
cannot overwrite CTS, runners, specs, pinned inputs or links inside protected trees.
Existing report owner/group/mode and supported ACL handling reuse the hardened
known-offset writer; these filesystem details do not affect numerical semantics.

## Binding

Use `cts.protocol.v1`: input has `lane`, `case_id`, `fixture` and `policy`.
Transport extensions are allowed. Fixture contains exactly one of `request` or
`requestText`; logical operation shapes/results are closed by the owning schema.
Trusted policy contains only `resourceLimits`, a closed object of known
nonnegative safe integers. Null, arrays, booleans, unsafe/fractional values and
unknown keys are harness errors. Overrides merge with the complete 13-field test
map and are sent explicitly on every call; logical policy cannot raise limits.

Operation output lives in protocol `result`; `ok` matches its outcome. Warnings
are empty. Success has no protocol errors; a diagnostic has one error with matching
`code` and null `path`, `span`, `phase`. Semantic stage/path live inside result
context. Diagnostic messages are optional/non-normative; all other fields,
metadata, signs, frames, endpoints and history markers are asserted completely.

The shared coefficient/exponent limits apply to amount admission and normalized
scalar results; numeric text size is amount-input-only. Shifts pay P work/candidates
and preserve P pieces; differences pay L+R work then require singleton coverage,
with no temporal candidate/output charge. Input-piece capacity totals the request.
Numerical workspace and generated precision use the owning formulas before
expansion; zero shifts retain all other checks. Successful-envelope bytes include
all metadata. Smaller-limit/competing-failure cases assert exact stage/path.

Structured requests use the owning minimal-JSON byte recipe and root depth one;
raw requests pay their original text bytes before decoding. Raw positives are
strict standalone JSON and count toward operation coverage. Deep stage-1 negatives
reach the adapter without recursive capability classification, including on Python
3.9. Original raw numeric spellings and duplicate keys are not repaired.

## Assertions and limits of evidence

The six suites cover shifts, scalar differences, invalid/deferred operands,
configuration/precedence, resources/transport, four actual-result chains and one
non-vacuous difference-law group. Chains include returned temporal values and
returned exact numerical amounts. Execution injects the SUT's earlier `result.value`,
never fixture expectations. Removing shift-to-shift, difference-to-shift or laws
prevents artifact validity and a complete run. Law values contain at least three
distinct common positions; actual results must obey reflexive zero, antisymmetry
and additive composition with nonzero witnesses.

`--check` independently constructs exact positive images under bounded Fraction
arithmetic and checks closed diagnostic shapes. It does not execute a provider
or prove diagnostic precedence independently. Negative expectations follow the
owning validation contract and are exercised against implementations later.
Unit controls deliberately mutate outputs and remove coverage; response doubles
exercise the runner, not implementation conformance. Reports always set
`stable_conformance_claim`, `semantic_execution` and `provider_execution_verified`
to false. A full protocol pass is not evidence that a provider genuinely computed
answers. Genuine implementation qualification, native capacity, consumer adoption
and SANSA adoption remain separate work.

## Immutable 0.1 and mutable next 0.2

The default manifest is
`cts/aeonic-temporal-known-offset-arithmetic/v1/aeonic-temporal-known-offset-arithmetic-cts.v1.snapshot-0.1.json`.
Its exact bytes are recognized in the runner. It pins a separate frozen owning
source/schema, binding, six suites and seven unchanged checker helpers. Mutating
or merely re-encoding a recognized manifest rejects, as does relabeling next as
frozen. Every pinned input is checked again after execution. Checkout attributes
preserve these bytes on CRLF-configured clients.

To validate mutable next instead, pass it explicitly:

```sh
python3 runners/run_aeonic_temporal_known_offset_arithmetic.py --specs-root ../aeonite-specs --manifest cts/aeonic-temporal-known-offset-arithmetic/v1/aeonic-temporal-known-offset-arithmetic-cts.v1.next.json --check
```

The mutable generator writes only live suites/binding/manifest. Next may evolve
independently; capture-time semantic projections and fixed suite hashes test the
frozen target without requiring equality with future next fixtures.

A stable implementation claim needs separately established genuine computation
at the source-bound provider revision and complete successful frozen execution:
all 303 operation vectors,4 returned-value chains and 1 non-vacuous difference-law
group (328 provider calls and412 assertions). `all` and `arithmetic` select the
same complete singleton capability; neither is a semantic subset or case opt-out.
Artifact-only, failed, incomplete, filtered, replay and mutable executions cannot
establish that claim. In particular, even a stored-answer subprocess can pass
protocol checks; raw `stable_conformance_claim`, `semantic_execution` and
`provider_execution_verified` therefore remain false.

The [capture record](../../conformance/known-offset-arithmetic-snapshot-0.1.md)
retains actual provider reports, source fingerprints and the separate author
qualification. It also retains native-capacity evidence as a distinct fact.
Consumer command/claim adoption follows owning snapshot merge; this capture does
not release a package or change existing profile defaults.
