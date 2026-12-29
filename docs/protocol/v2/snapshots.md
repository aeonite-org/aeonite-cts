# AEON 1.0 header and prose CTS candidates

**Experimental, opt-in, pending independent review.** The [index](../../../cts/header-prose/snapshots/1/index.json)
locks 23 individual manifests with 5,771 required cases. Three optional selections add
56 cases. Use the [paired specification input set](https://github.com/aeonite-org/aeonite-specs/blob/276dd88be774194280e0b8fc10bf71910faf7e57/docs/header-prose-spec-snapshots.md)
at revision `276dd88be774194280e0b8fc10bf71910faf7e57`. Each manifest identifies its
own marker. All 67 specification inputs share one digest-pinned manifest.

**Promotion is on hold.** A complete run requires every mandatory case with zero skips.
The [local replay record](snapshot-replay.json) contains no remaining differences.
Independent review and release qualification are still pending. Defaults, adopter claims,
package versions and historical expectations remain unchanged.
Once released, changed expectations require a successor ID.

## Selection and verification

From the CTS root, point `SPECS` to the paired checkout or its verified input export.
Use Python 3.10 or later. The first two checks cover four and nineteen lanes respectively.
Omit `--snapshot` to retain the separate [C2](runner-contract.md) and [C3](downstream.md)
development commands. The optional origin audit requires a clone retaining the pinned
CTS history. Execution of the snapshots themselves requires no lookup of old suites.

~~~sh
python3 -B runners/validate_cts_repo.py
python3 -B runners/run_header_prose.py --lane all --snapshot all --specs-root "$SPECS" --check
python3 -B runners/run_downstream.py --lane all --snapshot all --specs-root "$SPECS" --check
python3 -B runners/audit_snapshot_origins.py
python3 -B -m unittest discover -s runners -p test_snapshot_v2.py
~~~

Select one exact ID for implementation runs. Supply an adapter with its arguments last.
For the combined SANSA run, set `AEON_ROOT` to the corresponding built AEON checkout.

~~~sh
python3 -B runners/run_header_prose.py --lane core --snapshot core-cts-v1-snapshot-0.8 \
  --specs-root "$SPECS" --sut python3 -B "$AEON_ROOT/implementations/python/tools/cts_header_prose.py"
python3 -B runners/run_downstream.py --lane query --snapshot sansa-query-cts-v1-snapshot-0.3 \
  --specs-root "$SPECS" --env "AEON_ROOT=$AEON_ROOT" --sut node "$SANSA_ROOT/scripts/header-prose-cts.mjs"
~~~

Use `--suite query-expression` for a targeted run or `--optional` for extensions,
before `--sut`. Both produce partial evidence. Optional references are in the index,
outside the required manifest. All cases within a selection run under the
[exact v2 exchange](runner-contract.md#invocation-and-wire-contract).
Artifact checks provide no implementation evidence. A nonzero adapter exit
stops the CLI with a harness error. Keep that distinct from an expected negative.

## Inventory and replay

Each lane links to its reconciliation and each ID to its manifest. Numbers in the last
column count successful mandatory exchanges independently for the indicated runtime.
All selected optional exchanges matched in the listed runtimes.

| Lane | CTS snapshot | Required | Optional | Local matches out of required |
|---|---|---:|---:|---|
| [core](../../../cts/header-prose/snapshots/1/core.json) | [`core-cts-v1-snapshot-0.8`](../../../cts/core/v1/core-cts.v1.snapshot-0.8.json) | 1291 | 0 | TypeScript 1291, Rust 1291, Python 1291 |
| [annotations](../../../cts/header-prose/snapshots/1/annotations.json) | [`annotation-stream-cts-v1-snapshot-0.2`](../../../cts/annotations/v1/annotation-stream-cts.v1.snapshot-0.2.json) | 44 | 0 | TypeScript 44, Rust 44, Python 44 |
| [aes](../../../cts/header-prose/snapshots/1/aes.json) | [`aes-cts-v1-snapshot-0.8`](../../../cts/aes/v1/aes-cts.v1.snapshot-0.8.json) | 815 | 0 | TypeScript 815, Rust 815, Python 815 |
| [canonical](../../../cts/header-prose/snapshots/1/canonical.json) | [`canonical-cts-v1-snapshot-0.6`](../../../cts/canonical/v1/canonical-cts.v1.snapshot-0.6.json) | 785 | 0 | TypeScript 785, Rust 785, Python 785 |
| [events](../../../cts/header-prose/snapshots/1/events.json) | [`aes-events-cts-v1-snapshot-0.3`](../../../cts/aes/v1/aes-events-cts.v1.snapshot-0.3.json) | 149 | 0 | JavaScript 149, Rust 149 |
| [telex](../../../cts/header-prose/snapshots/1/telex.json) | [`telex-cts-v1-snapshot-0.3`](../../../cts/telex/v1/telex-cts.v1.snapshot-0.3.json) | 145 | 0 | JavaScript 145, Rust 145 |
| [film](../../../cts/header-prose/snapshots/1/film.json) | [`film-cts-v1-snapshot-0.5`](../../../cts/film/v1/film-cts.v1.snapshot-0.5.json) | 224 | 0 | JavaScript 224, Rust 224 |
| [note](../../../cts/header-prose/snapshots/1/note.json) | [`note-cts-v2-snapshot-0.1`](../../../cts/note/v2/note-cts.v2.snapshot-0.1.json) | 510 | 0 | Rust 510 |
| [integrity](../../../cts/header-prose/snapshots/1/integrity.json) | [`integrity-cts-v1-snapshot-0.1`](../../../cts/integrity/v1/integrity-cts.v1.snapshot-0.1.json) | 66 | 0 | TypeScript 66, Rust 66, Python 66 |
| [aeos](../../../cts/header-prose/snapshots/1/aeos.json) | [`aeos-validator-cts-v1-snapshot-0.3`](../../../cts/aeos/v1/aeos-validator-cts.v1.snapshot-0.3.json) | 295 | 0 | TypeScript 295, Rust 295, Python 295 |
| [poem](../../../cts/header-prose/snapshots/1/poem.json) | [`poem-cts-v1-snapshot-0.3`](../../../cts/poem/v1/poem-cts.v1.snapshot-0.3.json) | 44 | 0 | TypeScript 44, Rust 44 |
| [value-semantics](../../../cts/header-prose/snapshots/1/value-semantics.json) | [`value-semantics-cts-v1-snapshot-0.3`](../../../cts/value-semantics/v1/value-semantics-cts.v1.snapshot-0.3.json) | 68 | 26 | JavaScript 68 |
| [aeonic-comparison](../../../cts/header-prose/snapshots/1/aeonic-comparison.json) | [`aeonic-operations-cts-v1-snapshot-0.3`](../../../cts/aeonic-operations/v1/aeonic-operations-cts.v1.snapshot-0.3.json) | 151 | 17 | JavaScript 151, Python 151 |
| [aeonic-string](../../../cts/header-prose/snapshots/1/aeonic-string.json) | [`aeonic-string-cts-v1-snapshot-0.3`](../../../cts/aeonic-string/v1/aeonic-string-cts.v1.snapshot-0.3.json) | 226 | 0 | JavaScript 226, Python 226 |
| [aeonic-list](../../../cts/header-prose/snapshots/1/aeonic-list.json) | [`aeonic-list-cts-v1-snapshot-0.3`](../../../cts/aeonic-list/v1/aeonic-list-cts.v1.snapshot-0.3.json) | 156 | 0 | JavaScript 156, Python 156 |
| [query](../../../cts/header-prose/snapshots/1/query.json) | [`sansa-query-cts-v1-snapshot-0.3`](../../../cts/sansa/v1/sansa-query-cts.v1.snapshot-0.3.json) | 271 | 13 | JavaScript 271 |
| [instruction](../../../cts/header-prose/snapshots/1/instruction.json) | [`sansa-instruction-cts-v1-snapshot-0.3`](../../../cts/sansa/v1/sansa-instruction-cts.v1.snapshot-0.3.json) | 195 | 0 | JavaScript 195 |
| [mutate](../../../cts/header-prose/snapshots/1/mutate.json) | [`sansa-mutate-cts-v1-snapshot-0.2`](../../../cts/sansa/v1/sansa-mutate-cts.v1.snapshot-0.2.json) | 148 | 0 | JavaScript 148 |
| [finalize](../../../cts/header-prose/snapshots/1/finalize.json) | [`finalize-json-cts-v1-snapshot-0.2`](../../../cts/finalize/v1/finalize-json-cts.v1.snapshot-0.2.json) | 114 | 0 | TypeScript 114, Rust 114, Python 114 |
| [finalize-map](../../../cts/header-prose/snapshots/1/finalize-map.json) | [`finalize-map-cts-v1-snapshot-0.2`](../../../cts/finalize-map/v1/finalize-map-cts.v1.snapshot-0.2.json) | 28 | 0 | TypeScript 28, Rust 28, Python 28 |
| [inspect](../../../cts/header-prose/snapshots/1/inspect.json) | [`inspect-json-cts-v1-snapshot-0.2`](../../../cts/inspect/v1/inspect-json-cts.v1.snapshot-0.2.json) | 16 | 0 | TypeScript 16, Rust 16, Python 16 |
| [limits](../../../cts/header-prose/snapshots/1/limits.json) | [`core-limits-cts-v1-snapshot-0.2`](../../../cts/core/v1/core-limits-cts.v1.snapshot-0.2.json) | 6 | 0 | TypeScript 6, Rust 6, Python 6 |
| [profile](../../../cts/header-prose/snapshots/1/profile.json) | [`gp-profile-cts-v1-snapshot-0.1`](../../../cts/profile/v1/gp-profile-cts.v1.snapshot-0.1.json) | 24 | 0 | TypeScript 24, Rust 24, Python 24 |

### Interpretation and remaining work

Local source builds and test adapters matched all 13,907 exchanges across the listed
combinations, including 73 optional exchanges. Each case ran in a fresh process.
There were no skips, comparison differences or adapter failures. The replay record
pins local adapter and reader content separately from the base commits.
The full replay covers all 23 targets, including the 510 Note cases and
all 149 Events, 145 Telex and 224 Film cases in both JavaScript and Rust.
The Note adapter keeps the raw hexadecimal spelling from the revised Core literal.
Some new observations were captured from a provider and checked
against historical expectations and sibling runtimes where available. Replay by the
originating provider alone cannot independently establish the expected value.

- The syntax diagnostic rule in the [runner contract](runner-contract.md#diagnostics-and-inspection)
  resolved nine Rust Core path differences. The adapter reports a null path and
  preserves the source span. Semantic errors retain their binding paths.
- Rust now includes dots in the attempted encoding literal for diagnostics.
  Replaying the full literal spans resolved three Core differences and one AES
  difference. A dot remains invalid in an encoding payload.
- The two malformed temporal cases now span the complete attempted datetime,
  including a lowercase marker or invalid WTC context punctuation. TypeScript
  and Python now agree with Rust on both spans. The unreleased Core selection
  and its hashes were updated together.
- All three readers stop the span of unterminated symbols and quoted strings
  before CR or LF. This resolved one Rust symbol discrepancy and revised the
  expected spans in nine Core cases and two canonical cases.
- The seven block-comment cases now agree across readers. Outside a hint
  comment the stray `?/` fails at `?`. Python now ends the address before the
  slash, and the revised hint fixture resolves two Core differences.
- Clone and pointer addresses must be contiguous. The three readers agree
  on 31 new Core cases and one additional case each for AES and canonical
  output. This resolved one TypeScript diagnostic difference for an
  incomplete attribute transition. In Core and AES, the historical
  `~$. ["a.b"]` example now has two successors. Check the compact spelling
  `~$.["a.b"]` for successful projection and reject the original internal gap.
- All readers report the first excess clarifier as `CLARIFIER_VALUES_EXCEEDED`
  at stage `structure`, with a null path and the full value span. This resolved
  14 Core and four AES differences without changing expected results.
- The two raised-clarifier cases now project both values in every runtime.
  Carrying the four source datatype limits through projection resolved four
  adapter failures without changing any fixture or independent reader default.
- The Error Model appendix and all three implementations now agree on
  structural attribute-depth diagnostics for declarations and reference
  traversal. This resolved six Core and three AES differences. The AES
  source lane matches all 815 cases in each runtime.
- Hex payloads now retain leading zeros and use lowercase digits without
  visual separators from parsing through inspection and AES. Source-based JSON
  finalization keeps the original case using the raw token. This resolved
  four Core and two Inspect differences.
- The prior strict toggle alias rejection is superseded by 30 combinations of
  effective mode, explicit datatype policy and binding form, plus a separate
  declared-mode gate case. All three implementations match all 31 cases.
  The original historical suite remains unchanged.
- All three readers passed 21 additional Core checks and six additional GP
  checks for recursive datatype policy. The revised strict node case rejects
  the custom name under the default policy. Explicitly permitting custom
  labels lets Core preserve generic node descriptors for profile admission.
  The pinned Core selection requires an explicit node datatype in strict
  mode and applies the effective datatype policy to the label.
- The two revised event-limit cases and 11 additional budget checks pass
  across all three implementations. The first excess occurrence has a null
  path and a zero-width byte span at its start, even for an oversized key.
- All three readers passed the input byte budget checks. Over-budget
  inputs have no diagnostic path or span, including when the budget
  boundary splits a UTF-8 scalar. An exact fit passes the size check.
- Generic depth counts the first argument list as one. The default of
  two preserves default admission. The Core, Telex and Film successors
  translate historical explicit limits to the new scale where needed.
  Eleven new Core cases and three carrier cases check the boundaries,
  including rejection of a single argument list at zero. All three Core
  adapters and the JavaScript carriers agree on those cases.
- Rust now reports generic depth, argument count and datatype component
  limits at the structure stage, matching the four affected cases.
- The path-depth limit now stops at the first excess occurrence in the
  source, with a null path and a zero-width byte span. All three readers
  agree on the revised case and 16 additional boundary cases, including
  both header forms, attributes, indexed items and event limit precedence.
- String codepoint failures now identify the complete source literal with
  a null path. All three readers agree on the existing case and 20 additional
  cases covering Unicode, escapes, prose normalisation, headers, nested values
  and quoted clarifiers on both outer and nested descriptors.
- Key segment limits count decoded code points and locate the full authored
  key or tag token with a null path. All three readers agree on the revised
  case and 22 new cases covering quoted and escaped keys, both header forms,
  attributes, nodes, nested containers and Unicode byte offsets.
- List and tuple item limits now stop at the first excess item with a
  zero-width byte span and a null path. All three readers agree on both
  revised cases and 38 new cases covering empty and nested containers,
  trailing commas, missing delimiters, typed items, malformed excess
  items, byte offsets and precedence among resource checks.
- Path character failures have a null path and span the authored key or
  tag, or point to the start of an indexed item. All three readers agree
  on the revised case and 30 new cases covering Unicode, header fields,
  attributes, tags, indexed items, index width and resource precedence.
- Numeric character limits now count the source spelling of each number
  and report the full token span with a null path. All three readers agree
  on the existing case and 30 new cases, including numeric clarifiers in
  nested generic arguments.
- Structured comment limits count payload code points and report the
  full comment span with a null path. All three readers pass the original
  case and 33 new cases covering line and block forms, host lines, Unicode,
  line endings and excluded text. Each reader passes all 1,291 Core cases.
- The AEOS snapshot selects the 0.19 rules for per-parent presence and match
  bounds. The exact attribute selector, name pattern and representation-kind
  filter use `find_at_least: 1` and retain their value constraints. All three
  cases pass on all three runtimes. The historical wildcard no-match case
  now checks the minimum at the selector. Two new cases share a mixed
  input where only one parent has a contact. The minimum passes, while
  `required` reports the missing field at `$.profile.contact`.
- All three validators pass 15 selector ordering cases, including reversed
  siblings, unequal key lengths, interleaved descendants, repeated targets,
  cached prefixes, rule order and expansion budgets. The recursive presence
  case follows SANSA preorder.
- Seven phase precedence cases pass on all three validators. These cover
  expansion, presence, kind, container, numeric, string and closed-world
  failures, including overlapping exact and selector rules.
- All three validators pass 15 cases for independent failures within a
  phase. The diagnostics follow constraint family, schema declaration
  and SANSA match order. Overlapping rules retain their own positions
  even when they target the same path.
- The AEOS semantic filter case uses `find_at_least: 1` to require
  at least one match for `#string`. The independent `kind` constraint
  checks the selected value's representation kind. The same string literal
  with an omitted or custom datatype fails the minimum. All three runtimes
  pass all 295 AEOS cases.
- The 55 new AEOS cases distinguish the declared datatype from the
  representation kind and the list or tuple constraint. They test
  `number_form` independently of exact `integral` checks across native
  events, portable records and source documents. They cover signed zero,
  large exponents, spelling before and after canonicalisation, failed
  alternatives, attribute defaults, schema admission and advisory tags.
  The 0.19 development manifest uses separate suites wherever a frozen
  manifest still references the former constraint keys.
- Inspect, Core and AES remove visual underscores from logical radix payloads while
  preserving signs, digit case, point placement and zeros. Raw source metadata
  retains the spelling. The Core and AES base-16 cases keep the original input.
- Projected JSON selects complete subtrees and emits minimal ancestors. Lists,
  tuples and node children compact once in source order. An empty selection
  returns an empty document. Use output indices under `@items` and original
  indices under `@sourceItems` for independently selected attributes of omitted
  items. The two keys are reserved only in attribute position. Path-map
  observations retain source coordinates.
- Finalize Map selects the union of complete subtrees in source order. Selecting
  `$.a` in `a = {b = 1, c = 2}` returns `$.a`, `$.a.b` and `$.a.c`. Selecting
  `$.a.b` alone returns just that entry. Missing paths contribute nothing.
  Attributes have independent entries. Indexed items retain their original
  positions and references stay symbolic. Three replacement cases supersede
  the former ancestor expectations. Twenty new cases cover subtree membership,
  overlap, ordering, empty selections, quoted keys, nodes and references.
  The protocol compares the ordered keys. Native tests check the contents
  of individual entries and the optional lookup operations.
- The Rust SDK loads the pinned GP prose family and checks authored
  descriptors against the selected profile. All 24 GP cases pass on each
  runtime, including the rejection of a custom argument in a strict list.
- Rust and JavaScript match all 62 Events diagnostic cases, including
  repeated codes. In a partial body, a head without a value reports
  `AES_MISSING_VALUE` before checking its placement. In a complete body
  a record at `$` fails both address and parent checks. An empty member
  at `$.[""]` remains valid. No expected observations changed.
- Both Telex adapters match all 37 parsing, 29 canonicalization and five
  diagnostic cases as well as the 74 read, write and cycle cases. Syntax
  observations preserve explicit context and the canonical spelling flag.
  Canonicalization validates the selected mapping and enforces input and
  output limits. Record diagnostics preserve the effective profile and
  repeated codes.
- Both Film adapters match 105 decode, 21 encode, 11 re-encode and eight
  transcode cases alongside the 79 read, write and cycle cases. The Rust
  adapter passes registered fields through validation and reports physical
  Film errors with byte locations when requested. AES failures retain their
  diagnostic codes. Transcoding reads the encoded Film bytes before emitting
  Telex.
- Rust integrity used the AEON adapter for GP and the AES adapter for
  structural integrity.
  No installed-package, network settlement or deployed signer qualification is implied.

## Reconciliation

The source tree is [C3](https://github.com/aeonite-org/aeonite-cts/tree/5f76945c5929a312e8d2ee7d4a071c674c9d9132).
In each crosswalk, source zero identifies the development suites. Its optional
`replacements` map links old IDs to successors with revised observations or AEOS schema vocabulary.
For AEOS, the audit reconstructs the precise key and diagnostic changes and
checks the entire successor, including the original event data and outcome.
All other development cases retain their IDs, operations, inputs and expectations. The other source
indices identify the manifests selecting each older case. Multiple historical
versions can share a case ID. Resolve it with the source index and suite.
The origin audit checks 287 Git blobs, 2,447 unchanged development cases, 34 revisions,
7,786 historical selection occurrences and 123 supplemental cases. Repeated
selections and split successors make these counts unsuitable for addition.

- All 751 previously historical-only C2 IDs now have explicit successors. The 163
  replacements and 156 splits trace through the original C2 links. For example, strict
  `stroke:number = #ff00ff` isolates the family error at `$.stroke` without a
  legacy mode binding failing first. Separate address tests use transport where
  strict presence would preempt the intended observation.
- The two canonical raw-newline cases retain their original source and rejection
  code. Their new IDs distinguish the revised span from the C2 expectation,
  which highlights the line break itself. The original development suite still
  checks the previous span and will report these two differences on updated readers.
- The 32 AEOS development replacements preserve outcomes while updating
  constraint names and diagnostic codes. Use the candidate for current
  validators. The original C3 suite still uses the former vocabulary.
- The seven tagged-node selections contribute to ordinary targets. A quoted empty
  tag supplies the key at `$.[""]`. Check header and payload independently, including
  collisions, indexed repetition, direct children, reference resolution, lossless
  selection, digest inputs and canonical replay. A missing tag and an empty wrapper
  are syntax errors at different tokens. Events rejects absence and mismatch.
  Under the tagged mapping, `<item("Hello")>` has its first child at `$.item[0]`.
  The complete indexed controls 008 and 009 require `AES_INVALID_NODE_HEAD`
  for either a misplaced head or a non-head in a head position (Events §9.1).
  Neither adds `AES_INCOMPATIBLE_PARENT` for the same violation. Historical
  case 009 retains its original `AES_INCOMPATIBLE_PARENT` expectation.
- The 37 separate header-cutover cases distinguish revised projection from offline
  mapping conversion. The Note supplement accounts for 63 wire vectors and 23 documents.
  The historical `unsigned` wire vector uses the invalid reference kind `~`.
  Its Note 2 successor rejects the document. The inherited pointer maximum
  and `note-index-boundaries` together check both `clone` and `pointer` in
  both profiles. Compare the exact decimal index and wire bytes on read and
  write for zero, 2⁵³ − 1, 2⁵³, 2⁵³ + 1, 2⁶³ − 1, 2⁶³ and 2⁶⁴ − 1.
  Reject 2⁶⁴ at writer input before converting to a fixed-width index.
  Reject `~` at index zero on read and write to isolate the kind error.
  Empty header presence is invalid in Note 2. Note and POEM retain their specified indexed interchange.
  POEM binding 2 tests ordered envelope fields, framing, policy and delivery.
  Earlier connection, acknowledgement and timeout qualification stays separate.
- Combined `SANSA.Query` takes 242 mandatory parser/evaluator inputs and 20 development
  cases, plus five direct-node requirements and four empty-tag selections.
  Seven transform extensions and six validation-policy cases remain opt-in. Check
  standalone expression rendering and the tree, clause ordering and rendering,
  and the corresponding syntax trees in `result.trees` for `from`, `where`,
  each `order` key and `select`. Omit absent clauses. Check
  exact result addresses, values or selected addresses, and applicable diagnostic
  fields including budget, limit and observed count. A missing select produces
  `SANSA_QUERY_EXPECTED_SELECT`. A header title and a body title are distinct.
  The old parser-family ID remains historical. Mutation workbench policy is separate
  from the plan, target validation and application operations.
- Value semantics keeps 26 numeric-profile cases optional. Comparison keeps 17
  declared-order capability cases optional. The operation suites also exercise
  the complete default comparison, string and list resource contracts.

## Additional v2 observations

Apply the [base runner](runner-contract.md) and [downstream](downstream.md)
contracts with these additions. The source lanes form capabilities as
`operation.carrier`. Downstream uses `lane.operation`. Send only the fixture,
operation and request identity. No expected fields are included in a request.

- Core can request `project-body` to observe binding paths and descriptors.
  Source fixtures can set trusted `datatype_policy` and individual `max_*` reader
  counters, including zero. AES source provenance checks pair semantic projection
  with `source-spans`. The tagged mapping is explicit on integrity inputs.
- Events and Telex `diagnostics` observe the sorted diagnostic multiset, profile
  and validity. A completed observation can report invalid data. Telex also
  distinguishes parsing and canonicalization. Film separates decoding, encoding,
  re-encoding and transcoding. Report the specified failure layer and, when requested,
  offset and component. Never change mapping after a failure.
- SANSA suite-local `environments` are immutable dictionaries keyed by namespace.
  Expand the referenced entry as `fixture.environment` in a fresh process per case.
  In the float64 namespace binding, `{"$float64":"2.5"}` denotes the exact scalar 2.5
  without using a non-integer protocol number. Mutation application observes the
  resulting state even when application fails. No host access is implied.
- AEOS `constraints` and `guarantees` use native events and the supplied schema JSON
  text. Preserve diagnostic paths, phases, spans and warnings. GP `admission` uses
  the trusted profile contract and external mode. Tests isolating GP admission of
  custom generic descriptors explicitly select `allow_custom` so that GP admission can be
  exercised even with a `reserved_only` profile default. Inspection `modes` distinguishes
  effective and declared modes. Finalizer `materialize` observes finalization errors
  separately from compile errors. The `finalize-clone` suite supplies
  `fixture.options.max_materialized_weight` as an inclusive expansion budget.
  Forward zero unchanged. Apply `fixture.max_attribute_depth` to source
  admission separately. Compare the diagnostic path and document on failure.
  The suite checks cloned containers, nested metadata, source and receiver
  ownership, inline node attributes, repeated selections and shared ancestors.
  The limits lane covers decoded scalar count.
  Other compile counters have Core successors.
- Aeonic `contract` exercises the selected structured or text ingress. Operation
  diagnostics are observed outcomes. `capacity` expands the stated repetitions,
  padding or registry before evaluation. `order-table` checks the complete comparison
  and equality tables. Value `semantic` invokes the named operation on its arguments.
