# AEOS validation and Finalize Map records

These successor selections reuse [the downstream protocol](../protocol/v2/downstream.md)
and the frozen inputs. The [selection module](../../runners/conformance_consumers.py)
defines the additional observations. The original candidate runs remain
available under their original IDs.

## AEOS validator

The complete selection contains 301 checks. Keep 21 document, 36 schema,
232 constraint and four guarantee checks. Replace the two composer operations
with eight more `aeos.schema` checks in their original positions.

For each `rev-aeos-vocabulary-compose-{numberliteral,proseliteral}` fixture,
supply its expected rule directly in `rules` and one sample as `stream`.
The shared `required` predicate stays outside `any_of`. Only the string branch
requires a declared `string` datatype. The alternative accepts a
`NumberLiteral` or a `ProseLiteral`, respectively. These checks require
no authoring operation. The independent composer can retain generation
regressions in its own tests.

| Case suffix | Expected result for each rule |
|---|---|
| `typed-string` | Accept the explicitly typed string. |
| `alternative` | Accept the alternative without a datatype declaration. |
| `missing` | Reject with `missing_required_field`. |
| `untyped-string` | Reject with `kind_mismatch` because neither branch matches. |

In all eight cases return the original events in `result.events`, including
the empty array for a missing field. Retain the separate negative cases
that deliberately place a datatype restriction outside the alternatives.

## Finalize Map

The complete selection keeps all 28 membership, order and failure checks
and adds nine `finalize-map.records` cases covering 33 selected occurrences.
Use the existing payload materialization input with `source`, `mode` and
`options`. Validate the entire source before selecting subtrees. Observe the
actual map entries in source order. An adapter must not reconstruct missing
fields from the source or a separate event stream.

Report one flat object per selected occurrence in `result.entries`. Use the
AES body observation vocabulary for comparison. This defines a CTS view only.
Implementations remain free to use native map keys and values.

- Include `path` once and the occurrence's `kind`. Include an existing
  `identity` and a node's `tag`, preserving the empty tag.
- Include `datatype`, `generics` and `clarifiers` together for a declared
  descriptor, retaining explicit empty arrays. Omit all three for an
  undeclared type. Preserve the descriptor recursively.
- Use the established scalar `value` from the AES observation. For references,
  keep the reference kind and canonical target address as `value`. Excluded
  targets stay outside the result.
- Structural entries have no nested children or attributes. Selected children
  and attributes have separate records at their original addresses. Omit
  source spellings, spans, synthetic roots and headers.

For example, the `references` case requests the copy, second and first
references in reverse order. The expected result is

```json
{
  "entries": [
    {"path":"$.first","kind":"CloneReference","value":"$.tag[0]"},
    {"path":"$.second","kind":"PointerReference","value":"$.tag[1]"},
    {"path":"$.copy","kind":"CloneReference","datatype":"node","generics":[],"clarifiers":[],"value":"$.tag"}
  ]
}
```

The case generator reuses the source and expected fields from pinned AES
fixtures. It lists the precise expected paths for partial selections so the
test oracle needs no implementation of subtree matching. This reuse does
not require an independent AES claim.
