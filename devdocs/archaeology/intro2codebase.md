# Architecture Introduction — `tgdata`

*Onboarding notes for a new engineer, written from the code at `0a4ec56` (tgdata 0.1.6). This is about **how the code is put together**, not what it does. Read `small_summary.md` first for the "what and why".*

---

## 1. The one-minute picture

tgdata is a Python library over **Telethon 1.45.0** (the MTProto client that actually talks to Telegram). Almost everything in it is one of four things:

1. **One client factory.** Every Telegram client tgdata opens is built in one place, `ConnectionEngine._new_client()`. It puts a fixed stack of behaviour in front of Telethon's own client (`_client_class()`).
2. **A request seam.** That stack hooks Telethon's two internal choke points: `__call__`, where every request tgdata sends goes through, and `_call`, where every request Telethon sends goes through, including file-chunk downloads. Budgets, join admission, liveness heartbeats, per-call flood thresholds and health evidence all live there as mixins.
3. **Strict immutable values.** The read results (`MessageBatch`), album posts, photo-trail views, sync state, backfill state and pool state are all frozen, canonical-JSON documents. Each is validated completely on every construction and every load, and none can be partially wrong.
4. **Progress and ownership engines** over those values. They decide when a source read may start, who owns the account while it runs, and what moves a durable cursor forward: only an explicit acknowledgment, never a read.

There are **two generations of API** in the same package:

- **Legacy facade methods.** `TgData.get_messages` → pandas DataFrames: a persistent client, lenient, sleeps through waits, logs and skips failures.
- **Owned, verified operations.** `get_message_batch`, the worker, `AccountPool`, sync and backfill: short-lived strict clients, an explicit expected account, every wait and error surfaced, plain-data results.

They share the client factory and little else. Most new code is the second kind.

---

## 2. Layers, top to bottom

```
 Consumers:  TgData (facade)     Worker (JSON-lines process)     AccountPool (multi-account)     LoginFlow / tgdata-login
                 │                     │                                   │
                 │        ProgressFacade (sync + backfill API, shared by TgData and AccountPool)
                 │                     │                                   │
 Engines:  MessageEngine  DiscoveryEngine  BatchEngine  SyncEngine  BackfillEngine   group_operations / profile / activity
                 │                     │
 Values:   MessageBatch (+ batch_files blobs)  TelegramPost  PhotoTrailView  _State (sync)  _BackfillState  pool state doc
                 │
 Accounts: ConnectionEngine ── _new_client() ── _client_class(TelegramClient)
                 │                 mixins: _AnswerEvidence → JoinClientMixin → BudgetClientMixin
                 │                         → BatchHeartbeatMixin → _PerCallFloodThreshold → TelegramClient
                 │             _account_operation(): strict, task-owned, verified client
                 │             StoredSession · proxy · transport (tcp | websocket_transport + ws_stream) · device identity
 Policy:   ReadBudget (SQLite) · JoinBudget (SQLite) · health (classify, HealthMonitor) · owned_health
```

### 2.1 Accounts and clients (`connection_engine.py`)

- **`_load_config()`** reads one INI `[Telegram]` section and refuses unusable route settings before any socket opens, raising `ProxyConfigError` or `TransportConfigError`:
  - a bad proxy URL;
  - `require_proxy` with no proxy configured;
  - an unknown `transport`.
- **`_new_client()`** is *the* door:
  - it applies the proxy, the transport (`ConnectionWebSocket` only when `transport = websocket`), the pinned device identity and an optional `StoredSession`;
  - it builds the cached mixin class, and attaches `_tgdata_read_budget` and `_tgdata_join_budget` to the instance.

  Subclasses change policy only through its keyword arguments. `pool_source._OwnedSource._new_client` forces the strict options this way.
- **Two lifetimes:**
  - **Persistent** (`get_client` / `session()`): one long-lived, authenticated primary client, with an optional round-robin pool. Used by the legacy facade.
  - **Owned** (`_account_operation(expected_account_id)`): a fresh client per operation, with `flood_sleep_threshold=0, request_retries=0, connection_retries=0, auto_reconnect=False, raise_last_call_error=True, receive_updates=False`. It is verified against the expected account (`_AccountOperation.verify_account`), bound to its opening task, and always disconnected in `finally`. It sets `client._tgdata_account_operation`, the marker other mixins look for. A failed disconnect is recorded in `_account_cleanup_failure`, and the worker stops when it sees one.
- **Login is never implicit.** `_authorization_problem` asks Telegram directly (`GetStateRequest`) instead of trusting `is_user_authorized`. A login code is requested only on a first login at a real terminal, or when explicitly allowed. `LoginFlow` (`login.py`) is a separate, checkpointed, auth-only state machine that builds clients through the same factory. Its checkpoint is bound to a hash of the route settings: proxy, identity and non-default transport.

### 2.2 The request seam (the mixins)

Each mixin overrides `__call__` or `_call` and calls `super()`. MRO order matters:

| Mixin | Hook | What it does |
|---|---|---|
| `_AnswerEvidence` | `__call__` | Notes answered requests and raw RPC errors for health (`health.note_answer`, `note_rpc_error`). Requests Telethon sends past `__call__` (exported senders, **file downloads**) are invisible here. |
| `JoinClientMixin` | `_call` | When a join budget is active, admits `JoinChannel` / `ImportChatInvite` only inside the verified operation, claiming the allowance at the send boundary. |
| `BudgetClientMixin` | `_call` + `iter_messages` | Read budget: reserves an allowance for message-read requests at Telethon's send site, settles it from the actual reply, and shortens history pages to what remains. File bytes cost 0. |
| `BatchHeartbeatMixin` | `_call` | Wraps the sender so each request and its answer beats the caller's synchronous heartbeat. Observational only. |
| `_PerCallFloodThreshold` | property + `__call__` | Makes `client(req, flood_sleep_threshold=N)` actually per-call and per-task, which Telethon itself ignores. |

The pattern in each is **"wrap the sender, not the request"**: admission happens exactly where Telethon enqueues, inside its retry loop, so a retry is a fresh attempt. This seam is where every cross-cutting policy lives. Anything about "all requests of kind X" belongs here.

### 2.3 Values (`message_batch.py` and friends)

- **`MessageBatch`** is the central data type. It is a frozen wrapper around canonical JSON: the schema `tgdata.message-batch` version 1, an envelope, and records. Its `batch_id` is the SHA-256 of the canonical payload without the id.
- **Validation is total and strict.** It runs on construction, `from_json`, and every engine that re-wraps a batch:
  - **exact keys** at every level (`_ENVELOPE_KEYS`, `_RECORD_KEYS`, `_MEDIA_KEYS`);
  - **canonical decimal-string ids**, increasing strictly after the input cursor;
  - **`next_after_id`** equal to the last record's id, or the cursor;
  - **`stop_reason`** one of `limit`, `end`, `interrupted`;
  - **the media rule:** a `blob` exists **if and only if** the mode is `download` and the media is `downloadable`, and the blob's size matches the declared size.
- **Media bytes are separate** from the batch. `batch_files.download_blob` writes to a temporary file, fsyncs, hashes, and publishes `<sha256>` by hard link, never replacing an existing file. Replay verifies existing blobs (`_verify_existing`).
- **`_interrupted_prefix(batch)`** re-labels a completed prefix as `interrupted`. It is the shared way to say "here is complete data, but it is not a source receipt".
- **Downstream values re-validate records** with the same `_validate_record`:
  - `album.TelegramPost` (album assembly);
  - `photo_trails.PhotoTrailView`;
  - the pending batch inside sync state (`sync_store._State`) and inside backfill state (`backfill_state._BackfillState`);
  - the pool's `PoolReadCapture`.

  So **the record format is a contract shared by five value types and two persisted state formats.** Anything stored by one tgdata version is reloaded and fully revalidated by the next.

### 2.4 Engines

- **`BatchEngine.fetch_batch`** is the one raw reader for all strict paths: `TgData.get_message_batch`, the worker, the pool's owned sources, and sync/backfill through whichever reader they are given.
  - **Inputs:** a "session provider" (anything with `session()`) plus an optional `_resolve_entity`.
  - **Flow:** it resolves the group, then iterates `iter_messages(min_id=cursor, reverse=True)` and builds each record. For downloadable media it runs `client.download_media` into `download_blob`. It validates each record twice (references, then the final mode) before appending.
  - **On any exception** after the chat is known, it attaches `partial_result` (the completed records, `interrupted`) and re-raises the same exception. A file that cannot be downloaded therefore fails the whole read, and the cursor in `partial_result` stops just before that message.
- **`SyncEngine`** handles one pending batch per group:
  - `prepare` replays the pending batch, or reads a new one, and publishes it with a compare-and-swap;
  - `acknowledge(batch_id)` is the only thing that moves `after_id`;
  - a read error's non-empty prefix is saved as pending before the error is re-raised.
- **`BackfillEngine`** is the same idea with a full lifecycle: admission before reading, pacing, pause/resume/cancel/abandon, and recovery after a crash. Every transition is a compare-and-swap on `_BackfillState`, which validates its invariants in the constructor.
- **`MessageEngine` and `DiscoveryEngine`** are the legacy engines over the persistent client. They return DataFrames, sleep through waits, and log and skip errors. `DiscoveryEngine` does send with `flood_sleep_threshold=0` and handles waits itself, with special rules for username resolution.
- **`group_operations`, `group_profile` and `group_activity`** are pure functions over a verified `_AccountOperation`. They validate Telegram's replies strictly (`GroupResponseError`) and attach `partial_result` on failure.

### 2.5 Consumers

- **`TgData`** (`tgdata.py`) is the facade. Legacy methods are wrapped by `@_reported`, an ambient `HealthMonitor` call. Owned operations go through `_account_health_operation`, which nests `isolate_call()`, then the `_account_operation` client, then an `_OwnedHealthMonitor.observe` call. It also composes `ProgressFacade`, the sync and backfill API.
- **`Worker`** (`worker_engine.py`, `worker.py`, `worker_protocol.py`) is a dedicated process. It reads one JSON request line at a time from stdin and writes JSON frames (health events, then one result) to raw stdout.
  - **Inventory:** one `TgData` per account, with `interactive_login=False` and the exact Telethon version checked.
  - **`read_batch`:** runs `BatchEngine` on the owned operation's client (`_BoundSession`) with a strict resolver.
  - **Errors:** become `describe_error` records. These are categorised (`telegram_error`, `configuration_error`, …), carry no exception text, and include `request` for RPC errors.
  - **On failure:** a failed read returns `partial_result` (the interrupted prefix).
  - **Logging:** is disabled for the process's lifetime.
- **`AccountPool`** is a multi-account router.
  - **Sources:** one strict `_OwnedSource` per account, each a `ConnectionEngine` subclass with forced strict options and a timeout (`PoolPolicy.attempt_timeout`).
  - **Admission:** a durable pool-state document (SQLite, compare-and-swap) records each attempt *before* reading.
  - **Classification:** `_failure()` sorts errors into `waiting`, `transport`, `no_access`, `logged_out`, … and decides whether to try the next account. A read that produced a prefix never switches account.
  - **Health:** events are buffered (`ObservationBuffer`) rather than delivered.
  - **Captures:** a caller-held `PoolReadCapture` keeps the data available even if the call is cancelled.

---

## 3. The main data flows

**A worker media read**, the path issue #81 changes:

```
stdin JSON ─ RequestDecoder ─ Job ─ Worker.execute ─ Worker._read
   └ TgData._account_health_operation(expected id)        # strict client, verified, task-owned
       └ BatchEngine(_BoundSession).fetch_batch(download_media_to=media_directory)
           ├ resolver: _resolve(operation, target) → get_entity
           ├ iter_messages(min_id, reverse)  ── BudgetClientMixin charges each page
           └ per record: _record() → _validate_record('references')
                 └ downloadable media → download_blob(writer=client.download_media)
                       └ Telethon _DirectDownloadIter → client._call(exported sender, GetFileRequest) × N chunks
                         (mixins see it; __call__/health do not)
                 → _validate_record('download') → append
   success → MessageBatch → frames(data)          failure → describe_error + partial_result (interrupted prefix)
```

**Durable daily continuation:**

```
sync_group → SyncEngine.prepare → (pending? replay + verify blobs) : read_batch(...) → _publish (CAS pending)
consumer stores batch → acknowledge_sync(batch_id) → CAS after_id = pending.next_after_id
```

Backfill has the same shape, with an admission compare-and-swap before the read and a settlement compare-and-swap after it.

**The legacy read:** `get_messages` → `MessageEngine.fetch_messages` on the persistent client → DataFrame. A failed media download is logged and the row keeps `MediaPath=None`.

---

## 4. Cross-cutting concepts worth knowing on day one

- **Health (`health.py`, `owned_health.py`):**
  - **Verdicts come only from Telegram's error names** (`_TABLE`), never from an error's category: `waiting`, `logged out`, `banned`, `restricted`, `no access`, `unclassified`.
  - **Two attribution models:**
    - *ambient* (legacy): a context-variable `_Call`, plus a logging filter that turns Telethon's silent sleeps into events;
    - *owned*: `_OwnedCall`, a fixed account, events dispatched only after cleanup, recovery only from evidence collected inside the operation.
  - **Owned calls ignore ambient reports** (`accepts_ambient_reports=False`).
- **Partial results are a protocol, not an afterthought.** `error.partial_result` is set on the original exception, which is then re-raised. Errors of local kinds set `__suppress_context__` so they never inherit a Telegram verdict through implicit exception context.
- **Ownership and task binding are everywhere:**
  - an operation's client works only from its opening task;
  - heartbeats and per-call thresholds check `asyncio.current_task()`;
  - cleanup is shielded (`_disconnect_owned`, `_await_cleanup`) so a cancellation can't abandon a half-closed client.
- **Strictness is deliberate, and Telethon's leniency is the default.** Ordinary clients keep Telethon's sleeps and retries; owned clients switch them all off. Anywhere tgdata wants tolerance on a strict path, it must build it itself, at the seam.
- **Fail closed:** no proxy fallback, no IP on the WebSocket route, no login prompt in the background, an exact SDK version for owned paths, unknown keys refused.

---

## 5. Honest notes on consistency

- **Two philosophies in one package.** The legacy facade (lenient, DataFrames, logs) and the strict owned layer (canonical values, no logs, explicit errors) coexist. They share the client factory and the health module, but expose different contracts. New features have gone into the strict layer.
- **The strict layer is consistent with itself, and dense.** Every value type re-implements the same "exact keys, canonical ids, frozen canonical JSON" pattern, with its own error class. The helpers (`_keys`, `_identifier`, `_canonical`) are partly shared from `message_batch.py` and partly duplicated (`backfill.py`, `sync_store.py`, `pool_state.py` each have their own integer and key validators).
- **The record format is load-bearing far beyond the batch.** A field change touches validation, five value types and two persisted state formats, and old states must still load. There is a schema version on the envelope (1), but no per-record version.
- **Observability of owned file downloads is thin.** Downloads skip `__call__`, so they produce no health evidence, and the worker disables logging. A stalled or refused file is visible only through the final error or the caller's timeout.
- **Several mechanisms rely on Telethon 1.45.0 internals:**
  - `_call`'s signature and its sleep log line;
  - `_DirectDownloadIter`;
  - the private iterators the budget hooks;
  - the connection class internals the WebSocket transport overrides.

  They are guarded by canary smoke tests and the exact-version check, which is why the pins don't move casually.
