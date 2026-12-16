# POEM snapshot 0.1 staged WebSocket adapter

Run the eleven public lifecycle cases with the same POSIX, Python, local
specification checkout and pinned WebSocket transport dependency as
the [WebSocket vector runner](poem-websocket-adapter.md).

```sh
python3 runners/run_poem.py --specs-root ../aeonite-specs \
  --snapshot poem-cts-v1-snapshot-0.1 --transport websocket --staged \
  --sut 'python3 staged_adapter.py' --cwd /path/to/implementation
```

The runner checks the stable assets and specification before invoking
an adapter. The original snapshot files stay frozen. The staged cases
use those wire bytes and the [wire contract](https://github.com/aeonite-org/aeonite-specs/blob/7949e346e83a3ba7d378664ef2444c69ef12b3ae/sources/poem/v1/poem-wire-v1.aeon).
Two derived messages preserve the format of their frozen originals. The
replacement connection's read returns `fresh`. The FIFO capacity probe
uses a distinct UUIDv4 and the string `probe`.

## Process and stages

Use one process per case, UTF-8 line-delimited JSON envelopes, and the
existing `--cwd`, `--env` and `--timeout` options. The runner enforces
its per-case deadline independently of protocol clocks. Every command
carries `lane: "poem"`, its `case_id`, an `operation` name, an empty
`policy` object, and `fixture` containing a new `stageId` plus any
fields below. Return a successful CTS envelope with the matching
`result.stageId` and the specified result fields. Flush each line.
Use the actual implementation for wire traffic, outcomes and
observations. Keep processing WebSocket traffic while waiting for
commands and reporting stages.

| Operation | Fields in `fixture` besides `stageId` | Fields in `result` besides `stageId` |
| --- | --- | --- |
| `ws-stage-listen` | `service` is `mutation` or `one-way`. For one-way, `capacity: 1` and `startPaused: true` | `port`, an ephemeral IPv4 loopback port. Start a fresh persisted counter at zero for mutation, or one capacity-one paused FIFO for one-way. |
| `ws-stage-start` | `port`, `service`, `interactionId`, `timeoutMs`, and `clock` with value `manual` or `native`. Manual clock cases also set `expiry` to `held` or `enabled`. | No other fields. Create a fresh actual initiator peer and start one operation without awaiting settlement. Read `welcome`, increment once, or hand off `café` according to the service. |
| `ws-stage-clock` | `elapsedMs` | No other fields. Advance the actual initiator's test monotonic clock to the specified offset relative to starting that operation. |
| `ws-stage-inspect` | None | `outcome` is null while pending or the actual normalized result when settled, `revision` is the visible decimal string from an independent observer of the live store or null if unused, and `jobs` lists actual worker starts so far. |
| `ws-stage-result` | None | `outcome` from the actual initiator call. Use the [public WebSocket result shapes](poem-websocket-adapter.md#initiator-cases). |
| `ws-stage-release` | None | `jobs`, all actual worker starts after releasing and draining the previously paused queue. |
| `ws-stage-finish` | None | `revision`, the actual value after shutting down the mutation listener and reopening the same backing store, or null if unused. `jobs`, all actual worker starts at shutdown, or an empty array if unused. Close peers and release all resources. The runner closes stdin, then checks this final envelope and the adapter's zero exit. |

With `clock: "manual"`, keep the monotonic clock used by the actual
POEM operation at its start time until told to advance. Advancing must
take effect before replying to `ws-stage-clock`. With `expiry: "held"`,
defer the operation's scheduled expiration through delivery of the
matching message. The runner confirms the operation is still pending
after advancing the clock. The actual receive path must then decide
whether the matching result is eligible. With `expiry: "enabled"`,
allow the real expiration path to settle when the manual clock reaches
the cutoff. Use clock and timer test facilities in the implementation.
Computing a replacement result in the adapter cannot exercise the
implementation's settlement logic.

## Scenarios

| Cases | What the runner observes |
| --- | --- |
| Read and one-way matching message before, at and after the deadline | Hold scheduled expiry. Validate the exact outbound initiation, then advance to 29,999, 30,000 or 30,001 ms for a 30,000 ms cutoff. Check the wait is still pending and deliver the exact matching binary read terminal or text acknowledgement. Success is required before cutoff, and unknown timeout at and after cutoff. |
| Read and one-way timer first | Enable scheduled expiry. Advance the actual clock one millisecond past the cutoff and require unknown timeout before sending the matching message. If expiration closes the socket, the actual timeout outcome still determines the case. |
| Reconnect | Drop the first transport with a read pending and require unknown transport. Explicitly start a new connection, reuse the same frozen UUID, and deliver a distinguishable new result. Require that result on the new peer and count exactly the two deliberate connection attempts. |
| Lost commit reply | Observe counter zero, forward the exact increment to the native listener, withhold its exact committed terminal, and independently observe revision one while the sender remains pending. Drop the sender transport and require unknown transport. Verify revision one after reopening and a single sender connection attempt. |
| Lost handoff acknowledgement | Forward the exact handoff to a paused native FIFO and withhold the valid acceptance. Before disconnect, a distinct capacity probe must receive its exact `full` response. Drop the still-pending sender's transport and require unknown transport. Close the relay connection to the listener, then release and drain the paused worker. Verify exactly one `café` job and no `probe` job. Count one sender connection attempt. |

The runner compares actual wire message kinds and bytes, and checks
for additional initiator messages on the tested sockets. The receipt
uses `coverage: "websocket-staged-v1"`. The case and command output
limits are the same as for the public vector runner. The receipt retains
`acceptanceQualification: false`. Test clock and service observations
are trusted adapter instrumentation. ADTP stays on hold.
