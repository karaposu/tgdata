---
model: claude-opus-5-5[1m]
effort: unknown
---

# Critic — plan.md for issue #82 (worker diagnostics)

## Verdict: IMPLEMENT AFTER FOLDING THESE IN

Falsifier: in the worker's real composition, a file chunk that does not pass the outermost `_call` hook, or a drop's exception object that does not reach `describe_error` carrying the hook's tag.
Affordable now: yes — and already run (`plan_probe.py` P1 and P2). Both held.

## High-level summary

The plan's shape is right. Every request Telethon sends passes `_call` with its raw sender. File chunks are the requests that never pass `__call__`, the only place owned evidence exists today. A single outermost seam is therefore the smallest place that serves item 1 (owned evidence for those requests), item 3 (tag a failure where it happened) and item 2 (one line per request). The probe showed the seam sees what it needs, and that a tag set there survives to the worker's error record.

**Two Medium findings, both in item 3.** No High.
1. **The tag misses Telethon's own transport failures.** The tag rule (`OSError` / `EOFError`) does not cover the errors Telethon itself hands to an in-flight request when the connection ends: `InvalidBufferError`, including the transport-level 429 flood, and `AuthKeyNotFound`. Those failures would still be reported as a bare type.
2. **Reusing `request` breaks a documented contract.** Putting a top-level `request` on `operation_error` contradicts the worker protocol's documented rule, which consumers were already told to key on: `request` appears only on `telegram_error`.

Six Lows are recorded and consciously left. Two are one-line documentation fixes the plan's own steps absorb.

## Premise Inventory

Ranked by waste-if-false.

### 1. An outermost `_call` mixin sees every request with its raw sender, and request identity tells a `__call__` request from one that bypassed it
- **First dependent step:** step 1.
- **Waste if false:** steps 1–3 and 5.
- **Test scheduled at:** before step 1 (P1).
- **Coverage:** covering. Telethon's real `_call` and download iterator ran inside the real worker stack. Only the sender was synthetic, which is the established harness.

### 2. A connection failure reaches the worker as the object that passed the seam
- **First dependent step:** step 3.
- **Waste if false:** step 3.
- **Test scheduled at:** before step 1 (P2).
- **Coverage:**
  - The seam-to-worker half is covering.
  - The SDK half, Telethon's `MTProtoSender._disconnect(error)` setting that object on the in-flight future, is **non-covering in the probe**: the synthetic sender sets the exception itself. It is documentary, though: `mtprotosender.py:343-345` sets the same object on each pending future. That is deterministic code, so reading it is adequate.

### 3. Owned evidence noted at `_call` gives the same events and recovery as at `__call__`
- **First dependent step:** step 2.
- **Waste if false:** step 2.
- **Test scheduled at:** step 9, items 1–5.
- **Cheapest earlier test:** none needed. The plan reuses the same three functions (`capture_request_evidence`, `note_answer`, `note_rpc_error`) with the same client object, and `_OwnedCall` validates the client and task itself.
- **Coverage:** step 9 runs the real owned monitor.

### 4. Telethon's background reconnect tasks inherit the job's diagnostics context
- **First dependent step:** step 5 (handshake lines for reconnects of download connections).
- **Waste if false:** those lines only.
- **Test scheduled at:** never. This is standard-library behaviour: `asyncio` copies the creating task's context into each new task.
- **Coverage:** none, and none is needed beyond a doc statement.

No premise has an affordable earlier test left unrun.

## Restart Check

| Observed failure (`desc.md`) | Established mechanism | Design element |
|---|---|---|
| A flood wait on a file produces no health frame | File chunks call `_call` directly and never pass `__call__`, where owned evidence lives (P1, P3) | Steps 1–2 |
| A 14-minute hang left no trace | `worker.serve` calls `logging.disable(CRITICAL)` | Steps 4–6 |
| A dropped connection is reported as a type name only | `describe_error` keeps `category` and `type` for non-RPC errors (P2) | Step 3 (and Risks 1–2) |
| Download connections retry silently | `_create_exported_sender` uses Telethon's defaults (`retries=5`, `auto_reconnect=True`) | Step 5: handshake lines for proxied accounts, plus item 3's `connection`. Direct accounts are a named boundary |

Every row is addressed, so this is not the wrong layer.

## Inherited Lessons

`desc.md` carries none.

---

## Risk 1 — the failure tag misses the errors Telethon itself delivers when a connection ends

**Risk**

Item 3 adds "where it failed" to a worker error when the read failed because its connection to Telegram broke. To spot those failures, the plan looks for the operating system's network error types. But when Telegram's servers end a connection at the protocol level, the Telegram library underneath tgdata (Telethon) fails the waiting request with error types of its own, which are not network errors in Python's sense. One of them is how Telegram says "you are sending too fast" at the transport level, before any normal reply; another is "the server does not know this login key". A read that fails that way would still report only an error name, with no request, server or connection. Those are among the failures the feature exists to explain.

The plan's step 3 tags `exc` only when `isinstance(exc, (OSError, EOFError))`. When a connection ends, Telethon's `MTProtoSender` hands the in-flight request whatever error ended it, through `_disconnect(error=...)`, which sets that object on every pending future (`network/mtprotosender.py:343-345`). The classes it passes include:
- `InvalidBufferError`, a `BufferError`. Its code-429 case is "Server indicated flood error at transport level", from `_recv_loop` → `await self._disconnect(error=e)` (`:535-538`).
- `AuthKeyNotFound`, a plain `Exception`, passed at `:409` / `:436`, `:566` and `:942`.
- `SecurityError` and `InvalidChecksumError` (both `Exception`) can end the receive loop too.

Checked against `telethon/errors/common.py`: none of these is an `OSError` or an `EOFError`, so the plan's rule tags none of them. Under the owned client (`auto_reconnect=False`) they reach the read's `_call` directly. On a download connection they arrive after Telethon's five silent reconnects.

**Severity:** Medium
**Category:** Coverage gap
**Impact:** a transport-level flood, often the very "push-back" an operator is trying to see, and a lost authorization key reach the relay as `{"category": "operation_error", "type": "InvalidBufferError"}`, with no request, data centre or connection. `desc.md` criterion 11 ("a non-RPC, non-local error raised through the `_call` seam") is not met for them.

**NoobEng:** Python's `OSError` family covers sockets and EOFs. Telethon raises its own exception classes for protocol-level outcomes (bad buffers, unknown auth keys, security checks) and delivers them to pending requests exactly like a socket error. If you filter by `OSError`, you see the "cable pulled" cases and miss the "server hung up on us on purpose" cases.

**Affected areas:** `_RequestSeam`'s tag rule (step 3), its tests (step 9 items 6–8), `docs/worker.md`'s error paragraph (step 7).

**Mitigation**

#### Mitigation — Quick
Add `BufferError` to the tuple, so the transport flood is tagged.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —. Rejected on the merits: it covers the transport flood but leaves `AuthKeyNotFound` and `SecurityError` untagged.

#### Mitigation — Robust
Tag a fixed set of connection-ending families:
- `OSError`, `EOFError` and `BufferError`;
- Telethon's protocol-level classes from `telethon.errors.common`: `AuthKeyNotFound`, `SecurityError`, `InvalidChecksumError`, `TypeNotFoundError`.

Exclude, as now:
- `RPCError` / `MultiError`;
- anything that is not an `Exception`.

tgdata's local errors remain excluded by construction: they are `RuntimeError` / `ValueError`, verified. Step 9 adds one tagged case per family: an `InvalidBufferError(429)` and an `AuthKeyNotFound` set on the chunk's future. Step 7's doc lists the families.

**Why this is robust:** it names exactly what Telethon delivers when a connection ends, from its own source, with a test per family. A Telethon upgrade that adds a class fails the canary-style test instead of silently going untagged.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* It covers every class Telethon's sender delivers when a connection ends, read from its own source, with a test per family, in the one rule step 3 already writes. No class exists for a wider mechanism: no other tgdata site tags failures by family (gate 1).
*For future:* —

#### Mitigation — Long-term
Tag every non-RPC `Exception` raised through the seam that does not come from a tgdata module.

**Why this is long term effective:** it covers any future Telethon transport class with no list to maintain.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* It would also tag Telethon's argument errors (`TypeError` for a non-request, `ValueError('Request was unsuccessful…')`), which are not connection failures. That is more reach than the meaning allows. Revisit only if Telethon's transport classes start changing often.

---

## Risk 2 — a top-level `request` on `operation_error` breaks a documented contract callers act on

**Risk**

Worker error records already have a field naming "the Telegram request that failed". The documentation promises it appears only when Telegram itself answered with an error. Callers have been told to act on it: the advice given for refused files (#81) was to enable that feature only for positions that "failed repeatedly naming the file-download request". The plan reuses the same field name for connection failures. A connection that drops while a file is downloading would then name the file-download request too. A caller following the earlier advice could treat a flaky connection as a file Telegram refuses, and start skipping files that are fine.

`docs/worker.md:317-318` says: "The key is absent when the error carries no nameable request, and it appears only on `telegram_error`, not on errors that tgdata wraps." #81's live-check brief (on the #81 branch, `live_check_brief.md:96`) tells the relay: "**Where to enable it:** only for positions that have failed repeatedly naming `upload.GetFileRequest`". The plan's step 3 adds `result['request'] = request` to `operation_error`. A drop under a chunk then produces `{"category": "operation_error", "type": "IncompleteReadError", "request": "upload.GetFileRequest", ...}`. A consumer keyed on the `request` value alone, not on `category`, now misreads a connection failure as Telegram refusing that file.

**Severity:** Medium
**Category:** Protocol contract
**Impact:**
- the documented invariant becomes false;
- a relay that followed the #81 guidance literally may enable `max_refused_files` or move positions because of connection drops;
- the existing sentence must be rewritten, and any consumer that relied on it must change.

**NoobEng:** Adding fields is backward-compatible only when they don't change the meaning of a field consumers already read. Here the *same key* would carry a second meaning under a different category. That is a semantic break, even though the JSON stays valid.

**Affected areas:** `worker_protocol.describe_error` (step 3), `docs/worker.md` (step 7), test_53 items 6–8 (step 9), `desc.md` criterion 11's field names.

**Mitigation**

#### Mitigation — Quick
Keep `request` and amend the doc sentence to say that `category` tells who failed.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —. Rejected on the merits: the ambiguity stays for any consumer already keyed on the value.

#### Mitigation — Robust
Report the location as one nested object, `failed_at`, on `operation_error`:

```json
{"category":"operation_error","type":"IncompleteReadError","failed_at":{"request":"upload.GetFileRequest","dc_id":4,"connection":"download"}}
```

- The top-level `request` stays exclusive to `telegram_error`, as documented.
- The nested shape follows the existing nested `status` on `allowance_error`.
- The internal tag is already named `_tgdata_failed_at`.
- Step 7 states both, and `desc.md` criterion 11's wording follows it.

**Why this is robust:** it closes the ambiguity where it would arise: one new key, whose meaning cannot be confused with #73's, and no change to any existing field.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* One new key on one category. #73's invariant and every existing field are untouched, and it follows an existing precedent (nested `status`). The other error-record extensions don't need the same mechanism, so long-term fails gate 2, and its extent fails the size gate.
*For future:* —

#### Mitigation — Long-term
Version the worker's error-record fields per category, a documented schema per category, so additions can never reuse a key across categories.

**Why this is long term effective:** every future error field would be checked against the schema, not only this one.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* Worth it when the worker protocol gets its next version: one documented field schema per category, checked by a test, would stop any future key reuse. It touches the whole protocol document and every category, so it is beyond this plan. It is a future improvement: robust's `failed_at` would survive it unchanged.

---

## Low findings — recorded and consciously left

### Low 1 — an authorization error on a download connection becomes an account verdict
**Risk.** With step 2, an account-scope verdict raised on a download connection to another data centre, such as `AUTH_KEY_UNREGISTERED` on the temporary imported authorization, is recorded by the owned monitor as the account being logged out. The same error already reaches the relay as a `telegram_error` record, and the pool's monitor classifies the same escaping error identically today, so the event adds no new misreading.

**Severity:** Low. **Action:** a sentence in step 7's health paragraph.

### Low 2 — a relay counting `waiting` frames will now count per-file floods
**Risk.** A consumer that counts every `waiting` frame as the account being pushed back will now count each refused file.

**Severity:** Low. **Action:** this is the description's decision ("same verdicts"). Step 7 documents it, and the release notes must flag it.

### Low 3 — a stalled disk can stall the worker
**Risk.** Log writes are synchronous and line-buffered on the event loop, so a stalled disk stalls the worker for that write.

**Severity:** Low. **Action:** acceptable at about one line per request. Step 7 says the log should be on local disk.

### Low 4 — "each connect attempt" is per connect call for accounts without a proxy
**Risk.** For accounts without a proxy, a `connect` line is one per client `connect()` call; Telethon's internal attempts are not visible. With a proxy, every attempt has a `proxy_handshake` line.

**Severity:** Low. **Action:** step 7's boundary sentence, and `desc.md` criterion 8's wording.

### Low 5 — one error object can be shared by several in-flight requests
**Risk.** `_disconnect(error)` sets one object on every in-flight future. With two requests in flight, the first `_call` to see it tags it. The worker reads serially, so one request is in flight at a time.

**Severity:** Low. **Action:** none.

### Low 6 — a docstring step 2 makes false
**Risk.** `_AnswerEvidence`'s docstring says requests "Telethon sends past `__call__` … count as no evidence". After step 2 that is false for owned clients.

**Severity:** Low. **Action:** a one-line docstring update inside step 2.
