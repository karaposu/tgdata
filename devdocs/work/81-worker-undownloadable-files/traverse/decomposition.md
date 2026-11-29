# Decomposition — issue #81

**Input:** `sensemaking.md` SV6, read with `_branch.md`, `articulate_simple.md`, `surfacing.md` and `articulate_warm.md` in this folder. Worktree `.worktrees/81`.

**The whole, in one paragraph (prerequisite check).** In download mode, a downloadable attachment has exactly one of a blob or a mark.
- **The mark** is an in-record statement of what one observation obtained: a closed reason plus an optional Telegram error name. It exists only in version-2 batches, and a batch without marks stays byte-identical v1.
- **Who makes it:** `BatchEngine`'s download step, only when the caller opted in, and only when Telegram refused the file's own request. Everything else fails the read as today.
- **Exposure:** the worker and `get_message_batch`.
- **"Stuck"** is the caller's cross-read verdict. Re-fetch is a one-message read. Album assembly's refusal stands.
- **Telethon facts it relies on** must be pinned by canaries.
- **Open:** V1–V6.

The whole can be stated in one paragraph, so decomposition may proceed.

---

## Step 1 — Coupling topology

**Elements:**

| # | Element | From SV6 |
|---|---|---|
| e1 | Mark shape: field name, closed reason set, optional Telegram error name | A2, A11, A12, V5 |
| e2 | Refined accounting rule in `_validate_record` | A3 |
| e3 | Version only when used: write v2 iff a batch holds a mark; accept v1 and v2; marks only in v2 | A4 |
| e4 | Container values: `TelegramPost`, `PhotoTrailView` holding marked members | A10, V3 |
| e5 | Persisted states: sync and backfill pending batches in v2; rollback | C4, A4 |
| e6 | Classifier: exception at the download step → a mark, or fail | A6 |
| e7 | Pacing guard (R1) | V1 |
| e8 | Engine step: opt-in, catch, mark, continue; prefix and cursor semantics | A5, SV5 |
| e9 | Exposure: `get_message_batch` keyword, worker `read_batch` parameter | A8, V6 |
| e10 | Exposure beyond: pool, sync, backfill | A8, V2 |
| e11 | Size cap (`too_large`) | V4 |
| e12 | Telethon canaries: inert flood memory (K5), `error.request` shape for file chunks, the iterator's single timeout retry | K5, S2 |
| e13 | Re-fetch pattern and album guidance (docs) | A9, A10 |
| e14 | Docs whose rule flips or gains a v2 section | triage watch 4, surfacing F6 |
| e15 | Release and upgrade order: consumers first; rollback note | A4 |
| e16 | Tests | all |

**Propagation ("if I change A, must B change?"):**

| | e1 | e2 | e3 | e4 | e5 | e6 | e7 | e8 | e9 | e11 | e12 | e14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **e1** | – | strong | strong | moderate | weak | moderate | – | moderate | – | moderate | – | moderate |
| **e2** | strong | – | strong | moderate | weak | – | – | moderate | – | – | – | moderate |
| **e3** | strong | strong | – | moderate | moderate | – | – | moderate | weak | – | – | moderate |
| **e6** | moderate | – | – | – | – | – | strong | moderate | – | – | strong | weak |
| **e7** | – | – | – | – | – | strong | – | strong | weak | – | moderate | weak |
| **e8** | moderate | moderate | moderate | – | – | moderate | strong | – | moderate | moderate | – | weak |
| **e9** | – | – | weak | – | – | – | weak | moderate | – | weak | – | moderate |

(e10 couples weakly to e8 and e9, and is deferred. e13, e15 and e16 consume everything and propagate nothing back.)

**Clusters (peaks):**
- **F, the format:** e1, e2, e3, strongly bound. The mark's shape, the rule that admits it, and the version that gates it change together.
- **K, the classification:** e6, e7, e12. The decision rule, its guard, and the Telethon facts the rule assumes.
- **N, the engine step:** e8, which binds F to K, plus e11's pre-download hook.
- **X, exposure:** e9 (and deferred e10).
- **C, containers and state:** e4 and e5, moderate to F through `_validate_record` and `MessageBatch`.
- **D, docs and release:** e13, e14, e15.
- **T, tests:** e16.

**Valleys (boundaries):**
- **F|K:** only the closed reason set crosses it, a contract.
- **F|C:** the validator's signature and version acceptance cross it.
- **K|N:** a function call, `classify(exception) → mark | None`, plus the guard's counter.
- **N|X:** one option name and value.
- **D and T** sit at the edges.

---

## Step 2 — Boundaries (top-down)

Eight pieces:
1. **P1, the format** (cluster F);
2. **P2, containers and persisted state** (C);
3. **P3, the classifier and guard** (K, with e12's assumptions);
4. **P4, the engine step** (N);
5. **P5, exposure** (X, with e10 recorded as deferred);
6. **P6, the size cap** (e11, optional);
7. **P7, docs, re-fetch and release order** (D);
8. **P8, test strategy** (T).

**Boundary types:**
- **Single-point:** F|K (the reason set), K|N (one call), N|X (one option).
- **Diffuse:** F|C, because the validator is shared by three containers.

---

## Step 3 — Bottom-up validation

**Atoms:**
- **a1:** the `_MEDIA_KEYS` and `_validate_record` blob check (`message_batch.py:32`, `:144-147`);
- **a2:** `_validate_document`'s version check (`:175-176`);
- **a3:** `MessageBatch._from_records` (`:234-242`), where the version would be computed;
- **a4:** `_interrupted_prefix` (`:299-307`), which re-wraps records;
- **a5:** the download step (`batch_engine.py:230-236`);
- **a6:** the `except` that builds `partial_result` (`:246-251`);
- **a7:** `owned_health._request_key`;
- **a8:** `health.classify`;
- **a9:** `album._validate`'s member loop (`album.py:76-83`);
- **a10:** `photo_trails._original`, which goes through `TelegramPost`;
- **a11:** `sync_store._decode` → `MessageBatch(pending)`;
- **a12:** `backfill_state._record` → `MessageBatch(pending)`;
- **a13:** `worker_protocol._parameters`' allowed set;
- **a14:** `Worker._read`'s option handling;
- **a15:** `TgData.get_message_batch`'s keyword arguments;
- **a16:** Telethon `users._call` (flood memory) and `downloads._request` (the timeout retry).

**Grouping:**
- a1–a4 group into P1.
- a5 and a6 into P4.
- a7, a8 and a16 into P3.
- a9–a12 into P2.
- a13–a15 into P5.

**Disagreements:**
- **a4 (`_interrupted_prefix`) touches both P1 and P4.** It re-wraps a prefix, which may hold marks, through `_from_records`. If the version is computed from content inside `_from_records`, a4 needs no change and stays in P1. Confidence high, provided P1 computes the version from content, not from a caller-supplied flag.
- **a9 (album member validation) calls `_validate_record` without an envelope version.** P1 decides `_validate_record`'s signature (does it know whether marks are allowed?), and P2 decides what posts pass. That is a real interface, not a wrong boundary. Confidence medium: the interface must be fixed in P1 before P2 proceeds.
- **a16 is a Telethon atom that P3 assumes and that P4's "carry on" depends on.** Through K5, the next file's request is really sent. Placing it in P3 with an explicit interface to P4 is correct. Confidence high.

**Confidence:**

| Boundary | Confidence | Why |
|---|---|---|
| F\|K, K\|N, N\|X, D/T edges | high | top-down and bottom-up agree |
| F\|C | medium | the validator-signature interface must be settled first |

---

## Step 4 — Question tree

### P1 — What exactly is a marked media record, and how does the format admit it while every unmarked batch stays byte-identical?
- [ ] Field name chosen: an outcome word, not a verdict (V5; A12).
- [ ] Mark content: a closed `reason` set, plus an optional Telegram error-name token checked against a bounded pattern. No wait seconds, request fields or exception text.
- [ ] Refined rule written. In download mode, a downloadable record has exactly one of a blob or a mark. Otherwise it has neither. A mark never appears in references mode.
- [ ] Version rule written:
  - the batch version is derived from content (v2 iff any record has a mark);
  - v1 and v2 both accepted;
  - a v1 document with a mark is refused, and so is a v2 document without one;
  - the single encoding rule makes the `batch_id` stable.
- [ ] `_validate_record`'s interface for containers without an envelope settled (for example a `marks_allowed` argument, or deriving it from the container's own version).
- [ ] `_from_records` and `_interrupted_prefix` produce the right version with no new caller flag.
- [ ] Unmarked batches shown byte-identical to today's: the same canonical bytes and `batch_id`.

### P2 — How do album posts, photo-trail views and persisted sync and backfill state carry marked records, and what happens on rollback?
- [ ] V3 decided: either posts and views follow version-only-when-used (a post holding a marked member is written as post v2, and so is the view containing it), or they accept marked members in v1. Chosen with its refusal behaviour toward older tgdata.
- [ ] `assemble_albums` behaviour with marked members stated. Marked members assemble like any other. A marked member re-observed with a blob is a conflicting observation and is refused, unchanged.
- [ ] Photo-trail counting unaffected (followers key on `kind == 'photo'`), confirmed.
- [ ] Sync and backfill state:
  - they hold v2 pending batches without any change of their own state version (the nested batch carries its version);
  - replay of a marked record needs no blob check (`_verify_media` skips null blobs).
- [ ] Rollback behaviour documented. An older tgdata refuses a state holding a v2 pending batch with its existing storage-error path. The safe rollback procedure (acknowledge or drain pending first) is stated.

### P3 — Which exceptions at the download step become a mark, and which still fail the read?
- [ ] The positive test is defined as one predicate: the exception is an `RPCError` whose innermost request (`owned_health._request_key(error.request)`) is `upload.GetFileRequest`, and it is Telegram's refusal of that file.
- [ ] Inclusions listed, each mapped to a closed reason: `FLOOD_WAIT_X`; `TimedOutError` and the 5xx/internal family after Telethon's own retry; file-reference and location errors (`FILE_REFERENCE_*`, `FILEREF_UPGRADE_NEEDED`, `LOCATION_INVALID`, `FILE_ID_INVALID`).
- [ ] Exclusions listed, each staying a read failure:
  - account verdicts (`health.classify` → logged out, banned, restricted);
  - `FLOOD_PREMIUM_WAIT_X`;
  - errors on any other request, including exported-sender authorisation;
  - connection and transport errors;
  - local `OSError` and `BatchStorageError`, budget and format errors;
  - cancellation.
- [ ] V1 decided: the pacing guard. Options: none, documenting the trade; end the read after N consecutive marked files; end the read on a flood wait above a bound.
- [ ] Assumptions named, to be pinned by canaries (handed to P8):
  - (K5) the strict client's flood memory does not refuse the next file locally;
  - a file chunk's error carries `request` as the sent wrapper, unwrapping to `upload.GetFileRequest`;
  - the download iterator retries a timeout exactly once before raising.

### P4 — How does `BatchEngine`'s download step make a mark and carry on, opt-in, with prefix and cursor semantics unchanged?
- [ ] The option is accepted by `fetch_batch` and `_fetch_batch`, defaulting off. With it off, the code path is byte-for-byte today's behaviour (tests prove the same outcomes and the same `partial_result`).
- [ ] With it on:
  - the download step catches only at the file boundary (around `download_blob`);
  - it asks P3's predicate;
  - on a mark, it writes it into `media`, validates the record in download mode, appends it, and continues;
  - otherwise it re-raises the same exception object, so `partial_result` and the `interrupted` prefix are unchanged.
- [ ] No temporary or partial file remains for a marked record (`download_blob`'s own cleanup), verified.
- [ ] The cursor passes a marked record, and `stop_reason` is computed exactly as today (`limit`, `end`, `interrupted`).
- [ ] Heartbeat, read budget and health interaction stated:
  - the observer still beats `request-error`;
  - no budget is charged for file bytes;
  - no owned-health event appears, because downloads bypass `__call__` (#82's scope).
- [ ] The guard (V1), if chosen, is evaluated here with P3's rule.
- [ ] The opt-in flag is not part of the batch: identity depends only on content.

### P5 — Where is the option exposed in #81, and in what form?
- [ ] `TgData.get_message_batch` gains the keyword, documented next to `download_media_to`; it is meaningful only with a media directory.
- [ ] The worker's `read_batch` gains a strict parameter (V6: a boolean, or a small policy value). It is added to `_parameters`' allowed set, valid only together with `download_media: true`, and refused otherwise with `invalid_parameters`. `Worker._read` passes it through.
- [ ] V2 decided and recorded: the pool, sync and backfill deferred, with reasons (persisted policy, attempt timeout), or included.
- [ ] Wire compatibility stated: a relay that never sends the parameter sees exactly today's replies.

### P6 — Is the size cap part of #81, and if so how does it mark without downloading? (optional)
- [ ] V4 decided.
- [ ] If included:
  - **the cap:** a caller-passed maximum byte count, applied when the declared `media.size` is known and exceeds it, marked with the `too_large` reason before any file request is sent;
  - **unknown sizes:** a record of unknown size is not capped;
  - **exposure:** the same exposure surfaces as P5.
- [ ] If deferred: the `too_large` reason is reserved in P1's closed set only if the maintainer wants to avoid a later format change; otherwise it is left out entirely.

### P7 — Which docs change, how are re-fetch and the upgrade order explained, and what does the release say?
- [ ] `docs/message_batch_v1.md`:
  - v1 stays exact;
  - a new "version 2: marked media" section gives the refined rule, the mark fields and reasons, the version-only-when-used rule, and how an older validator refuses v2;
  - the failure section names the one case where the cursor passes a record whose file was not obtained.
- [ ] `docs/worker.md`: the new parameter; the download-failure section qualified (with the option off, today's contract holds unchanged).
- [ ] README "Stable message batches" line on the cursor checked; it stays true, since a marked record is finished.
- [ ] `docs/album_assembly.md` gets a re-fetch note (a re-fetched member is a new observation, belonging to a separate collection). `docs/daily_continuation.md` and the backfill docs get a rollback note.
- [ ] Re-fetch pattern documented: a one-message read (`after_id = id − 1`, `limit = 1`, download on).
- [ ] Release note gives the order: upgrade every consumer that validates batches before any producer turns the option on. Rollback is safe only after pending batches holding marks are acknowledged.

### P8 — How is each piece verified in the real composition, offline?
- [ ] Format tests (test_19):
  - unmarked batches are byte-identical (a golden canonical document and `batch_id` from today's code);
  - v2 round-trip;
  - every illegal combination refused (blob plus mark; neither; mark in references mode; mark in v1; v2 without a mark; unknown reason; a bad error-name token);
  - the old `('blob', None)` mutation still refused.
- [ ] Engine tests with real Telethon 1.45.0 `_call` and `_DirectDownloadIter` over the existing fake sender, errors built with `rpc_message_to_error` and attached through the real sender path (as in test_49):
  - `FLOOD_WAIT_X` and `Timeout` on a photo's first chunk → marked, the read continues, and the next file downloads;
  - the timeout dialect reaches the engine only after Telethon's one retry;
  - each exclusion fails exactly as today;
  - option off → today's outcomes.
- [ ] Canaries: K5 (after a flood-waited file, the next `GetFileRequest` is actually sent); the `error.request` unwrap; the single timeout retry.
- [ ] Worker tests (test_49): the parameter accepted, refused without `download_media`, the v2 reply, today's replies with the option off.
- [ ] Container and state tests:
  - test_42 and test_43: a marked member assembles; a re-observed blob conflicts;
  - test_22 and test_25: a v2 pending batch persists, reloads and replays without file checks;
  - a simulated older validator refuses v2 cleanly.
- [ ] Live check (gated on the maintainer's go): one stuck read on an affected account with the option on, and the group moves past the photo.

---

## Step 5 — Interface map

| Source → target | What flows | Type | Direction | Assumptions (hidden coupling checked) |
|---|---|---|---|---|
| P1 → P3 | the closed reason set and the error-name token pattern | contract | one-way | P3 maps every inclusion to one of P1's reasons. P3 never invents a reason. |
| P1 → P4 | how to write a mark; `_from_records` deriving the version | contract, API | one-way | P4 never sets a version. P1 derives it from content (a4 unchanged). |
| P1 → P2 | `_validate_record`'s container interface (marks allowed or not); v1/v2 acceptance in `MessageBatch` | contract | one-way | P2's containers pass the right marks-allowed signal. Persisted states get v2 acceptance for free via `MessageBatch`. |
| P3 → P4 | `mark_for(exception) → mark or None`; the guard rule | function, decision | one-way | P4 passes the *original* exception object. `download_blob` re-raises the writer's exception unchanged; its own cleanup errors take precedence only when they occur, so P4 must re-raise those (P8 test). |
| P3 → P8 | the three Telethon assumptions | prerequisite | one-way | each assumption is a canary test, run after any Telethon upgrade (like test_14 and test_50) |
| P4 → P5 | the option name, value and semantics | API | one-way | exposure passes the option through unchanged; it is meaningful only with a media directory |
| P6 → P1, P4 | the `too_large` reason (if included); the pre-download hook | contract, API | one-way | the cap reads only the declared size; it never downloads to measure |
| P1–P6 → P7 | the final rules, names and decisions | information | one-way | the docs describe the decided shape, never an alternative |
| P1–P6 → P8 | verification criteria | information | one-way | tests observe behaviour through real Telethon and real files, never through a stub of the classifier |
| P5 → P7 | the release order (consumers first) | dependency | one-way | the relay upgrades tgdata (its validator) before enabling the parameter |

**Assumption checks that surfaced coupling:**
- **The opt-in flag is not content.** P4 must not let the flag leak into the batch. If it did, an opted-in read with no failures would get a different `batch_id` from an ordinary read, breaking "unmarked batches byte-identical". Captured in P4's criteria.
- **Prefixes inherit marks.** A prefix holding marks must be v2 (P1 derives the version). The worker's `partial_batch` and the pool capture inherit it with no change. Captured in P1.
- **Exception identity.** P3's predicate relies on the exception that reaches P4 being Telethon's own `RPCError`, with `.request` attached by the sender. Nothing on the path wraps it today (`download_blob` and `_owned_stream` re-raise the primary error). Captured in the P3→P4 assumptions and pinned by P8.

---

## Step 6 — Dependency order

1. **P1's contract first:** field name, reasons, rule, version rule, validator interface. Everything depends on it.
2. **Then in parallel:**
   - **P2** containers and state (needs P1's validator interface);
   - **P3** classifier and guard (needs P1's reason set);
   - **P6** size-cap decision (needs P1's reason set);
   - **P8** test strategy drafted against P1–P3's criteria, in parallel with everything.
3. **P4** engine step (needs P1 and P3, and P6 if included).
4. **P5** exposure (needs P4).
5. **P7** docs and release (needs all decisions).

**Circularity check:** none. The F|C interface is resolved by fixing `_validate_record`'s container interface in step 1, before P2.

**Maintainer inputs gate:**
- **V2** (exposure beyond) gates P5's final scope.
- **V4** (size cap) gates P6.
- **V1** (guard) gates P3's last criterion.
- **V3** and **V5** can be decided by Critique with a recommendation.
- **V6** is a P5 detail.

---

## Step 7 — Self-evaluation (full, seven dimensions)

| Dimension | Result | Note |
|---|---|---|
| Independence | pass | each question is answerable from its interfaces. P2 needs only P1's validator interface; P4 needs P1's writer and P3's predicate. |
| Completeness | pass | every SV6 element maps to a piece: e1–e3 to P1, e4–e5 to P2, e6, e7 and e12 to P3, e8 to P4, e9–e10 to P5, e11 to P6, e13–e15 to P7, e16 to P8. V1–V6 each have a home. |
| Reassembly | pass | the pieces and interfaces reconstruct SV6: the format admits marks, containers carry them, the predicate decides them, the engine makes them opt-in, exposure reaches the worker, docs and release order make the change adoptable, and tests pin it. **Determination-mechanism check:** the runtime determination ("is this exception Telegram's refusal of the file's own request?") is P3's own piece, with its predicate and its pinned Telethon assumptions. Pass. |
| Tractability | pass | each piece fits a focused pass. P1 is the densest: the validator, encoding and version rules. |
| Interface clarity | pass | all cross-piece flows are listed, with their assumptions. Three hidden couplings were surfaced and captured (flag ≠ content; prefixes inherit marks; exception identity). |
| Balance | pass (mild skew) | P1 and P4 carry most of the code; P3 carries most of the judgment; P7 and P8 are broad but shallow. No piece holds 80%. |
| Confidence | high, with one medium | top-down and bottom-up agree except F\|C, which is fixed by ordering P1's interface first |

**Failure-mode sweep:**
- **Premature decomposition:** SV6 is stable, so no.
- **Wrong boundaries:** a4 and a9 were checked and kept.
- **Hidden coupling:** three found and captured.
- **Missing pieces:** the determination piece exists; release and rollback have a home (P7).
- **Over-decomposition:** the canaries were folded into P3 and P8 rather than made a piece; 8 pieces for this scope.
- **Ignoring dependencies:** the order is explicit.
- **Imbalance:** a mild skew, acceptable.
