---
model: claude-opus-5-5
effort: unknown
---

# PR critic — PR #83 (issue #81), CONTRIBUTING §7.2

**Gate: PASS** — Low findings only (§7.3).

**Verdict: IMPLEMENT AS WRITTEN** — merge as is. The four Lows below are recorded and consciously left.

Falsifier: a live side read (step 10, `live_check_brief.md`) in which continuing after a marked refusal harms the account rather than merely failing to help. That means Telegram answers the immediately following request with an account verdict or an escalating wait, or the connection breaks in a way that persists across reads. That would make the continuation unsafe to ship, not just ineffective. The offline falsifiers were all run in this pass and none fired: unmarked bytes drifting from 0.1.6, a non-Telegram error being marked, and 0.1.6 accepting version 2.
Affordable now: no — it needs the maintainer's go and exclusive use of each affected account's session. The maintainer moved it after the release on 2026-11-30, to run in the consuming repository.

**Subject.** The diff `origin/dev...HEAD` of PR #83: three commits on `0a4ec56` (tgdata 0.1.6), 16 files, +979/−44. It is read together with `plan.md` revision 2, against this codebase. The PR's code tree is identical to the feature branch's. The prompt this pass generated and ran is kept outside the work folder, because step 3's `dynamic_critic_prompt.md` is a record and this pass writes only this file.

## High-level summary

The code is sound. There are four changes:
- **The format** derives the version from content at the one constructor every producer uses.
- **The containers** reuse the same helper.
- **The engine** catches the download error behind one guarded `try`. Only Telegram's answer to this file's own request, inside the caller's cap, becomes a mark. Every other error is re-raised as the same object.
- **The worker** admits one strict parameter.

This pass did not take the earlier records on trust. It re-derived the load-bearing claims:

- **Identity holds against the real 0.1.6.** All ten goldens in `test_51` were recomputed by running the final suite's `golden_values()` on an extracted `origin/dev` tree, and every value matches. The constants are also unchanged since the step-1 commit `f43ec77`.
- **Old readers refuse version 2.** A version-2 batch, post, view and a SQLite sync state holding a marked pending batch were produced with the PR code and loaded with the 0.1.6 code. Each one is refused (Low 4 covers how the state refusal reads).
- **The discriminator is sound on every path.** Telethon's sender attaches `state.request` (`network/mtprotosender.py:653`), and `_call` wraps for whichever sender it is given (`client/users.py:59-64`).
  - **The iterator** sends through `self._client._call(self._sender, …)` (`client/downloads.py:89`). So the exported sender after `FILE_MIGRATE` carries the wrapper too.
  - **tgdata's `_call` overrides** (`budget_client.py`, `join_client.py`, `batch_heartbeat.py`) wrap the sender, never the request.
  - **A local raise carries the bare request**: Telethon's pre-check raises at `users.py:57`, before wrapping.
  - **`download_blob`'s `_owned_stream`** re-raises the original object and logs, rather than raises, cleanup failures.
- **Every inclusion family marks, and the excluded waits still fail.** An offline probe on the real worker composition checked the families criterion 8 names that `test_51` does not exercise:
  - `FILE_REFERENCE_EXPIRED`/`INVALID`, `FILEREF_UPGRADE_NEEDED`, `LOCATION_INVALID`, `FILE_ID_INVALID` and `RPC_CALL_FAIL` each mark with their name;
  - an unnamed 500 and an unnamed −503 each mark with `error: null`;
  - `SlowModeWaitError` fails the read.
- **Nothing else can reach the option.** `TgData.get_message_batch` (`tgdata.py:435-439`) and the pool (`account_pool.py:481`) build their options explicitly. Sync and backfill reload pending batches through `MessageBatch`, and both `_verify_media` functions skip a null blob. Nothing outside `message_batch.py` hard-codes batch version 1.
- **The suites pass.** All offline suites run here pass on the PR tree: test_14–19 and test_22–51 (there is no test_47). test_12 and test_13 were not rerun. test_50 failed one of its 71 checks once during the long sequential run, and seven standalone reruns passed 71/71. This PR touches no transport code.

**Findings: 0 High, 0 Medium, 4 Low.**
1. `max_refused_files: 0` is accepted without `download_media`, while the docs say the parameter is valid only with it.
2. Criterion 8's inclusion list is pinned by tests for two of its four families only. It is correct today; this pass probed every family.
3. Under an account-wide flood wait, each mark sends one more request into Telegram's wait, and the docs price this in time only.
4. After a rollback, 0.1.6 refuses a persisted state holding a mark with a corruption-looking message.

## Premise Inventory

Ranked by waste if false.

### P-A — Telegram's refusal is per file: the next request is answered right after it
- **Premise:** after the refused file is marked, the same read's next `GetFileRequest` and its next history page are answered normally on the same connection.
- **First dependent step:** 4, the continuation, which is already built.
- **Waste if false:** step 4's continuation behaviour and its tests. The format, containers, parameter and docs survive. No data is damaged:
  - with N = 1 the read fails at the cap, with the marked prefix in `partial_result`;
  - with N ≥ 2, healthy files after the refusal are marked, which `docs/worker.md` "What a mark does not tell you" already discloses.
- **Test scheduled at:** step 10, after the release, in the consuming repository. This is the maintainer's decision of 2026-11-30.
- **Cheapest earlier test:** the same live side read. It is not affordable now (human gate).
- **Coverage:** #79's live evidence shows the same file refused repeatedly, which is partial. `test_51` and `plan_probe.py` are **non-covering** for this premise: the fake sender supplies Telegram's answers. **Status:** open, accepted by a recorded decision.

### P-B — Continuing after a refusal does not worsen the account's standing
- **Premise:** requests sent while Telegram's `FLOOD_WAIT_X` for `upload.GetFile` is in force are answered with the same kind of wait, not an escalating wait or a restriction.
- **First dependent step:** 4. It matters only when the wait covers more than the one file, and grows with N (Low 3).
- **Waste if false:** account health for opted-in relays with a large N, rather than code.
- **Test scheduled at:** step 10 records what the next file's request received and when. That partly observes it.
- **Cheapest earlier test:** none affordable now (live).
- **Coverage:** #79 saw repeated 3–9 s waits on one file across reads, with no escalation, which is partial. Nothing offline covers it. **Status:** open; disclosed only in part (Low 3).

### P-C — A refused file reaches the engine as Telegram's answer, carrying the sent wrapper, on every sender path
- **First dependent step:** 4.
- **Waste if false:** steps 4 and 6.
- **Coverage, home sender:** the real composition in `test_51` (`_call` and the iterator over the fake sender, which binds the wrapper it received), plus test_37's `test_real_sender_attaches_the_sent_request` on the real `MTProtoSender`.
- **Coverage, exported sender after `FILE_MIGRATE`:** by reading only, and the reading is airtight (summary). No offline test drives that path.
- **Status:** closed.

### P-D — The strict client's flood memory stays inert
- **Coverage:** `test_canary_strict_client_flood_memory_is_inert` (`test_51:560`) pins the wrapper's constructor id as the only key. The `Worker` refuses any Telethon other than 1.45.0 (`worker_engine.py:109`), so an upgrade must pass the canaries.
- **Status:** closed.

### P-E — Unmarked values keep their exact 0.1.6 identity
- **First dependent step:** 2.
- **Coverage:** goldens captured in their own commit before any change, and independently recomputed on the 0.1.6 tree in this pass (10/10 match). `test_off_or_unused_matches_0_1_6` asserts them with the parameter absent, at 0, at 1 and at 2.
- **Status:** closed.

### P-F — Old readers refuse version 2 clearly
- **Coverage:** run on real 0.1.6 code in this pass:
  - a batch gives `unsupported message-batch schema or version`;
  - a post gives `unsupported post schema or version`;
  - a view gives `unsupported photo-trail schema, algorithm or status`;
  - persisted sync state gives `Invalid saved sync state (BatchFormatError)` (Low 4).
- **Status:** closed for values; the state's message is Low 4.

### P-G — The inclusion list marks exactly what criterion 8 names
- **Coverage:** two families are tested (`FLOOD_WAIT_X`, `Timeout`). All families were probed in this pass and behave as specified.
- **Status:** closed by probe; under-pinned (Low 2).

### P-H — Marking changes no health frames
- **Coverage:** `events == []` is asserted for marked reads. Downloads bypass the client's `__call__` hook, so `note_rpc_error` never sees them.
- **Nuance, not a finding:** a read that now *succeeds* runs `owned_health._recover` and may confirm group access, as any successful read does. A read that failed on the file never did. Those events concern requests that were really answered.
- **Status:** closed.

**Rule check.** P-A and P-B have earlier tests that are not affordable now, and the code they gate is already built. No affordable test is scheduled after the work that depends on it, so the verdict is not REORDER.

## Restart Check

| Observed failure | Established mechanism | Design element that addresses it |
|---|---|---|
| Every worker read of one group failed for four weeks on one photo: repeated `FLOOD_WAIT_X` of 3–9 s on its first chunk | The strict client raises Telegram's wait at once, and `BatchEngine` ends the read with the cursor before the file (#79 evidence; `batch_engine.py` outer `except`) | `_file_refusal` admits `FloodWaitError` carrying the sent wrapper (`batch_engine.py:44-61`). The guarded `try` marks it under the cap (`:284-295`), and the record advances the cursor (`message_batch.py:283-291`) |
| Every read of the other group failed the same way on 503 `Timeout`s of about 7.3 s | Telethon retries a timeout once, then raises the original (`client/downloads.py:102-110`) | `TimedOutError` is in `_REFUSED`, and the mark names `Timeout` after the single retry (canary `test_51:295`) |
| #79's tolerance (wait and retry) did not rescue either file | The refusal persists per file; waiting changes nothing | Nothing waits; a mark replaces the wait |
| 42 failed reads: no read could get past the file | The cursor never passes a failed attachment | A marked record is complete data, and `next_after_id` passes it (`docs/message_batch_v1.md:300`) |

No empty cells. Whether the groups actually move is P-A, observed only live.

## Inherited Lessons

| Lesson (desc, #79) | Where the PR satisfies it |
|---|---|
| No tolerance; waiting does not obtain the file | The engine marks at the first server refusal and adds no sleep. Telethon's own single timeout retry is pinned (`test_51:295`) |
| Mark on Telegram's own refusal of the file's own request, with a caller-set cap | `_file_refusal` and `refused < max_refused_files` (`batch_engine.py:290`); the cap test uses distinct error objects (`test_51:309`) |
| What fails is decided by who answered about what | Exclusions pinned at `test_51:372` (other request, premium and frozen waits, account verdict, connection, OS, size, budget) |
| One media key `not_downloaded: {reason, error}` | `message_batch.py:44-48`, `:128-134` |
| Version 2 only when used; unmarked values unchanged | Goldens captured before the change and confirmed on 0.1.6 in this pass |
| Worker `read_batch` only | Only `worker_protocol._parameters` admits the option; the other entry points build options explicitly |
| #79: the offline fake supplies Telegram's answers, so live behaviour needs a live check | Satisfied only by the post-release live check, which is the maintainer's recorded decision (P-A, P-B) |

## Declared execution blockers (preconditions, not risks)

- **The live check (step 10).** It needs the maintainer's go and exclusive session use. It is moved after the release and runs from `live_check_brief.md` in the consuming repository. A FAIL opens a follow-up, not a revert.
- **The release (0.1.8).** It is the separate release step after merge, not part of this PR.

---

## Low 1 — `max_refused_files: 0` is accepted without `download_media`, though the contract says the option is valid only with it

**Risk**

*Plain.* The worker is a separate process that reads Telegram history on request. Its new option, "how many refused files a read may set aside", is documented as usable only on reads that download files. The code refuses the option on a non-downloading read only when its value is above zero. A request that sets it to zero on a reading-only job is accepted. Nothing goes wrong in practice, because zero means "off". But this protocol is deliberately strict everywhere else, and the documentation, the pull-request description and the issue's success criterion all describe a stricter rule than the code enforces. A client author who tests against the documentation gets a different answer from the worker.

*Precise.*
- **The check:** `tgdata/worker_protocol.py:151-153` refuses `type(refused) is not int or not 0 <= refused <= limit or (refused and not media)`.
- **What it accepts:** `{"max_refused_files": 0}` with `download_media` false or absent, giving the same `Job.options()` as absence.
- **What the contract says:**
  - `docs/worker.md:105`: "only with `download_media`";
  - `docs/worker.md:178-179`: "valid only with `"download_media": true`";
  - the PR body: "only with `download_media: true`";
  - desc criterion 9: "accepts … only together with `download_media: true`. Refused otherwise".
- **Where the narrowing came from:** plan step 5 narrowed it to "a non-zero value". `test_worker_parameter_is_strict_and_absent_equals_zero` (`test_51:401`) does not try 0 without media.

**Severity:** Low
**Category:** API contract / docs
**Impact:** none behaviourally. The strict protocol and its documentation disagree on one input.
**NoobEng:** the protocol's style is to refuse anything the docs do not allow. The docs say "only with downloads", and the code means "only non-zero values need downloads".
**Affected areas:** `tgdata/worker_protocol.py`, `docs/worker.md`, the PR description.

---

## Low 2 — Criterion 8's inclusion list is pinned for two of its four families; the rest is correct but unguarded

**Risk**

*Plain.* The rule that decides which of Telegram's refusals let a file be set aside names four families of answers:
- "wait";
- "timed out";
- "internal error";
- "this file reference or location is invalid". One of these is filed by Telegram's client library under authentication errors.

The new tests prove the first two in the real setup. This review checked the other two offline, and each behaves as specified. But no test would notice if a later edit dropped one from the list. Two smaller gaps sit in the same criterion:
- one exclusion test stands in for the library's own local "wait" with an error that names no request at all, rather than with the bare request the library actually attaches;
- the criterion's clause "the batch heartbeat keeps beating" has no test and no reachable path. Only the worker can pass the option, and the worker uses no heartbeat.

A regression would only make a refused file fail the read as it does today, never mark something it should not. That keeps this Low.

*Precise.*
- **The list:** `tgdata/batch_engine.py:38-41` (`_REFUSED`).
- **Positively tested:** `test_51:276` (`FLOOD_WAIT_X`), `:295` (`Timeout`) and `:309`.
- **Not pinned:**
  - the `ServerError` family: `RPC_CALL_FAIL`, or an unnamed 500 giving `error: null`. These are marked after `_call`'s 2 s sleep, with no iterator retry;
  - an unnamed `TimedOutError` (−503) giving `null`;
  - `FileReferenceExpired/Invalid/EmptyError`, `LocationInvalidError` and `FileIdInvalidError`;
  - `FilerefUpgradeNeededError`, a 406 `AuthKeyError` subclass. This is the inclusion a future "never mark auth errors" edit would remove silently.
- **This pass's probe:** the same harness, with the wrapper attached, marked each of these with its expected name, and failed the read on `SlowModeWaitError`.
- **The local-raise stand-in:** `test_51:376` uses an unattached `FloodWaitError(request=None)`. Telethon's local raise carries the bare request (`client/users.py:57`). Both take the same predicate branch, so coverage is equivalent, but the comment "bare request" is inexact.
- **The heartbeat clause:** `worker_engine.py:205` passes no heartbeat. `tgdata.py:435-439` and `account_pool.py:481` never pass the option.

**Severity:** Low
**Category:** Test coverage
**Impact:**
- A narrowing of `_REFUSED`, or a Telethon class-hierarchy change outside the two observed signatures, passes the suite.
- The merge-check's "criterion 8 verified" covers two families plus one vacuous clause.

**NoobEng:** the predicate is a class tuple plus a request check. The tests prove the request check and the two classes seen live. The other classes are right today by construction, and no test holds them there.
**Affected areas:** `tgdata/smoke_tests/test_51_refused_files.py`; criterion 8's verification record.

---

## Low 3 — Under an account-wide flood wait, each mark sends one more request into Telegram's wait; the docs price this in time only

**Risk**

*Plain.* When Telegram tells a client "wait N seconds" about a file, the new option records that file as refused and carries on at once. If the wait applies to that one file, that is exactly the point of the feature. If Telegram meant the whole download method for this account, every following file in the same read is requested immediately, refused, and set aside too. That goes on up to the caller's cap, which may be as high as the read's size: up to 1,000. The documentation already says a healthy file can be marked this way. It does not say that each such mark is one more request sent while Telegram's wait is in force. Services sometimes answer that with longer waits or restrictions. The advice to keep the cap small is framed around completeness, not around the account's standing.

*Precise.*
- **No pause:** after a mark, `batch_engine.py:284-295` goes straight to the next record.
- **No local refusal either:** Telethon's flood pre-check is inert on the strict client. It checks the bare request's id (`client/users.py:47`), but stores the wrapper's (`:113`), as pinned by `test_51:560`. So nothing stops the next `GetFileRequest`.
- **The bound:** `0 ≤ N ≤ limit ≤ MAX_READ_MESSAGES = 1000` (`worker_protocol.py:27`, `:152`).
- **What the docs say:**
  - `docs/worker.md:203-205`: "a refused flood wait costs one request";
  - `:206-209`: Pacing;
  - `:222`: "an account-wide wait can mark a healthy file".
- **What settles it:** the live check records what the next file's request received and when (P-B).
- **Against the recorded decision:** this contests "no waiting or retrying of any kind" and "there is no bound" (desc, Scope and item 3; maintainer, 2026-11-30) only as far as the docs go. No code change is implied within this PR.

**Severity:** Low
**Category:** Account safety / docs (a behavioural premise)
**Impact:** an opted-in relay with a large N, under an account-wide wait, sends up to N + 1 refused file requests per read. If Telegram escalates, the account's standing suffers.
**NoobEng:** the strict client is built never to sleep through a wait. That is right for one stuck file. It also means the cap N is the only brake on how many requests one read sends into a wait that covers more than that file.
**Affected areas:** `docs/worker.md` ("Cost", "Pacing"); consuming relays' choice of N.

---

## Low 4 — After a rollback, 0.1.6 refuses persisted state holding a mark with a corruption-looking message

**Risk**

*Plain.* The change promises that older versions of the library refuse the new format "clearly". For a single saved batch, an album post or a photo-trail view that is true: version 0.1.6 says the version is unsupported. The library can also keep a pending, not-yet-acknowledged batch inside a daily-sync or backfill store. If that batch holds a mark and the library is rolled back to 0.1.6, opening the store says only "Invalid saved sync state" (or "Invalid backfill state"). That reads like a corrupted database. The docs give the right rule: acknowledge marked pending batches before rolling back. They do not tell an operator what a missed rule looks like, or that upgrading again, acknowledging and then rolling back recovers it. An operator who believes the store is corrupt may reset it instead.

*Precise.*
- **The probe:** a version-2 batch, post, view and SQLite sync state were produced with the PR code and loaded with the 0.1.6 tree.
  - `BatchFormatError('unsupported message-batch schema or version')`;
  - `AlbumAssemblyError('unsupported post schema or version')`;
  - `PhotoTrailError('unsupported photo-trail schema, algorithm or status')`;
  - `SyncStorageError('Invalid saved sync state (BatchFormatError)')`, from `tgdata/sync_store.py:230`, which this PR leaves unchanged.
- **Backfill:** it wraps the same way, `'Invalid backfill state ({})'` at `tgdata/backfill_state.py:249`. That was read, not run.
- **The rule as written:** `docs/daily_continuation.md:180-184`, `docs/backfill_runs.md:123-127`, `docs/backfill_state.md:331-333` and `docs/message_batch_v1.md:310-314`.
- **The desc's "fail clearly" promise** (User Value) is stated for batches.

**Severity:** Low
**Category:** Docs / operability
**Impact:** a rollback that skipped the rule can be misdiagnosed as corruption, and the state reset, rather than re-upgrading and acknowledging.
**NoobEng:** the store wraps any load failure in its own generic error type and keeps only the inner class name. So the clear version message of the batch layer is lost one level up.
**Affected areas:** the rollback paragraphs in the four docs above; the 0.1.8 release notes' rollback rule.

---

## Phase 3 — Selection

No Medium or High risk, so there is no mitigation tier to select and no box to tick. Under §7.3 the four Lows are recorded here and consciously left. The PR merges as is.

Future notes. These are optional, for a later change; none is a condition of this merge:
- **Low 1:** either say "a non-zero value requires `download_media`" in `docs/worker.md`, or refuse the key's presence without media. Either is a one-line change.
- **Low 2:** add one table-driven case per family (500 named and unnamed, −503 unnamed, the file-reference and location classes, `FILEREF_UPGRADE_NEEDED`) to `test_51`. Use the bare `GetFileRequest` as the local-raise stand-in. Drop or reword criterion 8's heartbeat clause.
- **Low 3:** one sentence in `docs/worker.md`'s Pacing: each mark under `FLOOD_WAIT_X` is a request sent while Telegram's wait is in force, so keep N small for the account's sake, not only for completeness. A code-level brake, such as ending the read on a second flood wait in one read, would reopen the maintainer's "no waiting, no bound" decision. It belongs with the live check's result.
- **Low 4:** in the rollback paragraphs, quote the 0.1.6 messages (`Invalid saved sync state (BatchFormatError)`, `Invalid backfill state (BatchFormatError)`), and name the recovery: upgrade again, acknowledge, then roll back.
