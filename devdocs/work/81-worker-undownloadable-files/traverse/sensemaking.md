# Sensemaking — issue #81

## User Input

devdocs/work/81-worker-undownloadable-files/traverse/_branch.md — inputs also in that folder: articulate_simple.md, surfacing.md (with ../triage.md as its prior artifact), articulate_warm.md (the settled re-anchored framing; use its committed MQ2, its refreshed considered articulations, and its content-conflict on the blob-iff-downloadable rule). Worktree .worktrees/81. SAVE the output as devdocs/work/81-worker-undownloadable-files/traverse/sensemaking.md. Public repo: no absolute local paths, no private names.

---

## SV1 — Baseline understanding

Add a field to a media record meaning "this file could not be downloaded", plus a reason. Let the worker's media read carry on instead of failing. Opt-in, probably for the worker only. The open questions look like field naming and versioning.

---

## Phase 1 — Cognitive anchor extraction

### Constraints
- **C1. The v1 rule.** v1 validation is total and exact.
  - **The blob rule:** in `download` mode a downloadable record must have a blob (`_validate_record` `:144-147`).
  - **Exact keys:** `_MEDIA_KEYS` admits exactly seven keys, and the v1 doc says "There are no additional keys in v1".
  - **One version:** `VERSION == 1`, and any other version is refused with "unsupported message-batch schema or version".
- **C2. Identity.** `batch_id` is the SHA-256 of the canonical payload. A batch that contains no new state must keep its exact bytes and id; changing every record's bytes would re-identify every saved observation.
- **C3. No waiting and no retrying.** The strict owned client raises the first wait or server error as itself (`users._call` with `flood_sleep_threshold=0`, `request_retries=0`, `raise_last_call_error=True`). Tolerance is closed (#79). A single read gets one observation of a file.
- **C4. Persisted pending batches are revalidated on every load:**
  - in sync state (`sync_store._decode`);
  - in backfill state (`backfill_state._record`).

  Whatever a newer tgdata writes, an older one must refuse cleanly.
- **C5. Album assembly refuses changed members.** It compares members by full record equality and refuses any changed observation, with no "last value wins".
- **C6. These still fail the read:**
  - account verdicts;
  - waits or errors on non-file requests;
  - connection cuts;
  - local storage and budget errors.
- **C7. One engine, persisted policy.** `BatchEngine` is the single strict reader for the worker, `get_message_batch`, the pool, sync and backfill. Sync and backfill persist their media policy: `media_mode` at enrolment, and `BackfillStartRequest`.
- **C8. Telethon 1.45.0 only; Python 3.11+.**
- **C9. Bounded, sanitised vocabularies only:** no exception text or paths in records or wire output (`describe_error`, `_TELEGRAM_NAMES`).
- **C10. Strict job parameters.** Worker job parameters are validated against an exact allowed set (`worker_protocol._parameters`).

### Key insights
- **K1. Two facts, one accounting.** The format already separates the two facts:
  - `downloadable`: the observation has a supported Photo or Document attachment;
  - `blob`: the download outcome.

  The blob rule is the *accounting* rule: in download mode every downloadable attachment's outcome must be stated. Today the only statement is a blob. A mark would be a second, explicit statement of the outcome.
- **K2. Records travel without their envelope.** `TelegramPost` and `PhotoTrailView` validate members with the same `_validate_record(member, media_mode)` and have no batch envelope, and the pool's capture holds bare records. So any statement about a member's file must live *inside the media record*, or those containers cannot validate it.
- **K3. A mark is an observation fact, not a verdict.**
  - **One read sees one answer.** A single strict read gets one answer per file chunk (C3), so it cannot know whether a failure is permanent.
  - **Stuck-ness was established across reads.** #79's "stuck for four weeks" came from cross-read memory: 42 failed reads.
  - **So the honest in-read statement** is "not obtained in this observation, because Telegram answered X".
- **K4. The house precedent: version only when used.**
  - **The sync state:** `sync_store._State.encode` writes v2 only when a window exists, else v1, and `_decode` accepts both.
  - **The login checkpoint:** `LoginFlow` adds `transport` to its binding hash only when it isn't the default.

  Old data keeps its exact bytes, and only data using the new feature carries the new version.
- **K5. The flood-wait memory is inert on strict clients** (by reading `users.py:44-60` and `:110-114`).
  - **What Telethon stores:** after a flood wait it stores the wait under `request.CONSTRUCTOR_ID`. On a strict client (`receive_updates=False` → `_no_updates=True`), that request is the `InvokeWithoutUpdatesRequest` wrapper.
  - **What it checks:** the pre-check before the next send looks up the *inner* request's constructor id, so it never matches.
  - **Consequence:** marking a flood-waited file does not make the next file's `GetFileRequest` fail locally; it is really sent. This is load-bearing for "mark one file, carry on", and it relies on Telethon internals, so a canary test must pin it.
- **K6. The cost per stuck file:**
  - **Flood-wait dialect:** about 0.3 s, a single answered chunk request.
  - **503 dialect:** about 16 s. Telethon's iterator retries a timeout once itself, so it is 7.3 s + 1 s + 7.3 s.

  Bounded and short, but enough to matter against the pool's 30 s `attempt_timeout` and #80's future deadline.
- **K7. Re-fetch already exists as a primitive.** A one-message read (`after_id = id − 1`, `limit = 1`, download on) re-observes exactly that message with a fresh file reference. The result is a new observation with a new `batch_id`. No new API is required to fetch a marked file again.
- **K8. The failing message's id is not reported today.** `partial_result.next_after_id` names the last *complete* record, not the message whose file failed. A caller-supplied skip list keyed by message id would need the read to name the failing id: a further protocol change.

### Structural points
- **S1. The download step** in `BatchEngine._fetch_batch` (`:230-236`): `download_blob(writer=client.download_media)`, then `_validate_record(record, mode)`. This is the only place a mark can be made.
- **S2. The error at that point** is the original exception.
  - **Its request:** for a Telegram answer, `owned_health._request_key(error.request)` names the innermost request (`upload.GetFileRequest` for a chunk).
  - **Its verdict:** `health.classify` gives its health verdict.
- **S3. The validation chain:** `_validate_record` is shared by `MessageBatch`, `TelegramPost` and `PhotoTrailView`, and indirectly by the sync and backfill state decoders.
- **S4. The exposure points for an opt-in:**
  - `BatchEngine.fetch_batch(**options)`;
  - `TgData.get_message_batch` (its keyword arguments);
  - the worker's `read_batch` parameters;
  - `AccountPool._read` (passes options through);
  - sync and backfill (persisted policy).

### Foundational principles
- **P1. Strict by default.** Every wait and error surfaces unless a caller explicitly asks otherwise (the owned-operation design).
- **P2. No silent absence.** A value never claims less than it observed, and never hides what it did not obtain.
- **P3. Observations are immutable.** A saved observation replays unchanged; a fresh read is a new observation (`docs/message_batch_v1.md` delivery section; `daily_continuation` "never downgrades").
- **P4. Fail closed, with intended refusals.** An unsupported input is refused with an error naming *why*.
- **P5. Tgdata reads; the caller decides scheduling, retry and progress** (`docs/worker.md` opening).

### Meaning-nodes
- **"not obtained"**: an outcome of one observation;
- **"refused"**: Telegram answered the file's own request with an error;
- **"stuck"**: a cross-read verdict, owned by whoever remembers;
- **"accounted for"**: the blob rule's purpose;
- **"different observation"**: re-fetch, and album conflict.

### SV2 — Anchor-informed understanding

The task is not "add a field". It is to give the batch format a second way to **account for** a downloadable attachment's outcome (K1). That way must live inside the record (K2), say only what one observation saw (K3), and leave every batch that never uses it byte-identical (K4).

Two non-obvious mechanics hold the design up:
- **K5:** a flood-waited file doesn't poison the next file on strict clients.
- **K8:** a caller-driven skip list needs a failing-message id the protocol doesn't report.

So "who decides stuck" is not a free choice. The in-read mechanism is cheap and safe; a caller-supplied list is not.

**Meta-inspection after SV2:**
- **H4 (concept names):** "mark" is the user's word ("marked message"), and the field name is still open. "unavailable" and "stuck" are verdict words that K3 rules out for an in-read fact. Tested in Phase 3, A12.
- **H5 (motivating examples):** two photos, two dialects. The pattern is wider: any kind, other dialects. Tested in Phase 3, A13.

---

## Phase 2 — Perspective checking

- **Technical / logical.**
  - **The mark is decided at S1, from S2's facts.**
  - **Classifying the error is the delicate part:**
    - an `RPCError` whose innermost request is `upload.GetFileRequest` is Telegram's answer about the file;
    - a `ConnectionError`, `IncompleteReadError`, an asyncio `TimeoutError`, or a local `OSError` or `BatchStorageError` is not.
  - **New anchor T1:** the crisp test is "Telegram answered this file's own request with a refusal". It is kind-agnostic, and needs no list of dialects.
  - **New anchor T2:** `FloodPremiumWaitError` (`FLOOD_PREMIUM_WAIT_X`) on a file request means the *account's* download speed is limited. It is pacing, not the file, so it must fail the read, like account verdicts.
- **Human / user (the relay operator; a library caller).**
  - **The relay operator wants the group moving again,** without bespoke logic.
  - **A library caller in download mode** expects every downloadable file to have a blob.
  - **New anchor U1:** both are served by an opt-in flag that the relay may simply keep on. A caller who doesn't ask sees no change.
- **Strategic / long-term.**
  - **#80's deadline** will bound reads in time, and **#82** will add diagnostics; a mark's reason must be readable by both.
  - **Sync, backfill and the pool** may want marks later.
  - **New anchor G1:** put the capability in `BatchEngine` (the single reader), so later surfaces adopt it by passing one option. Only the *exposure* is scoped in #81.
- **Risk / failure.**
  - **False marks:** a transient 503 or ordinary pacing can mark a healthy file. Under opt-in this is the caller's chosen trade; the mark names the error, and K7 re-fetches it.
  - **Every file marked under pacing:** if Telegram paces the account's downloads with plain `FLOOD_WAIT` on each file, opt-in marks every file in the batch.
  - **Rollback:** an older tgdata refuses a persisted v2 pending batch (C4).
  - **Upgrade order:** a consumer that can't read v2 must not opt in.
  - **Album conflicts:** a re-fetched member differs from its marked observation (C5).
  - **New anchor R1:** "every file marked" is the one risk an in-read rule cannot see. A guard is a candidate, to be tested in Phase 3.
- **Resource / feasibility.**
  - **One engine change, validator changes in one module, one worker parameter.**
  - **New anchor F1:** the version-only-when-used write is the same small, proven pattern as `sync_store`'s.
  - **New anchor F2:** about 16 s per stuck 503 file; two of them exceed the pool's 30 s attempt timeout. That is a reason to keep the pool out of #81's exposure, or to say so.
- **Ethical / systemic (data completeness).**
  - **New anchor E1:** today a stuck file loses *all* later messages, the whole group's future. A mark loses only one file's bytes, explicitly. Skipping is the more complete outcome, as long as the absence is explicit (P2).
- **Definitional / internal consistency.**
  - **The tension:** the warm conflict is real. The literal rule "blob iff downloadable (in download mode)" contradicts a downloadable record without a blob.
  - **What the rule serves:** "no silent absence" (P2) and "no blob without an attachment".
  - **New anchor D1:** refine the rule's *text* so it keeps its purpose. In download mode a downloadable record has **exactly one** of a blob or a mark. In references mode, and for non-downloadable media, it has neither. The refined rule is stricter than "sometimes a blob": it forbids a record with both, and a record with neither.
  - **Is the current rule self-consistent?** It already reads "downloadable" as an attachment fact (K1), which keeps D1 coherent rather than a patch.
- **Definitional / frame-exit completeness.** Gating fires: the inquiry uses the inherited term "failure" across distinct levels.
  - **Existence enumeration** — four referents:
    - whole-read failure (`partial_result`, `interrupted`);
    - file not obtained (the mark);
    - local failure;
    - account failure.
  - **Role assessment:** each has its own role. The mark must not take `interrupted`'s role.
  - **Verdict rigor:** the strongest counter is "a mark *is* a partial failure, so use `interrupted`". It fails structurally: `interrupted` means "the record set is incomplete", and the cursor must not pass it, while a mark's record set is complete.
  - **Residual:** "skipped by policy" (`too_large`) is a fifth referent, "not obtained, by choice". The same mark carries it with a different reason. No further residual.
- **Phase / calibration state** (required: the rule depends on unknown calibration).
  - **The unknown:** how often a file flood wait or 503 is transient rather than stuck. #79's data covers only the stuck case.
  - **New anchor Ph1:** with calibration missing, the early-stage default must be conservative. Marking is **off by default**, and the caller, which holds cross-read memory, decides when to switch it on: always, or after N failures at a position. This also answers "who decides stuck" without new tgdata state.

### SV3 — Multi-perspective understanding

The shape shifted from "a worker flag that marks failures" to a **refinement of the batch's accounting rule**:

- **The rule:** in download mode every downloadable attachment has exactly one of a blob or a mark (D1).
- **What a mark is:** an in-record statement of what one observation saw (K2, K3), made only when Telegram itself refused the file's own request (T1), and never for account pacing (T2), connection cuts or local errors.
- **How it's switched on:** the capability sits in `BatchEngine` (G1), exposed opt-in (U1, Ph1), so the caller's cross-read memory decides when "stuck" is true.
- **The format:** batches with marks are a new version; others stay byte-identical v1 (K4, F1).

**Shifts from SV2:**
- **T2:** premium waits fail the read.
- **R1:** the "every file marked" risk.
- **E1:** a mark is more complete than today's outcome.
- **The fifth referent:** `too_large`.

**Meta-inspection after SV3:**
- **H1 (candidate set):** the marked-record shape is no longer the only reading. The literal-rule-preserving counter (`downloadable=false`) and a caller skip list are tested in Phase 3, A3 and A5.
- **H2 (frame scope):** covered by the frame-exit check above.
- **H3 (question framing):** "keep the message as a marked record" pre-biased toward an in-read mark. K8 and Ph1 test that bias rather than assume it.
- **H7 (calibration):** handled by Ph1.

---

## Phase 3 — Ambiguity collapse

#### A1 — What a mark means
**Ambiguity:** is the mark a verdict ("this file is unavailable") or an observation fact ("not obtained in this read")?
**Strongest counter:** callers want to know the file is gone, so a verdict is more useful.
**Why it fails (structural):** a strict read sends each chunk request once (C3; Telethon's own single timeout retry included), so nothing inside one read can establish permanence. #79's permanence came only from 42 reads over four weeks (K3).
**Confidence:** HIGH.
**Resolution:** the mark is an observation fact. It states what this read obtained and why.
**Now fixed:** a mark never claims permanence; re-observing is legitimate (K7).
**No longer allowed:** verdict words in the field or its reasons ("unavailable", "stuck", "broken").
**Depends on this:** the field name (A12); re-fetch (A9); album semantics (A10).
**Model change:** "stuck" moves out of tgdata, into whoever holds cross-read memory.

#### A2 — Where the mark lives
**Ambiguity:** inside the media record, or in an envelope-level list of failures?
**Strongest counter:** an envelope list keeps every record byte-compatible with v1.
**Why it fails (structural):**
- **Records travel alone.** `TelegramPost` and `PhotoTrailView` validate members with `_validate_record` and have no envelope (K2). A download-mode member with a null blob and no in-record statement is rejected there.
- **The pool's capture holds bare records.**
**Confidence:** HIGH.
**Resolution:** the mark is a field of the media record.
**Now fixed:** the record is self-describing.
**No longer allowed:** envelope-only failure lists.
**Depends on this:** the validator change (D1) and the version rule (A4).
**Model change:** the change is a record-level change, carried through every container.

#### A3 — The blob rule: refine its text, or keep it literally?
**Ambiguity:** refine the rule (exactly one of a blob or a mark), or keep the literal rule by setting `downloadable=false` on a record whose file failed?
**Strongest counter:** `downloadable=false` needs **no format change at all**. Old validators accept it, there is no version bump and no upgrade order, and it is the cheapest possible change.
**Why it fails (structural):**
- **It misstates the attachment.** `downloadable` is defined as "the observation has a supported full Photo or Document attachment" (A1 of surfacing), so a refused photo would claim the attachment is absent or empty. Consumers could no longer tell an empty asset from a refused file, and re-fetch logic that selects downloadable records would skip it.
- **It is silent.** Old consumers accept it with no signal, which is exactly P2's failure: a file disappears and nothing anywhere says so.
**Confidence:** HIGH. Its compatibility merit is real, but it is bought by silent absence.
**Resolution:** refine the rule (D1): in download mode, a downloadable record has exactly one of a blob or a mark; otherwise neither.
**Now fixed:** `downloadable` keeps its meaning, and the mark is the only way to account without a blob.
**No longer allowed:** marks in references mode; a mark together with a blob; flipping `downloadable` to hide a failure.
**Depends on this:** the validator, docs and tests (test_19's `('blob', None)` mutation stays rejected, because a missing mark is still invalid).
**Model change:** the warm content-conflict is resolved on the rule's purpose.

#### A4 — The version
**Ambiguity:** an additive v1 key, or the next version written only when a batch holds a mark?
**Strongest counter:** an optional v1 key is simpler, needs no version logic, and old validators fail either way.
**Why it fails (structural):**
- **It contradicts the spec.** v1 is defined as exact keys ("There are no additional keys in v1"), so an optional key makes a v1 document hold something v1 says cannot exist.
- **The failure reads as corruption.** An old validator's refusal becomes "message.media has missing or unsupported fields", indistinguishable from damage. A version refusal says "unsupported message-batch schema or version": intended and actionable (P4).
- **Precedent is not the argument.** The house precedent (K4) agrees, but the argument above is the mechanism.
**Confidence:** HIGH.
**Resolution:** version only when used. A batch holding at least one mark is written as version 2; every other batch is exactly v1, bytes and `batch_id` included. The validator accepts both, and accepts marks only in v2.
**Now fixed:** unmarked batches are byte-identical to today's.
**No longer allowed:** marks in a v1 document; a v2 document without marks (it must be written as v1, so one observation has one encoding).
**Depends on this:** the consumer upgrade order (consumers first, since a consumer that can't read v2 doesn't opt in); rollback (an older tgdata refuses a v2 pending batch with a clean storage error); nested containers (A10).
**Model change:** version management becomes a property of content, not of the release.

#### A5 — Who decides "stuck"
**Ambiguity:** tgdata marks on the first file failure by default, or the caller passes a skip list, or a hybrid?
**Strongest counter A (default-on in-read):** the relay wants immediacy and no logic, and the evidence is that stuck files exist.
**Why it fails:**
- **It breaks a promise.** Default-on changes what `download` mode promises to every existing caller (C7) and breaks P1 for callers who never asked.
- **It is uncalibrated.** Whether in-read refusals are ever transient is unknown, so a default must be conservative (Ph1).
**Strongest counter B (caller skip list by message id):** it produces no false marks, ever.
**Why it fails:**
- **The id isn't reported.** The protocol does not tell the caller which message's file failed (K8). A skip list needs a further protocol change, and a pre-read lookup.
- **It confuses two facts.** It would let tgdata emit records marked without ever trying, mixing "skipped by request" with "refused".
- **It's redundant.** The caller's cross-read memory can already gate a simple flag.
**Confidence:** HIGH against default-on. Medium-high for the hybrid over the skip list: the skip list's merit (no false marks) remains, but needs extra protocol.
**Resolution:** the hybrid. `BatchEngine` gains an opt-in option. With it on, a downloadable file whose own request Telegram refuses is marked, and the read carries on. With it off, behaviour is exactly today's. The caller decides when to switch it on: always, or after N failures at a position.
**Now fixed:** off by default; tgdata keeps no cross-read state.
**No longer allowed:** default-on marking; caller-declared marks.
**Depends on this:** the exposure scope (A8) and the worker parameter.
**Model change:** "stuck" is the caller's verdict, and tgdata supplies an honest per-read mechanism.

#### A6 — Which answers mark
**Ambiguity:** which errors mark, and which still fail the read?
**Strongest counter:** a plain `FLOOD_WAIT_X` on a file chunk can be the account's *download pacing* (downloading too fast), not the file. Marking it drops healthy files exactly when the account is being paced.
**Why the counter only partly fails:**
- **Opt-in limits the damage.** The caller accepts the trade, the mark names `FLOOD_WAIT_X`, and K7 can re-fetch.
- **But the counter has structural merit.** Inside one read, nothing distinguishes a stuck-file flood wait from pacing. #79 saw only the stuck kind, and R1's "every file marked" is its worst case.
**Confidence:** LOW for the exact flood-wait rule. HIGH for the rest.
**Resolution:**
- **Mark:** an `RPCError` whose innermost request is `upload.GetFileRequest` and which is Telegram's refusal of *that file*:
  - `FLOOD_WAIT_X`;
  - the 5xx and internal family (`TimedOutError`, `ServerError`, `RpcCallFail`…) after Telethon's own retry;
  - file-location and file-reference errors (`FILE_REFERENCE_*`, `FILEREF_UPGRADE_NEEDED`, `LOCATION_INVALID`, `FILE_ID_INVALID`).
- **Fail as today:**
  - account verdicts (`classify` → logged out, banned, restricted);
  - `FLOOD_PREMIUM_WAIT_X` (account download pacing);
  - any error on a non-file request (including exported-sender authorisation);
  - connection and transport errors;
  - local storage, budget and format errors.
- **Open guard for R1:** a flood wait above a bound, or a run of consecutive marked files, ends the read instead. Routed to Innovation and Critique.
**Now fixed:** the positive test is "Telegram's answer to the file's own request". Non-answers never mark.
**No longer allowed:** marking on connection cuts, local errors, budget errors, account verdicts, premium waits.
**Depends on this:** the reason vocabulary (A11); the K5 canary.
**Model change:** classification is by *who answered about what*, not by error list alone.

#### A7 — Local "not obtainable" cases
**Ambiguity:** should a photo with no usable size ("did not produce its output file") or a declared-size mismatch be marked?
**Strongest counter:** both are deterministic. They would stick a group forever exactly like a refused file, so they deserve marks.
**Why the counter partly fails:**
- **A size mismatch is an integrity failure.** Marking it would hide that Telegram served bytes that are not the declared file, or that local writing broke.
- **Neither is observed in the stuck groups.**
- **But the counter's "sticks forever" has structural merit.**
**Confidence:** LOW.
**Resolution:** both stay failures in #81. The no-representation photo is noted as a candidate mark reason for later; arguably it is `downloadable=false` territory, a separate correctness question.
**Now fixed:** integrity failures never mark.
**No longer allowed:** marking a file whose bytes were obtained but differ.
**Depends on this:** the concern register.
**Model change:** none to the core; one open edge.

#### A8 — Where the option is exposed
**Ambiguity:** the worker only; `get_message_batch` too; the pool, sync and backfill as well?
**Strongest counter:** consistency across the library, since sync and backfill users hit the same stuck files.
**Why it partly fails:**
- **Persisted policy.** Sync and backfill persist their media policy (C7), so a mark policy would have to join persisted state (a sync state version, a backfill request change). That is heavier and separate.
- **The pool's timeout.** It adds the 30 s attempt-timeout interaction (F2).
- **But the counter is legitimate long-term:** G1 keeps the door open.
**Confidence:** MEDIUM.
**Resolution:** the capability lives in `BatchEngine`. #81 exposes it in the worker's `read_batch` (required) and in `TgData.get_message_batch` (same layer, no persisted policy). Sync, backfill and the pool are routed as a maintainer question, with a recommendation to defer.
**Now fixed:** one implementation.
**No longer allowed:** a worker-only implementation outside `BatchEngine`.
**Depends on this:** docs scope; tests.
**Model change:** exposure is a policy layer over one mechanism.

#### A9 — Re-fetch
**Ambiguity:** is a new re-fetch API needed?
**Strongest counter:** callers need a convenient way to fetch a marked file later.
**Why it fails:**
- **The primitive exists.** A one-message read (`after_id = id − 1`, `limit = 1`, download on) re-observes exactly that message with fresh references (K7). It's a documented pattern, not missing machinery.
- **The decision is still the maintainer's,** as the issue says, so this is a recommendation.
**Confidence:** HIGH that no new API is required; the decision is routed.
**Resolution:** no re-fetch API in #81. Document the one-message read as the re-fetch, producing a new observation.
**Now fixed:** a re-fetch is a new observation with a new `batch_id`.
**No longer allowed:** mutating a saved observation's mark into a blob.
**Depends on this:** the album guidance (A10).
**Model change:** re-fetch is a caller pattern.

#### A10 — Nested containers and album conflicts
**Ambiguity:** what happens to `TelegramPost` and `PhotoTrailView` holding a marked member, and to re-fetched members?
**Strongest counter:** bump every container's version when it holds a mark, for uniform explicit refusals.
**Why it partly fails:** posts and views are local projections, re-derivable from batches, so version churn there buys little. Their only cross-version risk is an older tgdata reading a newer post.
**Confidence:** LOW, routed.
**Resolution:**
- **Album conflicts:** the refusal stays exactly as is. A re-fetched member is a different observation, so the consumer puts it in a separate collection, or replaces the post deliberately (the album doc's existing guidance).
- **Container versions:** whether posts and views use version-only-when-used too, or accept marked members in v1, is left to Decomposition and Critique.
**Now fixed:** album refusal unchanged.
**No longer allowed:** an implicit merge of a marked and a fetched observation.
**Depends on this:** the album doc note; test_42 additions.
**Model change:** none to album semantics.

#### A11 — The reason vocabulary
**Ambiguity:** a closed set of reasons, or an open bounded token?
**Strongest counter:** an open regex token makes future reasons free (no version change).
**Why it fails:**
- **Totality.** Total validation is the house style (closed `_choice` sets for categories, regex only for names). A closed set keeps the mark's meaning checkable.
- **Rarity.** Adding a reason later is a rare, deliberate format change.
- **The open part belongs elsewhere.** The Telegram error name is the right open-but-bounded part (from `_TELEGRAM_NAMES`, as `describe_error` uses).
**Confidence:** MEDIUM.
**Resolution:** a closed reason set, plus an optional Telegram error-name token.
- **The reason set** has a refusal reason (Telegram answered the file's request with an error), and `too_large` if the size cap joins #81.
- **The error name** is like `FLOOD_WAIT_X` or `Timeout`. No wait seconds and no request fields: they are volatile per read, and add nothing to the record's meaning.
**Now fixed:** bounded, sanitised content (C9).
**No longer allowed:** exception text, wait seconds, paths.
**Depends on this:** the field shape; the docs.
**Model change:** the mark is small: reason plus optional error name.

#### A12 — Load-bearing concept test: the name
**Ambiguity:** which field name: "unavailable", "missing", "unobtained", "skipped", "not_downloaded"?
**Strongest counter:** "unavailable" is the user-facing word and reads naturally.
**Why it fails:** it is a verdict word (A1), and implies permanence the observation cannot know.
**Confidence:** LOW on the exact name, HIGH on the constraint.
**Resolution:** the name must state an outcome of this observation, not a property of the file. Candidates: `not_obtained`, `missing`, `undownloaded`. The final name goes to Critique and the maintainer.
**Now fixed:** no verdict names.
**Depends on this:** docs; test names.
**Model change:** none.

#### A13 — Specific vs pattern
**Ambiguity:** design for two photos and two dialects, or for the class?
**Strongest counter:** keep it minimal: list exactly `FLOOD_WAIT_X` and `Timeout` on photos.
**Why it fails:** the stuck files are the instance, but other kinds and DCs can refuse in other dialects. A dialect list would need edits for every new observation, while A6's "Telegram's answer to the file's own request" covers the class by mechanism.
**Confidence:** HIGH.
**Resolution:** the pattern rule (A6), with the observed dialects as test cases.
**Now fixed:** kind-agnostic.
**Depends on this:** tests.
**Model change:** none.

### SV4 — Clarified understanding

Clear:
- **A mark is an in-record observation fact** (A1, A2).
- **It is the second way the refined blob rule accounts for a downloadable attachment** (A3).
- **It is written only into version-2 batches,** and only when present (A4).
- **It is made by `BatchEngine` only when the caller opts in** (A5), and only for Telegram's refusal of the file's own request, never for account pacing, cuts or local errors (A6, A7).
- **It is exposed in the worker and `get_message_batch`** (A8).
- **It is re-fetched by an ordinary one-message read** (A9).
- **Its reason is a closed set plus a Telegram error name** (A11).

No longer viable:
- `downloadable=false` as the mark;
- an envelope-level failure list;
- an additive v1 key;
- default-on marking;
- caller skip lists by message id;
- verdict names;
- marking connection, local or budget failures;
- implicit album merges.

Open (LOW): the plain flood-wait rule under real pacing (R1), with its guard; local deterministic cases; container versions; the exact name.

---

## Phase 4 — Degrees-of-freedom reduction

**Fixed:**
- **Meaning:** an observation fact (A1).
- **Location:** in-record (A2).
- **Rule:** exactly one of a blob or a mark (A3).
- **Version:** only when used (A4).
- **Default:** opt-in, off (A5).
- **Mark test:** a Telegram refusal of the file's own request (A6).
- **Integrity failures** never mark (A7).
- **Capability** in `BatchEngine` (A8).
- **No re-fetch API** (A9).
- **Album refusal** unchanged (A10).
- **Reason vocabulary:** closed (A11).
- **No verdict names** (A12).
- **Kind-agnostic** (A13).
- **`interrupted` and the cursor:** `interrupted` keeps its meaning; a marked record is complete, and the cursor passes it.
- **Canary:** K5 must be pinned by a test with real Telethon.

**Eliminated:**
- `downloadable=false` marks;
- envelope lists;
- an additive v1 key;
- default-on;
- caller skip lists by id;
- verdict names;
- marks on non-answers;
- marks on premium waits or account verdicts;
- marks on size mismatches;
- implicit album merges;
- any tolerance or waiting.

**Remaining variables (viable paths):**
- **V1. The R1 guard,** for plain flood waits under real pacing: none, documenting the trade; or end the read after N consecutive marked files; or end the read when a flood wait exceeds a bound.
- **V2. Exposure beyond the worker and `get_message_batch`:** defer the pool, sync and backfill (recommended), or include them now.
- **V3. Container versions:** `TelegramPost` and `PhotoTrailView` either follow version-only-when-used, or accept marked members in v1.
- **V4. The size cap** (`too_large`): in #81 as a second reason, or deferred.
- **V5. The field name and reason tokens.**
- **V6. The wire name of the worker parameter,** and whether its value is a boolean or a small policy object.

### SV5 — Constrained understanding

The solution space is one mechanism with six bounded choices. The mechanism:

1. **Mark.** `BatchEngine`'s download step, when the caller opted in, catches the original exception for a downloadable record's file. If it is Telegram's refusal of that file's own request (A6), the step writes a mark (closed reason plus error name) into the media record and continues with the next message.
2. **Fail.** Any other exception keeps today's behaviour exactly: the `interrupted` prefix in `partial_result`.
3. **Version.** A batch with at least one mark is written as v2; every other batch is byte-identical v1.
4. **Validate.** The refined rule accepts exactly one of a blob or a mark for downloadable records in download mode.
5. **Expose.** The worker's `read_batch` and `get_message_batch` expose the option.
6. **Pin the mechanics.** Canary tests pin K5, the inert flood memory, and the Telethon error-request attachment the classification relies on.

The six choices (V1–V6) are the inputs Decomposition and Innovation will work over. V1 and V2 also need the maintainer.

---

## Phase 5 — Conceptual stabilization

**Accommodation check (H6).** The model refined without patching. Each perspective added an anchor that narrowed it (T2, R1, D1, Ph1) rather than forcing a revision of an earlier commitment. The one destabilising anchor, K8, removed a candidate (the skip list) instead of patching the model. No accommodation trigger.

**Failure-mode sweep:**
- **Status-quo bias:** the literal blob rule was challenged, not defended (A3).
- **Premature stabilisation:** six perspectives produced new anchors (T1, T2, U1, G1, R1, D1, Ph1, F2, E1).
- **Anchor dominance:** if K4 (the version precedent) were removed, A4 still stands on the spec contradiction and refusal clarity.
- **Perspective blindness:** the uncomfortable perspective, real pacing (R1), was checked and left LOW, not dismissed.
- **Clean-resolution trap:** A6, A7 and A10 are marked LOW where the counters keep merit.
- **Self-reference:** not applicable.

## SV6 — Stabilized model

**An unfetched downloadable file is an explicit, in-record statement of what one observation obtained.** It is not a verdict about the file, not an interruption of the read, and not an absence.

**The rule.** The batch format's accounting rule is refined, keeping its purpose:
- in download mode, a downloadable attachment has **exactly one** of a blob (the bytes were obtained) or a mark (they weren't, and why);
- in references mode, and for non-downloadable media, it has neither.

**The mark** holds a closed reason and an optional Telegram error name. It exists only in **version 2** batches. A batch without marks is byte-for-byte today's v1, with the same `batch_id`, so nothing already saved, replayed, persisted or validated changes. Old validators refuse v2 with an explicit version error, so consumers upgrade first, and no producer emits v2 unless its caller opted in.

**Making a mark.**
- **Where:** only `BatchEngine`'s download step.
- **When:** only when the caller asked, and only when Telegram itself answered the file's own request with a refusal: a flood wait, a server timeout or internal error, a file-reference or location error.
- **What still fails the read, as today:** account verdicts, premium download pacing, errors on any other request, connection cuts, and local, budget or integrity failures.

**The cursor passes a marked record,** because the record is complete.

**"Stuck" belongs to the caller.** It holds the cross-read memory, and decides whether to keep the option on or to switch it on after repeated failures at a position. tgdata stays stateless and strict by default. A marked file is fetched again by an ordinary one-message read, which yields a new observation. Album assembly keeps refusing to merge two different observations of a member.

**What makes this safe on Telethon 1.45.0:** the strict client's flood-wait memory is keyed by the wrapper request and never applied to the next file (K5). A canary must pin that, and the one-retry timeout path.

**The remaining choices (V1–V6):**
- the pacing guard;
- exposure beyond the worker and `get_message_batch`;
- container versions;
- the size cap;
- the names;
- the worker parameter's form.

V1 and V2 need the maintainer's view.

**How SV6 differs from SV1:**
- **What it is.** SV1 was a worker flag and a field. SV6 is a refinement of the format's accounting rule, with a precise meaning (observation, not verdict), a location forced by how records travel (in-record), a version policy that leaves every existing batch untouched, a crisp classification (Telegram's answer about the file, not a list of dialects), and a clear owner for "stuck" (the caller).
- **What it rejects.** Default-on, `downloadable=false`, an additive v1 key, and skip lists, each on structural grounds.
- **What it adds.** Two mechanisms SV1 did not know it depended on: the inert flood memory and the unreported failing-message id.

## Saturation telemetry

- **Perspective saturation:** the last two perspectives (frame-exit, calibration) added one new referent type each (`too_large`; the conservative default). Approaching saturation.
- **Ambiguity resolution:** 13 collapses. 8 HIGH (A1, A2, A3, A4, A5, A9, A13, plus A12's constraint), 1 MEDIUM (A8, with A11 medium), 4 LOW and routed (A6's flood-wait guard, A7, A10, A12's exact name).
- **SV delta:** large. The design object changed from a field to an accounting-rule refinement.
- **Anchor diversity:** all five anchor types, from nine perspectives.
