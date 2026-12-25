# C2 header and prose fixtures

The four `snapshot-0.2` development manifests require all 1,733 cases. They
retain the 28 C1 smoke cases byte for byte. The AEON language version
remains 1.0. Select the targets using the [v2 runner](runner-contract.md).
All 16 sources in the [lock](spec-sources.json) come from the same merged
specification revision.

| Lane | Cases | Observations |
| --- | ---: | --- |
| Core | 276 | Effective validation, claim verification, native scalar records, original spans, frames and discovery |
| Annotations | 30 | Attachment to an authored namespace, field, node or descendant, including byte offsets and silent discovery |
| AES | 668 | Document and body projections, construction, explicit conversion, complete and partial validation |
| Canonical | 759 | Source and record inputs, byte replay, layout, empty output, rejection and historical migration |

The development grammar selects the tagged-node revision. A node owns its
tag, metadata and children. The mutable generic cases retain the profile-owned
generic admission candidate, including `r:rational<number> = |1/3|`. No GP
profile is selected implicitly. The three standard header fields still have
the exact descriptor constraints in Core compliance.

## Reviewing the expectations

Start with `hp-core-native`, `hp-annotations-joint-escaped`, `hp-aes-document`,
`hp-aes-body`, `hp-canonical-joint` and `hp-canonical-reconstruct`. Compare
the physical, typed and untyped variants in the same lanes. The untyped
expanded profile retains its omission. An established prose profile passes
generic AES checks and fails AEON validation. The two `declared-prose`
successors exercise explicit `:prose` on strict header and body bindings
in compact and physically multiline form.

The [authoring scripts](../../../scripts/header_prose/) use authored source
fragments, paths, decoded values and UTF-8 byte offsets. They never invoke
an AEON runtime. The [30 reviewed inputs](../../../scripts/header_prose/fixtures.json)
are copied verbatim from the [roadmap verification corpus](https://github.com/AltoPelago/roadmap/blob/1e20a9eab2eb416fbb510f9dd36f22312010839a/aeon/proposals/prose-verification/fixtures.json).
Their SHA-256 is pinned in `prose.py`. Add each C0 scalar between `A` and `B`
followed by LF and `C`. CR becomes LF. Each vector checks the reviewed
normal form and its fixed point independently. Source inputs escape controls
before decoding. Separate physical newline and split-byte controls exercise
the reader.

For each seed, compare the native value, both portable projections, direct
construction on the original and established inputs, explicit string
conversion, established-value validation, reconstruction, block or compact
bytes, forced inline bytes and the projections of replayed source. The
replay inputs are fixed expectations. No adapter output becomes the oracle
for a later case. An implementation that consistently emits the wrong
stable bytes therefore still fails.

## Historical accounting

[The successor index](successors.json) covers all 1,070 cases selected by
the four historical protocol v1 development manifests at
[the C1 merge](https://github.com/aeonite-org/aeonite-cts/commit/9a3b5450ae90122c5c7d87c75b8062f729748e2e).
Keys are the original IDs. The first array item specifies the disposition.

| Action | Cases | Meaning |
| --- | ---: | --- |
| `keep` | 751 | Remains under the historical contract only. No v2 qualification is inferred. |
| `replace` | 163 | The next item names one required C2 successor. |
| `split` | 156 | The remaining items identify multiple required observations or contrasts. |

Each canonical case has a successor. The migration locks the ordered historical
inventory and reuses reviewed, unaffected payload spellings. It removes
synthetic wrappers, migrates authored claims, preserves explicit descriptors
and applies current framing. Every successful historical successor has a
fixed-point input with the same options. The original 47 rejection cases
remain negative. Four old positives involving intra-header references now
fail isolation. The padded Base64URL positive uses a decodable quantum
for its reserved `:base64` claim. Separate cases reject the original
malformed quantum under `:base64` and preserve it under `:encoding`.
The former implicit node-head example checks both a missing
attribute and a legal reference to a directly owned attribute.

Diagnostic locations use original bytes. Where an older control provided
only an error code, the v2 test fixes an observation convention. Use the
offending token, first malformed escape or reference expression, the opening
delimiter for a depth violation and the unmatched opener for the historical
unfinished object. For malformed UTF-8 controls use the full offending
sequence in the fixture. Adapters must preserve the submitted bytes.

## Maintenance

Run these commands at the repository root with the locked spec checkout.

```sh
python3 scripts/header_prose/generate.py
python3 runners/run_header_prose.py --lane all --check --specs-root ../aeonite-specs
python3 -m unittest discover -s runners -p test_header_prose.py
```

The generator compares exact checked-in bytes by default. Use `--write`
after reviewing a change to the authored cases. Review the suite hashes,
successor links and independent group counts in `runners/header_prose.py`.
The runner verifies every required group, pin and case ID across the lane.
Record real adapter evidence separately from artifact and mock checks. The
matrix does not certify downstream schemas, wire carriers or runtime support.
