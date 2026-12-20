# Civil-day shift snapshot 0.1

The [capture index](wtc-civil-day-snapshot-0.1/verification.json) binds 12
reports to the reviewed Aeonic source tree, adapter files, CTS inputs and
runtimes. The unpublished [Specs revision](https://github.com/aeonite-org/aeonite-specs/commit/9425a2a23aca415da977f538005d87ddff182e8a)
owns the source, schema and nine resource defaults. This freezes a test
target without publishing a specification or changing Sun-dial.

The [archive](../../cts/aeonic-temporal-wtc-civil-day/v1/snapshots/0.1)
retains the mutable manifests before freeze and at capture. All six suite
digests match the baseline at `3d38e4c9d12f040e12e447606a8dad47d947d930`.
The immutable checker and helpers are pinned in the frozen manifest. Live
next may evolve independently. The index records the dispatcher and mutable
generator identities at capture for reproduction.

## Reproduction

Use [Aeonic at the merge](https://github.com/AltoPelago/aeonic/commit/436b2dd57d2be961d1f8440d07798a14ca0e316d),
which has the same tree as the [reviewed revision](https://github.com/AltoPelago/aeonic/pull/3#issuecomment-7887973954).
Check out those Specs and Aeonic revisions as siblings of this CTS checkout.
Install the [runner dependencies](../../runners/requirements-aeonic-operations.txt)
and provision zic for integration. From the CTS root, run these commands
with Python 3.14 as controller and Node 24 as the shift provider.

```sh
runner=runners/run_aeonic_temporal_wtc_civil_day.py
archive="$PWD/cts/wtc-zone-resolution/v1/fixtures/tzdata2025b.tar.gz"
sut='node scripts/civil-day-cts.mjs'
python3 "$runner" --specs-root ../aeonite-specs --cwd ../aeonic --sut "$sut"
python3 "$runner" --specs-root ../aeonite-specs --cwd ../aeonic --sut "$sut" \
  --integration --resolver "python3 scripts/civil-day-resolver.py '$archive'"
```

Repeat with `--next` for working 0.2. Repeat both targets with
`sut='python3 scripts/civil-day-cts.py'` for Python 3.14 and with Python 3.9
for both adapter commands, keeping the controller unchanged.

Each runtime passed all 113 shift programs (119 calls) on each target.
Each also passed four separate handoffs (eight calls per target), using
IANA 2025b and the actual returned claim. Shifting alone requires no archive.
The handoffs exercise the resolver projection only.

A complete frozen transcript sets `frozen_artifact_execution` on success.
An answer replay can also pass. The runner cannot attest provider identity,
native behavior or actual absence of lookups. Those require independent
implementation evidence. No report grants an automatic stable claim.
