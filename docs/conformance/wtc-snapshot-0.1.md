# Portable Sun-dial WTC snapshot 0.1

Frozen on 2026-12-20 as `aeonic-temporal-wtc-cts-v1-snapshot-0.1`, matching
`aeonic-temporal-wtc-specs-v1-snapshot-0.1`. The default manifest is recognized
by exact bytes. Seven suites, transport and synthetic authority are isolated
under `cts/aeonic-temporal-wtc/v1/snapshots/0.1/`. The immutable checker is
`runners/wtc_snapshot_0_1.py`; its exact digest is verified before loading. The checked source bytes are compiled
directly, and manifest validation uses the already verified bytes. Current-path
and post-run integrity checks reject concurrent changes without trusting a reread.
The two existing shared transport/arithmetic helpers remain pinned unchanged.
Mutable next 0.2 uses a separate checker and explicit target selection.

Capture preserves all 146 programs / 152 invocations, the complete Resolution,
GapMaterialization and Export capability boundaries, expectations, actual returned
state links and 18 target allowances. The immutable schema definitions/defaults
retain the merged operational meanings. Earlier frozen targets are unchanged.
The mutable generator never writes frozen paths; next additions may be validated
independently without matching a frozen suite byte for byte. Checkout attributes
preserve all pinned bytes, including on CRLF clients. This lane writes reports
only to stdout and introduces no report-file writer.

Merged Aeonic `a69c21b57b42c5ae86e28a1115a63035b5b1d1a5` has the same tree as
independently reviewed `19c58ba090fe99b9d087442118dfa287373e0807`. The earlier
implementation review REV-2026-1830 and owning/CTS correction reviews
REV-2026-1831/1832 do not substitute for fresh snapshot pre-PR QA.

Actual JavaScript and Python executions use the public native APIs, genuine
opaque-state continuations and explicitly provisioned synthetic authority.
The source-bound `wtc-snapshot-0.1/verification.json` identifies exact source,
capability selections, commands by repository role, frozen/archived-next input
identities and actual report hashes. Raw reports never infer semantic/provider/
stable qualification from a subprocess transcript. They keep those flags false;
`frozen_artifact_execution` only means complete frozen protocol execution and can
also be earned by replay. Artifact checks, wrong/filtered execution and mutable
next never grant a frozen native implementation claim.

Native/source review, per-invocation logical guards and data/provider provenance
are separate from host capacity, arbitrary callback CPU/network, complete dataset
loading and whole-chain budgets. Synthetic data is not an IANA release and does
not establish direct physical UTC or external service truth. Consumer command and
implementation claim adoption follows owning snapshot merge; no release or
publication is implied.

`mutable-manifest-at-capture.json` archives the exact next0.2 manifest used by
captured next reports. Its original live suite paths are audit references, not
an alternative frozen target. `mutable-manifest-before-freeze.json` retains the
merged next0.1 baseline for the one-time capture comparison. Later next evolution
never rewrites these archives, frozen inputs or historical reports.
