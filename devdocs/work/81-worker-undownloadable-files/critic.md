---
model: claude-opus-5-5[1m]
effort: unknown
---

# Critic — #81 plan (worker reads keep a refused file as a marked record)

**Verdict: IMPLEMENT AFTER FOLDING THESE IN**

Falsifier: one live worker read with `max_refused_files: 1` on each affected account, from the stuck position. It fails if the request right after the refused photo (the next file's `GetFileRequest`, or the next history page) is refused too, or if the connection drops. That would mean Telegram's refusal is not per file, and marking-and-continuing would not unstick the two groups.
Affordable now: no — it needs the maintainer's explicit go (no live tests without it) and exclusive use of each affected account's session (its normal reader stopped). It takes about one minute per account, and needs no code: `plan_probe.py`'s stand-in wrapper runs on the real worker.

Plan: `plan.md` (10 steps; steps 2–5 and 10 are not safe in nature). Inputs: `desc.md`, `triage.md`, `traverse/finding.md`, `plan_probe.py`, and this pass's `critic_probe_events.py`. Prompt: `dynamic_critic_prompt.md`.

## High-level summary

The plan's shape holds. The format learns a second accounting (a blob or a mark), and the version is derived from content at the single constructor every producer already uses. The containers follow through one helper. One guarded `try` at the file boundary marks only Telegram's own answer to that file's own request. The worker admits one strict parameter. Every premise the steps are built on was checked against the code, and the behavioural ones in the real composition:

- **The latest Telethon does not move anything.** Telethon 1.46.0, the latest on PyPI, is byte-identical to the pinned 1.45.0 in every file the plan depends on: `client/users.py`, `client/downloads.py`, `network/mtprotosender.py`, `client/telegrambaseclient.py`, `helpers.py`, `errors/rpcerrorlist.py`, `tl/functions/upload.py`. The request wrapping, the inert flood memory, the iterator's single timeout retry and every error class the predicate names are the same.
- **The predicate holds on every sender path.** The iterator sends through `client._call(self._sender, …)`, which wraps in `InvokeWithoutUpdatesRequest` for every sender: home data centre, exported senders for another data centre, and after `FileMigrateError`. The CDN path is unreachable, because `GetFileRequest` is sent without `cdn_supported`.
- **The class hierarchy behaves as the plan assumes.** `FloodPremiumWaitError` and `FrozenMethodInvalidError` are `FloodError`s, not `FloodWaitError`s, so they are excluded by class. `FilerefUpgradeNeededError` is an `AuthKeyError` with no verdict in `health._TABLE`. No name in the 30 `ServerError` subclasses or the 3 `TimedOutError` classes carries an account verdict.
- **Marking changes no health frames.** A refused file emits no health frame today, and none once caught (`critic_probe_events.py`), because downloads bypass the client's `__call__` hook where tgdata notes RPC errors.
- **Nothing outside the worker can reach the parameter.** `TgData.get_message_batch` and `AccountPool` build their options explicitly. The pool's strict source and the persisted sync and backfill paths never pass it.
- **Persisted state carries version 2 without code change.** Sync and backfill reload pending batches through `MessageBatch`, and both `_verify_media` functions skip a null blob. The repository's album receiver example accepts references mode only, so marks never reach it.

**The findings change no step's shape: 4 Medium, 2 Low, no High.** They are about what the checks prove and where consumers learn the new semantics:
1. The live check, the only test of the one behavioural premise offline tests cannot observe, is specified too narrowly (Risk 1).
2. Marks make re-observations differ, and relays are not told where they read (Risk 2).
3. "Unchanged for everyone who does not opt in" is checked against the new code itself (Risk 3).
4. The worker test harness cannot express the cap test as written (Risk 4).

## Premise Inventory

Ranked by waste if false.

### P-A — Telegram's refusal is per file: the read's next requests are answered right after it
- **Premise:** after the stuck photo is refused and marked, the same read's next `GetFileRequest` (another file) and its next history page are answered normally on the same connection.
  - For the flood-wait signature, this means Telegram's 3–9 s wait applies to that file, not to the method for the whole account.
  - For the 503 signature, it means the proxied WebSocket connection stays usable after about 20 s of timeouts.
- **First dependent step:** 4. Its continuation, the mark-then-next-file behaviour, is the feature's whole value.
- **Waste if false:** step 4's continuation policy and its step 6 tests. Steps 1–3, 5 and 8 survive, because the format, containers, parameter and most docs do not depend on it. The issue's purpose would fail: the groups would not move, and at the cap the read would fail as today.
- **Test scheduled at:** step 10, after everything is built.
- **Cheapest earlier test:** the same live read before step 4, as a no-code probe (`plan_probe.py`'s stand-in wrapper on the real worker). It costs about one minute per account, plus the maintainer's go and exclusive session use, so it is not affordable now.
- **Coverage:**
  - [#79's live evidence](https://github.com/karaposu/tgdata/issues/79#issuecomment-7261590440) is real accounts and real Telegram. It shows the same photo failing on both accounts, 7 consecutive flood waits answered on one connection, and 14 consecutive 503s answered over about 137 s on the other. So the connection survives repeated refusals.
  - On the WebSocket account, three neighbouring photos downloaded on the same connection, but *before* the refusal. Nothing has observed a different file requested *right after* a refusal, inside its wait window.
  - `plan_probe.py` case A/B shows Telethon itself sends the next file. That is non-covering for Telegram's behaviour, because the fake sender supplies the answer.
  - **Status:** partially covered; the residual is Risk 1.

### P-B — A refused file reaches the engine as the original server answer, carrying the sent wrapper
- **Premise:** the exception at `download_blob` is Telegram's answer object, with `request` = the sent `InvokeWithoutUpdatesRequest(upload.GetFileRequest)`. A local raise has a bare request or none.
- **First dependent step:** 4.
- **Waste if false:** steps 4 and 6.
- **Test scheduled at:** done during planning (`plan_probe.py`), and pinned at step 6.
- **Cheapest earlier test:** none needed; closed.
- **Coverage:**
  - `plan_probe.py` uses real Telethon `_call` and the download iterator, with the network forbidden.
  - test_37 `test_real_sender_attaches_the_sent_request` shows the real `MTProtoSender` attaching exactly the sent object.
  - Code reading confirms the wrap on every sender path, and Telethon 1.46.0 is identical.
  - The behavioural half (Telegram answers with an RPC error rather than dropping the connection) is covered live by #79: flood waits with seconds, and 503 `Timeout` answers.
  - **Status:** closed.

### P-C — The strict client's flood memory stays inert, so the next file is really sent
- **Premise:** Telethon's local pre-check never refuses the next `GetFileRequest`.
- **First dependent step:** 4.
- **Waste if false:** none for correctness. A local raise has a bare request and never marks, so it would fail the read as today.
- **Test scheduled at:** done (probe A/B: the memory key is `0xbf9459b7`, the wrapper's id), and pinned by a step 6 canary.
- **Coverage:** code in 1.45.0 and 1.46.0, plus the probe. **Status:** closed.

### P-D — Unmarked values keep their exact identity
- **Premise:** with no mark, every batch, prefix, post and view is byte-identical to 0.1.6.
- **First dependent step:** 2.
- **Waste if false:** steps 2–3, and identity for every consumer.
- **Test scheduled at:** step 1, before step 2, which is the right order.
- **Cheapest earlier test:** step 1 itself.
- **Coverage:** by construction (version computed from content) and step 1's golden of constructed values. The real worker and engine download path is compared only new-against-new, which is Risk 3.

### P-E — A 0.1.6 reader refuses version 2 with the clear error
- **Premise:** old validators say "unsupported message-batch schema or version".
- **First dependent step:** 8, the consumer-first docs.
- **Waste if false:** the docs' claim.
- **Coverage:** code. `_validate_document` checks the version before anything else (`message_batch.py:175`), so a v2 batch never reaches record validation in 0.1.6. **Status:** closed; it is also tested by the inlined 0.1.6 check in step 6.

### P-F — Marking changes no health frames or heartbeats
- **Premise:** catching the error leaves health reporting unchanged.
- **First dependent step:** 4.
- **Coverage:** `critic_probe_events.py`. A refused file gives `events == []`, both today (the read fails) and when caught. Downloads call `_call` directly, past `connection_engine`'s `__call__` hook (`health.note_rpc_error`). **Status:** closed; Risk 4 pins it in a test.

**Rule check:** P-A has an earlier test that is not affordable now (a human gate), so the verdict is not REORDER. P-B through P-F are closed. When the go is given, run P-A's test before step 4 if implementation has not reached it. Steps 1–3 do not depend on it.

## Restart Check

| Observed failure | Established mechanism | Design element that addresses it |
|---|---|---|
| Every worker read of group 1 failed for four weeks on one photo: 7 consecutive `FLOOD_WAIT_X` of 3–9 s at offset 0 (TCP account) | Telegram refuses that file's `GetFileRequest` on every attempt. The strict client raises at once. `BatchEngine` ends the read, and `partial_result` stops before the file (#79 live evidence plus code) | Step 4: the predicate (`FloodWaitError`, with the sent wrapper around `GetFileRequest`) marks it under `max_refused_files`; step 2: the marked record is complete data and `next_after_id` passes it |
| Every worker read of group 2 failed the same way: 14 consecutive 503 `Timeout`s of about 7.3 s (WebSocket over a proxy) | Telegram times out that file's `GetFileRequest`. Telethon retries once and then raises the original (#79 live evidence plus `plan_probe.py` case C) | Step 4: the predicate includes the `TimedOutError` family, and the mark names `Timeout` |
| #79's tolerance (wait out the refusal and retry) did not rescue either file | The refusal is per file and persistent; waiting changes nothing (#79 live evidence) | Nothing waits; marking replaces waiting (desc Scope, step 4) |
| 42 failed reads: no read could get past the file | The cursor never passes a failed attachment (`docs/worker.md`, `batch_engine` `:246-251`) | Steps 2 and 4: a marked record advances the cursor like any complete record |

No empty cells.

## Inherited Lessons

| Lesson (desc: "Where this contradicts the issue body", and #79) | Step in the plan's sequence that satisfies it |
|---|---|
| No tolerance: #79 is closed, and waiting does not obtain the file | Step 4 marks at the first server refusal and builds no wait. Telethon's own single timeout retry is unchanged (step 6 canary) |
| No give-up timer: mark on Telegram's own refusal, with a caller-set cap | Step 4 (predicate and cap); step 6 tests the cap |
| No tolerance bound: what fails is decided by who answered about what | Step 4's exclusions; step 6 tests each exclusion before the docs (step 8) or the release |
| One media key, `not_downloaded: {reason, error}`, with no request name | Step 2 |
| Version 2 only when used; unmarked values unchanged | Step 1's golden is captured *before* step 2 changes the format. The real-composition half is Risk 3 |
| Size cap deferred | No step adds it |
| No re-fetch API; the one-message read is documented | Step 8 |
| Worker `read_batch` only; `get_message_batch`'s ordinary client cannot surface the refusal | Step 5 only; step 9 checks that the other surfaces are untouched (confirmed by this pass: no `**options` leak) |
| #79: the offline fake sender supplies Telegram's answers, so live behaviour needs a live check | Step 10. The lesson is satisfied for P-B (closed live by #79), but only partly for P-A, which is Risk 1 |

## Declared execution blockers (preconditions, not risks)

- **Step 10, live check:** the maintainer's explicit go, plus exclusive use of each affected account's session (its normal reader stopped). Status: OPEN.
- **Release 0.1.8:** the separate release step after merge (`__version__` plus the exact-version assertions in test_42, test_43, test_45 and test_46). It is not part of this PR.

---

## Risk 1 — The live check is the only test of the premise offline tests cannot observe, and it is specified too narrowly

**Risk**

*Plain.* The whole point of this change is that, after the one photo Telegram refuses is set aside, the same read carries on and fetches the messages and files that follow. Offline tests can show that the program sends the next request. They cannot show how Telegram answers it, because a stand-in plays Telegram. The live evidence so far shows neighbouring photos downloading *before* the refusal, never a different file requested *right after* it. One of the two refusals is a "wait a few seconds" answer, and services often apply such a wait to the whole kind of request, not to one file. If that is what Telegram does here, the next file is refused too, and the read fails just as it does today. The plan's single live check reads one group on one account, so the second account, which fails differently over a different kind of connection, would never be checked for real. And the check does not say what result would count as failure.

*Precise.* Desc criterion 15 and plan step 10 call for one worker `read_batch` with `download_media: true` and `max_refused_files: 1`, asserting the mark names `FLOOD_WAIT_X` or `Timeout` and that later reads continue. Two gaps:
1. **Only one signature is observed.** Triage watch-for 1 says both are needed: `FLOOD_WAIT_X` over TCP on one account, 503 `Timeout` over the proxied WebSocket transport (`websocket_transport.py`, `ws_stream.py`) on the other.
2. **The next requests are not recorded.** What the *next* `GetFileRequest` (and the next `messages.GetHistoryRequest` page) receives inside the refused photo's wait window is not recorded. Under the design, step 4 sends it immediately: the strict client's flood memory is inert (P-C), and nothing waits. A refused next file becomes a second mark under N ≥ 2 (a healthy file skipped), or the cap's failure under N = 1.

On the 503 account the next request follows about 20 s of Telethon's own sleeps and two server timeouts. #79 shows the connection survives repeated 503s for the *same* file, but not a different request after them.

**Severity:** Medium
**Category:** Live verification / Premise
**Impact:**
- The feature ships and does not unstick one or both groups.
- Under N ≥ 2, healthy files following a refusal are silently marked.
- The failure would be found only after release, in production reads.

**NoobEng:** Everything up to step 9 runs against a fake Telegram that answers whatever the test scripts. The only unknown left is a property of Telegram itself: is this refusal about one file, or a short rate limit on the whole download method? Only a real read can tell, and the plan's live read asks too little of it.

**Affected areas:** step 10; step 4's continuation (whether the next request is sent at once); `docs/worker.md`'s pacing advice; the two affected relays.

### Mitigation — Quick
Keep step 10 as written: one read on whichever affected account is available, noting the other as untested.

- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —

### Mitigation — Robust
Make step 10 a defined experiment, run on each affected account. Each run is one worker read, with `max_refused_files: 1`, from the stuck position, with that account's reader stopped.
- **Record** for each run:
  - the mark and its error name;
  - what the next file's `GetFileRequest` and the next history page received, and when relative to the refusal;
  - whether the connection stayed up.
- **Pass:** the next file downloads and the read continues, on both accounts.
- **Failure:** the next file is refused, or the connection drops after the refusal. Either reopens step 4's continuation: honour the returned wait before the next request, bounded, using `heartbeat_sleep`, which exists for waits tgdata chooses. Docs and tests are written to match.
- **Timing:** state that the experiment can run as a no-code probe (`plan_probe.py`'s stand-in wrapper on the real worker) as soon as the go is given, before step 4 if implementation has not reached it.
- **Records:** results go into the work folder with no group or account names.

**Why this is robust:** it observes the one open behavioural premise in the real composition, for both observed signatures and both transports, with a pass/fail defined in advance. It costs about a minute per account.

- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* No class beyond this instance can be closed now. The long-term pacing rule would also serve the pool, but it reopens a decided boundary (no waiting, desc Scope) and depends on #80's deadline, so it fails the size gate. This fix closes the instance with almost no code: one experiment per account, with a pass/fail defined in advance and a named consequence (step 4's continuation reopens). It runs under step 10's existing execution blocker, the maintainer's go, and runs earlier as a no-code probe if the go arrives before step 4.
*For future:* —

### Mitigation — Long-term
A bounded pacing rule in `BatchEngine` for every strict reader: after a marked `FLOOD_WAIT_X`, wait the returned seconds, within a read deadline, before the next request. Decide it together with #80's read deadline, and re-verify it with a sanitised live canary after Telethon or transport upgrades, each run under the maintainer's go.

**Why this is long term effective:** pacing becomes a property of the engine rather than an assumption about Telegram. The pool (`attempt_timeout`) and a future read deadline would share one rule.

- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* Revisit with #80's read deadline, and with exposing marks on the pool, where `attempt_timeout` meets about 20 s per refused 503 file: one engine-level pacing rule for every strict reader. It needs the maintainer to reopen "no waiting of any kind". The robust experiment survives it, so this is a future improvement, not prerequisite work.

---

## Risk 2 — Marks make re-observations of the same message differ, and relays are not told where they read

**Risk**

*Plain.* After this change, two reads can describe the same message differently:
- once as "file not downloaded: Telegram refused it", and later with the file downloaded;
- or with a different refusal name, when another account or connection reads it.

The tool's album helper, which groups photos posted together into one post, and its photo-trail helper both refuse any message whose saved description differs from a new one, by design. A program that reads a range, crashes before recording its position, and then reads the same range again, instead of replaying the reply it already had, gets a different description and is refused. It is refused not once but on every later try, because the file now downloads each time. The groups this change is meant to free could get stuck again, one layer down. The rule that prevents this, "replay the saved reply, do not re-read", is written only in the album documentation. The plan's notes go there too, while the people running readers read the worker documentation.

*Precise.*
- **The refusals:**
  - `album.assemble_albums` raises `AlbumAssemblyError('conflicting observations of a member')` when `members[row['id']] != row`;
  - `photo_trails.fold_photo_trails` raises `PhotoTrailError('conflicting current observations of a post')`.
- **What now differs.** A record with `media.not_downloaded = {'reason': 'refused', 'error': 'FLOOD_WAIT_X'}` differs from:
  - (a) the same record with `blob` set and no mark, when a transient refusal later succeeds;
  - (b) the same mark with `error: 'Timeout'`, from another account or transport.
- **Why this is new.** Today a download-mode observation of an unedited message is deterministic (a content-addressed blob), so a re-read after a crash happens to work. `docs/album_assembly.md` ("Updates, replay and conflicts") already says that re-fetching overlapping history differs from replaying a saved batch. `docs/worker.md` says nothing about it.
- **What the plan does.** Step 8 adds a "re-fetch conflict note" to the album and photo-trail docs only. Step 6 tests the mark-to-blob conflict, but not idempotent replay of an identical marked batch, and not the cross-account name difference.
- **Decided, so not the issue.** Desc criterion 10 keeps conflicts unchanged. The gap is where consumers learn the rule and what pins it.
- **When it fires:** `max_refused_files ≥ 1`, a file is marked, and the same range is read again before the earlier reply was committed.
- **Related (Risk 6):** a mark does not carry the wait seconds, and also results from a stale photo file reference.

**Severity:** Medium
**Category:** Observation semantics / Consumer contract
**Impact:**
- A relay's album or photo-trail receiver refuses permanently after a crash and re-read.
- Opted-in relays gain a new kind of stuck state.
- Operators misread a conflict as corruption.

**NoobEng:** Each batch is a signed snapshot, and downstream stores refuse two different snapshots of the same row. Marks are a legitimate source of different snapshots. So the rule "persist the reply, replay it after a crash", which was good practice, becomes load-bearing for anyone who opts in.

**Affected areas:** worker relays that assemble albums or photo trails; `docs/worker.md`, `docs/album_assembly.md`, `docs/photo_trails.md`; test_51.

### Mitigation — Quick
Keep step 8's single note in the album and photo-trail docs: a re-fetched member conflicts.

- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —

### Mitigation — Robust
In `docs/worker.md`'s media section, where relay authors read, state:
- **The relay rule:** persist the reply before acting on it; after a crash, replay the saved reply rather than re-reading the range. A re-read of a range that held marks is a new observation, which album and photo-trail assembly may refuse: a mark later seen as a blob, or a mark with another error name from another account or transport.
- **What a mark does not tell** (folds in Risk 6):
  - it carries no wait seconds, so an account-wide wait can mark a healthy file;
  - a stale photo file reference marks too;
  - a one-message side read usually obtains such a file.

Cross-link it from the album and photo-trail notes.

Pin it in test_51:
- replaying the identical marked batch through `assemble_albums` and `fold_photo_trails` is idempotent (same `revision`);
- the same member with a blob is refused;
- the same mark with a different `error` is refused.

**Why this is robust:** it closes the instance where it happens, in the consumer's flow, with the behaviour pinned. It needs no format or API change.

- [x] selected   - [ ] elegant   - [x] last_resort

**Note**
*Why chosen:* Taken because the better fix is blocked. The supersede rule contradicts desc criterion 10 ("conflicts unchanged"), which the maintainer decided on 2026-11-30, and dropping `error` changes the decided mark shape. This fix still closes the instance where it happens: the relay's flow in `docs/worker.md`, plus tests pinning replay idempotency and both conflict cases. It survives the long-term fix, because the replay rule stays true.
*For future:* —

### Mitigation — Long-term
One narrowly defined supersede rule, shared by album and photo-trail assembly: a member whose prior observation holds a mark may be replaced by an otherwise-identical observation with a blob, never the reverse. Optionally, also drop the account-dependent `error` from the record, leaving the error name to #82's diagnostics.

**Why this is long term effective:** one helper removes the whole class of mark-induced conflicts in every container that compares observations.

- [ ] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* The better answer. There are two genuine instances: `assemble_albums`' member equality and `fold_photo_trails`' post equality. One member-level `_supersedes(prior, new)` helper (mark to blob only) serves both, in files this plan already touches. It is blocked on the maintainer reopening criterion 10, and optionally the mark's `error` field. Revisit if relays report mark-induced conflicts after 0.1.8, or with the re-fetch question.

---

## Risk 3 — "Unchanged for everyone who does not opt in" is checked against the new code itself

**Risk**

*Plain.* The change promises that anyone who does not use the new option gets exactly the same output as before, byte for byte. That is what keeps saved data and identifiers valid. The plan's worker checks run the new program twice, once with the option missing and once set to zero, and compare the two runs with each other. That proves they agree, not that either matches what the previous release produced. The plan's one before-and-after comparison uses hand-built values, not a real read through the worker with files. A slip in the new download code that changed unmarked output would not be caught by the test meant to catch it.

*Precise.*
- **What step 1 pins:** goldens from fixed record dicts, built through `MessageBatch._from_records`/`from_json`, `_interrupted_prefix`, `assemble_albums` and `fold_photo_trails`.
- **What step 6 item 2 compares:**
  - "with the parameter absent or 0, the worker frames are byte-identical to the same read on the same fixture";
  - "an opted-in read that refuses nothing returns the identical `batch_id`".

  Both are new-against-new.
- **What the desc promises:** criteria 1, 5 and 9 say "as today's code produces" and "byte-identical to today's".
- **Existing coverage:**
  - test_19's `GOLDEN` pins references mode end-to-end through `get_message_batch`;
  - no existing test pins download-mode bytes through `BatchEngine` or the worker (test_49 checks files, cursors and prefixes).
- **What would slip:** a regression in step 4's rewritten download block for unmarked records (validation order, record mutation, version derivation in `_from_records`, a mark key written as null) that still passes validation.

**Severity:** Medium
**Category:** Value identity / Test coverage
**Impact:** an identity change for unmarked batches goes unnoticed. Saved manifests (`<batch_id>.json`), persisted pending batches and receivers' accepted-input markers would then mismatch across the upgrade.

**NoobEng:** `batch_id` is a hash of the whole payload. Any byte that changes, even an added null key, makes "the same read" produce a different identifier, and every store keyed on it sees a new observation. The only proof that nothing changed is a value recorded from the old release.

**Affected areas:** step 1, step 6; `batch_engine._fetch_batch`, `message_batch._from_records`; test_19, test_49, test_51.

### Mitigation — Quick
Keep the new-against-new comparisons as planned.

- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —

### Mitigation — Robust
In step 1, still on unmodified code, also run two real reads and record each one's canonical JSON SHA-256 and `batch_id` as constants:
- test_49's media fixture through the real worker (`value['data']`);
- test_19's download fixture through `get_message_batch`.

After the change, assert both with the parameter absent, at 0, and at ≥ 1 with no refusal.

**Why this is robust:** it compares against the previous release in the real composition, Telethon's iterator with real files, for the exact promise the desc makes. It costs a few lines per value, in a step that already exists.

- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* The class exists: worker frames, sync, backfill and pool state encodings, posts and views all carry "unchanged" promises, and one capture mechanism would serve them. But the long-term harness touches many suites this plan does not, so it fails the size gate. This fix closes this plan's promise against the previous release, in the real composition, for a few lines inside step 1, so it has the best ratio. It survives the long-term harness.
*For future:* —

### Mitigation — Long-term
A release-golden harness. It captures every wire and persisted value per release (worker result frames minus instance fields, sync and backfill state encodings, pool state, posts, views), and every later release asserts them.

**Why this is long term effective:** every future format change inherits a before-and-after check without anyone remembering to write one.

- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* A release-golden harness, captured at each release tag, would give every later format change a before-and-after check automatically. Worth its own task, ideally before the next format change; this plan's step 1 constants can seed it.

---

## Risk 4 — The worker test harness cannot express the cap test as specified

**Risk**

*Plain.* The most important new test checks the rule that, when a second refused file appears in one read with the limit set to one, the read ends with *that second file's own* error and keeps the first file's mark. To be meaningful, it needs two files that fail with two errors it can tell apart. The existing test setup can make only one file fail, and it hands the same error object to every failing request. Written on it, the test cannot tell which refusal ended the read, so it would pass even if the code re-raised the wrong one. The plan also re-creates a check that already exists. And it never pins one behaviour this change must not disturb: setting a file aside produces no health report.

*Precise.*
- **The harness:** test_49's `configure_media` serves two messages (photo `9001`, video `9002`). It fails only `r.location.id == item.fail_asset`, with the single `item.file_error` object, which is reused for every send.
- **What the criterion needs:** criterion 7 requires that the (N+1)th refusal "re-raises the original exception object" and that `partial_result` holds the earlier marks. Step 6 item 2 says "cap exceeded (two refused files, `max_refused_files=1`)" and "reuse test_49's `configure_media` harness", with no extension. Showing "mark, then the following file downloads" and "a later refusal exceeds the cap" in one read needs a third downloadable message.
- **The duplicated canary:** step 6 item 5's first canary ("a file-chunk error carries `InvokeWithoutUpdatesRequest(GetFileRequest)` via the real `MTProtoSender`") is test_37's existing `test_real_sender_attaches_the_sent_request`.
- **The missing pin:** nothing asserts `events == []` for a marked read. Triage watch-for 9 and P-F say "the reason is the only diagnostic", and `critic_probe_events.py` confirms it today.

**Severity:** Medium
**Category:** Test coverage / Plan detail
**Impact:**
- Criterion 7 passes vacuously, so a wrong-error re-raise or a lost first mark could ship.
- A duplicate test drifts from its original.
- A future change that starts emitting health frames for marks goes unnoticed.

**NoobEng:** "Is it the same object?" only proves something when the candidates are different objects. With one shared error instance, `raised is error` is true whichever refusal was re-raised.

**Affected areas:** test_49's `configure_media`, test_51, the smoke-test README; criteria 7, 8 and 12.

### Mitigation — Quick
Write the cap test with both assets failing on the shared error, and assert only the type and `ok: false`.

- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —

### Mitigation — Robust
Extend `configure_media` with two optional pieces:
- a per-asset mapping, `item.file_errors = {asset_id: error}`, falling back to `fail_asset`/`file_error` so every existing test_49 test is unchanged;
- a third downloadable message.

In test_51, assert:
- `raised is file_errors[second_asset]`;
- `partial.messages[0]['media']['not_downloaded']['error'] == 'FLOOD_WAIT_X'`;
- `partial.version == 2`;
- that the file after the first mark was downloaded;
- `events == []` for a marked read.

Cite test_37's real-sender test as the first canary instead of copying it.

**Why this is robust:** it makes criterion 7 falsifiable and pins the health contract, with a local, backward-compatible fixture change.

- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* No genuine class. test_37 scripts failures per request name and test_49 per asset, so one (request, asset, attempt) layer would need per-case branches, and long-term collapses into robust. This fix is a backward-compatible fixture extension, plus the assertions that make criterion 7 falsifiable and pin the no-health-frame contract.
*For future:* —

### Mitigation — Long-term
One general fake-sender scripting layer, keyed by request, asset and attempt, shared by test_37, test_49 and test_51.

**Why this is long term effective:** every future per-file or per-attempt behaviour test gets it without another ad-hoc fixture field.

- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —

---

## Risk 5 — Validator and parameter details to settle while implementing steps 2, 3 and 5

**Risk**

*Plain.* A few small decisions in the new checks are left loose in the plan: which field sets are allowed, which of two ways a photo view's version is worked out, a pattern defined twice, and the bound on the new option when the read size is not given. None changes the design, but each is a spot where two reasonable implementations differ.

*Precise.*
- **Step 2, the key sets.** The allowed media key sets are `_MEDIA_KEYS` always, plus `_MEDIA_KEYS | {_MARK}` when `marks=True`. The mark-under-v1 refusal (`'file marks require a version-2 value'`) must be checked before `_keys`, or it surfaces as "missing or unsupported fields". Either is a `BatchFormatError`; test_19 asserts only the type.
- **Step 3, the view version.** Derive it from the embedded posts' versions (`2 if any post version is 2`), rather than the plan's "members or posts' versions". Pick one.
- **Step 2, the name pattern.** `_ERROR_NAME` duplicates `worker_protocol._NAME`. Keep one definition, or note the duplication.
- **Step 5, the bound.** `max_refused_files ≤ limit` must use the effective `limit`, which defaults to 200 when absent.
- **Criterion 4 against the plan.** The producer writes only names from `health._TELEGRAM_NAMES`. The validator accepts any bounded identifier, which keeps the wire format independent of the installed Telethon's error list. That is right; the docs should tell readers to treat `error` as an opaque bounded name.

**Severity:** Low
**Category:** Plan detail
**Impact:** small inconsistencies in error messages or bounds.
**NoobEng:** the validators are the format's contract; ambiguity here becomes a portability difference between producers and consumers.
**Affected areas:** `message_batch.py`, `photo_trails.py`, `worker_protocol.py`.

---

## Risk 6 — What a mark means is broader than "Telegram refuses this file"

**Risk**

*Plain.* A mark is written for any of Telegram's refusals of the file's download request. That includes refusals that are not about the file itself: a short rate limit on the whole account, or a photo whose download reference went stale during a long read, which re-reading the message would fix. The mark does not say how long Telegram asked to wait, so a consumer cannot tell these apart from a truly stuck file.

*Precise.*
- **File references:** Telethon's iterator refreshes references for documents only (`_DirectDownloadIter._request`, which re-raises for photos), so `FILE_REFERENCE_*` on a photo marks.
- **Account-wide waits:** an account-wide `FLOOD_WAIT_X` on `GetFileRequest` marks the first N files under the cap.
- **No seconds:** the mark has no wait seconds, by decision (criterion 4). Only the cap's failure frame carries `wait_seconds`.
- **Decided:** the inclusions are criterion 8 and there is no bound. The consumer-facing explanation is folded into Risk 2's robust mitigation.

**Severity:** Low
**Category:** Observation semantics / Docs
**Impact:** consumers treat a recoverable condition as a stuck file; healthy files are skipped in one observation.
**NoobEng:** the mark records *that* Telegram refused, not *why*; the why lives in #82's diagnostics.
**Affected areas:** `docs/worker.md`, `docs/message_batch_v1.md` (the version-2 section).
