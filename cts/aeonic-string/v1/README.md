# StringOperations v1 · snapshot 0.1 and working 0.2

Use Python 3.9+ with `runners/requirements-aeonic-operations.txt` from
the CTS root. Use [Specs at the pinned revision](https://github.com/aeonite-org/aeonite-specs/tree/c65ba2321adf34793bf26d08e7ae9d345f1ef6a9)
or a checkout with identical source, schema and defaults. The default
target is [frozen 0.1](aeonic-string-cts.v1.snapshot-0.1.json). Pass
`--next` to validate or execute [working 0.2](aeonic-string-cts.v1.next.json).
The candidate identifier on next reserves a future snapshot only.
Run the following commands from the CTS root.

~~~sh
python3 runners/run_aeonic_string.py --specs-root ../aeonite-specs --check-only
python3 runners/run_aeonic_string.py --specs-root ../aeonite-specs --check-only --next
AEONIC_STRING_SPECS_ROOT=../aeonite-specs python3 -m unittest discover -s runners -p test_aeonic_string.py
python3 runners/run_aeonic_string.py --specs-root ../aeonite-specs --sut 'node path/to/adapter.mjs'
~~~

## Adapter

Use cts.protocol.v1 with one UTF-8 JSON request and response per trusted
process. No shell. Optional `--cwd` sets the process directory. Timeout is
20 seconds per request by default, configurable via `--timeout` up to
86400 seconds. The string runner checks the 8 MiB stdout cap after exit.
These controls are separate from the operation budgets.

The envelope contains lane `aeonic-string`, case_id, fixture and policy.
Apply the complete trusted policy.resourceLimits (defaults plus overrides).
Evaluate fixture.request as plain data or pass fixture.requestText verbatim
to text ingress. Optional fixture.context.profile supplies a reusable default.
The test-only context.capabilities empty array disables dispatch.

Return the exact closed operation envelope in result. For a value set ok to
true with empty errors and warnings. For a diagnostic set ok to false,
warnings to an empty array and errors to one entry with code equal to
the reason and path, span and phase all null. Exit zero in either case.
Protocol extensions and error messages are ignored. A harness error or
mismatch stops the run with nonzero exit. A complete passing execution
requires every case. Validation alone performs no executions. Neither
mode grants stable conformance or establishes how the adapter computed
its answers. Native graph traversal and actual resource use require
implementation review.

## Maintenance

The operations suite exercises literal membership, scalar indexing, both
index representations, all 25 White_Space scalars and nearby exclusions.
Diagnostics cover malformed data, types, selection and error precedence.
Resources exercise all eleven settings with both native and raw cases.
The frozen manifest digest pins three suite files under snapshots/0.1
and three owning Specs resources. Frozen execution reads no working vectors.
Both targets check their inputs again before reporting success. Only complete
frozen execution sets `frozen_artifact_execution`. The
[capture evidence](../../../docs/conformance/string-snapshot-0.1/verification.json)
records the genuine provider runs. Recorded answers can also satisfy protocol
assertions, so `stable_conformance_claim` remains false.

Only next regenerates expected bytes from the working generator. After
intentional changes to its vectors or pins, regenerate from the repository
root. Preserve the frozen files and capture reports unchanged.

~~~sh
PYTHONPATH=runners python3 -c 'from run_aeonic_string import ROOT, corpus; [(ROOT / path).write_bytes(data) for path, data in corpus().items()]'
~~~
