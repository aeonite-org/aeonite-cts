# AES v1 header projection cutover CTS candidate

The [experimental manifest](../../cts/aes/v1/aes-header-cutover-cts.v1.next.json)
indexes 37 cases in the [candidate suite](../../cts/aes/v1/suites/header-projection-cutover.json).
It is excluded from default selection. The [experimental CTS runner][runner]
executes these cases against a matching adapter. A passing run applies to this
candidate only. The separate offline checks verify fixture artifacts.
The [post-merge reconciliation](aes-header-cutover-canonical-reconciliation.md)
pins the adopted canonical v1 sources and replays the unchanged candidate.

The source is the [merged canonical candidate][spec] at
`f73c90fc57d4df726e149bee82d5fcc03317c966`. The manifest pins the exact file by
SHA-256. Table padding changed the source bytes. The revised mapping and Core
contract still use `197989f5f30a7181dd57f794f4ffdb96ea02a127` for adapter selection.
The original source cases reproduce its native addresses and both ordered
record streams. Three additional source cases distinguish an ordinary named
header node, a literal `aeon:` named header node, and a same-text quoted body
key. They give exact canonical Telex text and tagged Film bytes under both
mappings. A fourth case rejects a duplicate decoded header member before any
carrier output. The remaining cases cover admission, migration and the selected
Film layout. Source cases use the manifest's Core contract, including its
explicit empty quoted key rule.

## Context and comparisons

The manifest's mapping and Film layout names are fixture selectors. Supply the
pinned revisions from trusted context outside the carrier. The AES mapping
selection is independent of the Film kind table. The historical Film table uses
`0x14` for a valueless node, and the experimental tagged layout uses `0x19` for
a node with a tag. The source examples use number and object records shared by
the two tables. The existing v1 wire markers and the overlapping carrier bytes
do not identify the selected mapping or layout. A missing mapping is represented
by JSON `null`. An unknown or mismatched pin must fail without fallback.

In a revised document projection, native `$.<"aeon">.poem` becomes
`header=$.poem`, whether the source used the shorthand or a structured header.
A literal header member named `"aeon:poem"` becomes `header=$.["aeon:poem"]`.
The quoted body key of the same name continues to use `path=$.["aeon:poem"]`.
The legacy projection adds an `aeon:` prefix to the first header segment. The
same carrier address can denote different native header members under the two
mappings. Keep the planes separate even when the address text matches.
For named nodes, `<extra>` and `<"aeon:extra">` are distinct header members:
the revised records use `header=$.extra tag=extra` and
`header=$.["aeon:extra"] tag=aeon:extra`. A body binding
`"aeon:extra" = 1` uses `path=$.["aeon:extra"]`.

Compare native addresses and records in order, including the selected address
field, kind, tag and value wherever present. Compare canonical Telex as exact
UTF-8 text including line endings, and Film as exact bytes from the hex string.
Use the manifest's profile and projection when a case supplies neither. A case
that sets `projection` to `null` omits document projection. Field-presence flags
in a carrier asset's stream are part of its expected syntax result.

| Operation | What to exercise and compare |
| --- | --- |
| `project-source` | Project the AEON source under each listed mapping, with provenance omitted. For success, compare native addresses and records, then encode and compare exact canonical bytes and decode both carriers under the same mapping and Film layout. For the duplicate source, compare rejection stage and diagnostic without encoding. |
| `compare-project-source` | Compare the actual output fields named in `equal` for the two referenced source cases. |
| `admit-carriers` | Apply the input and route pins to each carrier of the same asset. Compare the reconstructed native addresses on success, or the stage and diagnostic on rejection. For every field in `canonical_round_trip`, compare the admitted carrier stream to the asset's expected stream, including explicit context flags, then re-encode and compare exact bytes to the asset. |
| `validate-records` | Validate ordered records under the supplied mapping, profile and projection. When `node_layout` is `tagged`, apply the logical tagged-node rules at the manifest's tagged layout revision. A partial body still requires complete header ancestry. Compare admission and any diagnostic. |
| `reproject-records` | Interpret the input under its source mapping and project to the target mapping, preserving planes and adjusting first-segment tags where required by the selected layout. Compare ordered records or the rejection. |
| `decode-film-layout` | Decode the same frozen bytes under each selected Film layout. Compare the referenced stream on success and the stage and diagnostic on rejection. |
| `verify-migration-evidence` | Model the admission decision for a matching digest without authenticated mapping binding. Treat the booleans as evidence inputs. The fixture does not specify a signing mechanism. |
| `release-staged-transcode` | Exercise a staging-supported path. Feed the ordered records through terminal validation, require the diagnostic, discard the staged output and release zero bytes. |

The suite keeps existing archived fixtures and qualification results intact.
The canonical AES, Telex and Film v1 contracts now adopt the revised mapping.
This 0.1 manifest remains a proposal-pinned experimental candidate; it is not
a new canonical-pinned or stable CTS target. POEM v1 retains its frozen mapping
and ADTP is on hold.

Both TypeScript and Rust have [pinned experimental implementation results](aes-header-cutover-implementation-results.md)
for the complete 37-case candidate and a reader-oriented selection. Those
results are evidence for review, not default selection or durable writer approval.

## Verify the artifacts

```sh
python3 runners/validate_cts_repo.py
python3 -m unittest discover -s runners -p test_aes_header_cutover.py
```

The focused tests verify the manifest digest, source Telex and Film encodings
including tagged named nodes, ordinary/literal/body identity and duplicate
rejection, identical-byte overlap and layout controls, and the reused Film
vectors against their source fixtures.

[spec]: https://github.com/aeonite-org/aeonite-specs/blob/f73c90fc57d4df726e149bee82d5fcc03317c966/sources/aes/v1/aes-header-projection-cutover-v1.aeon

[runner]: ../protocol/v1/lane-aes-header-cutover.md
