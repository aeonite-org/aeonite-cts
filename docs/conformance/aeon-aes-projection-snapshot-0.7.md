# AEON AES projection CTS 0.7

[AES projection 0.7](../../cts/aes/v1/aes-cts.v1.snapshot-0.7.json) selects 104
fixtures. It pins each suite by SHA-256 and uses specification revision
[`52d3394`](https://github.com/aeonite-org/aeonite-specs/tree/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0).
The [working manifest](../../cts/aes/v1/aes-cts.v1.next.json) selects the same
cases at capture. AES projection 0.6 keeps all 87 vectors and their original
bytes.

## AES projection 0.6 mismatch classification

| Cases | Contract | Successor coverage |
| --- | --- | --- |
| 2 | [Header address space](https://github.com/aeonite-org/aeonite-specs/blob/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0/sources/aeon/v1/header-address-space-candidate.aeon) | Native assignment events use `$.<"aeon">.meta.document`. Portable document records retain the historical `header` member spelling. |
| 6 | [Tagged node records and direct children](https://github.com/aeonite-org/aeonite-specs/blob/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0/sources/aeon/v1/node-model-revision-candidate.aeon) | Use tagged declarations and typed references. A node's identity travels with its own record. An anonymous child's identity travels at the direct indexed address. |

The added projection tests cover the same-named header and body occurrence
with clone and pointer targets, and enforce fail-closed output in each
direction across the header boundary. The body projection omits header
records. The explicit document projection uses `header` and `path` to
distinguish records. The existing wire encoding stays outside this snapshot's
scope.

## Qualification against AEON 0.19.0-rc.2

TypeScript passes all 104 fixtures. Rust passes 100 and fails the four
cross-boundary document projection cases. Each Rust run reports
`MISSING_REFERENCE_TARGET` and includes one header record in the rejected
`inspect --json --portable-aes --include-headers` output. The strict source
projection runner requires zero records on rejection. Rust's separate
`inspect --telex --include-headers` route rejects the same sources without
writing bytes. The four document projection failures remain selected.
