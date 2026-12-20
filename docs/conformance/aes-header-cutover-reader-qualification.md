# AES header cutover 0.1 reader-operation gate

The opt-in reader-operation gate selects 18 read and validation cases from the
[unchanged experimental snapshot 0.1](../../cts/aes/v1/aes-header-cutover-cts.v1.next.json).
The [post-merge reconciliation](aes-header-cutover-canonical-reconciliation.md)
replays this gate after canonical v1 adoption without changing the historical
snapshot or its original receipts.
At the pinned AEON source tree, TypeScript and Rust each passed all 18 cases
with 24 adapter calls. The runner permits only `admit-carriers`,
`validate-records`, and `decode-film-layout` requests to reach the adapter;
it rejects changes to the pinned manifest, suite, or candidate runner and
fails if a selected case or a later runner change attempts an encode or
other writer operation. This is a qualification of those reader operations,
not proof that the adapter contains no writer code or that readers are deployed.

The selection covers the revised interpretation of overlapping bytes, missing,
unknown and mismatched mapping pins, header ancestry and ordering, stale node
tags, and both Film kind tables. The candidate's `overlap-legacy-mode` case
requires canonical Film re-encoding, so this gate excludes it. The previously
[recorded full candidate runs](aes-header-cutover-implementation-results.md)
cover that case with a writer operation. This gate does not independently
qualify positive legacy carrier admission without re-encoding.

| Implementation | Reader operations | Receipt |
| --- | ---: | --- |
| TypeScript AEON AES adapter | 18/18 cases, 24 calls | [TypeScript](../../cts/aes/v1/results/header-cutover-0.1/reader-only/typescript.json) |
| Rust AEON source experiment with pinned AES Rust provider | 18/18 cases, 24 calls | [Rust](../../cts/aes/v1/results/header-cutover-0.1/reader-only/rust.json) |

## Reproduce

Use a CTS checkout containing this reader gate. It was based on CTS main
`5979bb5131cba597d5012347ad6e51ee7e6237d0`; that base alone does not
contain the gate. The manifest, suite and original candidate runner remain unchanged.
Set `CTS_CHECKOUT` to the CTS checkout and `AEON_CHECKOUT` to AEON
`6428420318f518089fa976aa47f3b3439d6137c1` or its tree-identical merge
`667135dc2fe47d50128a7db8eeb9b9717db51a2f`. Build both adapters from that
checkout, then run from the CTS checkout:

```sh
cd "$AEON_CHECKOUT/implementations/typescript"
corepack pnpm --filter '@altopelago/aeon-aes...' build
cd "$AEON_CHECKOUT"
cargo build --locked --manifest-path implementations/rust/Cargo.toml \
  -p aeon-header-cutover-source-experiment --example header_cutover_source_cts
cd "$CTS_CHECKOUT"
python3 -m runners.aes_header_cutover_reader_gate --check
python3 -m runners.aes_header_cutover_reader_gate \
  --sut "node $AEON_CHECKOUT/scripts/aes-header-cutover-reader-cts.mjs"
python3 -m runners.aes_header_cutover_reader_gate \
  --sut "$AEON_CHECKOUT/implementations/rust/target/debug/examples/header_cutover_source_cts"
```

`--check` verifies the selected case inventory without a SUT. The runner
inherits the candidate lane's POSIX process isolation, five-second default
per-call deadline, and 32,768-byte request and response caps. Exit 0 reports
`reader-artifacts-validated` or `reader-candidate-passed`; exit 1 reports a
case mismatch; exit 2 reports a harness or adapter error. The receipts include
exact input hashes, adapter source hashes and observations. Both runs used
Python 3.14.3, Node 24.22.2, pnpm 10.34.4, and Rust/Cargo 1.93.1 on Darwin
25.3.0 arm64.

## Limits and next gate

The gate is a candidate-only result and keeps `stable_conformance_claim: false`.
It does not test a deployed reader, signed mapping commitments, migration claim
issuance, or a reader-only binary. The original gate did not change any
published mapping. Canonical AES, Telex and Film v1 now adopt the revision;
POEM v1 keeps its historical pin. Film durable writers remain gated on deployed
and compatibility-reviewed readers. ADTP stays on hold.
