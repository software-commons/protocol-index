# PI-F35 · Check for impossible client openings

**Private research experiment, unqualified.** A missing stream number
can hide a contradiction. For example, one connection cannot accommodate
the client openings 5, unknown, 3 under this local rule. The archived
reader returns `incomplete` for that trace. Recheck affected H2 and W2
answers before relying on them.

## Question and output

Does a known connection have an impossible sequence of client openings
even if missing identifiers can take any admissible value? Use the
[normalized trace](../docs/offline.md#transcript) input, chronological
events and stable connection names. From the checkout root with the
[pinned environment](../docs/maintenance.md) run
`python -B -m unittest research.check_stream_order -v` separately.
For a private inquiry, supply the independently checked document pin.

```python
from research.stream_order import OpeningCheck

result = OpeningCheck("knowledge", pin).assess(request)
```

The [experiment](stream_order.py) is separate from the package and CLI.
It retains the entire original response under `archived`. Its own
`finding` is either null or the first local contradiction. The summary
inherits the archived trace status, first index and reason unless the
local rule establishes an invalid result or an earlier invalid index.
An archived error wins ties. An inherited result carries no additional
endorsement. A null finding does not establish a valid completion.

The experiment never issues steps or scopes. If the reader accepted the
contradictory opening, `conflicts_with_archived_step` flags it. For
example, stream 5 without a connection followed by 5 and 3 on X can
leave 3 in the archived steps. Recheck that step and dependent scopes.
Preserve original answers as observations of the earlier reader.

## Local rule and prerequisites

`client-opening-order/1.0.0-draft.3` uses only the role prerequisite
present in the archived answer for this request. Follow it through the
evidence and temporal ledgers. Missing, withheld, withdrawn and expired
prerequisites suppress the added finding. The identity gate and all
other checks remain with the archived reader.

| Opening labels | Role gate | Scope of the selected record |
|---|---|---|
| H2 `C.PUT.headers`, `C.POST.headers` | [h2-4 revision 1](../sces/records/claim/h2-4--1.json), RFC 9113 §5.1.1 | Odd identifiers and no reuse |
| W2 `C.extConnect` | [w2-3 revision 1](../sces/records/claim/w2-3--1.json), RFC 8441 §§3–5 | Setting, protocol and new stream |

Order, capacity and shared parity are local profile restrictions.
The finding names its `rule`, lists the gate under `prerequisites`
and leaves issuer `evidence` empty. Keep archival evidence labels for
replay only. Neither role record alone establishes the full arithmetic.
Do not transfer H2 authority to W2 or infer a new issuer requirement.

The smallest possible next odd number starts at 1 on each connection.
An omitted or null number consumes one odd slot. Reserving the least
possible slot leaves the most room for later events. This lower bound
never assigns an identifier. A known odd opening must meet the bound
and advances it to that number plus two. After 2147483647 even an
unnumbered opening is impossible. Thus 1, unknown, 3 fails while
1, unknown, 5 permits a middle number and still lacks an observation.
Malformed numbers and unknown connections supply no new constraint.

An omitted actor follows the client prefix. Explicit null remains
unresolved. Every assignment that could satisfy this event would need
the client role, so its number still constrains a possible completion.
With openings 1, 2147483647, 3 and null middle actor, a client assignment
fails at 3. A server assignment fails at the middle event. An explicitly
contradictory actor remains a separate archived error. No actor is
filled in and no later step is certified here.

## Changes after the earlier experiments

Draft 2 could produce different findings for the same JSON fingerprint
when Python callers supplied an ordered mapping or integer enumeration.
Draft 3 encodes the caller's request once, enforces the reader's byte
limit and parses that snapshot before either path inspects the fields.
The regression compares complete answers and input and output digests
for openings 5, unknown, 3 in all three methods.

The earlier private draft could weaken the archived decision and add
steps by replacing the reader's handling of first-seen labels. This
experiment only adds a negative check. A loss or stray response at the
maximum between openings 1 and 3 leaves the original invalid result and
the original steps and scopes intact. Opening 5 followed by loss on 3
also retains the original failure. These labels and W2 settings have no
independent opening semantics here. The experiment does not adjudicate
the reader's treatment of loss, stray responses or all possible missing
routes. It excludes wire behavior, endpoint and business conclusions.

## Reproduction and remaining review

Apply [PI-001](PI-001.md), [PI-003](PI-003.md), [operation controls](operations.md)
and [governance](../AGENTS.md). Keep base
`cd669a9fefdc3e714111f6ef40153f3260204d0f`, invoice-v1-rc4 at
`264ca4a3547118251c7bab44dbc6878cd4bc47ec`, dataset 1.0.2, schema
1.0.0, rules and adapter 1.3.2, package 1.3.3, pinned Engine 1.1.1
and the 2026-12-29 research cutoff. Save the exact experiment commit
and rule alongside the archived reader, request, pin and answer.

The [research tests](check_stream_order.py) rebuild 39 distinct
counterexamples per method, including date and withdrawal controls.
Expect 81 decreases, 24 repeats and 12 intervals without room for the
missing opening. Preserve unknowns and identify exhaustion at the first
impossible event. The developer saw prior challenges and review findings.
Fresh independent verification, new successor pins, consumer review,
protected checks, clean builds, installed replay and rights decisions
remain outstanding for any adoption. Preserve prior records and releases.
