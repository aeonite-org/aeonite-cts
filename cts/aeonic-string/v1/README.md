# StringOperations v1 working lane

Use Python 3.9+ with `runners/requirements-aeonic-operations.txt` from
the CTS root. Use [Specs at the pinned revision](https://github.com/aeonite-org/aeonite-specs/tree/4320bd3af2126335471bbb75b2b58b3e460096c9)
or a checkout with identical source, schema and defaults. The next
manifest reserves 0.1 as a candidate ID only. There is no snapshot.

~~~sh
python3 runners/run_aeonic_string.py --specs-root ../aeonite-specs --check-only
AEONIC_STRING_SPECS_ROOT=../aeonite-specs python3 -m unittest discover -s runners -p test_aeonic_string.py
python3 runners/run_aeonic_string.py --specs-root ../aeonite-specs --sut 'node path/to/adapter.mjs'
~~~

## Adapter

Use cts.protocol.v1 with one UTF-8 JSON request and response per trusted
process. No shell. Optional `--cwd` sets the process directory. Timeout is
20 seconds per request by default, configurable via `--timeout` up to
86400 seconds. The shared runner checks the 8 MiB stdout cap after exit.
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
The runner regenerates all expected bytes for comparison before dispatch
and checks the inputs again before reporting success. After intentional
edits to the vectors or owning pins, regenerate from the repository root.

~~~sh
PYTHONPATH=runners python3 -c 'from run_aeonic_string import ROOT, corpus; [(ROOT / path).write_bytes(data) for path, data in corpus().items()]'
~~~
