# AEON Core CTS 0.7

[Core 0.7](../../cts/core/v1/core-cts.v1.snapshot-0.7.json) selects 725
fixtures. It pins each suite by SHA-256 and uses specification revision
[`52d3394`](https://github.com/aeonite-org/aeonite-specs/tree/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0).
The [working manifest](../../cts/core/v1/core-cts.v1.next.json) selects the same
cases at capture. Changes to historical Core 0.6 expectations are expressed
through successor selections and fixtures. Core 0.6 keeps all 657 vectors and
their original bytes.

## Core 0.6 mismatch classification

| Cases | Contract | Successor coverage |
| --- | --- | --- |
| 2 | [Header address space](https://github.com/aeonite-org/aeonite-specs/blob/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0/sources/aeon/v1/header-address-space-candidate.aeon) | Strict native metadata address expectations start at `$.<"aeon">`. The 29 header vectors cover both reference directions, common alias spellings, clone and pointer syntax, forward references, collisions and shorthand/structured parity. |
| 3 | [Profile-owned admission](https://github.com/aeonite-org/aeonite-specs/blob/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0/sources/aeon/v1/profile-owned-generic-admission.aeon) | Core preserves the reserved and custom generic claims. The scalar assigned to `node<radix[2]>` still fails with `DATATYPE_LITERAL_MISMATCH`, as covered by `core-generic-admission-binding-node-008`. |
| 46 | [Tagged node declarations and direct paths](https://github.com/aeonite-org/aeonite-specs/blob/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0/sources/aeon/v1/node-model-revision-candidate.aeon) | Migrate assignment-wrapped nodes to declarations and apply binding-side generic claims to references. Exercise node attributes at the tag or positional address. Keep syntax rejections for keyed and anonymous wrappers. |

The successor also migrates 19 draft-only generic admission cases. It uses
typed references for binding-side claims and inline descriptors for
declarations. The former header-root wrapper case becomes an explicit
header-to-body reference rejection. Rejection controls for comment separators,
separator payloads, adjoining tokens and type arguments use legal tagged-node
syntax around the invalid input. The frozen 12-case tagged-node Core suite is
also selected.

## Qualification against AEON 0.19.0-rc.2

AEON implementation revision
[`c9e071f`](https://github.com/AltoPelago/aeon/commit/c9e071fe6d93d2d9f9eb8b6e5b29cac2bb0d9ef7)
has two issues exposed by the tagged-node fixtures.

- TypeScript rejects `fast:infinity<speedofmass> = Infinity` followed on the
  next line by `<title>`. The legacy node-syntax guard looks past the
  binding separator. Rust and WASM accept the two bindings.
- Rust and WASM reject an ordinary newline after the datatype colon in a
  tagged node declaration. TypeScript accepts the layout. The
  [inter-token whitespace rule](https://github.com/aeonite-org/aeonite-specs/blob/52d3394fc189ed5a44d20f40b6591c37bb3bc1d0/sources/aeon/v1/structure-syntax-v1.aeon#L459)
  applies at that boundary.

Each runtime passes 724 cases and fails one. These failures remain selected
for strict qualification.
