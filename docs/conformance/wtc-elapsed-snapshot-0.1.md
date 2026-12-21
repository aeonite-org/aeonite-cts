# Named-zone elapsed arithmetic snapshot 0.1

The [capture index](wtc-elapsed-snapshot-0.1/verification.json) records six
runs of [merged Aeonic](https://github.com/AltoPelago/aeonic/commit/5e788a50baebcc8b86d9d966ccdc6ca5917da18d)
using the [unpublished Specs revision](https://github.com/aeonite-org/aeonite-specs/commit/a6e38169799564e5d135f5367656cf0ea306f0a2).
The reviewed and merged Aeonic trees match. All three providers passed 177
programs with 183 observations on each target. The synthetic authorities
exercise positive and negative leaps, projections and reassessment. They
cannot establish production timezone or UTC coverage.

The [archive](../../cts/aeonic-temporal-wtc-elapsed/v1/snapshots/0.1) contains
the suites, authority controls and both historical mutable manifests.
Suite bytes match the merged working 0.1 baseline. The default runner checks
frozen inputs from the pinned manifest. Working 0.2 can change independently.
A passing report confirms protocol observations. Replaying fixtures can also
pass, so the runner never authenticates providers or grants a stable claim.
Aeonic adoption is a separate step.

## Reproduction

Check out this CTS revision with sibling aeonite-specs and aeonic checkouts
at the revisions above. Install the [runner dependencies](../../runners/requirements-aeonic-operations.txt)
in Python 3.14. Run from the CTS root with Node 24 and Python 3.9 and 3.14
on PATH.

```sh
runner=runners/run_aeonic_temporal_wtc_elapsed.py
for sut in 'node scripts/elapsed-cts.mjs' 'python3.9 scripts/elapsed-cts.py' 'python3.14 scripts/elapsed-cts.py'
do
  python3.14 "$runner" --specs-root ../aeonite-specs --cwd ../aeonic --sut "$sut"
  python3.14 "$runner" --specs-root ../aeonite-specs --cwd ../aeonic --sut "$sut" --next
done
```

The recorded hashes of mutable code apply at capture only. Use the historical
CTS revision for a repeat of those runs. For artifact checks and the adapter
contract see the [lane guide](../../cts/aeonic-temporal-wtc-elapsed/v1/README.md).
