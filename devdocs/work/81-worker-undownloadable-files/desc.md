> Session warmed at `0a4ec56` (2026-11-29) — was cold (resumed from a compacted context): /arch-small-summary + /arch-intro rewritten at `0a4ec56` (`9231589`), every module under tgdata/ read in full; for this change also read docs/message_batch_v1.md, docs/worker.md, the consumer docs, the batch/worker/album/sync tests, and Telethon 1.45.0's client/users.py and client/downloads.py.

# Worker reads: keep a message whose file Telegram refuses, marked, instead of failing the read — issue #81

Part of #78. Written from `traverse/finding.md` (step 0) and `triage.md` (step T) on this branch.

## Problem Statement

**What happens today.** A worker `read_batch` with `download_media: true` reads through `BatchEngine` on the worker's strict owned client (`flood_sleep_threshold=0`, `request_retries=0`, `raise_last_call_error=True`, `receive_updates=False`).
- **One failed file ends the whole read.** If any downloadable attachment fails, the original exception is raised, with the completed prefix in `partial_result`.
- **The read can never get past it.** That prefix's cursor stops just before the failed message (`docs/worker.md`: "Its `next_after_id` never advances past the failed attachment"). The next read starts at the same message and fails the same way.
- **The format forbids keeping the message without its file.** `message_batch._validate_record` requires a blob for every downloadable attachment in `download` mode (`:144-147`).

**What is actually blocking the two stuck groups.** #79's experiment found it ([evidence](https://github.com/karaposu/tgdata/issues/79#issuecomment-7261590440)). In each group the blocking file is a photo that Telegram refuses, and it never returns a byte:
- on one account, repeated `FLOOD_WAIT_X` answers of 3–9 s on its first chunk;
- on the other, repeated 503 `Timeout` answers after about 7.3 s each.

The same photo fails on both accounts and over both transports, while neighbouring files on the same data centre download fine. Waiting and retrying does not help; the reads failed 42 times over four weeks.

**Where this contradicts the issue body.** It was written before #79 closed:
1. **"Even with download tolerance (#78 item 1)":** there is no tolerance. #79 is closed as not planned, and the strict client still surfaces the first wait or error on a file.
2. **"Give up a file … after no new bytes for about 60 s after waiting and retrying":** nothing waits or retries. Instead, a file is kept with a mark when Telegram itself refuses that file's own request, and the caller caps how many such files one read may keep.
3. **"Still fail the read on a wait longer than the tolerance bound":** there is no bound. What still fails the read is decided by *who answered about what* (Scope Boundaries below). Telegram's premium download-speed limit and account verdicts fail the read; a plain flood wait on the file's own request marks it.
4. **"`blob: null` and a reason":** decided as one new media key, present only when the file was not obtained: `not_downloaded: {"reason": "refused", "error": <Telegram's error name or null>}`. The request name is not kept, because it is always `upload.GetFileRequest`.
5. **The version bump:** kept, but refined. Only a batch that actually holds a mark is written as version 2. Every other batch stays byte-identical version 1, so nothing already saved or validated changes.
6. **The size cap (`too_large`):** deferred (Scope Boundaries).
7. **The re-fetch decision:** no re-fetch API. A one-message read is documented as the re-fetch.
8. **"Worker reads" scope:** confirmed as the worker's `read_batch` only. `TgData.get_message_batch` cannot support marking. It reads through Telethon's ordinary client (`request_retries=5`, `flood_sleep_threshold=60`, `raise_last_call_error=False`), which turns a refused file into a plain `ValueError('Request was unsuccessful …')`, not Telegram's error.

## User Value Proposition

- **The stuck groups move again.** A relay that opts in gets its two groups moving: the refused photo's message is kept with a mark, and the read carries on to the following messages.
- **Nothing is lost silently.** Every message's text and metadata is kept, and every downloadable file is accounted for: either its blob, or a mark naming Telegram's refusal. Today, one refused photo loses every message after it.
- **Nothing changes for anyone who doesn't ask.** A caller that never passes the new parameter gets byte-identical replies. Existing saved batches, persisted sync and backfill state, album posts and photo-trail views keep their exact bytes and identities.
- **Old consumers fail clearly.** A consumer still on 0.1.6 refuses a batch holding a mark with an explicit "unsupported message-batch schema or version" error, not a corruption-looking one.
- **"Stuck" stays the caller's call.** The caller decides when a file counts as stuck: keep the option on with a small cap, or switch it on only for a position that has failed repeatedly. tgdata stays stateless and strict by default.

## Success Criteria

All are verified offline in the real composition: Telethon 1.45.0's own `_call` and download iterator over the existing fake sender, with real files. The exception is criterion 15.

1. **Unmarked identity.** Any batch holding no mark has the same canonical JSON and `batch_id` as today's code produces (a golden test computed from 0.1.6 code).
2. **The refined rule.**
   - **Accepted:** in download mode, a downloadable record with exactly one of `blob` or `not_downloaded`.
   - **Refused:** both; neither; a mark in references mode; a mark on non-downloadable media; extra or missing mark keys; an unknown `reason`; a malformed `error`.
   - **Still refused:** today's "`blob` set to null" mutation of a downloadable record.
3. **Version only when used.**
   - A batch holding at least one mark is version 2, and the version is derived from content, so `partial_result` prefixes get it too.
   - A version-2 document without a mark, and a version-1 document with one, are both refused.
   - Today's validator refuses a version-2 batch with "unsupported message-batch schema or version".
4. **The mark's content.**
   - `reason` is `refused`.
   - `error` is a name from `health._TELEGRAM_NAMES` (for example `FLOOD_WAIT_X`, `Timeout`) or `null`.
   - No wait seconds, error codes, request fields or exception text appear anywhere in the record.
5. **Off is unchanged.** With `max_refused_files=0` (the default), every existing batch, worker, sync, backfill, album and pool test keeps its outcome and its `partial_result`. The option is never part of a batch, so an opted-in read that refuses nothing returns the identical batch and `batch_id`.
6. **Marking.** With `max_refused_files ≥ 1`:
   - `FLOOD_WAIT_X` and a 503 `Timeout` on a photo's first chunk each produce the kept record with its mark (`error` `FLOOD_WAIT_X` or `Timeout`);
   - the read continues, and the following file downloads;
   - the 503 reaches the batch reader only after Telethon's own single timeout retry.
7. **The cap.** The (`max_refused_files` + 1)th refusal in one read re-raises the original exception object, and its `partial_result` holds the earlier marked records as a version-2 batch.
8. **Only Telegram's own refusals of the file mark.**
   - **The marking test:** a file is marked only when the error's `request` is the `InvokeWithoutUpdatesRequest` the strict client sent, its query is `upload.GetFileRequest`, and the error is one of:
     - `FLOOD_WAIT_X`;
     - Telethon's server-error classes (`TimedOutError` / 503 `Timeout`, and the internal-error classes `_call` treats as server errors);
     - `FILE_REFERENCE_*`, `FILEREF_UPGRADE_NEEDED`, `LOCATION_INVALID`, `FILE_ID_INVALID`.
   - **These still fail the read as today:**
     - a wait raised locally by Telethon (bare request);
     - account verdicts (logged out, banned, restricted);
     - `FLOOD_PREMIUM_WAIT_X`;
     - any error on another request;
     - connection and transport errors;
     - local `OSError` and `BatchStorageError` (including a declared-size mismatch);
     - `ReadBudgetExceeded`;
     - cancellation.
   - **No temporary file remains** for a marked record, and the batch heartbeat keeps beating.
9. **The worker parameter.**
   - **Accepted:** `read_batch` accepts `max_refused_files` (an integer from 0 to `limit`) only together with `download_media: true`.
   - **Refused otherwise:** `invalid_parameters`, field `max_refused_files`.
   - **Replies:** with the parameter absent, they are byte-identical to today's; with it present, a reply's `data` is a version-2 batch when a file was refused.
10. **Containers.**
    - **Post version:** a `TelegramPost` holding a marked member is post version 2.
    - **View version:** a `PhotoTrailView` embedding such a post is view version 2.
    - **One helper:** a single shared helper decides all three versions (batch, post, view).
    - **Conflicts unchanged:** assembling a re-observed member that now has a blob, against its marked observation, is refused as a conflicting observation.
11. **Persisted state.** Sync and backfill state save, reload and replay a version-2 pending batch with no change to their code. Replay performs no file check for a marked record.
12. **Canaries** (run after any Telethon upgrade):
    - a file-chunk error carries the sent `InvokeWithoutUpdatesRequest`;
    - the download iterator retries a timeout exactly once;
    - the current inert behaviour of the strict client's flood-wait pre-check is pinned and documented.
13. **Docs.**
    - **`docs/message_batch_v1.md`:**
      - v1 unchanged;
      - a new version-2 section (the rule, the key, the reason, the error names, version-only-when-used, how v1 readers refuse it);
      - the failure section names the one case where the cursor passes a record whose file was not obtained.
    - **`docs/worker.md`:**
      - the parameter and its pacing trade;
      - the download-failure section qualified;
      - the consumer-first order;
      - the re-fetch pattern (one-message read, check the returned id, a side read that never moves the cursor).
    - **README:** a pointer to version 2 (its "never passes an unfinished record/file" line stays true).
    - **`docs/album_assembly.md`, `docs/photo_trails.md`:** the v2 notes.
    - **`docs/daily_continuation.md` and the backfill docs:** the rollback rule.
14. **Release.**
    - tgdata 0.1.8.
    - The release notes state the consumer-first order: upgrade every consumer that validates batches before any producer passes `max_refused_files`.
    - The release notes state the rollback rule: acknowledge pending sync or backfill batches holding marks before rolling back.
15. **Live check** (an execution blocker: the maintainer's go, and exclusive use of the account's session). One affected worker read with `max_refused_files=1` passes the refused photo with a mark naming Telegram's error, and later reads continue.

## Scope Boundaries

- **No waiting or retrying of any kind.** Tolerance is closed with #79, and Telethon's own single timeout retry is unchanged.
- **No read deadline** (#80). **No health events, logging or diagnostics** (#82), including reporting the failing message's id.
- **No exposure outside the worker's `read_batch`:**
  - not `TgData.get_message_batch` (its ordinary client cannot surface Telegram's refusal);
  - not `AccountPool` (feasible later: its sources are strict, but its 30 s attempt timeout against about 16 s per refused 503 file needs its own decision);
  - not sync or backfill (their media policy is persisted at enrolment or start).
- **No re-fetch API.** **No size cap or `too_large` reason**; adding one later is a further version written only when used.
- **No cross-read memory in tgdata** (no refusal ledger). Deciding that a file is stuck is the caller's.
- **No marks for local or deterministic cases** (a photo with no usable size, a declared-size mismatch); they fail as today.
- **No change to:**
  - references mode;
  - non-downloadable media;
  - the legacy DataFrame layer;
  - `interrupted` semantics;
  - album assembly's conflict refusal;
  - `AccountPool` failure classification;
  - the strict client's options.
- **Telethon 1.45.0 only; Python 3.11+.**

## Priority Level

**High (P1, confirmed).** Two groups have failed every worker read for four weeks, and #79's experiment showed this change is what unsticks them. The maintainer settled the open decisions on 2026-11-30:
- the rule refinement;
- no re-fetch API;
- worker-only scope;
- the size cap deferred;
- the names `not_downloaded`, `refused`, `max_refused_files`;
- version 0.1.8.
