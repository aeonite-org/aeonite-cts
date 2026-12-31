# Conformance Declaration v1

This [experimental suite](../../cts/conformance-declaration/v1/conformance-declaration-cts.v1.next.json)
tests readers of `aeonite.conformance.v1`. Snapshot 0.1 pins its own
specification marker in `aeonite-specs`, the AEON source, the AEOS schema
and eight local fixture files. It is opt-in. The [23 existing capability
selections](scopes.md) remain independent. A provider can author a declaration
without implementing this exchange protocol.

## Running the checks

From the CTS root, with the paired specification checkout alongside it, run

```sh
python3 runners/run_declaration.py --specs-root ../aeonite-specs --selection exchange --check
python3 runners/run_declaration.py --specs-root ../aeonite-specs --selection purl --check
```

`--check` verifies the pinned inputs and prepares requests offline. To run a
reader, replace `--check` with `--sut` followed by the adapter command and its
arguments. Put an optional `--cwd` before `--sut`. For example, for a local
adapter named `reader.py`, run

```sh
python3 runners/run_declaration.py --specs-root ../aeonite-specs --selection exchange --sut python3 reader.py
```

The runner exits with 0 on success, 1 on the first decision mismatch and 2
on a harness error such as a changed pin, malformed response or timeout.
It issues no declarations and cannot establish a provider's assessment history.

## Adapter contract

Each invocation receives one UTF-8 JSON request on stdin. Echo `protocol`
(`cts.protocol.v2`), `case_id` and `capability` (`declaration.` followed by
the operation) in one JSON response on stdout. The request also includes
`lane` (`conformance-declaration`), `snapshot_id`, `specification_revision`
(`sha256:` followed by the specification marker digest), `operation` and
`fixture`. The runner keeps expected answers private.

Return `ok: true`, empty `errors` and `warnings` arrays and a `result`
object with precisely the field below. Deciding that a document is invalid
is a successful operation. Each document contains `representation` (`aeon`
or `json`) and the original `text`. Preserve duplicate keys and source
annotations until validation has checked them.

For example, `decl-aeon-source-mismatch` supplies a 40-digit Git revision
with `revision_format = "sha256"`. The schema accepts each field separately.
The additional check requires 64 digits for that format, so the adapter
must return `{"valid": false}` in `result`.

| Selection | Operation | Cases | Fixture | Result field |
| --- | --- | ---: | --- | --- |
| exchange | `validate` | 118 | One document | `valid` boolean after offline structural and supplementary semantic checks |
| exchange | `compare` | 14 | Documents `left` and `right` | `comparison` is `invalid` if either fails validation, otherwise `equivalent` or `different` |
| exchange | `subject` | 8 | Valid documents `left` and `right` | `same` boolean for exact implementation identity and version or source basis |
| exchange | `lookup` | 22 | `document` and `registry` | `status` as defined below |
| purl | `import-purl` | 3 | `purl` string | Decoded `package` object or null on failure |
| purl | `export-purl` | 3 | `package` object | Canonical `purl` string or null on failure |

Comparison includes optional metadata and ignores the order of unique
entries. Subject identity ignores display names, provider and package
metadata and the source subpath. A version and a source revision are
distinct bases. Structured package validation belongs to `exchange`.
Only string conversion uses the optional `purl` selection.

## Registry decisions

Use only the registry supplied with each fixture. Each row contains
`entry`, `role`, `specification_state`, `complete` and `cts_state`.
For the whole document return the first applicable status in this order.

1. `invalid` if the document fails offline validation.
2. `incomplete` if the registry is unavailable (`null`).
3. `unmatched` if any entry lacks a row with role `scope` and the exact
   capability, scope, specification and CTS identifiers. An empty array is
   an available registry with no matches.
4. `ineligible` if any matched scope lacks a complete draft or published
   specification paired with a released or superseded CTS.
5. `eligible` if every entry meets those registry conditions.

The SANSA Query example exercises a real candidate pair. Synthetic pairs
exercise release states without promoting any snapshot. A valid rehearsal
can still be ineligible for issuance.
