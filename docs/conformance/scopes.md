# Scope-based conformance candidates

The [scope index](../../cts/header-prose/conformance/1/index.json) selects
the complete observations for each specification-defined scope. The
[status record](../../cts/header-prose/conformance/1/status.json) permits
rehearsal only. The [original 23 runs](../protocol/v2/snapshots.md) retain
their original fixtures, protocol, suite selections and results.

## Check, export or execute

Create a fresh export from the paired specification checkout first.
The first two commands verify all inherited and successor inputs.
Run the following from the CTS repository, updating the paths as needed.

```sh
python3 ../aeonite-specs/scripts/check-conformance.py --export ../scope-specs
python3 runners/run_conformance.py --specs-root ../scope-specs --snapshot all --check
python3 runners/run_conformance.py --specs-root ../scope-specs \
  --snapshot core-cts-v1-snapshot-0.9 --scope validation --export validation.jsonl
python3 runners/run_conformance.py --specs-root ../scope-specs \
  --snapshot sansa-query-cts-v1-snapshot-0.4 --scope complete --sut ./adapter
```

An export is a new UTF-8 JSON Lines file containing the parent pair, capability,
scope, role, suite, v2 request and exact expected envelope for each check.
Only the request goes to the adapter. The suite for a successor is the
owning lane and operation joined by a dot. Track each case by its owning
snapshot, suite and case ID. Reuse a native harness if it preserves every
input and observation. Neither `--check` nor `--export` runs an implementation.
The reference runner stops on the first failure. An omitted, failed, skipped
or interrupted check leaves the selection incomplete.

Use [v2 source](../protocol/v2/runner-contract.md) and [downstream](../protocol/v2/downstream.md)
requests. On this line `specification_revision` is `sha256:` followed by
the lowercase digest of the pinned specification registry, including its
contract references. The request carries the owning lane's successor ID,
even for a dependency. Route by that lane. The wire capability selects
an operation or carrier. Declaration capabilities come from the registry.

## Reconstructing a selection

The [resolver](../../runners/conformance.py) verifies the original index,
manifests and suites. Load each lane in manifest order followed by its
opt-in suites. The direct rules below select from those inputs. Expand
local prerequisites in listed order before the direct cases. For a shared
lane and case ID require identical observations and retain the first
position. Each `cases_sha256` pins the resulting ordered list of
`[owner_lane, case]` pairs including fixtures and expected envelopes.
Hash compact UTF-8 JSON with sorted object keys and unescaped Unicode.
No test filtering, suite exclusion or implicit fallback is available.

All 5,827 original mandatory and opt-in cases are accounted for. Preserve
5,825 directly and replace the two authoring operations with eight direct
validator cases. New observations have distinct IDs. Shared cases appear
in multiple selections, so the counts below must not be added to estimate
unique coverage. Historical results alone cannot qualify a successor.

- [Core, Inspect and AES](core.md) define the validity and boundary observations.
  Complete Core includes the two applicable AES projection operations and the
  compile limits. All six limit fixtures are support checks.
- [AEOS and Finalize Map](consumers.md) cover the replacements and record checks.
  JSON finalization retains its own complete projection selection.
- GP and AES integrity select `gp` and `aes` respectively across both inherited
  suites. The GP convention is optional. Ordinary GP admission uses the four
  validation and twenty admission cases only.
- Value semantics selects by the profile in the operation arguments. The
  default includes 048 and 049, with 047 reserved for supplementary natural
  sorting evidence. Add 14 same-base cases, then ten cross-base cases.
  Comparison adds 17 declared-order checks to the 151 baseline cases.
- Query keeps all 271 mandatory cases, including Addressing and Resolve behavior.
  Keep the seven Transform and six validation-policy cases separate.
  Instruction, Mutate, StringOperations, ListOperations, annotations and
  canonical rendering each retain their full mandatory selection.

## Directions and cycles

See the [carrier rules](../../runners/conformance_carriers.py). For Events,
Telex and Film require both tagged and indexed heads, as specified by each
fixture. Combined scopes require both directions plus actual round trips.
Feed outputs to subsequent operations. Never substitute fixture expectations.

- Events readers and writers each exercise the 16 validation and 62 diagnostic
  cases. Telex uses those same checks on its portable stream boundary.
  The Telex reader includes parsing and diagnostics. For each canonicalization
  input `accept-input` observes the original rejection or a successful
  `{"accepted":true}` result after parsing under the supplied limits.
  Combined adds canonical output and cycles.
- Film readers keep all failed decodes. Successful `decode-stream` observes
  only `stream`. Combined also checks original canonical bytes, re-encoding
  and cycles. Transcoding additionally requires the eight Telex conversions.
- Note storage uses both profiles and shares tree validation. Equality goes
  with reading. For optional interchange select each format independently.
  For AEON, `export-source` uses the input tree of each successful recompile.
  Require actual source emission, observe expanded wrapper presence and
  evaluate the exported source with a trusted independent reader. Return
  `tree` and `expanded` as for recompile. The subject need only export.
  Combined uses its own importer. Events uses the two-pass interchange check.
  Telex and Film `wire-cycle` import each valid document then export the
  resulting tree with document projection. Observe `tree` and `bytes_hex`.
- POEM selects each binding and transport explicitly, including the rejection
  of mismatched binding 2 selections. HTTP binding 2 combined adds `http-cycle`
  for each successful encode input. Feed the emitted bytes to the binding 2
  HTTP receiver with the selected media type and application. Observe both
  `bytes_hex` and the ordered `deliveries`. No WebSocket writer is implied.

## Selections

Each count includes prerequisites. Only rows with role `scope` describe
potential declarations once both authorities are eligible.

| CTS snapshot | Capability | Scope | Role | Checks |
|---|---|---|---|---:|
| `core-cts-v1-snapshot-0.9` | AEON.Core | `validation` | scope | 1992 |
| `core-cts-v1-snapshot-0.9` | AEON.Core | `complete` | scope | 1992 |
| `annotation-stream-cts-v1-snapshot-0.3` | AEON.Annotations | `complete` | scope | 44 |
| `aes-cts-v1-snapshot-0.9` | AES.Projection | `complete` | scope | 815 |
| `canonical-cts-v1-snapshot-0.7` | AEON.Canonical | `complete` | scope | 785 |
| `aes-events-cts-v1-snapshot-0.4` | AES.Events | `reader` | scope | 108 |
| `aes-events-cts-v1-snapshot-0.4` | AES.Events | `writer` | scope | 106 |
| `aes-events-cts-v1-snapshot-0.4` | AES.Events | `combined` | scope | 149 |
| `telex-cts-v1-snapshot-0.4` | Telex | `reader` | scope | 181 |
| `telex-cts-v1-snapshot-0.4` | Telex | `writer` | scope | 107 |
| `telex-cts-v1-snapshot-0.4` | Telex | `combined` | scope | 252 |
| `film-cts-v1-snapshot-0.6` | Film | `reader` | scope | 142 |
| `film-cts-v1-snapshot-0.6` | Film | `writer` | scope | 50 |
| `film-cts-v1-snapshot-0.6` | Film | `combined` | scope | 248 |
| `film-cts-v1-snapshot-0.6` | Film | `transcode` | scope | 256 |
| `note-cts-v2-snapshot-0.2` | Note | `storage.reader` | scope | 187 |
| `note-cts-v2-snapshot-0.2` | Note | `storage.writer` | scope | 144 |
| `note-cts-v2-snapshot-0.2` | Note | `storage.combined` | scope | 351 |
| `note-cts-v2-snapshot-0.2` | Note | `aeon.import` | scope | 17 |
| `note-cts-v2-snapshot-0.2` | Note | `aeon.export` | scope | 19 |
| `note-cts-v2-snapshot-0.2` | Note | `aeon.combined` | scope | 51 |
| `note-cts-v2-snapshot-0.2` | Note | `events.import` | scope | 17 |
| `note-cts-v2-snapshot-0.2` | Note | `events.export` | scope | 20 |
| `note-cts-v2-snapshot-0.2` | Note | `events.combined` | scope | 52 |
| `note-cts-v2-snapshot-0.2` | Note | `telex.import` | scope | 16 |
| `note-cts-v2-snapshot-0.2` | Note | `telex.export` | scope | 19 |
| `note-cts-v2-snapshot-0.2` | Note | `telex.combined` | scope | 49 |
| `note-cts-v2-snapshot-0.2` | Note | `film.import` | scope | 16 |
| `note-cts-v2-snapshot-0.2` | Note | `film.export` | scope | 19 |
| `note-cts-v2-snapshot-0.2` | Note | `film.combined` | scope | 49 |
| `integrity-cts-v1-snapshot-0.2` | aeon.gp.integrity.v1 | `gp-sha256` | scope | 46 |
| `integrity-cts-v1-snapshot-0.2` | aes.integrity.v1 | `aes-sha256-excluded` | scope | 20 |
| `aeos-validator-cts-v1-snapshot-0.4` | AEOS.Validator | `complete` | scope | 301 |
| `poem-cts-v1-snapshot-0.4` | POEM.Initiation | `binding1.http.receive` | scope | 3 |
| `poem-cts-v1-snapshot-0.4` | POEM.Initiation | `binding1.websocket.receive` | scope | 3 |
| `poem-cts-v1-snapshot-0.4` | POEM.Initiation | `binding2.http.receive` | scope | 17 |
| `poem-cts-v1-snapshot-0.4` | POEM.Initiation | `binding2.websocket.receive` | scope | 18 |
| `poem-cts-v1-snapshot-0.4` | POEM.Initiation | `binding2.http.encode` | scope | 3 |
| `poem-cts-v1-snapshot-0.4` | POEM.Initiation | `binding2.http.combined` | scope | 22 |
| `value-semantics-cts-v1-snapshot-0.4` | Aeonic.ValueSemantics | `default` | scope | 69 |
| `value-semantics-cts-v1-snapshot-0.4` | Aeonic.ValueSemantics | `same-base` | scope | 83 |
| `value-semantics-cts-v1-snapshot-0.4` | Aeonic.ValueSemantics | `cross-base` | scope | 93 |
| `value-semantics-cts-v1-snapshot-0.4` | Aeonic.ValueSemantics | `natural-ascii` | evidence | 1 |
| `aeonic-operations-cts-v1-snapshot-0.4` | Aeonic.Comparison | `baseline` | scope | 151 |
| `aeonic-operations-cts-v1-snapshot-0.4` | Aeonic.Comparison | `declared-order` | scope | 168 |
| `aeonic-string-cts-v1-snapshot-0.4` | StringOperations | `complete` | scope | 226 |
| `aeonic-list-cts-v1-snapshot-0.4` | ListOperations | `complete` | scope | 156 |
| `sansa-query-cts-v1-snapshot-0.4` | SANSA.Query | `complete` | scope | 271 |
| `sansa-query-cts-v1-snapshot-0.4` | SANSA.Query | `transform` | evidence | 7 |
| `sansa-query-cts-v1-snapshot-0.4` | SANSA.Query | `validation-policy` | evidence | 6 |
| `sansa-instruction-cts-v1-snapshot-0.4` | SANSA.Instruction | `complete` | scope | 195 |
| `sansa-mutate-cts-v1-snapshot-0.3` | SANSA.Mutate | `complete` | scope | 148 |
| `finalize-json-cts-v1-snapshot-0.3` | AEON.FinalizeJSON | `complete` | scope | 114 |
| `finalize-map-cts-v1-snapshot-0.3` | AEON.FinalizeMap | `complete` | scope | 37 |
| `inspect-json-cts-v1-snapshot-0.3` | AEON.Inspect | `complete` | scope | 16 |
| `core-limits-cts-v1-snapshot-0.3` | — | `compile` | support | 6 |
| `gp-profile-cts-v1-snapshot-0.2` | AEON.GP.Admission | `admission` | scope | 24 |
