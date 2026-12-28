# Header and prose development targets · cts.protocol.v2

For the separate C3 lanes, see the [downstream adapter contract](downstream.md).

These four opt-in targets exercise the header and prose changes in
[AEON 1.0 at the merged specifications](https://github.com/aeonite-org/aeonite-specs/tree/6ff3df3916ccb33beb8ad2a57982e69283674c77).
The protocol major changes because v1 permits lossy canonical comparison
and ignores some response fields. Existing v1 manifests, including other
development targets, retain their own rules. Selecting a v2 lane requires
every case in that lane. See the [fixture guide](fixtures.md) for the C2
matrix, development contract selections and limits of these observations.

| Lane | Manifest | Required cases | Operations |
| --- | --- | ---: | --- |
| core | [Core](../../../cts/core/v1/core-header-prose-cts.v1.next.json) | 276 | inspect, validate-core, source-spans, inspect-frames, aeos-gate |
| annotations | [Annotations](../../../cts/annotations/v1/annotations-header-prose-cts.v1.next.json) | 30 | annotations |
| aes | [AES](../../../cts/aes/v1/aes-header-prose-cts.v1.next.json) | 668 | project-document, project-body, validate-aes, validate-partial, construct-prose, convert-prose |
| canonical | [Canonical](../../../cts/canonical/v1/canonical-header-prose-cts.v1.next.json) | 759 | canonicalize, reconstruct |

## Running

Use Python 3.10 or newer from the CTS root. Supply a checkout of the linked
specification revision. The runner verifies the bytes of all 16
[specification sources](spec-sources.json), the lock digest, target identity,
protocol, suite digest, counts, case IDs, input and expectation shapes.
The current targets permit no exclusions. The general repository validator
also checks the local artifacts without requiring a sibling checkout.

```sh
python3 scripts/header_prose/generate.py
python3 runners/validate_cts_repo.py
python3 runners/run_header_prose.py --specs-root ../aeonite-specs --lane all --check
python3 -m unittest discover -s runners -p test_header_prose.py
python3 runners/run_header_prose.py --specs-root ../aeonite-specs --lane canonical --sut ./adapter
```

Use one lane name or explicitly select `all`. Artifact checking invokes no
adapter. The unit tests use mock responses, including deliberate errors.
For an implementation run put the adapter and its arguments last. Optional
`--cwd DIR` and repeatable `--env NAME=VALUE` configure the subprocess only.
Record the CTS commit, snapshot ID, specification revision, adapter build,
command and results together. These development targets can change between
commits.

## Invocation and wire contract

Run a fresh process per case. Send one UTF-8 JSON object on stdin then EOF.
Require one UTF-8 JSON object on stdout, with stderr reserved for logs.
The process must exit 0 for a completed exchange, even for rejected AEON.
Exit nonzero for an unsupported capability. A crash, timeout (30 seconds),
unsupported request, missing envelope field, malformed JSON or mismatched
response identity fails the run. The runner exits 2 for harness errors, 1
for completed comparisons with differences and 0 for a successful selected
action. A check-only exit 0 supplies no implementation evidence.

On POSIX the runner starts the adapter in its own session and stops its
process group on timeout or ordinary cancellation. Workers should remain
in that group. Detached workers and non-POSIX descendant cleanup are
outside this guarantee.

```json
{
  "protocol": "cts.protocol.v2",
  "lane": "canonical",
  "snapshot_id": "canonical-header-prose-next-cts-v1-snapshot-0.2",
  "specification_revision": "6ff3df3916ccb33beb8ad2a57982e69283674c77",
  "case_id": "hp-canonical-spacing",
  "operation": "canonicalize",
  "capability": "canonicalize.source",
  "fixture": {"source": "n=^1"}
}
```

```json
{
  "protocol": "cts.protocol.v2",
  "case_id": "hp-canonical-spacing",
  "capability": "canonicalize.source",
  "ok": true,
  "errors": [],
  "warnings": [],
  "result": {"canonical_hex": "6e203d205e310a"}
}
```

Each suite test supplies exactly `id`, `operation`, `input` and `expected`.
Send `input` unchanged as `fixture`. The capability is the operation, a dot
and the carrier name below. The adapter must actually exercise that interface.
Echo protocol, case ID and capability. The remaining four fields must match
`expected` recursively. Compare object keys without regard to order and
arrays in order with exact lengths. Preserve JSON types, missing versus null,
Unicode scalars and whitespace. Reject extra fields, duplicate keys, lone
surrogates and non-integer JSON numbers. Never compare only a subset.

## Input carriers

- `source` is scalar text, including any initial BOM and original line endings.
- `bytes_hex` is an even number of lowercase hex digits, including zero.
  Decode pairs to octets and submit them to the byte reader. Never decode
  to host text in the adapter. Malformed hex fails the harness. Malformed
  UTF-8 is valid fixture data and must reach the implementation.
- With `bytes_hex`, optional `chunk_ends` changes the capability suffix to
  `chunks`. Supply a nonempty list of strictly increasing integer offsets
  strictly inside the bytes. Feed each half-open slice from the preceding
  boundary, starting at zero, then the final suffix and EOF to the same
  incremental reader. Do not join slices, repair or reset between them.
- `utf16_units` is an array of integers from 0 to 65535 for Core inspection.
  Construct the exact host units, including isolated surrogates, through
  the native host API. Never replace an invalid unit or serialize it as text.
- `frames` is an ordered array of independent byte fixtures for `inspect-frames`.
  Share one framed reader in one invocation. End each frame, restart byte offsets
  at zero and reset BOM handling, discovery, mode and header state. Preserve
  chunks within each frame.
- `text` is decoded scalar text for `construct-prose`. It may contain controls.
- `events` is the ordered document array for `validate-aes`, `validate-partial`
  or `reconstruct`, or the single source event for `convert-prose`. No source
  spelling, provenance or fabricated spans accompany these records.

Use exactly one carrier. Source operations allow an optional external `mode`
of `transport`, `strict` or `custom`. There is no implicit external override.
For `validate-core` and `canonicalize`, apply `max_value_nesting_depth`
when supplied, including zero. The wrapper consumes no value depth.

## Diagnostics and inspection

Require arrays `errors` and `warnings` with `ok` true exactly when errors are
empty. Each diagnostic has exactly `stage`, `code`, `path` and `span`.
Report the first failure under the
[Core decision table](https://github.com/aeonite-org/aeonite-specs/blob/6ff3df3916ccb33beb8ad2a57982e69283674c77/sources/aeon/v1/AEON-v1-compliance.aeon#L249-L274).
Check input before syntax and structure, resolve the mode declaration before
presence checks, and check descriptor and family before value and capability.
Preserve the underlying code at the independent `claim` stage. Direct AES
errors use `aes`. For AEON source errors at stage `syntax`, always report
`path: null`. The span locates the malformed syntax, even when the reader
already knows the intended key or enclosing binding. A reader may retain
that context for its own diagnostics. For other stages use the native path
when available, the plane-relative path for generic AES and null for an
unaddressed error.

For `max_input_bytes`, compare the complete input's UTF-8 byte count with
the configured limit before parsing. Equality passes the size check. Report
`INPUT_SIZE_EXCEEDED` at stage `input` with both `path` and `span` null.
The limit applies to the whole input, even if the byte boundary falls
inside a multibyte scalar. Keep the original ranges for Unicode errors.

For `max_events`, reserve each native occurrence in source order before
processing its key, path, metadata or value. Count an owner before its
attributes and children. The header namespace wrapper consumes no event.
Report the first excess occurrence as `EVENT_COUNT_EXCEEDED` at `structure`
with a null path and a zero-width span at its first byte after layout,
comments and separators. Include the opening quote, node delimiter or
shorthand colon when it starts the occurrence. For `a = 1\nb = 2` with a
budget of one the span is `[6, 6]`. This logical boundary is independent
of lexer read-ahead. The event budget takes precedence over resource
checks on the excess occurrence, including its key length.

For `max_path_depth`, check the depth of a native occurrence immediately
after the event budget and before processing its key, selector or value.
The payload root has depth zero. The header namespace has depth one,
so a header field has depth two in either spelling. A member, attribute
entry or indexed item adds one step. Siblings share the same parent depth.
Report `MAX_PATH_DEPTH_EXCEEDED` at `structure` with a null path and a
zero-width byte span at the start of the first excess occurrence, using
the same start as the event budget. For `a = { b = 1 }` with a limit of
one, the span is `[6, 6]`. This rule concerns occurrence paths. Reference
targets are measured separately.

For `max_string_codepoints`, count Unicode code points in the decoded
value of each string or symbol and in the normalised value of each prose
literal. This includes string clarifiers on any datatype descriptor,
including generic arguments. The maximum is inclusive. Report
`MAX_STRING_CODEPOINTS_EXCEEDED` at `structure` with a null path and the
half-open UTF-8 byte span of the entire authored literal, including both
delimiters and any prose marker. For `a = "xy"` with a maximum of one,
the span is `[4, 8]`. Escape spelling and source indentation affect the
span even when decoding or prose normalisation removes them from the count.
Quoted keys are subject to the separate key segment limit.

For `max_key_segment_codepoints`, count Unicode code points in each decoded
member key, attribute key or node tag. This includes header fields and
tags in indexed positions. The header namespace wrapper consumes no key
budget. Equality passes. Report `MAX_KEY_SEGMENT_CODEPOINTS_EXCEEDED` at
`structure` with a null path and the half-open UTF-8 byte span of the
complete authored key or tag token. Include the original quotes and
escapes. Exclude the shorthand colon, angle brackets, datatype and other
metadata. For `a = { xy = 1 }` with a maximum of one, the span is
`[6, 8]`. For `a = { "xy" = 1 }` it is `[6, 10]`. Check the event and
path-depth budgets before examining the key.

For `max_list_items` and `max_tuple_items`, count direct items separately
in each list or tuple. An empty container fits a zero limit. A trailing
comma adds no item. Neither limit applies to the children of a node.
After the event and path-depth checks, reject the first excess item before
processing its metadata or value. Report `MAX_LIST_ITEMS_EXCEEDED` or
`MAX_TUPLE_ITEMS_EXCEEDED` at `structure` with a null path and a zero-width
UTF-8 byte span at the first byte of the item after layout, comments and
separators. Include any leading metadata in the item start. For a limit of
one, both `a = [1, 2]` and `a = (1, 2)` fail at `[8, 8]`. This check takes
precedence over syntax errors inside the excess item, such as the missing
value in `a = [1, { b = }]`. End of input after a comma does not begin an
item and leaves the missing closing delimiter as a syntax error.

For `max_path_characters`, count Unicode code points in the rendered
native occurrence path, including the root, namespace, punctuation, quotes,
escapes and indices. Equality passes. After the event, depth and applicable
key or item checks, reject the first over-limit path before processing the
value. Report `MAX_PATH_CHARACTERS_EXCEEDED` at `structure` with a null path.
For a named member or attribute, span the entire authored key or tag token.
For an indexed item, including a node child, report a zero-width span at
the first byte of the item after layout, comments and separators.

For example, `a = { "b" = 1 }` renders the member path as `$.a.b` (five
characters). A limit of four gives the UTF-8 byte span `[6, 9]`, including
the source quotes. In `a = [1]`, the path `$.a[0]` has six characters.
A limit of five gives `[5, 5]` because the index is implicit. Reference
targets are measured separately.

For `max_numeric_literal_characters`, count the original spelling of each
`NumberLiteral` before numeric normalisation. Include any sign, decimal
point, exponent marker, exponent sign and digit separators. The same
limit applies separately to each numeric clarifier on a datatype, including
descriptors nested within generic arguments. Quoted clarifiers use the
string limit. Equality passes. Report `MAX_NUMERIC_LITERAL_CHARACTERS_EXCEEDED`
at `structure` with a null path and the complete half-open UTF-8 byte span
of the numeric token. For `a = 1234` with a limit of three the span is
`[4, 8]`. For `a:sku[1234] = 1` it is `[6, 10]`.

For `max_structured_comment_characters`, count Unicode code points in
each structured comment payload independently, including `//!` host
lines. Exclude delimiters and the LF or CRLF ending a line comment.
Count payload whitespace, including a bare CR and both code points
of any CRLF inside a block. Plain comments and the shebang are exempt.
Equality passes. Report `MAX_STRUCTURED_COMMENT_CHARACTERS_EXCEEDED`
at `structure` with a null path and the complete half-open UTF-8 byte
span of the first offending comment, including delimiters and excluding
the line ending. With a limit of two, `//@abc` spans `[0, 6]` and
`/@abc@/` spans `[0, 7]` at the start of a document.

Report `GENERIC_DEPTH_EXCEEDED`, `GENERIC_ARGUMENTS_EXCEEDED` and
`DATATYPE_COMPONENTS_EXCEEDED` at stage `structure` with a null path.
Generic depth counts argument lists along the deepest branch. A scalar
has depth zero. The outer list is at depth one and each nested list adds
one level. The default maximum of two accepts `list<list<int>>`. A zero
maximum prohibits every argument list. Clarifiers contribute no depth.
The same measurement applies to AES, Telex and Film. Span the opening `<` of the first argument
list beyond the configured depth. Sibling arguments share a depth.

For an AEON datatype clarifier list, count each valid string or number in
source order, including duplicates. Report the first value beyond the
configured limit immediately as `CLARIFIER_VALUES_EXCEEDED` at stage
`structure` with `path: null`. Span the entire excess value, including
string delimiters. An invalid entry at that position still fails syntax.
A later malformed entry cannot supersede an earlier excess value.

Report `ATTRIBUTE_DEPTH_EXCEEDED` at stage `structure` for both nested
attribute heads and address traversal. For a declaration, span the first
excess `@` with a null path. For a clone or pointer, span the whole
reference including its operator and report the native path of the
occurrence. Check selector depth before resolving the target.

All source spans are zero-based half-open pairs in the original UTF-8 bytes,
including BOM and CRLF. Use scalar boundaries for valid input. The invalid
host-unit test alone uses UTF-16 unit offsets. Record-only diagnostics have
null spans. No source rewriting is permitted.

For a malformed literal, span the entire attempted literal, including its
prefix. For example, in `e = &QmF.zZTY0IQ==,` the encoding error spans
`[4,18)`. The dot is part of the invalid candidate and the comma is a
structural boundary. An unexpected structural token itself spans only that
token, as with the closing brace of `:aeon = {}`.

A block comment ends at its first matching closer. Outside an open comment,
tokenize normally. For example, after `b=2` the unexpected token in `?/`
is `?` alone. A top-level slash ends a SANSA address. Slashes inside quoted
selectors remain part of the key.

For AEON clone and pointer references, allow layout after `~` or `~>`
before the first address token. Inside the address require adjacent tokens
throughout, including the root, member separators, `.@.`, keys and indices.
Reject an internal gap at `syntax` with `SYNTAX_ERROR` and a null path.
Span the intervening layout, including comments and both bytes of CRLF.
Whitespace inside a quoted key belongs to the key. A newline after a
complete reference can separate a following value in a container.

For an unterminated symbol or single- or double-quoted string, start at the
opening delimiter and stop immediately before the first raw CR or LF, or
at end of input. Exclude both bytes of CRLF. For example, the span of the
unterminated symbol in `stage = |first` is `[8,14)` whether the source ends
there or continues with a raw line break. Escaped newlines remain payload.
Backtick strings and prose allow physical line breaks.

For a malformed datetime, start at the date even when the date alone would
be valid. Include lowercase markers and invalid WTC context punctuation in
the attempted literal. Stop before layout whitespace, a comma, a closing
bracket, parenthesis or brace, or the end of input. Before a WTC context
the slash can start a comment. Within the context it is part of the payload.

Core `inspect` returns a result even on rejection. See the
[inspection examples](../../../cts/core/v1/suites/core-header-prose.json).

- `parse_ok` reports effective Core success. Keep `format_id` (exact discovery
  identifier or null) separate from validity, version and support. Discovery
  neither routes the test nor emits an annotation. `header_present` is boolean
  or null when a complete determination was unavailable.
- Preserve `declared_mode` or null. Resolve `effective_mode` and `mode_source`
  by external override, then declaration, then default transport. Both are
  null if unresolved.
- `version` is the exact valid payload without the caret or null.
  `version_support` distinguishes `undiscovered`, `absent`, `invalid`,
  `supported` and `unsupported`. This inspection policy supports exactly
  `1.0` and continues with an `UNSUPPORTED_VERSION` capability warning for
  other well-formed versions. Continuing does not certify those versions.
- `claim` is `absent`, `unchecked` if blocked, `verified` or `failed`.
  Inspect the original independently under the declared mode. Only failure
  supplies a non-null `claim_error`. A successful effective inspection can
  report a failed claim without promoting it to a parse error.
- `bindings` is the authored-order native scalar stream or empty on failure.
  Use `path` with the native header selector `$.<"aeon">`, and the scalar
  fields below plus `binding_span` and `literal_span`. Include the shorthand
  colon and prose marker in their respective spans.
- For `HexLiteral`, establish the lowercase payload at parse time. Remove
  the sigil and visual underscores, retaining every leading zero. Native
  inspection and portable AES expose that value. Preserve the authored
  token in `raw` for source operations such as case-preserving JSON
  finalization. For example, `#00_Ff_0A` yields `00ff0a` in both event streams.

`validate-core` checks effective Core acceptance, including references and
limits. `aeos-gate` applies the default pre-schema conformance gate, which
also checks the declared mode independently. This operation ends before
schema evaluation. Both return `{"valid":true}` on success and null on
failure. Use `policy` for custom datatype denial in every effective mode.
An explicit `datatype_policy` selects `reserved_only` or `allow_custom`
without changing presence requirements. Declared toggle aliases follow
that policy. A reserved descriptor still requires a compatible literal.
Check any authored mode claim with its own default policy at the gate.

The proposed presence controls classify each occurrence once. Use `nodes`
for every node declaration, `named` for other keyed bindings and `anonymous`
for other positional values. The three mode presets leave `nodes` optional.
These controls describe the proposed presets and add no runner input fields.

Node tags still supply keys in named scopes and retain their tags in indexed
scopes, where the index supplies the address. In `<book(<chapter>)>`, both
`$.book` and `$.book[0]` follow `nodes`. When required, both need explicit
inline datatypes, as in `<book:node(<chapter:node>)>`. The delimiters establish
the node kind. Preserve an omitted datatype as omitted. Apply the controls
independently to each attribute and child.

Under the proposed presets, the effective datatype policy also governs
custom node datatypes in every position. With strict presence requirements,
`allow_custom` admits `<chapter:page>` and `reserved_only` rejects it with
`CUSTOM_DATATYPE_NOT_ALLOWED`. Apply no additional strict-mode restriction
on the node head. Both policies reject `<chapter:string>` because the
reserved datatype is incompatible with the node literal.

Apply the proposed datatype policy recursively to every descriptor, including
each generic argument. Under the strict preset, `a:list<string> = []` passes.
Both `b:list<page> = []` and `c:list<list<page>> = []` fail with
`CUSTOM_DATATYPE_NOT_ALLOWED` at `page`, even with no elements to validate.
An explicit `allow_custom` permits all three descriptors. A generic argument
does not declare a datatype on any element.

Core preserves admissible generic descriptors on node heads. The selected
profile determines which generic forms it admits. With `allow_custom`, Core
accepts `<chapter:page<string>>` and `<chapter:node<string>>`. GP permits
generic arguments on a node head only for `node`, so it rejects the former
and admits the latter. The argument of `node<T>` describes the direct child
domain. Core does not validate children against that claim.

Classify attribute entries independently of their owners. An ordinary keyed
entry (including an empty quoted key) follows `named`. A node in an attribute
block follows `nodes` even though its tag is the key. An attribute block does not name
an anonymous element, and an empty block introduces no entries. For example,
in `prices:list = [@{currency:string = "EUR"} = 10]`, `$.prices[0]` is
anonymous and `$.prices[0].@.currency` is named. Ordered elements inside
an attribute value follow the same positional rules as elsewhere.

An object in an anonymous position remains anonymous, even when empty.
Classify each keyed member as named. In `users:list<object> = [{name:string = "Ada"}]`,
`$.users[0]` has kind `ObjectNode` and no declared datatype. Neither the
braces nor the list's generic argument declares a datatype on that occurrence.
Only an explicit element declaration such as `:object = {name:string = "Ada"}`
satisfies a requirement for a datatype on the object itself. Check the
member `$.users[0].name` independently.

Apply these rules recursively at every depth. Each list or tuple element
is a separate occurrence, even when it is an empty container. In
`matrix:list = [:list = [1, 2], :list = []]`, both rows declare `list`.
Neither number has a declaration. Where anonymous declarations are required,
write the first row as `:list = [:number = 1, :number = 2]`. An enclosing
datatype or generic argument cannot supply a missing declaration.

`source-spans` returns `wrapper_span` and ordered `bindings` with `path`,
`binding_span` and `literal_span`. Give the expanded namespace its authored
span. Shorthand has a null wrapper span. `inspect-frames` returns `frames`
with one successful inspection result per supplied frame in order. The
current frame sequences contain no warnings or failures. Both
`inspect-frames` and `construct-prose` require successful expectations.
Neither carrier provides a top-level source span for diagnostics.

## Annotation, AES and canonical results

These operations require null `result` on any rejection. Never emit a prefix,
empty success object or partial stream on a failure.

**Annotations.** Collect `annotations` in source order. Each record has
direct `kind`, `form`, verbatim `raw`, byte `span` and `target` with
`kind: "path"` and the native `path` for this subset. Distinguish attachment
to the expanded wrapper from attachment to its shorthand member.

**AES.** Return `events` in exact order. Use `aeon.document.v1` for
`project-document` with all `header` records before `path` records and no
root sentinel. Each record has just one plane-relative address. For
`project-body` return only body records. An empty body gives no information
about header presence. The observed scalar kinds are String, Prose, Number,
Symbolic and Separator literals, with string `value`. A clone or pointer
carries its target path in `value`. Objects, lists, tuples and nodes omit
`value`. Use a single `NodeLiteral` with decoded `tag` and direct children
under the tagged-node revision. Preserve `identity` when present.
Preserve either all three descriptor fields (`datatype`, `generics`,
`clarifiers`) or none. Standard shorthand intrinsically declares its type.
An expanded field constraint alone supplies no declaration.

For projection from AEON source, retain the caller's effective
`max_generic_depth`, `max_generic_arguments`, `max_clarifier_values` and
`max_datatype_components` throughout the operation, including header and
attribute descriptors. Preserve ordered clarifiers and generic arguments.
Do not serialize those controls into AES. Independent readers apply their
own limits.

`validate-aes` validates established records without AEON field checks and
returns the unchanged events on success. Reject non-fixed prose without
repair. `validate-partial` selects `aes.partial.v1` for the body. The
document header plane still requires complete ancestry. For both operations
the adapter must also reject a mutation of its input records, even on failure.
Return a nonzero process status if the implementation mutates them.

`construct-prose` invokes direct construction on `text`. `convert-prose`
explicitly converts one untyped `StringLiteral`. Both operations return one
untyped `ProseLiteral` at `$.p` in `events`. The adapter supplies the path
for a standalone constructor. Apply no adapter-side normalisation. Source
projection constructs prose after AEON escape decoding and preserves ordinary
backtick text verbatim.

**Canonical.** `canonicalize` operates on the source. `reconstruct` validates
generic AES then AEON on the complete records. Both require effective and
declared-mode conformance before emission. Return only `canonical_hex`,
lowercase hexadecimal of the complete UTF-8 output. No trimming, BOM
removal, newline conversion, repair or second rendering is allowed in the
adapter or comparator. Empty success requires `{"canonical_hex":""}`.
The [canonical cases](../../../cts/canonical/v1/suites/canonical-header-prose.json)
pair direct emission, replay and reconstruction with omitted declarations
and failures at the claim and field-family boundaries.
