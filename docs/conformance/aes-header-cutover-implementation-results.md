# AES header cutover 0.1 implementation results

TypeScript and Rust each passed the 37-case experimental AES header cutover
candidate: 139 adapter calls per run, zero failed cases. Each also passed a
19-case reader-oriented selection in 27 calls. These are results for the
[candidate manifest](../../cts/aes/v1/aes-header-cutover-cts.v1.next.json),
which remains excluded from default CTS selection. They do not promote the
candidate or approve durable writers. They preceded canonical v1 adoption;
the [post-merge reconciliation](aes-header-cutover-canonical-reconciliation.md)
records new runs while retaining the original manifest and receipts.
A separate [reader-operation gate](aes-header-cutover-reader-qualification.md)
exercises only read and validation requests from the same snapshot.

| Implementation | Full candidate | Reader-oriented selection | Evidence |
| --- | ---: | ---: | --- |
| TypeScript AEON AES adapter | 37/37, 139 calls | 19/19, 27 calls | [Recorded run](../../cts/aes/v1/results/header-cutover-0.1/typescript.json) |
| Rust AEON source experiment with pinned AES Rust provider | 37/37, 139 calls | 19/19, 27 calls | [Recorded run](../../cts/aes/v1/results/header-cutover-0.1/rust.json) |

The reader-oriented selection covers all seven `admit-carriers`, eight
`validate-records`, and four `decode-film-layout` cases. It tests explicit
legacy and revised mapping commitments, missing and mismatched pins, header
ancestry, and both Film kind tables. One legacy Film admission case also
re-encodes the admitted stream for byte comparison; this selection is therefore
reader-oriented, not a reader-only binary or deployment test. The full
candidate adds source projection, exact Telex and Film output, reprojection,
simulated migration evidence, and staged release.

## Exact inputs

| Input | Revision or digest |
| --- | --- |
| CTS checkout used for both runs | `cefe78601af2bc6f4b662a42de71ea3102d78dd6` |
| Merge that introduced the unchanged candidate assets | `bafd696b09c1b18b0b67e7ceca4fe2263be0e4b1` |
| Manifest SHA-256 | `f7471d0274d7979a01e9d7e24aa613d83aeb757fa1855421718863bba5933959` |
| Suite SHA-256 | `72b6d45807a6a7332bc226455e86f53766bb79efe7fade8e9896743695340a7e` |
| Runner SHA-256 | `fbdc25160dad31558535bad3f3c4b5c68a9258f99b63c8e37744693c5155eab4` |
| Owning candidate specification | `f73c90fc57d4df726e149bee82d5fcc03317c966` |
| AEON implementation commit | `6428420318f518089fa976aa47f3b3439d6137c1` |
| AEON main merge | `667135dc2fe47d50128a7db8eeb9b9717db51a2f` |
| AEON tree at both commits | `254feb8db029326507b7557e7f8d3a7103eaf73c` |
| Rust AES provider dependency | `33c176eaaf63de7293760e0c41f1dd0daa81a349` |

The TypeScript adapter source SHA-256 is
`0cb35ddeacade7c435719d19aa1b7b6495024e820053344c91dfc3e75231e413`;
the Rust adapter source SHA-256 is
`7dc19b3020910dd59c8d6bcd27c41374745688a6f6c9782434aa51b1cf081f0c`.
The AEON Git tree pins the complete source and lockfiles, beyond either
adapter file. The two result files record the commands and runner observations
separately. The resulting runner JSON happens to be byte-identical because
both implementations returned the same case statuses; it does not establish
that they share code or prove properties outside these cases.

## Reproduce

Set `AEON_CHECKOUT` to an AEON checkout at the implementation commit above
or its tree-identical merge. Run the builds from that checkout:

```sh
cd "$AEON_CHECKOUT/implementations/typescript"
corepack pnpm --filter '@altopelago/aeon-aes...' build
cd "$AEON_CHECKOUT"
cargo build --locked --manifest-path implementations/rust/Cargo.toml \
  -p aeon-header-cutover-source-experiment --example header_cutover_source_cts
```

From the pinned CTS checkout, run each adapter through the same suite:

```sh
python3 runners/run_aes_header_cutover.py \
  --sut "node $AEON_CHECKOUT/scripts/aes-header-cutover-reader-cts.mjs"
python3 runners/run_aes_header_cutover.py \
  --sut "$AEON_CHECKOUT/implementations/rust/target/debug/examples/header_cutover_source_cts"
```

For the reader-oriented result, append all 19 `--case ID` options from
`reader_oriented_subset.case_ids` to one invocation of either command. The invocations used
Python 3.14.3, Node.js 24.22.2, pnpm 10.34.4, and Rust/Cargo 1.93.1 on
Darwin 25.3.0 arm64. The runner's default deadline was five seconds per
adapter call; each request and response had a 32,768-byte cap. The raw
receipts record `stable_conformance_claim: false`.

## Gate status and limits

The cross-language candidate and reader-oriented cases passed at the pinned
revisions and supplied evidence for the later coordinated AES, Telex, and Film
v1 contract change. This historical receipt did not itself adopt that contract
or perform a deployment cutover. The Rust source projector omits provenance.
The migration case supplies digest and binding-authentication outcomes as
fixture booleans;
neither adapter proves a signing mechanism or target claim issuance. A
deployment still needs its trusted mapping and Film layout commitments,
reader rollout, authenticated migration policy, and a separate decision to
enable writers. Published POEM v1 retains its frozen mapping; ADTP remains on
hold.

[AEON implementation](https://github.com/AltoPelago/aeon/tree/6428420318f518089fa976aa47f3b3439d6137c1) ·
[Pinned CTS candidate](https://github.com/aeonite-org/aeonite-cts/tree/bafd696b09c1b18b0b67e7ceca4fe2263be0e4b1) ·
[Owning draft](https://github.com/aeonite-org/aeonite-specs/blob/f73c90fc57d4df726e149bee82d5fcc03317c966/sources/aes/v1/aes-header-projection-cutover-v1.aeon)
