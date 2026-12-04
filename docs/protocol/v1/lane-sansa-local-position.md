# SANSA local ranks in Resolve

The [direct Resolve snapshot](../../../cts/sansa/v1/sansa-local-rank-resolve-cts.v1.snapshot-0.1.json)
qualifies the JavaScript direct Resolve profile with an ordered, bounded
namespace. Select the snapshot via `--manifest`. The runner calls
`resolveAddress` for every Resolve case in this profile. It covers text,
validated positional ASTs, ordinary rank-free calls, scope and budget
precedence, and denial at Query and Mutate ingress. Other hosts have their
own admission and qualification contracts.

A receipt sets `conformance.stable` only after the committed snapshot
bytes pass. Altered manifests can exercise the runner and report case
outcomes with `conformance.stable: false` and a null `snapshotId`.

```sh
node runners/run_sansa_local_positions.mjs \
  --manifest cts/sansa/v1/sansa-local-rank-resolve-cts.v1.snapshot-0.1.json \
  --specs-root ../aeonite-specs \
  --sansa-root ../sansa
```

## Historical development lane

This mutable target is experimental and excluded by default. It exercises
standalone opt-in Resolve against the unpublished
[owning proposal](https://github.com/aeonite-org/aeonite-specs/pull/84).
The manifest pins the proposal commit and source SHA-256. It separately
pins the merged JavaScript pilot and the SHA-256 inventory of its source
tree, package metadata and Workbench adapter. The runner verifies those
artifact bytes before importing the provider. The caller supplies source
trees archived or checked out at the recorded commits.

The cases cover canonical rank spelling, numeric ceilings, authored
filter order, text and AST resolution, repeated parent occurrences,
single-result and scanned member paths, explicit-index lookup parity,
recursive regrouping, original binding identity, capability and root order, cumulative limits,
cooperative cancellation, iterator cleanup, and legacy consumer denial.

## Fixture behavior

The generic namespace has a catalog with two product-bearing categories,
a category without matching products and a repeated parent handle. Two
named children share a name with distinct handles. Wide fixtures expose
32 or 96 direct children through a cooperative incremental cursor.
A named fault or capability setting changes the fixture locally. Each
case builds fresh bindings, counters and options.

Expected binding IDs refer to original host objects. The adapter maps
returned handles by identity and compares their canonical addresses in
order. An AST case sends an actual caller object through the public
entry point, including explicitly requested mutations or accessors.
Denied legacy Resolve, Query and Mutate cases invoke their owning public
entry points. Query and Mutate have no admitted positional execution
path in this lane.

Call witnesses count root and capability acquisition, ordinary and
positional child views, member callbacks, iterator offers and value
access, early closes, property capability and metadata callbacks, and
caller AST accessors. Each present expected field is checked. Named
counters and diagnostic details may be asserted partially. Failure cases
require a diagnostic code. Arrays, including bindings and addresses,
are compared in full and in order. Resolve cases require both result
witnesses. Query and Mutate denial cases check the empty results or
absence of a plan. A missing observation or unsupported expected field
fails the case.

## Explicit execution

Use Node 20 or later and the source trees pinned by the
[development manifest](../../../cts/sansa/v1/sansa-local-position-resolve-cts.v1.next.json).

```sh
node runners/run_sansa_local_positions.mjs \
  --specs-root ../aeonite-specs \
  --sansa-root ../sansa
```

An executed suite prints a JSON receipt with its manifest SHA-256, the
manifest selection, and both pinned revisions. Failed cases exit nonzero.
Invalid input or artifact pins fail before suite execution and report on
standard error. To verify assertion sensitivity, run the optional Node
tests against the same source trees.

```sh
SANSA_POSITION_SPECS_ROOT=../aeonite-specs \
SANSA_POSITION_PROVIDER_ROOT=../sansa \
node --test runners/test_sansa_local_positions.mjs
```

The positive control executes the committed lane. Negative controls
change individual expectations, remove required assertions, reverse
adjacent filters or substitute the exact rank-free mutation target.
Those controls require a nonzero runner exit and exactly one failed case.
Separate checks reject non-boolean parser outcomes and invalid pins, and
identify a successful alternate manifest in its receipt.

These results cover the pinned standalone JavaScript implementation.
Released conformance, production AEON host admission, Rust, Python and
WASM ports, and the separate latency and retained-memory gates remain
open.
