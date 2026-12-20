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
`stable_conformance_claim=false`. The existing TypeScript and Rust adapter
results in the reconciliation document were run against the earlier proposal
target; they are not qualification for this target. Independent implementations
must recognize the merged revision and pass this target before a stable claim
can be considered. Deployed reader, migration-integrity and durable-writer
gates remain separate. POEM v1 and ADTP remain on hold.
