# POEM snapshot 0.1 WebSocket session adapter

The public session profile checks correlation, replay, and queue admission
over actual WebSocket connections. It uses the frozen snapshot 0.1 and the
same POSIX, Python, loopback, and pinned transport requirements as the
[WebSocket vector runner](poem-websocket-adapter.md).

```sh
python3 runners/run_poem.py --specs-root ../aeonite-specs \
  --snapshot poem-cts-v1-snapshot-0.1 --transport websocket --session \
  --sut 'python3 session_adapter.py' --cwd /path/to/implementation
```

The runner verifies the stable manifest, specification, and corpus before
launching the adapter. It derives the case messages from the frozen read,
handoff, and acknowledgement fixtures by substituting valid UUIDv4 values
and distinguishable application strings. Use a separate process for each
case and the line-delimited JSON [staged protocol](poem-websocket-staged-adapter.md#process-and-stages).
Each command has a fresh `fixture.stageId`. Echo it in the result. Keep
the real POEM peers processing wire traffic while receiving commands.

## Initiator cases

| Operation | Fixture fields besides `stageId` | Result fields besides `stageId` |
| --- | --- | --- |
| `ws-stage-connect` | `connectionId`, `port` | None. Connect a fresh native peer named by `connectionId` to `ws://127.0.0.1:<port>/poem` and wait for upgrade. Configure it to respond to a reciprocal read of `welcome` with `café`. |
| `ws-stage-begin` | `connectionId`, `operationId`, `interactionId`, `service`, `timeoutMs` | None. Invoke the native operation on the named, existing peer and acknowledge its launch without waiting for settlement. Use the given UUID and native deadline. For `read`, read `welcome`. For `one-way`, send `café`. |
| `ws-stage-result` | `operationId` | `outcome`. Wait for the actual named operation and return its normalized result. |
| `ws-stage-inspect` | None | `outcomes` maps every launched `operationId` to its actual result or null while pending. `jobs` is an empty array in initiator cases. |
| `ws-stage-finish` | None | `outcomes` and `jobs`, in the same shape as inspect, after closing the peers and finishing case work. The runner closes stdin and checks the final envelope and zero exit. |

Use the [WebSocket result shapes](poem-websocket-adapter.md#initiator-cases).
Normalize a native refusal to send a reused identifier to
`{"kind":"refused","reason":"reused-id"}`. The adapter must call its real
initiator for the replay attempts and report the native result. The
runner checks which messages actually leave the socket.

- **Out-of-order replies.** Start two reads on one socket and observe both
  initiations before replying. Return the second result first and verify
  that the first read is still pending. Then complete the first read with
  a different result.
- **Wrong connection.** Start a read and a handoff on one socket. Send a
  matching binary terminal and a text `full` acknowledgement on the other
  socket. A reciprocal read on that other socket establishes receive
  progress before observing that both original operations are pending.
  Start a separate read and handoff on the second socket using the same
  UUIDs while the originals are still pending. Results on the second
  socket must settle only its operations. Finally deliver distinct
  results on the first socket to settle the two originals.
- **Outbound and terminal replay.** Settle a read and a handoff, then call
  the native client with the same identifiers, including reuse across
  policies. Each attempt must be refused without another initiation.
  Start fresh operations and inject the old terminal and acknowledgement.
  A reciprocal read on the same socket also reuses an outbound identifier
  in the inbound direction. Check the fresh waits remain pending and the old
  results remain settled before sending the valid replies.

## FIFO cases

| Operation | Fixture fields besides `stageId` | Result fields besides `stageId` |
| --- | --- | --- |
| `ws-stage-listen` | `service: "one-way"`, `capacity: 2`, `startPaused: true`, `holdJobs: true` | `port`, the ephemeral IPv4 loopback port of a real listener. Use one FIFO across its connections. Each actual job callback records its start and waits for its release stage. |
| `ws-stage-resume` | None | None. Resume the paused FIFO without waiting for a held callback to finish. |
| `ws-stage-job` | `index`, zero-based | `job`, the actual string for the callback at the specified start index. Wait for that callback to begin. |
| `ws-stage-complete` | `index`, zero-based | None. Release the held callback at that index so the FIFO can run the next admitted job. |
| `ws-stage-inspect` | None | `jobs` lists actual starts in order. `outcomes` is an empty object in FIFO cases. |
| `ws-stage-finish` | None | `jobs` and `outcomes` in the same shape as inspect, after shutdown. Complete the released callbacks and close the listener. |

- **Inbound replay.** Admit two jobs and observe the third receive
  `full` on the same socket. Free one slot. Replay both the previously
  admitted identifier and the identifier declined for saturation while
  space is available. The next fresh request on that socket must receive
  the sole acceptance. Verify that using the admitted identifier on the
  other socket can admit new work. Check the exact callback sequence.
- **Shared queue saturation.** Hold the active callback, then send two
  competing handoffs over separate sockets. Exactly one receives
  `accepted` and the other receives `full` on its originating socket.
  Either can win the race. Release the active job and verify the winner
  starts next. Then verify that a fresh marker is admitted and eventually
  runs, with no rejected job started.

## Receipt and limits

The receipt carries `coverage: "websocket-session-v1"` and five cases.
Every case must pass for exit zero. The runner checks exact messages,
including their WebSocket text or binary kind, and drains the tested
sockets for extra messages at close. Each result line is bounded to
32,768 bytes and each WebSocket message to 16,384 bytes. The real-time
case deadline applies through process exit. The staged observations
depend on instrumentation of actual native outcomes and work callbacks.
The receipt retains `acceptanceQualification: false`.
