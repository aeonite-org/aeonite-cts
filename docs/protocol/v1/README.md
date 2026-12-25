# CTS Protocol v1

The separate [header and prose targets](../v2/runner-contract.md) require
`cts.protocol.v2`. The rules below continue to apply to v1 manifests.

Normative protocol documents for CTS runner/SUT contracts.

## Status
- Version: `cts.protocol.v1`
- Scope: v1 CTS lanes (`aeos`, `annotations`, `core`, `aes`, `canonical`, `sansa`, `asp`, `aeonic-operations`)

## Documents
- `runner-contract.md` - common invocation, envelope, diagnostics, and matching rules.
- `lane-aeos.md` - AEOS lane payload contract.
- `lane-annotations.md` - annotation lane payload contract.
- `lane-core.md` - core parse/addressing lane payload contract.
- `lane-aes.md` - AES emission lane payload contract.
- `lane-asp.md` - ASP lane payload contract.
- `lane-canonical.md` - canonical formatting lane payload contract.
- `lane-sansa.md` - SANSA Addressing, Resolve, and Query suite contract notes.
- `lane-sansa-local-position.md` - Direct JavaScript Resolve rank conformance and the historical standalone development target.
- `lane-aeonic-operations.md` - typed scalar comparison, symbolic results, policies, resource boundaries and capability selection.
- `lane-aeonic-temporal-civil-datetime.md` - exact unqualified civil date-time sets, independent complete capabilities and portable admission.
- `sut-envelope.md` - AEOS compatibility contract retained for transition.
- `sut-invocation-examples.md` - non-normative examples for working-directory and environment-aware SUT launches.

## Version Policy
- Protocol-major changes require `cts.protocol.v2`.
- Lane suites MUST declare protocol version in manifest metadata (for example `sut_protocol: cts.protocol.v1`).

- `lane-aeonic-temporal-civil-clock.md` - mutable standalone clocks, exact relative-day sets and independent complete capabilities.
