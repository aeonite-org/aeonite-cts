# Known-offset coordinate arithmetic snapshot 0.1

Frozen on 2026-12-09 as
`aeonic-temporal-known-offset-arithmetic-cts-v1-snapshot-0.1`, aligned with
`aeonic-temporal-known-offset-arithmetic-specs-v1-snapshot-0.1`. The default runner
recognizes the exact manifest bytes. Its binding and six suites are isolated
under `snapshots/0.1/`, and its owning source/schema use frozen paths. All 308
reviewed cases (303 operations, 4 returned-value chains and 1 non-vacuous law group),
fixture expectations, capability requirements,13 allowances and seven checker
helpers retain their bytes or meanings. Previous snapshots are unchanged.

The complete Arithmetic capability requires `shiftClock` and `difference` with an
explicit arithmetic profile. Shifts preserve the current offset frame. Differences
require singleton coverage and return exact Number/history bundles; their
per-operand temporal provenance remains separate metadata. This ordinary
86,400-second coordinate model makes no physical elapsed-time or UTC-realization
claim. Conversion stays in its separate profile.

Merged Aeonic provider `d39743c976749df3bb7555f7b3291d66bea11ab9` has the same tree as
reviewed `a57140fa9d56d137fbeda48ec9831c0a4d472f83`. Independent implementation QA
REV-2026-0746 found no actionable defects before merge. Fresh genuine JavaScript
Node 24.22.2 and independent Python 3.9.6 / 3.14.3 executions pass frozen `all`, frozen
explicit `arithmetic`, and mutable next 0.2:328 provider calls / 412 assertions each,
including 64 additive difference-law assertions. `all` and `arithmetic` select the
same complete capability. Actual returned values feed subsequent chain requests.

Raw runner reports record protocol execution only and keep semantic/provider/stable
qualification flags false. Even replay can satisfy protocol expectations.
`verification.json` separately binds the reviewed genuine source, merged provider
tree, actual commands, source hashes and report fingerprints. This author
qualification is distinct from an independent review of the new capture/runner.
Artifact-only, failed, filtered/incomplete, mutated and mutable results cannot
establish the immutable claim. Native capacity remains separate: 29 fresh default
probes per runtime isolate all 13 dimensions using recorded companion limits.
No Cartesian capacity floor, arbitrary native-object/VM allocation, process/heap/
disk/framing/browser or whole-chain guarantee follows.

Frozen schema/binding projections and captured suite hashes are fixed at capture
time. Mutable next advances to0.2 and can add valid independent fixtures without
forcing equality with the frozen target. The generator never writes frozen paths.
All exact pinned input bytes retain checkout attributes, including on CRLF
clients. The inherited hardened report writer protects inputs/aliases, validates
actual parent traversal, preserves report ownership/mode/ACL where supported, and
cleans staging after errors. No changes to that shared helper are introduced.

Consumer command defaults and stable claim adoption follow owning snapshot merge.
This capture does not modify the Aeonic engines or public defaults, publish or
release packages, adopt SANSA/Query/Rust, or resolve calendars/timezones/WTC/physical
time authority. The proposal lifecycle and disabled specification publication
remain intact. Capture/runner independent QA is separate from the completed
implementation QA; author checks below are not labeled independent discovery.

Author regression checks passed all 300 runner tests on Python 3.9 and 3.14 in
isolated CI-shaped dependency fixtures, followed by the added real-process replay
regression on both versions. That subprocess completes all 328 protocol calls
without receiving semantic/provider/stable qualification. CLI defaults, immutable
manifest mutation/re-encoding, frozen asset isolation and post-run integrity,
missing/filtered execution, independently evolving next, generator preservation
and source-bound evidence are covered. Real Git CRLF checkout conversion preserves
all pinned arithmetic artifacts. These checks do not substitute for independent
QA of the snapshot changes.
