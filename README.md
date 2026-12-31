# aeonite-cts

`aeonite-cts` is the canonical public repository for AEON-family conformance and verification assets.

It is the source of truth for:

- official CTS definitions
- official CTS runners
- public conformance fixtures
- published lane manifests and compatibility support assets
- conformance-pathway stress assets that are part of the official verification surface

## Conformance Declaration v1

The [experimental exchange suite](docs/conformance/declaration.md) checks
AEON and JSON declarations, subject identity and eligibility against supplied
registry records. Its 162 exchange cases and six optional Package URL cases
run independently of the 23 capability targets.

## Scope-based conformance candidates

The [successor selections](docs/conformance/scopes.md) cover all 23 targets
with explicit specification pairings, direction and dependency checks.
Use the [scope index](cts/header-prose/conformance/1/index.json) for these
candidates. The earlier runs below keep their original IDs and requirements.

## Header and prose snapshot candidates

The [23 opt-in CTS candidates](docs/protocol/v2/snapshots.md) contain 5,771 required
cases and 56 optional checks for AEON 1.0. The [snapshot index](cts/header-prose/snapshots/1/index.json)
pairs each selection with its specification marker and historical crosswalk.
The [local replay](docs/protocol/v2/snapshot-replay.json) matched every selected exchange.
Promotion awaits independent review and release qualification.

## Header and prose development targets

The [protocol v2 runner](docs/protocol/v2/runner-contract.md) checks 1,733
opt-in cases for AEON 1.0, including Core, annotations, AES and canonical
bytes. The [fixture guide](docs/protocol/v2/fixtures.md) explains how to
regenerate the matrix and trace historical cases to their successors.
Targets require explicit selection. Earlier manifests and their comparison
policies remain available under their pins.

The [downstream runner](docs/protocol/v2/downstream.md) adds 748 opt-in
cases in 19 lanes, including Telex 2, Film 2, both Note 2 profiles, GP
and AES integrity, AEOS, Aeonic operations, SANSA and POEM. The guide
lists the checks, historical controls and outstanding implementation work.

## Annotation stream development target

The [annotations lane](docs/protocol/v1/lane-annotations.md) checks all six
direct kinds in line and block form, including unknown payloads. The 16-case
`annotation-stream-cts.v1.next.json` also uses native header paths.
The original 0.1 snapshot remains available for earlier implementations.

## Note 1.0

The [Note CTS](cts/note/v1/README.md) contains the frozen binary and
document cases, deterministic writer checks and optional AEON, Telex and
Film qualification across Rust, Python, Node and Chromium.

## Civil-date temporal snapshot 0.1

The [civil-date lane](docs/protocol/v1/lane-aeonic-temporal-civil-date.md) adds a
frozen local target for independent complete relations/calendar capabilities using
the shared exact date-set format. Its 181 operation cases, two actual-result
chains and relation laws cover explicit profile selection, symbolic outcomes,
clamping history, exact materialization and portable calendar-work limits.
`run_aeonic_temporal_civil_date.py --specs-root ... --capability-set
relations|calendar|all --check` validates artifacts without executing a SUT or
claiming conformance. The default is immutable snapshot 0.1; its byte-recognized
manifest pins frozen source/schema, binding, suites and helpers. Mutable next
advances separately to 0.2 and cannot establish a stable claim. Existing targets
are unchanged. Implementation adoption and native capacity require separate evidence.

## POEM v1 CTS snapshot 0.1

The [POEM v1 CTS snapshot](docs/protocol/v1/lane-poem.md) freezes the approved
HTTP/1.1 and WebSocket fixture bytes and the exact wire specification revision.
The [public qualification gate](docs/protocol/v1/poem-qualification-0.1.md)
runs the 59 required HTTP and WebSocket cases in the full scope.
The [reference receipts and runnable read example](docs/protocol/v1/poem-qualification-results-0.1.md)
record the pinned TypeScript and Rust results and show the adapter process
protocol over a real HTTP exchange.
Artifact verification and opt-in reference replay report separate results.
The experimental intake remains available by explicit snapshot ID.

## AES v1 header cutover reconciliation

The [AES header cutover candidate](docs/conformance/aes-header-cutover-candidate.md)
adds 37 opt-in AES, Telex and Film cases pinned to the original cutover proposal.
Run the [experimental adapter lane](docs/protocol/v1/lane-aes-header-cutover.md)
against an implementation to check the candidate. The [canonical v1 reconciliation](docs/conformance/aes-header-cutover-canonical-reconciliation.md)
pins the merged AES, Telex and Film source revisions and records fresh TypeScript
and Rust runs against the unchanged candidate. [Original TypeScript and Rust results](docs/conformance/aes-header-cutover-implementation-results.md)
record complete candidate and reader-oriented runs without promoting the snapshot.
The [reader-operation gate](docs/conformance/aes-header-cutover-reader-qualification.md)
selects read and validation requests from that candidate.
The [canonical-pinned experimental target](docs/conformance/aes-header-cutover-canonical-target.md)
selects the merged contract revision with the same 37 vectors. TypeScript and
Rust one-shot adapters each pass its full suite; it remains opt-in without a
stable conformance or deployed-reader claim.

## SANSA property selector preparation

The [property-only preparation target](docs/protocol/v1/lane-sansa-properties-preparation.md)
adds 167 experimental expectations for proposed key/tag filtering. It is excluded
by default and unimplemented. Its explicit `--check` command validates artifacts
without executing a SUT or establishing conformance; existing targets and claims
are unchanged.

## Archival releases

See [Archival releases](docs/archival-releases.md) for repository editions and Zenodo citations.

## Authority

This repo is conformance-authoritative.

It is intended to own the verification surface used to determine whether an implementation satisfies published conformance requirements.

It is not intended to own:

- implementation source code
- formal specification text
- implementation-only stress or hardening work

## Boundary rule

Use this repo when the material is part of the official public verification pathway.

If a stress or fuzz asset is implementation hardening work but not part of a published conformance pathway, it should remain implementation-owned unless and until it is promoted into the CTS surface.

## Coverage

The [block-comment newline amendment](docs/conformance/block-comment-newlines.md)
adds 207 vectors to Core next: physical LF/CRLF inside all seven block-comment
channels counts at every permitted newline-separator context. Released targets
and their hash-pinned suites retain their original bytes.


The current anti-drift coverage map is tracked in `CONFORMANCE-COVERAGE.md`.

The [empty-key candidate](docs/conformance/empty-keys-candidate.md) adds ordinary
empty property names to the mutable Core, AES projection/events, canonical,
Telex, Film and SANSA development targets. Superseded rejection cases are excluded
only from the evolving selections; released manifests and their suites retain
their original bytes. The [0.17 preparation](docs/conformance/aeon-0.17-snapshots.md) now freezes the
Core, AES projection and canonical selections in new immutable targets; other
development transport/selector targets remain separate.

The Core, AES projection, SANSA Mutate and SANSA Instruction development
targets cover the reserved base-16 datatype `radix16`. Their next manifests
replace the earlier rejection expectations. The historical targets still
test the original contract.

CTS compatibility snapshots are versioned explicitly. See
`docs/cts-snapshot-versioning.md` for the naming convention, such as
`mutate-cts-v1-snapshot-0.1`, and for the rule that released snapshots are
immutable compatibility targets. Specification snapshots use the parallel
`*-specs-v1-snapshot-*` convention for documentation alignment.

The SANSA Query and experimental Mutate `.next.json` manifests add development
coverage for reduced-date datetime/WTC composition, malformed field/comment
boundaries, exact fractional scale, reserved Base64URL decodability and lossless
prose/trimtick target representability. They do not change released SANSA
snapshots or assert richer chronology for disjoint date/clock completion sets.

The [prepared 0.17 targets](docs/conformance/aeon-0.17-snapshots.md) are
Core 0.6 (657 vectors), AES projection 0.6 (87) and canonical 0.5 (209), with exact
specification/source and content hashes. Implementation adoption requires full
selected-target results; historical targets below remain unchanged.

The prior released Core target is `core-cts-v1-snapshot-0.5`, exposed by
`cts/core/v1/core-cts.v1.snapshot-0.5.json`. Its 299 vectors retain the 0.4
surface and require reserved `base64` values to be decodable Base64URL with
valid padding and zero unused tail bits, while leaving `encoding`, `inline`,
and `embed` opaque. Every referenced suite is content-hash pinned. The
historical 0.4 and 0.3 targets remain unchanged; the `.next` and smaller
`core-limits-cts.v1.next.json` manifests remain available for ongoing and
limit-only development.
Finalization and transport limits use the same pattern through
`finalize-limits-cts.v1.next.json` and `transport-limits-cts.v1.next.json`.
The experimental `finalize-json-cts.v1.next.json` and
`finalize-map-cts.v1.next.json` targets define the strict-versus-transport
compatibility policy for special values without changing released snapshots.
The mutable Core, AES projection, canonical, and finalize next targets remain
available for ongoing development beyond their promoted snapshots.
[Core 0.7](docs/conformance/aeon-core-snapshot-0.7.md) captures the
isolated header address space, tagged nodes and Core descriptor preservation
with profile-owned generic admission. Core next retains those contracts for
development.
The Core 0.5, Core 0.4, and AES 0.4 snapshots cover the single-marker trimtick
grammar and exact space-or-tab gutter normalization. Historical released
snapshots retain their width-bearing trimtick cases unchanged.

The prior released canonical target is
`canonical-cts-v1-snapshot-0.4`, exposed by
`cts/canonical/v1/canonical-cts.v1.snapshot-0.4.json`. Its 197 selected vectors
freeze reference-safe smallest-eligible-key ordering, authored Core reference
validation, exact numeric clarifiers and type-only generic arguments, alongside
literal-family, symbolic, temporal and trimtick preservation. All ten suites
are SHA-256 pinned. The target records normative specification revision
`ae427af77568518a71aaf86ec0dc620e07658944`, not a new named specification
snapshot. Historical canonical 0.3 retains its 62 vectors; 0.2 and 0.1 also
remain unchanged.

The opt-in `cts/canonical/v1/canonical-reference-ordering-cts.v1.next.json`
manifest remains available for development. Its reviewed 197-case selection
is frozen by canonical 0.4 without changing the moving manifest or suite bytes.
The selection includes 105 reference-ordering vectors for
smallest-eligible-key sorting, nested dependencies, fixed indexed positions,
header/body separation, Unicode scalar key order, original-input rejection,
and canonical fixed points. Canonical 0.4 retains exactly the two reviewed
exclusions: the superseded baseline reference output and the existing trimtick
case whose replacement remains selected. Every selected case is required for a
0.4 claim, including reused fixtures retaining experimental provenance tags.
Promotion does not switch implementation defaults or claims, publish packages,
or migrate integrity/hash contracts; those remain separate implementation gates.

Portable AES v1 has authority-separated targets. The prepared immutable
`aes-events-cts-v1-snapshot-0.2` manifest contains 48 transport-neutral record
and profile-validation vectors. The prepared immutable
`telex-cts-v1-snapshot-0.2` manifest contains 61 Telex syntax,
canonicalization, and format-limit vectors. Each manifest pins the SHA-256
digest of every referenced suite. The historical 38-vector AES events 0.1 and
50-vector Telex 0.1 targets remain unchanged.

The development Core and canonical next targets add type-only generic
arguments and exact numeric clarifiers. The new `aes-events-cts.v1.next.json`,
`telex-cts.v1.next.json`, and `film-cts.v1.next.json` targets apply the same
constraint at the logical AES, text, and binary boundaries. Bare numeric or
string generic arguments are invalid; numeric clarifiers on outer and nested
type descriptors remain valid. Film rejects numeric generics at completed AES
validation while retaining historical tag `02` physical framing for provisional
decoding. The binary grammar, numeric-clarifier tag `02`, and kind codes remain
unchanged; provisional decoding is not acceptance of a valid AES record.

The prepared AES events 0.2, Telex 0.2, and Film 0.3 snapshots promote these
transport corrections with hash-pinned suites and explicit exclusions of
superseded numeric-generic expectations. Replacement cases retain round-trip
and resource-boundary coverage. Historical manifests, suites, and hashes are
unchanged. The new snapshots record normative specification revision
`ae427af77568518a71aaf86ec0dc620e07658944`; they do not claim a new named
specification snapshot. Codec adoption and package publication remain separate.

Film next additionally selects 37 logical generic-depth vectors aligned to
specification revision `242daa4214237cdc70d512b593c126615ab0556b`. Leaf arguments
and clarifiers do not add depth; sibling branches take the maximum. The cases
cover inclusive limits, true one-over levels, encode/decode/transcode symmetry,
independent component/argument/clarifier/byte limits, malformed leaves and early
rejection before further descent. Exactly one additional old expectation is
excluded only in next: its original full optional-field bytes are retained in
a new depth-zero acceptance case, while true depth exhaustion has new negative
cases. Film next selects 132 operations; released Film 0.3 stays at 92, with
its manifests, suite bytes and hashes unchanged. These development expectations
expose the pending codec correction, not a claim that existing readers pass.

`runners/test_film_generic_depth.py` independently checks the small fixture
bytes and logical boundaries without importing an implementation checkout.
Implementation harnesses should run the decode vectors through their one-shot
and every-split incremental paths; the CTS does not introduce a new streaming
wire operation or enable durable writers.

The prepared immutable `film-cts-v1-snapshot-0.4`, at
`cts/film/v1/film-cts.v1.snapshot-0.4.json`, freezes those 128 operations and
every referenced suite's SHA-256 digest. It records the same reviewed
specification revision and retains all 37 depth cases, including the exact
optional-field replacement. Its 103 direct decode operations are the reader
surface; encoder and transcode operations remain separately identified.
Film 0.3 and earlier targets retain their original bytes and expectations.
An implementation adopting corrected logical-depth behavior must explicitly
adopt the new target rather than keep claiming the superseded depth boundary.
Implementation claims, dependency publication and durable-writer enablement
are separate steps; creating the snapshot does not perform them.

The prepared `film-cts-v1-snapshot-0.3` contains 92 vectors, retaining the
existing binary framing and kind assignments while rejecting literal generic
arguments at completed AES validation and preserving exact numeric clarifiers.
Film's pre-existing physical generic-depth accounting is not changed by these
targets; harmonization with logical AES depth requires separate review.

The immutable `film-cts-v1-snapshot-0.2` manifest contains 73 Film v1 binary
framing, canonicalization, portable-record, Telex-transcoding, and
resource-limit vectors. It is aligned with `film-specs-v1-snapshot-0.2` and
adds the append-only `SymbolicLiteral` kind mapping while retaining explicit
rejection of the next unassigned code. Every referenced suite is pinned by an
exact-byte SHA-256 digest. The historical 0.1 snapshot remains unchanged.
Durable Film writers remain outside this snapshot's implementation claim.

The experimental `aes-path-translation-cts-v1-snapshot-0.1` target adds three
AEON-specific interoperability vectors without modifying either released AES
v0 snapshot. It covers recursive source-to-event node expansion, reverse
materialization of node-content references, and rejection of a direct
synthetic `NodeHead` reference. TypeScript, Rust, Python, and PHP run the same
target through `altopelago/aeon/scripts/aes-path-translation-cts.sh`.

The mutable `value-semantics-cts-v1-snapshot-0.2` development target preserves
the 0.1 minimum-consumer suite and adds the explicit
`aeon.value.radix.numeric.same-base.v1` and
`aeon.value.radix.numeric.cross-base.v1` profiles. Their radix vectors
distinguish default representation identity from opt-in numeric equality and
ordering, exercise the base-range boundaries and full digit alphabet, verify
exact rational comparison across independently resolved bases, and require
fail-closed diagnostics for missing bases, mixed bases under the same-base
profile, and invalid digits.

The value-semantics lane also covers profile-independent `radixScale(...)`
representation metadata, including preserved trailing zeroes and base-aware
validation.

The current released AEON-to-portable-AES projection target is
`aes-cts-v1-snapshot-0.4`, exposed by
`cts/aes/v1/aes-cts.v1.snapshot-0.4.json`. Its 83 vectors retain the complete
portable projection and add symbolic-literal payloads plus single-marker
trimtick normalization. Every referenced suite is content-hash pinned. The
historical 0.3 target remains unchanged at `aes-cts.v1.snapshot-0.3.json`;
`aes-cts.v1.next.json` remains the mutable development target.

## String newline development coverage

The Core, canonical, AES projection, Telex and Film development manifests
exercise distinct LF, CRLF and bare CR payloads, canonical replay, LF-based
trimtick processing, exact-source provenance and carrier framing. The vectors
include escaped backslashes and rejected physical newlines in single- or
double-quoted strings. Canonical replay uses the lane's normal text comparison,
which normalizes physical line endings and trailing file-end whitespace.
Implementation-level checks cover raw canonical bytes and the optional advisory.
Run physical payload cases through a source API or adapter that preserves raw
input. Pure Python's formatter translates line endings when it reads files.

The Core suite retains a bare-CR layout case as an excluded compatibility
probe. Core treats bare CR as layout whitespace and requires LF or a comma
between bindings. The Rust tokenizer currently accepts bare CR in that
position. The development manifest selects the shared LF and CRLF separator
controls while Rust's bare-CR behavior remains under review.

## Validation

For a lightweight repository-integrity check of the published CTS assets, run:

```bash
python3 runners/validate_cts_repo.py
bash ./scripts/pre-commit-check.sh
```

This validates:

- every JSON file parses
- CTS manifest snapshot IDs are present, well-formed, and unique
- CTS manifest spec snapshot IDs are well-formed when present
- core/canonical/aeos-style manifests resolve to real suite files
- declared suite content digests match the exact referenced bytes
- inline suite manifests such as the annotations lane have valid test IDs
- test IDs are unique within each manifest lane

The pre-commit check also rejects local filesystem path markers before they can
land in the public CTS repo.

## Coordinated implementation releases

Follow the [shared AEON 0.17.0 checklist](https://github.com/AltoPelago/roadmap/blob/main/aeon/work-in-progress/release-0.17.0-checklist.md)
to record exact CTS revisions and snapshot IDs for beta integration and RC
acceptance. Implementation RCs require completed declared scope and verified
claims against their selected authority inputs. Mutable next-lane results remain
distinct from released snapshot conformance. New immutable snapshots follow this
repository's normal review, validation and promotion process; retain historical
bytes and do not rename snapshots to match AEON's package version. Run the
existing pre-commit checks for CTS changes and retain per-consumer results,
capability limits and skips in the shared checklist.

## Licensing

This repository is released under the MIT License. See `LICENSE`.

## Aeonic Operations comparison

The locally frozen `aeonic-operations-cts-v1-snapshot-0.1` target is
`cts/aeonic-operations/v1/aeonic-operations-cts.v1.snapshot-0.1.json`. Its 135
operation cases, five ordering-law groups and 21 generated resource boundaries
cover the four-domain baseline and separately selectable declared symbol order.
It pins immutable specification/schema/binding/suite copies and aligns with
`aeonic-operations-specs-v1-snapshot-0.1`. The mutable `.next.json` target is now
snapshot 0.2; older value-semantics and SANSA targets retain their meanings.

[Lane rules](docs/protocol/v1/lane-aeonic-operations.md) describe invocation,
matching and capability selection. The shared runner is
`runners/run_aeonic_operations.py`, with dependencies listed in
`runners/requirements-aeonic-operations.txt`. JavaScript and independent Python
implementations in `altopelago/aeonic` pass the frozen target; their reports are
implementation-owned. The local freeze does not publish a package or GitHub
release.


The immutable `aeonic-arithmetic-cts-v1-snapshot-0.1` target freezes exact
addition, subtraction, multiplication, result chaining/history and explicit
materialization. Its 69 operation cases, two chains, 16 generated boundaries and
one law group produce 339 SUT executions and 366 arithmetic assertions per full
run. Snapshot source/schema, binding, suites and boundary recipes are hash-pinned;
its runner verifies recipe identity and exact frozen manifest bytes. The separate
arithmetic next target advances to snapshot 0.2. Implementation adoption and
package publication remain separate from this compatibility snapshot.

The immutable local `aeonic-rational-arithmetic-cts-v1-snapshot-0.2` target
freezes all six exact rational/grid-quantization/materialization operations,
351 operation cases, three actual-result chains and one law group. It pins its
source/schema, binding and suites under `snapshots/0.2/`, plus its shared helper,
with calibrated explicit selected limits. The runner recognizes exact immutable
manifest bytes; artifact-only checks and failed or mutable runs never establish
stable conformance. Its separate `.next.json` target advances to snapshot 0.3.
The [lane rules](docs/protocol/v1/lane-aeonic-rational-arithmetic.md) distinguish
semantic claims, capacity evidence and native hardening. Finite/comparison
snapshots, defaults and package publication retain their separate scope.

## Unicode hardening regression data

The [candidate regression contract and capability inventory](docs/conformance/unicode-hardening-candidate.md) records existing identity, casing, wildcard, UTF-16 length and search responsibilities. This implementation-test work does not promote an immutable snapshot or add a released profile/CTS claim.

## Unqualified civil date-time capabilities

The [date-time lane](docs/protocol/v1/lane-aeonic-temporal-civil-datetime.md)
provides independent complete Relations and Arithmetic capability selections.
The explicitly selected profile preserves exact point/interval sets, endpoint
inclusion, reduced dates/clocks, independent origins and sticky clamping and
approximation histories. It covers calendar shifts, exact finite-decimal clock
coordinate shifts, complete-calendar-period steps and exact materialization.

Run `python3 runners/run_aeonic_temporal_civil_datetime.py --specs-root ...
--capability-set relations|arithmetic|all --check` to validate artifacts. The
frozen target has 154 operation cases, four live-result chains and one eight-
value relation-law group. All selected semantic cases are mandatory. Artifact-only and mutable runs
set `stable_conformance_claim: false`; checker tests and replay controls
establish neither SUT conformance nor native capacity. Earlier snapshots and
their default targets remain unchanged. Timezone/WTC and elapsed-time authority
are separate from this unqualified civil-coordinate contract.

## Portable Sun-dial WTC snapshot 0.1 and mutable next

The default target is `aeonic-temporal-wtc-cts-v1-snapshot-0.1`, paired with
`aeonic-temporal-wtc-specs-v1-snapshot-0.1`. Its source/schema/defaults, seven
program suites, synthetic authority, binding and versioned checker are isolated
and hash-pinned. The [capture record](docs/conformance/wtc-snapshot-0.1.md)
separates actual provider/native qualification from protocol observations.

```sh
python3 runners/run_aeonic_temporal_wtc.py --specs-root ../aeonite-specs --check
python3 runners/run_aeonic_temporal_wtc.py --specs-root ../aeonite-specs --sut 'node scripts/wtc-cts-adapter.mjs' --cwd ../aeonic
python3 runners/run_aeonic_temporal_wtc.py --specs-root ../aeonite-specs --capability-set resolution --sut 'python3 scripts/wtc-cts-adapter.py' --cwd ../aeonic
python3 runners/run_aeonic_temporal_wtc.py --specs-root ../aeonite-specs --next --check
```

`--next` selects mutable 0.2; `--manifest` selects an explicit target and is
mutually exclusive with `--next`. Complete capability selections are `all`,
`resolution`, `materialization` and `export`. A frozen manifest must match its
recognized bytes. Valid next-only cases never change frozen expectations.
No report file is written by this lane: JSON goes to stdout.

Raw reports keep `stable_conformance_claim`, `semantic_execution` and
`provider_execution_verified` false even for a genuine passing process.
`frozen_artifact_execution` describes complete frozen protocol execution only;
replay can satisfy it. The separate source-bound qualification record identifies
native source, independent review and genuine captured runs. No synthetic fixture
certifies an IANA release, external service or physical UTC clock. Existing
Sun-dial preparation/resolution evidence is a separate lane.

## Working sources with aligned tables

Use specification revision `f73c90fc57d4df726e149bee82d5fcc03317c966` for
the mutable arithmetic, civil-date, civil date-time, civil-anchor and known-offset
materialization manifests and the experimental AES header cutover manifest.
The source files differ only in table padding. This refresh preserves the AES
mapping and Core selectors, suite contents, schemas and immutable snapshots.

## Caption-only working-source refresh (historical)

The coordinated refresh updated the then-mutable arithmetic, civil-date and
civil date-time targets against specification
revision `fd6eaa6a693464acbab36b0d63ba76f92ab066b9`, including accessible table
captions. Only their working-source fingerprints and matching CI checkouts were
refreshed. Schemas, suites, bindings, helpers, capabilities and selected limits
are unchanged. Immutable snapshot sources and recognition hashes are untouched.
Civil date-time subsequently advances under the snapshot record below.
Consumers should select a compatible specification/CTS revision pair; independent
`main` checkouts can otherwise fail artifact validation before SUT execution.

## Civil date-time snapshot 0.1

The default civil date-time runner now selects immutable local
`aeonic-temporal-civil-datetime-cts-v1-snapshot-0.1`, aligned with the specification
snapshot of the same version. It freezes 154 operation cases, four actual-result
chains and one relation-law group: 355 SUT executions / 380 assertions for a full run.
Relations and Arithmetic remain independently complete selections. Exact manifest
recognition, isolated binding/suites, pinned source/schema/helpers and post-run
integrity checks guard stable claims. Artifact-only validation cannot claim
semantic conformance. The separate mutable next target advances to 0.2. Older
snapshots retain their bytes; implementation adoption, SANSA integration, native
capacity and package publication remain separate work.

## Standalone civil clock snapshot 0.1 and mutable next

The [civil clock lane](docs/protocol/v1/lane-aeonic-temporal-civil-clock.md) adds
explicit `aeonic.operations.temporal.civil-clock.v1` selection, independently
complete Relations and Arithmetic groups, exact point/interval sets and signed
relative-day carry. The default immutable target is
`aeonic-temporal-civil-clock-cts-v1-snapshot-0.1`, aligned with
`aeonic-temporal-civil-clock-specs-v1-snapshot-0.1`. Its separate `.next.json`
advances to 0.2 and cannot establish stable conformance. It has 180 operations, two actual-result chains and one law
group (378 SUT calls for a full semantic run). `--check` makes no SUT calls;
fixture replays test the harness, not an implementation's semantic conformance.
Earlier frozen snapshots and shared helpers are unchanged.

```sh
python3 runners/run_aeonic_temporal_civil_clock.py --specs-root ../aeonite-specs --check
```

The [civil-clock freeze record](docs/conformance/civil-clock-snapshot-0.1.md)
records exact recognized bytes, isolated frozen copies and genuine independent
JavaScript/Python runs. Stable claims require a passing complete selected
semantic execution against the recognized frozen target; artifact-only checks,
failures and mutable runs report no stable claim. Native capacity and consumer
snapshot adoption remain separate.


## Explicit single-day anchoring

The [anchoring lane](docs/protocol/v1/lane-aeonic-temporal-civil-anchor.md) adds
one complete `Aeonic.Operations.Temporal.CivilAnchor` capability under explicit
`aeonic.operations.temporal.civil-anchor.v1` selection. It translates clock sets
and signed day carry to existing date-time bundles using one exact anchor day.
All selected cases, metadata, diagnostic precedence and admission dimensions are
mandatory. Snapshot 0.1 is the immutable default; explicit mutable next 0.2 remains
separate. Only complete passing executions against a genuine implementation can
establish semantic conformance. Artifact checks and fixture replay cannot.
See the [snapshot evidence](docs/conformance/civil-anchor-snapshot-0.1.md).

```sh
python3 runners/run_aeonic_temporal_civil_anchor.py --specs-root ../aeonite-specs --check
python3 runners/run_aeonic_temporal_civil_anchor.py --specs-root ../aeonite-specs --manifest cts/aeonic-temporal-civil-anchor/v1/aeonic-temporal-civil-anchor-cts.v1.next.json --check
```

## Portable AEOS property-selector development target

The [AEOS property consumer protocol](docs/protocol/v1/lane-aeos-properties.md)
defines an explicitly selected, mutable target for portable AES/Telex validation.
Its 52 shared cases exercise real TypeScript, Rust and pure Python APIs, exact
targets, per-call budgets and native-event admission boundaries. The runner's
artifact preparation is separate from semantic execution; neither changes
released snapshots or grants a stable conformance claim. Follow the guide's
exact specification checkout before preparing or executing this target.


## Known-offset coordinate working target

The [known-offset lane](docs/protocol/v1/lane-aeonic-temporal-known-offset.md)
adds mutable coverage for independent complete Conversion and Relations
capabilities. Its 224 cases cover exact framed sets, original offset/history
preservation, aggregate limits, deterministic diagnostics, returned-value chains
and relation laws. Select the mutable target explicitly:

```sh
python3 runners/run_aeonic_temporal_known_offset.py --specs-root ../aeonite-specs --manifest cts/aeonic-temporal-known-offset/v1/aeonic-temporal-known-offset-cts.v1.next.json --check
```

This validates next without executing a SUT or making a stable conformance claim.
Omitting `--manifest` selects frozen 0.1, described below.


## Known-offset coordinate snapshot 0.1

The [known-offset lane](docs/protocol/v1/lane-aeonic-temporal-known-offset.md)
now defaults to the exact byte-recognized immutable local snapshot 0.1. Its six
isolated suites preserve all 224 reviewed cases and the independent Conversion /
Relations boundaries. The [capture record](docs/conformance/known-offset-snapshot-0.1.md)
retains complete protocol reports and separate reviewed-source/provider
qualification for the merged JavaScript/Python implementations, including
capability-restricted and separate mutable-next runs. Mutable next advances to 0.2;
artifact checks, replay, failed/incomplete/mutable runs and native capacity probes
cannot establish a stable snapshot claim. Existing snapshots are unchanged;
consumer adoption and releases remain separate.


Known-offset runner reports never automatically assert semantic or stable
conformance: a stored-answer subprocess can pass the same protocol checks.
The capture record separates controlled genuine-provider execution and reviewed
source/report fingerprints from those raw results. Follow the lane guide's
qualification boundary when adopting the immutable snapshot.

## Known-offset coordinate arithmetic snapshot 0.1

The [arithmetic lane](docs/protocol/v1/lane-aeonic-temporal-known-offset-arithmetic.md)
provides the separately selected complete `shiftClock`/`difference` capability.
The runner defaults to recognized immutable
`aeonic-temporal-known-offset-arithmetic-cts-v1-snapshot-0.1`, aligned with the
matching owning specification snapshot. The [capture record](docs/conformance/known-offset-arithmetic-snapshot-0.1.md)
keeps genuine-provider qualification, raw protocol reports and native capacities
separate. Reviewed operational semantics, fixture expectations, checker helpers
and explicit allowances retain their bytes or meanings.

```sh
python3 runners/run_aeonic_temporal_known_offset_arithmetic.py --specs-root ../aeonite-specs --check
python3 runners/run_aeonic_temporal_known_offset_arithmetic.py --specs-root ../aeonite-specs --manifest cts/aeonic-temporal-known-offset-arithmetic/v1/aeonic-temporal-known-offset-arithmetic-cts.v1.next.json --check
```

The first checks immutable artifacts; the second checks independently mutable next
0.2. Neither executes a provider. Replace `--check` with `--sut '<adapter command>'`
and set `--cwd` for real execution. Raw reports never automatically claim genuine
computation or stable conformance. Returned-value chains and non-vacuous difference
laws are mandatory. Existing frozen targets and defaults remain unchanged;
consumer snapshot adoption and releases follow owning merge.


## Exact known-offset materialization snapshot 0.1

The [materialization lane](docs/protocol/v1/lane-aeonic-temporal-known-offset-materialization.md)
requires the complete `Aeonic.Operations.Temporal.KnownOffset.Materialization`
capability under explicitly selected
`aeonic.operations.temporal.known-offset-materialization.v1`. Both selectors,
all nine date/clock combinations, exact literals and complete reusable bundles
are asserted. Conversion, Relations and Arithmetic are separate capabilities.

The runner defaults to recognized immutable
`aeonic-temporal-known-offset-materialization-cts-v1-snapshot-0.1`, aligned with
the matching owning specification snapshot. The [capture record](docs/conformance/known-offset-materialization-snapshot-0.1.md)
keeps genuine-provider qualification, raw protocol reports and capacity evidence
separate. Mutable next advances to 0.2 and can evolve independently.

```sh
python3 runners/run_aeonic_temporal_known_offset_materialization.py --specs-root ../aeonite-specs --check
python3 runners/run_aeonic_temporal_known_offset_materialization.py --specs-root ../aeonite-specs --capability-set materialization --check
python3 runners/run_aeonic_temporal_known_offset_materialization.py --specs-root ../aeonite-specs --manifest cts/aeonic-temporal-known-offset-materialization/v1/aeonic-temporal-known-offset-materialization-cts.v1.next.json --check
```

These commands validate artifacts without executing a provider. For genuine
execution replace `--check` with `--sut '<adapter command>'` and set `--cwd` for
that provider. Raw reports never automatically claim semantic execution, provider
verification or stable conformance; even a replay process can satisfy protocol
assertions. Returned-value success and selector-mismatch chains are mandatory.
Protected report writing, exact pinned helpers and existing frozen assets remain
unchanged. Consumer command/claim adoption follows owning snapshot merge.

## Portable Sun-dial binding — mutable next

The [WTC lane](docs/protocol/v1/lane-aeonic-temporal-wtc.md) adds separately
claimable complete Resolution, Gap Materialization and Export coverage with
pinned synthetic authority, native trust/receipt continuations, exact results,
work/data limits and cancellation checkpoints. Use the lane's explicit
`--specs-root` command; no released or frozen conformance claim follows from
artifact validation or protocol replay. Existing Sun-dial IANA qualification
fixtures and every frozen target remain independent.

## Named-zone WTC civil-day shift

The [civil-day runner](cts/aeonic-temporal-wtc-civil-day/v1/README.md)
defaults to frozen 0.1. Use `--next` for mutable 0.2. Shift checks require
zero timezone lookups. Separate integration checks hand the derived claim to
Sun-dial under pinned IANA 2025b rules. See the [capture evidence](docs/conformance/wtc-civil-day-snapshot-0.1.md).
The owning contract remains unpublished and WTC snapshot 0.1 is unchanged.

### Named-zone elapsed arithmetic (snapshot 0.1 and next 0.2)

The [WTC elapsed suite](cts/aeonic-temporal-wtc-elapsed/v1/README.md)
covers shiftElapsed and differenceElapsed. Use its pinned unpublished Specs
inputs. Artifact validation and protocol exercises carry no stable claim.
The runner defaults to frozen 0.1. Select working 0.2 with `--next`.
See the [capture evidence](docs/conformance/wtc-elapsed-snapshot-0.1.md).

### Exact elapsed-instant materialization · snapshot 0.1 and working 0.2

[WTC fixtures and protocol](cts/aeonic-temporal-wtc-elapsed-materialization/v1/README.md)
check local and UTC-anchored output independently of arithmetic.
Use the separate integration run to check handle chaining across a leap second.

[Capture evidence](docs/conformance/wtc-elapsed-materialization-snapshot-0.1.md) covers both targets. The runner defaults to frozen 0.1. Use `--next` for working 0.2.

### Aeonic string operations (snapshot 0.1 and working 0.2)

[Frozen and working targets](cts/aeonic-string/v1/README.md) cover concat,
length, charAt, slice, contains and trim. The default runner checks frozen 0.1.
Pass `--next` for working 0.2. Protocol execution alone cannot certify a provider.

### Aeonic ListOperations

[Frozen 0.1 and working 0.2](cts/aeonic-list/v1/README.md) cover length, at, slice,
reverse and concat with recursive preservation and four live laws. No stable claim.
