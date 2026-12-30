# PI-001 operation review briefs

Each named entry in [the register](acceptance.json) is a separate
operation brief. Apply this common context to each entry and join its
cells to the named profile, binding, claim revision and disposition.
The expected value is the scoped claim under its recorded condition.
A profile choice or state machine restriction is editorial. The index
does not claim every lawful sequence is represented.

| Review field | All operation editions |
|---|---|
| Owner and selection | software-commons/protocol-index, invoice-v1, frozen 2771f2fcfa827d9076f709cd911a78d34806ffa7 |
| Versions | Dataset, schema, rules and adapter independently 1.0.0. Engine 1.1.1. See AGENTS.md and README.md for pins |
| Scope and typed result | See the operation entry and [offline contract](../docs/offline.md). Only declared profiles, normalized events and selected clauses |
| Context and priorities | Caller order only when explicitly requested. A known mandatory failure defeats a path. One proven complete tuple suffices. No inferred fallback |
| Mapping | Resolve each registered claim ID through domain.json ledger and sources. Link type compare-with is an editorial navigation aid. P1 names profile inventory, P8 supplies comparison context. Protocol facts retain issuer authority |
| Peers | registry/peer-pins.json is a lookup inventory. No bundled peer material or rights grant. Peer failure withholds the lookup. No transitive authority |
| Controls | Register A1–A16 and tests. Four common fixtures per operation cover selected queries. Conflict fixtures include competing alternatives or mismatched attributes, without asserting an issuer dispute. The adapter additionally tests direct declaration conflicts |
| Evidence | 79 selected revisions, six rejected predecessors. Independent scientific findings in sces/records. Machine report in sces/releases/invoice-v1. Private holdout receipts outside Git |
| Limitations | Same-model independent Codex runs. No human endorsement, universal completeness, product support, live trust or owner licensing decision |
| Decision | Structural qualification only. Installed and technical review decisions are separate and apply only to their recorded bytes. Any defect suspends affected conclusions |
| Reproduction | See offline guide, qualification report and checksums in delivery. Repeat affected verification on changed inputs, terms, dates, corrections, new reader or adapter |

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
