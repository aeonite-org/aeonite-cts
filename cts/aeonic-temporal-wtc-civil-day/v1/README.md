# Named-zone civil-day shift · snapshot 0.1 and mutable next

The unpublished [contract](https://github.com/aeonite-org/aeonite-specs/blob/9425a2a23aca415da977f538005d87ddff182e8a/resources/aeonic-operations/v1/snapshots/0.1/aeonic-temporal-wtc-civil-day-v1.aeon)
defines one capability, `Aeonic.Operations.Temporal.WTC.CivilDayShift`. Use
Python 3.9+ and `runners/requirements-aeonic-operations.txt` from the CTS root.
Supply an owning checkout at `9425a2a23aca415da977f538005d87ddff182e8a`
or later with identical files. The runner checks all three content hashes.
The default is [frozen 0.1](aeonic-temporal-wtc-civil-day-cts.v1.snapshot-0.1.json).
Add `--next` to any command for mutable 0.2. Its ID is a planning identifier.
See the [capture evidence](../../../docs/conformance/wtc-civil-day-snapshot-0.1.md).

```sh
python3 runners/run_aeonic_temporal_wtc_civil_day.py --specs-root ../aeonite-specs --check-only
python3 runners/run_aeonic_temporal_wtc_civil_day.py --specs-root ../aeonite-specs --check-only --integration
```

Replace `--check-only` with `--sut "command args"` for the 113 shift programs
(119 calls). For the separate four integration programs add `--integration`
and `--resolver "command args"` to a shift command. Each integration program
invokes both commands, with the second receiving the exact claim actually
returned by the first. Neither resolution nor zone data is needed to run shifts.

## Adapter boundary

Use cts.protocol.v1, one UTF-8 JSON object on stdin and one on stdout per
process, without a shell. Use `--cwd` for commands and `--timeout` for per-call
seconds (positive, at most 86400, default 20). Harness limits on process time and post-process file
size are independent of profile capacity. Run only trusted adapters.

- Shift envelope fields are `lane` (aeonic-temporal-wtc-civil-day), `case_id`,
  `fixture` and `policy`. The policy supplies the complete trusted
  `resourceLimits` after applying case overrides to the pinned defaults.
  Evaluate `fixture.request` as native plain data or `fixture.requestText`
  verbatim at text ingress. Do not parse and re-encode raw text first.
  Apply optional `fixture.context.profile` as a reusable default. A test-only
  `fixture.context.capabilities` of `[]` models unavailable dispatch.
  Chain steps use independent limits. Step two consumes the first returned
  claim. Step three is the original zero-day control.
- Emit `ok`, empty `warnings`, `errors` and `result`. A derived result sets
  ok true with empty errors. A diagnostic sets ok false with one error
  containing its reason as code and null path, span and phase. Both exit
  successfully. The protocol result is a closed observation containing
  `result` (the complete operation envelope) and numeric `authorityLookups`
  (observed calls, required to be zero). Ignore transport extensions and optional error messages. Match numeric zero
  exactly, including 0.0, without accepting booleans. Instrument all authority paths,
  including cache hits and registration checks. No expected answers travel
  in the fixture. Native input traps, shared graph behavior, trust boundaries
  and actual absence of lookups require separate implementation review.
- Integration resolver envelopes use lane `aeonic-temporal-wtc-civil-day-integration`.
  Fixture fields are operation `resolve` and claim. Policy gives the Sun-dial
  profile, authority pin and half-open coverage, directUTC interpretation,
  reject conflict, preserve overlap and preserveClaim gap. Provision the
  adapter with the pinned archive at
  `cts/wtc-zone-resolution/v1/fixtures/tzdata2025b.tar.gz`. Never infer host rules.
  Return ok true, empty errors and warnings, and the projection in
  the selected integration suite as result. Echo the exact typed claim consumed.
  Project cardinality and ordered candidates from zoneMapping, disposition and
  selected from the assessment. Project each candidate as canonical instant
  and signed offsetSeconds text. Null selected indicates no selection.
  This projection checks handoff only. Qualify resolution independently.

## Maintenance

Frozen runs check the pinned manifest, six suites, owning files and checker
inputs before and after execution. Keep pinned files immutable. Fork the
protocol for next if its behavior changes. The mutable matrix lives in `runners/wtc_civil_day_vectors.py`.
Regenerate the reviewed artifacts from the CTS root after intentional changes:

```sh
PYTHONPATH=runners python3 -c 'from run_aeonic_temporal_wtc_civil_day import LANE_ROOT; from wtc_civil_day_next import corpus; [(LANE_ROOT / name).write_bytes(data) for name, data in corpus().items()]'
```

The working runner compares these bytes before dispatch, including all suites, chains
and the separate integration expectations. The integration run also checks the
archive digest. Exit 0 means the requested check passed, 1 indicates execution
failures, and 2 indicates setup or artifact errors. Artifact validation never
credits protocol execution. Even exact protocol replay establishes neither native
semantic conformance nor a stable claim.
