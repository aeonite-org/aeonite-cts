# POEM snapshot 0.1 staged HTTP client adapter

Use the staged runner to exercise a POEM HTTP/1.1 initiator against a
scripted IPv4 loopback responder. It verifies the
[stable snapshot](../../../cts/poem/v1/poem-cts.v1.snapshot-0.1.json) and pinned
specification before running any adapter. Use Python 3.12 or later on POSIX
and a local `aeonite-specs` checkout containing the pinned Git objects.

```sh
python3 runners/run_poem.py --specs-root ../aeonite-specs \
  --snapshot poem-cts-v1-snapshot-0.1 \
  --sut 'python3 adapter.py' --cwd /path/to/implementation \
  --transport http --staged
```

Implement the [HTTP adapter process protocol](poem-http-adapter.md#process-protocol).
The runner launches one process per case. Each command uses an operation with
the prefix `http-stage-`, and its fixture includes a fresh `stageId`.
Echo that ID in the result. The runner compares the other result fields
and requires the final response followed by clean process exit.

## Operations

| Operation suffix | Fixture fields besides `stageId` | Expected result fields |
| --- | --- | --- |
| `start` | `port`, `service`, `clock`, `timeoutMs`, and, for manual clock cases, `expiry` | None. Launch one native client operation in the background and acknowledge without waiting for its result. |
| `clock` | `elapsedMs` | None. Move the initiator's monotonic clock to the given elapsed time relative to the start of its deadline. |
| `inspect` | None | `outcome`, `revision`, `jobs`. Return the current observation without waiting for an outcome. |
| `result` | None | `outcome`. Wait for the original native client operation to settle and report its result. |
| `listen` | `service` and, for one-way, `capacity: 1`, `startPaused: true` | `port`. Start a real responder on an ephemeral IPv4 loopback port, ready to accept requests. |
| `release` | None | `jobs`. Resume the paused FIFO and wait for the original job callback. Report actual started jobs in order. |
| `finish` | None | `outcome`, `revision`, `jobs`. Close the client, drain and close the listener if opened, and report the final observations. Finish all case work before exit, including any scheduled retries. |

For `start`, use the implementation's native client against
`http://127.0.0.1:<port>/poem`. The service is `read` for key `welcome`,
`mutation` for an increment, or `one-way` for handing off `café`.
The runner verifies the HTTP/1.1 request line, authority, representation
and canonical fixture body. It accepts one Content-Length or chunked framing.
A single-response request may choose its own valid UUIDv4. A one-way
request may omit the identifier or include a canonical UUIDv4 in its POEM
header. The runner correlates response fixtures with the actual identifier
on the exchange.

Use `clock: "native"` for cases without a staged deadline.
For `clock: "manual"`, start the operation at elapsed zero using
`timeoutMs: 30000`. Control the initiator's clock and expiry scheduling
through test hooks in the actual implementation. For `expiry: "held"`,
suppress the scheduled expiration callback or timer race so the normal
receive path decides the cutoff. For `expiry: "enabled"`, let the normal
expiry path run when the clock advances. Keep wire parsing and settlement
logic active in both modes. The code under test supplies the outcome.
The adapter must use its native result and must not calculate it from the
stage or case ID.

`outcome` is null while pending. Normalize the settled outcome to
`{"kind":"application","body":[...]}` for the read, `{"kind":"handed-off"}`
for a valid acknowledgement, or `{"kind":"unknown","reason":"..."}`.
The tested unknown reasons are `timeout`, `representation` for a malformed
reply, and `transport` for an exchange that ends before any final response.
Application records use the same normalized fields as the HTTP decoder.

In mutation loss cases, report the decimal `revision` by opening an
independent connection to the backing store. Start at zero. After
shutting down the responder and closing its store in `finish`, reopen it
to obtain the final revision. Report null for `revision` in other cases.
Report an empty `jobs` array unless there are actual one-way service effects.

## Scenarios

- **Matching response versus deadline, both policies.** After seeing the
  initiation, the runner sends an informational response and requires pending
  state. It holds scheduled expiry, advances the clock to one millisecond before,
  exactly at, or one millisecond after the cutoff, and checks that the
  operation is still pending before sending the matched read result or
  bodyless 204. Only the before-cutoff response succeeds.
- **Timer first, both policies.** The normal timer settles the operation while
  its final response is still withheld. The runner attempts late delivery and
  checks that the timeout remains settled. Expiry may have already closed the
  client connection.
- **Invalid completion.** The runner sends two identical application terminals
  or an application terminal and a protocol-error terminal in one HTTP 200
  body. Both make the body invalid. It separately sends a 204 with a forbidden
  representation header to the one-way initiator.
- **Loss after service action.** The runner relays the real client's initiation
  to its real responder and verifies the exact reply without forwarding it.
  An independent store observation must see revision one before the runner
  ends the initiating response stream. For one-way it proves that a distinct
  job receives 503 while the original job occupies the paused FIFO slot. The
  initiator must report unknown transport. The reopened store must still show
  one increment, or, for one-way, resuming the queue must run the original
  job once. The runner checks for additional client connections or bytes on
  the original exchange through adapter exit.

The receipt reports `coverage: "http-staged-v1"` and 13 case results.
`sut-passed` and exit zero require every case to pass. Exit one reports
mismatches or adapter errors. The runner's real-time deadline (10 seconds
by default, up to 60 via `--timeout`) covers process startup, the script,
and exit. It limits an adapter envelope and each readable HTTP exchange to
32,768 bytes and HTTP bodies to 16,384 bytes. Use trusted loopback and keep
implementation helpers in the adapter process group. The result relies on
the adapter's clock, service and shutdown observations and retains
`acceptanceQualification: false`.
