# SANSA local positional Resolve development lane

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
single-result and scanned member paths, recursive regrouping, original
binding identity, capability and root order, cumulative limits,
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
access, early closes, scope and tag callbacks, and caller AST accessors.
Each present expected field is checked. Named counters and diagnostics
may be asserted partially. Arrays, including bindings and addresses,
are compared in full and in order. Resolve cases require both result
witnesses. A missing observation or unsupported expected field fails
the case.

## Explicit execution

Use Node 20 or later and the source trees pinned by the
[development manifest](../../../cts/sansa/v1/sansa-local-position-resolve-cts.v1.next.json).

```sh
node runners/run_sansa_local_positions.mjs \
  --specs-root ../aeonite-specs \
  --sansa-root ../sansa
```

The runner prints a JSON pass/fail receipt and exits nonzero for a failed
case or invalid pin. To verify assertion sensitivity, run the optional
Node tests against the same source trees.

```sh
SANSA_POSITION_SPECS_ROOT=../aeonite-specs \
SANSA_POSITION_PROVIDER_ROOT=../sansa \
node --test runners/test_sansa_local_positions.mjs
```

The positive control executes the unchanged lane. Eight negative
controls corrupt copies of a canonical rendering, binding list, address
list, diagnostic code, limit witness, callback count, expected field,
or required address witness. Each demands a nonzero runner exit and
exactly one failed case. The committed manifest stays untouched.

These results cover the pinned standalone JavaScript implementation.
Released conformance, production AEON host admission, Rust, Python and
WASM ports, and the separate latency and retained-memory gates remain
open.
