---
model: claude-opus-5-5[1m]
effort: unknown
---

# Critic — plan.md for issue #87 (report a proxy's refusal)

## Verdict: IMPLEMENT AFTER FOLDING THESE IN

Falsifier: a refusal through tgdata's real client factory whose connection, the one that ran the proxy handshake, is not `client._sender._connection` when `connect()` raises, so no record can be read at the convert point.
Affordable now: yes — and already run. `plan_probe.py` P2 (TCP) and `critic_probe.py` C1 (WebSocket) both ran it, and the premise held in both. Nothing affordable and un-run remains.

## High-level summary

**The plan's shape is right.** The proxy's answer exists only inside Telethon's `Connection._proxy_connect`, and Telethon's connect loop discards it one frame later. Recording it on the connection object and converting it at the client's `connect()` is the smallest place where tgdata can see it. Everything above that point (the worker, the pool and the persistent-client wrappers) only reports what was captured. This is verified in the real composition:
- the record is visible after a failed connect over TCP (P2) and over the WebSocket transport (C1);
- the retry count is unchanged (P3);
- a refusal followed by a successful handshake leaves no stale record (P4).

**Two Medium findings need folding in. No High.**
1. **The classifier's rules name the wrong cause in two real cases.** A reachable proxy that resets the connection mid-handshake would be reported as `unreachable`. PySocks errors would be labelled, although `desc.md` says a PySocks refusal stays a plain `ConnectionError`. Also, on python-socks 2.0–2.3 (allowed by `setup.py`'s `>=2.0`), the HTTP reason would keep a `Proxy error: <status>` prefix.
2. **The new exception cannot be copied or pickled,** because its `__init__` requires two positional fields that Python's exception reconstruction does not pass. Every other tgdata exception round-trips.

Five Low findings are recorded and consciously left (two are one-line documentation points).

## Premise Inventory

Ranked by waste-if-false.

### 1. The handshake's answer is visible at the client's `connect()`, through `client._sender._connection`, for every connect tgdata makes
- **First dependent step:** step 2, the connection mixin, and then everything after it.
- **Waste if false:** steps 2–10, the whole capture design.
- **Test scheduled at:** before step 1. It was closed by `plan_probe.py` P2 (TCP, tgdata's real factory, Telethon 1.45.0's real sender, python-socks against a local proxy) and by `critic_probe.py` C1 (the WebSocket transport through the same factory).
- **Cheapest earlier test:** already run.
- **Coverage:** covering. Real components in the real composition, with only the proxy local.

### 2. The classifier's rules map python-socks' outcomes to the right facts in both class families
- **First dependent step:** step 1.
- **Waste if false:** a localised rewrite of the classifier, not of the design.
- **Test scheduled at:** before step 1 for the installed python-socks 3.1.1, in both import orders (P1).
- **What the critic found:**
  - two outcomes the plan's rules mislabel: a reachable proxy that resets mid-handshake (C2), and PySocks;
  - python-socks 2.0's different HTTP message format, read from the 2.0.0 and 2.4.4 sources.
- **Cheapest earlier test:** done by the critic. Its findings become Risk 1.
- **Coverage:** covering for 3.1.1. For 2.x it rests on source reading only, which is non-covering for behaviour. The plan's tests run only the installed version.

### 3. Recording and re-raising the same object leaves Telethon's retries unchanged
- **First dependent step:** step 2.
- **Waste if false:** step 2's shape.
- **Test scheduled at:** before step 1 (P3). With `connection_retries=2`, there were 3 tunnels, with or without the wrapper.
- **Coverage:** covering.

### 4. A record never outlives its connect
- **First dependent step:** step 3.
- **Waste if false:** step 3's guard.
- **Test scheduled at:**
  - within one connect, P4 showed a later successful handshake clears it;
  - across connects, Telethon builds a new connection object on every `connect()` (`telegrambaseclient.py:560`), and the plan's identity guard relies on that;
  - step 8 tests both.
- **Coverage:** within a connect, covering (P4). Across connects it is documentary, with the step-8 test covering it.

### 5. Real proxies answer a refusal in a form python-socks can parse (a status line or a SOCKS reply), rather than resetting or closing
- This is a vendor-behaviour premise, but the mechanism does not depend on it. It decides only which facts appear.
- **First dependent step:** none. With Risk 1 folded in, a reset is still reported, as `refused` without a status.
- **Waste if false:** none.
- **Test scheduled at:** never inside tgdata. The optional live confirmation after the release is the consuming repository's.
- **Coverage:** not covered, and it does not need to be for correctness.

No premise has an affordable earlier test scheduled after its first dependent step.

## Restart Check

**Observed failure:** a refusing proxy (HTTP 407 or 502, a SOCKS reply, or an unreachable proxy) reaches the worker's caller as `operation_error` / `ConnectionError`, with the proxy's answer lost.

**Established mechanism:**
- Telethon replaces python-socks' errors with `ConnectionError` subclasses.
- `MTProtoSender._try_connect` catches them as `IOError`, logs them, and returns False.
- `_connect` raises a new bare `ConnectionError` with no cause.

This session's probe showed it in the real worker process (`desc.md`, "Where the answer is lost").

**Design element that addresses it:**
- step 2 records the answer on the connection, the only place it still exists;
- step 3 converts at `connect()`;
- step 6 reports `proxy_error` with the facts.

The one cell is filled, so this is not the wrong layer.

## Inherited Lessons

`desc.md` carries no lessons or "assumptions not inherited" section. No rows.

---

## Risk 1 — the classifier names the wrong cause for a proxy that hangs up, and would label errors from the other proxy library

**Risk**

The new feature tells a caller *why* the proxy did not open the tunnel: it refused, it could not be reached, or it timed out. The rules that decide which of the three applies are too broad in two places.
- **A hang-up mid-handshake.** A proxy that accepts the network connection and then hangs up abruptly in the middle of the handshake would be reported as "could not be reached", sending the operator to check whether the proxy is down when it is up and rejecting them. Abrupt hang-ups are a common way for proxies to reject a login or a destination.
- **The other proxy library.** Telethon, the Telegram library underneath tgdata, can also use a second proxy library, PySocks. The same rules would label PySocks' errors too, although the description promises those stay unlabelled. A PySocks proxy answering "authentication required" would be reported as unreachable.
- **Older python-socks.** With an older but still allowed version of the main proxy library, python-socks 2.0 to 2.3, the proxy's reason would also carry an extra "Proxy error: 502" in front.

A wrong cause is worse than no cause, because it points at the wrong fix.

The plan's step 1 orders the rules as: `hasattr(error, 'error_code')` → `refused`; `TimeoutError` (the error or its `__cause__`) → `timed_out`; any other `OSError` → `unreachable`.
- **`critic_probe.py` C2.** A reachable proxy that sends a TCP reset during the HTTP CONNECT or the SOCKS5 greeting makes `Connection._proxy_connect` raise a raw `builtins.ConnectionResetError` (errno 54, no `__cause__`, no `error_code`), which the plan classifies as `unreachable`. A genuinely unreachable proxy raises python-socks' `ProxyConnectionError`. Telethon's patch turns that into a plain `builtins.ConnectionError(errno, "Could not connect to proxy …")`, always with an `OSError` `__cause__`; the original class carries the same cause. So "unreachable" is identifiable as the wrapper with an `OSError` cause, and every other `OSError` raised inside the handshake means the proxy broke it off.
- **PySocks.** When python-socks is not importable, Telethon's `_proxy_connect` uses PySocks (`telethon/network/connection/connection.py`, the `python_socks = None` branch). PySocks' `socks.ProxyError` family is `IOError`, so the plan's last rule labels every PySocks failure `unreachable`. `desc.md` (Scope Boundaries) requires that path to stay a plain `ConnectionError`.
- **python-socks 2.0.0.** `_proto/http.py:61` builds `'Proxy error: {} {}'.format(status_code, reason)`, so stripping `"<status> "` leaves `Proxy error: 502 upstream-407`. From 2.4.4 the format is `"<status> <reason>"`, as in 3.1.1. No version puts the proxy's address in a refused message. The address appears only in `ProxyConnectionError`'s text, which the plan already never uses.

**Severity:** Medium
**Category:** Misclassification
**Impact:**
- `proxy_failure: unreachable` is shown for a reachable, rejecting proxy, so the consuming relay's operator debugs connectivity instead of credentials or ACLs.
- PySocks users get facts the description says they will not get, and wrong ones.
- On python-socks 2.0–2.3, `proxy_reason` carries a redundant prefix, which callers matching the reason would miss.

**NoobEng:** The classifier sees whatever the proxy library raised during the handshake. python-socks wraps only the *initial* TCP connect to the proxy, as "could not connect to proxy", with the OS error as its cause. Anything that goes wrong after the proxy has accepted, such as a reset or an EOF while reading its answer, surfaces raw or as a `ProxyError`. Telethon then swaps the classes, so you cannot rely on class identity alone. The shape of the cause chain is what separates "never reached it" from "it hung up on us". The PySocks problem is simply that the rules never check which library raised.

**Affected areas:** `connection_engine._proxy_failure` (step 1), its tests (step 8), the `docs/worker.md` field description (step 9).

**Mitigation**

#### Mitigation — Quick
Classify only errors carrying `error_code` (`refused`); return `None` for everything else, so the error stays as it is.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —. Rejected on the merits: it drops `unreachable` and `timed_out`, which `desc.md` criteria 10–11 require.

#### Mitigation — Robust
Make the rules exact, and gate them on the library.
- **The library gate.** Return `None` unless Telethon is using python-socks (`telethon.network.connection.connection.python_socks is not None`).
- **The order:**
  1. `error_code` present → `refused`, with the status and reason.
  2. A `TimeoutError`, as the error or its `__cause__` → `timed_out`.
  3. An `OSError` whose `__cause__` is an `OSError` → `unreachable`. This is python-socks' "could not connect to proxy" wrapper, in either class family.
  4. Any other `OSError` raised inside the handshake → `refused`, with no status and no reason, because the proxy broke off the handshake.
  5. Anything else → `None`.
- **The reason.** Strip a leading `(?:Proxy error: )?<status>` followed by a space or the end, so every allowed python-socks version yields the bare phrase.
- **Tests (step 8):**
  - the reset case, for HTTP and SOCKS5;
  - a classifier table over constructed errors of both families and of PySocks' shape;
  - one subprocess run of an owned operation with python-socks' asyncio module imported *before* Telethon, so the original classes go through the real composition. That covers P1's second order end to end.

**Why this is robust:** it closes both mislabellings at the one function where facts are decided, with four rules that follow python-socks' own wrapping boundary rather than broad exception kinds. The library gate makes the PySocks boundary in `desc.md` true by construction.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* Closes both mislabellings, the version difference and the PySocks boundary inside the one function that decides the facts (step 1), plus tests (step 8). No class exists to justify more: nothing else in tgdata depends on Telethon's patch of python-socks' errors, so long-term collapses into robust (gate 1).
*For future:* —

#### Mitigation — Long-term
tgdata opens the tunnel itself:
- it calls python-socks directly, with the version pinned;
- it hands Telethon an already-connected socket through its own connection class;
- it raises `ProxyRefusedError` directly, before Telethon's retry loop.

**Why this is long term effective:** no dependence on Telethon's monkey-patch of python-socks' classes, on its swallowing loop, or on `_sender._connection`. The facts come straight from the library call tgdata owns.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* Revisit if Telethon changes or drops its patch of python-socks' errors, or if connections opened during a read must report `proxy_error` too. Owning the handshake would cover exported senders as well. Today its extent (new handshake code under both transports, and a pinned python-socks) is far larger than its reach, which is one function.

---

## Risk 2 — the new exception cannot be copied or pickled

**Risk**

Programs commonly copy exceptions, or pass them between processes. Process pools, task queues and some retry libraries do this by serialising ("pickling") them. Python rebuilds an exception by calling its class with the exception's message as the only argument. The new error type requires two arguments, the proxy's kind and what happened, so rebuilding it fails with a confusing "missing argument" error instead of the real one. Every program that pickled the plain connection error tgdata raised before this change would now break at exactly the moment a proxy refuses.

The plan's step 1 defines `ProxyRefusedError.__init__(self, proxy_type, proxy_failure, proxy_status=None, proxy_reason=None)` and calls `super().__init__(message)`, so `self.args == (message,)`. `copy.copy`, `copy.deepcopy` and `pickle` use `BaseException.__reduce_ex__` → `(cls, self.args, self.__dict__)` → `ProxyRefusedError(message)`, which raises `TypeError: __init__() missing 1 required positional argument: 'proxy_failure'` (probed in this critic pass). tgdata's other attribute-carrying exceptions (`AuthRequiredError`, `AccountIdentityError`, `PoolUnavailable`, `WorkerError`) all accept a single positional argument, and `copy.copy` round-trips each with its fields intact (probed), so this would be the first public tgdata exception that does not.

**Severity:** Medium
**Category:** Breaking change (API contract of a public exception)
**Impact:** any caller that runs tgdata in a process pool, a task queue, or code that copies exceptions gets a `TypeError` while handling a proxy refusal. Before the change, it got a picklable `ConnectionError`. The real cause is masked.

**NoobEng:** Python exceptions rebuild themselves from `self.args`. If your `__init__` takes different parameters than what you pass to `super().__init__`, define `__reduce__` (or keep the signature compatible). `OSError` subclasses are no exception to this; their `__new__` defers to a custom `__init__` here, so construction itself works (probed: keyword and positional calls give the right `str`, `args` and `errno=None`).

**Affected areas:** `connection_engine.ProxyRefusedError` (step 1), its tests (step 8).

**Mitigation**

#### Mitigation — Quick
Give every `__init__` parameter a default, so `cls(message)` does not raise.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —. Rejected on the merits: the rebuild would run `__init__` with the message as `proxy_type`, so the copy's `args` and `str` would be wrong, even though `__dict__` restores the attributes.

#### Mitigation — Robust
Define `__reduce__` returning `(type(self), (self.proxy_type, self.proxy_failure, self.proxy_status, self.proxy_reason))`. Step 8 asserts that `copy.copy`, `copy.deepcopy` and a `pickle` round trip all keep the four facts and the message.

**Why this is robust:** the rebuild uses the facts themselves, so a copy is identical by construction. It is two lines in the class, covered by a test.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* Two lines in the class make a copy identical by construction, and the step-8 test checks copy, deepcopy and pickle. No class exists: every other public tgdata exception was probed and round-trips (gate 1), so long-term collapses into robust.
*For future:* —

#### Mitigation — Long-term
One test that copies and pickles every public tgdata exception class, so no future exception can regress.

**Why this is long term effective:** the property is checked for the whole public surface, not just this class.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* Worth having if the public exception surface grows. It is not one mechanism today: each class needs its own constructor arguments, so the test would special-case per class (gate 2).

---

## Low findings — recorded and consciously left

### Low 1 — "the proxy's reason, in full" is sometimes python-socks' text, and reaches tgdata's own log lines unescaped
**Risk.** The reason a caller sees is not always the proxy's words.
- For SOCKS, it is python-socks' fixed description of the reply code.
- For an empty or unparseable HTTP answer, it is python-socks' own `Invalid proxy response` or `Invalid status line: <line>`.

The text is also untrusted. python-socks collapses whitespace in an HTTP reason (so no CR or LF), but other control characters, such as terminal escape sequences, survive. They reach tgdata's own `logger.error(f"… {e}")` lines in `_authenticate`/`_ensure_connected` and the `health_check` error list. Telethon already logs the same text today (`Attempt 1 at connecting failed: …`), so nothing new is exposed. The worker frame is safe, because JSON escapes the characters.

**Severity:** Low. **Action:**
- `docs/worker.md` (step 9) says "the proxy's answer, as python-socks reports it", and that callers must treat it as untrusted text.
- No escaping. "In full" is the maintainer's decision.

### Low 2 — a held-back account shows `waiting` in pool status
**Risk.** After a `proxy` outcome, `get_pool_status` lists the account's reason as `waiting` (from `not_before`), the same as after a Telegram wait or a transport failure. `error_type` (`ProxyRefusedError`) tells them apart.

**Severity:** Low. **Action:** `docs/account_pool.md` (step 9) says so.

### Low 3 — a consumer-visible change to flag in the release notes
**Risk.** A caller that keys on `type == 'ConnectionError'` or `category == 'operation_error'` for proxy failures will now see `ProxyRefusedError` / `proxy_error`. The contract already says to "treat unknown categories/types as errors", and the type is still a `ConnectionError` for library callers.

**Severity:** Low. **Action:** carry it into the release notes at the release step (not part of this plan).

### Low 4 — connections opened during a read are a real gap for WebSocket accounts
**Risk.** Under the WebSocket transport, every download from another data centre opens a new tunnel through the proxy (an exported sender). A proxy that starts refusing mid-read therefore fails that read as `operation_error` / `ConnectionError`, with a `partial_result`. The next read's connect then reports `proxy_error`.

`desc.md` declares this boundary, and the plan's step 9 documents it. A future option, better only if mid-read refusals turn out to matter:
- a task-local slot that `_ProxyAnswer` also writes;
- a conversion at `_borrow_exported_sender` (one more Telethon internal).

**Severity:** Low (declared). **Action:** none beyond step 9's docs.

### Low 5 — tgdata's `ConnectionTcpFull` shares Telethon's class name
**Risk.** This is deliberate: Telethon's log lines take the class name. But code readers could confuse the two. `isinstance` checks against Telethon's class stay true, since it is a subclass.

**Severity:** Low. **Action:**
- import Telethon's class under an alias (`_TelethonTcpFull`);
- say in the docstring why the name is the same;
- test_50's added check asserts the subclass relation.
