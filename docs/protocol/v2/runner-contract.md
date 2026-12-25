# Header and prose development targets · cts.protocol.v2

These four opt-in targets exercise the first observable differences in
[AEON 1.0 at the merged specifications](https://github.com/aeonite-org/aeonite-specs/tree/6ff3df3916ccb33beb8ad2a57982e69283674c77).
The protocol major changes because v1 permits lossy canonical comparison
and ignores some response fields. Existing v1 manifests, including other
development targets, retain their own rules. Selecting a v2 lane requires
every case in that lane. This first set checks the harness and a scalar
subset of the contracts. It does not qualify an entire implementation.

| Lane | Manifest | Required cases | Operations |
| --- | --- | ---: | --- |
| core | [Core](../../../cts/core/v1/core-header-prose-cts.v1.next.json) | 11 | inspect |
| annotations | [Annotations](../../../cts/annotations/v1/annotations-header-prose-cts.v1.next.json) | 2 | annotations |
| aes | [AES](../../../cts/aes/v1/aes-header-prose-cts.v1.next.json) | 7 | project-document, project-body, validate-aes |
| canonical | [Canonical](../../../cts/canonical/v1/canonical-header-prose-cts.v1.next.json) | 8 | canonicalize, reconstruct |

## Running

Use Python 3.10 or newer from the CTS root. Supply a checkout of the linked
specification revision. The runner verifies the bytes of all 13
[specification sources](spec-sources.json), the lock digest, target identity,
protocol, suite digest, counts, case IDs, input and expectation shapes.
The current targets permit no exclusions. The general repository validator
also checks the local artifacts without requiring a sibling checkout.

```sh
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
  "snapshot_id": "canonical-header-prose-next-cts-v1-snapshot-0.1",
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
- `events` is the ordered complete document array for `validate-aes` or
  `reconstruct`. No source text, spelling, provenance or fabricated spans
  accompany these records.

Use exactly one carrier. Source operations allow an optional external `mode`
of `transport`, `strict` or `custom`. There is no implicit external override.

## Diagnostics and inspection

Require arrays `errors` and `warnings` with `ok` true exactly when errors are
empty. Each diagnostic has exactly `stage`, `code`, `path` and `span`.
Report the first failure under the
[Core decision table](https://github.com/aeonite-org/aeonite-specs/blob/6ff3df3916ccb33beb8ad2a57982e69283674c77/sources/aeon/v1/AEON-v1-compliance.aeon#L249-L274).
Check input before syntax and structure, resolve the mode declaration before
presence checks, and check descriptor and family before value and capability.
Preserve the underlying code at the independent `claim` stage. Direct AES
errors use `aes`. Use the native path when available, the plane-relative path
for generic AES and null for an unaddressed error.

All source spans are zero-based half-open pairs in the original UTF-8 bytes,
including BOM and CRLF. Use scalar boundaries for valid input. The invalid
host-unit test alone uses UTF-16 unit offsets. Record-only diagnostics have
null spans. No source rewriting is permitted.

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
about header presence. The current scalar subset carries `kind` and string
`value` for String, Prose, Number, Symbolic and Separator literals.
Preserve either all three descriptor fields (`datatype`, `generics`,
`clarifiers`) or none. Standard shorthand intrinsically declares its type.
An expanded field constraint alone supplies no declaration.

`validate-aes` validates established records without AEON field checks and
returns the unchanged events on success. Reject non-fixed prose without
repair. In contrast, AEON projection constructs prose from decoded input.
Preserve ordinary backtick text verbatim.

**Canonical.** `canonicalize` operates on the source. `reconstruct` validates
generic AES then AEON on the complete records. Both require effective and
declared-mode conformance before emission. Return only `canonical_hex`,
lowercase hexadecimal of the complete UTF-8 output. No trimming, BOM
removal, newline conversion, repair or second rendering is allowed in the
adapter or comparator. Empty success requires `{"canonical_hex":""}`.
The [canonical cases](../../../cts/canonical/v1/suites/canonical-header-prose.json)
pair direct emission, replay and reconstruction with omitted declarations
and failures at the claim and field-family boundaries.
