# Protocol Index

Protocol Index is intended to specify how endpoints communicate and coordinate behavior. It will make this knowledge independently usable by software researchers and practitioners, with the distinctions needed to interpret and compare it.

## Development status

Internal v1 [candidate for conditional use of pinned editions](research/PI-003.md) for a bounded invoice exchange. Start with the
[offline guide](docs/offline.md), [research scope](research/PI-001.md),
[coverage register](research/acceptance.json) and [review briefs](research/operations.md).
For later dates, read temporal in the adapter response. It gives
the actual observation time, dependencies, deadlines and uncertainty.
The selected evidence passed structural and recorded-review checks.
These checks imply no current trust approval or public release.

The [normalized export](knowledge/domain.json) contains profile tables,
conditions, source and clause mappings. The [common package](knowledge/knowledge.json)
supports discovery and comparisons. Install the separately pinned adapter
for scoped negotiation, trace assessment and recovery. Six normalized
examples and six other inputs are in examples/.

## Purpose

Specify how endpoints communicate and coordinate behavior. This domain merits independent stewardship because its identities, evidence, revisions, and maintenance cadence differ from those of its neighbors. A completed index should let a reader identify the relevant subject, distinguish its variants and conditions, trace its evidence, and understand where the answer is unknown.

## Information coverage

The intended inventory includes: Versions, operations, negotiation, message order, transports, authentication modes, mandatory and optional features, retry and error semantics. Records should preserve stable identities and aliases, applicable classifications and relationships, source editions, version or time boundaries, historical changes, and conditions that affect interpretation. Where quantities or results are relevant, record their units, method, context and uncertainty rather than treating a bare value as universal. Expected evidence includes published protocol standards, amendments and normative interface profiles.

## Examples

These are illustrative modeling examples, not qualified research findings:

- Two protocol versions can require incompatible handshakes even when they share a name.
- Support for a base protocol does not establish support for an optional operation or authentication mode.

## Scope limits

Describe permitted exchanges independently of support by particular endpoints.

[Software Commons knowledge architecture](https://github.com/software-commons/.github/blob/main/docs/KNOWLEDGE_ARCHITECTURE.md)

## Evidence and methodology

Future work should identify authoritative primary sources for each kind of claim, inspect exact editions and relevant passages, and record provenance, scope, conditions and reuse restrictions. Claims need stable identities and revisions, explicit evidence and independent verification; preserve conflicting evidence and distinguish unknown, untested and inapplicable from negative results. Explain discovery methods, coverage, exclusions and remaining gaps without implying completeness. Publish reproducible versioned outputs with immutable references and qualification evidence only when applicable gates have been satisfied.

The [index policy](https://github.com/software-commons/.github/blob/main/docs/INDEX_POLICY.md), [index repository standard](https://github.com/software-commons/.github/blob/main/docs/standards/INDEX_REPOSITORY_STANDARD.md), and [evidence standard](https://github.com/software-commons/.github/blob/main/docs/standards/EVIDENCE_STANDARD.md) govern future work. SCES adoption is required before substantive research. This charter does not claim those controls have already been implemented or passed.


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
Third-party redistribution and publication remain pending.

Run `python -B -m unittest discover -s tests -v` from the root. Use the
pinned policy validator separately against the committed tree.

## License and attribution

For authorized original contributions, [Apache-2.0](LICENSE) covers code and tests. [CC BY 4.0](LICENSE-DATA) covers data and documentation. Credit Software Commons Protocol Index contributors and retain individual credits. See [NOTICE](NOTICE) for attribution, exclusions and upstream terms. Existing grants and specific notices remain in effect.
