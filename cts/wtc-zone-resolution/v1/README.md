# WTC zone resolution qualification fixtures

This is an experimental, preparation-only target excluded from default CTS
selection. The proposed profile `aeon.wtc.zone-resolution.v1` and its cases
come from [roadmap #194](https://github.com/AltoPelago/roadmap/pull/194).
[Roadmap #193](https://github.com/AltoPelago/roadmap/issues/193) tracks
qualification and the adoption decision. The [draft profile and assertion
rules](https://github.com/AltoPelago/roadmap/blob/4bb160c1132ac2a9c85b362c88b88dc77ce1ebdc/aeon/proposals/temporal-convention/wtc-zone-resolution-production-profile.md)
describe the adapter inputs, output expectations, and common assertions.

Select `wtc-zone-resolution-cts.v1.next.json` explicitly. The suite preserves
all 69 reviewed case objects in order. CTS packaging adds the suite `id` and
stores the original `cases` array as `tests`. The manifest pins the merged
roadmap catalogue, the packaged suite, and every local authority fixture.

## Authority data

`fixtures/tzdata2024b.tar.gz` and `fixtures/tzdata2025b.tar.gz` are unmodified
IANA release archives. Their upstream URLs and SHA-256 digests are stored in
`authorityInputs`. The archives retain their original LICENSE notices. The
2024b and 2025b releases produce different results for the Asunción case.
The companion `reference-leap-2017.json` records the bounded reference
resolver control used to produce a contradicted leap assessment. It is a
test fixture and has no general leap-authority coverage claim.

## Offline preparation check

From the repository root, with Python 3.11+ and `zic` available:

```sh
python3 runners/check_wtc_zone_resolution.py
```

The checker verifies local SHA-256 pins and reconstructs the original roadmap
catalogue digest. It compiles selected source files from the vendored archives
into scratch TZif files and opens those files explicitly, independent of the
host timezone database. It checks the fixture's local candidate lists,
projections, intrinsic instants, selected gap boundaries, alias link, seasonal
offset controls, and release comparison.

The result reports `sutExecuted: false` and `acceptanceQualification: false`.
Policy assertions, the contradicted-leap handoff, and the AES, AEOS, and Tonic
boundaries require real adapters. Qualification requires two independently
implemented resolver paths and per-case results against these same authority
pins. The preparation check does not replace either implementation.

## Sun-dial boundary draft

[Roadmap #193](https://github.com/AltoPelago/roadmap/issues/193) tracks the
explicit resolver contract. The separate `wtc-zone-resolution-cts.v1.sun-dial.next.json`
manifest pins 21 draft vectors and the existing IANA 2025b archive. The
existing 69-case preparation target and its pins stay intact.

The draft reuses the `resolve` and `materialize` operation shapes from the
original catalogue. It adds these assertion conventions:

- `expected.claim` is the exact returned authored payload, including the offset
  and context. Normalize a binding's typed claim to its WTC payload.
- In test coverage only, `untilExclusive: null` denotes the exclusive end of
  the supported calendar domain. The six direct year-boundary cases use IANA
  `Etc/GMT` fixed-offset zones. Providers must supply the covered input date and
  the fixed offset needed for the relevant conversion.
- An omitted out-of-range result is normalized to null in assertions.
  `diagnosticScope: projection` identifies a projection failure on a result
  that retains a valid intrinsic instant. This can be normalized from a
  binding's structured diagnostic.
- The precedence pair uses the same configured archive, which contains the
  colliding `UTC` alias. Count public provider lookups. The `&UTC` input
  requires zero lookups. The `&Etc/UTC` control asserts a confirmed mapping
  and the selected authority without fixing the binding’s lookup count.
- For the `materialize` cases, first resolve using `trustedOverrides`.
  Then call the separate materializer on that result with the row's
  `gapPolicy` and, for the boundary shift, its `targetFractionDigits`.
  Assert the follow-on result's own provenance, including the authority
  identity, effective policies and displaced intrinsic instant. An adapter
  must not fill missing fields from the earlier assessment. Compare the
  pre-call and post-call raw assessment to assert `assessmentUnchanged`.
  Also check the returned authority coverage and the provenance on a
  post-assessment refusal.
  For `materializationAuthorityCoverage`, change only the follow-on
  configuration. The row explicitly sets `allowReassessment: false` to
  require use of the bound assessment and check refusal.
- For `withholdPreTransitionInterval`, expose the IANA 2025b Melbourne
  zone and declare the requested civil date covered, but withhold
  rule evidence before `2025-04-05T16:00:00Z` and mark it unavailable.
  Do not regenerate or extrapolate the missing interval. The unmodified
  IANA fixture establishes a two-candidate overlap.
- Normalize selection `origin` from an explicit binding result. Check
  raw cardinality including any proven `omittedOutOfRange` candidates.
  Do not infer membership or origin by comparing final timestamps.

The draft manifest is excluded from default selection. The existing
`check_wtc_zone_resolution.py` command still checks the original preparation
target. The Aeonic and Tonics replay adapters explicitly select this manifest.
[Roadmap #193](https://github.com/AltoPelago/roadmap/issues/193) tracks
the pinned replay evidence and adoption decision.
