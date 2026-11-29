> Session warmed at `bea03ea` (2026-11-29) — carried from #67 earlier in this session (/arch-small-summary + /arch-intro at `784d851`); after a context compaction, the modules this change touches re-read in full at `bea03ea` (worker_protocol.py, owned_health.py, worker_engine.py; health.py's naming, classification and delivery paths; connection_engine.py's request seam; Telethon 1.45.0's request wrapping). No archaeology refresh run.

# Worker error records: name the Telegram request that raised an RPC error — issue #73

## Problem Statement

When a worker job fails with a Telegram RPC error, the failure record the consumer receives
(`worker_protocol.describe_error()`, `category: 'telegram_error'`) carries `type`, `name`, `code`
and `wait_seconds`, and nothing about which Telegram request raised it.

That matters when one failure repeats. A `read_batch` on a group can fail on every attempt with
`FLOOD_WAIT_X` (a few seconds), always from the same saved position, while other groups on the
same account read fine. One read sends several kinds of request — resolving the group, fetching
history, downloading each photo or video — and the record cannot say which one got the wait.

The worker's health frames do not fill the gap for this case either. Telethon sends every media
download through its internal `_call` directly (`telethon/client/downloads.py:89`), past the
client's `__call__`, where tgdata's owned health monitor notes RPC errors
(`connection_engine._AnswerEvidence`). So a flood wait on a download reaches the result's `error`
and never produces a health frame. A flood wait on a history fetch does produce one, naming
`messages.GetHistoryRequest`. The error record is the one place that sees every failed request.

The name is already on the error: Telethon sets `error.request`. But the worker's client is
created with updates off (`connection_engine._account_operation`, `receive_updates=False`), so
Telethon wraps every request it sends in `InvokeWithoutUpdatesRequest`
(`telethon/client/users.py:59-64`). That wrapper is what lands on `error.request`
(`telethon/network/mtprotosender.py:653`). Naming the request means unwrapping it first, or every
value would read `InvokeWithoutUpdatesRequest`.

## User Value Proposition

A consumer of the worker can see, from the failure record alone, which Telegram request failed
— for example `upload.GetFileRequest` against `messages.GetHistoryRequest`. A repeating flood
wait becomes a question with an answer ("the downloads at this position") rather than a guess.
The next decision — whether to sleep out short waits, skip a stuck item, or leave things as they
are — can then rest on evidence.

The value has the same form as the `request` field the worker's health frames already carry, so
a consumer reads one vocabulary in both places.

## Success Criteria

All verifiable offline; nothing touches Telegram or a real account.

1. **The key.** For an RPC error, `describe_error()` adds `request`: the innermost request's
   namespaced name, exactly as `owned_health._request_key` produces it — `namespace.ClassName`
   for namespaced functions (`upload.GetFileRequest`, `messages.GetHistoryRequest`), the bare
   class name for top-level functions.
2. **Unwrapping.** A `FloodWaitError` whose request is
   `InvokeWithoutUpdatesRequest(query=upload.GetFileRequest(...))` yields
   `'request': 'upload.GetFileRequest'`. Nested envelopes (for example
   `InvokeWithLayerRequest(InitConnectionRequest(...))`) unwrap to the innermost request. A bare
   request yields its own name.
3. **Omitted, never guessed.** No `request` key when `error.request` is `None`, when reading it
   raises, when the chain cannot be unwrapped (not a request object, a cycle, too deep), or when
   the name fails the key's own bound. The bound allows one optional lowercase namespace and a
   class name, each identifier-shaped and length-limited. `_NAME` itself is unchanged.
4. **Names only.** The value never carries the request's fields or content: no ids, file
   references, offsets or text.
5. **Every RPC error.** The key appears for any `RPCError` with a nameable request, not only
   flood waits (for example a `ChannelPrivateError` from `messages.GetHistoryRequest`).
6. **Nothing else moves.**
   - The existing keys (`category`, `type`, `name`, `code`, `wait_seconds`) are unchanged for RPC
     errors.
   - Records for non-RPC errors are byte-identical to before: `WorkerError`, `AuthRequiredError`,
     `AccountIdentityError`, budget errors, group errors, `ProxyConfigError` /
     `TransportConfigError`, and plain `operation_error`.
7. **Through the real worker.** A `read_batch` that fails on a history flood wait and one that
   fails on a media download flood wait, both run through `Worker.execute` with the existing
   offline fixtures and wrapped as the strict client wraps them, return result frames whose
   `error.request` is `messages.GetHistoryRequest` and `upload.GetFileRequest`. Each frame still
   encodes within `MAX_RESPONSE_BYTES`. The same projection appears in `delivery_failed`'s
   `source_error`.
8. **Docs.** `docs/worker.md`'s error-record section names `request`, its form, and when it is
   omitted, and its example result shows it.
9. **Suites.** The worker suites (test_37, test_38, test_49) and the full offline suite pass.

## Scope Boundaries

- **No change to waiting.** Clients keep `flood_sleep_threshold=0` and still raise. Whether to
  sleep out short waits is a separate decision, made after this shows which request waits.
- **No health change.** `health._request_name` (the ordinary monitor's bare form) and the owned
  monitor are untouched. That downloads produce no health event is a real gap; it belongs in its
  own issue, not here.
- **No other key**, and no change to any existing key or to `_NAME`.
- **No Telethon change.** The pin stays at exactly 1.45.0.
- **Not the release.** 0.1.6 is cut afterwards under its own tracking issue.

**Where this differs from the issue's wording:** in nothing of substance. The request as first
written asked for the bare class name (`GetFileRequest`). The maintainer chose the namespaced
form before the issue was filed, because bare names collide: `SearchRequest` exists in both
`messages` and `contacts` (tgdata calls both), and `GetMessagesRequest` in both `messages` and
`channels`. The issue already names the namespaced form, and this description follows it.

## Priority Level

**High (P1 confirmed).** A consumer has a failure that repeats on every read of two groups and
cannot see which request causes it, so the next decision about it is blocked. The change is
small and additive.
