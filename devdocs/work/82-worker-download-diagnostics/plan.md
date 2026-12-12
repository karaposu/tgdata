---
model: claude-opus-5-5[1m]
effort: unknown
---

# Plan — issue #82: file-request health events, an opt-in worker log, and where a connection failed

**Critic folded:** 2026-12-12 — 2 mitigations (3 steps changed, 0 added): Risk 1 robust and Risk 2 robust (`critic.md`), folded into steps 3, 7 and 9. The one-line actions of Lows 1, 3, 4 and 6 went into steps 2 and 7. Lows 2 and 5 are left as recorded: release notes, and serial reads.

## What is the task

Make a failed or hanging worker read explain itself, in three additive ways (`desc.md`):
1. **Health frames for file requests.** Flood waits, and any other health verdict, on file requests produce health frames, as they already do on history requests.
2. **An opt-in log.** Off by default, it writes tgdata's own sanitised JSON lines: jobs, connect attempts, every request, every file.
3. **Where a connection failed.** A read that fails because a connection dropped names the request in flight, its data centre and its connection.

Items 1 and 3 share one seam. Every request Telethon sends passes through `UserMethods._call(sender, request)`, and a tgdata mixin placed outermost on `_call` sees each request with its raw sender. Item 2 writes from that seam too, and from the connect hooks, the download step and the job boundary.

## Huge Hard Blockers

### Planning Blockers

None open. `plan_probe.py` (in this folder) ran in the worker's real composition: Worker → owned operation → `BatchEngine` → Telethon 1.45.0's real `_call` and download iterator, over test_37 / test_49's synthetic sender. It closed:

- **Question (P1):** Does a mixin placed outermost on `_call` see every request with its raw sender, and can it tell requests that came through `__call__` from those that did not?
  - **Why the steps can't survive it:** items 1 and 3 live there (steps 1–3).
  - **Status:** CLOSED.
    - It saw every request: `GetState`, `GetUsers`, `ResolveUsername`, `GetChannels`, `GetHistory`, and each `GetFileRequest` chunk.
    - The sender was always the raw `Wire`.
    - History requests arrived with the same object `_AnswerEvidence.__call__` received. The `GetFileRequest` chunks arrived without having passed `__call__`, so request identity separates the two.
  - **Who can close it:** closed.
- **Question (P2):** Does a connection drop under a file chunk reach the worker as the same exception object that passed through the hook?
  - **Why the steps can't survive it:** item 3 tags the object there.
  - **Status:** CLOSED. An `IncompleteReadError` set on the chunk's future passed the hook. The worker reported `{"category": "operation_error", "type": "IncompleteReadError"}`, and an attribute set in the hook was still on that same object.
  - **Who can close it:** closed.
- **Question (P3):** What is today's baseline?
  - **Status:** CLOSED. A flood wait on a file produced **no** health frame, both when it was marked under `max_refused_files` and when it failed the read. The failure's error record already names `upload.GetFileRequest` (#73).
- **Question (P4):** How is the main connection identified, and what is its data centre?
  - **Status:** CLOSED. Inside `_call`, the main connection is `client._sender`, and its data centre is `client.session.dc_id`. A download connection to another data centre is the object `_borrow_exported_sender` returns, and Telethon sets `sender.dc_id` on it (`telegrambaseclient.py:872`). It is passed to `_call` by `_DirectDownloadIter._request`. That last part is documentary; step 9 tests it through a stubbed borrowed sender.

### Execution Blockers

None. Every criterion is verified offline.

## How this implementation moves toward desired state

**Today:**
- Owned health evidence (`capture_request_evidence`, `note_answer`, `note_rpc_error`) is captured only in `_AnswerEvidence.__call__`, which file chunks never pass.
- `describe_error` keeps only `category` and `type` for a dropped connection.
- The worker disables logging, and nothing else records what happened.

**The change:**
1. **The `__call__` boundary marks its request.** It sets a context variable for the duration of the call, so the seam below knows which requests it already noted.
2. **A new `_RequestSeam` mixin goes outermost on `_call`.** For each request it:
   - notes owned evidence (capture, answer, RPC error) when the request did **not** come through `__call__` and the client is an owned operation's;
   - tags a connection-type failure with where it happened (innermost wins);
   - writes one diagnostics line when a log is active.
3. **`describe_error`** adds the tag's three fields to `operation_error`.
4. **A small `diagnostics` module** provides a sink with a fixed schema per event. The worker opens it only when its manifest names a log file, and scopes it to each job. The connect hooks (#87's), the download step and the job boundary write their lines through it.

Nothing changes what a read returns. The legacy and pool health paths are untouched: the seam's evidence step is limited to owned clients, and the pool's monitor ignores RPC notes anyway.

## High-Level Summary

| Step | Description | Expected Output |
|---|---|---|
| 1 | `_AnswerEvidence.__call__` marks its request in a context variable | the seam can tell an already-noted request from one that bypassed `__call__` |
| 2 | `_RequestSeam` (outermost `_call` mixin): owned evidence for requests that bypassed `__call__` | file-request flood waits produce one owned health event; answered file requests count as recovery evidence |
| 3 | `_RequestSeam`: tag connection-ending failures (fixed families, Telethon's included) with request, data centre and connection (innermost wins); `describe_error` reports them as a nested `failed_at` on `operation_error` | a dropped connection's error record names where it failed, without touching #73's top-level `request` |
| 4 | `tgdata/diagnostics.py`: the sink, per-event fixed schema, job scope, failure-safe writes | a sanitised JSON-lines writer, inert unless a sink is active |
| 5 | Diagnostics call sites: request lines (`_RequestSeam`), connect lines (`_ProxyAnswerClient`, `_ProxyAnswer`), file lines (`BatchEngine`) | every event type written from tgdata's own hooks |
| 6 | Worker: manifest key `diagnostics_log`, `serve()` / `Worker` argument, job start/end lines, close | the log switches on with one key; off keeps today's silence |
| 7 | `docs/worker.md` and README | criterion 13 |
| 8 | Update test_51's `events == []` for file flood waits | the one deliberate expectation change |
| 9 | New `test_53_worker_diagnostics` (offline) | criteria 1–12 checked in the real composition |
| 10 | Verify: test_53, the touched suites, then the full offline suite | criterion 14 |

---

## Step 1 — the `__call__` boundary marks its request

### Proposed changes

In `connection_engine.py`, add a module context variable:

```python
_VIA_CALL = contextvars.ContextVar('tgdata_via_call', default=None)   # the request __call__ is sending
```

`_AnswerEvidence.__call__` sets it to `request` around its `super().__call__(...)` and resets it in `finally`. Everything else in that method stays as it is.

Telethon's `UserMethods.__call__` passes the same object to `_call` (P1), so the seam tests `_VIA_CALL.get() is request`. Nested requests (for example an entity resolution inside a request) are themselves `__call__`s that set their own value, or `_call`s whose request is a different object. Either way, identity keeps them apart.

### Output

`_VIA_CALL` identifies, inside `_call`, a request that `__call__` already noted.

### Safe in nature

True. It adds a context variable that nothing reads yet; no behaviour changes.

### Peripheral concepts

Owned evidence capture before dispatch, task-local context variables (each task gets a copy of the context when it is created), `_PerCallFloodThreshold`'s identical pattern.

### Hardness Lvl

1

---

## Step 2 — `_RequestSeam`: owned evidence for requests that bypassed `__call__`

### Proposed changes

In `connection_engine.py`:

```python
class _RequestSeam:
    """Outermost on _call: every request Telethon sends passes here with its raw
    sender, including file chunks, which never pass __call__ (issue #82)."""

    async def _call(self, sender, request, ordered=False, flood_sleep_threshold=None):
        noted = _VIA_CALL.get() is request
        owned = getattr(self, '_tgdata_account_operation', None) is not None
        evidence = health.capture_request_evidence(self, request) if owned and not noted else None
        started = time.monotonic()
        try:
            result = await super()._call(sender, request, ordered=ordered,
                                         flood_sleep_threshold=flood_sleep_threshold)
        except (RPCError, MultiError) as exc:
            if owned and not noted:
                health.note_rpc_error(self, exc)
            <diagnostics line, step 5>
            raise
        except BaseException as exc:
            <tag, step 3>; <diagnostics line, step 5>
            raise
        if owned and not noted:
            health.note_answer(self, request, evidence)
        <diagnostics line, step 5>
        return result
```

- **Placement.** `_client_class` becomes `(_ProxyAnswerClient, _AnswerEvidence, _RequestSeam, JoinClientMixin, BudgetClientMixin, BatchHeartbeatMixin, _PerCallFloodThreshold, base)`. It is first among the `_call` overriders, so `sender` is the raw sender and has not yet been wrapped by `_BudgetSender` or `_ObservedSender` (P1).
- **Owned clients only.** `_tgdata_account_operation` is set by `_account_operation` after verification, so the worker and owned group operations get file-request events.
  - **Legacy `TgData` calls are untouched.** Their `_Call.note_rpc_error` is a no-op, and their answer ticks stay at `__call__`.
  - **Pool sources are untouched.** Their `PoolMonitor` uses the legacy `_Call` and already reports a file error that escapes the call.
  - Both are unchanged, as criterion 5 requires.
- **`_AnswerEvidence`'s docstring is updated.** It said requests "Telethon sends past `__call__` … count as no evidence", which is no longer true for owned clients. [Low 6]
- **One event per request.** `noted` skips every request `__call__` already noted. A history-page flood wait is still noted once, at `__call__` (criterion 2).
- **What becomes an event.** `_OwnedCall.note_rpc_error` already classifies, names the request with `_request_key(error.request)` (so `upload.GetFileRequest`), records the event and appends it to the call's events. A marked refusal is a raised RPC error at this seam before `BatchEngine` catches it, so it is noted too (criterion 1).
- **Answers, as recovery evidence.** `note_answer` adds `upload.GetFileRequest` to the call's `requests`, so `_OwnedHealthMonitor._recover` clears an older `upload.GetFileRequest` wait at the end of a later successful owned call (criterion 4).
- **Health never replaces an outcome.** Every health call is already exception-safe. The seam adds no `await` between Telethon's enqueue and the future, so request ordering and budget admission are unchanged.

### Output

In a worker read, a flood wait on a file request produces exactly one `waiting` health frame for `upload.GetFileRequest`, whether it is marked or fails the read. History requests behave as before.

### Safe in nature

False. It changes which events owned operations emit.

### Peripheral concepts

`_OwnedCall` (`capture_request_evidence`, `note_answer`, `note_rpc_error`, `valid()`), `_OwnedHealthMonitor._recover`, `classify` (5xx, `TimedOutError` and 400s give no verdict), the worker's `_Collector` bounds, the `_client_class` cache, `JoinClientMixin._call` admission (inner, unaffected).

### Hardness Lvl

3

---

## Step 3 — tag a connection failure; `describe_error` reports it

### Proposed changes

**In `_RequestSeam`'s `except BaseException as exc`:** [folded: Risk 1, robust] when `exc` belongs to one of the families a connection ends with, and carries no tag yet (the innermost wins), set the tag. The families:
- `OSError`, which includes `ConnectionError` and `TimeoutError`;
- `EOFError`, which includes `asyncio.IncompleteReadError`;
- `BufferError`, which includes Telethon's `InvalidBufferError`: the transport-level 429 flood and the 404 unknown key;
- Telethon's protocol-level classes from `telethon.errors.common`: `AuthKeyNotFound`, `SecurityError`, `InvalidChecksumError`, `TypeNotFoundError`.

These are what `MTProtoSender._disconnect(error=...)` hands an in-flight request when its connection ends (`mtprotosender.py:343-345`, `:538`, `:566`, `:942`). The tag:

```python
exc._tgdata_failed_at = (request_key, dc_id, connection)
```

- `request_key` is `owned_health._request_key(request)`.
- `connection` is `'main'` if `sender is self._sender`, else `'download'`.
- `dc_id` is `self.session.dc_id` for `main`, else `getattr(sender, 'dc_id', None)`.
- **Guarded.** It never raises: an object that refuses attributes stays untagged. `CancelledError` and other non-`Exception`s are never tagged.
- **No local error can qualify** (checked): tgdata's local errors (`ReadBudgetError`, `JoinBudgetError`, `BatchStorageError`, `BatchFormatError`, `PoolError`, `AccountIdentityError`) are `RuntimeError` / `ValueError`, not `OSError`.
- **Two tgdata errors are `OSError`s:** `ProxyRefusedError` and `AuthRequiredError`. Each has its own `describe_error` category, and the fields are added only to `operation_error`.

**In `worker_protocol.describe_error`,** after the category branches, the location goes into **one nested object, `failed_at`**. [folded: Risk 2, robust] The top-level `request` stays exclusive to `telegram_error`, as `docs/worker.md` documents (#73), and as #81's relay guidance relies on:

```python
if result['category'] == 'operation_error':
    where = _optional(lambda: error._tgdata_failed_at)
    if type(where) is tuple and len(where) == 3:
        request, dc_id, connection = where
        failed_at = {}
        if type(request) is str and _REQUEST.fullmatch(request): failed_at['request'] = request
        if type(dc_id) is int and 0 < dc_id < 1000: failed_at['dc_id'] = dc_id
        if connection in ('main', 'download'): failed_at['connection'] = connection
        if failed_at:
            result['failed_at'] = failed_at
```

The record never carries an IP: only the data-centre number. The nested shape follows the existing nested `status` on `allowance_error`.

### Output

A drop under a history page reports:

```json
{"category":"operation_error","type":"IncompleteReadError","failed_at":{"request":"messages.GetHistoryRequest","dc_id":2,"connection":"main"}}
```

A drop under a chunk on another data centre reports `"failed_at":{"request":"upload.GetFileRequest","dc_id":<n>,"connection":"download"}`. So does a transport-level flood (`InvalidBufferError`) or a lost key (`AuthKeyNotFound`). RPC, local, `proxy_error` and `authentication_required` records are unchanged.

### Safe in nature

False. It adds fields to a worker protocol record. They are optional, and callers that ignore unknown fields keep working.

### Peripheral concepts

#73's `request` rule (still only from the RPC branch for `telegram_error`), `_REQUEST` validation, `partial_result` (unchanged), `_fatal` and `delivery_failed.source_error` (they reuse `describe_error`).

### Hardness Lvl

2

---

## Step 4 — `tgdata/diagnostics.py`: the sink

### Proposed changes

A new module, importing only the standard library:

```python
_SINK = contextvars.ContextVar('tgdata_diagnostics', default=None)   # (log, job) while a job runs

class DiagnosticsLog:
    """Append-only JSON lines in one file. Opened by the worker only when its
    manifest names a path. A failed write disables the log; it never raises."""
    def __init__(self, path): ...        # open(path, 'a', encoding='ascii', newline='\n', buffering=1)
    def write(self, event, fields): ...  # validate against SCHEMA, json.dumps(ensure_ascii, compact), write
    def close(self): ...

def emit(event, **fields): ...           # no-op unless a sink is active; never raises
@contextmanager
def job_scope(log, job): ...             # sets _SINK to (log, job) for one job
```

**`SCHEMA`: one fixed set of keys per event.** Each value must be `None`, a `bool`, an `int`, or a `str` of at most 128 characters matching `[A-Za-z0-9_.:-]*`. Any other value or key drops the whole line and counts it, so a call site cannot leak free text by mistake.

| Event | Keys |
|---|---|
| `job_start` | `job`, `operation`, `account_id` |
| `job_end` | `job`, `ok`, `category`, `type`, `elapsed_ms` |
| `connect` | `job`, `outcome` (`ok` or the exception type), `proxy_failure`, `proxy_status` |
| `proxy_handshake` | `job`, `dc_id`, `outcome` (`ok`, `refused`, `unreachable`, `timed_out`, or `failed`) |
| `request` | `job`, `request`, `dc_id`, `connection`, `outcome` (`ok`, Telegram's error name, or the exception type), `wait_seconds`, `bytes`, `elapsed_ms` |
| `file` | `job`, `message_id`, `media` (`photo` / `document` / `video` / …), `declared_size`, `outcome` (`ok`, `marked`, or the exception type), `error` (Telegram's name for a mark), `bytes`, `elapsed_ms` |

Every line also has `time` (ISO 8601, UTC) and `event`.

**What a line never holds:**
- message text;
- file references or locations (only request **names**, never request fields);
- session names or keys, credentials, proxy URLs or hosts;
- `proxy_reason` (free text from the proxy);
- IPs.

The schema makes this structural rather than a convention.

### Output

A writer that is inert without a sink and cannot emit an unlisted key or a free-text value.

### Safe in nature

True. It is a new module that nothing calls yet.

### Peripheral concepts

Context variables across Telethon's background tasks (a reconnect task copies the context of the task that created it, so a borrowed sender's reconnect handshakes inherit the job's sink), JSON ASCII encoding, line buffering.

### Hardness Lvl

2

---

## Step 5 — the diagnostics call sites

### Proposed changes

Each call site is one `diagnostics.emit(...)` and costs nothing without a sink:
- **`_RequestSeam`** (step 2): one `request` line per request, with outcome, elapsed time and data centre / connection (as in step 3).
  - `bytes` is `len(result.bytes)` when the result has `bytes` (a file chunk).
  - `wait_seconds` is set for a wait error.

  A 20 MB video at 512 KiB chunks is about 40 lines. This is the bounded per-file progress the description asks for: one line per chunk, never more.
- **`_ProxyAnswerClient.connect`** (#87): one `connect` line per client connect.
  - `outcome` is `ok` or the exception type.
  - For a `ProxyRefusedError` it also carries `proxy_failure` and `proxy_status`, never the reason or the address.
- **`_ProxyAnswer._proxy_connect`** (#87): one `proxy_handshake` line per attempt, with `dc_id` from the connection's `_dc_id`. It runs for every connection a proxied account opens, including download connections and their silent reconnects.
- **`BatchEngine._fetch_batch`'s download step:** one `file` line after each downloadable attachment, giving:
  - `message_id`, `media` (the record's `kind`) and `declared_size` (the record's `size`);
  - `outcome`: `ok` with blob bytes, `marked` with Telegram's name, or the exception type when it re-raises;
  - `elapsed_ms`.

### Output

With a sink active, a worker read writes connect, handshake (proxied accounts), request and file lines.

### Safe in nature

False. It touches the connect hooks, the download step and the request seam, even though each line is a no-op without a sink.

### Peripheral concepts

#87's `_ProxyAnswer` / `_ProxyAnswerClient`, `BatchEngine`'s mark handling, Telethon `Connection._dc_id`.

### Hardness Lvl

2

---

## Step 6 — the worker's switch

### Proposed changes

- **`worker.load_inventory`:**
  - accept the optional manifest key `diagnostics_log`, resolved like `media_directory` (relative to the manifest; `must_exist=False`);
  - its parent directory must exist;
  - add `'diagnostics_log'` to `worker_protocol._FIELDS`.
- **`serve(..., diagnostics_log=None)` and `Worker(..., diagnostics_log=None)`:**
  - the `Worker` opens `DiagnosticsLog` at construction;
  - a path that cannot be opened is `WorkerError('invalid_config', field='diagnostics_log')`, a startup failure;
  - `Worker.close` closes it.
- **`Worker.execute`** wraps the job in `diagnostics.job_scope(self._diagnostics, job.request_id)` when a log is open. It writes `job_start` (job, operation, account id) and `job_end` (ok, category and type from `describe_error`, elapsed).
- **Without the key, everything is as today:** no file, `logging.disable(CRITICAL)` unchanged, stderr empty.

### Output

`{"diagnostics_log": "worker-diagnostics.log"}` in the manifest turns the log on. Without it, nothing changes (criterion 6).

### Safe in nature

False. The manifest schema and the worker's construction change.

### Peripheral concepts

`load_inventory`'s strict key set, `_path`, `WorkerError` field vocabulary, `serve`'s logging restore, test_38's empty-stderr assertion.

### Hardness Lvl

2

---

## Step 7 — docs

### Proposed changes

- **`docs/worker.md`:**
  - **Health:** file requests now produce health frames; a file's flood wait is often about that one file (#81), so `waiting` for `upload.GetFileRequest` does not mean every file must wait.
  - **The "Files Telegram refuses" section:** replace "a marked file produces no health frame" with "a marked file's refusal produces the same health frame as any flood wait".
  - **Errors:** a nested `failed_at` (`request`, `dc_id`, `connection`) on an `operation_error` caused by a connection failure. [folded: Risk 2, robust] Say which families count: network errors, end of stream, and Telethon's transport-level classes, including the 429 transport flood. [folded: Risk 1, robust] Keep the sentence that the top-level `request` appears only on `telegram_error`.
  - **An account verdict on a download connection to another data centre** is recorded as for any request. [Low 1]
  - **Diagnostics log:** keep it on local disk, because writes are synchronous [Low 3]. For accounts without a proxy, `connect` lines are per client connect, not per Telethon attempt [Low 4].
  - **A new "Diagnostics log" section:** the manifest key, the event table from step 4 with exactly its keys, what is never written, failure behaviour, no rotation, and the boundary (reconnects of direct accounts' download connections are not visible).
- **README, worker section:** one paragraph on the log and the new fields.

### Output

Criterion 13.

### Safe in nature

True.

### Peripheral concepts

#81's docs, #73's `request` paragraph, #87's `proxy_error` paragraph.

### Hardness Lvl

1

---

## Step 8 — the one expectation change

### Proposed changes

`test_51_refused_files.test_cap_reraises_the_next_refusal_with_the_marked_prefix` asserts `events == []` for two flood waits on file requests (`:323`). It changes to exactly the two `waiting` frames for `upload.GetFileRequest`, with the comment `#82: file-request flood waits now produce health frames`. Any other `events == []` that a file flood wait reaches changes the same way. Nothing else in test_51 changes.

### Output

test_51 asserts the new behaviour.

### Safe in nature

True (tests only).

### Peripheral concepts

#81's tests.

### Hardness Lvl

1

---

## Step 9 — `test_53_worker_diagnostics`

### Proposed changes

A new offline suite over test_37 / test_49's harness (Telethon's real `_call` and download iterator, real files, sockets blocked), plus one real worker process:

1. **A refused file produces a frame.** One `waiting` frame (`request: upload.GetFileRequest`, seconds, `FLOOD_WAIT_X`) for a flood wait on a file, marked or failing the read (criterion 1).
2. **Once.** A history-page flood wait gives exactly one frame (criterion 2).
3. **Same classification.** A 503 `Timeout` and a file-reference error on a file give no frame (criterion 3).
4. **Recovery.** A later job on the same worker whose download succeeds emits the `ok` recovery for `upload.GetFileRequest` (criterion 4).
5. **No change elsewhere** (criterion 5):
   - a client without `_tgdata_account_operation` notes nothing at the seam;
   - a flood of refusals stays within `MAX_HEALTH_EVENTS` and counts `health_dropped`.
6. **Drop under history.** `GetHistoryRequest` failing with `IncompleteReadError` → `failed_at: {request, dc_id, connection: main}`, and no top-level `request` (criterion 11). [folded: Risk 2, robust]
7. **Drop under a download connection.** The main connection answers the photo's first chunk with `FILE_MIGRATE_4`. That is how Telethon 1.45.0 reaches another data centre for a photo: it ignores the photo's own `dc_id`. *Implementation note, `e2080ef`.* `_borrow_exported_sender` is stubbed to return a synthetic sender with `dc_id = 4` whose chunk fails with `IncompleteReadError` → `failed_at.connection: download`, `failed_at.dc_id: 4` (criterion 11).
7b. **Telethon's own connection-ending classes** are each tagged when set on a chunk's future: `InvalidBufferError(429)`, `AuthKeyNotFound`, `SecurityError`, `InvalidChecksumError`, `TypeNotFoundError`. A canary asserts that `telethon.errors.common` still defines them with the expected bases. [folded: Risk 1, robust]
8. **Nothing else gains the fields:** an RPC error keeps only #73's fields; a mid-read `ReadBudgetExceeded`; a `ProxyRefusedError` (criterion 12).
9. **Off by default:** the real worker process without the key creates no file and leaves stderr empty (criterion 6).
10. **On:** the real worker process with `diagnostics_log` writes `job_start`, `request` (history and file chunks), `file` and `job_end` lines, each with exactly its schema keys (criteria 7–8).
11. **Never sensitive data:** none of the fixture's secret config, message text, file-reference bytes, session name or a proxy host appears in the log, and no IP does (criterion 9).
12. **A broken log never breaks a job:** a log whose writes fail leaves the job's result identical, and the worker keeps serving (criterion 10).
13. **The schema refuses leaks:** an unlisted key or a free-text value drops the line.

Also: the smoke-tests README entry.

[folded: Risk 1, robust] [folded: Risk 2, robust] — items 6, 7 and 7b above.

### Output

test_53 passes.

### Safe in nature

True.

### Peripheral concepts

test_37 `Setup` / `Wire`, test_49 `configure_media` / `file_errors`, test_38's process harness.

### Hardness Lvl

3

---

## Step 10 — verify

### Proposed changes

Run in order:
1. test_53;
2. the suites the change touches: test_16, 33, 37, 38, 49, 50, 51 and 52;
3. the full offline suite (test_12–19, 22–46, 48–53).

Small, local failures are fixed and listed. Anything else is reported.

### Output

A pass/fail report per suite.

### Safe in nature

True.

### Peripheral concepts

test_50's known intermittent failure (#92) is not this change's.

### Hardness Lvl

1

---

Not part of this plan: the version bump and release.
