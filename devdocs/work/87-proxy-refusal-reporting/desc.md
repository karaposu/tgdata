> Session warmed by other means at `5ea1ffe` (2026-12-01) — a compacted session: re-read the architecture notes this session wrote at `0a4ec56` (`9231589`, on the #81 branch), then read in full connection_engine, websocket_transport, account_operation, owned_health, worker_protocol, worker, pool_source, account_pool, pool_state, pool_result; in part worker_engine, health (classify), tgdata (error policy, owned operation), login (client, failure mapping); Telethon 1.45.0's connect path (MTProtoSender.connect/_connect/_try_connect/_reconnect, TelegramBaseClient.connect and exported senders, Connection._proxy_connect) and python-socks 3.1.1's errors and reply parsing. No archaeology refresh was run.

# #87 — Report a proxy's refusal instead of a bare ConnectionError

Inputs: issue #87's body, `triage.md` and `surfacing.md` in this folder, and this session's offline probe.

## Where this refines the issue body

The body is the request, and it stands. This description settles what the body left open:
- **The worker category is `proxy_error`.** The body left the choice to the plan. The maintainer leaned that way ("it's not about Telegram, it's about the proxy") and asked for the more elegant option. Each category already answers who said no: `telegram_error` is Telegram, `configuration_error` is the local settings. A proxy that answers "no" at run time is a third party, so it gets its own category. Burying it in `operation_error`, the catch-all, would make every caller parse a sub-field to find it. The change is compatible with existing callers: `docs/worker.md` already lists categories as open ("Categories include …") and tells callers to "treat unknown categories/types as errors".
- **"The reason text, in full" means the proxy's own answer,** as python-socks read it:
  - for HTTP, the status line's reason phrase;
  - for SOCKS, python-socks' fixed text for the reply.

  It appears only when the proxy answered. An unreachable or silent proxy carries no text, because python-socks' own message for those names the proxy's host and port.
- **Connections opened during a read are a named boundary,** not part of #87 (see Scope Boundaries).
- **LoginFlow keeps its fixed error codes.**

## Problem Statement

When an account's proxy refuses the tunnel to Telegram, nothing tgdata reports says so.
- **What the worker reports:** every such failure reaches the caller as `{"category": "operation_error", "type": "ConnectionError"}`.
- **What the library raises:** a plain `ConnectionError` whose message says only that the connection failed.

So a caller in front of a proxy cannot tell these apart:
- the proxy rejected its login (HTTP 407);
- the proxy's upstream failed (HTTP 502);
- the proxy refused the destination (a SOCKS reply);
- the proxy is down;
- Telegram is unreachable.

An account whose proxy refuses every connection looks healthy while every read fails. The real cause exists only in the proxy's own log.

**Where the answer is lost.** This session observed it offline, with tgdata 0.1.8, Telethon 1.45.0 and python-socks 3.1.1. A local proxy refused every tunnel, so nothing reached Telegram.
- python-socks raises the proxy's answer with its status code, for example `502 upstream-407`. Telethon has replaced python-socks' error classes with `ConnectionError` subclasses, so it arrives as `ConnectionErrorExtra("502 upstream-407", error_code=502)`.
- Telethon's connect loop (`MTProtoSender._try_connect`) catches it, logs `Attempt 1 at connecting failed: ConnectionErrorExtra: 502 upstream-407`, and returns False.
- `_connect` then raises a new `ConnectionError('Connection to Telegram failed 0 time(s)')`, with no cause and no context.
- tgdata never receives the answer. The worker disables logging, so even the log line is gone.
- The same happened for an HTTP 407, an HTTP 502, a SOCKS5 refusal and an unreachable proxy, over both TCP and the WebSocket transport.

So the fix cannot be a better description of the error tgdata receives. tgdata has to capture the answer during the proxy handshake, inside the connection object, before Telethon replaces it.

## User Value Proposition

- **A relay in front of a proxy sees the cause of each failed read,** for example "the proxy refused, 407" or "the proxy is unreachable". It can then show a proxy failure as its own kind, instead of as Telegram pushing back on the account.
- **Library callers get a `ProxyRefusedError`.** It carries the same facts as attributes, and `except ConnectionError` still catches it.
- **The account pool records that a read failed on the proxy,** as its own outcome, and still moves on to the next account.
- **Nothing else changes:**
  - retries happen as before;
  - accounts without a proxy are untouched;
  - the facts never include the proxy's address or credentials.

## Success Criteria

All are verified **offline, in the real composition**: Telethon 1.45.0's real sender and connections, python-socks' real handshake, tgdata's real client factory and the real worker process. They run against a local proxy that refuses, and never contact Telegram.

**The error and what it carries**
1. **`tgdata.ProxyRefusedError` is exported,** and is a subclass of `ConnectionError`. Code that catches `ConnectionError` or `OSError` still catches it.
2. **It carries four facts** as attributes, with the same names in the worker frame:

   | Attribute | Values | Present |
   |---|---|---|
   | `proxy_type` | `http`, `socks5` or `socks4` | always |
   | `proxy_failure` | `refused` (the proxy answered no, or broke off the handshake), `unreachable` (no connection to the proxy) or `timed_out` (the proxy did not answer in time) | always |
   | `proxy_status` | the HTTP status, or the SOCKS reply code | only when the proxy gave one |
   | `proxy_reason` | the proxy's answer text, in full | only when the proxy answered |

   The exception's message is built from these facts only.
3. **It never carries the proxy's address or credentials.** A test with distinctive host, port, user name and password values finds none of them in:
   - the exception's message, attributes or cause chain;
   - the worker's frame.

**Where it is raised.** Every connect of a client tgdata builds reports it, whichever transport is used, over TCP and over the WebSocket transport:

4. **The worker:** a real `python -m tgdata.worker` `read_batch` job against a local HTTP CONNECT proxy answering `502 upstream-407` returns `ok: false` with this error:

   ```json
   {"category":"proxy_error","type":"ProxyRefusedError","proxy_type":"http","proxy_failure":"refused","proxy_status":502,"proxy_reason":"upstream-407"}
   ```
5. **Owned operations and `ephemeral_client`** raise `ProxyRefusedError`.
6. **The persistent client** (`get_client`, through `_authenticate` and `_ensure_connected`) raises `ProxyRefusedError`, not a re-wrapped `ConnectionError("Failed to …")`.
7. **The account pool's source** raises it. The pool records the attempt with outcome `proxy`, applies the transient retry delay to that account, and tries the next eligible account. When every account refuses, `PoolUnavailable` lists the `proxy` attempts.

**Each kind of answer**

8. **HTTP 407** `Proxy Authentication Required`: `refused`, status 407, reason `Proxy Authentication Required`.
9. **SOCKS5**, in two cases:
   - a refused request (reply code 2): `socks5`, `refused`, status 2, and python-socks' text;
   - a rejected user name and password: `refused`, no status, and python-socks' text.
10. **A closed proxy port:** `unreachable`, with no status and no reason.
11. **A proxy that accepts and never answers:** `timed_out`, with no status and no reason.

**Nothing else changes**

12. **The same number of attempts as before.** With `connection_retries = N`, the proxy is asked as many times as it was before this change. The hook re-raises the original error unchanged inside Telethon's loop.
13. **A non-proxy failure is never relabelled.** When the proxy accepts the tunnel and the connection fails later (Telegram silent, or the stream closing), the error stays a plain `ConnectionError`. That holds even if an earlier attempt in the same connect was refused.
14. **Direct accounts are unchanged.** For accounts without a proxy, the client's constructor arguments are byte-identical to today's (test_50 item 9's direct baseline). The proxied TCP baseline changes only by the connection class. That change is deliberate, and the baseline is updated with a note.
15. **No health verdict.** No health event or verdict comes from a refusal: no health frame in the worker, and nothing from `health.classify`.
16. **Canary.** A test asserts the Telethon internals the hook relies on, so a Telethon change fails a test instead of silently restoring the bare `ConnectionError`.
17. **Docs updated:**
    - `docs/worker.md`: the category, its fields, and that `proxy_reason` is the proxy's own text, an explicit exception to "never include raw exception messages";
    - the README's proxy section: what a refusal raises;
    - `docs/account_pool.md`: the `proxy` outcome.
18. **The full offline suite passes,** plus the new test.

## Scope Boundaries

- **No health event for a proxy refusal** (maintainer, 2026-12-01). A refusal says nothing about the Telegram account. An account's proxy status ("refusing since 01:00") belongs to the caller's record of failed reads. An account that must only ever use a proxy is the caller's business logic; `require_proxy = true` already stops such an account from connecting directly.
- **No active proxy check** (#3), and no logging or download diagnostics (#82).
- **Connections opened during a read stay as they are.** These are exported senders, which a download from another data centre opens inside the read, and Telethon's background auto-reconnect.
  - They do not pass through the client's `connect()`. Reaching them would take further Telethon internals beyond the connect path.
  - A proxy that starts refusing mid-read therefore still fails that read with a `ConnectionError`. The next read's connect reports `ProxyRefusedError`.
  - Owned clients (the worker and the pool) never auto-reconnect.
  - The boundary is stated in the docs.
- **LoginFlow keeps its fixed error code** `transport_error` for a proxy refusal. Its codes are a closed vocabulary of their own.
- **PySocks is not covered.** tgdata's `proxy` extra installs python-socks, which Telethon prefers. With only PySocks installed, a refusal stays a plain `ConnectionError`.
- **No change to retries, fallback or routing:**
  - no new retries, and no direct fallback;
  - no change to what Telethon retries;
  - the persistent client's polling still retries a `ConnectionError`, now including a `ProxyRefusedError`, at the next interval.
- **No change to persisted formats:** batches, sync and backfill state, and pool state. The pool already stores only the error's type name.
- **No version bump or release.** That is the separate release step after merge.

## Priority Level

**High (P1).** A caller in front of a proxy cannot see why its reads fail. An account whose proxy rejects its login looks healthy, and is only found by reading the proxy's own logs. The change is offline-verifiable and touches no persisted format.
