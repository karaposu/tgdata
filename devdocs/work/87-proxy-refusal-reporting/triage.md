# Triage — issue #87

**Weight:** feature-heavy

**Surfaced:** `surfacing.md`, in this folder, lists 44 items with their tags. The ones that decide the shape:

- **Where the answer is lost.** Telethon 1.45.0 loses it, not tgdata:
  - `Connection._proxy_connect` swaps python-socks' error classes for `ConnectionError` subclasses. The proxy's answer arrives as `ConnectionErrorExtra("502 upstream-407", error_code=502)`.
  - `MTProtoSender._try_connect` catches it as an `IOError`, logs it, and returns False.
  - `_connect` then raises a new `ConnectionError('Connection to Telegram failed N time(s)')`, with no cause.

  The worker turns logging off, so not even the log line survives. A hook in tgdata must catch the answer at the proxy handshake, inside the connection object.
- **Where tgdata already sits at that point.**
  - `websocket_transport.ConnectionWebSocket` is a tgdata connection class that calls `_proxy_connect`.
  - Proxied TCP accounts use Telethon's default class: `_new_client` passes `connection=` only for `transport = websocket`.
  - test_50 item 9 pins the proxied TCP client's constructor arguments, byte for byte, to a baseline without `connection=`.
- **Connect sites that would report the new error:**
  - `_account_operation`: the worker, owned operations and group operations;
  - `pool_source._OwnedSource._verify`: the pool;
  - `ephemeral_client`;
  - `_authenticate` / `_log_in` and `_ensure_connected`: the persistent client;
  - `LoginFlow._execute`.

  The last two wrap every other error in a new `ConnectionError("Failed to …")`, so they would hide a new type unless they let it through, as they already do for `ProxyConfigError`.
- **Where a connect failure becomes an outcome today:**
  - `worker_protocol.describe_error` gives `operation_error` / `ConnectionError`.
  - `AccountPool._failure` gives `transport`, retried after `transient_retry_seconds` on another account. This holds only when the error's context is not suppressed: local I/O errors are told apart that way.
  - `LoginFlow._failure` gives `transport_error`.
  - `_polling_cannot_recover` retries a `ConnectionError`.
  - `health.classify` gives no verdict.
- **Contracts that state today's behaviour:**
  - README, proxy section: "A proxy that is down or refuses the tunnel makes the connection fail with `ConnectionError`."
  - `docs/worker.md`: the category list ("Categories include …; Treat unknown categories/types as errors"), and "never include raw exception messages".
  - `docs/account_pool.md`: the transport cooldown.
  - Tests: test_12 items 4–5, test_37's `describe_error` table, test_40's outcomes, test_50 items 7, 9 and 11.
- **Not touched:**
  - no batch, sync, backfill or pool state format. A failed connect produces no record, and the pool persists only the error's type name, whose pattern already admits any class name;
  - no budget: nothing is charged before a connection exists.

**Why heavy:** three of the five §4.4 tests fail light.
- **Blast radius.** The change crosses the client factory and its connection classes, the worker's error protocol, the pool's classification and the persistent client's wrappers. It also depends on two more Telethon internals than today: where the sender keeps its connection, and what `_try_connect` swallows.
- **Observability.** If the hook stops seeing the answer, for example after a Telethon change, everything silently falls back to today's bare `ConnectionError`. No test fails unless one checks for the new type. A canary is the only alarm.
- **Consumers.** Each needs something different from the same error:
  - the worker's relay needs a category and fields;
  - the pool needs an outcome and a delay;
  - library callers need `except ConnectionError` to keep working;
  - LoginFlow needs its fixed error codes.
- **Model contact:** light. No model reads or drives this.
- **Reversibility:** light. Nothing persisted changes, and rolling back restores the bare `ConnectionError`.

**Watch for:**
1. **Leaking the proxy's address or credentials.** python-socks' "unreachable" message names the proxy's host and port. The refusal text is the proxy's own free text, and the maintainer decided to pass it in full. Nothing else from the exception may reach a frame.
2. **A changed retry rhythm.** The hook must re-raise the original error unchanged, so `_try_connect` still retries what it retried before, the same number of times.
3. **A stale answer.** A refusal recorded on an earlier attempt must not label a later failure that happened after a successful handshake, for example Telegram not answering through a working tunnel.
4. **Which python-socks classes arrive.** Telethon patches python-socks' error classes on its first proxy connect, so an error can come from either the patched or the original classes. A refusal must be recognised in both forms.
5. **The proxied TCP baseline in test_50 item 9.** Passing a connection class for proxied TCP accounts changes it. That is a deliberate change of a pinned invariant, so the plan has to say so and update the baseline. Direct accounts must stay byte-identical.
6. **The wrappers.** `_authenticate` and `_ensure_connected` rewrap other errors as `ConnectionError("Failed to …")`. The new type must pass through, as `ProxyConfigError` does.
7. **The pool's suppressed-context rule.** If the new error is raised `from None`, the existing `ConnectionError` branch would treat it as local I/O, and the pool would stop the account. The new outcome must be decided before that branch.
8. **Connections opened inside a read.** Exported senders, used for downloads from another data centre, connect where no client-level hook runs. The plan must cover them or name them as a boundary.
9. **Health.** A proxy refusal must not become a health verdict (decided: no health event). Avoid an attribute pair that `classify` reads as an authentication reason (`reason` together with `banned`).
10. **The worker frame size.** The proxy's text is bounded by python-socks' single receive, under 64 KiB. Lone surrogates from its `surrogateescape` decoding must still encode.

**Traverse (§5):** not needed. The work builds on existing structures without changing what they are:
- the connection-class seam from #67;
- the worker's open error categories;
- the pool's outcome classification;
- the `ProxyConfigError` precedent for keeping a type through the wrappers.

The maintainer has already decided the open meaning questions (2026-12-01): the reason text in full; a category of the plan's choosing; no health event. The remaining gaps (watch items 3, 4, 7 and 8) can be closed in the description and the plan.
