# Standalone SANSA candidate fixtures

These experimental selections are excluded by default. They exercise proposed
contracts at roadmap revision `7fd492ce1505e2deca2dfaa7fe866f0455de1575`.
Each manifest pins three proposal files and its own suite. The historical
collections preparation protocol and SO cases N20 and N21 are outside both
selections. No sibling checkout, storage service or external package is needed
for the fixture model.

| Track | Manifest | Scope |
|---|---|---|
| Semantic | [standalone](../../cts/sansa/v1/sansa-standalone-cts.v1.next.json) | [92 cases](../../cts/sansa/v1/suites/standalone-candidate.json) with ordinary local and prepared views |
| Execution budget | [standalone-budget](../../cts/sansa/v1/sansa-standalone-budget-cts.v1.next.json) | [285 boundaries](../../cts/sansa/v1/suites/standalone-budget-candidate.json) with one explicit limit each |

## Running the checks

From the CTS checkout with Node 24 and Python 3, run each track separately.

```sh
python3 runners/validate_cts_repo.py
node --test runners/test_sansa_standalone.mjs
SANSA_STANDALONE_TRACK=execution-budget node --test runners/test_sansa_standalone.mjs
```

The default `preparation` run compares a small example model with the stored
expectations. It checks suite hashes and fixture agreement. Set
`SANSA_STANDALONE_ROADMAP` to the matching roadmap checkout or archive root
to additionally check proposal bytes. The model handles only the literal
examples here. It cannot establish runtime lifecycle, accounting or language
conformance.

## Implementation observations

Set `SANSA_STANDALONE_ADAPTER` to a trusted JavaScript module path. The
runner calls its exported `run(input)` once per case and awaits the result.
Each request is a fresh copy of the case input with the people reference
expanded to ordered local records. The adapter receives no expected values.
Use the implementation's public entry points and return the entire normalized
observation. Never calculate missing features from the examples. A thrown
error or any difference in shape, type, order, multiplicity or value fails the
case. For an expected domain or resource failure, return the corresponding
error observation only after checking the actual failure and absence of
partial output.

`SANSA_STANDALONE_IDS` selects comma-separated fixture IDs for a partial
run. An unknown ID fails the run. For example, set it to
`n0-local,n0-empty,v0-projection,v0-equal-text` to isolate the first two
baselines. Record the adapter and implementation revisions, track, defaults,
capabilities, selected IDs and exclusions. A filtered pass covers only those
observations. A prepared adapter cannot establish the proposed local entry
without caller-supplied execution or policy. These examples are an initial
subset of the proposal obligations.

### Semantic observations

- **N0** resolves a name and a missing child, enumerates names in order,
  closes twice and checks that further navigation fails as unavailable.
  Repeat over an empty list. Use canonical logical addresses.
- **V0** returns candidate addresses, original ordinals, nested singleton
  binding selections with their scalar types and a complete count. Form a
  new input from selected bindings at the zero-based indices in `repeat`.
  Contributors are occurrence positions in that new input. Repeated selection
  of one binding consolidates. Equal text at two locations does not.
- **G0** maps each predicate in order to an independent directed assertion
  from person 0 to person 1. Enumerate the whole declaration separately
  from one-hop outgoing traversal. Normalize each verified relationship to
  its typed predicate and each verified one-step path to its start ordinal,
  zero-based evidence index, orientation and canonical end. Check the
  source, target and evidence of each Step against the actual Relationship.
  Starting at Bob yields no paths and must leave enumeration unchanged. Repeated Alice starts
  retain separate occurrences.
- **G0a–c** add exact symbol payloads, distinct toggle tokens and mixed
  predicates. Report mixed enumeration separately from Graph Query. For
  `equals`, compare the unrestricted set first, then select the supplied
  type before equality and return the matching original evidence indices.
  In `g0c-value-filter` the first string differs in value. Only index 1 matches,
  and the subsequent symbol still fails unrestricted comparison.
- **S1** maps endpoint keys to unique child identities under `$.people`.
  Evidence lives under `$.edges`. Apply the declared symbol to every
  assertion. Expand outgoing nonempty prefixes in breadth-first order.
  Record the evidence IDs per Path. Run the supplied Graph Query and
  extract the selected Paths in result order. Report original Path indices,
  actual depth, ordered evidence addresses and the endpoint obtained via
  Transform. Detach the name before closing, then reopen with both input
  permutations and repeat from the authored selector. Compare actual
  snapshot identities and read the original copy after closure. The second
  result must carry the new logical addresses.
  - For `s1-detached-rename`, also change the name at the stable key indicated
    by `rename` in the second snapshot. Run `afterQuery` there. Report the new
    typed name as `reopened` and the first detached value as `detachedAfterClose`.
  - For `s1-query-order`, use a single snapshot. Report all expanded paths in
    breadth-first order. Supply those paths to Query in the zero-based
    permutation `queryOrder`. Report each selected path in result order with
    its original **Query input** ordinal, depth, ordered evidence addresses
    and transformed endpoint. The deeper match arrives first and the final
    candidate is unrelated.

### Graph handoff cases in snapshot 0.3

G25 and G27 use the S1 structural mapping with the supplied predicate,
people and ordered edge list. The preparation model can check example
values and prescribed errors. Only a live adapter can test lifecycle,
evidence access and the identity of retained objects.

- **G25** opens ordinary local and explicit prepared views on the same
  snapshot without a schema selection. Start at Alice, expand to the given
  depth, run the supplied Path Query, extract the selected paths and project
  endpoints. Report ordered evidence IDs and endpoint addresses on each
  route. Also expand a missing start and report its type, count and coverage.
  Try the provider's starts on the local graph, then close the provider and
  reuse them on its own graph. Report both observed refusals.
- **G26** gives each declaration one directed string `"knows"` assertion
  from person zero to person one with evidence at the corresponding edge
  index. Use declaration version `"1"`, independently of `viewVersion` and
  the request's `schemaVersion`. Use a missing start for `emptyStarts` and
  person zero otherwise. On success report the effective version, ordered
  declaration IDs, one-hop path declaration IDs and completeness. Observe
  `evidenceRead` at the first access to assertion data, including on
  rejection. Observe a conflict as `incompatible`, a malformed constraint
  as `invalid-mapping` and a missing or unmatched version as `unsupported`.
  An error must leave no partial graph. Do not derive read flags from status.
- **G27** apply `coverage` to the ordinary Query `from $.people.* select .`.
  Select rows at `repeat` indices as starts. Expand, apply `queryOrder`
  before the Path Query, extract paths, project endpoints, consolidate by
  binding identity and count. Report each endpoint with contributing start
  ordinals, pre-sort Query positions and ordered evidence IDs. Check the
  original Path and start contributors by identity in the adapter. Require
  the supplied completeness and reasons at every stage, including a zero
  count. Without opt-in an incomplete start set must be rejected.

### G20 ordered subgraphs in snapshot 0.4

Resolve the supplied structural selector and expand two hops. R5 lies
outside this expansion. Consume paths directly or run the supplied depth
Query and extract the optional zero-based record indices after sorting.
Report original traversal ordinals in `pathOrder`. For each collection
report ordered pairs of member ID and contributing visits. A visit is
`[supplied path ordinal, position]`. The start occupies position zero.
Each subsequent position contributes the asserted relationship and its
destination. Preserve duplicate visits, distinct first-encounter orders
and upstream coverage on both collections, even for an empty selection.
The three proposal orders, a repeat and an incomplete empty selection
are separate semantic cases.

### G7 stored and computed depth in snapshot 0.5

Use the supplied structural selector, symbol predicate and two-hop expansion.
Each string in a person's `depth` field represents a number with that exact
decimal spelling. An empty object represents a container. Omitted fields are
absent. Keep `name` as text, even when it looks numeric.

Apply the optional `queryOrder` permutation before the Path Query. Compare
stored depth to the threshold, order survivors stably by hop count and
project the endpoint scalars and computed depth. Report each candidate's
pre-sort input ordinal, ordered evidence IDs, location, stored depth as
exact decimal text and numeric hop count. Observe both endpoint types and
the hop count spelling from the projected field metadata. Verify the
original Path and source occurrence by identity. Compare count, completeness
and reasons, including an incomplete zero. Missing location on a surviving
row and a container comparison must fail without partial output.

The binding-only control runs ordinary Query without Graph. Require a
singleton Binding Set for `select .` after filtering on `.depth`. Reject
bare `depth` in the binding order clause.

### Execution observations

Open a fresh ordinary view for each case. G11 and G12 follow the explicit
completion policy and observation format in snapshot 0.11 below.
For all earlier controls use strict execution. Keep all
unrelated allowances ample. Except for the work limits in snapshots
0.9 and 0.10 below, the harness supplies a single logical limit
without an external accounting service. Inspect the implementation's actual
charge points or a test observer. Report `used` as accepted units and
`refused` as the first rejected one-based unit, or null on completion.
A refusal yields `exhausted` without values or partial results. For the two-unit inputs outside G1, G7, G9, G16, G18 and G20,
zero and one must fail. Exactly two must complete.
With limit three, report two units for the same inputs and zero for the
empty variants. In G0 the empty traversal starts at Bob. In S1 and G26 it uses
empty evidence. In G27 the repeated selection is empty. G27 successes
retain the input gap and reasons, even at zero. This gap predates execution.
Exhaustion still fails without a partial answer. A successful empty count is the scalar zero.

| Case | Limited operation | Charge and successful observation |
|---|---|---|
| N0 | Resolve `$.people.*` with `maxBindings` | Size of the expanded Binding Set. Report names in binding order |
| V0 | Count the supplied Query result with `maxInputs` | Input record occurrences. Report the scalar count |
| G0 | One hop with `maxResults` | Emitted Paths before endpoint consolidation. Report start ordinals |
| S1 | Bounded expansion with `maxResults` | Emitted nonempty prefixes before Query. Report ordered evidence IDs |
| G26 | Enumerate both declarations with `maxResults` | Relationship occurrences in declaration order. Report declaration IDs |
| G27 | One hop with `maxResults` on explicitly admitted incomplete starts | Path occurrences before consolidation. Report start ordinals and preserve coverage |
| G1 | Expand or follow an exact sequence with `maxResults` | Every expansion prefix or only completed sequences. Report ordered routes |
| G7 | Project depth with `maxResults` | Surviving Path occurrences before terminal field reads. Report input ordinals in result order |
| G9 | One hop or distinct Paths with `maxResults` | One unit per emitted occurrence or representative, respectively. Report evidence IDs |
| G16 | Narrow, match or project with `maxResults`, count with `maxInputs` | Three symbol assertions, two matches, two repeated projection records or two count inputs |
| G18 | Enumerate or take one hop with `maxResults` | One unit per assertion or emitted Path. Report ordered evidence IDs |
| G20 | Subgraph with one combined `maxResults` | Distinct nodes plus distinct relationships. Report both ordered ID arrays |

G7 uses limits zero, two, three and four on three matching Paths. The
second visit to Carol counts separately. The zero and two limits omit
the location on the first refused endpoint (Carol and Dave respectively).
Both must report exhaustion before attempting the missing field. The
same endpoints have names in the exact and spare controls.
The fifth case filters out every
Path and succeeds with zero units. Apply this limit only to projection.

G20 tests zero, seven, eight and nine units on populated inputs. Seven
refuses unit eight. Exactly eight succeeds even after repeating a path.
An empty selection succeeds at zero. Earlier traversal and Query work
have separate ample allowances. The preparation model calculates expected
units from cardinality. Live adapters must observe actual refusal.

The preceding controls are logical boundaries. They do not qualify physical scans, indexes,
provider schedules, hidden populations, cancellation or memory consumption.

### G16 projections in snapshot 0.6

The runner expands a named edge set before cloning each request. Each edge carries
its own typed predicate. Start from a singleton Binding selection, order intact
Paths by descending depth, then extract all or indices 0, 0, 2. Preserve Path
identity and origin at each handoff. Report original order indices, selected
evidence sequences and projected records with extraction-relative ordinals.
Stored depth retains its numeric spelling. Computed depth counts steps.
Reject unrestricted mixed equality atomically. For each narrowed comparison
report both domain positions and original assertion ordinals.

The budget lane independently caps symbol enumeration, symbol equality and
repeated projection with `maxResults`, and counts matched records with
`maxInputs`. Report assertion ordinals, projection ordinals or a scalar count
respectively. Each operation has zero, short, exact, spare and empty-at-zero
controls. Physical scans and Markdown rendering remain local checks.

### G3 and G18 independent assertions in snapshot 0.7

G3 applies the same symbol predicate to two independent records, R1 and R6,
from Alice to Bob. The two cases vary declaration order while keeping the
direction fixed. Report relationship evidence IDs, one evidence sequence per
Path, and the distinct endpoint address with both ordered contributors.
Each contributor identifies the original start ordinal and its evidence.
Both start ordinals are zero. Preserve the original traversal and Path
through endpoint extraction and consolidation.

G18 charges enumeration and one hop separately with ample work allowances.
Each operation has eleven cases. Empty input succeeds at zero. R1 fits one
unit. R1 plus R3 exceeds one unit for enumeration but fits one hop because
R3 starts at Bob. Exercise R1 plus R2 and R1 plus R6 at zero, short, exact
and spare capacity. A strict refusal reports no result, only the error and
accepted and refused units. Physical scan costs and repeated discovery of
a single assertion within one prefix are outside these logical controls.

### G9 repeated starts in snapshot 0.8

Select the supplied people indices in order, preserving both Alice starts.
Without a Query use one hop. With a Query expand to the requested depth,
order by depth and extract the specified indices, including repeats.
When indices are absent, extract every Query row.
Report occurrence, distinct Path and reached binding counts. Group by start
binding and ordered Step identities. In the shared-evidence case, apply
each supplied declaration to R1 and report its declaration ID. The two
declarations yield distinct Relationships even over the same evidence. Keep the first representative and all
origins in encounter order. Each contributor reports its supplied position,
original start ordinal and, after extraction, original Query input ordinal.
Group endpoints from the representatives in order and report the contributing
positions for each address. Preserve incomplete coverage even at zero.

The logical lane limits only one operation per case. Two starts over R1
consume two one-hop results and one distinct result. Adding R6 produces
four occurrences and two representatives despite reaching the same Bob.
Both operations cover zero, short, exact, spare and empty-at-zero limits.
Step work, contributor storage and physical rediscovery are outside this lane.

### G9 and G18 lookup plans in snapshot 0.9

These cases specify a local execution profile. Each request names its
`lookupPlan`. Use the requested route even if a different local default
is configured. The profile assumes validated, prepared directed assertions
with one relationship per declaration and evidence binding.

**Semantic track.** Run the same three workloads under `scan`, `index` and
`scan-and-index`. Visit index postings in reverse declaration order.
Restore declared order before returning results. The combined plan visits
both routes and suppresses rediscovery within an enumeration or one prefix.
The runner requires matching logical inputs and expectations across plans.

- G9 starts Alice twice over R1. Keep two occurrences and both start
  ordinals while grouping to one Path and one Bob.
- G9 also follows R6 and R1 to Bob, then R3 to Carol. Retain all eight
  breadth-first occurrences through Query and extraction, including R3
  once per incoming prefix. Extract the full Query so an extra occurrence
  fails the case. Report the existing G9 contributor fields.
- G18 enumerates R6 before R1 and traverses both from Alice. Use the G3
  observation shape plus `ordinals`, the original enumeration positions.
  Two independent assertions survive even though they describe one triple.

**Execution-budget track.** Six combined-plan controls repeat the original
logical result limits and observations. The other 54 requests vary a single
physical allowance. Each positive boundary has a one-short failure and an
exact success. Zero cost has only an exact success. These are profile costs,
not requirements on the internal layout of arbitrary graph providers.

| Workload | Scan rows | Matching postings | Indexed bucket requests |
|---|---:|---:|---:|
| G9 two Alice starts, R1 | 2 | 2 | 2 |
| G18 enumerate R1 | 1 | 1 | 1 |
| G18 one hop over R1 | 1 | 1 | 1 |
| G18 one hop over R3 then R1 | 2 | 1 | 1 |
| G18 one hop over R3 alone | 1 | 0 | 1 |

`maxExamined` charges scan rows for scan, postings for index and their sum
for the combined plan. `maxIndexLookups` charges zero for scan and one per
requested bucket for either indexed plan, including an empty bucket.
Allowances span all starts. Repeated discovery consumes work even after
the last logical result. Supply ample result allowance for physical tests.

On physical success return `{"complete":true,"result":[...]}` with the
ordered evidence IDs. Strict exhaustion returns only `{"error":"exhausted"}`.
Do not infer physical usage from returned cardinality or synthesize refusal
counters. Use the actual execution failure. The preparation model checks
the examples arithmetically and cannot establish that an adapter performed
the work.

### G1 contact routes in snapshot 0.10

Use the opening Graph example. Interpret the five `g1` edges in supplied
order as directed symbol assertions. Resolve structural identities. Select
the people at the zero-based indices in `repeat`, retaining duplicates.
Run each workload under scan, index and combined lookup as defined above.

**Semantic track.** The 15 cases compare five workloads across plans.
With no explicit declarations, one declaration contains R1–R5 in order.
For the split cases, each list of evidence IDs defines a declaration in
that order. Use the same name and version for both. Each entry of
`declarationIndices` selects one declaration by position for that hop.

| Workload | Request | Ordered paths |
|---|---|---|
| Expand | Through depth two | P1, P2, P3, P4 |
| Sequence | [0, 0] | P3, P4 |
| Split | [1, 0] over [R3, R2] and [R1, R4, R5] | P3 |
| Dead end | [0, 1] over the same two declarations | Empty |
| Repeated | [0, 0] from Alice twice | P3, P4, P3, P4 |

Return the full ordered stream. Each route is a pair of start ordinal and
ordered Steps. Each Step is a pair of declaration position and evidence ID.
Report endpoint IDs in Path order. Group reached bindings and subgraph
relationships by first encounter, pairing each ID with all contributing
Path positions. Report subgraph node IDs in first-encounter order, including
the start for each nonempty Path. For `carol`, return the input positions
from the Path Query filtering end.name for Carol and ordering by depth.
Return completeness and counts for Paths, Step visits, ends, reached bindings,
nodes, relationships and Carol matches. For P1–P4 these counts are respectively
4, 6, 4, 3, 4, 4 and 2. A dead end emits no intermediate Path or subgraph node.

**Execution-budget track.** The 27 result cases cover zero, one-short,
exact and spare units for expansion and exact traversal, plus a dead end
at zero. Only completions consume exact sequence result units. Use the
logical observation above with the ordered routes as `result`.

The remaining 47 cases use the strict physical observation from snapshot
0.9, with routes as `result` on success. Each positive cost has one-short
and exact controls. Scan needs no bucket reads, so its zero cap succeeds.

| Allowance | Scan | Index | Combined |
|---|---:|---:|---:|
| Starts, repeated workload | 2 | 2 | 2 |
| Depth and peak frontier, each | 2 | 2 | 2 |
| Visited bindings | 3 | 3 | 3 |
| Retained Step references | 6 | 6 | 6 |
| Examined candidates | 15 | 4 | 19 |
| Bucket requests | 0 | 3 | 3 |
| Examined candidates, split workload | 10 | 4 | 14 |

Unless marked otherwise use the single-start exact sequence. Intermediate
prefixes charge work even if their branch stops. Charge candidates before
checking the declaration choice. The split traversal examines two candidates
from Alice and two from Bob with the index, including two rejected choices.
The preparation model computes counts for these fixed acyclic examples.
Live adapters must run the requested traversal with its own allowance.

### G11 and G12 coverage in snapshot 0.11

Use the ordinary contact view and a single Alice start. Use the specified
plan even if the host has a different default. The 12 semantic controls
run with ample allowances. Under each plan, expand the five G1 assertions
to depth two and filter for Carol in both strict and bounded mode. Expect
P2 and P3. The bounded absent-name control returns a complete zero. The
G12 one-hop control uses R3 before R1 and reaches Bob once.

For a successful producer, record ordered evidence IDs per Path in
`paths`. Filter with `from paths where end.name == "Carol" order by depth select .`,
substituting the supplied name. Record original zero-based Path ordinals
in `matched`, then extract the selected Paths, project endpoints and
count without consolidation. Return their evidence lists, binding IDs
and scalar as `extracted`, `ends` and `count`. Report `complete` and
`reasons` once after verifying that **every** stage retains them, including
empty collections and the scalar. This fixture profile uses `limited` for
a producer stop. A bounded request that fits adds no gap.

The 56 execution controls apply one limit to the traversal only. Run each
boundary with both policies. Strict refusal yields only `error: "exhausted"`
plus `used` and `refused` for logical result admission. Bounded refusal
returns the ordered prefix with incomplete coverage. Never construct a
partial input or slice a completed traversal to simulate exhaustion.

| Workload | Limit | Observation |
|---|---|---|
| G11 expansion | One examination | Scan and combined stop after P1. The reverse index cannot yet restore the first bucket and emits nothing. All bounded Carol counts are incomplete zeros. |
| G11 expansion | 15, 4 or 19 examinations respectively for scan, index or combined | Full stream and a complete count of two |
| G11 expansion | One, two or four results | Bounded Carol counts of zero, one and two. Only four fits. |
| G12 one hop | One examination | R3 consumes the scan allowance before R1. The index fits exactly. Combined also stops on R3. |
| G12 one hop | Two scan, zero index or three combined examinations | Scan and combined finish. The index stops before R1. |
| G12 one hop | Two combined examinations | R1 is visible but rediscovery still needs work. The bounded Bob count of one stays incomplete. |
| G12 expansion | Frontier size one or two | Refuse the second depth-one entry before other limits or fit both and finish. Never skip a branch and claim completion. |

The independent preparation model covers these acyclic examples and
their prescribed lookup schedules. It does not measure an implementation.
