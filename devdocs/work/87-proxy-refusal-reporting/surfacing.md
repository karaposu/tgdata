# Surfacing — issue #87 (triage, step T)

## User Input

Issue #87 (Report a proxy's refusal instead of a bare ConnectionError), worktree .worktrees/87, branch feat/87-proxy-refusal-reporting. CONTRIBUTING step T (triage): purpose = see what this work actually touches in tgdata so it can be weighed light or heavy, and what to watch for. Territory (explicit-bounded, artifact case): tgdata/connection_engine.py (client factory, _client_class mixins, ProxyConfigError, _account_operation, ephemeral_client, _authenticate, _ensure_connected), tgdata/websocket_transport.py, tgdata/login.py (LoginFlow client + failure mapping), tgdata/worker_protocol.py (describe_error, categories), tgdata/worker_engine.py, tgdata/worker.py, tgdata/pool_source.py, tgdata/account_pool.py (_failure, _settle, outcomes), tgdata/pool_state.py (persisted vocabulary), tgdata/health.py (classify), tgdata/tgdata.py (_polling_cannot_recover, owned operation), tgdata/__init__.py exports; docs/worker.md (error categories), docs/account_pool.md (outcomes), README proxy section; smoke tests test_12_proxy, test_50_websocket_transport (item9 baseline, item11 canary), test_37/38 worker, test_40 pool outcomes; Telethon 1.45.0 MTProtoSender._connect/_try_connect/_reconnect, TelegramBaseClient.connect/_create_exported_sender/_borrow_exported_sender, Connection._proxy_connect (the python-socks monkeypatch); python-socks 3.1.1 errors and reply parsing; the offline probe already run this session (local refusing proxy → worker reports operation_error/ConnectionError; Telethon logs the proxy's answer and raises a new bare ConnectionError). All of these were read this session. Save the artifact as devdocs/work/87-proxy-refusal-reporting/surfacing.md. Public repo: technical only, no vendor/account/private names, no IPs beyond loopback/documentation ranges, no absolute local paths.

---

**Mode:** artifact · **Entry point:** signal-first · **Territory:** explicit-bounded (boundary-discovery not fired) · **Prior artifact:** none.

This is the thin artifact: identifiers, tags and traversal facts only. Item content lives in the session that read it. Recency annotations are the worktree checkout time for repository files (the worktree was created today, so every repository file carries the same filesystem time). They are recorded verbatim and say nothing about relevance.

## Traversal Trace

Tags: **core** = the change lands here, or its behaviour decides the change's shape · **sub** = touched by consequence, or a consumer of the changed surface · **side** = adjacent and worth knowing, not changed · **umbrella** = relevance uncertain, included under the asymmetric-failure rule.

| # | Region | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|---|
| 1 | SDK: Telethon 1.45.0 | `network/mtprotosender.py` — `MTProtoSender.connect` (stores `_connection` before `_connect`), `_connect`, `_try_connect` (catches `IOError`/`TimeoutError`, logs `Attempt N at connecting failed`, returns False), the bare `ConnectionError('Connection to Telegram failed N time(s)')` | core | HIGH | where the proxy's answer is discarded | filesystem 2026-10-03T09:09:32Z |
| 2 | SDK: Telethon 1.45.0 | `network/mtprotosender.py` — `_reconnect` (background reconnect; keeps `last_error`) | side | MEDIUM | owned clients run with `auto_reconnect=False` | filesystem 2026-10-03T09:09:32Z |
| 3 | SDK: Telethon 1.45.0 | `network/connection/connection.py` — `Connection._proxy_connect` (monkey-patches python-socks' error classes into `ConnectionError` subclasses; `ConnectionErrorExtra` carries `error_code`), `Connection._connect`, `__str__` | core | HIGH | the one point where the answer still exists | filesystem 2026-10-03T09:09:32Z |
| 4 | SDK: Telethon 1.45.0 | `client/telegrambaseclient.py` — `connect()` (`self._sender.connect(self._connection(...))`), the `connection=` constructor default | core | HIGH | | filesystem 2026-10-03T09:09:32Z |
| 5 | SDK: Telethon 1.45.0 | `client/telegrambaseclient.py` — `_create_exported_sender`, `_borrow_exported_sender`, `_get_cdn_client` (other-DC connections, built inside a download) | sub | MEDIUM | a refusal here surfaces mid-read | filesystem 2026-10-03T09:09:32Z |
| 6 | SDK: python-socks 3.1.1 | `_errors.py` — `ProxyError(error_code)`, `ProxyConnectionError(OSError)`, `ProxyTimeoutError(TimeoutError)` | core | HIGH | classes Telethon replaces at its first proxy connect | filesystem 2026-10-03T07:30:15Z |
| 7 | SDK: python-socks 3.1.1 | `_protocols/http.py` — `ConnectReply.loads` (status line → `"<code> <reason>"`, `error_code=<code>`; one receive buffer) | core | HIGH | | filesystem 2026-10-03T07:30:15Z |
| 8 | SDK: python-socks 3.1.1 | `_protocols/socks5.py`, `socks4.py` — reply codes → fixed messages, `error_code=<reply>`; authentication failure without a code | core | HIGH | | filesystem 2026-10-03T07:30:15Z |
| 9 | SDK: python-socks 3.1.1 | `async_/asyncio/_proxy.py` — `ProxyError(e, error_code=e.error_code) from e`; `ProxyConnectionError(errno, "Could not connect to proxy <host>:<port> …")`; `ProxyTimeoutError` | core | HIGH | the unreachable message names the proxy's address | filesystem 2026-10-03T07:30:15Z |
| 10 | Accounts | `tgdata/connection_engine.py` — `_new_client` (the one door; `connection=` passed only for `transport = websocket`) | core | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 11 | Accounts | `tgdata/connection_engine.py` — `_client_class` and its mixins | core | HIGH | a client-level hook would sit here | filesystem 2026-12-01T07:32:03Z |
| 12 | Accounts | `tgdata/connection_engine.py` — `ProxyConfigError`, `TransportConfigError`, `AuthRequiredError(ConnectionError, RuntimeError)` | core | HIGH | the error-type precedents | filesystem 2026-12-01T07:32:03Z |
| 13 | Accounts | `tgdata/connection_engine.py` — `_account_operation` (owned client: `connection_retries=0`, `auto_reconnect=False`), `ephemeral_client` | core | HIGH | the worker's connect site | filesystem 2026-12-01T07:32:03Z |
| 14 | Accounts | `tgdata/connection_engine.py` — `_authenticate` and `_ensure_connected` (rewrap every other error as `ConnectionError("Failed to …: …")`; keep `ProxyConfigError`'s type) | core | HIGH | would hide a new type | filesystem 2026-12-01T07:32:03Z |
| 15 | Accounts | `tgdata/connection_engine.py` — `health_check`, `validate_connection`, `_describe_error` | side | MEDIUM | | filesystem 2026-12-01T07:32:03Z |
| 16 | Accounts | `tgdata/websocket_transport.py` — `ConnectionWebSocket._connect` (calls `self._proxy_connect`) | core | HIGH | already a tgdata connection class | filesystem 2026-12-01T07:32:03Z |
| 17 | Accounts | `tgdata/ws_stream.py` | side | HIGH | runs after the tunnel exists | filesystem 2026-12-01T07:32:03Z |
| 18 | Accounts | `tgdata/account_operation.py` — `_AccountOperation`, `_disconnect_owned` | side | MEDIUM | | filesystem 2026-12-01T07:32:03Z |
| 19 | Accounts | `tgdata/login.py` — `_LoginClient.connect` override, `_make_client` (built by the factory), `_failure` (`OSError` → `transport_error`) | sub | HIGH | a second consumer of the client class | filesystem 2026-12-01T07:32:03Z |
| 20 | Accounts | `tgdata/models.py` — `ConnectionConfig.proxy`, `proxy_display` | sub | MEDIUM | the proxy kind lives here | filesystem 2026-12-01T07:32:03Z |
| 21 | Worker | `tgdata/worker_protocol.py` — `describe_error`, `error_type`, `_NAME`, `health_event` | core | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 22 | Worker | `tgdata/worker_engine.py` — `Worker._read` via `_account_health_operation`, `_frames`, `refusal`, `_delivery_failure` | sub | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 23 | Worker | `tgdata/worker.py` — `serve` (logging disabled), `_fatal` | sub | MEDIUM | | filesystem 2026-12-01T07:32:03Z |
| 24 | Pool | `tgdata/pool_source.py` — `_OwnedSource._new_client` (strict options), `_verify` (`client.connect()` directly) | core | HIGH | the pool's connect site | filesystem 2026-12-01T07:32:03Z |
| 25 | Pool | `tgdata/account_pool.py` — `_failure` (`ConnectionError` with no suppressed context → `transport`), `_settle` (`waiting`/`transport` set `not_before`), `PoolAttempt.outcome` | core | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 26 | Pool | `tgdata/pool_state.py` — `_decode` (persisted `repair` and group `reason` vocabularies; `last_error` type name pattern) | sub | HIGH | outcome itself is not persisted | filesystem 2026-12-01T07:32:03Z |
| 27 | Pool | `tgdata/pool_result.py` — `_error_name` | side | MEDIUM | | filesystem 2026-12-01T07:32:03Z |
| 28 | Health | `tgdata/health.py` — `classify` (walks the cause chain; `reason` + `banned` attributes; registered classes) | sub | HIGH | attribute names must not collide | filesystem 2026-12-01T07:32:03Z |
| 29 | Health | `tgdata/owned_health.py` — `_OwnedCall.note_rpc_error` | side | MEDIUM | no RPC on a failed connect | filesystem 2026-12-01T07:32:03Z |
| 30 | Facade | `tgdata/tgdata.py` — `_polling_cannot_recover`, `_account_health_operation`, `@_reported` | sub | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 31 | Facade | `tgdata/__init__.py` — exports (`ProxyConfigError`, `TransportConfigError`, `AuthRequiredError`) | sub | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 32 | Docs | `docs/worker.md` — error categories ("Categories include …; Treat unknown categories/types as errors"; "never include raw exception messages") | core | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 33 | Docs | `docs/account_pool.md` — transport probe cooldown, outcomes, `PoolUnavailable` reasons | sub | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 34 | Docs | `README.md` — "Connecting through a proxy" ("A proxy that is down or refuses the tunnel makes the connection fail with `ConnectionError`") | core | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 35 | Docs | `README.md` — "Connecting through Telegram's WebSocket door" | side | MEDIUM | | filesystem 2026-12-01T07:32:03Z |
| 36 | Packaging | `setup.py` — extra `proxy`: `python-socks[asyncio]>=2.0` (unpinned) | sub | MEDIUM | PySocks is the other library Telethon accepts | filesystem 2026-12-01T07:32:03Z |
| 37 | Tests | `tgdata/smoke_tests/test_12_proxy.py` — items 4 (dead proxy), 5 (refusing SOCKS5 relay), `Socks5Relay` | sub | HIGH | expectations are `ConnectionError` | filesystem 2026-12-01T07:32:03Z |
| 38 | Tests | `tgdata/smoke_tests/test_50_websocket_transport.py` — item 7 (classification), item 9 (proxied TCP client arguments byte-identical to a baseline), item 11 (canary of Telethon internals) | core | HIGH | item 9 pins "no `connection=`" for proxied TCP | filesystem 2026-12-01T07:32:03Z |
| 39 | Tests | `tgdata/smoke_tests/test_37_worker.py` — `describe_error` table (lines 762–766) | sub | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 40 | Tests | `tgdata/smoke_tests/test_38_worker_process.py` — process-level error frames | sub | MEDIUM | | filesystem 2026-12-01T07:32:03Z |
| 41 | Tests | `tgdata/smoke_tests/test_40_pool_outcomes.py` — outcome classification | sub | HIGH | | filesystem 2026-12-01T07:32:03Z |
| 42 | Evidence | the offline probe of this session (`probe.py` / `chain.py`, scratch, not committed): HTTP 407/502, SOCKS5 refusal, unreachable proxy, TCP and WebSocket → `operation_error`/`ConnectionError`; Telethon's warning carries `ConnectionErrorExtra: 502 upstream-407` | core | HIGH | the observed failure | none, null |
| 43 | Related issues | #3 (active proxy check), #82 (worker diagnostics and logging) | side | HIGH | independent | none, null |
| 44 | Facade | `TgData` legacy readers (`MessageEngine`, `DiscoveryEngine`) over the persistent client | umbrella | LOW | reach the change only through `_ensure_connected` | filesystem 2026-12-01T07:32:03Z |

## State Summary

**Territory echo:** the connect path of every client tgdata builds, the places that turn a connect failure into a reported outcome (worker frame, pool outcome, facade wrappers, LoginFlow, health), their docs and tests, and the SDK code (Telethon 1.45.0, python-socks 3.1.1) between the proxy's answer and tgdata.

**Purpose echo:** what does #87 touch, so it can be weighed light or heavy, and what must be watched.

**Coverage map:**

| Region | Coverage | Aggregate |
|---|---|---|
| SDK: Telethon 1.45.0 | confirmed (read and probed) | core |
| SDK: python-socks 3.1.1 | confirmed (read) | core |
| Accounts (connection engine, transport, login) | confirmed (read in full) | core |
| Worker | confirmed | core + sub |
| Pool | confirmed | core + sub |
| Health | confirmed (classify read; module in part) | sub |
| Facade | scanned (relevant parts read) | sub |
| Docs | confirmed | core + sub |
| Packaging | confirmed | sub |
| Tests | scanned (the pinned expectations located) | core + sub |

**Confirmed-absent regions:**
- Message batch values, sync and backfill state: a connect failure produces no record, so no persisted batch format is touched.
- Read and join budgets: nothing is charged before a connection exists.
- Persisted pool state: the outcome is not stored, only the error type name, which already accepts any class name.

**Concept-names list:**

| Name | Type | Provenance | Gloss |
|---|---|---|---|
| `ConnectionErrorExtra` | structural-reference | 3 | Telethon's per-call `ConnectionError` subclass, carrying `error_code` |
| `_try_connect` | structural-reference | 1 | the loop that swallows the answer |
| `_proxy_connect` | structural-reference | 3 | the handshake with the proxy |
| `_sender._connection` | structural-reference | 1 | the connection object the last connect used |
| exported sender | vocabulary | 5 | a connection to another data centre, opened inside a download |
| `error_code` | vocabulary | 6 | HTTP status, or SOCKS reply code |
| `configuration_error` / `operation_error` | vocabulary | 21 | existing worker categories |
| `transport` outcome | vocabulary | 25 | the pool's retry-elsewhere outcome |
| `__suppress_context__` rule | structural-reference | 25 | how the pool tells local I/O from network failures |
| default-path baseline | structural-reference | 38 | test_50 item 9 |
| `ProxyRefusedError` | coined-term | issue #87 | the requested error type |
| `proxy_error` | coined-term | issue #87 | the candidate worker category |

**Recency distribution:**

| Region | Newest | Oldest | No mtime | Items |
|---|---|---|---|---|
| SDK (Telethon, python-socks) | 2026-10-03T09:09:32Z | 2026-10-03T07:30:15Z | 0 | 9 |
| Repository (all regions) | 2026-12-01T07:32:03Z | 2026-12-01T07:32:03Z | 0 | 33 |
| Evidence, related issues | — | — | 2 | 2 |

**Frontier flags:**
- `health.py` and `tgdata.py` were read in the parts on the connect and error path, not in full. If the plan touches more of either, re-surface that region.
- PySocks (the other proxy library Telethon accepts) was not traversed: it is not installed here, and tgdata's extra installs python-socks.

**Workspace-populated status:** `{populated: true, populated-at: 2026-12-01, extent: every core item read in full, sub items read at the relevant site}`.

## Telemetry

- Mode: artifact; entry point: signal-first; boundary-discovery: not fired.
- Cycles: 4 (SDK → accounts → consumers → docs and tests). Items: 44 (core 22, sub 15, side 6, umbrella 1).
- Convergence: territory traversed at the resolution the purpose needs; no uncertain item excluded; workspace-overload trigger not fired.
- Failure modes checked: missed-relevance (the exported-sender and LoginFlow sites were added on a second pass), territory-mis-binding, artifact under-specification, recency-equates-idleness (all repository times are equal by checkout), interpretive-overstep (no design recorded here).
- items_with_mtime: 42; items_without_mtime: 2.
- **Self-assessment: FLAG.** The output is ready, with two frontier flags, both outside the change's expected path.
