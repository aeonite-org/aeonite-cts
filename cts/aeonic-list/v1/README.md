# ListOperations snapshot 0.1 and working 0.2

The default is [frozen 0.1](aeonic-list-cts.v1.snapshot-0.1.json).
Pass `--next` for working 0.2. Its [mutable manifest](aeonic-list-cts.v1.next.json) reserves a future
snapshot ID. No stable claim is issued. Use Python 3.9 or later with
runners/requirements-aeonic-operations.txt and the
[pinned Specs](https://github.com/aeonite-org/aeonite-specs/tree/30994a435c3ed13166efa3480727cb943e40ae60)
or identical source, schema and defaults. Run from the CTS root.

~~~sh
python3 runners/run_aeonic_list.py --specs-root ../aeonite-specs --check-only
python3 runners/run_aeonic_list.py --specs-root ../aeonite-specs --check-only --next
AEONIC_LIST_SPECS_ROOT=../aeonite-specs python3 -m unittest discover -s runners -p test_aeonic_list.py
python3 runners/run_aeonic_list.py --specs-root ../aeonite-specs --sut 'node path/to/adapter.mjs'
~~~

Only next regenerates the eight suites and manifest in memory. The frozen
runner checks the pinned manifest and its independent suite copies without
importing the working generator. Each mode verifies
their bytes and the three Specs hashes, validates settings and result
shapes and checks positive requests. The unit tests check successful
expectations independently and exercise runner failures with response
doubles. Neither step runs a provider.

## Trusted adapter

Use cts.protocol.v1, one UTF-8 JSON envelope per process on standard input
and output. Each call includes lane aeonic-list, case_id, fixture and policy.
Apply policy.resourceLimits as complete trusted settings. Apply optional
fixture.context to this call alone. Pass fixture.request as native data or
fixture.requestText unchanged through raw admission. Return the complete
operation envelope in result, empty warnings, Boolean ok and errors. For a
value require true and no errors. For a diagnostic require false and one
error with code equal to reason and explicit null path, span and phase.
Transport extensions are ignored. Every operation result field is compared
with type-sensitive equality, preserving array order. Duplicate JSON keys fail.

Use a trusted adapter that evaluates inputs independently of case IDs.
The runner cannot establish this from protocol responses. The per-process
timeout defaults to 20 seconds. The 8 MiB stdout check occurs after exit.
Temporary stdout and stderr capture requires a trusted, bounded command.
Use --cwd to select its working directory.

All cases must pass. Ten more calls exercise double reversal, full slice,
concat length and reverse indexing. The runner passes actual values between
steps, checks each complete result and compares element sequences separately
from outer annotations. A successful run reports four law assertions.
Native immutability, shared-subtree accounting and destination authorization
require separate implementation or application checks.

## Capture and maintenance

Only complete frozen execution sets `frozen_artifact_execution`. Both
targets verify their inputs again before reporting success. The runner
always reports `stable_conformance_claim` as false. See the
[capture record](../../../docs/conformance/list-snapshot-0.1/verification.json)
for the merged provider runs, exact inputs and runtime versions.

Keep the snapshot and its historical evidence unchanged. Regenerate only
the working files after intentional vector or working pin changes.

~~~sh
PYTHONPATH=runners python3 -c 'from run_aeonic_list import ROOT, corpus; [(ROOT / path).write_bytes(data) for path, data in corpus().items()]'
~~~
