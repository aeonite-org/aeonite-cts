# Exact WTC materialization · snapshot 0.1 and working 0.2

[Unpublished snapshot](https://github.com/aeonite-org/aeonite-specs/blob/5ce4f18313575def26ebc8bfb629cf63fc082c07/resources/aeonic-operations/v1/snapshots/0.1/aeonic-temporal-wtc-elapsed-materialization-v1.aeon)
covers both forms under one independent capability. Use that Specs revision,
Python 3.9+ and runners/requirements-aeonic-operations.txt. From the CTS root run

```sh
export AEONIC_MATERIALIZATION_SPECS_ROOT=../aeonite-specs
runner=runners/run_aeonic_temporal_wtc_elapsed_materialization.py
python3 "$runner" --specs-root "$AEONIC_MATERIALIZATION_SPECS_ROOT" --check
python3 "$runner" --specs-root "$AEONIC_MATERIALIZATION_SPECS_ROOT" --check --next
python3 -m unittest discover -s runners -p test_wtc_elapsed_materialization.py
python3 "$runner" --specs-root "$AEONIC_MATERIALIZATION_SPECS_ROOT" --sut 'node adapter.mjs'
python3 "$runner" --specs-root "$AEONIC_MATERIALIZATION_SPECS_ROOT" --integration --sut 'node adapter.mjs'
```

Supply your own trusted adapter. The default runs standalone materialization on frozen 0.1.
Append `--next` to any runner command to select working 0.2.
Integration is a separate run requiring elapsed arithmetic too. Both validate
the entire artifact set first. A check validates artifacts only. Only a complete frozen
protocol run sets `frozen_artifact_execution` to true. Even a complete protocol
pass cannot distinguish replay from genuine implementation. Verify native
callbacks, state and implementation behavior independently.

## Adapter protocol

Use cts.protocol.v1 STDIO, one fresh process per program. Read the single
UTF-8 JSON envelope with lane, case_id, fixture.steps and policy. Never
dispatch by case ID. Use registered trusted controls, never request fields,
to configure the implementation. No host timezone or network. Each step
starts fresh budgets from policy.defaults.operation and applies step limits.

- Pass request as structured data or raw as exact JSON text. Use compact
  UTF-8 output for textOutput or raw. Install step profile as a context
  default when present. With disabled true, expose no capability.
- Approve exactly step allow, otherwise policy.allow. Empty denies all.
  Authority identities are synthetic. The alias fixture binds Test/WestAlias
  to Test/West. No authority dataset is needed in standalone mode.
- Use an uncached controlled verifier on the complete record and evidence
  from the step or policy.evidence. For verify accept or reject return a
  record with verified true or false respectively. For malformed return
  an empty object. For extra return verified true and extra true. With
  unavailable install no verifier. With throw raise a host exception.
  Observe actual calls. Use stopAtEntry or stopAtPublication to signal
  cancel, deadline or both at entry or before publication.
- For fromStep replace the null operand with the referenced actual instant
  and supply its native handle. Indices start at zero. For handleOnly pass
  only that step's handle alongside the input as written. Retain handles
  after intervening failures. Never recreate an instant from literal text.
- For integration use the [elapsed binding](../../aeonic-temporal-wtc-elapsed/v1/README.md)
  with policy.elapsedDefaults, mapping, authorities and zones on shift steps.
  Share trust across the two APIs. Reuse does not re-resolve a civil time.

Return one object with result (ordered observations), ok (all succeeded),
warnings (empty) and errors (one per diagnostic in order with code equal to
reason and path, phase and span all null). Each observation contains exactly
result (complete portable result) and handle (Boolean recording whether a
corresponding trusted handle was returned). No diagnostics create handles.
Extensions outside the observations follow the existing elapsed protocol.
Exit zero even for expected diagnostics. The trusted subprocess timeout and
post-exit read limit are not a sandbox or a disk quota.

Change the constructors in runners/wtc_elapsed_materialization_vectors.py
first, then write each relative path and byte string from
`wtc_elapsed_materialization_next.corpus()` under this directory. Review fixture changes independently of SUT
answers. Leave the archived suites, controls, manifests and pinned helpers unchanged.
See the [capture evidence](../../../docs/conformance/wtc-elapsed-materialization-snapshot-0.1.md).
