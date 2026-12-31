# PI-003 operation review briefs

Each named entry in [the register](acceptance.json) is a separate
operation brief. Apply this common context to each entry and join its
cells to the named profile, binding, claim revision and disposition.
The expected value is the scoped claim under its recorded condition.
A profile choice or state machine restriction is editorial. The index
does not claim every lawful sequence is represented.

| Review field | All operation editions |
|---|---|
| Owner and selection | software-commons/protocol-index, invoice-v1-rc4, frozen 264ca4a3547118251c7bab44dbc6878cd4bc47ec |
| Versions | Dataset 1.0.2, schema 1.0.0, rules and adapter 1.3.2. Engine 1.1.1. See AGENTS.md and README.md for pins |
| Scope and typed result | See the operation entry and [offline contract](../docs/offline.md). Only declared profiles, normalized events and selected clauses |
| Context and priorities | Caller order only when explicitly requested. A known mandatory failure defeats a path. One proven complete tuple suffices. No inferred fallback |
| Mapping | Resolve each registered claim ID through domain.json ledger and sources. Link type compare-with is an editorial navigation aid. P1 names profile inventory, P8 supplies comparison context. Protocol facts retain issuer authority |
| Peers | registry/peer-pins.json is a lookup inventory. No bundled peer material or rights grant. Peer failure withholds the lookup. No transitive authority |
| Controls | Register A1–A16 and tests. Four common fixtures per operation cover selected queries. Conflict fixtures include competing alternatives or mismatched attributes, without asserting an issuer dispute. The adapter additionally tests direct declaration conflicts |
| Evidence | 83 selected revisions, six rejected predecessors. Independent scientific findings in sces/records. Machine report in sces/releases/invoice-v1-rc4. Private holdout receipts outside Git |
| Limitations | Same-model independent Codex runs. No human endorsement, universal completeness, product support, live trust or owner licensing decision |
| Decision | Structural qualification only. Installed and technical review decisions are separate and apply only to their recorded bytes. Any defect suspends affected conclusions |
| Reproduction | See offline guide, qualification report and checksums in delivery. Repeat affected verification on changed inputs, terms, dates, corrections, new reader or adapter |

For each operation apply [the temporal brief](PI-003.md) to only the
premises needed. Later inquiries remain conditional on the pinned
edition and declare uncertainty. Unavailable evidence never establishes
a negative fact. Exercise test_temporal.py and the installed replay.

## Trace correction in adapter 1.2.1

The W2 setting is a connection prerequisite. In adapter 1.2.0, a
missing actor or a client claiming to send S.enable still produced
seven verified stream steps and a completed invoice scope. Withhold
those steps until an independently valid opening, while retaining
locally observed failures. A missing connection must not prevent a
confirmed setting on another connection. Reject extra fields without
masking other violations or unknowns in the same observation.

The test_setting cases in tests/test_corrective.py exercise invalid,
missing, restored and unrelated settings. test_mixed covers simultaneous
findings in all six profiles. The adapter correction changes no issuer
assertion or evidence deadline. Preserve the prior adapter with its
original data for replay. Recheck changed behavior independently before
any approval.

## Peer correction in adapter 1.3.0

The 1.2.1 peer response could expose evidence for withdrawn rows
through a resolver trace or profile link. Recheck all eight attributions
and discard earlier peer answers. The adapter now checks the package,
reader, selected identity and original row digest. It returns only the
fields covered by the row's claim keys. Document resolution remains an
internal identity check. No conclusion about excluded documents,
adjacent profiles or current applicability follows.

Exercise a withdrawal on each record, claim and source, including
sources shared by multiple records. Recheck before, at and after the
exclusive deadline. Verify that a withdrawal confined to a different
row leaves the answer unchanged and discloses none of that row's
claims. Retain nulls. Reject a changed digest or incomplete binding.
See [the response guide](../docs/offline.md#reading-a-peer-attribution-in-adapter-130)
and [the focused tests](../tests/test_peer_isolation.py). Keep 1.2.1
with its original data for historical replay.

## Pending MQTT 3.1.1 exchange in 1.3.2

Review `trace` on a retained publisher session with CleanSession zero
at reconnect. In 1.3.1, the unsupported explanation at `S.cleanNew`
asserted a resend obligation even when the recovery premise had been
withdrawn. Recheck any use of this explanation. The trace never
issued a recovery action.

For the new check use M3-P7, claim `m3-9` revision 1. Resolve it with
the same date, edition and withdrawal limits as the other event checks.
A usable premise supports identifying a recovery boundary. The profile
does not model the continuation here. Give no instruction to resend.
In particular, receipt of PUBREC and sending PUBREL are distinct phases.
An unavailable premise cannot support an explanation about recovery.
Retain independent failures and the usual status priority.

Test [all four pending phases](../tests/test_new_session.py), a clean
reconnect, an uninterrupted exchange, a contradictory Session Present
flag, unrelated withdrawal, source withdrawal and the June 2027 cutoff.
The [consumer example](../docs/offline.md#mqtt-311-reconnects-in-adapter-132)
illustrates the new diagnostic. No change to `recover`, the six profile
tables, common operation values, selection or research cutoff is proposed.

Keep 1.3.1 at `5f364767c6a60536b3abc3dc25353fe47fa29a14` with
document `1d9c0f4729c88fa08a46d38a3c04e3236c75ff647fdcc816ce6735bc4d3af432`
for historical replay. Pair the revised rules and adapter only with their
own document. Recheck the new bytes independently. The recorded SCES
selection alone cannot authorize distribution or certify a current result.

## Comparison link correction in 1.3.1

Apply [PI-002](PI-002.md#decision-boundaries) to the existing
`inspect` (get) and `related` (traverse) operations. In 1.3.0 the
common inspection lacked the target P1 in its trace. Traversal read
that identity from the target record. Both link objects carried only
the editorial `invoice-scope` and the source P8. Recheck consumers of
those link objects and inspection traces.

| Directed link | Source P1 | Source P8 | Target P1 |
|---|---|---|---|
| H2 to H1 | h2-1 | h2-9 | h1-1 |
| M5 to M3 | m5-1 | m5-11 | m3-1 |
| W2 to W1 | w2-1 | w2-10 | w1-1 |

Each listed claim is revision 1. Keep the policy on every link.
Inspection also traces the source obligations. Traversal requires
only the link premises. No reverse link or target obligation follows.
Preserve all issuer conditions and the [temporal limits](PI-003.md).
The [link tests](../tests/test_link_evidence.py) check the evidence
ledgers and each missing premise. For the common cases reconstruct
links from the table and registry IDs, preserving all other fields.
Only two inspection and three traversal value hashes change.

Keep commit `a838d90d876c38d36a6f1045a772cda4707044d4`, its 1.3.0
adapter and rules, cases and original document
`6ea23ff15fa2fc88e250d5a3969a8c44b864ec2fea0dc5773b3f0fa7442a7f0c`
together for replay. The [successor](../docs/offline.md#comparison-links-in-131)
uses the same internal RC4 selection and Engine. It needs independent
review and fresh checks on its own bytes. No approval transfers.

## Discovery and disagreements

Inspected RFC Editor editions and errata, Datatracker update metadata,
IANA method and media registries and issuer MQTT artifacts. The HTTP
pilot distinguished response negotiation from request format. Erratum
7138 corrects an example in RFC 9110. Apply the specificity text.
IANA method registrations share lineage with the RFCs. The retry
pilot separates intended effect from response identity and completion.
Use the corrected MQTT 3.1.1 edition and 5.0 separately. The issuer's
HTML and authoritative office documents are alternate renderings.
Only the latter are selected for MQTT. RFC 7111 §5.1 supplies the CSV
registration. No representation preservation or validation is inferred.

| Lead | Disposition and reason |
|---|---|
| RFC 7230 | Historical context for HTTP/1.1, no current decision delegated to it |
| RFC 9931 | Optimistic transitions excluded. W1 waits for handshake success |
| RFC 7936, 8307 | Registry procedures and well-known paths outside the selected operation |
| RFC 7692 | No compression extension offered |
| RFC 7301, 7617 | TLS establishment and actual credentials outside normalized observations |
| RFC 4180, 8259 | Payload leads only. No JSON or CSV parser claim |
| RFC 6455 corrections 3150, 3433, 3473 | Key examples, repeated extension fields and parallel establishment outside one verified opening |
| Specification gaps | 9113, 6455, 8441 and 4180 lacked exact matches in the pinned peer. Retain primary sources |

## Defect history

- Six first revisions failed. Accept discretion needed its own condition,
  the HTTP/2 TE exception was missing, a NO_ERROR reset did not compel
  unconditional retention and the WebSocket control limit counts payload
  octets. See the six review-failed dispositions and their supported
  revision-two successors. Re-run the negotiation, HTTP and frame tests.
- A W2 S.enable observation returned incomplete before any frame.
  Restrict mask checks to actual WebSocket frames. Both openings are
  regression cases in test_websocket.
- The first selection used profile traversal order. SCES sorted the report
  by claim ID and the common active-selection verifier rejected the
  mismatch. Sort the identical set by claim ID before qualification.
- The Specification reader has resolve without get. Use the exact
  five-field query and require the one expected ID. All five documentary
  lookups and three Format lookups replayed against the pinned packages.

## Correction round after the first installed audit

The first candidate at 406d27cd78ad2dac41edafd37fc289fde888d59d
was never accepted or published. Its selection, report, complete
tree and six prior rejected claim revisions remain reproducible from
Git history. The new source adds four claims to the 79 supported
revisions. The disposition for an earlier review cannot authorize
the revised product.

| Adverse observation | Correction and check |
|---|---|
| S.enable on stream 1 did not enable stream 3 on X | Track the setting by connection per RFC 8441 §§3–5. Reuse it on 3 and 5, withhold it on Y |
| A refusal could assert session present | Add P3 early-publish and refusal clauses, reject present on refusal and leave unobserved present incomplete |
| Removing the QoS 2 path still allowed PUBCOMP recovery | Include MQTT P3 session constraints and the matching P4 delivery path. Withdraw m5-7 to suppress completion |
| CSV response preferences survived withdrawal when the request was JSON | Include RFC 7111 for either direction and reject malformed preference pairs |
| Peer identity available before the edition existed | Require the reviewed historical lower bound and each peer’s own deadlines |
| Swapping P1 and P2 labels passed compilation | Match predicate, exact claim, selected dependencies, reviewed disposition and checked report |
| Placement of response preferences was unclear | Place response and accept directly inside inputs |

The operation register lists the union of cells and the applicable cells per profile. The first correction omitted P3 and P4 from its recovery brief. The test_operation_mapping regression now checks every operation and profile against the evidence returned.

Reproductions live in test_review_regressions, test_array_boundaries,
test_reject_binding_swaps, test_compiler_review_gate,
test_installed_contract_limits and test_pinned_peer_boundaries.
The 316 structural rows from the preimplementation reviewer formed the
basis of the tables. Two application outcome rows are editorial. The
reachability test covers every row's source through depth 12. This does
not establish guard feasibility or enumerate every possible event value.
