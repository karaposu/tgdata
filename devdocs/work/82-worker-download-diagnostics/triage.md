# Triage — issue #82

**Weight:** feature-heavy

**Surfaced:** see `surfacing.md`, in this folder (27 items). These decide the shape:

- **One seam serves items 1 and 3.** Every request Telethon sends, file chunks included, goes through `UserMethods._call(sender, request)`. tgdata already hooks `_call`: `BatchHeartbeatMixin` observes it, `BudgetClientMixin` admits it. A downloaded file chunk skips `__call__`: `_DirectDownloadIter._request` calls `client._call(sender, GetFileRequest)` directly. `__call__` is the only place owned health evidence is captured (`_AnswerEvidence`), so a file request's errors and answers are invisible to owned health today.
- **Owned health versus pool health.**
  - **The worker's owned monitor** records events only from `note_rpc_error` at `__call__`. `_OwnedHealthMonitor.observe` does not classify an error that escapes the call. So a flood wait on a file never produces a worker health frame: not when it fails the read, and not when it is marked (#81).
  - **The pool's `PoolMonitor`** is a legacy monitor and classifies the error that escapes its call. A file flood wait that fails a pool read is already reported there.
- **What `classify` would turn into events:**
  - flood waits → `waiting`, request scope;
  - account verdicts → account scope;
  - unlisted 401/403/406/420 → `unclassified`.

  5xx and `TimedOutError` (the 503 `Timeout`), and every 400 including the file-reference and location errors, produce no event. So item 1 mostly means flood waits on file requests.
- **Per-file floods.** #81's live check showed a file's flood wait refusing that one file while the next downloaded at once. A `waiting` verdict for the whole `upload.GetFileRequest` type overstates it.
- **Download connections are not strict.** `_create_exported_sender` builds `MTProtoSender(None, loggers=…)` with Telethon's defaults (`retries=5`, `auto_reconnect=True`), whatever the owned client's options. The account's main connection under an owned client runs with `auto_reconnect=False`: a drop fails the in-flight request at once, with `IncompleteReadError` (`_recv_loop` → `_reconnect` → `_disconnect(error)`).
- **Logging is off by construction.** `worker.serve` calls `logging.disable(CRITICAL)`, so no log record is even created; test_38 asserts the worker's stderr is empty. Telethon's own log lines carry data-centre IPs and, for a dead proxy, python-socks' text naming the proxy's address.
- **Item 3's target.** `describe_error` gives non-RPC errors `category` + `type` only, and #73 keeps `request` to `telegram_error`. Item 3 adds location fields to the error record only.
- **Pinned expectations that flip:**
  - `docs/worker.md:201`: "a marked file produces no health frame";
  - `test_51:323`: `events == []` for flood waits on file requests;
  - `docs/worker.md:446`: "Worker CLI logging is disabled", which stays true unless the new switch is on.

**Why heavy:** four of the five §4.4 tests fail light.
- **Blast radius.** The change crosses the client's request seam, the owned health model and its recovery evidence, the worker protocol (health frames and the error record), the worker's process configuration and logging, and the reader's download step.
- **Observability.** A diagnostics feature is itself what makes failures visible. Get it wrong and it fails silently: no event, no line, or a misleading one. Worse, a log that leaked an address or a credential would leak quietly.
- **Consumers, each needing something different:**
  - the worker's relay needs health frames and error fields;
  - an operator needs a log;
  - the owned health ledger needs correct waits and recoveries;
  - the pool must not get double events;
  - library callers must see no change.
- **Reversibility.** Logs can carry sensitive data out of the process. That is the irreversible kind: a leaked line stays leaked.
- **Model contact:** light. No model reads or drives this.

**Watch for:**
1. **No double events.** A request that passes through both `__call__` and `_call` must be noted once, not twice.
2. **Recovery evidence.** If file-request errors are noted at `_call`, file-request answers must be noted there too. Otherwise an `upload.GetFileRequest` wait is never recovered by a later successful download in an owned call; it only expires by time in the snapshot.
3. **Request-scope overstatement.** A per-file flood recorded as the whole request type waiting. The description must decide how to state it.
4. **Marked refusals.** They will start producing health frames: a deliberate change to #81's documented behaviour.
5. **The pool path.** Pool reads already get an event for an escaping file flood (`PoolMonitor`). A `_call`-level hook must not add a second.
6. **The sanitisation contract for logs.** Never message text, file references, session data, credentials or proxy addresses (#82). Telethon's own records must not be forwarded raw: they can name the proxy, and they carry IPs.
7. **`logging.disable` and empty stderr.** With the switch off, the worker must stay byte-for-byte silent, as test_38 pins.
8. **Item 3's attribution.** Tag the request that was actually in flight on the connection that failed, innermost first. Never guess from a wrapped exception (#73's reason). The data centre goes by number, never an IP.
9. **Connections inside a download.** They run on exported senders that reconnect silently up to five times. Lifecycle diagnostics should show those reconnects if they can, and item 3 should say which kind of connection failed.
10. **Bounded output.** Health frames are bounded (`MAX_HEALTH_EVENTS`, bytes per event). A file-by-file flood storm must stay within those bounds and be counted in `health_dropped`. The log needs a bound or a rotation decision.

**Traverse (§5):** not needed. Each item extends a structure that exists, and the issue fixes the intent of each:
- **Item 1** reuses owned evidence, `classify` and `_request_key` at a second seam. The issue says "with the same verdicts and `request` naming as other owned-operation events".
- **Item 3** reuses #73's request naming on the error record.
- **Item 2** is a new opt-in output whose contents the issue assigns to the plan ("the plan should say exactly what is logged").

The open points (watch items 2, 3, 4, 6 and 9) are decisions the description can make and the plan can enumerate. None of them is a change in what an existing structure means.
