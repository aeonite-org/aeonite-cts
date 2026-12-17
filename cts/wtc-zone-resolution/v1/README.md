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
