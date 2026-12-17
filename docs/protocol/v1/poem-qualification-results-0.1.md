# POEM public qualification results for snapshot 0.1

The pinned TypeScript and Rust references each passed all 59 required
public cases with zero skips. The runs used the full HTTP/1.1 and WebSocket
scope over trusted IPv4 loopback.

| Reference | Result | Adapter input SHA-256 |
| --- | --- | --- |
| TypeScript | [59 passed](../../../cts/poem/v1/qualification/receipts/typescript-0.1.json) | `adeb32c7434cd970aa3fb5d9e4648d3e33f6bdb13d69f7441839a268af0cc1b9` |
| Rust | [59 passed](../../../cts/poem/v1/qualification/receipts/rust-0.1.json) | `ea4adbd856c605ffea996dd7c4e7e6e80b72b12f6ceeb55e270ae1fe23719b45` |

Both receipts record implementation revision
`33b2809f9eaead478a3eb6f3040c4555710c1134` and wire specification revision
`7949e346e83a3ba7d378664ef2444c69ef12b3ae`. We reproduced the receipts using
CTS runner revision `6158eec1aa6545d4902f343704d90cc4700e3259`. The receipts
record the runner sources digest
`49f60633da3539af2faff125776b91cbbe170a0aab7c15289f7d4a057dc1ee56`.
[Qualified POEM source](https://github.com/AltoPelago/poem/tree/33b2809f9eaead478a3eb6f3040c4555710c1134) ·
[Pinned CTS runner](https://github.com/aeonite-org/aeonite-cts/tree/6158eec1aa6545d4902f343704d90cc4700e3259) ·
[Qualification plan](../../../cts/poem/v1/qualification/0.1.json)

The `referenceRevision` field records the original revision in the frozen
snapshot. Its tree-identical public counterpart is
`a8077c3487584eda509e35e635ed8918f9e0c05f`. The `implementationRevision`
field identifies the actual build in the two qualification receipts.
[Public replay source](https://github.com/AltoPelago/poem/tree/a8077c3487584eda509e35e635ed8918f9e0c05f) ·
[Gate guide](poem-qualification-0.1.md)

The native builds used Node.js 24.22.2 and Rust/Cargo 1.93.1 with the
locked libraries. The runner used Python 3.14.3 and websockets 16.0.
The adapters exercised native HTTP and WebSocket traffic, service
callbacks, and persisted counter observations. The staged deadline
cases used controlled clocks and test-only scheduled-expiry controls.
The results apply to the pinned sources, declared adapter inputs and
recorded loopback cases.

The public POEM checkout provides a verifier that builds both pinned
adapters and runs the gate. To invoke the gate directly, use the pinned
CTS runner above with the native adapter command and input digest.
An independent build supplies its own command and revision identifiers.
[Reproduce the POEM receipts](https://github.com/AltoPelago/poem/blob/c00444e69b17cfa20afb2015e2e169aa87a7c8f5/docs/public-cts.md)

```sh
python3 runners/run_poem.py --specs-root ../aeonite-specs \
  --snapshot poem-cts-v1-snapshot-0.1 --qualify full \
  --sut "$ADAPTER_COMMAND" \
  --implementation-revision 33b2809f9eaead478a3eb6f3040c4555710c1134 \
  --adapter-revision "$ADAPTER_REVISION" > qualification.json
```

## Run the public adapter example

From a clean CTS checkout with the public specifications checkout
alongside it, run the example with Python 3.12 or later and trusted IPv4
loopback. It uses only the Python standard library.

```sh
python3 examples/poem/http_read.py --specs-root ../aeonite-specs
```

The example launches a fresh adapter process, validates the canonical
POEM read on a real HTTP listener, looks up `welcome`, and encodes
`café` with the request's interaction ID. The existing HTTP runner
compares the resulting status, representation, bytes, and observed
lookup against the frozen `http/single-read` case. The adapter constructs
the response from the parsed request and its own lookup data. The
example receipt reports that one case and carries
`acceptanceQualification: false`.
[Runnable example](../../../examples/poem/http_read.py) · [HTTP adapter contract](poem-http-adapter.md)
