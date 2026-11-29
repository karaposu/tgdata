# Triage — issue #79

## User Input

Triage for issue #79 (CONTRIBUTING step T) in karaposu/tgdata, worktree /Users/ns/Desktop/projects/telegram-group-scraper/.worktrees/79, branch feat/79-worker-download-transient-errors at 0a4ec56. Territory (explicit-bounded, artifact case): the path a file chunk request takes on tgdata's strict clients and everything that observes it — tgdata/connection_engine.py (_client_class MRO, _PerCallFloodThreshold, _AnswerEvidence, _account_operation's strict options), tgdata/budget_client.py (BudgetClientMixin._call, _request_cost), tgdata/batch_heartbeat.py (BatchHeartbeatMixin._call, heartbeat_sleep), tgdata/batch_engine.py (the download step), tgdata/batch_files.py (download_blob), tgdata/pool_source.py (AccountPool's strict sources, also BatchEngine), tgdata/health.py (the Telethon sleep-log filter, WAIT_ERRORS), tgdata/worker_engine.py and tgdata/worker.py (owned operations, logging disabled), tests (test_14_flood_threshold canary, test_32 fixtures, test_37/38 worker, test_49 media, pool tests 31/39/40), docs/worker.md's download-failure contract, and Telethon 1.45.0's client/users.py _call (flood waits, server errors, request_retries, _flood_waited_requests) and client/downloads.py (_DirectDownloadIter._request: one built-in timeout retry, FileMigrate, exported senders, CDN). Purpose: decide light vs heavy (CONTRIBUTING §4.4) for #79 — let file downloads (upload.GetFileRequest chunks) on strict clients wait out short flood waits (≤ ~30 s) and retry 503-type server errors while the file keeps progressing, with every other request staying strict — and what to watch for. SAVE the artifact as /Users/ns/Desktop/projects/telegram-group-scraper/.worktrees/79/devdocs/work/79-worker-download-transient-errors/triage.md (CONTRIBUTING's triage.md: Weight, Surfaced, Why light/heavy, Watch for, the traverse call).

---

**Weight:** feature-heavy

**Surfaced:**
- **The seam:** every file chunk reaches tgdata's client class through `_call`. Telethon's `_DirectDownloadIter._request` calls `self._client._call(self._sender, GetFileRequest)`. `BudgetClientMixin` and `BatchHeartbeatMixin` already override `_call` there (`connection_engine._client_class`).
- **The strict policy:**
  - `_account_operation`'s options (`flood_sleep_threshold=0`, `request_retries=0`, `raise_last_call_error=True`);
  - `pool_source._new_client`'s identical options;
  - Telethon 1.45.0's handling under them: `users.py` `_call` and `downloads.py` `_request`.
- **The observers:** `heartbeat_sleep`, health's sleep capture (`_SleepCapture`), the owned health monitor, and the read budget's cost rule.
- **The consumers and tests:** the worker read, `AccountPool` reads, test_14, test_32/37/49 and the pool tests.
- **The contract:** `docs/worker.md`'s download-failure section.

**Why heavy:** three of the §4.4 tests fail light.
- **Consumers: two, with different needs.** The worker's owned operation and `AccountPool`'s owned sources both download media through `BatchEngine`, and both use the same strict options.
  - `pool_source.py:61-62` states a design rule: *"This owned source never permits an internal caller to relax its wait/retry policy."* #79 relaxes exactly that policy, for file requests.
  - The pool classifies waits itself, for account rotation and pauses.
  - Whether the tolerance applies to the worker only, to pool sources too, or to every client is a decision, not an implementation detail.
- **Observability: a mistake would be silent.**
  - Owned calls never record Telethon's sleeps: `_OwnedCall.accepts_ambient_reports = False` (`owned_health.py:55`).
  - The worker disables all logging while it serves (`worker.py:128-129`).
  - So a tolerance that leaked onto a non-file request (a history or resolve wait slept instead of raised) would change pacing with no event, no log and no failure.
- **Blast radius: one seam, but the seam is shared.** `_client_class` composes every client tgdata builds: ordinary, owned, pool and login clients. A `_call` mixin there sees every request of every client.

The other two tests pass: there is no model contact, and short waits on file requests are undoable, with no money or records involved. It does change how real accounts pace requests against Telegram, which is outside-world contact. That is a further reason for heavy.

**Watch for:**
1. **Scope: which requests.** Only `upload.GetFileRequest` reaches the downloads this issue is about. `_call` receives the bare request, because Telethon's `InvokeWithoutUpdatesRequest` wrap happens below it.
   - Requests a download triggers along the way stay strict: `auth.ExportAuthorization` and `ImportAuthorization` for another data centre, and `help.GetConfig`.
   - CDN requests (`GetCdnFileRequest`, `ReuploadCdnFileRequest`) are not sent: tgdata never asks for CDN files, as test_50's canary checks.
2. **Scope: which clients.** The worker, pool sources, or all clients — see "Why heavy". The ordinary `TgData` client already tolerates far more inside Telethon (60 s waits, 5 retries), so tgdata's tolerance would stack on top. To be decided at desc, with the maintainer if needed.
3. **Layering with Telethon. Counts multiply.** Under the strict options, Telethon's `_call`:
   - raises a flood wait at once;
   - on a 503-type error, sleeps 2 s and then raises the last error.

   Telethon's iterator then retries one 503 timeout itself (`downloads.py:96-110`). Its `_flood_waited_requests` pre-check raises a remembered wait locally, before sending, when more than 3 s remain. After tgdata sleeps the full wait, that check passes. Any bound tgdata sets must count what lies below it.
4. **Progress, not attempts.** Telethon's iterator keeps the chunk offset, so a retry at `_call` resumes the same chunk; nothing restarts the file. Bounds should therefore be per chunk, reset by every successful chunk, with an overall cap so a file can't wait forever. "While the file keeps progressing" means exactly this.
5. **Waiting the right way.**
   - Sleeps must use `heartbeat_sleep`, so the batch heartbeat keeps beating in 10 s slices.
   - They must stay cancellable: the worker's stop and cancellation paths, and the pool's retirement.
   - They should not hold anything that blocks cleanup.
6. **No misleading health events.** tgdata's own sleeps would be invisible: owned calls don't take ambient reports, and worker logging is off. That is acceptable here. Emitting health events for download requests is #82; don't half-build it.
7. **The read budget.** File bytes cost nothing (`budget_client.py:48`), so retries charge no allowance. Keep it that way.
8. **Tests move.**
   - test_49's default download failure is `FloodWaitError(capture=30)`. A bound of 30 s would wait it out, so the bound's edge and the existing expectations must be chosen together.
   - No test may sleep in real time; patch the wait.
   - test_14's invariants, including "lookup waits never slept", must keep passing.
9. **MRO.** Where the new override sits relative to `BudgetClientMixin._call` (which wraps the sender for costed reads) and `BatchHeartbeatMixin._call` (which observes requests) decides what a retry re-enters.
10. **Connection cuts are out of scope.** A `ConnectionError` mid-download is not a temporary answer from Telegram. It keeps failing the read as today (#80 covers reads, #81 files).
11. **Docs.** `docs/worker.md`'s download-failure contract stays true, but a failure now happens only after the tolerance runs out. Document the bounds.

**Traverse (step 0):** not needed. This adds a bounded retry policy at an existing seam (`_call`, where two mixins already sit). It creates and changes no structure, and joins no two structures. The one hard question — scope across the worker and the pool — is a decision for the desc, not something to work out from every side.

---

## Surfacing artifact

**Mode:** artifact · **Entry point:** signal-first · **Territory:** explicit-bounded · **Boundary-discovery:** not fired.

### Traversal Trace

Recency: repository files carry their last git commit date. Telethon files are the installed 1.45.0 (filesystem 2026-10-03).

| # | Region | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|---|
| 1 | client | `connection_engine._client_class` (MRO) | core | HIGH | every client; the new override's home | git 2026-11-26 |
| 2 | client | `connection_engine._account_operation` options | core | HIGH | the worker's strict policy | git 2026-11-26 |
| 3 | client | `connection_engine._PerCallFloodThreshold` | sub | HIGH | the task-scoped wait seam; useless alone at `request_retries=0` (Telethon raises after sleeping) | git 2026-11-26 |
| 4 | client | `connection_engine._AnswerEvidence` | side | HIGH | `__call__` only; downloads bypass it | git 2026-11-26 |
| 5 | client | `budget_client.BudgetClientMixin._call`, `_request_cost` | sub | HIGH | an existing `_call` override; file bytes cost 0 | git 2026-10-08 |
| 6 | client | `batch_heartbeat.BatchHeartbeatMixin._call`, `heartbeat_sleep`, `_WAIT_SLICE` | core | HIGH | an existing `_call` override; how tgdata waits | git 2026-10-15 |
| 7 | read | `batch_engine._fetch_batch` download step | sub | HIGH | `client.download_media` per message | git 2026-10-15 |
| 8 | read | `batch_files.download_blob` | side | HIGH | publishes only completed bytes | git 2026-10-05 |
| 9 | pool | `pool_source._new_client` and its "never relax" rule | core | HIGH | the second consumer; a design conflict to decide | git 2026-10-13 |
| 10 | pool | `account_pool._read` (`download_media_to`) | sub | HIGH | pool reads download media too | git 2026-10-15 |
| 11 | health | `health._SleepCapture`, `WAIT_ERRORS` | side | HIGH | sees only Telethon's own sleeps | git 2026-10-10 |
| 12 | health | `owned_health._OwnedCall.accepts_ambient_reports` | side | HIGH | owned calls never record sleeps | git 2026-10-10 |
| 13 | worker | `worker_engine.Worker._read` | sub | HIGH | the owned read path | git 2026-10-22 |
| 14 | worker | `worker.serve` logging disable | side | HIGH | waits invisible in the worker | git 2026-10-22 |
| 15 | telethon | `client/users.py` `_call` (66-135) | core | HIGH | flood, server-error and retry handling under strict options | fs 2026-10-03 |
| 16 | telethon | `client/users.py` `_flood_waited_requests` pre-check (40-57) | sub | HIGH | the local early raise | fs 2026-10-03 |
| 17 | telethon | `client/downloads.py` `_DirectDownloadIter._request` (89-110) | core | HIGH | the chunk call; one built-in timeout retry; FileMigrate; exported sender | fs 2026-10-03 |
| 18 | telethon | `client/downloads.py` CDN branch | side | MEDIUM | not reached (`cdn_supported` unset, test_50 canary) | fs 2026-10-03 |
| 19 | tests | `test_14_flood_threshold` | core | HIGH | the canary for wait handling; "lookup waits never slept" | git 2026-10-03 |
| 20 | tests | `test_32_account_operation` fixtures | sub | MEDIUM | the fake sender under the real `_call` | git 2026-10-08 |
| 21 | tests | `test_49_worker_media` (download `FloodWaitError(capture=30)`) | core | HIGH | expectations shift with the bound | git 2026-11-29 |
| 22 | tests | `test_37_worker`, `test_38_worker_process` | sub | MEDIUM | worker waits on non-file requests must still raise | git 2026-11-29 |
| 23 | tests | `test_31/39/40` pool suites | sub | MEDIUM | pool outcomes on waits | git 2026-10-13 |
| 24 | docs | `docs/worker.md` download-failure contract | sub | HIGH | stays true; document the bounds | git 2026-11-29 |

### State Summary

- **Coverage map:** client, read, pool, health, worker, telethon and docs — confirmed. Tests — confirmed for 14, 37 and 49; scanned for 31, 39 and 40.
- **Confirmed absent:**
  - no CDN download path is reachable (#18);
  - no read-budget charge exists for file bytes (#5).
- **Concept names:**
  - file request (`upload.GetFileRequest`);
  - strict policy;
  - "never relax" rule (#9);
  - per-chunk retry vs file restart (#17);
  - layered retry counts (#15, #17);
  - ambient sleep reports (#11, #12).
- **Workspace-populated:** `{populated: true, populated-at: 2026-11-29, extent: all 24 items read}`.

### Frontier

- **The scope decision (worker, pool, all clients)** is for the desc. If the maintainer keeps the pool's "never relax" rule, the tolerance attaches to the owned operation, not to `_client_class` as a whole.

### Telemetry

8 regions, 24 items: 8 core, 10 sub, 6 side, 0 umbrella. Sub-phase not fired. Convergence met. Failure modes checked: missed-relevance, territory-mis-binding, artifact under-specification, recency.

**Self-assessment: PROCEED.**
