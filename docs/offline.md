# Offline consumer guide

Use Python 3.12 or 3.13. Package 1.3.3 corrects command-line handling
of peer directories. The rules and adapter remain at 1.3.2 and require
the matching document below. This is an internal candidate. Keep earlier
kits with their original readers and document pins for replay.

The private kit includes the two wheels, engine
notices, candidate bytes and an isolated replay script. From its root run

```sh
python -I -B replay.py
```

The script checks the manifest, installs into a temporary directory with
pip indexes disabled, runs registered common cases and sends all examples
through the installed adapter. Keep the archive digest separately.
Checksums establish identity only. No signer or live approval is bundled.

For interactive work in a clean virtual environment install both wheels
from the kit. From a POSIX shell run

```sh
python -m pip install --no-index --no-deps wheels/*.whl
python -I -m protocol_index knowledge 2daa2b4ecf0dc881d3b8ca852cf57280006a5b99e1825910b945af6d6a904232 < examples/fallback.json
```

PowerShell users can pipe `Get-Content -Raw examples/fallback.json` into
the same interpreter command without the input redirection. The JSON
interface is one UTF-8 request on stdin and one JSON response on stdout.
Supply the document pin from independent custody. The CLI rejects bad
packages, unknown operations and invalid input with exit 2. An evaluated
negative or incomplete observation has exit 0. Read both the outer
status and the operation value. Every interpretation remains unqualified.

## Request

Use an object with operation, as_of (Gregorian YYYY-MM-DD), inputs and
optional withdrawn, a list of exact claim, source or peer keys. The
adapter treats as_of as the requested UTC day, never the local clock.
For example, this request uses the most recent reviewed editions in
this package to evaluate an inquiry 30 days after observation.

```json
{"operation":"discover","as_of":"2027-01-29","inputs":{}}
```

The result lists six profiles and reports conditional-reuse. Check
both status and temporal on every request, including partial results.

* historical evaluates a past day within the recorded historical window.
  The prior discovery cutoff was December 29, 2026. Retrospective
  analysis does not establish what was known at the time.
* observation selects the December 30 observation at 07:13:38.576503 UTC.
  This describes one inspection and makes no whole-day guarantee.
* conditional-reuse answers a later inquiry assuming the same editions,
  conditions and evidence still apply. observed_at and snapshot_at keep
  the original observation instant. The selection reports its own
  evaluation date and evidence report digest. current_verification is
  always not-verified. A consumer requiring live confirmation must defer.

Each temporal.premises entry gives the inclusive applicability start
and any exclusive end. A null end means no end is recorded. Exclude
the RFC publication month and use the exact OASIS publication day.
Intersect applicable profile, claim and source limits. revalidate_by
is a separate maintenance deadline. usable_until_exclusive is the
earliest applicable end or deadline across evidence returned. A null
aggregate means no usable premises. Check individual withheld reasons
and partial results before relying on a specific conclusion.

Local inputs in this candidate are due June 30, 2027 at midnight UTC.
June 29 is therefore the last eligible day absent an earlier trigger.
Later queries withhold affected conclusions. No automatic renewal,
fallback to historical facts or claim of continuous validity occurs.
Supply known corrections, changed terms or other adverse events using
withdrawn on every affected request until reviewed. Offline use cannot
detect external events. Re-evaluate dependencies before reusing cached
answers. For exact prior behavior use the corresponding archived kit.

| Operation | Inputs | Value |
|---|---|---|
| discover | {} | Versions, capabilities and available profile codes |
| find | query | Literal substring in id, alias or name, possibly empty result |
| inspect | id | Exact identity or a unique alias with facts and outgoing links |
| compare | left, right | Aligned fields and equality. No ordering across version schemes |
| related | id | Directed compare-with links, newer context to comparison baseline |
| filter | operation | Inventory membership partition |
| negotiate | sender, receiver, alternatives | All alternatives with component reasons |
| trace | profile, events | Steps, first problem index, scopes, next events and state |
| recover | profile, operation, phase | Inert action classification and uncertainty |
| peer | dataset, label | Optional historical peer lookup |

Use H1/H2 for HTTP/1.1 and HTTP/2, W1/W2 for WebSocket over those
contexts and M3/M5 for MQTT 3.1.1 and 5.0. Aliases can be ambiguous.
The common reader exposes the five inventory operations directly
without temporal or simulated withdrawal overlays. The installed
adapter adds these overlays and stateful operations. The engine does
not express ordered transcript transitions or scoped correlation maps.
The adapter never imports an extension selected by data.

A partial inspection omits unavailable obligations and links. The
withheld map and reasons identify gaps. Comparisons use null equality
when a side is incomplete. An unavailable identity blocks the dependent
record. Inventory membership and caller declarations do not imply
successful negotiation. Every returned clause has its own citations.

### MQTT 3.1.1 reconnects in adapter 1.3.2

Suppose the publisher loses its connection with a QoS 1 or QoS 2
exchange pending. It retained the session and reconnects with
`clean` false. The server reports a new session (`S.cleanNew`).
The trace cannot certify continuation across that boundary.

Read the issue on that event. An `unsupported` recovery explanation
cites `m3-9` in its evidence list. With `"withdrawn":["m3-9"]`, the
same check reports `unavailable` and identifies the missing premise.
Other independent issues can still determine the overall trace status.
Neither response directs the publisher to resend a packet. Use `recover`
with the observed phase and session facts for a separate assessment.

For example, start with the first three events in `examples/M3.json`.
Append these events to the same array and submit the trace with and
without that withdrawal.

```json
[
  {"event":"loss","connection":"X","session":"S"},
  {"event":"C.reconnect","connection":"Y","session":"S","clean":false,"user":false,"password":false},
  {"event":"S.cleanNew","connection":"Y","session":"S","present":false}
]
```

### Comparison links in 1.3.1

Each `compare-with` link in `inspect` and `related` names both profile
identities (P1), the source comparison context (P8) and the editorial
`invoice-scope` policy. The link offers navigation only. It establishes
no compatibility, preference, product support or authorization.

For example, submit this request to the adapter.

```json
{"operation":"inspect","as_of":"2026-12-31","inputs":{"id":"H2"}}
```

The outgoing link to H1 cites `invoice-scope`, `h2-1`, `h2-9` and
`h1-1`. In the common reader, look up these keys in the trace.
In the adapter, follow the three claim keys through `evidence` to
their conditions and citations. Adding `"withdrawn":["h1-1"]` to
the request hides the link and leaves the H2 obligations intact.
Withdrawing `h2-9` hides the link and that clause. Withdrawing `h2-1`
withholds the H2 record. Check `withheld`, `reasons` and `temporal`
before interpreting an empty result.

Earlier common inspections omitted the target identity from the
trace. Repeat affected inquiries with the corrected pair and retain
the original bytes for [historical replay](../research/operations.md#comparison-link-correction-in-131).

### Negotiation

An endpoint has role, offers, optional denies, exhaustive (defaults
open), and features (boolean map). Each offer, denial and alternative
has profile, operation, payload and authentication. Require the same
complete tuple on each side. The context fixes transport as reliable
TLS with the profile's wire protocol. Exact payloads are application/json
or text/csv;header=present or text/csv;header=absent. These are application
declarations for WebSocket and MQTT. The sender and receiver must be
client and server, or publisher and broker. Authentication is an inert
label, with none reserved for no mechanism. Any other label requires
sender feature ready. Never supply secrets. Mode agreement cannot
establish authorization.

An alternative can add requires (feature names required at both ends),
ack (require protocol response) and M5 max_qos (0, 1 or "omitted" for
inspected absence). W1/W2 require invoice-subprotocol and W2 additionally
requires extended-connect. A missing feature stays unresolved. Mark
first true to choose the first satisfied alternative by caller order.
No other ranking is applied. Optional response and accept are siblings of alternatives in inputs. Together they
specify an HTTP response preference. Use a concrete response media
value and ranges of the form {"media":"text/*","q":500}, with integer
thousandths 0 through 1000. Exact parameterized range precedes plain
media, subtype wildcard and */*. A zero fails the caller's requirement
to honor Accept. This does not prohibit a server from disregarding
preferences. Request payload and response preference are independent.

### Transcript

Use the six complete examples and domain.json profiles[*].transitions
as the event vocabulary. Each row contains current state, event, next
state. C and S denote initiator and peer. Give every event a connection,
also an odd stream for H2/W2 (except connection-wide S.enable) and session for MQTT. Each scope begins
idle. A scope models one invoice. Consecutive chunks and control events
can repeat. The trace describes normalized complete header blocks and
observed frames, without parsing wire bytes. A violation means a
violation of this bounded profile. Unlisted event names are unsupported.
Read issues for every detected invalid, unsupported, unavailable or
incomplete observation, in that decision priority. first and reason
identify the earliest issue of the decisive kind. Missing observations
stop certification of that scope. Later independent checks can still
establish violations. Steps and scopes describe verified prefixes only.
Next events are vocabulary from the table, without a promise of eligibility.
An outstanding
response is incomplete. Closure and invoice success are separate.

HTTP C.PUT.headers or C.POST.headers declares length in octets.
H2 also requires connection_fields (forbidden fields observed, excluding
TE) and accepts te equal to trailers. C.chunk and C.last supply size.
A successful PUT result requires created. A 401 requires challenge.
S.100 presumes a valid expectation. S.*.begin opens a body finished by
S.last. S.*.end is a complete response. S.refusedBeforeProcessing is
REFUSED_STREAM. S.resetNoError preserves an early complete response.

WebSocket opening events assume verified preconditions including version
13. W2 S.enable applies to the entire connection. Its optional stream is an
observation label and does not consume a stream. New streams share a
verified setting. A malformed or incomplete setting cannot establish a
verified stream prefix. A later valid setting on that connection can
support new streams. It cannot retroactively verify earlier openings.
Unexpected event fields are invalid. The adapter still checks recognized
fields and reports independent omissions and violations.
The extension field must be false and selected must be an offered invoice.
Frames require masked. Final text requires utf8 for the entire message.
Control events carry fin and literal data measured as UTF-8 octets.
Close examples use an empty payload. Ping obligations use the most recent
challenge. S.outcome is a synthetic application message, never inferred
from transport or Pong.

MQTT connect and reconnect include clean, user and password flags, plus
effective expiry in seconds for M5. Accept and resumed CONNACK observations
include present and M5 maximum. Use omitted for verified absence of the
maximum property. Publish or retransmit with dup and packet 1..65535
except QoS 0, which omits packet. M5 acknowledgement events must declare
success. Only successful delivery paths are inspected. A refused CONNACK requires present false. A loss can lead
to reconnect under the same session on a new connection. Session
retention including elapsed expiry and external overrides is an input
premise. S.present asserts independently confirmed continuity.

### Recovery and peers

HTTP phases are response-lost and H2 refused-stream. Boolean premises
include failed_retry, unapplied, idempotent, or the conjunction of
enforced, same_key, same_payload and within_window. The last four are
an explicit application guarantee. WebSocket uses abnormal-close.
MQTT uses the last confirmed publish, puback, pubrec, pubrel or pubcomp
applicable to the operation. Declare clean, retained and present when
known. Acknowledgement is scoped to the broker.

Supply one optional `--peer DATASET DIRECTORY` pair per independently
obtained package. To provide both peers, append
`--peer specification-index SPEC_PATH --peer format-index FORMAT_PATH`
to the command before redirecting stdin. Replace each path with the
corresponding local directory. Use exact dataset names. Repeating a
dataset, even with the same path, exits with code 2 and a diagnostic on
stderr before reading stdin or opening any package. No JSON is written.
Earlier clients kept the last directory for a repeated dataset.

The 2026-12-29 historical snapshot remains
available. Later conditional-attribution answers identify only that
pinned record, with its separate acquisition timestamp. Specification
and Format claims and their sources are due March 29 and June 29,
2027 respectively, both exclusive. Use specification-index with RFC 9110, or format-index
with CSV (header present). See domain.json peers for the complete
inventory, pins and record IDs. Uninstalled packages withhold only
peer answers. Withdraw one peer record or claim with its exact dataset
name followed by / and the record ID, claim key or source key. These lookups cannot confer current trust.

#### Reading a peer attribution in adapter 1.3.0

Adapters before 1.3.0 returned a complete peer response in `value.record`.
It could include other records after their withdrawal. Discard those
peer responses and query again with a matching corrected package.
The local protocol operations and their deadlines are unchanged.

For example, install the pinned Specification package separately, pass
`--peer specification-index PATH` and submit this request.

```json
{"operation":"peer","as_of":"2026-12-31","inputs":{"dataset":"specification-index","label":"RFC 9110"},"withdrawn":["specification-index/c-http7230-0"]}
```

On success, read `value.record.id`, `label` and `row_sha256` for the
original row and `facts` for the attributed fields. A `document-identity`
result gives issuer, designation and edition. A `format-profile` result
gives the profile facts. Null values remain in the facts and their names
appear in `unknown_fields`. Follow the row and field evidence keys to
`claims` for revisions. The `sources` map lists this row's source keys
and deadlines. These keys are local to the named peer.

There is no nested Engine trace, exclusion list or relationship to
another row. The request above can still identify RFC 9110. Withdrawing
`specification-index/c-http9110-0` instead withholds the record.
An unavailable answer has no record. Read `value.reason` and the
top-level `temporal` object before using an answer.

Bound requests to 1 MiB including whitespace, 1024 events, 64
alternatives, offers, denials, ranges, protocol offers, feature names or
required features per list and 256 withdrawal entries. No generated
Boolean lists, recursive traversal of trace cycles or implicit retry.
Missing facts are never equal. Use null only for unknown observations
where accepted. Blank or reserved metadata is invalid. Literal control
data can be empty. Evidence keys resolve through the result ledger to
statement, role, conditions, modality, issuer URL, digest and clause.
