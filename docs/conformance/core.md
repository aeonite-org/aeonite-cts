# Successor Core selections

Both Core scopes use the same validity rules, including transport, strict,
custom, both external datatype policies in all three modes and the original
defaults on omission. Declaration presence follows the mode. Keep input
carriers, operation context, limits, ordering and isolation intact. The
[scope derivation](../../runners/conformance_core.py) reuses the
[pinned v2 inputs](../../cts/header-prose/snapshots/1/index.json) in their
manifest order.

| Source | Validation | Complete |
|---|---:|---:|
| Core, all operations | 1,291 decisions | 1,291 original observations |
| AES, document and body projection | 282 + 217 decisions | 282 + 217 projections |
| Compile limits | 6 decisions | 6 original observations |
| Processing boundaries | 196 probes | 196 probes |
| Total | 1,992 | 1,992 |

Complete preserves every original diagnostic and result. For example, the
142 Core body projections remain mandatory alongside the applicable AES
projection cases. AES record validation, partial streams, construction,
conversion and the AES source-span suite are outside this prerequisite.
Full AES retains all 815 cases. Inspect requires all five inspection and
eleven mode cases. The six decoded-scalar limit cases belong to Core.
Passing Core grants no separate AES, Inspect or resource-limits claim.

The reference wire uses the [v2 carrier and comparison rules](../protocol/v2/runner-contract.md).
For both new observations use the Core lane. Form the derived ID by joining
the operation, original lane and complete original case ID with hyphens.
Resolve the original case and suite using the pinned inventory for that
lane. Cases with identical source strings remain independently accountable.
An equivalent native harness may gather multiple observations together when
it preserves the selected interface, inputs, isolation and behavior.

## Effective validity and independent claim checks

Use `validate-decision` on the actual validity path. Supply the original
fixture unchanged except for the five Core `aeos-gate` inputs. For these add
`check_claim: true` to require effective validation and an independent check
of the declared mode under its default policy. The gate ends before schema
evaluation. Neither Core scope requires an AEOS schema validator. In the
absence of this flag assess effective validity alone. In particular,
`hp-core-failed-claim` accepts under external transport while
`hp-core-gate-strict` rejects the same input under independent verification.
An unsupported-version warning alone preserves validity.

Complete the request with `ok: true`, empty errors and warnings, and a
`result` containing exactly `{"valid":true}` or `{"valid":false}`. The
expected Boolean is the original operation's `ok` value. For framed input
return `{"frames":[...]}` with one Boolean per frame in order, each from
the corresponding `parse_ok`. Use the same framed reader with per-frame
state reset. Feed the exact chunks and host units supplied by each case.
Never substitute a repaired string for invalid bytes or host units.
A failure to complete, unsupported operation or harness error cannot
satisfy an expected rejection.

Validation requires all 1,796 decision checks. A complete implementation
can replay this decision subset on an additional fast path as supplementary
evidence. Doing so never replaces complete assessment or changes its count.

## Observing the logical processing boundary

Use `validate-boundary` with the original fixture for every resource refusal
across the three sources. Exercise the path being assessed. Observe the first
refusing control and the affected token or occurrence using instrumentation,
a guarded processing hook or equivalent evidence. Check that processing
stops before any step forbidden by that control. For example, an event
budget refusal must precede processing the excess key, path, metadata or
value, even when path depth would also fail. Physical lexer read-ahead
does not establish logical processing. A rejection Boolean, a location
copied from the expected fixture or a later diagnostic alone cannot show
that processing stopped at the required point.

Use the same successful envelope with exactly these result fields.

| Field | Observed value |
|---|---|
| `valid` | `false` |
| `limit` | Name of the first refusing control, including defaults |
| `at` | Original zero-based UTF-8 start of the affected occurrence or token, or null for whole-input size refusal before parsing |

The harness can identify the affected input position using a test hook.
The implementation need not produce a public span, path or diagnostic.
Use the occurrence start after layout for event, path depth and item
guards. For a token limit identify the whole authored token by its first
byte, including any delimiter or prose marker. This identifies the token
even when the check requires decoding the entire value. For path length
use the authored key or tag start, or the start of the indexed item.

For `a = { b = 1 }` with both `max_events` and `max_path_depth` set to one,
the required result is `{"valid":false,"limit":"max_events","at":6}`.
Report a failed check if any forbidden logical step occurred, even when
the same limit and location were eventually reported. Instrumentation
failure leaves assessment incomplete.
