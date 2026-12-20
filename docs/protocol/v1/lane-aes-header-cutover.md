# AES header cutover adapter

This lane runs the 37 cases in the [experimental cutover candidate][cases]
through [CTS protocol v1][protocol]. A successful full run applies to this
candidate and the adapter you ran. It carries no stable conformance claim.

## Run the lane

Use Python 3.9 or later. Adapter execution uses POSIX pipes and process groups
and runs on Linux and macOS. Artifact checking also works without an adapter.

```sh
python3 runners/run_aes_header_cutover.py --check
python3 runners/run_aes_header_cutover.py --sut 'node ./adapter.mjs' --cwd ./implementation
python3 runners/run_aes_header_cutover.py --sut './adapter' --case overlap-legacy-mode
```

The runner starts the command without a shell, inherits the environment and
supplies one UTF-8 JSON request followed by EOF. Write one JSON response to
stdout and use stderr for logs. Each invocation has a five-second default
deadline and a 32,768-byte limit per request and response. Override the
deadline with `--timeout` up to 300 seconds. The adapter command and its
dependencies run as the invoking user. Scope an environment override to one
adapter with a command such as `--sut 'env PYTHONPATH=./src python3 adapter.py'`.

Exit 0 reports `artifacts-validated`, `subset-passed`, or `candidate-passed`.
Exit 1 reports a mismatch in observable results. Exit 2 reports an invocation,
transport or envelope error. SIGINT and SIGTERM cancel the run, stop the
active adapter process group and return 130 or 143 respectively. A comparison whose source case failed is
reported as blocked. A diagnostic subset automatically includes any source
cases it needs and reports `subset-passed` only if all selected cases pass.
The JSON report includes the manifest, suite, runner and specification pins.
Save stdout to retain the result, and record the exact implementation
revision and command alongside it.

## Adapter interface

The envelope uses `lane: "aes-header-cutover"`, an opaque `case_id`,
`fixture` containing an `operation` and its inputs, and empty `policy`.
Multi-stage cases use a fresh process for each operation. The adapter should
dispatch on the operation and its inputs. Case identifiers are for logging.

```json
{
  "lane": "aes-header-cutover",
  "case_id": "partial-body-complete-header",
  "fixture": {
    "operation": "validate-records",
    "mapping_revision": "197989f5f30a7181dd57f794f4ffdb96ea02a127",
    "profile": "aes.partial.v1",
    "projection": "aeon.document.v1",
    "records": [
      {"header": "$.poem", "kind": "ObjectNode"},
      {"header": "$.poem.protocol", "kind": "StringLiteral", "value": "poem.v1"}
    ]
  },
  "policy": {}
}
```

Successful adapters return `{"ok":true,"errors":[],"warnings":[],"result":{}}`
with the observed fields listed below in `result`. For an expected rejection,
exit 0 and return `ok: false`, exactly one error containing the diagnostic
`code` and null `path`, `span` and `phase`, plus empty `warnings`. The
error message is optional. Put any observed rejection `stage` in `result`.
The migration evidence case compares stage and rejection and permits any
nonempty diagnostic code because the candidate defines no code for it.

Carrier selectors are `telex` and `film_hex`. Telex wire is UTF-8 text
with exact line endings. Film wire is contiguous hexadecimal, compared as
bytes. A stream contains `profile`, `profile_explicit`, `projection`,
`projection_explicit`, and ordered `records`. Preserve both explicit
flags and preserve null projection when it is omitted. The runner sends
the full out-of-band pins from the manifest. Missing mapping pins are null.
The unknown-pin case sends an unrecognized revision of forty `f` characters.

| Operation | Fixture inputs | Return in `result` |
| --- | --- | --- |
| `project-source` | `source`, `core_revision`, `mapping_revision`, `profile`, `projection`, `provenance` | On success, ordered `native_addresses` and `records`; on a duplicate decoded header member, a rejection at `stage: "aes"` with `DUPLICATE_KEY`. |
| `encode-carrier` | `carrier`, `mapping_revision`, `film_layout_revision`, `stream` | Canonical `wire`. The source-spelling comparison uses the observed encodings from the two source cases. |
| `decode-carrier` | `carrier`, `mapping_revision`, `film_layout_revision`, `wire` | Fully validated `stream` decoded from the preceding encode call's actual wire. |
| `admit-carriers` | `carrier`, `wire`, `input_mapping_revision`, `route_mapping_revision`, `film_layout_revision` | `native_addresses` on success and `stage` on rejection. A successful legacy Film decode also returns the `stream`, which the runner sends to `encode-carrier` to compare canonical bytes. |
| `validate-records` | `records`, `profile`, `projection`, `mapping_revision`, optional `node_layout_revision` | Empty object on success, `stage` on rejection. |
| `reproject-records` | `records`, `profile`, `projection`, `source_mapping_revision`, `target_mapping_revision`, optional `film_layout_revision` | Reprojected `records` on success, `stage` on rejection. The optional layout pin selects tagged logical records. |
| `decode-film-layout` | Film hex `wire` and `film_layout_revision` | `stream` on success, `stage` on rejection. This layout control selects the kind table independently of any header projection mapping. |
| `verify-migration-evidence` | `carriers` keyed by carrier selector, source and target mapping revisions, `digest_matches`, `mapping_binding_authenticated` | Rejection `stage`. The booleans are inputs to the migration admission decision. |
| `release-staged-transcode` | `records`, `profile`, `projection`, `mapping_revision`, `terminal_validation`, `provisional_output` | Observed `released_bytes` and `discard_staging`. Exercise your staging-supported carrier path and report cumulative bytes made available to consumers at any point in the operation. A later rollback or deletion does not erase earlier release. |

The adapter must obtain its responses by executing the implementation under
test. The runner compares observable results and cannot establish how an
adapter produced its output, verify an authentication mechanism, or observe a
staging sink inside the SUT. A replay adapter can exercise the harness only.

[cases]: ../../conformance/aes-header-cutover-candidate.md
[protocol]: runner-contract.md
