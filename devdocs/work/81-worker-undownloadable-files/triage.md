# Triage — issue #81

## User Input

Triage for issue #81 (CONTRIBUTING step T) in karaposu/tgdata, worktree /Users/ns/Desktop/projects/telegram-group-scraper/.worktrees/81, branch feat/81-worker-undownloadable-files at 9231589 (code at 0a4ec56, tgdata 0.1.6). Territory (explicit-bounded, artifact case): the path a downloadable media record takes and everything that produces, validates, stores or consumes the batch format — tgdata/message_batch.py (_MEDIA_KEYS, _validate_record's blob rule, _interrupted_prefix, VERSION), tgdata/batch_engine.py (the download step, partial_result on failure), tgdata/batch_files.py (download_blob), tgdata/worker_engine.py + worker_protocol.py + worker.py (read_batch, describe_error, partial_batch), tgdata/tgdata.py (get_message_batch), tgdata/sync_engine.py + sync_store.py (persisted pending batches, _validate_batch, _verify_media), tgdata/backfill_engine.py + backfill_state.py (pending batches, _batch, _verify_media, _failure), tgdata/album.py + photo_trails.py (re-validate records via _validate_record), tgdata/account_pool.py + pool_source.py + pool_result.py (the pool's BatchEngine, _failure classification, PoolReadCapture), tgdata/health.py (classification of GetFile errors), connection_engine's strict owned client; docs/message_batch_v1.md, docs/worker.md, docs/daily_continuation.md, docs/backfill_runs.md, docs/backfill_state.md, docs/album_assembly.md, docs/photo_trails.md, docs/account_pool.md; tests test_19, test_22–30, test_31/39/40, test_37/38/49, test_42/43; Telethon 1.45.0 client/downloads.py (the errors a file download can raise). Inputs: issue #81's body and its comment https://github.com/karaposu/tgdata/issues/81#issuecomment-7261598960, umbrella #78, and #79's closing evidence (the stuck files are photos that never return a byte: repeated FLOOD_WAIT_X 3–9 s on one account over TCP, repeated 503 Timeout ~7.3 s on the other over WebSocket; neighbours on the same DC download fine). Purpose: decide light vs heavy (CONTRIBUTING §4.4) for #81 — keep a message whose file cannot be downloaded as a marked record (blob null + reason) and let the read carry on, instead of failing the read — and what to watch for, and whether §5's traverse is called (the change alters the batch data model that sync, backfill, albums, photo trails, the pool and external validators stand on). SAVE the artifact as /Users/ns/Desktop/projects/telegram-group-scraper/.worktrees/81/devdocs/work/81-worker-undownloadable-files/triage.md (CONTRIBUTING's triage.md: Weight, Surfaced, Why light/heavy, Watch for, the traverse call). Public repo: technical only — no group, account, vendor or private project names, no IPs or local paths outside the repo.

---

**Weight:** feature-heavy

**Surfaced:**
- **The rule this changes:** in `download` mode, a downloadable attachment must have a blob. `message_batch._validate_record` enforces it as `(blob is not None) != required` → `BatchFormatError` (`:144-147`). `_MEDIA_KEYS` admits exactly seven keys (`:32`). `batch_id` hashes the whole payload, media included.
- **The producer:**
  - `batch_engine._fetch_batch` downloads each downloadable attachment in turn (`download_blob` around `client.download_media`, `:230-236`);
  - any exception ends the read with an `interrupted` prefix in `partial_result` (`:246-251`);
  - `_media` / `_photo_size` already give photos a declared size.
- **Everything that re-validates a record with the same rule:**
  - `MessageBatch` itself, and so every external `from_json`;
  - `album.TelegramPost`, and `photo_trails.PhotoTrailView` through it;
  - the persisted pending batch in sync state (`sync_store._decode`, `_validate_batch`) and in backfill state (`backfill_state._record`);
  - `backfill_engine._batch`;
  - the worker's `partial_batch`.
- **Media replay:** `sync_engine._verify_media` and `backfill_engine._verify_media` already skip records whose blob is null.
- **Failure classifiers:**
  - `AccountPool._failure` (no failover once a prefix exists);
  - `backfill_engine._failure` (`source` / `media` / `budget`);
  - `worker_protocol.describe_error`;
  - `health.classify`: `FLOOD_WAIT_X` → waiting; a 503 → not a health signal; file-reference errors excluded.
- **What Telethon can raise from a download** (`client/downloads.py:89-138`):
  - a flood wait raised at once on the strict client;
  - a 503 `TimedOutError`, after one built-in retry;
  - `FileMigrateError`, handled internally;
  - a file-reference expiry, refreshed for documents only and raised for photos;
  - transport errors, and authorization errors on the exported sender.
- **The contracts that state today's rule:**
  - `docs/message_batch_v1.md`: "each downloadable attachment must have a complete blob"; the cursor "does not pass the failed record";
  - `docs/worker.md`: `next_after_id` "never advances past the failed attachment";
  - `docs/daily_continuation.md`: tgdata "never downgrades it to references";
  - `docs/album_assembly.md`: incompatible observations refuse.
- **A precedent:** the legacy layer already keeps a message whose file fails. `MessageEngine._process_message` logs the failure and leaves `MediaPath` null.

**Why heavy:** four of the five §4.4 tests fail light. Only model contact is light.
- **Blast radius.** One record format underlies:
  - the batch, album posts and photo-trail views;
  - the persisted sync and backfill states;
  - the pool's capture and the worker's wire;
  - every consumer that validates batches with `MessageBatch`.

  Changing what a media record may hold crosses all of them.
- **Observability.** The failure is silent by construction: a skipped file looks like a successful read.
  - A caller that checks only `ok` or `stop_reason` never notices.
  - Owned downloads produce no health events, and the worker disables logging.
  - So the mark itself is the only trace.
- **Consumers.** At least six, with different needs:
  - the worker's relay wants progress;
  - sync and backfill want exact, verified replay;
  - album assembly wants member observations that never change;
  - the pool wants classification;
  - photo trails count photos;
  - external validators want strict v1.
- **Reversibility.** It touches records:
  - **The cursor moves for good.** Acknowledging a batch with a marked record moves a durable cursor past that message, and the file is never fetched again unless re-fetch exists.
  - **Older tgdata can't read the new states.** A sync or backfill state holding a pending batch in the new shape can't be loaded by an older tgdata.
  - **Consumers must upgrade in order.** Old validators reject the new record, so consumers must upgrade before any producer emits one.

**Watch for:**
1. **Telling the file from the account and from the connection.**
   - **The same errors mean different things.** A `FLOOD_WAIT_X` or 503 `Timeout` on `upload.GetFileRequest` is the observed stuck-file signature, but the same errors can mean real pacing or a busy data centre.
   - **Both signatures are needed.** One account showed only flood waits, the other only timeouts, so a rule keyed on one error type catches half the cases.
   - **Skipping on real pacing drops healthy files.**
   - **These must still fail the read:**
     - account-level verdicts (logged out, banned, restricted);
     - waits on non-file requests;
     - connection cuts.
2. **The format and its version.** Any of these changes v1:
   - a null blob for a downloadable attachment in `download` mode;
   - a new media key;
   - a new reason vocabulary.

   Pending batches persisted in sync and backfill state are reloaded and fully validated on every load, so rolling tgdata back while a marked batch is pending breaks that state. Old external validators reject new records: the upgrade order (consumers first) has to be designed, not assumed.
3. **Album assembly's conflict refusal.**
   - **Refusal is total.** `assemble_albums` refuses the whole batch when a member's new observation differs from its saved one ("conflicting observations of a member").
   - **A later download collides with it.** A member first saved without its file and later observed with a blob would be refused.
   - The re-fetch decision collides with this directly.
4. **Cursor semantics are the point, and they are written everywhere.**
   - Today the cursor never passes a failed file. Every document and test that states this flips meaning (test_19 `test_missing_and_truncated_media`, test_49 `test_download_failure_*`, both docs above).
   - Interrupted-prefix semantics (`_interrupted_prefix`) must stay distinct from a marked record: a mark is complete data, not an interruption.
5. **Scope.**
   - **Who marks?** The worker only, or `BatchEngine` for every strict path (`get_message_batch`, the pool, sync, backfill)?
   - **Opt-in or default?** Making it the default silently changes what `download` mode means for every existing caller.
6. **Time.**
   - **Today a stuck file fails fast** (36–147 s in #79's runs). A skip rule must not multiply that per file.
   - **The pool already caps an attempt** at `PoolPolicy.attempt_timeout` (30 s by default).
   - **#80's deadline** will bound the whole read.
7. **Local failures stay failures.** These must not become marks:
   - `BatchStorageError` (a corrupt existing blob, a write failure);
   - `OSError`;
   - `ReadBudgetExceeded` (a document's reference refresh spends message allowance).

   A downloaded size that differs from the declared size is ambiguous: is it the file's fault or ours?
8. **No partial bytes.** A file that fails mid-download leaves no published blob (`download_blob` removes its temporary file), and a mark must never reference partial bytes.
9. **The reason is the only diagnostic.** Downloads bypass `__call__`, so a marked file produces no health event. The reason vocabulary must be bounded and carry no exception text, like `describe_error`. #82 overlaps.
10. **Re-fetch.**
    - **What a record already keeps:** the chat id, message id and media id, but deliberately not the file reference.
    - **What exists to fetch with:** a one-file fetch exists only in the legacy layer (`download_media_by_id`, on the persistent client).
    - **Whether skipped files are ever fetched again** is the maintainer's decision at step 1.
11. **Pool failover.** Today a file error after a prefix stops without trying another account. #79 showed the same photo fails on both accounts. Do not add failover as a side effect.
12. **The size cap (`too_large`).**
    - **Documents and videos** declare their size before download, so a cap can skip them without downloading.
    - **Photos** are small, so the cap never catches the observed stuck files.
    - **The declared-size check** must keep its meaning (`download_blob(expected_size=...)`).

**Traverse (step 0):** called. The work meets three of §5's four triggers:
- **It changes a structure that later work stands on.** The batch record format is a data model under five value types, two persisted state formats, the worker's wire and consumers' validators.
- **It connects two structures delicately.** The strict client's error semantics, where every wait and error surfaces, meet the batch's completeness rule, a blob for every downloadable file.
- **It adapts to a changed understanding.** #79's experiment showed the failing files are photos that never return a byte, not transient failures, and the issue body was written before that.

The traverse goal: a decided meaning and shape for "a downloadable file the read could not fetch":
- the record shape and the version;
- who marks, and when a file counts as stuck;
- what still fails the read;
- re-fetch and album conflicts;
- the consumer upgrade order;

from which `desc.md` and `plan.md` can be written.

---

## Surfacing artifact

**Mode:** artifact · **Entry point:** signal-first · **Territory:** explicit-bounded · **Boundary-discovery:** not fired.

### Traversal Trace

Recency: repository files carry their last git commit date. The Telethon file is the installed 1.45.0 (filesystem 2026-10-03). Issue inputs have no file.

| # | Region | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|---|
| 1 | format | `message_batch._validate_record` blob rule, `_MEDIA_KEYS` | core | HIGH | the rule the change breaks | git 2026-10-13 |
| 2 | format | `message_batch` `VERSION`, `_validate_document`, `_payload_digest` | core | HIGH | identity covers media; one envelope version, no per-record version | git 2026-10-13 |
| 3 | format | `message_batch._interrupted_prefix` | sub | HIGH | interruption ≠ marked record | git 2026-10-13 |
| 4 | format | `docs/message_batch_v1.md` media/blob and failure sections | core | HIGH | states blob-iff and "cursor does not pass the failed record" | git 2026-10-07 |
| 5 | producer | `batch_engine._fetch_batch` download step and `partial_result` | core | HIGH | where a mark would be made | git 2026-10-15 |
| 6 | producer | `batch_engine._media`, `_photo_size` | sub | HIGH | declared sizes, photos included | git 2026-10-15 |
| 7 | producer | `batch_files.download_blob` | sub | HIGH | size check, temp cleanup, no partial publish | git 2026-10-05 |
| 8 | producer | `TgData.get_message_batch` | sub | HIGH | public strict reader on the persistent client | git 2026-10-16 |
| 9 | producer | `message_engine._process_message` | side | HIGH | legacy precedent: logs and keeps the row | git 2026-10-15 |
| 10 | worker | `worker_engine.Worker._read` | core | HIGH | the consumer that needs this | git 2026-10-22 |
| 11 | worker | `worker_protocol.describe_error`, `partial_batch`, `_REQUEST` | sub | HIGH | sanitised error vocabulary to mirror | git 2026-11-29 |
| 12 | worker | `worker.serve` logging disabled | side | HIGH | the mark is the only trace | git 2026-10-22 |
| 13 | worker | `docs/worker.md` download-failure section | core | HIGH | "never advances past the failed attachment" | git 2026-11-29 |
| 14 | progress | `sync_store._decode`, `_validate_batch` | core | HIGH | persisted pending batch, fully revalidated on load | git 2026-10-07 |
| 15 | progress | `sync_engine._verify_media`, `_publish` | sub | HIGH | skips null blobs already | git 2026-10-15 |
| 16 | progress | `backfill_state._record` pending | core | HIGH | second persisted format | git 2026-10-07 |
| 17 | progress | `backfill_engine._batch`, `_verify_media`, `_failure` | sub | HIGH | failure categories, replay checks | git 2026-10-15 |
| 18 | progress | `docs/daily_continuation.md`, `docs/backfill_runs.md`, `docs/backfill_state.md` | sub | HIGH | "never downgrades to references"; replay contract | git 2026-10-07…13 |
| 19 | values | `album._validate`, `assemble_albums` conflict refusal | core | HIGH | marked then downloaded = conflict | git 2026-10-14 |
| 20 | values | `photo_trails._relation` (photo followers), `PhotoTrailView` | sub | MEDIUM | revalidates posts; counts photo kinds | git 2026-10-15 |
| 21 | values | `docs/album_assembly.md`, `docs/photo_trails.md` | sub | MEDIUM | incompatible observations refuse | git 2026-10-14…15 |
| 22 | pool | `account_pool._failure`, `_read` | sub | HIGH | classification; no failover after a prefix | git 2026-10-15 |
| 23 | pool | `pool_source._OwnedSource` (strict client, `attempt_timeout`, retained prefix) | sub | HIGH | second strict reader of media | git 2026-10-13 |
| 24 | pool | `pool_result.PoolReadCapture` | side | MEDIUM | holds records as they complete | git 2026-10-13 |
| 25 | pool | `docs/account_pool.md` | side | MEDIUM | "unfinished next download is excluded" | git 2026-10-13 |
| 26 | health | `health.classify` (waits, 5xx, file-reference names) | sub | HIGH | which file errors are health signals | git 2026-10-10 |
| 27 | client | `connection_engine._account_operation` options; `_AnswerEvidence` bypassed by downloads | sub | HIGH | strict surfacing; no health for files | git 2026-11-26 |
| 28 | telethon | `client/downloads.py` `_DirectDownloadIter._request` | core | HIGH | the full error surface of a file download | fs 2026-10-03 |
| 29 | tests | `test_19_message_batches` (null blob rejected; missing/truncated media; prefixes) | core | HIGH | pins the old rule | git 2026-10-05 |
| 30 | tests | `test_49_worker_media` (download failure keeps prefix; names request) | core | HIGH | pins the old worker contract | git 2026-11-29 |
| 31 | tests | `test_22`–`test_30` sync/backfill suites with media | sub | MEDIUM | replay and persisted pending | git 2026-10-07…11 |
| 32 | tests | `test_31`, `test_39`, `test_40` pool suites | sub | MEDIUM | pool outcomes with media | git 2026-10-13 |
| 33 | tests | `test_42`, `test_43` album and trail suites | sub | MEDIUM | conflict and revalidation | git 2026-11-29 |
| 34 | tests | `test_37`, `test_38` worker suites | side | MEDIUM | wire envelope unaffected | git 2026-11-29 / 2026-10-12 |
| 35 | inputs | issue #81 body and comment; #79 closing evidence; #78 | core | HIGH | the request and the observed signature | none |
| 36 | inputs | consumers' own batch validators (outside this repository) | umbrella | LOW | upgrade order; not traversable here | none |

### State Summary

- **Coverage map:** format, producer, worker, progress, values, pool, health, client and telethon are confirmed. Tests are confirmed for 19 and 49, and scanned for the rest. Inputs are confirmed for #81 and #79. The external validators are unknown.
- **Confirmed absent:**
  - no per-record version or extension field exists in v1;
  - the strict layer has no concept of a kept-but-unfetched file;
  - no one-file fetch exists on the strict path; `download_media_by_id` is legacy and persistent-client only;
  - no health event or log line exists for an owned file download.
- **Concept names:**
  - blob rule (#1);
  - marked record (#35);
  - stuck-file signature (#35, #28);
  - file vs account vs connection (#26, #28);
  - cursor passes the message (#4, #13);
  - persisted pending batch (#14, #16);
  - conflicting observation (#19);
  - rollback path (#14, #16);
  - consumer upgrade order (#2, #36);
  - re-fetch (#35);
  - size cap (#6, #7).
- **Workspace-populated:** `{populated: true, populated-at: 2026-11-29, extent: all source modules read in full at step W; docs and tests above read or scanned}`.

### Frontier

- **Consumers' validators** live outside this repository, so their upgrade path is a question for the maintainer and the consumers.
- **Is a file flood wait ever ordinary pacing?** Whether a `FLOOD_WAIT_X` on `upload.GetFileRequest` is ever pacing that clears, rather than a file Telegram won't serve, can't be settled offline. #79's data shows only the second.
- **Re-fetch** — whether skipped files are fetched again, and by what — is the maintainer's decision, already named in the issue.

### Telemetry

11 regions, 36 items: 13 core, 17 sub, 5 side, 1 umbrella. Sub-phase not fired. Convergence met. Failure modes checked: missed-relevance, territory-mis-binding, artifact under-specification, recency. Items with a recency value: 34 (33 git, 1 filesystem); without: 2 (#35, #36).

**Self-assessment: PROCEED.**
