# Annotation stream lane

The separate [header and prose targets](../v2/runner-contract.md) require
`cts.protocol.v2`. The rules below continue to apply to v1 manifests.

The lane checks extraction, source order and deterministic binding. The
consumer decides how to interpret each payload. No vocabulary, registration
or namespace is required for an annotation to appear in the stream.

## Targets

- `cts/annotations/v1/annotation-stream-cts.v1.json` is the historical 0.1
  snapshot. It groups structure, profile and instructions under `reserved`
  with a `subtype` and uses earlier header paths.
- `cts/annotations/v1/annotation-stream-cts.v1.next.json` is the development
  target for six direct kinds and native header paths such as `$.<"aeon">.mode`.
  Record the exact revision used. A run against one target makes no claim
  about the other.

## Development fixture and result

The `cts.protocol.v1` envelope uses `lane: "annotations"`, the test ID
as `case_id` and the test input as `fixture`. Compare `result.annotations`
after checking the [common envelope](runner-contract.md). The direct CLI
adapter writes the source to a temporary file and reads the result object
below from stdout. It checks the process exit status and compares the array
directly. The CLI alone does not implement the stdin envelope.

Each test supplies `input.source` and may include options or a whitespace
variant. For example, `/( build )/` as the entire source produces this record
in the `annotations` array returned by `inspect --json --annotations-only`.

```json
{
  "annotations": [
    {
      "kind": "instructions",
      "form": "block",
      "raw": "/( build )/",
      "span": {
        "start": { "offset": 0, "line": 1, "column": 1 },
        "end": { "offset": 11, "line": 1, "column": 12 }
      },
      "target": { "kind": "unbound", "reason": "no_bindable" }
    }
  ]
}
```

- Delimiters select `doc`, `annotation`, `hint`, `structure`, `profile` or
  `instructions`. Each kind supports `line` and `block`. Omit `subtype`
  entirely. Even `null` fails the development target.
- Compare `raw` verbatim, including delimiters. Plain comments, shebangs and
  host directives produce no records. The array may be empty.
- A target contains a canonical `path`, a `span`, or an unbound reason
  (`eof` or `no_bindable`), identified by its own `kind`. Additional
  placement metadata may accompany the target on the record.
- Return records in source order with source spans. Exact span comparisons
  apply when strict matching is enabled and the fixture supplies a span.
  Compare the emitted shape directly. Adapters must preserve the distinction
  between a missing field and an explicit null.
