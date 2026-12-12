> Session warmed by other means at `784ff5c` (2026-12-12) — the same session that did #87 (its reads of connection_engine, websocket_transport, account_operation, owned_health, worker_protocol, worker, worker_engine, pool_source, account_pool, pool_state still in context); for #82 it read in full health.py, batch_engine.py, batch_heartbeat.py, budget_client.py, pool_observation.py, and Telethon 1.45.0's client/users.py (__call__/_call), client/downloads.py (_DirectDownloadIter), telegrambaseclient exported senders and mtprotosender's receive/reconnect loop. No archaeology refresh was run.

# #82 — Worker diagnostics: file-request health events, an opt-in log, and where a connection failed

Inputs: #82's body (items 1–3; item 3 added 2026-12-12 with its comment), plus `triage.md` and `surfacing.md` in this folder.

## Where this refines the issue body

The body states the three requests and stands. This description settles what it left open:
- **Where item 1's events come from, and what they mean.**
  - They are noted at the client's request seam (`_call`), which file chunks pass through, exactly once per request.
  - Their verdicts are the same as for every other request, as the body asks. In practice that means flood waits on `upload.GetFileRequest`.
  - It says plainly that a file's flood wait is often about that one file.
  - It says that marked refusals (#81) now produce a health frame.
- **How item 2 is switched on, and what it may write.** An optional worker-manifest key names a log file. tgdata writes the lines itself, from its own hooks. Telethon's and the standard library's log records are never forwarded.
- **What item 3's fields are:** a nested `failed_at` (`request`, `dc_id`, `connection`), which appears only on connection failures.

## Problem Statement

When a worker read fails or hangs, the caller cannot tell what happened.
- **Flood waits on files are invisible.** A file chunk is requested through Telethon's internal `_call`, which skips the client's `__call__`. `__call__` is where the worker's owned health monitor notes Telegram's errors and answers. So a flood wait on a file never produces a health frame, whether it fails the read or is kept as a mark (#81). The same wait on a history page does.
- **A hang leaves no trace.** `worker.serve` disables all logging for the process. A 14-minute hang leaves nothing behind, so a stalled download, a dropped connection and a slow read look the same afterwards.
- **A dropped connection is reported as a type name only.** The error record says `{"category": "operation_error", "type": "IncompleteReadError"}`. It does not say which request was in flight, on which data centre, or over which connection: the account's main connection, or a download connection to another data centre. Only tgdata can see that. Every request Telethon sends passes through tgdata's `_call` layer together with the connection carrying it.
- **Download connections behave differently.** Telethon builds them with its own defaults (`retries=5`, `auto_reconnect=True`), whatever the worker's strict options. A drop there can be retried silently before anything is reported.

## User Value Proposition

- **A relay sees flood waits on files** as health frames, with the same verdict and `request` naming as every other wait. It can tell "files are being refused" from "history is being refused".
- **An operator can switch on a log** and read afterwards what the worker did. The log shows each connection attempt, each request with its outcome and duration, and each file's progress. It never shows message text, file references, session data, credentials, proxy addresses or IPs. With the switch off, the worker is exactly as silent as today.
- **A failed read caused by a dropped connection names its failure:** which request (history or file), on which data centre (by number), over which connection (main or download).
- **Library callers and the pool see no change.**

## Success Criteria

All are verified **offline, in the real composition**: Telethon 1.45.0's real `_call` and download iterator over the existing synthetic sender (test_37 / test_49), real files, and the real worker process for the stderr and log-file checks. Nothing contacts Telegram.

**Item 1: health events for file requests**
1. **A refused file produces a waiting frame.** When a worker read gets a flood wait on a file request, the job emits a health frame with verdict `waiting`, scope `request`, `request` `upload.GetFileRequest`, and Telegram's wait seconds and error name. This holds whether the wait fails the read or is kept as a mark under `max_refused_files`. The latter changes #81's documented "a marked file produces no health frame", and test_51's `events == []` expectation is updated with it.
2. **Exactly once.** A request that passes through both `__call__` and `_call` produces one event, not two. A history-page flood wait produces the same single frame as today.
3. **Same classification as everything else.** Errors `classify` gives no verdict stay non-events: a 503 `Timeout`, 5xx, and the 400 file-reference and location errors.
4. **Recovery evidence.** Answered file requests count as answered: a later successful download in an owned call recovers an earlier `upload.GetFileRequest` wait, by the existing recovery rule.
5. **No change elsewhere.**
   - The pool emits no second event for a file error its monitor already reports.
   - Legacy `TgData` calls behave as before.
   - The health-frame bounds (`MAX_HEALTH_EVENTS`, bytes per event) and `health_dropped` hold under a flood of file refusals.

**Item 2: the opt-in diagnostics log**

6. **Off by default.** With no switch, the worker writes nothing anywhere but its protocol frames: logging stays disabled, and stderr is empty, as test_38 pins.
7. **On with one manifest key.** An optional manifest key names a log file, relative to the manifest like other paths. `serve()` and `Worker` take the matching argument. The file is opened for appending.
8. **JSON lines with fixed keys, written by tgdata's own hooks.** Each line has a time, an event name and only that event's fixed fields. The events are:
   - job start and job end (request id, operation, account id, outcome category and type);
   - each client connect and its outcome, and for an account with a proxy each handshake attempt, including #87's proxy facts but never the proxy's address;
   - each request through the `_call` seam: request name, data-centre number, `main` or `download` connection, outcome (`ok`, Telegram's error name, or the exception type), elapsed milliseconds;
   - each file: message id, media kind, declared size, bytes received at a bounded rate, and completion, failure or mark.
9. **Never sensitive data.** A test with distinctive message text, file references, session name, credentials and proxy host finds none of them in the log, nor any IP.
10. **A broken log never breaks a job.** If writing fails, the job's result is unchanged and the worker keeps serving.

**Item 3: where a connection failure happened**

11. **The error names where it failed.** When a read fails because a connection dropped or failed under a request (a non-RPC, non-local error raised through the `_call` seam), its `operation_error` record adds one nested object, `failed_at`. *(Revised by the critic, Risk 2: a nested object keeps #73's top-level `request` exclusive to `telegram_error`.)* It holds:
    - `request`: the innermost request in flight, e.g. `messages.GetHistoryRequest` or `upload.GetFileRequest`;
    - `dc_id`: the data-centre number;
    - `connection`: `main` or `download`.

    The failures this covers include network errors, end of stream, and Telethon's transport-level failures (including the transport flood).

    This is checked for a drop under a history page and under a file chunk on another data centre.
12. **Nothing else gains these fields.**
    - Other errors are unchanged: tgdata's local errors (budget, storage, format), RPC errors (which keep #73's `request`) and #87's `proxy_error`.
    - `partial_result` and the other fields are unchanged.
    - The data centre appears by number only.

**All items**

13. **Docs updated:**
    - `docs/worker.md`: health frames for file requests; the per-file note; the marked-refusal change; the log switch and exactly what it writes; the new error fields;
    - README: the worker section.
14. **The full offline suite passes,** with only the planned expectation changes (test_51's `events`).

## Scope Boundaries

- **No change to what a read returns:** batches, `partial_result`, marks, cursors.
- **No new health verdicts or scopes.** A file's flood wait is reported as `waiting` for `upload.GetFileRequest`, the same as any request. A per-file scope is not introduced.
- **No change to legacy `TgData` health, the pool's monitor, or library exceptions.** Item 3's fields are the worker's error record only.
- **Item 2 forwards no log records,** neither Telethon's nor the standard library's. It does not enable logging for the process. It does not rotate or cap the file. [ASSUMPTION] Rotation is the operator's concern (logrotate or similar); a long-running worker's log grows.
- **Not visible in the log:** reconnects that Telethon's download connections make on their own, for accounts **without** a proxy. tgdata has no hook in that path; for proxied accounts, #87's handshake hook sees every attempt.
- **No retry, pacing or timeout changes:** #79 and #80. No change to proxy reporting: #87.
- **No version bump or release.** That is a separate step.

## Priority Level

**Medium (P2, the issue's).** Without it, the next stuck or failed read is again undiagnosable. It changes no data, and every part is opt-in or additive.
