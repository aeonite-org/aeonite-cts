# POEM snapshot 0.1 HTTP adapter

The public runner exercises an independently supplied POEM decoder and
HTTP/1.1 listener using the frozen snapshot 0.1 bytes. It needs a local
`aeonite-specs` checkout containing the pinned Git objects, Python 3.12
or later on POSIX, and trusted IPv4 loopback. Start the adapter with the
implementation and dependencies already available.

```sh
python3 runners/run_poem.py --specs-root ../aeonite-specs \
  --snapshot poem-cts-v1-snapshot-0.1 \
  --sut 'python3 adapter.py' --cwd /path/to/implementation
```

Use repeatable `--env KEY=VALUE` for adapter environment overrides. The runner
parses shell-style quoting in `--sut` and executes the resulting argument list
directly. The default deadline is 10 seconds per case, from process startup through
exit. Set `--timeout` to a positive number of seconds up to 60 to accommodate
startup costs. This deadline belongs to the harness. The implementation applies
its own POEM clocks.

## Process protocol

The runner starts one fresh process per case. Use UTF-8 JSON objects terminated
by LF on stdin and stdout. Flush each output envelope so the runner can proceed.
Send logs to stderr. Each input carries `lane: "poem"`, the `case_id`, an
`operation`, a `fixture`, and an empty `policy` object. Each successful output
carries `ok: true`, `errors: []`, `warnings: []`, and a `result` object. The
runner ignores warnings and extra top-level output fields. It compares normative
`result` objects with exact keys and values. Array order matters.

### Decode

The runner sends one input, then closes stdin. The adapter decodes the
base64 value of `fixture.bytes` to the original bytes and invokes its actual
POEM message decoder. The fixture may contain invalid UTF-8.

```json
{"lane":"poem","case_id":"decode/one-way-invalid-utf8.bin","operation":"decode","fixture":{"bytes":"<base64>"},"policy":{}}
```

Return exactly one of the normalized forms in the
[frozen HTTP manifest](../../../cts/poem/v1/snapshots/0.1/corpus/vectors/http/manifest.json).
An accepted message has `policy` and `role`. Include `interactionId` when
present and include `body` records in order, or `errorId` for a protocol error.
Each body record uses its `path`, `kind`, and string `value`. A rejected
message has `reason` and the validated `interactionId` when available.
Leave absent optional fields out of the result. A decoded rejection is a
successful adapter observation.

```json
{"ok":true,"errors":[],"warnings":[],"result":{"rejection":{"reason":"representation"}}}
```

### Listen and observe

The HTTP cases extend the [base runner contract](runner-contract.md) with
two phases in the same process so the runner can exercise the listener
over the actual transport. First start the requested listener on
`127.0.0.1` with an ephemeral port. Report the port after it is accepting
connections.

```json
{"lane":"poem","case_id":"http/single-read","operation":"listen","fixture":{"listener":"read","discloseProtocolErrors":false},"policy":{}}
{"ok":true,"errors":[],"warnings":[],"result":{"port":59123}}
```

The runner sends one `POST /poem` with the frozen body, the manifest media
type, its exact Content-Length, and `Connection: close`. The listener
must close that exchange after its final response. The runner checks HTTP/1.1,
the final status, one matching media type or its absence, and the complete
response body bytes. It accepts case-insensitive ASCII media type spelling
and verifies the absence of content coding and of body framing on a 204.
Final response framing may use a single Content-Length, chunked encoding,
or connection close as applicable. Interim responses only precede the final
response. An upgrade fails the exchange.

After a matching wire exchange, the runner sends `observe` with the actual
final status and a fresh `observationId`, then closes stdin. If the wire check
fails, the runner tears down the adapter without sending `observe`. Return
the same `observationId` alongside actual service effects gathered through
the implementation's handler and storage hooks.

| Listener | Setup and observation |
| --- | --- |
| `read` | Configure `discloseProtocolErrors` as requested. Set up a lookup that returns `café` for `welcome` and records every key requested in order. Report those keys in `lookups`. |
| `mutation` | Configure `discloseProtocolErrors` as requested. Start with a fresh persisted counter at zero. Stop the listener, close the counter and reopen the same backing store to observe `revision` as a decimal string. |
| `one-way` | Start a fresh paused FIFO of capacity one. At `observe`, record any work already started in `jobsBeforeResume`. For a 204, resume and wait for the admitted job before sending a distinct marker through the listener. For a rejection, admit the marker while paused, then resume. Wait for the marker callback and report all tested jobs observed before the marker in `jobs`, in order. The marker itself is omitted. |

Report empty arrays for unused `lookups` or `jobs`, null `revision` for
non-mutation listeners, and null `jobsBeforeResume` for non-one-way listeners.
Close the listener, release case resources and exit zero after reporting.
The adapter should use the fixture to select setup and use its actual
decoder, HTTP listener and protected effects to gather observations.

```json
{"lane":"poem","case_id":"http/single-read","operation":"observe","fixture":{"status":200,"observationId":"5662a4137f569a02a26c1db60d0b8f8f"},"policy":{}}
{"ok":true,"errors":[],"warnings":[],"result":{"observationId":"5662a4137f569a02a26c1db60d0b8f8f","lookups":["welcome"],"jobs":[],"revision":null,"jobsBeforeResume":null}}
```

## Receipt and limits

The runner verifies the stable manifest, specification and all corpus
assets before starting the adapter. The public execution covers 12 decoder
cases and 10 HTTP listener cases. The receipt carries `coverage: "http-vectors-v1"`
and one row per case. A wrong observation is a `mismatch`. Malformed adapter
output, invalid HTTP framing, exceeded limits and nonzero adapter exit are
`adapter-error`. Missing the case deadline fails that case and the runner
terminates its process group. Keep adapter helpers in that process group.
Each result line and the complete HTTP response have a 32,768-byte limit.
The HTTP body has a 16,384-byte limit.

`sut-passed` and exit zero indicate all 22 cases passed. Any failed case
gives `sut-failed` and exit one. Use `--check` to verify pins without
running an adapter and `--reference-root` for the separately pinned native
replay. The public result retains `acceptanceQualification: false`. The
[WebSocket adapter](poem-websocket-adapter.md) covers its own frozen exchanges.
The [staged HTTP client adapter](poem-http-staged-adapter.md) exercises
initiator deadlines, invalid completion and loss after service action.
