# Protocol Index

Protocol Index is intended to specify how endpoints communicate and coordinate behavior. It will make this knowledge independently usable by software researchers and practitioners, with the distinctions needed to interpret and compare it.

## Development status

Internal v1 candidate for a bounded invoice exchange. Start with the
[offline guide](docs/offline.md), [research scope](research/PI-001.md),
[coverage register](research/acceptance.json) and [review briefs](research/operations.md).
The selected evidence passed structural and recorded-review checks.
No current trust approval, license grant or public release is implied.

The [normalized export](knowledge/domain.json) contains profile tables,
conditions, source and clause mappings. The [common package](knowledge/knowledge.json)
supports discovery and comparisons. Install the separately pinned adapter
for scoped negotiation, trace assessment and recovery. Six normalized
examples and six other inputs are in examples/.

## Purpose

Specify how endpoints communicate and coordinate behavior. This domain merits independent stewardship because its identities, evidence, revisions, and maintenance cadence differ from those of its neighbors. A completed index should let a reader identify the relevant subject, distinguish its variants and conditions, trace its evidence, and understand where the answer is unknown. Software Commons can reuse that reference across domains; engineers can use it to make decisions without conflating different meanings or contexts.

## Information coverage

The intended inventory includes: Versions, operations, negotiation, message order, transports, authentication modes, mandatory and optional features, retry and error semantics. Records should preserve stable identities and aliases, applicable classifications and relationships, source editions, version or time boundaries, historical changes, and conditions that affect interpretation. Where quantities or results are relevant, record their units, method, context and uncertainty rather than treating a bare value as universal. Expected evidence includes published protocol standards, amendments and normative interface profiles.

## Examples

These are illustrative modeling examples, not qualified research findings:

- Two protocol versions can require incompatible handshakes even when they share a name.
- Support for a base protocol does not establish support for an optional operation or authentication mode.

## Scope and ownership boundaries

Describe allowed exchange behavior. Integration owns what a particular pair of endpoints actually supports. References to entities governed elsewhere should identify the owner and immutable release or revision; they do not transfer authority. Distinguish an external source citation from a cross-index data dependency.

## Dependencies

Required inputs apply to the named cross-index output at the proposed scope, not to all independent research. Conditional inputs become necessary for the specific assertion or question that activates them. An external source can be consulted without requiring a Commons release.

### Required upstream data

None.

### Conditional upstream data

- [specification-index](https://github.com/software-commons/specification-index) â€” protocol specifications.
- [format-index](https://github.com/software-commons/format-index) â€” payload encodings.

### Independent external evidence

Published protocol standards, amendments and normative interface profiles.

### Direct downstream consumers

- [integration-index](https://github.com/software-commons/integration-index) â€” protocol and authentication.
- [software-atlas](https://github.com/software-commons/software-atlas) â€” protocol requirements.

## Evidence and methodology

Future work should identify authoritative primary sources for each kind of claim, inspect exact editions and relevant passages, and record provenance, scope, conditions and reuse restrictions. Claims need stable identities and revisions, explicit evidence and independent verification; preserve conflicting evidence and distinguish unknown, untested and inapplicable from negative results. Explain discovery methods, coverage, exclusions and remaining gaps without implying completeness. Publish reproducible versioned outputs with immutable references and qualification evidence only when applicable gates have been satisfied.

The [index policy](https://github.com/software-commons/.github/blob/main/docs/INDEX_POLICY.md), [index repository standard](https://github.com/software-commons/.github/blob/main/docs/standards/INDEX_REPOSITORY_STANDARD.md), and [evidence standard](https://github.com/software-commons/.github/blob/main/docs/standards/EVIDENCE_STANDARD.md) govern this work. See the committed adoption, workflow pins and qualification report.

## Relationship to Software Atlas

[Software Atlas](https://github.com/software-commons/software-atlas) is intended to use independently versioned knowledge to compare existing alternatives and evaluate opportunities for improvement. For example, two protocol versions can require incompatible handshakes even when they share a name. Atlas would combine the applicable evidence with a user's requirements and scenario, retaining uncertainty rather than treating this example as a finding.

## Related repositories

- [specification-index](https://github.com/software-commons/specification-index) â€” Identify an authoritative document independently of what it describes.
- [format-index](https://github.com/software-commons/format-index) â€” Define what data can be exchanged without loss of required meaning.
- [integration-index](https://github.com/software-commons/integration-index) â€” Determine whether products can run together and exchange the required information.
- [software-atlas](https://github.com/software-commons/software-atlas) â€” Help managers choose an intervention and developers judge the incremental value of a proposed project.
- [Software Commons governance](https://github.com/software-commons/.github) â€” shared mission, policies and standards.

## Development controls

SCIRS-2.0 at 2db0a594e7dbc50c62659c9e306e9c2e3c48a0da retains
the SCES v1.0 baseline protected by policy ruleset 30757536. The later
v1.0.1 exception for License Index does not apply. Use Commons Engine
1.1.1 at a86b40ced8a6c064b47033a14bcfcbd16f16a35f as pinned in the
shared knowledge workflow. Preserve each decision with its original
reader and data. Changing either requires fresh qualification.

Require strict GitHub Actions evidence and domain checks, resolved
conversations and PRs on main, without bypass, deletion or force push.
No GitHub approval count is required. Check names cannot authenticate
workflow changes. Maintainers must inspect controls, evidence selection
and release paths before merge. Independent scientific review and the
additional knowledge check remain mandatory for candidate qualification.
Licensing, third-party redistribution and publication are pending.

Run `python -B -m unittest discover -s tests -v` from the root. Use the
pinned policy validator separately against the committed tree.
