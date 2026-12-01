---
model: claude-opus-5-5[1m]
effort: unknown
---

# Plan — issue #87: report a proxy's refusal instead of a bare ConnectionError

**Critic folded:** 2026-12-01 — 2 mitigations (3 steps changed, 0 added): Risk 1 robust and Risk 2 robust (`critic.md`), folded into steps 1 and 8. The doc-wording actions of Low 1 and Low 2 went into step 9. Lows 3–5 are left as recorded: release notes, the declared in-read boundary, the alias already in step 2.

## What is the task

When an account's proxy does not open the tunnel to Telegram, tgdata must say so, with the proxy's own answer:
- a `ProxyRefusedError`, which is a `ConnectionError`, for library callers;
- the category `proxy_error`, with four fields, in the worker's error frame;
- the outcome `proxy` in the account pool.

Today Telethon's connect loop swallows the answer and raises a new bare `ConnectionError`, so the caller cannot tell a refused proxy from an unreachable Telegram. The capture has to happen at the proxy handshake, inside the connection object, before Telethon replaces the error. Everything downstream only reports what was captured.

Decided by the maintainer on 2026-12-01 (`desc.md`):
- the reason text in full;
- the `proxy_error` category;
- no health event;
- the pool still moves on to another account.

## Huge Hard Blockers

### Planning Blockers

None open. Every behavioural premise was closed offline by `plan_probe.py` (in this folder) before the steps were written. It runs Telethon 1.45.0's real connection and sender, python-socks 3.1.1's real handshake and tgdata's real client factory against local proxies. It never contacts Telegram.

- **Question (P1):** What does `Connection._proxy_connect` raise for each kind of proxy answer, and from which classes?
  - **Why the steps can't survive it:** the classifier (step 1) is built on this.
  - **Status:** CLOSED. Observed in both import orders:
    - **The usual order, Telethon first.** Telethon replaces python-socks' error classes on its first proxy connect, so everything arrives as a `ConnectionError`:
      - a refusal arrives as `ConnectionErrorExtra` with `error_code` and a python-socks `ReplyError` cause;
      - an unreachable proxy as a plain `ConnectionError(errno, "Could not connect to proxy <host>:<port> …")`;
      - a silent proxy as a plain `ConnectionError` caused by `TimeoutError`.
    - **python-socks imported first.** The original classes arrive:
      - `ProxyError(error_code)`, which is *not* an `OSError`, so Telethon does not catch it and it leaves `connect()` as itself;
      - `ProxyConnectionError(OSError)`;
      - `ProxyTimeoutError(TimeoutError)`.
    - **The rule that holds in both:**
      - `refused` = the error carries `error_code`;
      - `timed_out` = it is, or is caused by, a `TimeoutError`;
      - `unreachable` = any other `OSError`.

      *Superseded by the fold (step 1):* `critic_probe.py` C2 showed that a reachable proxy which resets mid-handshake raises a raw `OSError` with no cause. So `unreachable` requires an `OSError` cause, and any other `OSError` is `refused`.
    - **The answers:**

      | Answer | `error_code` | `str` |
      |---|---|---|
      | HTTP 502 | 502 | `502 upstream-407` |
      | HTTP 407 | 407 | `407 Proxy Authentication Required` |
      | SOCKS5 reply 2 | 2 | `Connection not allowed by ruleset` |
      | SOCKS5 rejected user name and password | `None` | `Username and password authentication failure` |

      The unreachable message names the proxy's host and port, so its text is never used.
  - **Source:** found in vendor code, confirmed by probe.
  - **Who can close it:** closed.
- **Question (P2):** After a failed `connect()`, is `client._sender._connection` still the connection that recorded the failure?
  - **Why the steps can't survive it:** the client-level conversion (step 3) reads the record from it.
  - **Status:** CLOSED. Yes:
    - `MTProtoSender.connect` assigns `_connection` before `_connect`;
    - all of a connect's attempts use that one connection object;
    - the record is readable after the failure.

    Telethon itself reads `self._sender._connection` (`telegrambaseclient.py:694`).
  - **Source:** discovered during planning, confirmed by probe.
  - **Who can close it:** closed.
- **Question (P3):** Does a wrapper that records and then re-raises the same object leave Telethon's retry count unchanged?
  - **Why the steps can't survive it:** criterion 12.
  - **Status:** CLOSED. With `connection_retries=2`, the proxy received 3 requests and the wrapper saw 3 failures, the same as without the wrapper.
  - **Who can close it:** closed.
- **Question (P4):** Is a refusal recorded on one attempt cleared when a later attempt's handshake succeeds?
  - **Why the steps can't survive it:** criterion 13, no relabelling.
  - **Status:** CLOSED. With a proxy that refuses once and then accepts, the record was `None` after the connect failed for another reason (the peer closed the stream: `IncompleteReadError`). That other error is not a `ConnectionError` at all, so the conversion must key on the record, not on the error's type.
  - **Who can close it:** closed.

### Execution Blockers

None. Every success criterion is verified offline.

An optional confirmation through the consuming repository's real forwarder can follow the release. It gates nothing.

## How this implementation moves toward desired state

Today the proxy's answer exists in exactly one place: the exception python-socks raises inside `Connection._proxy_connect`. One frame later, Telethon's `_try_connect` has swallowed it.

The change puts tgdata at that point once, and reports from there:

1. **A connection mixin records how the handshake ended.** It wraps `_proxy_connect`, classifies whatever it raises into short, fixed facts, stores them on the connection, and re-raises the *same* object, so Telethon retries exactly as before. A successful handshake clears the record.
   - Proxied TCP accounts get a tgdata `ConnectionTcpFull`: Telethon's own class, with the mixin, under the same name, so the logs read the same.
   - `ConnectionWebSocket` gains the mixin.
   - Direct accounts are untouched.
2. **A client mixin converts the error.** It sits in `_client_class`, so it covers every client tgdata builds. It wraps `connect()`. When the connect fails and the connection created by *this* call recorded a proxy failure, it raises `ProxyRefusedError` from those facts. The original error is dropped, and with it any text naming the proxy's address.
3. **Everything above reports the type.**
   - The persistent client's wrappers keep the type, as they do for `ProxyConfigError`.
   - The worker describes it as `proxy_error`.
   - The pool classifies it as `proxy`.
   - Health ignores it, because `classify` finds no verdict.

No persisted format, budget or retry policy moves.

## High-Level Summary

| Step | Description | Expected Output |
|---|---|---|
| 1 | `ProxyRefusedError` (with `__reduce__`) and the classifier `_proxy_failure` in `connection_engine.py` | the new type, its four facts, its message, a copy and pickle that round-trip; a pure classifier over both class families, gated on python-socks |
| 2 | Connection mixin `_ProxyAnswer`; tgdata `ConnectionTcpFull` for proxied TCP; `ConnectionWebSocket` gains the mixin; `_new_client` passes the class for proxied TCP | every proxied connection records how its handshake ended; retries unchanged |
| 3 | Client mixin `_ProxyAnswerClient.connect()` at the front of `_client_class` | every connect of a tgdata-built client raises `ProxyRefusedError` when its connection recorded a proxy failure |
| 4 | `_authenticate` and `_ensure_connected` keep the type | the persistent client raises `ProxyRefusedError`, not `ConnectionError("Failed to …")` |
| 5 | Export `ProxyRefusedError` from `tgdata` | `from tgdata import ProxyRefusedError` |
| 6 | `worker_protocol.describe_error`: the `proxy_error` category and its four fields | the frame from criterion 4 |
| 7 | `AccountPool._failure` / `_settle`: the `proxy` outcome, transient delay, next account | `PoolAttempt(..., 'proxy', 'ProxyRefusedError')`; `not_before` set |
| 8 | Tests: new `test_52_proxy_refusals`; test_50's proxied baseline and canary; test_12, test_37 and test_40 rows; the smoke-tests README | criteria 1–16 checked offline |
| 9 | Docs: `docs/worker.md`, the README's proxy section, `docs/account_pool.md` | criterion 17 |
| 10 | Verify: the new test, then the full offline suite | criterion 18 |

---

## Step 1 — `ProxyRefusedError` and the classifier

### Proposed changes

In `tgdata/connection_engine.py`, next to `ProxyConfigError`:

```python
class ProxyRefusedError(ConnectionError):
    """The account's proxy did not open the tunnel to Telegram.

    .proxy_type    'http', 'socks5' or 'socks4'
    .proxy_failure 'refused' (the proxy answered no, or broke off the handshake),
                   'unreachable' (no connection to the proxy) or
                   'timed_out' (the proxy did not answer in time)
    .proxy_status  the HTTP status or SOCKS reply code, when the proxy gave one; else None
    .proxy_reason  the proxy's own answer text, in full, when it answered; else None

    Never the proxy's address or credentials. A ConnectionError, so existing
    handlers keep catching it; Telethon's retries ran as before it was raised.
    Only a connect reports it: connections Telethon opens during a read
    (another data centre's downloads, background reconnects) still fail
    with a plain ConnectionError."""

    def __init__(self, proxy_type, proxy_failure, proxy_status=None, proxy_reason=None):
        ...
        super().__init__(message)
```

**Copy and pickle.** [folded: Risk 2, robust] `__reduce__` returns `(type(self), (self.proxy_type, self.proxy_failure, self.proxy_status, self.proxy_reason))`. Python rebuilds an exception by calling its class with `self.args` (the message), which this `__init__` cannot take. Every other public tgdata exception round-trips, and this one must too.

**The message** is built from the facts only:
- `the http proxy refused the connection to Telegram: 502 upstream-407`;
- `the socks5 proxy could not be reached`;
- `the http proxy did not answer in time`.

**The classifier** is `_proxy_failure(error, proxy) -> Optional[dict]`. It is pure, and it never raises (everything inside it is guarded, returning `None` on any surprise).
- **The kind** is `proxy['proxy_type']`, from the dict tgdata itself passes (`parse_proxy_url`). Anything other than `http`/`socks5`/`socks4` gives `None`.
- **The library gate.** [folded: Risk 1, robust] Return `None` unless Telethon is using python-socks: `telethon.network.connection.connection.python_socks is not None`. A PySocks error is never labelled, so the PySocks boundary in `desc.md` holds by construction.
- **The order of tests** (P1, plus `critic_probe.py` C2): [folded: Risk 1, robust]
  1. `hasattr(error, 'error_code')` → `refused`, with the status and reason (below).
  2. `isinstance(error, TimeoutError) or isinstance(error.__cause__, TimeoutError)` → `timed_out`, with no status and no reason.
  3. `isinstance(error, OSError) and isinstance(error.__cause__, OSError)` → `unreachable`, with no status and no reason. This is python-socks' "could not connect to proxy" wrapper, in either class family. Its text names the proxy's address and is never used.
  4. any other `isinstance(error, OSError)` → `refused`, with no status and no reason. The proxy was reached and broke off the handshake, for example with a reset (C2: a raw `ConnectionResetError` with no cause).
  5. anything else → `None`. It is not a proxy answer, so the error stays as it is.
- **The status and reason of rule 1.**
  - The status is `int(error.error_code)` when it is an integer, which includes the `IntEnum` python-socks uses for a SOCKS reply code, but never a `bool`; otherwise `None`. (Implementation note, `b438f6e`: the plan's first wording, "if it is an `int`", would have dropped every SOCKS status.)
  - The reason is `str(error)` with a leading `(?:Proxy error: )?<status>` removed, when followed by a space or the end of the text. That gives the bare phrase for every python-socks version `setup.py` allows: 2.0–2.3 write `Proxy error: <status> <reason>`, and 2.4 and later write `<status> <reason>`. [folded: Risk 1, robust]
  - An empty reason gives `None`.
- **The text keeps every character the proxy sent, made valid Unicode.** python-socks decodes the status line with `surrogateescape`. Undecodable bytes become U+FFFD (encode with `surrogateescape`, decode with `replace`, and fall back to `encode('utf-8', 'replace')`), so a frame always encodes for any consumer. Nothing is cut: python-socks reads the answer in one receive (< 64 KiB).

### Output

- `ProxyRefusedError` and `_proxy_failure` exist in `connection_engine.py`.
- The classifier maps P1's six observed errors, in both class families, and C2's mid-handshake reset to the expected facts.
- It returns `None` for PySocks-shaped errors and when python-socks is not Telethon's library.
- A copy, a deep copy and a pickle round trip keep the four facts and the message.

### Safe in nature

True. New code; nothing calls it yet.

### Peripheral concepts

`ProxyConfigError`/`AuthRequiredError` precedents (a type that callers can catch by its base), `parse_proxy_url`'s proxy dict, python-socks `ProxyError`/`ReplyError` and `ProxyConnectionError`'s wrapping boundary, python-socks 2.x message formats, Telethon's `ConnectionErrorExtra` patch and its `python_socks`/PySocks choice, exception reconstruction (`__reduce__`), the sanitised-vocabulary rule (no address in any fact).

### Hardness Lvl

3 (raised from 2 by the fold: the rules follow python-socks' wrapping boundary across two class families and three version formats)

---

## Step 2 — record the handshake on the connection

### Proposed changes

In `connection_engine.py`:

```python
from telethon.network.connection.tcpfull import ConnectionTcpFull as _TelethonTcpFull

class _ProxyAnswer:
    """Connection mixin: remembers how this connection's latest proxy
    handshake ended (None = it succeeded, or none has run). Re-raises the
    handshake's own error unchanged, so Telethon's retries are untouched."""
    _tgdata_proxy_failure = None

    async def _proxy_connect(self, *args, **kwargs):
        try:
            sock = await super()._proxy_connect(*args, **kwargs)
        except Exception as error:
            self._tgdata_proxy_failure = _proxy_failure(error, self._proxy)
            raise
        self._tgdata_proxy_failure = None
        return sock

class ConnectionTcpFull(_ProxyAnswer, _TelethonTcpFull):
    """Telethon's default connection, for accounts with a proxy: identical,
    plus the handshake record. Same class name, so Telethon's log lines
    ("…:443/TcpFull") read the same."""
```

**Who gets which class:**
- **`_new_client`**, when `config.proxy` is set and `config.transport == 'tcp'`, passes `connection=ConnectionTcpFull`. That is the same kind of argument the WebSocket branch already passes.
  - Direct accounts pass nothing, exactly as today.
  - Update the docstring's "Without the key nothing changes: no `connection=` argument is passed" to say which accounts carry which class.
- **`websocket_transport.ConnectionWebSocket`** becomes `class ConnectionWebSocket(_ProxyAnswer, ConnectionTcpObfuscated)`. Its `_connect` already calls `self._proxy_connect`, so the mixin sees the handshake. The module already imports from `connection_engine`, so there is no import cycle; the engine imports the transport lazily.

`CancelledError` is not an `Exception`, so it passes through untouched and leaves the record as it was.

### Output

- **A proxied connection records the handshake's result:**
  - a proxied TCP connection is tgdata's `ConnectionTcpFull`;
  - a WebSocket connection carries the mixin;
  - both set `_tgdata_proxy_failure` after a failed handshake and clear it after a successful one.
- **Nothing else moves:**
  - the retry count is unchanged (P3);
  - for direct accounts, the client's constructor arguments are byte-identical.

### Safe in nature

False. It changes the connection class of every proxied TCP account. That breaks test_50 item 9's proxied baseline, which pins the constructor arguments, and step 8 updates it deliberately.

### Peripheral concepts

`_new_client` (the one door), test_50 item 9 default-path baseline, Telethon `Connection.__str__` (class name in logs), `TelegramBaseClient.__init__`'s `issubclass(connection, TcpMTProxy)`, the lazy transport import, LoginFlow's client (built by the same factory, so it gets the class too).

### Hardness Lvl

3

---

## Step 3 — convert at the client's connect

### Proposed changes

In `connection_engine.py`:

```python
class _ProxyAnswerClient:
    """Client mixin: a connect whose own connection recorded a proxy
    failure raises ProxyRefusedError instead of what Telethon raised
    (its bare 'Connection to Telegram failed N time(s)', or python-socks'
    own ProxyError when that module was imported first)."""

    async def connect(self):
        before = getattr(getattr(self, '_sender', None), '_connection', None)
        failure = None
        try:
            return await super().connect()
        except Exception:
            current = getattr(getattr(self, '_sender', None), '_connection', None)
            if current is not before:
                failure = getattr(current, '_tgdata_proxy_failure', None)
            if failure is None:
                raise
        raise ProxyRefusedError(**failure)
```

**Why each part:**
- **`current is not before`** guards against a stale record. The connection Telethon builds in *this* call is a new object. If `connect()` fails before assigning one (closed session, loop mismatch), the previous connection's record is never read.
- **Keying on the record, not on the error's type,** covers both class families (P1). It also keeps any non-proxy failure, such as P4's `IncompleteReadError`, exactly as it was.
- **Raising after the `except` block** leaves the new error with no `__context__`. The Telethon error and python-socks' unreachable message, which names the proxy's address, never travel with it.
- **The mixin goes first in `_client_class`:** `(_ProxyAnswerClient, _AnswerEvidence, JoinClientMixin, BudgetClientMixin, BatchHeartbeatMixin, _PerCallFloodThreshold, base)`. Nothing else in the stack overrides `connect`, except LoginFlow's `_LoginClient`, which is the base and is reached through `super()`.

### Output

These raise `ProxyRefusedError` for a refusing, unreachable or silent proxy:
- `_account_operation` (the worker, owned operations and group operations);
- `ephemeral_client`;
- `_OwnedSource._verify` (the pool);
- `LoginFlow._execute`.

LoginFlow then maps it to `transport_error` as before, since it is an `OSError`.

### Safe in nature

False. The class every tgdata client is built from changes.

### Peripheral concepts

`_client_class` cache (one class per base), MRO with `_LoginClient`, owned-operation lifetime (the connect happens before `verify_account`, before any health observation), `_disconnect_owned` in `finally` (unchanged), Telethon `MTProtoSender.connect` assigning `_connection` first (P2).

### Hardness Lvl

3

---

## Step 4 — the persistent client keeps the type

### Proposed changes

`ConnectionEngine._authenticate`: `except ProxyConfigError as e:` becomes `except (ProxyConfigError, ProxyRefusedError) as e:`. It still logs and re-raises. The comment says why: the cause is known and must reach the caller as itself.

`ConnectionEngine._ensure_connected`: the same change.

Every other error keeps today's re-wrap as `ConnectionError("Failed to …: …")`. test_50 item 7 checks that.

### Output

`get_client()` and `validate_connection()` on a refusing proxy raise `ProxyRefusedError`.

`_polling_cannot_recover` is unchanged: a `ConnectionError` is retried at the next interval, and a 502 may clear.

### Safe in nature

False. It narrows what those wrappers re-wrap.

### Peripheral concepts

`_init_primary_client` (discards clients and re-raises), `health_check` (`_describe_error` uses `str(e)`, which is the facts-only message), legacy `@_reported` (`classify` gives no verdict, so no event).

### Hardness Lvl

1

---

## Step 5 — export

### Proposed changes

`tgdata/__init__.py`: import `ProxyRefusedError` from `.connection_engine` next to `ProxyConfigError`, and add it to `__all__`.

### Output

`from tgdata import ProxyRefusedError` works.

### Safe in nature

True.

### Peripheral concepts

The public API list.

### Hardness Lvl

1

---

## Step 6 — the worker's `proxy_error`

### Proposed changes

In `worker_protocol.describe_error`, a branch before the `RPCError` one:

```python
    elif isinstance(error, ProxyRefusedError):
        result['category'] = 'proxy_error'
        kind = _optional(lambda: error.proxy_type)
        if type(kind) is str and kind in ('http', 'socks5', 'socks4'):
            result['proxy_type'] = kind
        failure = _optional(lambda: error.proxy_failure)
        if type(failure) is str and failure in ('refused', 'unreachable', 'timed_out'):
            result['proxy_failure'] = failure
        status = _optional(lambda: error.proxy_status)
        if type(status) is int and 0 <= status < (1 << 31):
            result['proxy_status'] = status
        reason = _optional(lambda: error.proxy_reason)
        if type(reason) is str:
            result['proxy_reason'] = reason
```

**What the fields are:**
- `proxy_type` and `proxy_failure` are fixed vocabularies.
- `proxy_status` is a bounded integer.
- `proxy_reason` is the proxy's own text, passed in full by the maintainer's decision. It is the one free-text field the worker publishes, and `docs/worker.md` says so (step 9).

No `partial_result` is produced: the connect fails before anything is read. `_fatal` and `delivery_failed.source_error` use the same function, so they report the same thing.

### Output

A real worker job against a proxy answering `502 upstream-407` returns:

```json
{"category":"proxy_error","type":"ProxyRefusedError","proxy_type":"http","proxy_failure":"refused","proxy_status":502,"proxy_reason":"upstream-407"}
```

### Safe in nature

False. It adds a category to the worker protocol. The protocol is documented as open ("Treat unknown categories/types as errors").

### Peripheral concepts

`encode_frame` (`ensure_ascii`, the 64 MiB frame bound), `_optional`, test_37's `describe_error` table, the "never raw exception text" rule and its one documented exception.

### Hardness Lvl

2

---

## Step 7 — the pool's `proxy` outcome

### Proposed changes

In `AccountPool._failure`, right after the `PoolTimeoutError` branch:

```python
        if isinstance(error, ProxyRefusedError):
            return 'proxy', True, self.policy.transient_retry_seconds
```

It must come before the final `ConnectionError` branch, which would otherwise call it `transport`. `ProxyRefusedError` carries no suppressed context, so it would not fall to `unknown`.

In `_settle`, `if outcome in ('waiting', 'transport'):` becomes `('waiting', 'transport', 'proxy')`, so the account's `not_before` is set as for a transport failure.

**Nothing persisted changes:**
- the outcome is not stored;
- `last_error` stores the type name `ProxyRefusedError`, which `_error_name` already admits;
- `repair` and the group facts are untouched.

### Output

A pool read whose first account's proxy refuses:
- records `PoolAttempt(aid, 'proxy', 'ProxyRefusedError')`;
- holds that account back for `transient_retry_seconds`;
- tries the next eligible account.

With every account refusing, `PoolUnavailable.attempts` lists `proxy` outcomes and `retry_after` reflects the delay.

### Safe in nature

False. It changes the pool's classification.

### Peripheral concepts

`PoolPolicy.transient_retry_seconds`, `_status` reasons (`waiting` from `not_before`), `PoolUnavailable`, the no-failover-after-prefix rule (a connect failure has no prefix), test_40's outcome table.

### Hardness Lvl

2

---

## Step 8 — tests

### Proposed changes

**New: `tgdata/smoke_tests/test_52_proxy_refusals.py`.** It is offline and loopback only. It uses local proxies with fixed answers: HTTP 502 `upstream-407`, HTTP 407, SOCKS5 reply 2, SOCKS5 rejected user name and password, a closed port, a silent proxy, and "refuse once, then accept and close". Each proxy counts its requests. The checks are grouped by the `desc.md` criterion they cover:
1. **The type** (criteria 1–2): its base classes, its four attributes, its message.
2. **The classifier** (P1, C2): [folded: Risk 1, robust]
   - each answer in both class families: the original python-socks classes built directly, and Telethon's patched ones from a real `_proxy_connect`;
   - a reachable proxy that resets mid-handshake, for HTTP and for SOCKS5: `refused`, with no status;
   - PySocks-shaped errors and a disabled python-socks gate: `None`;
   - both python-socks message formats: the same bare reason.
   - **One subprocess run** in which python-socks' asyncio module is imported *before* Telethon, so the original classes go through a real owned operation. The refusal must still surface as `ProxyRefusedError`.
   - **Copy and pickle round trips** of `ProxyRefusedError` (Risk 2, robust).
3. **No address or credentials anywhere** (criterion 3). The proxy URL uses a distinctive user name, password and port. Each must be absent from the message, the attributes, `__cause__`/`__context__` and the worker frame, along with `127.0.0.1`.
4. **The worker** (criterion 4): a real `python -m tgdata.worker` subprocess, run once over TCP and once over WebSocket. The exact error frame is checked, and there is no health frame (criterion 15).
5. **Owned operations and `ephemeral_client`** (criterion 5), over both transports.
6. **The persistent client** (criterion 6): `ConnectionEngine.get_client()` raises `ProxyRefusedError`, with Telethon's default retries.
7. **The pool** (criterion 7): a two-account `AccountPool` (SQLite state, `ReadBudget` configured, fresh sessions) whose proxies both refuse. Expect `PoolUnavailable` with two `proxy` attempts and `not_before` set, plus `_failure` on a `ProxyRefusedError`.
8. **Each kind of answer** (criteria 8–11). The silent proxy uses a client built with a short `timeout` so the case runs in seconds.
9. **Retry count** (criterion 12). A client with `connection_retries=2` makes the proxy see 3 requests, the same as a bare Telethon client with the same options.
10. **No relabelling** (criterion 13):
    - "refuse once, then accept" ends in a non-proxy error;
    - a second `connect()` that fails before Telethon assigns a connection does not reuse the first connect's record.
11. **No health verdict** (criterion 15): `health.classify(ProxyRefusedError(...)) is None`.
12. **Canary** (criterion 16). It asserts the Telethon internals relied on:
    - `MTProtoSender.connect` assigns `_connection` before `_connect`;
    - `_try_connect` swallows an `IOError` subclass and returns False;
    - `Connection._proxy_connect(timeout, local_addr)` is still how `_connect` reaches the proxy;
    - Telethon's patched `ProxyError` still carries `error_code`.

**Changes to existing tests:**
- **test_50:** the proxied `BASELINE` gains the `connection` argument for its three records: ordinary, owned and login. The direct baseline is unchanged. A check that the passed class is tgdata's `ConnectionTcpFull` (a subclass of Telethon's) is added. Note in the comment that #87 changed the proxied path deliberately.
- **test_12:** items 4 and 5 also assert `ProxyRefusedError` (`unreachable` and `refused`, SOCKS5 code 5).
- **test_37:** a `ProxyRefusedError` row in the `describe_error` table.
- **test_40:** a `proxy` outcome row.
- **`tgdata/smoke_tests/README.md`:** an entry for test_52.

[folded: Risk 1, robust] [folded: Risk 2, robust] — item 2 above.

### Output

`test_52` passes, and the existing suites pass with their deliberate updates.

### Safe in nature

True. Tests only, except that the test_50 baseline edit records an intended change.

### Peripheral concepts

test_50's `capture_default_path` and `--print-baseline`, the worker manifest and `ReadBudget` setup (test_51's harness), the pool store (test_40's harness), `Socks5Relay` (test_12).

### Hardness Lvl

3

---

## Step 9 — docs

### Proposed changes

- **`docs/worker.md`, the errors paragraph:**
  - add `proxy_error` to the category list, with its fields;
  - say that `proxy_reason` is the proxy's answer, passed in full, as python-socks reports it: the HTTP reason phrase; for SOCKS, and for an empty or unparseable answer, python-socks' own description. It is the one field taken from outside tgdata, and callers must treat it as untrusted text; [Low 1, doc wording]
  - say that a proxy which hangs up mid-handshake is `refused` with no status;
  - say that an unreachable or silent proxy carries no reason;
  - name the boundary: a proxy that starts refusing mid-read fails that read with `operation_error`/`ConnectionError`, and the next read's connect reports `proxy_error`.
- **README, "Connecting through a proxy":** replace "makes the connection fail with `ConnectionError`" with the new type and its facts. It is still a `ConnectionError`, and nothing retries without the proxy. Add a short example of reading the facts.
- **`docs/account_pool.md`:** describe the `proxy` outcome, which uses the same delay as a transport failure. A held-back account shows `waiting` in `get_pool_status`, with `error_type` `ProxyRefusedError`. [Low 2, doc wording]

### Output

The three documents state the behaviour of criteria 1–15 and the boundaries in `desc.md`.

### Safe in nature

True.

### Peripheral concepts

The README's polling section (a `ConnectionError` is retried, unchanged), the worker doc's "never raw exception messages" rule.

### Hardness Lvl

1

---

## Step 10 — verify

### Proposed changes

Run `python -m tgdata.smoke_tests.test_52_proxy_refusals`, then the suites the change touches (test_12, test_37, test_38, test_40, test_50), then the full offline suite: every numbered smoke test, as run for 0.1.8.

Small, local failures are fixed and listed. Anything architectural is reported and stops the run.

### Output

A pass/fail report per suite.

### Safe in nature

True.

### Peripheral concepts

The 0.1.8 suite run; tests that need a real account are skipped offline, as before.

### Hardness Lvl

1

---

Not part of this plan: the version bump and release. That is the separate release step after merge.
