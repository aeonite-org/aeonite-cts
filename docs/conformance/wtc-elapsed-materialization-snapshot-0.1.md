# Exact elapsed materialization snapshot 0.1

The [capture index](wtc-elapsed-materialization-snapshot-0.1/verification.json)
pins the [Aeonic implementation](https://github.com/AltoPelago/aeonic/commit/bbe428d9d42db00109780a91842edb3b6e6172e2),
[unpublished Specs](https://github.com/aeonite-org/aeonite-specs/commit/5ce4f18313575def26ebc8bfb629cf63fc082c07),
adapter sources, checker inputs and twelve reports. The tested tree matches
the Aeonic merge. The [archive](../../cts/aeonic-temporal-wtc-elapsed-materialization/v1/snapshots/0.1)
preserves the original suite bytes, synthetic controls and both working
manifests from before and after the version change.

Node 24 and Python 3.9 and 3.14 each passed 121 standalone programs with
127 observations on each target. Each also passed two separate arithmetic
chains with six observations, including the synthetic inserted second.
The frozen runner ignores mutable constructors. Working 0.2 can evolve
independently. Protocol observations alone cannot distinguish fixture replay
from genuine provider execution or grant a stable conformance claim.
The synthetic verifier supplies no production authority trust.

## Reproduce the capture

Use sibling aeonite-specs and aeonic checkouts at the revisions above.
Install the [controller dependencies](../../runners/requirements-aeonic-operations.txt)
for Python 3.14. With both Python versions and Node 24 on PATH, run from
the CTS root in Bash.

```bash
runner=runners/run_aeonic_temporal_wtc_elapsed_materialization.py
for target in '' --next; do
  for surface in '' --integration; do
    for provider in node python3.9 python3.14; do
      ext=py
      if [ "$provider" = node ]; then ext=mjs; fi
      python3.14 "$runner" --specs-root ../aeonite-specs --cwd ../aeonic \
        --sut "$provider scripts/elapsed-materialization-cts.$ext" $target $surface
    done
  done
done
```
