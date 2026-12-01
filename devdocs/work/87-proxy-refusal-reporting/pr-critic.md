---
model: claude-opus-5-5[1m]
effort: unknown
---

# PR critic — PR #88 (issue #87), CONTRIBUTING §7.2

**Gate: PASS** — no High, no Medium. Four Lows, recorded and consciously left (§7.3).

**Subject:** the implemented diff of PR #88 (`origin/dev..feat/87-proxy-refusal-reporting-pr`, three commits: `7120f63` source, `c51da23` tests, `6c1b2ef` docs), together with `plan.md` revision 2. It is judged against tgdata at `5ea1ffe` with the diff applied, on Telethon 1.45.0 and python-socks 3.1.1. The review ran in-session (§7.5), after the merge-check.

## Verdict: IMPLEMENT AS WRITTEN

For a diff, this means: merge as it stands.

Falsifier: a connect path of a tgdata-built client on which a refusing proxy still surfaces as a plain `ConnectionError`, or a non-proxy failure surfaces as `ProxyRefusedError`.
Affordable now: yes — and already run, so it does not make this a REORDER. Every connect path was exercised against local refusing proxies, and none produced either result:
- owned operations and `ephemeral_client` (test_52 groups 5 and 8), over both transports;
- `get_client` (test_52 group 6) and `TgData.get_message_batch`, the README's example (`pr-critic` probe: `ProxyRefusedError`, refused, 407, after Telethon's default retries);
- the pool's source (test_52 group 7);
- the real worker process, for `read_batch` and `lookup_group` (test_52 group 4, and this pass's probe);
- LoginFlow (probe: `transport_error`, as documented);
- a refuse-then-accept connect and a stale record (test_52 group 10).

## High-level summary

The diff does what `plan.md` revision 2 says, with the three deviations the merge-check names. Read fresh, it is sound.
- **The capture point** is the only place the proxy's answer exists.
- **The conversion** is keyed on a record owned by the connection *this* `connect()` built, so it cannot fire on another failure.
- **The classifier** follows python-socks' own wrapping boundary, works in both class families, and is gated to python-socks.
- **Downstream changes are each a few lines:**
  - the two wrappers keep the type;
  - one `describe_error` branch validates every field;
  - one pool branch, plus `proxy` in `_settle`'s deadline outcomes.
- **Nothing persisted changes.** Direct accounts are byte-identical (test_50 item 9).
- **All 38 offline suites pass.**

Beyond test_52, this pass probed three behaviours:
- the worker keeps serving after a refusal (`worker_stopping: false`), and `lookup_group` reports the same category;
- the README's `get_message_batch` example raises the new type;
- LoginFlow maps it to `transport_error`.

Four Lows remain:
- a copy or pickle of the error drops attributes attached after construction;
- the type's name says "refused" also for unreachable and timed-out proxies (a recorded decision);
- Telethon's unused `local_addr` path would mislabel an unreachable proxy;
- two test assertions lean on Telethon 1.45.0's defaults.

## Premise Inventory

Ranked by waste-if-false.

### 1. The handshake's answer is recorded on the connection Telethon keeps in `client._sender._connection`, and Telethon builds a new connection on every `connect()`
- **First dependent code:** `_ProxyAnswerClient.connect`.
- **Waste if false:** the whole capture.
- **Coverage:** covering. Real Telethon 1.45.0 and python-socks against local proxies:
  - test_52 groups 4, 5, 8 and 10 (the guard against a stale record);
  - group 13, the canary (`sender._connection is recorded`).

### 2. The classifier's rules match python-socks' behaviour in both class families
- **First dependent code:** `_proxy_failure`.
- **Waste if false:** wrong or missing facts, localised to one function.
- **Coverage:**
  - covering for 3.1.1: real handshakes over HTTP (407, 502, reset), SOCKS5 (reply 2, authentication failure, reset), a closed port and a silent proxy (group 8), with the originals through a real owned operation in a subprocess (group 12);
  - python-socks 2.x's format is covered only as a constructed error (group 2), which is non-covering for behaviour, but the source was read in the plan critique.

### 3. Recording and re-raising leaves Telethon's retries unchanged
- **Coverage:** covering. Group 9 counts 3 requests at `connection_retries=2` for tgdata and for a bare Telethon client. Group 6 counts 6 at the defaults.

### 4. A refusal says nothing about the Telegram account (no health verdict)
- **Coverage:** covering for the classification: group 11, and group 4 shows no health frame. It is a design decision, recorded in `desc.md`.

No premise has an affordable earlier test left unrun.

## Restart Check

**Observed failure:** a refusing proxy reached the worker's caller as `operation_error` / `ConnectionError`, with the proxy's answer lost.

**Established mechanism:** Telethon's `_try_connect` swallows python-socks' error, and `_connect` raises a new bare `ConnectionError`. This session's probe showed it, and test_52's canary pins it.

**Code that addresses it:**
- `_ProxyAnswer._proxy_connect` records the answer;
- `_ProxyAnswerClient.connect` converts the error;
- `describe_error`'s `proxy_error` branch reports it.

The same probe that showed the failure now returns `proxy_error` with status and reason, over TCP and WebSocket.

## Inherited Lessons

`desc.md` carries none.

---

## Low findings — recorded and consciously left

### Low 1 — a copy or pickle of the error drops attributes added after it was raised

**Risk**

Python programs sometimes copy an error, or send it to another process. When they do, the new proxy error is rebuilt from its four facts alone. Anything else attached to it after it was raised is lost on the copy. That includes, for example, the part of a read completed before the failure, or which account a multi-account reader tried. Python's built-in errors normally keep such extras, so a program relying on them would find them missing only on copies of this one error type.

`ProxyRefusedError.__reduce__` (`connection_engine.py`) returns `(type(self), (proxy_type, proxy_failure, proxy_status, proxy_reason))` with no state. `BaseException`'s own reduce also passes `self.__dict__`. A probe in this pass set `pool_account_id = 7` on an instance: `copy.copy` and a `pickle` round trip both lost it, while the four facts survived (test_52 group 1). Inside tgdata no annotated `ProxyRefusedError` reaches a caller today:
- the pool's `proxy` outcome retries and ends in `PoolUnavailable`, so `pool_account_id` and `pool_attempts` are never seen on it;
- a connect failure has no `partial_result`.

**Severity:** Low. **Category:** API contract.
**Impact:** external callers that annotate the error and then copy or pickle it lose their annotations.
**Action:** none in this PR. The one-line follow-up, if ever wanted, is to return `self.__dict__` as the third element.

### Low 2 — the type is called "refused" for unreachable and timed-out proxies too

**Risk.** `ProxyRefusedError` covers all three outcomes, so a reader who goes by the name alone may assume the proxy answered. The name was the maintainer's choice (desc decision 1); `proxy_failure` carries the distinction, and the docstring and docs say so.

**Severity:** Low. **Action:** none.

### Low 3 — Telethon's `local_addr` path would call an unreachable proxy "refused"

**Risk.** When a client is built with `local_addr`, Telethon connects to the proxy itself, through a raw `sock_connect` with no python-socks wrapper. A refused TCP connect to the proxy would then be a raw `OSError` with no cause, which the classifier calls `refused`. tgdata never sets `local_addr`; the factory passes no such option.

**Severity:** Low. **Action:** none. Revisit only if tgdata ever binds a local address.

### Low 4 — two test assertions depend on Telethon 1.45.0's defaults

**Risk.**
- test_52 group 6 asserts 6 proxy requests, which is Telethon's default `connection_retries=5` plus 1.
- Group 7 asserts `40 <= retry_after <= 45` for a 45 s hold-back.

Both hold on the pinned Telethon and are commented in the test. A Telethon upgrade that changes the default would fail group 6 loudly, not silently, which is the desired direction.

**Severity:** Low. **Action:** none.

### Carried forward from `critic.md`
- **Critic Low 3:** the release notes must flag the consumer-visible change, the category and type for proxy failures.
- **Critic Low 1:** the untrusted reason text can reach tgdata's own log lines. It is documented, and not escaped, by decision.
