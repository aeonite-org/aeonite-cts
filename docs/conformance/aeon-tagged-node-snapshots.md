# Frozen tagged-node CTS targets

These immutable 0.2 targets capture the tagged-node development suites at
CTS revision `47f206a9534e1053c9a492c36c4b8403ea50f3cc`. Every suite is an
exact-byte copy under `snapshots/0.2/`. Each manifest pins the suite digest,
selected case count, and the reviewed
[AEON tagged-node specification snapshot 0.1](https://github.com/aeonite-org/aeonite-specs/blob/7fd63f608aaa5925af21a49e5285ddc29f6910e6/docs/aeon-tagged-node-snapshot-0.1.md).

| Target | Cases | Scope |
| --- | ---: | --- |
| [Core](../../cts/core/v1/core-node-model-revision-cts.v1.snapshot-0.2.json) | 12 | Declared nodes, scope, references, strict and transport admission |
| [AES projection](../../cts/aes/v1/aes-node-model-revision-cts.v1.snapshot-0.2.json) | 6 | Intrinsic tagged records and direct target paths |
| [Canonical source](../../cts/canonical/v1/canonical-node-model-revision-cts.v1.snapshot-0.2.json) | 3 | Canonical spelling, layout, and fixed-point cases |
| [SANSA Resolve](../../cts/sansa/v1/sansa-node-model-revision-cts.v1.snapshot-0.2.json) | 5 | Direct child and attribute navigation |
| [AES events](../../cts/aes/v1/aes-events-tagged-node-carrier-cts.v1.snapshot-0.2.json) | 9 | Logical record acceptance and tag validation |
| [Telex](../../cts/telex/v1/telex-tagged-node-carrier-cts.v1.snapshot-0.2.json) | 3 | Tagged-node wire records and canonical Telex |
| [Film](../../cts/film/v1/film-tagged-node-carrier-cts.v1.snapshot-0.2.json) | 11 | Tagged-node reader, shared producer bytes, and rejection cases |

The manifests retain explicit experimental selection and are excluded from
default CTS runs. Their `.next.json` counterparts are the separate 0.1
development targets. Historical v1 fixtures select their producing revisions.
The frozen SANSA target covers structural traversal. Property predicates and
AEOS consumer admission require their own selected coverage. Film reader and
writer claims require the corresponding assertions and implementation runs.
