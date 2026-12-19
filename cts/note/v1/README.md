# Note 1.0 conformance suite

This directory is the authoritative CTS for the frozen Note 1.0 edition.
The [Aeonite specifications](https://github.com/aeonite-org/aeonite-specs)
own the format and retained document rules. The [original MIT release](https://github.com/AltoPelago/note/tree/4532f800658d0f9ec3937cd789ca4ee740690cdf)
remains the provenance for the fixtures and test helpers.

Run from the root of aeonite-cts with Node 22 or 24.

```sh
node --test cts/note/v1/conformance/*.test.mjs
```

The freeze test checks the original [manifest](1.0.sha256) and the eight
fixture files it identifies. Its four specification entries identify the
historical Markdown in the release checkout. The tests exercise the independent
JavaScript reference helpers. Passing this command alone does not qualify
another implementation.

- [63 wire cases](conformance/vectors.json) cover both profiles and malformed inputs.
- [23 document cases](conformance/documents.json) include golden writer bytes
  and structural rejections. Preserve positional arrays, exact text, byte hex
  and unsigned decimal strings.
- [Interchange examples](conformance/interop) and [adapter cases](conformance/qualification/adapters.json)
  support the optional [four-runtime qualification](conformance/qualification/README.md).
  The driver accepts a trusted implementation checkout explicitly.

Keep these fixture bytes stable. Add incompatible changes in a new edition.
The small test helpers assume trusted fixtures and are unsuitable for general file ingestion.
