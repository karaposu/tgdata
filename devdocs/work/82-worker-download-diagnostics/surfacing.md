# Surfacing — issue #82 (triage, step T)

## User Input

Issue #82 (Worker diagnostics: health events for file downloads, opt-in logging, and — item 3, added 2026-12-12 — connection-failure location fields on the worker's error record), worktree .worktrees/82, branch feat/82-worker-download-diagnostics at 784ff5c (tgdata 0.1.9). CONTRIBUTING step T (triage): purpose = see what this work actually touches so it can be weighed light or heavy, what to watch for, and whether §5 calls traverse. Territory (explicit-bounded, artifact case; all read this session): tgdata/health.py (classify, HealthMonitor, _Call, note_rpc_error/note_answer, sleep capture), tgdata/owned_health.py (_OwnedCall, _OwnedHealthMonitor, _request_key, recovery), tgdata/connection_engine.py (_client_class mixin stack, _AnswerEvidence.__call__, _ProxyAnswerClient, _new_client), tgdata/batch_heartbeat.py and tgdata/budget_client.py (the _call seam), tgdata/batch_engine.py (download step, _file_refusal, partial_result), tgdata/batch_files.py, tgdata/worker.py (serve disables logging; manifest load_inventory), tgdata/worker_engine.py (Worker, _Collector, _frames), tgdata/worker_protocol.py (describe_error, health_event, MAX_HEALTH_EVENTS), tgdata/pool_observation.py + pool_source.py + account_pool.py (pool health buffering), tgdata/tgdata.py (_account_health_operation); docs/worker.md (health frames, errors, "Files Telegram refuses": "A marked file produces no health event"), docs/health_events.md if present, README; tests test_16 health, test_33 owned health, test_37/38/49/51 worker; Telethon 1.45.0 client/downloads.py (_DirectDownloadIter._request → client._call(sender, GetFileRequest), exported senders), client/users.py (__call__ → _call; retry/flood handling), client/telegrambaseclient.py (_create_exported_sender MTProtoSender defaults retries=5 auto_reconnect=True; sender.dc_id), network/mtprotosender.py (_recv_loop drop → _start_reconnect; owned auto_reconnect=False). Save the artifact as devdocs/work/82-worker-download-diagnostics/surfacing.md. Public repo: technical only, no vendor/account/private names, no IPs beyond loopback/documentation ranges, no absolute local paths.

---

**Mode:** artifact. **Entry point:** signal-first. **Territory:** explicit-bounded, so boundary discovery did not fire. **Prior artifact:** none.

This is the thin artifact: identifiers and tags only. Repository files carry the worktree checkout time (created 2026-12-12, all equal), recorded verbatim; it says nothing about relevance.

**Tags:**
- **core** — the change lands here, or this decides its shape;
- **sub** — touched by consequence, or a consumer of the changed surface;
- **side** — adjacent;
- **umbrella** — uncertain, included under the asymmetric-failure rule.

## Traversal Trace

| # | Region | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|---|
| 1 | SDK | Telethon `client/users.py` — `UserMethods.__call__` (delegates to `_call(self._sender, …)`) and `_call` (flood memory, wait and server-error handling, `raise_last_call_error`) | core | HIGH | the request seam beneath every request | filesystem 2026-10-03T09:09:32Z |
| 2 | SDK | Telethon `client/downloads.py` — `_DirectDownloadIter._init` (main sender, or `_borrow_exported_sender(dc_id)`), `_request` (`self._client._call(self._sender, GetFileRequest)`; one timeout retry; `FileMigrateError` → exported sender; file-reference refresh for documents) | core | HIGH | downloads skip `__call__` | filesystem 2026-10-03T09:09:32Z |
| 3 | SDK | Telethon `client/telegrambaseclient.py` — `_create_exported_sender` (`MTProtoSender(None, loggers=…)` with Telethon's defaults: `retries=5`, `auto_reconnect=True`), `_borrow_exported_sender` (`sender.dc_id = dc_id`), `session.dc_id` | core | HIGH | download connections ignore tgdata's strict options | filesystem 2026-10-03T09:09:32Z |
| 4 | SDK | Telethon `network/mtprotosender.py` — `_recv_loop` (`IOError`/`IncompleteReadError` → `_start_reconnect`), `_reconnect` (retries 0 when `auto_reconnect=False` → `_disconnect(error)` fails in-flight futures with the drop) | core | HIGH | how a drop reaches the read | filesystem 2026-10-03T09:09:32Z |
| 5 | Health | `tgdata/health.py` — `classify` (flood wait → `waiting`, request scope; 5xx and 400 → none; file-reference names excluded from `unclassified`) | core | HIGH | which file errors become events | filesystem 2026-12-12T14:38:46Z |
| 6 | Health | `tgdata/health.py` — `HealthMonitor` (`_record`, the `_waiting` ledger, `_recover`, `snapshot`, `_deliver`), `_Call` (legacy: `note_rpc_error` is a no-op), module `note_rpc_error` / `note_answer` / `capture_request_evidence` | core | HIGH | | filesystem 2026-12-12T14:38:46Z |
| 7 | Health | `tgdata/owned_health.py` — `_OwnedCall.note_rpc_error` (classify → record → event), `note_answer` (`requests` keys for recovery), `_request_key` (envelope-unwrapping name), `_OwnedHealthMonitor.observe` (an escaping error is not classified), `_recover`, `dispatch` | core | HIGH | owned events exist only from `__call__` | filesystem 2026-12-12T14:38:46Z |
| 8 | Client | `tgdata/connection_engine.py` — `_AnswerEvidence.__call__` (the only place owned evidence is captured), `_client_class` stack order (`_ProxyAnswerClient, _AnswerEvidence, JoinClientMixin, BudgetClientMixin, BatchHeartbeatMixin, _PerCallFloodThreshold, base`) | core | HIGH | where a `_call`-level hook would sit | filesystem 2026-12-12T14:38:46Z |
| 9 | Client | `tgdata/batch_heartbeat.py` — `BatchHeartbeatMixin._call`, `_ObservedSender` (wraps the sender, observes futures) | core | HIGH | precedent: observe at `_call`, wrap the sender | filesystem 2026-12-12T14:38:46Z |
| 10 | Client | `tgdata/budget_client.py` — `BudgetClientMixin._call`, `_BudgetSender`, `_WRAPPERS` | sub | HIGH | wraps the sender before the hook could see it | filesystem 2026-12-12T14:38:46Z |
| 11 | Client | `tgdata/connection_engine.py` — `_ProxyAnswer`, `_ProxyAnswerClient` (#87), `_new_client`, `_account_operation` (owned options) | sub | HIGH | the connect side of lifecycle logging | filesystem 2026-12-12T14:38:46Z |
| 12 | Reader | `tgdata/batch_engine.py` — the download step (`client.download_media` with `progress_callback`), `_file_refusal`, marks, `partial_result` | core | HIGH | per-file start / progress / end | filesystem 2026-12-12T14:38:46Z |
| 13 | Reader | `tgdata/batch_files.py` — `download_blob` (temp file, fsync, hash, publish) | sub | MEDIUM | the bytes counted locally | filesystem 2026-12-12T14:38:46Z |
| 14 | Worker | `tgdata/worker.py` — `serve` (`logging.disable(CRITICAL)` for the process; `_fatal`), `load_inventory` (manifest keys: `version worker_id read_budget accounts join_budget media_directory`) | core | HIGH | where a diagnostics switch would live | filesystem 2026-12-12T14:38:46Z |
| 15 | Worker | `tgdata/worker_engine.py` — `Worker.__init__` (one `TgData` per account, `health_callback=self._capture`), `_Collector` (`health_event`, bounded), `_read`, `_frames`, `execute` | core | HIGH | health frames per job | filesystem 2026-12-12T14:38:46Z |
| 16 | Worker | `tgdata/worker_protocol.py` — `describe_error` (non-RPC → `category` + `type` only; `request` only on `telegram_error`, #73), `health_event` (error names whitelisted), `MAX_HEALTH_EVENTS`/bytes, `_REQUEST` pattern | core | HIGH | item 3's fields land here | filesystem 2026-12-12T14:38:46Z |
| 17 | Pool | `tgdata/pool_observation.py` — `PoolMonitor` (legacy `HealthMonitor`), `ObservationBuffer` (exact event keys, bounded) | sub | HIGH | the pool already classifies an error that escapes its call | filesystem 2026-12-12T14:38:46Z |
| 18 | Pool | `tgdata/pool_source.py` — `run` → `monitor.call(...)`; `account_pool._failure` | sub | MEDIUM | | filesystem 2026-12-12T14:38:46Z |
| 19 | Facade | `tgdata/tgdata.py` — `_account_health_operation` (`isolate_call` → owned client → `observe` → `dispatch` after cleanup), legacy `@_reported` | sub | HIGH | | filesystem 2026-12-12T14:38:46Z |
| 20 | Docs | `docs/worker.md` — health frames, the error record (`request` only on `telegram_error`), ":201 — No health event: a marked file produces no health frame", ":446 — Worker CLI logging is disabled; sanitized protocol diagnostics are authoritative" | core | HIGH | two statements flip | filesystem 2026-12-12T14:38:46Z |
| 21 | Docs | `README.md` — health events and worker sections | sub | MEDIUM | | filesystem 2026-12-12T14:38:46Z |
| 22 | Docs | `docs/health_events.md` | — | HIGH | absent (confirmed) | none, null |
| 23 | Tests | `test_51_refused_files` — `events == []` for flood waits on file requests (`:323`) | core | HIGH | a pinned expectation item 1 flips | filesystem 2026-12-12T14:38:46Z |
| 24 | Tests | `test_37_worker` (health frame bounds, `describe_error` table), `test_38_worker_process` (asserts stderr is empty, `:223`), `test_49_worker_media` (download fixture with per-asset errors) | sub | HIGH | | filesystem 2026-12-12T14:38:46Z |
| 25 | Tests | `test_16_health_events`, `test_33_owned_health` (owned recovery, no double reporting) | sub | HIGH | | filesystem 2026-12-12T14:38:46Z |
| 26 | Evidence | #81's live check: a refused photo's flood wait was per file (the next file downloaded at once) | core | HIGH | a request-scope `waiting` verdict overstates it | none, null |
| 27 | Related | #78 (umbrella), #73 (request naming), #87 (`proxy_error`), #92 (fd reuse), #80 (deadline) | side | HIGH | | none, null |

## State Summary

**Territory echo:** every request tgdata's clients send, and every point where its failure becomes something reported: the owned and pool health paths, the worker's frames and error record, the process's logging. Also the SDK code between a file chunk or a connection drop and tgdata.

**Purpose echo:** weigh #82 light or heavy, name what to watch, and make the traverse call.

**Coverage map:**

| Region | Coverage | Aggregate |
|---|---|---|
| SDK | confirmed (read) | core |
| Health | confirmed (read in full) | core |
| Client stack | confirmed | core |
| Reader | confirmed | core |
| Worker | confirmed | core |
| Pool | confirmed | sub |
| Facade | scanned | sub |
| Docs | confirmed | core + sub |
| Tests | scanned (pinned expectations located) | core + sub |

**Confirmed absent:**
- persisted formats (batches, sync, backfill, pool state): diagnostics change none of them;
- budgets: health and logging cost no allowance.

**Concept names:**

| Name | Type | Provenance | Gloss |
|---|---|---|---|
| `_call` seam | structural-reference | 1, 9 | every request, with its sender |
| exported sender | vocabulary | 3 | a download connection to another data centre |
| owned evidence | structural-reference | 7, 8 | `capture_request_evidence` / `note_answer` / `note_rpc_error` |
| request-scope waiting | vocabulary | 5, 6 | the ledger keyed by request name |
| per-file flood | coined-term | 26 | a flood wait that refuses one file, not the request type |
| health frame | vocabulary | 15, 16 | the worker's per-job event frame |
| `logging.disable` | structural-reference | 14 | the worker writes no log records today |

**Recency distribution:**

| Region | Newest | Oldest | No mtime | Items |
|---|---|---|---|---|
| SDK | 2026-10-03T09:09:32Z | 2026-10-03T09:09:32Z | 0 | 4 |
| Repository | 2026-12-12T14:38:46Z | 2026-12-12T14:38:46Z | 0 | 20 |
| Evidence and related | — | — | 3 | 3 |

**Frontier flags:**
- How a diagnostics sink should coexist with `logging.disable(CRITICAL)`, and with test_38's empty-stderr assertion, is a design question, not a surfacing gap.
- Telethon's own log lines (connection attempts, reconnects) name data-centre IPs and, for a dead proxy, the proxy's address. Whether any of them may feed diagnostics is for the description.

**Workspace-populated status:** `{populated: true, populated-at: 2026-12-12, extent: every core item read in full}`.

## Telemetry

- Mode: artifact. Cycles: 4. Items: 27 (core 15, sub 10, side 1, absent 1).
- Convergence met; the overload trigger did not fire.
- Failure modes checked: missed-relevance (the test_51 and test_38 pins were found on a second pass), recency-equates-idleness, interpretive-overstep.
- items_with_mtime: 24; items_without_mtime: 3.
- **Self-assessment: FLAG.** The output is ready; the two frontier flags are design questions for the description.
