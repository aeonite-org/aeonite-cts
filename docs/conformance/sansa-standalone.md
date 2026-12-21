# Standalone SANSA candidate fixtures

These experimental selections are excluded by default. They exercise proposed
contracts at roadmap revision `7fd492ce1505e2deca2dfaa7fe866f0455de1575`.
Each manifest pins three proposal files and its own suite. The historical
collections preparation protocol and SO cases N20 and N21 are outside both
selections. No sibling checkout, storage service or external package is needed
for the fixture model.

| Track | Manifest | Scope |
|---|---|---|
| Semantic | [standalone](../../cts/sansa/v1/sansa-standalone-cts.v1.next.json) | [16 cases](../../cts/sansa/v1/suites/standalone-candidate.json) with ordinary local defaults |
| Execution budget | [standalone-budget](../../cts/sansa/v1/sansa-standalone-budget-cts.v1.next.json) | [20 boundaries](../../cts/sansa/v1/suites/standalone-budget-candidate.json) with one explicit limit each |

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

### Execution observations

Use strict execution. Open a fresh ordinary view for each case. Keep all
unrelated allowances ample. The harness supplies a single logical limit
without an external accounting service. Inspect the implementation's actual
charge points or a test observer. Report `used` as accepted units and
`refused` as the first rejected one-based unit, or null on completion.
A refusal yields `exhausted` without values or partial results. Zero and one
must fail for these two-unit inputs. Exactly two must complete.
With limit three, report two units for the same inputs and zero for the
empty variants. In G0 the empty traversal starts at Bob. In S1 it uses
an empty evidence list. A successful empty count is the scalar zero.

| Case | Limited operation | Charge and successful observation |
|---|---|---|
| N0 | Resolve `$.people.*` with `maxBindings` | Size of the expanded Binding Set. Report names in binding order |
| V0 | Count the supplied Query result with `maxInputs` | Input record occurrences. Report the scalar count |
| G0 | One hop with `maxResults` | Emitted Paths before endpoint consolidation. Report start ordinals |
| S1 | Bounded expansion with `maxResults` | Emitted nonempty prefixes before Query. Report ordered evidence IDs |

These are logical boundaries. They do not qualify physical scans, indexes,
provider schedules, hidden populations, cancellation or memory consumption.
