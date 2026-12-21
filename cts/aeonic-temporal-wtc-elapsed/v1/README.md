# Named-zone WTC elapsed arithmetic · snapshot 0.1 and next 0.2

The [frozen contract](https://github.com/aeonite-org/aeonite-specs/blob/a6e38169799564e5d135f5367656cf0ea306f0a2/resources/aeonic-operations/v1/snapshots/0.1/aeonic-temporal-wtc-elapsed-v1.aeon)
requires both operations. Use Python 3.9+ with runners/requirements-aeonic-operations.txt
and a Specs checkout at the linked commit. From the CTS checkout run

```sh
python3 runners/run_aeonic_temporal_wtc_elapsed.py --specs-root ../aeonite-specs --check
AEONIC_ELAPSED_SPECS_ROOT=../aeonite-specs python3 -m unittest discover -s runners -p 'test_wtc_elapsed*.py'
python3 runners/run_aeonic_temporal_wtc_elapsed.py --specs-root ../aeonite-specs --sut 'node adapter.mjs'
```

Supply your own trusted STDIO command for the third example. The default target is frozen 0.1. Add `--next` to either runner command for
working 0.2. The frozen manifest pins the complete suites, authority controls,
checker and transport helpers. The dispatcher checks those inputs and four
Specs files before execution and rechecks their hashes before reporting.
Both targets validate the schemas and programs. The mutable controller also
checks the full
checked-in matrix against the deterministic constructors in
runners/wtc_elapsed_vectors.py. Update those constructors first, then write the
relative paths and bytes from wtc_elapsed_next.corpus() into
this directory. Never regenerate from provider answers. The next manifest
names a prospective version only. Neither target verifies provider identity or awards
a stable claim automatically. Expected results are test data. A replay can
satisfy protocol checks. Review implementations independently.

## Program binding

One fresh process per case reads one UTF-8 JSON object with lane, case_id,
fixture.steps (only fixture objects, no expectations), and policy. Use the
complete capability. Keep all synthetic controls on the trusted harness side.
Use the contract's configuration or operation defaults in policy.defaults,
overlaid by step limits. Numeric limits in the harness are JSON integers.
Each operation has fresh budgets. Treat request as structured input or raw
as literal JSON text. If profile is supplied on a step, install it as context
default. All other policy fields on the request select the normal contract
choices. Pass controls to the actual provider and verifier interfaces. Do not
compute the operation in this harness or use the case ID for dispatch.

- **Configuration** steps install the supplied configuration envelope, using
  compact UTF-8 JSON with sorted keys (JCS subset). Expect configured true
  only on successful installation. Pin its fixture identity, release and
  independently computed digest unless pin supplies a different expected
  digest. For trust verified or reject use one external verification returning
  the corresponding Boolean. For unavailable supply no trust. The configuration
  response is the closed observation with only configured, a Boolean.
- **Operation** steps use policy.mapping unless overridden by step mapping.
  Pin its verified identity independently. All adjustments and zone rules are
  synthetic. Day 1 of January 1972 has 86401 SI seconds and day 2 has 86399
  in the default fixture. No machine clock, system timezone data or network.
  Register policy.authorities, each addressing policy.zones. The zone digest
  covers provider, release, coverage and zones as a single compact sorted JSON
  object. Use release 1 unless resolvers maps the operand name to another
  release. Test offsets are integer seconds. Each UTC transition starts a
  half-open interval at its instant, continuing until the next transition.
  Use ordinary civil coordinates for raw Sun-dial mappings, including provisional
  occurrences later removed by UTC validation. A name missing from the zone
  data returns zone_unavailable. Use directUTC interpretation. Reassessment
  requires reassess true.
- **Callbacks** use one external call per logical zone query, including
  projections. No caching except the explicit cache recipe for identical
  verification inputs. Use evidence text cts. verify accept or reject supplies
  a trusted test verifier answering true or false, rejectProof rejects only the
  separate materialization proof. Absent verify means no portable trust.
  For provider or verify, throw raises an exception, malformed returns an empty
  object, and provider unavailable removes the authority before callbacks.
  stopAtEntry and stopAtPublication inject cancel, deadline or both at the
  named checkpoint. Instrument callback counts and report actual work.
- **Chains** substitute the prior actual value before admission for each input
  key in reuse. handle supplies the native trusted handle, portable supplies
  serialized and decoded evidence, number supplies the complete difference
  bundle. Replace placeholders including null in the harness. Use the logical
  record for native admission. The operation observation has only result (the
  complete closed elapsed result) and handle (Boolean indicating that a
  corresponding trusted instant handle was actually returned).

Return an object with result (ordered observations), ok (true only if all
steps succeed), warnings (empty array) and errors (in step order, one per
diagnostic or refused configuration). Each error contains code equal to
the diagnostic reason or host_configuration_error, and path, span and phase
all JSON null. Protocol extensions outside these observations are ignored.
Return process status zero even for expected diagnostics. The runner checks
complete observations including work, metadata, retained history and handles.
Use a trusted command with a bounded timeout. The transport file-size check
limits controller reads after exit and supplies no disk quota or sandbox.
Exit 0 means artifacts validated or all requested protocol checks passed,
1 execution mismatch and 2 invalid inputs. Interpret the report flags separately.
