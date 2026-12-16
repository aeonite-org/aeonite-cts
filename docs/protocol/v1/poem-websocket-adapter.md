# POEM snapshot 0.1 WebSocket adapter

The public WebSocket runner uses the ten payloads pinned by the
[frozen WebSocket manifest](../../../cts/poem/v1/snapshots/0.1/corpus/vectors/websocket/manifest.json).
It requires Python 3.12 or later on POSIX, the pinned transport library,
a local Git checkout with the specification revision, and trusted IPv4 loopback.

```sh
python3 -m pip install -r runners/requirements-poem-websocket.txt
python3 runners/run_poem.py --specs-root ../aeonite-specs \
  --snapshot poem-cts-v1-snapshot-0.1 --transport websocket \
  --sut 'python3 adapter.py' --cwd /path/to/implementation
```

Use the environment, timeout and invocation options in the
[HTTP adapter contract](poem-http-adapter.md#process-protocol). The runner
starts a fresh adapter process per case. Inputs and outputs use the same
newline-delimited JSON envelopes and output limits. The WebSocket methods
must use the implementation's actual POEM transport and application API.
Keep the adapter and its helpers in the runner-managed process group.

## Listener cases

The runner sends `ws-listen` with `fixture.service` set to `read`,
`mutation` or `one-way`. In the one-way case the fixture also carries
`capacity: 1` and `startPaused: true`. Set up a server on an ephemeral
`127.0.0.1` port and report `result: {"port": <integer>}` when accepting
connections. Use the wire binding at `ws://127.0.0.1:<port>/poem` with
subprotocol `poem.telex.v1` and no negotiated extensions.

Use the reference application setup from the
[HTTP contract](poem-http-adapter.md#listen-and-observe). For reads, return
`café` for `welcome` and record every lookup. For mutations, start with
a fresh persisted counter at zero. For one-way, start a paused FIFO and
record actual job starts. The runner checks complete WebSocket messages
for both message type and exact bytes.

- The read case sends the frozen read initiation and expects its binary
  application terminal.
- The mutation case sends the frozen increment initiation and expects its
  binary commit terminal.
- The handoff case sends the HTTP one-way specimen without an interaction
  ID, then a valid WebSocket handoff on the same socket. It substitutes
  `probe` for the valid handoff's body value so the observed job
  distinguishes the two initiations. The first application message must
  be the exact text `accepted`. A second connection sends the original
  frozen WebSocket initiation and must receive the exact text `full`
  while the same FIFO remains paused.

After closing the tested exchanges, the runner sends `ws-observe` with
a fresh `fixture.observationId` and closes stdin. Echo that ID and report
the following fields in `result`.

| Field | Observation |
| --- | --- |
| `lookups` | Ordered keys requested from the handler. Use an empty array for unused hooks. |
| `revision` | For mutation, stop the listener and reopen the same counter store to read the persisted revision as a decimal string. Use null for other services. |
| `jobsBeforeResume` | For one-way, snapshot actual work started while paused at `ws-observe`. Use null for other services. |
| `jobs` | For one-way, resume, wait for the admitted work, send a distinct marker through the listener, and wait for the marker callback. Return all tested jobs observed before the marker in order. Omit the marker itself. Use an empty array for other services. |

Release the listener and its resources before exiting zero.

## Initiator cases

The runner opens a scripted listener and sends `ws-connect` with
`fixture.port`, `fixture.service` and `fixture.interactionId`. Connect
using the actual POEM initiator. Use the supplied UUIDv4 for one outbound
call and configure the same read handler so the peer can receive reads on
the connection. Invoke read with key `welcome`, increment the counter,
or send one-way message `café`, according to the requested service.
The connection itself signals readiness. Do not emit a separate
readiness envelope. Handle `ws-observe` while the operation can continue
to process WebSocket messages.

The runner expects the exact frozen binary initiation and then drives
the corresponding response.

| Case | Scripted exchange |
| --- | --- |
| `initiator-duplex-read` | While the outbound read is pending, send the same frozen read initiation in the opposite direction on the same socket. Require its exact binary response before sending the outbound read's application terminal. |
| `initiator-protocol-error` | Send the exact correlated binary protocol-error terminal. |
| `initiator-commit` | Send the exact correlated binary increment terminal. |
| `initiator-handoff-accepted` | Send the text `full` specimen with an extra LF and the valid `full` payload in a binary message, then send the valid text `accepted` acknowledgement. |
| `initiator-handoff-full` | Send the exact valid text `full` acknowledgement. |

Reply to `ws-observe` with the matching `observationId`, ordered actual
`lookups`, and `outcome` from the initiator call. Normalize a terminal
to `{"kind":"application","body":[...]}` with exact ordered
`path`, `kind`, `value` records, or
`{"kind":"protocol-error","errorId":"..."}`. Normalize handoff outcomes
to `{"kind":"handed-off"}` or `{"kind":"rejected","reason":"full"}`.
If the call completes with an unknown outcome, report
`{"kind":"unknown","reason":"..."}`. Close the peer before exiting zero.
The runner checks for any extra application messages before accepting the case.

## Receipt and limits

The runner verifies the stable manifest, specification and all corpus
assets before launching an adapter. The receipt carries
`coverage: "websocket-vectors-v1"` with eight case rows that exercise
all ten frozen payloads. Pass and error exit semantics match the HTTP
adapter. The runner limits complete inbound WebSocket messages to
16,384 bytes and applies the per-case deadline to adapter, handshake and
message waits. `acceptanceQualification` remains false. The public cases
cover the live exchanges above. Use the [staged WebSocket adapter](poem-websocket-staged-adapter.md)
for deadline boundaries, reconnect and lost-response cases.
