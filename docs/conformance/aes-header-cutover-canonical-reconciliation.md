# AES header cutover: canonical v1 reconciliation

[aeonite-specs PR #107](https://github.com/aeonite-org/aeonite-specs/pull/107) merged the plane-relative AES header mapping into the canonical [AES events](https://github.com/aeonite-org/aeonite-specs/blob/08397dcbd5a77ab3357906befac4757b9c07496e/sources/aes/v1/aes-events-v1.aeon), [Telex](https://github.com/aeonite-org/aeonite-specs/blob/08397dcbd5a77ab3357906befac4757b9c07496e/sources/aes/v1/telex-aes-v1.aeon), and [Film](https://github.com/aeonite-org/aeonite-specs/blob/08397dcbd5a77ab3357906befac4757b9c07496e/sources/aes/v1/film-aes-v1.aeon) v1 sources. The merge is `08397dcbd5a77ab3357906befac4757b9c07496e`, tree `7f4dce2f36cd3f9831565841fd588e3fd6d51df9`. The [machine-readable verification record](../../cts/aes/v1/results/header-cutover-0.1/canonical-reconciliation.json) pins SHA-256 for those three sources, the compatibility and integrity contracts, the unchanged CTS inputs, implementation sources, and four raw run results.

## Contract comparison

| Canonical v1 rule at the merged pin | Existing CTS 0.1 controls |
| --- | --- |
| Remove the native `$.<"aeon">` selector and keep decoded members; shorthand and structured headers agree. | `unquoted-shorthand`, `structured-shorthand-equivalent`, `equivalent-header-spellings` |
| A literal header member `"aeon:poem"` remains `header=$.["aeon:poem"]`; a quoted body key remains `path=$.["aeon:poem"]`. | `structured-literal-prefix`, `quoted-body-key`, `literal-header-and-body`, `quoted-body-header` |
| An empty first header member is allowed under the selected Core rule and cannot be represented in the legacy prefixed mapping. | `empty-header-member`, `empty-header-unrepresentable-in-legacy` |
| The exact input and route mapping pins precede semantic interpretation; overlapping bytes do not identify the mapping. | `overlap-revised-literal-mode`, `missing-input-mapping`, `missing-route-mapping`, `unknown-input-mapping`, both mismatch cases |
| Telex v1 keeps its framing; Film v1 keeps its preamble and selects header plane by control bit. Film layout and AES header mapping pins are independent. | Exact Telex and Film bytes on source cases; four `decode-film-layout` controls and tagged-node reprojection controls |
| Header ancestry and order remain plane-local, including under a partial body profile; malformed or stale tags are rejected. | Eight `validate-records` cases |
| Cross-cutover integrity claims need authenticated mapping binding; staged converted bytes are not released on terminal failure. | `cross-cutover-integrity-needs-revision-binding`, `late-header-discards-staged-output` |

This comparison was made against the merged source text and the existing case expectations. It does not change the historical [candidate manifest](../../cts/aes/v1/aes-header-cutover-cts.v1.next.json), which still identifies the earlier proposal at `f73c90fc57d4df726e149bee82d5fcc03317c966`. The manifest, suite and original receipts retain their exact bytes. The existing runner cannot select the merged canonical spec by changing only a command-line flag. These runs therefore establish that both adapters still satisfy the candidate vectors after canonical adoption; they are not a new canonical-pinned CTS snapshot or proof of every canonical requirement.

## Replayed implementations

At CTS revision `68554ccef8d33727c1305887e493522e88917d62`, the candidate manifest SHA-256 is `f7471d0274d7979a01e9d7e24aa613d83aeb757fa1855421718863bba5933959`, suite SHA-256 is `72b6d45807a6a7332bc226455e86f53766bb79efe7fade8e9896743695340a7e`, and candidate runner SHA-256 is `fbdc25160dad31558535bad3f3c4b5c68a9258f99b63c8e37744693c5155eab4`. The selected AEON implementation is `6428420318f518089fa976aa47f3b3439d6137c1`, tree `254feb8db029326507b7557e7f8d3a7103eaf73c`; its Rust AES provider is pinned to `33c176eaaf63de7293760e0c41f1dd0daa81a349`.

| Adapter | Full candidate | Reader operations | Receipt |
| --- | ---: | ---: | --- |
| TypeScript | 37/37 cases, 139 calls | 18/18 cases, 24 calls | [Raw results](../../cts/aes/v1/results/header-cutover-0.1/canonical-reconciliation.json) |
| Rust | 37/37 cases, 139 calls | 18/18 cases, 24 calls | [Raw results](../../cts/aes/v1/results/header-cutover-0.1/canonical-reconciliation.json) |

All four runs returned exit 0 and every selected case passed. The JSON reports
are byte-identical across languages because the observable case statuses match;
the record identifies separate adapter sources, SHA-256 digests, build commands
and executions. The reader gate sent only read and validation operations. The
full run includes writer and reprojection operations. All retain
`stable_conformance_claim=false`.

## Reproduce

Use clean checkouts at the exact CTS, AEON and merged specs revisions above. Let `CTS_CHECKOUT`, `AEON_CHECKOUT` and `SPECS_CHECKOUT` name them. Verify the merged source hashes against `canonical_specs.sources_sha256` in the record with `git show 08397dcbd5a77ab3357906befac4757b9c07496e:<path> | shasum -a 256` from a specs checkout. Then run:

```sh
cd "$AEON_CHECKOUT/implementations/typescript"
corepack pnpm --filter '@altopelago/aeon-aes...' build
cd "$AEON_CHECKOUT"
cargo build --locked --manifest-path implementations/rust/Cargo.toml \
  -p aeon-header-cutover-source-experiment --example header_cutover_source_cts
cd "$CTS_CHECKOUT"
python3 runners/run_aes_header_cutover.py --check
python3 -m runners.aes_header_cutover_reader_gate --check
python3 runners/run_aes_header_cutover.py \
  --sut "node $AEON_CHECKOUT/scripts/aes-header-cutover-reader-cts.mjs"
python3 runners/run_aes_header_cutover.py \
  --sut "$AEON_CHECKOUT/implementations/rust/target/debug/examples/header_cutover_source_cts"
python3 -m runners.aes_header_cutover_reader_gate \
  --sut "node $AEON_CHECKOUT/scripts/aes-header-cutover-reader-cts.mjs"
python3 -m runners.aes_header_cutover_reader_gate \
  --sut "$AEON_CHECKOUT/implementations/rust/target/debug/examples/header_cutover_source_cts"
```

The run used Darwin 25.3.0 arm64, Python 3.9.6, Node 24.22.2, pnpm 10.34.4 and Rust/Cargo 1.93.1. Adapter calls had a five-second deadline and 32,768-byte request/response caps. The repository validator reported 556 JSON files and 107 manifests at the execution revision.

## Limits and next gate

Candidate snapshot 0.1 remains opt-in and proposal-pinned. A later CTS target must pin the merged canonical AES, Telex, Film, compatibility and integrity revisions directly before it can serve as a stable canonical conformance claim. The reader gate qualifies operations from one-shot adapters; it does not prove a reader-only binary, deployed reader, authenticated migration, or durable-writer readiness. Historical CTS snapshots and POEM v1 retain their original mapping. ADTP stays on hold.
