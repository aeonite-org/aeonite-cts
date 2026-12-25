# C3 downstream fixtures for AEON 1.0

The [development index](../../../cts/header-prose/downstream/downstream.v1.next.json)
lists 748 required cases across 19 opt-in targets. Each entry pins the lane,
snapshot, specification revision, suite path, byte digest and count.
The [downstream lock](downstream-sources.json) supplements the [Core lock](spec-sources.json)
at [merged S3](https://github.com/aeonite-org/aeonite-specs/tree/6ff3df3916ccb33beb8ad2a57982e69283674c77).
No snapshot is frozen and no adapter is qualified by this collection.

## Running the targets

Use a checkout of the pinned specifications, including `resources`. The
schema check uses [the existing jsonschema dependency](../../../runners/requirements-aeonic-operations.txt).

~~~sh
python3 scripts/header_prose/generate_downstream.py --specs-root ../header-prose-specs
python3 runners/run_downstream.py --lane all --specs-root ../header-prose-specs --check
python3 runners/run_aes_header_cutover.py --check
python3 -m unittest discover -s runners -p test_downstream.py
~~~

Replace `all` with one lane name and `--check` with `--sut COMMAND ARG...`
to run an adapter. Put adapter arguments last. All selected cases run
in separate processes. Unsupported operations fail qualification. Use
`python3 scripts/header_prose/generate_downstream.py --write` to regenerate
the index and suites from [reviewable inputs and byte constructors](../../../runners/downstream/).
Without `--write` the generator checks bytes, including all case IDs and
expectations. With `--specs-root` it additionally checks Aeonic requests
and results against their respective schemas, including intentional negatives.

## Adapter contract

Use the [v2 process, identity and comparison rules](runner-contract.md).
The request has `protocol`, `lane`, `snapshot_id`, `specification_revision`,
`case_id`, `operation`, `capability` and `fixture`. For C3, capability is
`<lane>.<operation>`. Send the test's `input` as `fixture`. Echo only
`protocol`, `case_id` and `capability` alongside `ok`, `errors`, `warnings`
and `result`. The expected response body is printed in full beside each
input in the [suite files](../../../cts/header-prose/downstream/suites).
JSON member order is immaterial. Arrays, strings, lowercase hex, omissions,
nulls and JSON types must match exactly.

Uppercase codes and AEOS constraint diagnostics identify the primary
contract failure. Report the underlying AES diagnostic for a semantic
carrier failure. Other lower-case labels identify the observed boundary,
such as `document` for Note document validation or `envelope` for POEM
metadata rejection. These are CTS observations. They add no public
diagnostic names. A null result means no output. A failed action can
still report observed state, including the original value and effect counts.
Measure effects inside the adapter. Never derive them from the final status.

| Target | Input, execution and observation |
| --- | --- |
| events, telex, film | `stream` contains explicit `context` fields and ordered `events`. Missing profile selects complete. Missing projection selects body only. Read into portable records, write from portable records and perform two successive read/write passes, always feeding the previous output into the next pass. For Events, exercise the native import and portable export APIs independently. Honor the configured version and node model before semantic decoding. `validate` reports the original input record and any replacement records. A successful check produces no replacement. |
| note | Version 2.0 with performance 1 and compact 2. Read through document validation, use the deterministic base writer, and re-encode the decoded tree for `cycle`. `validate` returns the validated tree on success. `equal` compares decoded documents. `interchange` runs two successive AES → Note → AES passes with complete indexed document records. In each pass, observe the tree and export the actual imported document directly. Feed that stream into the second pass. Never rebuild from the observation. `recompile` exports source, checks for an expanded wrapper exactly when present and recompiles. `import` and `export` use complete indexed AES, Telex 2 or Film 2 with the requested projection. Compare canonical wire bytes where specified. |
| integrity | `gp` processes the original under transport and verifies claims, checks envelope shape and placement, excludes the final designated binding and feeds canonical UTF-8 to SHA-256. Capture the concatenated update bytes for each digest operation in `inputs_hex`. Hashing zero bytes gives `[""]`. No digest call gives `[]`. `aes` uses the structural encoding and selected scope after full stream validation. |
| aeos | `document` uses the specified external mode and default claim checks before running `rules`. `prior` requests a preliminary Core result for the specified source and mode. Only equivalent evidence can discharge a check. `schema` uses supplied records alone and returns them after validation. `compose` generates a rule and evaluates the generated rule against the ordered samples. |
| value-semantics, aeonic-comparison, aeonic-string, aeonic-list | Observe unchanged operands after comparison or computation. `emit-reparse` binds the result to `message`. `assign-prose` constructs prose only when requested. For `evaluate` use the operation request as supplied and install resource limits externally. Validate the full evaluator result first. For comparison diagnostics only, omit the optional human-readable `message` from the adapter response after validating it. Return every other result field, including diagnostic reason and context, exactly. `ok` here indicates execution of the evaluator. Do not short-circuit invalid operands with a generic schema failure. |
| query, instruction, mutate | Use transport and the document view. Project selected records in selection order and calculated values as descriptors. Instruction uses a writable AEON target, a planner restricted to plain container payloads and lossless transfer unless `authorize_loss` identifies the exact child and intent. Report conflicting nested declarations as `SANSA_INSTRUCTION_NESTED_VALUE_INTENT_MISMATCH` before flattening, even with permission for loss. Count flatten calls, executable plans and target writes independently. Observe direct create intent before applying. Mutate uses replace with custom labels and retyping allowed. With `construct_from`, `operation` is a template with no `value`. Construct prose from the supplied text and insert the result as `value` before submission. Otherwise submit the supplied operation unchanged. Capture the actual submitted operation. Check the submitted and planned hints including omissions, the final value and the original target on failure. |
| poem | Exercise a one-way initiation. `selected` is the HTTP media type or negotiated WebSocket subprotocol. Observe the FIFO or prose-enabled article handler's received body record. Require no handler delivery on failure. `encode` projects source separately. No canonical AEON step is involved. |
| finalize, finalize-map, inspect, profile, limits | Observe payload-only projected JSON, selected binding paths, complete semantic inspection and authored mode, GP strict admission, and the configured string code point ceiling respectively. Validate the source before projecting away the header. |

## Coverage and traceability

H and P refer to [header §18](https://github.com/AltoPelago/roadmap/blob/1e20a9eab2eb416fbb510f9dd36f22312010839a/aeon/proposals/header-architecture-integrity-and-format-discovery.md)
and [prose §19](https://github.com/AltoPelago/roadmap/blob/1e20a9eab2eb416fbb510f9dd36f22312010839a/aeon/proposals/prose-literal-family-and-intrinsic-whitespace-semantics.md).
Each case prefix below selects IDs in the corresponding indexed suite.
The prefix `hp-` precedes every ID. The lane name is the target, for
example `hp-note-p2-present-empty-read` runs with `--lane note`.

| Requirement | Pinned clause | Case IDs or prefixes and expected distinction |
| --- | --- | --- |
| H18.3, P19.8, P19.14 | AEOS document validation, §§3.1, 5.2, 5.14–16 and text alternatives | `aeos-body-`, `aeos-header-`, `aeos-evidence-`, `aeos-unavailable` distinguish document evidence from a schema pass. `aeos-plane` and `aeos-native` distinguish planes. `aeos-stringliteral-`, `aeos-proseliteral-`, `aeos-either-`, `aeos-constructed-`, `aeos-exact-`, `aeos-compose-` and `aeos-outer-` check exact kinds, declarations, UTF-16 lengths, pattern and alternatives. |
| H18.4, P19.5–8 | AES Events §§4, 9–10, Telex and Film format two | `events-`, `telex-` and `film-` cover both planes, root rejection, ancestry, order, mixed descriptors and fixed points. `old-reader-`, `old-writer`, `preamble-`, `unknown-` and `reserved-` suffixes isolate version and vocabulary failures. |
| H18.4, H18.8, P19.7, P19.9, P19.16 | Note 2 wire version, document equality, interchange and worked documents | `note-p1-` and `note-p2-` distinguish absence, present empty, header only, both planes, invalid prose, metadata, order and wrong versions. `note-interchange-`, `note-equal-`, `note-recompile-`, `note-events-`, `note-telex-` and `note-film-` check exact preservation or refusal. |
| H18.4, H18.7, P19.11 | GP Integrity §§4–7, 12, GP Security Envelope §2, AES Integrity §§4–8 | `integrity-intrinsic-` and `integrity-typed-` agree. `integrity-omitted-` differs. `integrity-worked-` and `integrity-profile-` reproduce the 88 and 38 byte examples. `integrity-version-`, `integrity-version-one-`, `integrity-one-` and `integrity-empty-` check the four exclusion boundaries. `integrity-shape` and `integrity-placement` stop before hashing. `integrity-aes-` exercises scope, ordering, descriptors and kind. |
| P19.12, P19.17 | Value semantics textual comparison, ASL text values and §§14.7–8, SANSA Query text values and §19 | `value-semantics-`, `aeonic-comparison-` and `query-` separate textual equality, recursive equality, membership, stable ordering, projection and computation. |
| P19.13 | SANSA Instruction §§4, 11 and Mutate established prose | `instruction-object-`, `instruction-list-` and `instruction-direct-` exercise loss, conflict and direct writes. `mutate-untyped-`, `mutate-custom-`, `mutate-typed-` and `mutate-008` through `mutate-010-control` preserve intent and reject nonfixed text. |
| P19.15, H18.4 | POEM Wire representation, binding versions and binding two example | `poem-http-` and `poem-websocket-` include original v1 requests and v2 controls. `poem-short` and `poem-expanded` agree. `poem-invalid-source` fails envelope validation. |
| P19.17 | Aeonic String text operands, resources and first failure, List value descriptors and limits | `index-number` fails at admission and `index-boolean` at the operand stage in both String and List. `aeonic-string-` checks scalar and work boundaries separately. `aeonic-list-` preserves nested elements and rejects retired categories. |
| H18.2–4, P19.6, P19.8 | Core compliance and value types, AES Events §10, existing CTS consumer options | `inspect-`, `finalize-`, `finalize-map-`, `profile-` and `limits-` cover omitted defaults, header and payload collisions, prose admission and scalar limits. |

[C2](fixtures.md) remains required separately via `run_header_prose.py`.
H18.1–3 use `hp-core-joint-`, `hp-core-mode-`, `hp-core-clone-` and
`hp-annotations-` for Core structure, claims, references and attachment.
H18.4–6 use `hp-core-format-`, `hp-core-frame-`, `hp-aes-joint-`,
`hp-canonical-joint-` and `hp-canonical-legacy-` for transport, projection,
exact canonical layout and historical regression. P19.1–6 and P19.8–10
use `hp-core-seed-`, `hp-aes-seed-`, `hp-aes-historical-`,
`hp-core-profile-` and `hp-canonical-seed-` for construction, fixed points,
reconstruction and byte replay. The C2 lock pins the specific Core,
annotation, value-type and canonical clauses.

## Historical controls and limits

The 37 [header cutover cases](../../../cts/aes/v1/suites/header-projection-cutover.json)
stay on their own revision and runner. The Note ordered case retains the
historical body only. Generate all 2.0 bytes anew. The frozen POEM HTTP and
WebSocket requests are compared byte for byte during generation. Keep
historical inspection metadata, the old trimtick mutation expectations,
syntax examples and v1 adapter contracts with their original targets.

Before implementation changes, the public Core entry points in
[the pinned 0.21.0 sources](https://github.com/AltoPelago/aeon/tree/23a6c712cf6a0e3542f3205ae43e87c3289cab4b/implementations)
gave the same results on the two inspection controls.

| Entry points | `hp-inspect-header-control` | `hp-inspect-prose-control` |
| --- | --- | --- |
| Python `aeon.compile_source`, Rust `aeon_core::compile` with default options, TypeScript `compile` from `@altopelago/aeon-core` | `SYNTAX_ERROR` at the opening colon. Expect header `n` and body `x`. | `StringLiteral` with two leading spaces. Expect `ProseLiteral` with text `Hello`. |

These were direct compiler probes. The new adapter capabilities, interop
runs between independently built readers and writers, live composer checks,
production effect instrumentation and release qualification remain open
for I1–I3 and subsequent review. H18.6 automated repository migration,
custom descriptor review and source evidence retention require the migration
tools and corpus. This target does not certify them or change historical
documents. The POEM observations exercise delivery boundaries. Existing
transport suites retain connection, acknowledgement and timeout coverage.
