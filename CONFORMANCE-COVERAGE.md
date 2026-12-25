# Conformance Coverage

This document exists to prevent conformance drift.

`aeonite-cts` is intentionally curated, but it must not become a thin sample set that allows implementations to diverge on backbone behavior.

The rule is:

- public CTS suites should stay deliberate and normative
- backbone behavior families must still be covered strongly enough to prevent drift
- broader implementation stress corpora remain feeder surfaces for future CTS promotion

## Backbone rule

The following surfaces are treated as anti-drift backbone behavior families for AEON v1:

- canonical rendering and node normalization
- fail-closed parsing and deterministic rejection behavior
- addressing and reference-path semantics
- quoted-key and traversal disambiguation
- ordinary empty property keys, decoded-key uniqueness, empty member/attribute
  path preservation and root distinction (development coverage; see
  [empty-key candidate](docs/conformance/empty-keys-candidate.md))
- attribute traversal and attribute-depth semantics
- annotation attachment and slash-channel binding
- structural identity preservation, validity, and document-wide uniqueness
- strict typed literal acceptance boundaries
- strict typed literal rejection boundaries
- separator/path literal handling
- datatype-to-literal validation behavior
- consumer-selected Aeonic resource-limit boundaries
- clone finalization and transport framing limit boundaries
- shared value equality, ordering, and concrete-value semantics

These behavior families must not be allowed to drift across implementations.

## Coverage status

The status labels used here are:

- `baseline`: there is already enough CTS surface to make drift visible
- `partial`: some critical behavior is covered, but the family still needs expansion
- `incomplete`: the family is known but not yet covered strongly enough

## Coverage map

| behavior family | status | current CTS owner | current coverage notes | source feeder |
| --- | --- | --- | --- | --- |
| AEON 1.0 header and prose development targets | partial | [Protocol v2 and manifests](docs/protocol/v2/runner-contract.md) | 1,733 [opt-in cases](docs/protocol/v2/fixtures.md) covering root syntax, mode claims, original spans, discovery, framed byte input, both AES planes, prose construction and exact canonical bytes. Downstream carriers and implementation qualification remain separate. | [Core and AES examples at the pinned revision](https://github.com/aeonite-org/aeonite-specs/tree/6ff3df3916ccb33beb8ad2a57982e69283674c77/sources) |
| Header and prose downstream targets | development | [C3 index](cts/header-prose/downstream/downstream.v1.next.json) | 748 required cases across 19 explicitly selected lanes. Runtime qualification pending. | [Adapter contract and requirement mapping](docs/protocol/v2/downstream.md) |
| canonical rendering and node normalization | baseline | `cts/canonical/v1/canonical-cts.v1.snapshot-0.4.json`, `cts/canonical/v1/suites/01-baseline.json` through `cts/canonical/v1/suites/10-next-type-only-generics.json` | immutable 197-vector target with reference-safe smallest-eligible-key ordering, authored Core reference validation, fixed points, exact numeric clarifiers and type-only generics, retaining literal-family, symbolic, temporal and trimtick coverage; historical targets remain unchanged | `Aeon/cts/canonical`, `Aeon/stress-tests/canonical/*`, `Aeon/stress-tests/canonical-corpus/*` |
| fail-closed parsing and deterministic rejection behavior | baseline | `cts/core/v1/suites/04-fail-closed-semantics.json`, `cts/core/v1/suites/05-promoted-edge-rejections.json` | baseline fail-closed semantics plus deterministic syntax, cross-delimiter escape, surrogate, and ordinary quoted-newline rejection cases | `Aeon/cts/core`, `Aeon/stress-tests/edge/*` |
| addressing and reference-path semantics | baseline | `cts/core/v1/suites/02-addressing-and-syntax.json`, `cts/core/v1/suites/03-attributes-and-references.json`, `cts/core/v1/suites/06-promoted-domain-fixtures.json`, `cts/core/v1/suites/07-promoted-snippet-transport.json` | baseline addressing plus promoted nested path, quoted-key, and reference rejection cases | `Aeon/cts/core`, `Aeon/stress-tests/domain/addressing/*`, `Aeon/stress-tests/snippets/*` |
| quoted-key and traversal disambiguation | baseline | `cts/core/v1/suites/06-promoted-domain-fixtures.json`, `cts/core/v1/suites/07-promoted-snippet-transport.json` | explicitly covers quoted-key single-segment semantics and quoted traversal behavior | `Aeon/stress-tests/domain/addressing/*`, `Aeon/stress-tests/snippets/*` |
| attribute traversal and attribute-depth semantics | partial | `cts/core/v1/suites/03-attributes-and-references.json`, `cts/core/v1/suites/06-promoted-domain-fixtures.json`, `cts/core/v1/suites/07-promoted-snippet-transport.json` | covers attribute selectors, quoted attribute segments, and max-depth rejection, but could use broader normative coverage | `Aeon/cts/core`, `Aeon/stress-tests/domain/addressing/*`, `Aeon/stress-tests/snippets/*` |
| annotation attachment and slash-channel binding | baseline | `cts/annotations/v1/annotation-stream-cts.v1.json` | baseline annotation stream lane plus promoted slash-channel structured binding case | `Aeon/cts/annotations`, `Aeon/stress-tests/domain/comments/*` |
| six direct annotation kinds | development | `cts/annotations/v1/annotation-stream-cts.v1.next.json` | line and block markers, opaque payloads, native header paths, source order and attachment, omitted `subtype` | `Aeon/implementations/typescript/tools/annotation-cts-runner` |
| portable AES v1 event and profile validation | baseline | `cts/aes/v1/aes-events-cts.v1.snapshot-0.1.json`, `cts/aes/v1/suites/01-event-and-profile-validation.json` | immutable 38-vector transport-neutral target covering record shape, complete/partial profiles, flat ancestry, nodes, attributes, identity, references, provenance/spans, header projection, WTC preservation, extensions, and semantic diagnostics; JavaScript and Rust pass independently | AltoPelago AES v1 conformance candidate |
| Telex v1 syntax, canonicalization, and format limits | baseline | `cts/telex/v1/telex-cts.v1.snapshot-0.1.json`, `cts/telex/v1/suites/01-syntax-and-canonicalization.json`, `cts/telex/v1/suites/02-resource-limits.json` | immutable 50-vector encoding target covering framing, escaping, field order, canonical bytes, compact datatype expansion, order preservation, and inclusive format-limit boundaries; JavaScript and Rust pass independently | AltoPelago Telex v1 conformance candidate |
| Film v1 binary framing, records, transcoding, and format limits | baseline | `cts/film/v1/film-cts.v1.snapshot-0.2.json`, `cts/film/v1/suites/01-framing-and-canonicalization.json` through `cts/film/v1/suites/04-symbolic-literal-kind.json` | immutable 73-vector reader target covering binary framing, canonical encodings, all 24 assigned portable kinds including `SymbolicLiteral`, Telex equivalence, syntax diagnostics, truncation, and inclusive resource-limit boundaries; the historical 0.1 snapshot remains unchanged; durable writer enablement remains deferred | AltoPelago Film v1 conformance candidate |
| AEON-to-portable-AES projection | baseline | `cts/aes/v1/aes-cts.v1.snapshot-0.3.json`, `cts/aes/v1/suites/01-baseline.json` through `cts/aes/v1/suites/08-portable-value-payloads.json` | immutable, hash-pinned 82-vector source-projection target covering every scalar representation kind and canonical string payload, source-spelling normalization, distinct clone/pointer references, indexed order, flat attributes, node expansion, all four structural-identity locations, exact-source UTF-8 provenance spans, and explicit structured/shorthand/empty header planes with fail-closed conflict, default body-only behavior, and quoted `aeon:*` payload disambiguation; passes in TypeScript, Rust, Python, and PHP | AEON implementation AES projection suites |
| structural identity preservation, validity, and document-wide uniqueness | baseline | `cts/core/v1/suites/15-structural-identity.json` | covers named bindings, anonymous container heads, portable identifier syntax, duplicate rejection, and rejection on attribute-entry and literal node heads | `roadmap/aeon/proposals/archive/0007-structural-identity.md`, implementation parser and canonicalization suites |
| strict typed literal acceptance boundaries | baseline | `cts/core/v1/suites/08-promoted-strict-literals.json`, `cts/core/v1/suites/09-promoted-separator-literals.json`, `cts/core/v1/suites/10-promoted-numeric-and-encoding-literals.json`, `cts/core/v1/suites/25-next-base64url-validation.json` | covers representative accepted strict literals across temporal, separator, numeric, radix, and encoding families, including decodable padded and unpadded Base64URL | `Aeon/stress-tests/snippets/positive-strict.aeon-cases` |
| strict typed literal rejection boundaries | baseline | `cts/core/v1/suites/08-promoted-strict-literals.json`, `cts/core/v1/suites/09-promoted-separator-literals.json`, `cts/core/v1/suites/10-promoted-numeric-and-encoding-literals.json`, `cts/core/v1/suites/25-next-base64url-validation.json` | covers representative rejection boundaries across temporal, separator, numeric, encoding, datatype mismatch, Base64URL length/padding/tail-bit validity, and the retired `zrut` datatype name | `Aeon/stress-tests/snippets/negative-strict.aeon-cases` |
| separator/path literal handling | baseline | `cts/core/v1/suites/09-promoted-separator-literals.json` | includes rooted path, URL-like, nested-list/object, lexical reject, and datatype mismatch behavior | `Aeon/stress-tests/snippets/positive-strict.aeon-cases`, `Aeon/stress-tests/snippets/negative-strict.aeon-cases` |
| trimtick syntax and gutter normalization | experimental | `cts/core/v1/suites/23-next-trimtick-gutters.json`, `cts/aes/v1/suites/10-trimtick-gutters.json` | covers the single-marker grammar, rejection of repeated markers, exact space and tab gutters, valid mixed indentation, inline zero-depth behavior, and normalized AES string payloads | AEON trimtick-gutter-normalization proposal and implementation unit suites |
| symbolic literal syntax, projection, canonicalization, and JSON compatibility | baseline | `cts/core/v1/core-cts.v1.snapshot-0.4.json`, `cts/aes/v1/aes-cts.v1.snapshot-0.4.json`, `cts/canonical/v1/canonical-cts.v1.snapshot-0.4.json`, `cts/finalize/v1/suites/04-symbolic-literals.json` | covers nonempty pipe syntax, escaped pipes and spaces, transport inference, reserved and custom datatype behavior, string mismatch rejection, decoded `SymbolicLiteral` AES payloads, canonical top-level/nested/control escaping, and strict-error versus transport-warning lossy JSON materialization | AEON symbolic-literals proposal and implementation unit suites |
| datatype-to-literal validation behavior | baseline | `cts/core/v1/suites/08-promoted-strict-literals.json`, `cts/core/v1/suites/09-promoted-separator-literals.json`, `cts/core/v1/suites/10-promoted-numeric-and-encoding-literals.json`, `cts/core/v1/suites/25-next-base64url-validation.json` | covers datatype/literal mismatch behavior for number, sep, base64, and hex classes, including the distinction between validated `base64` and opaque `encoding`/`inline`/`embed` | `Aeon/cts/core`, `Aeon/stress-tests/snippets/negative-strict.aeon-cases` |
| JSON output compatibility severity | experimental | `cts/finalize/v1/finalize-json-cts.v1.next.json`, `cts/finalize-map/v1/finalize-map-cts.v1.next.json` | preserves strict JSON fail-closed behavior for non-representable values, checks transport-mode warning severity for Infinity, NaN, reasoned nulls, and unsafe numbers, and verifies that map finalization does not apply JSON compatibility diagnostics | AEON finalizer unit suites and playground diagnostics |
| consumer-selected Aeonic resource-limit boundaries | baseline | `cts/core/v1/core-cts.v1.snapshot-0.3.json`, `cts/core/v1/suites/16-aeonic-limit-boundaries.json`, `cts/core/v1/suites/17-next-limit-semantics.json` | immutable, hash-pinned Core 0.3 target covers at-limit acceptance and one-over rejection for all 16 AEON parsing/compilation counters and replaces four superseded 0.2 expectations; the 271-vector target passes in TypeScript, Rust, Python, and PHP | AltoPelago AES limits contract and four implementation suites |
| clone finalization and transport framing limit boundaries | experimental | `cts/finalize/v1/finalize-limits-cts.v1.next.json`, `cts/transport/v1/transport-limits-cts.v1.next.json` | covers inclusive reference-depth and cumulative materialized-weight limits across TypeScript, Rust, and Python; covers frame encode/decode, buffer, and header byte limits for the current TypeScript framing implementation | AltoPelago AES limits contract and implementation finalization/transport suites |
| custom-mode typed literal acceptance and fail-closed boundaries | baseline | `cts/core/v1/suites/01-baseline.json`, `cts/core/v1/suites/11-promoted-custom-literals.json`, `cts/core/v1/suites/12-promoted-custom-rejections.json` | baseline custom-datatype policy plus promoted custom-mode value-family acceptance, untyped fail-closed behavior, and reserved-datatype mismatch checks | `Aeon/stress-tests/snippets/positive-custom.aeon-cases`, `Aeon/stress-tests/snippets/negative-custom.aeon-cases` |
| shared value equality, ordering, concrete-value, and explicit radix semantics | scaffold | `cts/value-semantics/v1/value-semantics-cts.v1.next.json`, `cts/value-semantics/v1/suites/01-minimum-consumer-contract.json` through `cts/value-semantics/v1/suites/04-radix-fractional-scale.json` | covers minimum-profile equality and ordering, NaN fail-closed behavior, infinity numeric-bound behavior, concrete value predicate classification, portable default/codepoint profile selection, exact same-base radix behavior, exact rational comparison across independently resolved bases, and representation-preserving fractional scale | `aeonite-specs/aes/v1/aeonic-semantic-language-v1#radix-numeric-profiles` |
| AEOS-specific conformance behavior | partial | `cts/aeos/v1/aeos-validator-cts.v1.json`, `cts/aeos/v1/suites/00-envelope.json` through `cts/aeos/v1/suites/16-reference-forms.json` | AEOS already has a meaningful validator-oriented CTS surface covering envelope, schema rules, presence, types, reference-form constraints, guarantees, indexed-path validation, separator policy, and structural container items; what is still missing is the same explicit anti-drift coverage review that core now has | `Aeon/cts/aeos`, future AEOS-specific stress surfaces |

## Civil-date temporal operations

The mutable `cts/aeonic-temporal-civil-date/v1/aeonic-temporal-civil-date-cts.v1.next.json`
target covers independent complete relation/calendar capabilities under an
explicit ISO civil-date profile. Its 181 operation cases, two actual-result
chains and bounded relation laws cover canonical nonempty ranges, exact
materialization, clamping history, whole-set chronology, five-way relations,
deterministic diagnostics and portable calendar-work limits. Source/schema,
binding, helper and suite bytes are pinned. Artifact-only validation and replay
checker controls do not establish temporal SUT conformance, native capacity or
an immutable snapshot. See the [lane contract](docs/protocol/v1/lane-aeonic-temporal-civil-date.md).

## Experimental type-only generic arguments

The Core next target also adds 32 binding-side `node<T>` scope vectors in
`28-next-node-binding-generics.json`. Reserved non-`node` arguments remain
invalid when decorated with clarifiers, used on metadata or anonymous items,
or applied to reference values. Custom/domain arguments, `node<node>`, and
node-head child-content claims remain accepted. This covers an existing Core
rule; it does not extend the language or change released snapshot assets.

The Core and both canonical next manifests include shared type-only generic
coverage: 29 Core cases and 31 canonical cases. They reject bare literal
arguments in binding, metadata, anonymous-item, node-head, and header positions;
accept recursive type descriptors with numeric clarifiers; and require exact
numeric normalization and canonical fixed points.

The separate AES events, Telex, and Film next manifests add 10, 14, and 28
cases respectively. These cover logical tagged-literal rejection, nested
descriptors, text parsing, Film decoding and encoding, exact clarifier strings,
transcoding, every optional Film record field, and retained datatype resource
boundaries. Film's historical numeric-generic framing remains physically
recognizable, but completed-stream AES validation must reject it; no accepted
transport-only generic feature is introduced.

The prepared immutable `aes-events-cts-v1-snapshot-0.2` (48 vectors),
`telex-cts-v1-snapshot-0.2` (61), and `film-cts-v1-snapshot-0.3` (92) promote
the transport portion of this coverage. These new manifests pin every suite
hash and exclude superseded numeric-generic vectors only within their own
targets. Historical snapshots, suites, and hashes remain unchanged. Existing
published codecs do not acquire a claim automatically; adopters must pass and
declare the new targets. No canonical reference-ordering promotion or Film
generic-depth semantic change is included.

## Reference safe canonical ordering

The separate `cts/canonical/v1/canonical-reference-ordering-cts.v1.next.json`
manifest adds 46 exact canonical-output scenarios, 46 corresponding canonical
fixed points, and 13 authored-reference rejection cases in
`cts/canonical/v1/suites/09-next-reference-ordering.json`.

Coverage includes reconsidering alphabetical eligibility after each emission,
chains and shared targets, dependencies lifted from nested containers and
metadata, unchanged list/tuple/node-child positions, ancestor availability,
quoted paths, binding identities and datatypes, header/body collisions,
reference-shaped non-reference data, and Unicode scalar key comparison.

Paired nested-scope cases distinguish dependencies lifted through containing
scopes from ancestor availability that creates no local predecessor. Additional
cases require already-available external references to leave unrelated local
entries unconstrained, even when their keys match. Exact outputs test minimality
as well as legality, including newly eligible keys within nested objects.

The new manifest excludes
`canonical-baseline-016-reference-whitespace-after-sigil-normalized` and replaces
its expectation with a new reference-safe ordering case. Its referenced suite
and every released snapshot remain unchanged. Reference-safe ordering remains
separate from the existing canonical next manifest; both development manifests
independently include the type-only generic suite described above.

Exact golden outputs must be legal under Core and preserve the same normalized
reference forms, targets, metadata, and positional content. Fixed-point cases
assert canonical idempotence without requiring implementation-internal AST
matching. Negative cases require a diagnostic and empty canonical text before
sorting or default-header insertion can repair the input.

Immutable `canonical-cts-v1-snapshot-0.4` freezes that reviewed selection at
197 cases (153 accept, 44 reject) across ten hash-pinned suites, including all
105 reference-ordering and 31 type-only generic/clarifier cases. It pins
specification revision `ae427af77568518a71aaf86ec0dc620e07658944` and does not
reuse a historical named specification snapshot for the new ordering contract.
Exactly two exclusions are retained: the superseded reference output above,
and the existing trimtick exclusion whose equivalent
`canonical-literal-flow-009-common-leading-space-protection` case is selected.
Historical manifests, suite bytes, the existing canonical next target and the
experimental reference-ordering manifest are unchanged. Reused experimental
tags do not remove cases from the frozen selection. Default-entry-point
adoption, stable implementation claims and integrity/hash migration are
separate gates; publishing this target performs none of them.

## Draft literal-flow regression promotion

The Core next manifest includes 28 focused cases in
`cts/core/v1/suites/24-next-literal-flow-regressions.json` for four implementation
gaps found by `altopelago/aeon/scripts/stress-literal-flow.py`:

- underscores do not permit leading zeroes in numeric mantissas;
- exponent digits may have leading zeroes, including signed and underscored forms;
- the reserved `prose` datatype requires the trimtick literal family, including
  explicit anonymous container elements, object bindings, and attributes;
- ordinary single- and double-quoted strings reject raw CR/CRLF while accepting
  escaped carriage returns.

The canonical next manifest adds four cases in
`cts/canonical/v1/suites/08-next-literal-flow-regressions.json` for exponent
normalization, escaped carriage-return preservation, compact `prose`
literal-family preservation, and signed exponent-family zero normalization.
Expectations are derived from the specification; the broader 815-case
implementation flow matrix remains a hardening feeder,
not a new CTS authority surface.

Verification on 2026-10-02 against the local TypeScript, Python, and Rust CLIs:
each passed all 322 Core next cases and all 58 canonical next cases. Before the
implementation fix, `canonical-literal-flow-004-zero-with-nonzero-exponent`
exposed a shared cross-runtime gap: `0e+01` formatted as `0e1`, although the
value-type canonical rules require exponent-family zero to normalize to `0e0`
(and negative zero to `-0e0`). This demonstrates why specification-derived CTS
expectations remain necessary even where all runtimes agree.

The AES next manifest also includes
`cts/aes/v1/suites/11-next-number-normalization.json`. It verifies that the
portable `NumberLiteral.value` boundary uses the same canonical finite numeric
text for leading signs and dots, decimal scale, exponent spelling, visual
underscores, and signed exponent-family zero. This closes the related gap where
all three runtimes previously exposed the authored `0e+01` spelling even though
AES requires canonical numeric text.

These additions began as draft coverage. The canonical cases are now selected
by immutable canonical 0.4; the other lanes' manifests define their own current
selections. Historical released snapshots and suite bytes remain unchanged.
Further promotion requires a new immutable snapshot under the versioning
policy, and implementation claims remain a separate adoption step.

## Promotion rule

Selective promotion is allowed, but not by anecdote.

A behavior family should only be considered safely curated when:

- it maps to a clear spec-owned behavior class
- the CTS surface contains enough cases to detect implementation drift
- the feeder stress surface remains known and documented
- the next missing coverage is explicit rather than accidental

## Working policy

For the next promotion passes:

- do not promote by default from the remaining broad stress corpora
- do promote when a missing backbone behavior family or weak rejection boundary is identified
- keep the feeder source recorded here when a new suite is added
- update this document whenever a new promoted suite materially changes coverage

For AEOS specifically:

- treat the existing `cts/aeos/v1` validator lane as a real baseline, not an empty placeholder
- perform a dedicated AEOS anti-drift review before promoting large new AEOS material
- prefer documenting AEOS behavior families explicitly before expanding the AEOS surface further

## AEOS behavior families

The following surfaces are treated as the current AEOS anti-drift behavior families:

- result-envelope and validator output contract
- schema rule-index integrity
- selector path targeting and closed-world coverage
- presence and forbid semantics
- representational type and datatype-label constraints
- numeric lexical-form constraints
- string length and pattern constraints
- guarantee emission
- container-kind and tuple-arity constraints
- indexed-path validation and tuple positional checks
- separator-literal policy enforcement
- structural container item validation
- reference-form constraints and schema-owned reference policy
- Core-versus-AEOS authority boundary preservation
- literal widening, null/toggle lexical constraints, and min/max container cardinality

## AEOS coverage map

| AEOS behavior family | status | current CTS owner | current coverage notes |
| --- | --- | --- | --- |
| result-envelope and validator output contract | baseline | `cts/aeos/v1/suites/00-envelope.json` | establishes the validator envelope shape and success-path baseline |
| schema rule-index integrity | baseline | `cts/aeos/v1/suites/02-schema-rules.json` | covers duplicate rule paths and unknown constraint-key rejection |
| selector path targeting and closed-world coverage | baseline | `cts/aeos/v1/suites/22-selector-paths.json` | covers exact-depth selectors, recursive selectors, required selector no-match diagnostics, and closed-world selector allowance |
| presence and forbid semantics | baseline | `cts/aeos/v1/suites/03-presence.json` | covers required presence, successful presence, and forbid-style absence semantics |
| representational type and datatype-label constraints | baseline | `cts/aeos/v1/suites/04-type.json`, `cts/aeos/v1/suites/08-datatype-labels.json` | covers type matching, mismatch behavior, and datatype-label constraint enforcement |
| numeric lexical-form constraints | baseline | `cts/aeos/v1/suites/05-numeric-form.json` | covers sign and digit-form constraint behavior on numeric lexical forms |
| string length and pattern constraints | baseline | `cts/aeos/v1/suites/06-string-form.json`, `cts/aeos/v1/suites/07-pattern.json` | covers min/max length and pattern matching behavior |
| guarantee emission | baseline | `cts/aeos/v1/suites/09-guarantees.json` | covers validator guarantee emission as part of the result surface |
| container-kind and tuple-arity constraints | baseline | `cts/aeos/v1/suites/10-container-kinds.json`, `cts/aeos/v1/suites/11-tuple-arity.json` | covers list-vs-tuple distinction and exact tuple arity enforcement |
| indexed-path validation and tuple positional checks | baseline | `cts/aeos/v1/suites/12-tuple-positional.json`, `cts/aeos/v1/suites/13-indexed-path-validation.json` | covers indexed tuple element validation and malformed indexed path rejection |
| separator-literal policy enforcement | baseline | `cts/aeos/v1/suites/14-separator-literal-policy.json` | covers trailing separator delimiter policy behavior across pass, warn, and fail modes |
| structural container item validation | baseline | `cts/aeos/v1/suites/15-structural-container-items.json` | covers typed indexed paths into structural list/object content |
| reference-form constraints and schema-owned reference policy | baseline | `cts/aeos/v1/suites/16-reference-forms.json` | covers schema-owned reference require/forbid behavior, clone-vs-pointer distinction, invalid schema combinations, and schema-wide reference policy while keeping materialization behavior out of AEOS conformance |
| Core-versus-AEOS authority boundary preservation | baseline | `cts/aeos/v1/suites/01-baseline.json`, `cts/aeos/v1/suites/16-reference-forms.json` | preserves that missing reference targets and related legality checks remain Core-owned even when AEOS constrains reference form |
| literal widening and cardinality constraints | baseline | `cts/aeos/v1/suites/21-literal-widening-cardinality.json` | covers nullable typed values, null sentinel matching, Infinity/NaN numeric widening, toggle pair matching, and min/max immediate child counts |
| temporal field and GP selector constraints | experimental | `cts/aeos/v1/suites/24-temporal-field-constraints.json` | covers seconds and year bounds, nine-digit fractional precision, zero-digit precision policy, temporal-context conflicts, and representation-kind selector application to untyped temporal literals |

## Film logical generic-depth follow-up

The experimental `cts/film/v1/film-cts.v1.next.json` includes
`suites/06-next-logical-generic-depth.json`: 37 operations covering logical
depth-zero leaves, nested and branching boundaries, exact leaf clarifiers,
encoder/decoder/transcode symmetry, independent limits, malformed leaves and
rejection before over-limit recursion. One superseded expectation is excluded
only in next and replaced using the same full optional-field bytes. All released
snapshots remain unchanged. Passing this development suite requires the pending
Film implementation correction; incremental split testing remains owned by the
implementations' harnesses.

The prepared immutable `cts/film/v1/film-cts.v1.snapshot-0.4.json` freezes the
same 128-operation selection with a digest for every suite and exact reviewed
specification alignment. It includes 103 direct reader operations; remaining
encoder/transcode operations are not implicit reader claims. The old 0.3
snapshot remains unchanged. Consumers must adopt the new target explicitly;
its existence does not assert that published packages already implement it.

## SANSA behavior families

The following surfaces are treated as the current SANSA anti-drift behavior families:

- address grammar and canonical rendering
- AEON embedded SANSA address literals
- resolve selector behavior over host-provided binding namespaces
- query parser and expression structure with canonical rendering
- experimental Instruction parse, lower, plan, and target-surface behavior
- experimental structured mutation planning and apply contracts

## SANSA coverage map

| SANSA behavior family | status | current CTS owner | current coverage notes |
| --- | --- | --- | --- |
| address grammar and canonical rendering | baseline | `cts/sansa/v1/suites/01-address-parser.json` | covers roots, exact navigation, expansion selectors, filters, name patterns, qualifiers, quoted payloads, and key rejection boundaries |
| AEON embedded SANSA address literals | baseline | `cts/sansa/v1/suites/02-aeon-address-literals.json` | covers SANSA literals in AEON value position and AEON host-surface acceptance boundaries |
| resolve selector behavior | baseline | `cts/sansa/v1/suites/03-address-resolve.json` | covers exact resolution, direct and descendant expansion, name patterns, semantic and representation filters, attribute traversal, contextual roots, no-match behavior, and unsupported local-space diagnostics |
| query parser, expression structure, and evaluator scaffold | scaffold | `cts/sansa/v1/suites/04-query-parser.json`, `cts/sansa/v1/suites/05-query-expression-parser.json`, `cts/sansa/v1/suites/06-query-evaluate.json` | covers required clauses, clause ordering, duplicate rejection, `from` address validation, comments as trivia, order-key defaults, numeric slice bounds, initial expression AST shape, expression canonical rendering, filtered projection evaluation, order evaluation, cardinality predicate evaluation, built-in string function evaluation, slice evaluation, budget exhaustion diagnostics, and explicit unsupported-feature diagnostics |
| experimental Instruction parse, lower, plan, and target-surface behavior | experimental | `cts/sansa/v1/suites/08-instruction.json` | covers direct parse canonicalization, type/value delimiter canonicalization, candidate-relative lowering, ordered insert and move intent, quoted create destinations, scalar and container literals, lowered operation planning with source provenance, lower-versus-plan diagnostics, one-intent parse rejection, and target-surface representability checks after successful planning |
| experimental structured mutation planning and apply contracts | experimental | `cts/sansa/v1/suites/07-mutate-plan.json` | covers exact-target planning, create/replace/remove/ordered insert/same-container move, value-intent hints, provenance, preconditions and recheck, operation/precondition/value budgets, portability warnings, target-surface validation, experimental policy plan-filter boundaries, stale-target rejection, adapter capability flags, atomic-apply requirements, no-partial behavior before hooks run, and partial-result reporting for non-atomic hook failures |

## Shared Value Semantics behavior families

The following surfaces are treated as the current Shared AEON Value Semantics anti-drift behavior families:

- scalar category classification
- minimum-profile equality behavior
- minimum-profile ordering behavior
- NaN fail-closed behavior
- infinity numeric-bound behavior
- concrete value predicate behavior
- explicit same-base radix numeric behavior
- explicit cross-base radix numeric behavior
- profile-independent radix fractional scale

## Shared Value Semantics coverage map

| Value Semantics behavior family | status | current CTS owner | current coverage notes |
| --- | --- | --- | --- |
| scalar category classification | scaffold | `cts/value-semantics/v1/suites/01-minimum-consumer-contract.json` | covers finite number, string, Boolean, infinity, NaN, explicit null, explicit absence, Missing, containers, and Binding Sets as contract categories |
| equality behavior | scaffold | `cts/value-semantics/v1/suites/01-minimum-consumer-contract.json` | covers finite numbers, infinity, strings, Booleans, NaN rejection, explicit null rejection, and mixed-category rejection |
| ordering behavior | scaffold | `cts/value-semantics/v1/suites/01-minimum-consumer-contract.json` | covers finite numeric ordering, infinity numeric-bound ordering, Boolean ordering rejection, NaN ordering rejection, and explicit null ordering rejection |
| concrete value predicates | scaffold | `cts/value-semantics/v1/suites/01-minimum-consumer-contract.json` | covers the minimum-profile `isValue` basis: true for concrete values and false for Missing, explicit null, explicit absence values, NaN, and Binding Sets |
| same-base radix numeric equality and ordering | scaffold | `cts/value-semantics/v1/suites/02-radix-numeric-same-base.json` | covers representation-preserving defaults, decimal trailing zeroes, `notEqual`, binary fractions, reserved aliases, bases 37 and 64, case-sensitive digit values, signed zero, visual separators, leading radix points, values above host safe-integer range, and deterministic missing-base, mixed-base, invalid-digit, and invalid-separator diagnostics |
| cross-base radix numeric equality and ordering | scaffold | `cts/value-semantics/v1/suites/03-radix-numeric-cross-base.json` | covers exact integer and fractional equivalence, finite approximation ordering without rounding, negative values, signed zero, the base-64 alphabet boundary, values above host safe-integer range, per-base digit validation, missing-base rejection, and typed-base inheritance for untyped operands |
| radix fractional scale | scaffold | `cts/value-semantics/v1/suites/04-radix-fractional-scale.json` | covers preserved decimal trailing zeroes, compact and integer representations, visual separators, the base-64 alphabet, base-aware invalid digits, non-radix rejection, and invalid point placement |

## AEOS review note

The AEOS validator lane is now strong enough to be treated as a real anti-drift baseline.

What it still lacks is not breadth so much as explicit review framing:

- tighter mapping from AEOS spec sections to AEOS behavior families
- a clearer statement of which diagnostics are validator-contract guarantees
- a short list of AEOS-specific feeder surfaces for future expansion

## Unqualified civil date-time operations

The mutable `aeonic-temporal-civil-datetime` lane contains 140 operation vectors,
four actual-result chains and an eight-value endpoint-aware relation-law group.
Full selection executes 341 operation calls plus transitivity assertions.
Relations and Arithmetic are independent complete capabilities with no semantic
opt-outs. Point/interval sets preserve open bounds, missing-point gaps, date/clock
correlation and exact finite fractions. Calendar, clock, form matching, history
and all 15 resource dimensions have explicit boundary vectors. Artifact checks
and checker sensitivity/replay controls are tooling evidence, not a temporal SUT
claim or machine capacity calibration. The [lane rules](docs/protocol/v1/lane-aeonic-temporal-civil-datetime.md)
record assertion coverage, pins and failure ordering. No immutable target exists.

## Proposed property selector preparation

The [experimental property-only target](docs/protocol/v1/lane-sansa-properties-preparation.md)
prepares syntax/AST, authorized incoming keys and direct-head tags, scope/ownership,
order/multiplicity, inspection/iterator budgets, Query records and denied-consumer
expectations. Its 167 cases are **not executed conformance coverage**. They remain
excluded by default pending owning review, runtime adapters and an executable lane
protocol. Existing snapshots, selections and capability claims are unchanged.

## Physical newlines inside block comments

Core next selects `cts/core/v1/suites/30-next-block-comment-newlines.json` with
207 development vectors. It covers every block-comment channel at document,
header, object, attribute, list, tuple and node-child separator positions; LF,
CRLF, single-line and non-LF controls, inter-token layout, literal boundaries,
first closers, strict/custom modes and unterminated comments. See the
[amendment record](docs/conformance/block-comment-newlines.md). Released
Core snapshots and suites are unchanged.


## Prepared AEON 0.17 immutable targets

[Core 0.6, AES projection 0.6 and canonical 0.5](docs/conformance/aeon-0.17-snapshots.md)
freeze the exact 657/87/209-vector selections at CTS revision
4bc227f0e042c9c4514a0f2d75492cb6634cab60, with specification authority
a6948968e4e2741f2342249024b266ca6adbfeb7. The inventory records source and
suite hashes, retained exclusions and versioned copies for newly promoted suites.
No previously retained assertion changes; only the documented four Core/two AES
superseded rejection selections are replaced. All older target bytes and moving
development manifests remain unchanged. Other experimental selector/transport
profiles gain no stable claim. Independent QA and full implementation target runs
are required before new implementation conformance claims.

## AEON AES projection 0.7

[AES projection 0.7](docs/conformance/aeon-aes-projection-snapshot-0.7.md)
captures tagged-node projection and native header paths alongside the existing
portable body and document projections. The manifest pins all 104 cases by
suite digest.

## Known-offset coordinate arithmetic

The [mutable arithmetic lane](docs/protocol/v1/lane-aeonic-temporal-known-offset-arithmetic.md)
covers one complete Arithmetic capability: frame-preserving exact shifts and
singleton scalar differences, sticky histories/provenance, endpoint gaps, reduced
date expansion, numerical/work/piece guards and deterministic no-value diagnostics.
Artifact checks and response-double controls precede genuine provider verification;
no immutable target or stable implementation claim is added.
