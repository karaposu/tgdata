---
model: claude-opus-5-5[1m]
effort: unknown
---

# Critic — plan.md for issue #73

**Verdict: IMPLEMENT AFTER FOLDING THESE IN**

Falsifier: Telethon 1.45.0's real sender putting something other than the sent request object on
the error (`None`, or a different object), so the worker never has a request to name.
Affordable now: yes — minutes, offline. **Run on 2026-11-29: it holds.** The real
`MTProtoSender._handle_rpc_result`, given a pending `RequestState` for
`InvokeWithoutUpdatesRequest(upload.GetFileRequest(...))` and an `RpcError(420, 'FLOOD_WAIT_7')`,
sets a `FloodWaitError` with `seconds == 7`. Its `error.request is sent` is `True`, and it names
as `upload.GetFileRequest`.

## High level summary

The plan is sound and small. Its shape — reuse the existing naming helper, add one guarded,
bounded key in one branch, prove it directly and through the real worker, document it — survives
every check. The premises it declares closed were re-checked here, and all hold:
- the worker's client wraps every request, downloads and lookups included;
- the helper unwraps and names them correctly;
- all 816 Telethon request names fit the bound;
- the import is safe;
- Telethon's real sender attaches the sent object;
- the worker's health frames use the same names for reads and for lookups.

The plan's own step 3 approach was run end to end through the real worker with the planned code
applied in memory. History, lookup, `delivery_failed` and media downloads all came back named
(probe output below).

Two Medium findings, both in the tests rather than in the code:
- **Risk 1:** one planned "omitted" case cannot pass as written. A request class defined in the
  test module is named `__main__.Custom` when the suite runs as `python -m …`, and that name
  passes the bound.
- **Risk 2:** no planned test observes Telethon's real sender attaching the request. The
  worker-level tests supply that step, so a later Telethon upgrade could drop the key while every
  test stays green.

One Low: the docs do not say that consumers should ignore error keys they do not know, which is
what makes an additive key safe.

Probe output, worker-level (the plan's step 1 applied in memory; sockets blocked):

```
read  : sent as ['InvokeWithoutUpdatesRequest'] | error {"category": "telegram_error", "type": "FloodWaitError", "name": "FLOOD_WAIT_X", "code": 420, "wait_seconds": 7, "request": "messages.GetHistoryRequest"} | health ['messages.GetHistoryRequest']
lookup: sent as ['InvokeWithoutUpdatesRequest'] | error {... "wait_seconds": 5, "request": "contacts.ResolveUsernameRequest"} | health ['contacts.ResolveUsernameRequest']
dfail : code delivery_failed | source_error {... "wait_seconds": 7, "request": "messages.GetHistoryRequest"}
media : sent as ['InvokeWithoutUpdatesRequest'] | error {... "wait_seconds": 30, "request": "upload.GetFileRequest"} | partial True
```

## Premise Inventory

Ranked by waste if false. Nothing is hedged in the plan; these are the premises it declares
closed, re-checked rather than inherited. There is no stochastic component: the name is set
client-side, whatever Telegram answers.

### P1 — Telethon puts the object it sent on the error
- **First dependent step:** 1. **Waste if false:** steps 1–4 — the key would never appear.
- **Test scheduled at:** never in the suite. Step 3's hook supplies the attach step.
- **Cheapest earlier test:** run the real `MTProtoSender._handle_rpc_result` offline (minutes).
  **Run here — holds.**
- **Coverage:** step 3's tests are **non-covering** for this premise: they set
  `error.request = request` themselves. Only the probe above covers it. → Risk 2.

### P2 — The worker's client wraps every request
- **First dependent step:** 1 (the reason for unwrapping). **Waste if false:** none — unwrapping
  a bare request is a no-op.
- **Test scheduled at:** step 3. Its assertion that the sent request is an
  `InvokeWithoutUpdatesRequest` observes Telethon's real `_call` on the real strict client.
- **Cheapest earlier test:** done in planning and re-run here: every send wrapped.
- **Coverage:** covering.

### P3 — `owned_health._request_key` names and unwraps correctly, field-free
- **First dependent step:** 1. **Waste if false:** steps 1–3.
- **Test scheduled at:** step 2.
- **Cheapest earlier test:** done: bare, wrapped, nested, top-level, `None`, a non-request object,
  a cycle, nine deep (`None`) and eight deep all behave.
- **Coverage:** covering. It is the real helper.

### P4 — The bound admits every real name and refuses unsafe shapes
- **First dependent step:** 1. **Waste if false:** a silent omission, or a too-loose key.
- **Test scheduled at:** step 2.
- **Cheapest earlier test:** done: 816 of 816 Telethon names pass (longest 52 characters). A
  129-character class name and an uppercase namespace are refused.
- **But:** a non-Telethon request class in a single-segment module (`__main__.Custom`) passes. →
  Risk 1.

### P5 — "One vocabulary" with the worker's health frames
- **First dependent step:** none; this is a claim in desc.md's value section.
- **Test scheduled at:** step 3, for reads.
- **Cheapest earlier test:** done for `read_batch` and `lookup_group`. `check_group_access` and
  `join_group` run through the same `TgData._account_health_operation` (`tgdata.py:275-344`),
  hence the same owned monitor.
- **Coverage:** covering for reads; lookup was probed here.

### P6 — Importing `owned_health` from `worker_protocol` is safe
- **First dependent step:** 1. **Waste if false:** an import error at worker start.
- **Test scheduled at:** every suite, implicitly.
- **Cheapest earlier test:** done.
- **Coverage:** covering.

No premise has an affordable earlier test scheduled after its first dependent step: P1, the only
one the suite never tests, was run here before step 1.

## Restart Check

desc.md cites an observed failure as its reason for existing.

### Row 1 — a repeating flood wait cannot be attributed to a request
- **Established mechanism:** `describe_error`'s RPC-error branch builds no request key
  (`worker_protocol.py:264-276`), shown by reading.
- **Design element that addresses it:** step 1; shown through the real worker by step 3 for both
  candidate requests (history fetch and media download).

### Row 2 — no health frame for a flood wait on a download
- **Established mechanism:**
  - `telethon/client/downloads.py:89` calls `_call` directly, skipping the client's `__call__`;
  - `_AnswerEvidence.__call__` (`connection_engine.py:122-130`) is where
    `owned_health.note_rpc_error` runs;
  - shown by reading and by a probe (0 health frames for a download wait, 1 for a history wait).
- **Design element that addresses it:** deliberately none in health — desc.md puts the health
  gap out of scope. The plan addresses the attribution need this failure caused, through the one
  record that sees every failed request.

The cell is empty by declared scope, not by oversight, and the plan targets the layer the
consumer reads (the result record). So this is not WRONG LAYER. The health gap is still real: file
it as its own issue after the merge (triage.md's frontier records it).

## Inherited Lessons

desc.md carries no lessons or prior conclusions. Not applicable.

---

## Risk 1 — a planned "omitted" case cannot pass as written

**Risk**

The plan includes a check that, when the failing request is something other than one of
Telegram's own request types, the new field is left out. To build that case, it defines a small
stand-in request type inside the test file and expects the field to be absent. But the test files
are run as programs, and a type defined in a running program is named after the program's
generic entry point, giving a short, well-formed name. The rule that decides which names are
allowed accepts that name. So the field appears and the check fails. The plan's own process says
that a step which cannot be done as written stops the implementation. So either the work stops,
or someone "fixes" it by bending the allowed-names rule to fit a test. That would change a
decided design to satisfy a case that was built wrong.

`plan.md` step 2, `test_rpc_error_names_its_request`, plans an omission case using "a
`TLRequest` subclass defined in the test module, whose name (`tgdata.smoke_tests…`) fails
`_REQUEST`". The suites run as `python -m tgdata.smoke_tests.test_37_worker`, so such a class's
`__module__` is `'__main__'`. `owned_health._request_key` returns the full module path for
non-Telethon modules (`owned_health.py:41-48`), here `'__main__.Custom'`. That matches
`_REQUEST = (?:[a-z_][a-z_0-9]{0,63}\.)?[A-Za-z_][A-Za-z_0-9]{0,127}\Z`. Probe:
`module: __main__ | key: __main__.Custom | passes bound: True`. The planned assertion
(no `request` key) fails.

The design itself is acceptable. The bound is a shape rule, and a class name is code-defined
text, never request content. No tgdata module defines a `TLRequest` subclass (grep), so in
production only Telethon names occur. Only the test case is wrong.

**Severity** — Medium (a step that is wrong as written halts implementation, or invites a design
change to the bound)

**Category** — Test design

**Impact** — Implementation stops at step 2, or the bound is loosened or tightened ad hoc to make
the test pass.

**NoobEng** — `__module__` is `'__main__'` for anything defined in a script run directly or with
`-m`. Any test whose expectation depends on a class's module path must set `__module__`
explicitly rather than rely on where the class was written.

**Affected areas** — `tgdata/smoke_tests/test_37_worker.py` (planned step 2 cases); the
`_REQUEST` bound in `tgdata/worker_protocol.py`.

#### Mitigation — Quick
Drop the test-module subclass case.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —


#### Mitigation — Robust
Replace it with over-bound names that do not depend on how the suite is launched, built with
`type()` and an explicit `__module__`. Both are omitted:
- a 129-character class name under `'telethon.tl.functions.upload'`;
- a class under an uppercase module (`'Vendor'`).

Add one positive case that pins down the contract: a request class in a single-segment module
(`__module__ = 'custom'`) is named `custom.X`, because the bound checks shape, not origin.
**Why this is robust:** each case's outcome is fixed by values the test sets itself, so it
passes for the right reason under `python -m`, under a direct run, or under any future runner.
The contract (shape-bounded, code-defined names) is stated by a test instead of being implied.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* There is no class to close. No tgdata module defines a `TLRequest` subclass, so in
production only Telethon's names reach the key, and there is no second instance to generalise
over (gate 1). This closes the instance in one test file, changing no code and no design, so it
has the best reach for its extent.
*For future:* —

#### Mitigation — Long-term
Restrict names to Telethon's own request namespaces: an allowlist derived from
`telethon.tl.functions` (the top-level module and its sub-modules), applied in the bound or in
`_request_key`. Then no non-Telegram name can ever appear, whatever object reaches the error.
**Why this is long term effective:** the key could only ever carry names Telegram's API defines,
which closes the "unexpected object on the error" class at its source.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* Revisit only if tgdata starts defining its own request classes, or a consumer needs
a guarantee that every name is a Telegram API name. It would change `_request_key`, and with it
the worker's health-event names, so it needs its own issue.

---

## Risk 2 — no test observes Telethon attaching the request

**Risk**

The new field depends on one fact about the Telegram library tgdata uses: when Telegram answers
a request with an error, the library attaches the exact request it sent to the error it raises.
The planned end-to-end tests do not observe this. Because the library's network layer is
replaced by a test stand-in, they attach the request to the error themselves, and then check
that the field is filled. The fact is true today: it was checked once, here, against the
library's real code. But nothing in the test suite would notice if a future library version
stopped attaching it, or attached something else. A planned library upgrade could then silently
empty the field for every consumer while every test still passes.

`plan.md` step 3 installs a sender hook that sets `error.request = request` before delegating to
the fixture `Wire.send`. That supplies `MTProtoSender._handle_rpc_result`'s
`rpc_message_to_error(rpc_result.error, state.request)` (`telethon/network/mtprotosender.py:653`)
rather than observing it. The fixture replaces `client._sender` entirely
(`test_37_worker.py:139`), so the real handler never runs in any worker test. The same premise
underlies the worker's existing health naming (`owned_health.py:105`,
`_request_key(getattr(error, 'request', None))`), and no test covers it there either. Telethon is
pinned at exactly 1.45.0 today. A move to 1.46.0 is pending, though its network code is
byte-identical.

**Severity** — Medium (a silent, delayed failure on upgrade; observability is the §4.4 axis that
fails)

**Category** — Test design / Compatibility

**Impact** — After a Telethon change, `request` disappears from every worker error record (and
`request` from the owned health events) with no failing test.

**NoobEng** — The test double replaces the component whose behaviour the feature relies on.
Faking it is fine for the worker plumbing, but the one library behaviour the feature stands on
needs a direct check against the real class.

**Affected areas** — `tgdata/smoke_tests/test_37_worker.py`; the future Telethon upgrade; owned
health event naming.

#### Mitigation — Quick
Record the probe result in `verify.md` and rely on the exact Telethon pin.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —


#### Mitigation — Robust
Add one test group to `test_37_worker.py`, `test_real_sender_attaches_the_sent_request`, that
drives Telethon's real `MTProtoSender._handle_rpc_result` offline:
1. Build a pending `RequestState` for `InvokeWithoutUpdatesRequest(upload.GetFileRequest(...))`
   (`msg_id` set, registered in `_pending_state`).
2. Feed it `RpcResult(msg_id, None, RpcError(420, 'FLOOD_WAIT_7'))`.
3. Assert that `state.future.exception()` is a `FloodWaitError`, its `.request` is the sent
   object, and `describe_error()` of it names `upload.GetFileRequest`.

This is the falsifier probe above, kept in the suite: about 15 lines, no network.
**Why this is robust:** the one library behaviour the feature stands on is observed in the real
class on every suite run. An upgrade that changes it fails a named test instead of silently
emptying the key. It also covers the owned health monitor's existing use of the same premise.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* A class does exist: the transport canary in test_50, the flood-sleep log text and
this `state.request` reliance are all Telethon internals tgdata leans on. But one mechanism would
not serve them without per-case logic; each is a different assertion, so a shared canary only
co-locates them (gate 2). This test closes the instance in the real class, in a file step 3
already touches, for about 15 lines. It also covers owned health's naming.
*For future:* —

#### Mitigation — Long-term
A single Telethon-internals canary suite, run after any Telethon upgrade, collecting every
internal behaviour tgdata relies on:
- `_call`'s wrapping;
- `state.request` on errors;
- the flood-sleep log text (`health._SLEEP_MSG`);
- the transport canary now inside test_50 (item 11).

**Why this is long term effective:** one place to run and read when Telethon moves, so no
reliance on internals is left uncovered or scattered.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* A future improvement, not a prerequisite: the robust test survives it, moving into
the canary unchanged. The natural home is the move to Telethon 1.46.0, whose issue would collect
these checks into one suite. It touches files this plan does not (test_50 and test_14), so it
fails the size gate here.

---

## Risk 3 — the docs do not tell consumers to ignore unknown error keys (Low)

**Risk**

The worker's documentation describes the failure record as a category and a type "plus selected
fixed metadata such as…", which implies the set of fields can grow. But it never says outright
that a consumer should ignore fields it does not recognise. Adding a field is safe only for
consumers that do. A consumer that validated the exact set of fields would start rejecting
records after this change.

`docs/worker.md:233-238` says "Treat unknown categories/types as errors" and is silent on
unknown keys inside `error`. `docs/worker.md:83`'s "unknown fields … are refused" is about
requests sent *to* the worker. `VERSION` stays 1. The one consumer known to mirror this key keeps
a fixed list of fields and drops the rest, so nothing breaks today.

**Severity** — Low

**Category** — Protocol contract / Documentation

**Impact** — A hypothetical strict consumer rejects records carrying `request`.

**NoobEng** — Additive protocol changes are compatible only under an explicit "ignore what you do
not know" rule. Stating it once in the docs makes every later additive field safe.

**Affected areas** — `docs/worker.md`.

(Low: no mitigation tiers. If step 4 is touched anyway, one sentence would close it: "Error
records may gain metadata keys within protocol version 1; ignore keys you do not recognise.")
