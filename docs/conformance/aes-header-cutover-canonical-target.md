# AES header cutover canonical target

This opt-in target pins the merged canonical AES, Telex, Film, compatibility and
integrity sources at `aeonite-specs@08397dcbd5a77ab3357906befac4757b9c07496e`.
The [manifest](../../cts/aes/v1/aes-header-cutover-canonical-cts.v1.next.json)
records each source digest. It reuses the 37-case suite from experimental 0.1;
the historical manifest, suite, runner and receipts retain their original bytes.

```sh
python3 runners/run_aes_header_cutover_canonical.py --check
python3 runners/run_aes_header_cutover_canonical.py --sut 'path-to-one-shot-adapter'
```

The runner selects the canonical mapping revision for the revised side of each
case and rejects the earlier proposal revision in that role. Film layout and
Core revisions remain independent pins. The target reports
`stable_conformance_claim=false`. At `AltoPelago/aeon@d417307f484006cd1f50061161d6baf5fdd8f21c`,
the TypeScript and Rust one-shot adapters each passed 37/37 cases and 139 calls.
Their [TypeScript](../../cts/aes/v1/results/header-cutover-0.2/typescript.json)
and [Rust](../../cts/aes/v1/results/header-cutover-0.2/rust.json) raw reports are
byte-identical (SHA-256
`d2e6a0e6aeefa6bbc72d290fe8d792a027ba824bc39158aca9d16d5217d967de`)
because case statuses match. The Rust adapter pins
`AltoPelago/aes@f1785beed9ebced5f19dd54bd2f74dfe2d3cebf9`. Exact build
commands and runtime limits are in the [AEON qualification record](https://github.com/AltoPelago/aeon/blob/d417307f484006cd1f50061161d6baf5fdd8f21c/docs/implementations/aes-header-cutover-canonical-cts.md).

The qualification covers experimental one-shot adapters. Deployed reader,
migration-integrity and durable-writer gates remain separate. POEM v1 and ADTP
remain on hold.
