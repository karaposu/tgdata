---
status: active
model: claude-opus-5-5[1m]
effort: unknown
---
# Finding: a downloadable file the read could not fetch (issue #81)

## Question

**The question.** What is the most elegant meaning and shape, in tgdata's batch reads, for a downloadable file that the read could not fetch?

**The request behind it.** Keep the message as a marked record (no file, plus a short reason) and let the read carry on, instead of failing the whole read. Do it without harming the existing design, which the maintainer considers elegant:
- strict, immutable batch values that are validated completely;
- the version-1 batch format and its content-hash identity (`batch_id`);
- the rule that every downloadable attachment in download mode has its file;
- the protocol that a failed read returns its completed part;
- saved progress that replays exactly;
- album assembly's refusal of conflicting observations;
- the strict worker client that surfaces every wait and error;
- the sanitised worker error vocabulary;
- the Telethon 1.45.0 pin.

**The goal.** A decided meaning and shape from which `desc.md` and `plan.md` for #81 can be written: decisions (or maintainer questions) on the open points, a concern register, a test strategy and doc corrections.

## Finding Summary

- **Keep and mark.** The worker should keep a message whose file Telegram refuses, put an explicit **mark** in its media record instead of the file, and carry on reading.
- **A mark records what this read obtained; it is not a verdict on the file.** It says the attachment exists, its bytes were not obtained, and Telegram answered the file's own request with a refusal (naming the error).
- **The format's rule is refined, not abandoned.**
  - **In download mode,** every downloadable attachment has *exactly one* of its file (a "blob") or a mark: never neither, never both.
  - **Its purpose is kept:** no file goes silently missing.
- **Only batches that contain a mark become version 2.** Every other batch stays byte-for-byte today's version 1, with the same `batch_id`. Album posts and photo-trail views follow the same rule.
- **Old readers refuse version 2 with an explicit "unsupported version" error.** So consumers that validate batches must upgrade before any producer turns marking on.
- **Marking is off by default.** One integer turns it on: "keep up to N refused files in this read". The next refusal fails the read exactly as today. That number is both the opt-in and the guard against marking healthy files when Telegram is really rate-limiting the account.
- **A file is marked only when Telegram itself answered.** The error must carry the request the worker's strict client actually sent.
- **These still fail the read:** a wait raised locally by Telethon, a cut connection, a disk or budget error, an account logout, ban or restriction, and Telegram's premium download-speed limit.
- **In #81 only the worker's `read_batch` offers it.**
  - **`get_message_batch` cannot:** it reads through Telethon's ordinary client, which retries a stuck file and then raises a plain `ValueError`, not Telegram's error.
  - **The account pool, sync and backfill** are left for later.
- **Re-fetching a marked file is an ordinary one-message read.** No new API is needed.
- **Six decisions go to the maintainer:** the refined rule's wording, re-fetch, scope, the size cap, the names, and the version bump.

## Finding

### Why this question exists

Two groups have failed every worker media read for four weeks. Issue #79 tested whether waiting out short delays would rescue them; it ran a probe on both affected accounts.

- **The blocking files are photos that never return a byte.**
  - **On one account:** repeated 3–9 s `FLOOD_WAIT_X` answers on the first chunk.
  - **On the other:** repeated 503 `Timeout` answers on the first chunk, each after about 7.3 s.
- **Neighbours succeed.** Neighbouring files on the same data centre downloaded fine in the same second.
- **The cause is the file.** The failure is in the file, not in pacing or the connection, and #79 was closed as not planned.

Today the worker's client is strict by design. It never waits or retries, and every wait or error reaches the caller. In the batch reader (`BatchEngine`, the one component every strict read goes through), a file that cannot be downloaded ends the whole read. The completed part comes back in `partial_result`, and its cursor stops just before the failed message. The next read starts at the same message and fails again, forever.

### 1. What a mark means

A mark is an explicit statement inside a message's media record. It says:
- the attachment exists: the record still says `downloadable: true`;
- this read did not obtain its bytes;
- the reason is that Telegram answered the file's own request with a refusal, and which refusal.

It is a fact about one observation, not a verdict that the file is gone. One strict read sees one answer per file, so it cannot know whether a refusal is permanent. #79 learned that "these photos are stuck" only from 42 failed reads over four weeks. Deciding that a file is stuck belongs to whoever remembers across reads, which is the caller.

A mark is also not an interruption. The batch format already has a stop reason, `interrupted`, meaning "the read stopped and the record set is incomplete". A marked record is complete, so the cursor passes it.

### 2. The rule

Today's rule, in `message_batch.py`:

> `required = media_mode == 'download' and media['downloadable']`
> `if (blob is not None) != required: raise BatchFormatError(...)`

**The refined rule:**
- **In download mode,** a downloadable record has exactly one of a blob or a mark.
- **In references mode, and for non-downloadable media** (link previews, polls, contacts), it has neither.
- **A mark never appears in references mode,** and never alongside a blob.

The refinement keeps the rule's purpose: nothing goes silently missing, and no blob exists without a real attachment. A downloadable record with neither a blob nor a mark is still refused, exactly as today.

The request listed "the blob-iff-downloadable rule" among the things not to harm. Any design that keeps the message changes the rule's *text*, so this is put to the maintainer explicitly (see Next Actions).

### 3. The record shape

One new key in the media record, present only when the file was not obtained. The recommended name is `not_downloaded`:

```json
"not_downloaded": {"reason": "refused", "error": "FLOOD_WAIT_X"}
```

- **`reason`** comes from a closed set. For now it holds one value, `refused`: Telegram answered the file's own request with an error.
- **`error`** is Telegram's own name for the error, taken from the same table the worker already uses for its error records (`health._TELEGRAM_NAMES`). It is `null` when Telethon has no name for the error.
- **Nothing volatile or unsafe goes in:** no wait seconds, error codes, request details or exception text. So the same refusal always produces the same bytes, and no unsafe text can reach a record.

### 4. The version

**The rule:**
- **A batch holding at least one mark is written as version 2.**
- **Every other batch is exactly version 1:** the same canonical bytes and the same `batch_id` as today.
- **Validation:** the validator accepts both, refuses a mark inside version 1, and refuses a version 2 without one. So each observation has exactly one encoding.

**The precedent.** tgdata already evolves its saved sync state this way: `sync_store.py` writes `version: 2` only when a date window exists (`if self.window is not None: value['version'] = 2`). The login checkpoint does the same for the transport setting.

**Why a version, rather than adding an optional key to version 1.** The version-1 spec says "There are no additional keys in v1", and its validator refuses unknown keys with "message.media has missing or unsupported fields", an error indistinguishable from corruption. A version 2 is refused with "unsupported message-batch schema or version", which tells an old consumer exactly what happened.

**Where the version is computed.** It is derived from content inside the batch constructor (`MessageBatch._from_records`). So the completed part of a failed read (`partial_result`) gets the right version automatically.

**The same rule for every container.** Album posts (`TelegramPost`) and photo-trail views (`PhotoTrailView`) re-validate member records and carry their own version 1. They follow the same rule, through one shared helper: a post holding a marked member is post version 2, and a view embedding such a post is view version 2.

### 5. The switch

One integer option on the batch reader, recommended name `max_refused_files`, default `0`:

- **`0`:** exactly today's code path and outcome.
- **`N > 0`:** up to N files that Telegram refuses are marked, and the read continues.
- **The next refusal fails the read as today:** the same exception object, with the completed part, which may itself be version 2.

**Why an integer rather than a yes/no flag.** If Telegram is really rate-limiting the account's downloads with plain flood waits, a yes/no flag would mark every file in the batch silently. The integer bounds the damage to N files per read and then makes the problem *visible* as a normal failure, with Telegram's wait time, which the caller can back off from. A caller can switch marking on only for a position that has already failed several times with a file error, or keep it on with a small N.

The option is never part of the batch. An opted-in read that refuses nothing produces exactly the same batch, and the same `batch_id`, as an ordinary read.

### 6. What marks, and what still fails

A file is marked only when **all** of these hold:

1. The exception is Telegram's answer, not something Telethon raised locally. Test: the error's `request` is the `InvokeWithoutUpdatesRequest` wrapper the strict worker client actually sent.
2. The wrapped request is the file-chunk request, `upload.GetFileRequest`.
3. The error is one of:
   - a plain flood wait (`FLOOD_WAIT_X`);
   - Telegram's server-side failures (`TimedOutError`, the 503 `Timeout`, and the other internal-error classes Telethon groups as server errors), after Telethon's own single retry;
   - a file-reference or location error (`FILE_REFERENCE_*`, `FILEREF_UPGRADE_NEEDED`, `LOCATION_INVALID`, `FILE_ID_INVALID`).

**Everything else fails the read exactly as today:**
- account verdicts (logged out, banned, restricted);
- the premium download-speed limit (`FLOOD_PREMIUM_WAIT_X`), which is pacing of the account, not the file;
- any error on any other request;
- connection and transport failures;
- local disk, write and integrity failures;
- read-budget and format errors;
- cancellation.

**Why the "Telegram answered" test matters.** On Telethon 1.45.0, when a request gets a flood wait, Telethon stores the wait and, before the next request of that kind, raises the stored wait locally without sending anything. On the worker's strict client this memory never fires: the wait is stored under the wrapper's id and checked under the inner request's id, so the next file's request really is sent. That is a Telethon detail that a future version could fix.

Without the "Telegram answered" test, such a fix would make the next healthy file fail locally, and look exactly like a refusal, cascading marks across healthy files. With the test, a locally raised wait never marks: the read fails as today, and the next read picks up where it stopped. Both ways this test could break are safe. If Telethon stopped attaching the sent request, nothing would mark and reads would fail as they do today.

### 7. Where it is exposed in #81

**Only the worker's `read_batch` job** gets the option: a strict integer parameter, valid only together with `download_media: true` and no larger than `limit`. Both stuck groups are worker reads.

**Not `TgData.get_message_batch`.** It reads through Telethon's ordinary client, whose defaults are `request_retries=5`, `flood_sleep_threshold=60` and `raise_last_call_error=False`. On a stuck file that client sleeps through the waits up to six times, then raises a plain `ValueError('Request was unsuccessful 6 time(s)')`, not Telegram's error. Nothing could mark there. Offering the option would ship a switch that silently does nothing.

**Deferred:**
- **The account pool.** Its sources use the same strict options, so the "Telegram answered" test works there. But each refused 503 file costs about 16 s (Telethon retries a timeout once: 7.3 s + 1 s + 7.3 s), and the pool gives each attempt 30 s by default. That needs its own decision.
- **Sync and backfill.** They persist their media policy when a group is enrolled or a run starts, so adding marking would change their saved state.

None of them needs code changes to *carry* a version-2 batch. Each loads saved batches through `MessageBatch` itself.

### 8. Re-fetching, and albums

**No new API is needed to fetch a marked file later.** A one-message read (`after_id = message id − 1`, `limit = 1`, download on) re-observes exactly that message, with a fresh file reference. Two rules go with it:
- **Check the returned id.** If the message was deleted, the read returns the next one instead.
- **It is a side read.** It never moves the caller's cursor.

**Album assembly is unchanged.** It refuses to merge two different observations of the same member, and a marked member later fetched with its file is exactly that. This is by design: the album docs already say independent observations belong in separate collections, or in a deliberate replacement.

### 9. Saved progress and rollback

**Saved state.** Daily continuation (sync) and backfill runs save their pending batch and revalidate it on every load. A version-2 pending batch saves, reloads and replays without any code change. Replay checks files only where a blob exists, so a marked record needs no file check.

**Rollback** to an older tgdata is safe only after any pending batch holding marks has been acknowledged. The older version refuses version 2 when it loads the saved state, through its existing storage-error path.

### 10. Release order

The change adds a format version, so:
- tgdata takes a minor version bump (recommended 0.2.0);
- the release note says that every consumer that validates batches upgrades first, and no producer sets the new parameter before then;
- the release note repeats the rollback rule.

### 11. Concern register

| # | Concern | Severity | Disposition |
|---|---|---|---|
| 1 | Real download pacing with plain flood waits marks up to N healthy files per read | medium | Bounded, and visible (the next refusal fails); the docs recommend enabling per position or a small N |
| 2 | Telethon changes its wait memory or stops attaching the sent request | medium → low | The "Telegram answered" test makes both changes fail safe; canary tests pin the behaviours |
| 3 | An old consumer receives version 2 | medium | Explicit version error; consumer-first release order |
| 4 | Rollback while a version-2 pending batch is saved | medium | The older tgdata refuses at load; rule: acknowledge marked pending batches first |
| 5 | A re-fetched member conflicts with its marked observation in album assembly | low | Unchanged by design; docs: a separate collection or a deliberate replacement |
| 6 | The completed part of a failed read is version 2 when it holds marks | low | Consumers validate `partial_result` with the same upgraded validator |
| 7 | About 16 s per refused 503 file, against #80's future read deadline and the pool's 30 s attempt limit | low (for #81) | Noted for #80; the pool is deferred |
| 8 | A photo with no usable size, or a size mismatch, still stops a read | low | Unchanged; candidates for a later reason |
| 9 | `get_message_batch` turns a stuck file into a `ValueError` after about 36–56 s of retries | low (out of scope) | Noted; a separate issue if wanted |
| 10 | Downloads produce no health event, so the mark is the only trace | low | #82 (diagnostics), including reporting the failing message's id |

### 12. Test strategy

All offline, in the real composition: Telethon 1.45.0's own request and download code over the existing fake sender, with real files.

- **Format:**
  - **Identity is unchanged.** A golden test that an unmarked batch's canonical bytes and `batch_id`, computed by today's code, do not change.
  - **Round-trip.** A version-2 batch round-trips.
  - **Refusals:** a blob and a mark together; neither; a mark in references mode; a mark in version 1; version 2 without a mark; an unknown reason; a malformed error name; extra mark keys.
  - **The old rule still holds:** today's "blob removed" test is still refused.
  - **Prefixes carry the version.** A marked batch's completed part is version 2.
  - **Old readers refuse explicitly.** Today's validator refuses version 2 with the version error.
- **Engine:**
  - **Marking.** `FLOOD_WAIT_X` and the 503 `Timeout` at a photo's first chunk are marked, the read continues, and the next file downloads.
  - **Telethon's retry comes first.** The 503 reaches the reader only after Telethon's single retry.
  - **Off means unchanged.** At `max_refused_files=0` the outcome and `partial_result` are unchanged.
  - **The cap.** When it is exceeded, the original exception is raised, and the completed part holds the earlier marks.
  - **Every exclusion fails as today:** an account verdict, the premium limit, a non-file request error, a cut connection, a local write error, a budget refusal, a size mismatch.
  - **Local raises never mark.** A locally raised wait does not mark.
  - **Clean-up.** No temporary file remains, and the heartbeat continues.
- **Worker:**
  - **Validation.** The parameter is accepted with `download_media: true`, and refused without it or above `limit`.
  - **Replies.** It produces a version-2 reply; replies are identical with the parameter absent.
- **Containers and saved state:**
  - **Albums and trails.** A marked member makes post version 2, and a view embedding it becomes view version 2.
  - **Conflicts are refused.** A re-observed file is a conflict.
  - **Saved state.** A version-2 pending batch saves, reloads and replays.
- **Canaries**, run after any Telethon upgrade: the sent wrapper attached to a file chunk's error (extending #73's existing canary); the single timeout retry; the wait memory's current behaviour.
- **Live check**, gated on the maintainer's go: one affected worker read with `max_refused_files=1`. The group passes the photo, the mark names the error, and later reads continue.

### 13. Doc corrections

- **`docs/message_batch_v1.md`:**
  - version 1 is unchanged;
  - a new section, "Version 2 — files not downloaded": the rule, the key, the reason, the error names, version-only-when-used, and how version-1 readers refuse it;
  - the failure section notes the one case where the cursor passes a record whose file was not obtained.
- **`docs/worker.md`:**
  - the new `read_batch` parameter and its pacing trade;
  - the download-failure section qualified (unchanged without the parameter);
  - the consumer-first order;
  - the re-fetch pattern.
- **README, "Stable message batches":** keep "`next_after_id` never passes an unfinished record/file" (a marked record is finished), and add a one-line pointer to version 2.
- **`docs/album_assembly.md`, `docs/photo_trails.md`:** posts and views at version 2 when they hold marked members; the re-fetch conflict note.
- **`docs/daily_continuation.md`, `docs/backfill_runs.md`, `docs/backfill_state.md`:** they carry version-2 pending batches; the rollback rule.
- **Release notes:** the version bump, the consumer-first order, the rollback rule.

## Next Actions

### MUST

- **What:** Put the six decisions to the maintainer and record the answers in `desc.md`. Each has a recommendation:
  1. **The rule's wording:** accept that "every downloadable attachment has its file" becomes "has exactly one of its file or a mark" (recommended: accept).
  2. **Re-fetch:** no new API; document the one-message read (recommended).
  3. **Scope:** the worker only in #81 (recommended); the pool next; not `get_message_batch`.
  4. **The size cap** (`too_large`): defer, accepting that adding it later is another version written only when used (recommended); or include it now with its own byte-limit parameter.
  5. **Names:** `not_downloaded`, `refused`, `max_refused_files` (recommended).
  6. **The version bump:** 0.2.0 (recommended).
  - **Who:** the maintainer, asked at step 1 (description) of the contribution process.
  - **Gate:** before `plan.md` is written.
  - **Why:** each answer changes the plan's scope or its permanent names.
- **What:** Write `desc.md` from this finding. The issue body is raw, so the step produces a description and posts it back to #81.
  - **Who:** the next pipeline step, `/task-desc`.
  - **Gate:** after the decisions above.
  - **Why:** the description, not this finding, is what the plan is written from.
- **What:** Order the plan with the format first: the rule, the version computed from content, the shared helper for posts and views, and the golden identity test, before the reader change.
  - **Who:** `plan.md`.
  - **Gate:** at planning.
  - **Why:** every later step depends on the format's contract, and the identity test proves the first invariant.
- **What:** Run the live check only with the maintainer's go.
  - **Who:** the maintainer and the session operating the affected accounts.
  - **Gate:** after the offline tests pass.
  - **Why:** only Telegram can confirm that the two observed refusals mark as designed.

### COULD

- **What:** Offer the option through the account pool's strict sources.
  - **Who:** a follow-up issue.
  - **Gate:** when a pool user reports a stuck file, and the 30 s attempt-limit question has an answer.
  - **Why:** the same mechanism, with the "Telegram answered" test already valid there.
  - **Depends-on:** the MUST item "put the six decisions to the maintainer" (scope, question 3). This COULD is GATED — do not act until the MUST resolves.
- **What:** Carry "report the failing message's id in the worker error" into #82's description.
  - **Who:** #82's step 1.
  - **Gate:** when #82's description is written.
  - **Why:** it lets a relay log exactly which message blocks a read, even with marking off.
- **What:** Open an issue for stuck files on `get_message_batch`'s ordinary client.
  - **Who:** the maintainer.
  - **Gate:** if a `get_message_batch` caller reports a group stuck on a file.
  - **Why:** today such a read sleeps through waits for about 36–56 s and then fails with a `ValueError`.

### DEFERRED

- **What:** A durable per-file refusal ledger, so that tgdata itself decides "stuck" after N refusals across reads.
  - **Gate:** relay evidence that the caller-side "enable after N failures at a position" policy is a burden.
  - **Why (if revived):** callers would need no failure memory of their own.
- **What:** A helper that lists a batch's marked message ids.
  - **Gate:** a consumer asks for it, or the re-fetch documentation needs it.
  - **Why (if revived):** scheduling re-fetches without knowing the record schema.
- **What:** Reasons for local, deterministic cases (a photo with no usable size; a size mismatch).
  - **Gate:** one of them is observed blocking a real read.
  - **Why (if revived):** they would stop a group forever, as the refused photos do.

## Reasoning

**Which survived, and why each held:**
- **The in-record mark** survived because records travel without their batch. Album posts and photo-trail views validate member records on their own. A statement about a member's file that lived anywhere else (for example, a list of failures in the batch envelope) would leave those containers unable to validate the member.
- **The refined rule** survived because the literal rule cannot coexist with keeping the message. Refining it keeps its purpose, which is the part the maintainer's design depends on.
- **Version only when used** survived on the mechanism, not just the precedent. It leaves every existing observation untouched, and turns an old reader's refusal from a corruption-looking error into an explicit version error.
- **The integer switch** survived because it bounds the one risk an in-read rule cannot see (real rate-limiting) and makes that risk visible. A yes/no flag would hide it.
- **The "Telegram answered" test** was added during evaluation. It removes a dependence on a Telethon quirk, the inert wait memory, that a future fix would turn into a cascade of wrong marks.
- **Worker-only scope** was also added during evaluation. Reading Telethon's defaults showed that `get_message_batch`'s ordinary client never surfaces Telegram's error for a stuck file, which overturned the earlier assumption that it was "the same layer".
- **Re-fetch as a one-message read** survived because the existing read is exactly the needed operation.
- **One error vocabulary shared with the worker** survived because it reuses the existing sanitiser.

**Which were killed, and why:**
- **Changing nothing in the format.** A downloadable record without a file is refused by version 1. Keeping it valid would mean dropping the message or misstating its media.
- **Marking by setting `downloadable: false`.** It needs no format change, but it misstates the attachment, since `downloadable` describes what the message has. It is also silent: old consumers would accept it, and the file would vanish without a trace.
- **Writing version 2 whenever the option is on.** An opted-in read with no refusals would get a different identity from an ordinary read of the same messages.
- **Marking on any exception at the file step.** A full disk or a cut connection would mark, and lose, files whose failure is on our side.
- **Waiting once before marking.** It brings back the tolerance #79 closed, and #79's data shows the wait recurs seven times in a row, so one wait rescues nothing.
- **Turning marking on by default.** It would change what download mode promises to every existing caller, without calibration data on whether refusals are ever transient.
- **A caller-supplied skip list keyed by message id.** Today the read doesn't report which message's file failed, so the caller couldn't build the list without a further protocol change. The integer switch, gated by the caller's own failure memory, does the same job with one parameter.

**Considered and kept for later:**
- a separate "file observation" value that would take files out of batches altogether;
- a record redesign separating "what the attachment is" from "what this read retrieved".

Both are clean, but they redesign download mode across sync, backfill and albums to solve what one field solves. The mark is their incremental, forward-compatible form.

## Open Questions

### Monitoring
- **Do marks happen only on genuinely stuck files?** After the first ten live worker reads with marking on, check whether any marked file later downloaded on a re-fetch. If so, refusals are sometimes transient, and the recommended N or the per-position policy should be revisited.

### Blocked
- **The live check** needs the maintainer's go, and exclusive use of an affected account's session.

### Research Frontiers
- **Whether a plain `FLOOD_WAIT_X` on a file request is ever the account being paced, rather than the file being refused,** cannot be settled offline. #79 observed only the refused case.

### Refinement Triggers
- **The "Telegram answered" test** re-opens if the Telethon canary shows that file-chunk errors no longer carry the sent `InvokeWithoutUpdatesRequest`.
- **The worker-only scope** re-opens when `get_message_batch` gains an owned (strict) read path, or when the pool's per-attempt time limit is resolved for refused files.
- **The closed reason set** re-opens when a caller needs a size cap. That would be written as the next version, only when used.
- **The rollback rule** re-opens if sync or backfill state gains its own version handling for nested batches.
