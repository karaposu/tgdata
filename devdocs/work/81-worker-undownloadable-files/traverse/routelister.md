# Route-map — issue #81 (an undownloadable file in a batch read)

## User Input

territory: devdocs/work/81-worker-undownloadable-files/traverse/ (worktree .worktrees/81; this inquiry's artifacts — _branch.md, articulate_simple.md, surfacing.md, articulate_warm.md, sensemaking.md, decomposition.md, innovation.md, critique.md; critique.md carries the assembled design A-final, 5 maintainer questions, a 10-row concern register, the test strategy and doc corrections). goal: "a stable, decided meaning-and-shape from which desc.md and plan.md for #81 can be written — decisions (or maintainer questions) on the open points, a concern register, a test strategy, doc corrections." Save the route-map to devdocs/work/81-worker-undownloadable-files/traverse/routelister.md; the persistent index lives at devdocs/work/81-worker-undownloadable-files/traverse/_route.md (create it — fresh). Public repo: no absolute local paths, no private names.

---

## Map Header

- **Mode:** root / project-space (breadth) · **Entry:** fresh
- **Goal:** a stable, decided meaning-and-shape from which `desc.md` and `plan.md` for #81 can be written: decisions or maintainer questions on the open points, a concern register, a test strategy, doc corrections.
- **Identities:** 22 · **High priority:** 8 · **Essential (`core`):** 12

## Sources

- **[S1]** `critique.md § Phase 3.5 — Assembly` (A-final, items 1–9)
- **[S2]** `critique.md § Maintainer questions` (Q1–Q5)
- **[S3]** `critique.md § Concern register` (R1–R10)
- **[S4]** `critique.md § Phase 0 — frame-premise test` (premises 1–3, with quoted source lines)
- **[S5]** `sensemaking.md § SV6`

## Route Index

| # | Direction | Engagement | Priority | Essentiality | ✓ |
|---|---|---|---|---|---|
| R1 | the meaning of a mark: an in-record observation fact | CONSOLIDATE | HIGH | core | |
| R2 | the refined accounting rule: exactly one of blob or mark | DEVELOP | HIGH | core | |
| R3 | the maintainer's acceptance that the blob rule's text is refined | REFINE | HIGH | core | |
| R4 | the mark's shape and names | REFINE | MED | core | |
| R5 | version only when used, for batch, post and view | DEVELOP | HIGH | core | |
| R6 | the server-answer predicate and its closed lists | TEST | HIGH | core | |
| R7 | the integer opt-in and its pacing trade | DEVELOP | HIGH | core | |
| R8 | the worker `read_batch` parameter | DEVELOP | MED | core | |
| R9 | persisted pending batches and the rollback rule | TEST | MED | core | |
| R10 | the consumer-first release order and version bump | DEVELOP | MED | supporting | |
| R11 | the concern register | CONSOLIDATE | HIGH | core | |
| R12 | the offline test strategy in the real composition | CONSOLIDATE | HIGH | core | |
| R13 | the doc corrections | DEVELOP | MED | core | |
| R14 | re-fetch as a one-message read | REFINE | MED | supporting | |
| R15 | album and photo-trail behaviour with marked members | TEST | LOW | supporting | |
| R16 | the Telethon facts the design relies on | TEST | MED | supporting | |
| R17 | the live check on an affected worker read | TEST | MED | supporting | |
| R18 | the size cap (`too_large`) | PURSUE-SEED | LOW | peripheral | |
| R19 | exposure through the pool's strict sources | PURSUE-SEED | LOW | peripheral | |
| R20 | stuck files on `get_message_batch`'s ordinary client | INVESTIGATE-FRONTIER | LOW | peripheral | |
| R21 | the failing message's id, reported as a diagnostic | PURSUE-SEED | LOW | peripheral | |
| R22 | deterministic local "not obtainable" cases | DIAGNOSE | LOW | peripheral | |

---

## Route records

### R1 — the meaning of a mark: an in-record observation fact
- **Goal:** as above.
- **engagement-type:** CONSOLIDATE
- **Move:** state the meaning in one place. A mark says that the attachment exists and its bytes were not obtained in this read, because Telegram refused the file's own request. It is not a verdict, an interruption or an absence.
- **Lands:** a single sentence that `desc.md`'s problem statement and every doc section can reuse.
- **Basis:** [S5] — "An unfetched downloadable file is an explicit, in-record statement of what one observation obtained" (defines the meaning).
- **WHY:** every other decision derives from the meaning: the cursor passes the record, replay is unchanged, re-fetch is a new observation. So the end goal gains a stable anchor for both `desc.md` and `plan.md`.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "reuse sensemaking A1's resolution and its no-verdict-words rule" (bc the field and reason names inherit from it)
  - Meaning-gaps:
    - whether "refused" covers file-reference and location 400s in readers' minds — low — a doc wording choice, deferable
- **Depth-link:** none

### R2 — the refined accounting rule: exactly one of blob or mark
- **Goal:** as above.
- **engagement-type:** DEVELOP
- **Move:** turn the rule into a validator rule.
- **Lands:**
  - **In download mode,** a downloadable record has exactly one of a blob or a mark.
  - **Otherwise** it has neither.
  - **Never both;** never a mark in references mode.
  - **The old `('blob', None)` refusal still holds.**
- **Touches:** `message_batch._validate_record` (the blob check, `:144-147`) · `_MEDIA_KEYS` (exact key set; the mark key admitted only in v2)
- **Basis:** [S1] item 2 (defines the rule).
- **WHY:** it keeps the rule's purpose (no silent absence, no blob without an attachment) while admitting the one missing outcome, so the end goal gains a shape with no harm to v1.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "write it as a refinement of the existing check, not a second rule" (bc one rule is the elegance criterion)
  - Meaning-gaps:
    - how the container validators pass "marks allowed" to `_validate_record` — mid — a signature choice that affects three call sites
- **Depth-link:** none

### R3 — the maintainer's acceptance that the blob rule's text is refined
- **Goal:** as above.
- **engagement-type:** REFINE
- **Move:** put the warm pass's content conflict to the maintainer as an explicit question. The request protects "the blob-iff-downloadable rule" while asking for a downloadable record without a blob. The rule's text changes; its purpose is kept.
- **Lands:** a recorded acceptance, or a correction, in `desc.md`.
- **Basis:** `articulate_warm.md § Conflict detection` item 1 (records the conflict, graded resolvable). The critique's question list [S2] does not carry it (supports why this route exists separately).
- **WHY:** the request named this rule as part of the elegant design, so a silent reinterpretation would be decided for the maintainer. Asking keeps `desc.md` honest, and the end goal gains a decision rather than an assumption.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "ask it beside Q4 (names)" (bc the new key's name makes the refinement concrete)
- **Depth-link:** none

### R4 — the mark's shape and names
- **Goal:** as above.
- **engagement-type:** REFINE
- **Move:** settle the media key name, the closed reason set and the error-token rule.
- **Lands:**
  - **Recommended:** key `not_downloaded`, value `{"reason": "refused", "error": <Telegram name or null>}`.
  - **Error names:** from `health._TELEGRAM_NAMES` only, under the `_NAME` pattern.
  - **Never:** wait seconds, codes or exception text.
- **Basis:** [S2] Q4 (records the naming question); [S1] item 3 (defines the shape).
- **WHY:** names are permanent once a v2 batch is persisted, so the end goal gains a format that never needs renaming.
- **Priority:** MED · **Confidence:** MED · **Essentiality:** core
- **Guidance Mode:** compact
  - "reuse `describe_error`'s token rule verbatim" (bc one sanitiser; C-F)
  - Meaning-gaps:
    - outcome word vs house vocabulary (`not_downloaded`, `unobtained`, `missing`) — mid — the user's language ("marked") vs the format's ("download")
- **Depth-link:** none

### R5 — version only when used, for batch, post and view
- **Goal:** as above.
- **engagement-type:** DEVELOP
- **Move:**
  - **Derive the version from content:** v2 iff any mark, in `MessageBatch._from_records`.
  - **Accept:** v1 and v2.
  - **Refuse:** a mark in v1, and a v2 without a mark.
  - **Containers:** apply the same rule to `TelegramPost` and `PhotoTrailView` through one shared helper.
- **Lands:** unmarked batches byte-identical (same `batch_id`); marked content explicitly refused by older readers.
- **Touches:**
  - `message_batch._from_records` and `_validate_document` (the version check);
  - `album._validate` (`version != 1`);
  - `photo_trails.PhotoTrailView` (`version != 1`);
  - `_interrupted_prefix` (inherits it, unchanged).
- **Basis:** `sync_store.py` `_State.encode` — "if self.window is not None: value['version'] = 2" (establishes the house precedent).
- **WHY:** it is the mechanism that makes the change harmless to every existing observation, so the end goal gains D2 and D4 at once.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "one helper, three call sites" (bc C-G survived only under that condition)
- **Depth-link:** none

### R6 — the server-answer predicate and its closed lists
- **Goal:** as above.
- **engagement-type:** TEST
- **Move:** pin the predicate.
  - **The test:** `error.request` is the strict client's sent `InvokeWithoutUpdatesRequest`, and its query is an `upload.GetFileRequest`.
  - **Marks:** `FLOOD_WAIT_X`; the server family after Telethon's retry; file-reference and location 400s.
  - **Excluded:** account verdicts, `FLOOD_PREMIUM_WAIT_X`, everything else.
  - **Proof required:** that a locally raised pre-check wait does not mark.
- **Lands:** a predicate with test evidence that both of its Telethon dependencies fail safe.
- **Touches:** `owned_health._request_key` (the unwrap, reused) · `batch_engine._fetch_batch` download step (the call site)
- **Basis:** [S4] premise 2 — `users.py` stores the wait under the wrapped request and checks the inner `r` (establishes why a server-answer test is needed).
- **WHY:** it is the only thing that decides whether a file is marked, so the end goal gains a design whose central judgement is crisp and fail-safe.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "build errors with `rpc_message_to_error` and attach the sent request the way test_49 does" (bc the predicate reads `error.request`)
- **Depth-link:** none

### R7 — the integer opt-in and its pacing trade
- **Goal:** as above.
- **engagement-type:** DEVELOP
- **Move:** add `max_refused_files` (int, default 0) to `BatchEngine.fetch_batch`.
  - **At 0:** the exact current path.
  - **At N:** keep up to N refused files; the (N+1)th refusal re-raises the original exception.
  - **The flag never enters content.**
- **Lands:** one JSON-safe scalar that carries opt-in and guard.
- **Touches:** `BatchEngine.fetch_batch` / `_fetch_batch` signature · the download-step `try`
- **Basis:** `innovation.md § Lens Shifting` L-F (records the candidate); [S1] item 5 (adopts it).
- **WHY:** it turns silent mass-marking under real pacing into bounded marking plus a visible failure, so the end goal gains R1's mitigation for free.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "document the pacing trade beside the parameter" (bc R1 in the concern register)
- **Depth-link:** none

### R8 — the worker `read_batch` parameter
- **Goal:** as above.
- **engagement-type:** DEVELOP
- **Move:** add the strict integer parameter to `_parameters`' allowed set. It is valid only with `download_media: true` and at most `limit`. `Worker._read` passes it through.
- **Lands:** relays that never send it get byte-identical replies; relays that send it can pass refused files.
- **Touches:**
  - `worker_protocol._parameters` (the allowed keys);
  - `Worker._read` (the option pass-through);
  - `wire.WorkerError` (`invalid_parameters` field).
- **Basis:** [S1] item 7 (defines the exposure).
- **WHY:** the worker is the consumer of both stuck groups, so the end goal gains a shape that actually reaches them.
- **Priority:** MED · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "mirror the `download_media` boolean's strictness" (bc the protocol refuses loose types)
- **Depth-link:** none

### R9 — persisted pending batches and the rollback rule
- **Goal:** as above.
- **engagement-type:** TEST
- **Move:** prove that sync and backfill state carry a v2 pending batch with no code change, and that replay of a marked record needs no file check. State the rollback rule: acknowledge marked pending batches before rolling tgdata back.
- **Lands:** tests in test_22 and test_25, and one rule in the docs.
- **Touches:** `sync_store._decode` (`MessageBatch(value['pending'])`) · `backfill_state._record` (`MessageBatch(row['pending'])`) · `_verify_media` (skips null blobs)
- **Basis:** [S3] R4 (records the rollback concern).
- **WHY:** it protects durable progress, the most irreversible part of the system, so the end goal gains a stated, tested safety rule.
- **Priority:** MED · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "hand a v2 batch to the existing stores; do not add options to them" (bc CM-ADD-2)
- **Depth-link:** none

### R10 — the consumer-first release order and version bump
- **Goal:** as above.
- **engagement-type:** DEVELOP
- **Move:** write the release note. Upgrade consumers that validate batches first; no producer sets the parameter before then. Bump the minor version (0.2.0). Include the rollback rule.
- **Lands:** a release section the relay's operator can follow.
- **Basis:** [S2] Q5 (records the bump question); [S3] R3 (records the old-consumer concern).
- **WHY:** it makes the format change adoptable without breaking deployed readers, so the end goal gains a deployable plan, not only a code change.
- **Priority:** MED · **Confidence:** HIGH · **Essentiality:** supporting
- **Guidance Mode:** compact
  - "follow the existing release process" (bc the repository has one)
- **Depth-link:** none

### R11 — the concern register
- **Goal:** as above.
- **engagement-type:** CONSOLIDATE
- **Move:** carry R1–R10 into `desc.md`, each with its disposition.
- **Lands:** a register `plan.md`'s critic can test against.
- **Basis:** [S3] (records the ten concerns).
- **WHY:** the goal names a concern register explicitly, and it is what the plan's critic will prosecute, so the end goal gains it directly.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** none
- **Depth-link:** none

### R12 — the offline test strategy in the real composition
- **Goal:** as above.
- **engagement-type:** CONSOLIDATE
- **Move:** carry the test strategy into `plan.md`'s verification steps:
  - format golden and refusals;
  - engine tests over the real Telethon `_call` and the download iterator;
  - worker tests;
  - container and state tests;
  - canaries.
- **Lands:** verification criteria per plan step.
- **Basis:** `critique.md § Test strategy` (defines the tests).
- **WHY:** every claim in the shape is behavioural, and only the real composition observes it, so the end goal gains testable criteria.
- **Priority:** HIGH · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "start from the golden unmarked-batch test" (bc identity preservation is the first invariant to prove)
- **Depth-link:** none

### R13 — the doc corrections
- **Goal:** as above.
- **engagement-type:** DEVELOP
- **Move:** write the v2 section and the qualified failure paragraphs:
  - `message_batch_v1.md`, `worker.md`;
  - the README pointer;
  - album and photo-trail v2 notes;
  - sync and backfill rollback notes.
- **Lands:** docs that state the decided shape and nothing else.
- **Basis:** `critique.md § Doc corrections` (lists the targets).
- **WHY:** the goal names doc corrections, and three docs state today's rule, so the end goal gains a consistent public contract.
- **Priority:** MED · **Confidence:** HIGH · **Essentiality:** core
- **Guidance Mode:** compact
  - "frame the mark as the one missing retrieval outcome" (bc AR-R2)
- **Depth-link:** none

### R14 — re-fetch as a one-message read
- **Goal:** as above.
- **engagement-type:** REFINE
- **Move:** confirm with the maintainer: no re-fetch API; document the one-message read (`after_id = id − 1`, `limit = 1`). Check the returned id; it is a side read that never moves the cursor.
- **Lands:** a confirmed decision and a doc pattern.
- **Basis:** [S2] Q1 (records the question).
- **WHY:** the issue reserved this decision for the maintainer, so the end goal gains the answer `desc.md` needs.
- **Priority:** MED · **Confidence:** HIGH · **Essentiality:** supporting
- **Guidance Mode:** compact
  - "pair it with the album note" (bc a re-fetched member is a new observation)
- **Depth-link:** none

### R15 — album and photo-trail behaviour with marked members
- **Goal:** as above.
- **engagement-type:** TEST
- **Move:** prove three things:
  - a marked member assembles into a post v2;
  - a view embedding it becomes a view v2;
  - a re-observed blob is a conflict, unchanged.
- **Lands:** additions to test_42 and test_43.
- **Basis:** [S3] R5 (records the conflict concern).
- **WHY:** it confirms no harm to two downstream values, so the end goal gains invariant evidence.
- **Priority:** LOW · **Confidence:** HIGH · **Essentiality:** supporting
- **Guidance Mode:** none
- **Depth-link:** none

### R16 — the Telethon facts the design relies on
- **Goal:** as above.
- **engagement-type:** TEST
- **Move:** pin three behaviours with canary tests that run after any Telethon upgrade:
  - the sent wrapper attached to a file chunk's error;
  - the iterator's single timeout retry;
  - the inert pre-check (K5), documented as current behaviour.
- **Lands:** canaries beside test_14 and test_50's.
- **Basis:** [S4] premises 2–3 (establishes the dependencies).
- **WHY:** the predicate's fail-safety rests on these facts, so the end goal gains a design that tells you when Telethon moved.
- **Priority:** MED · **Confidence:** HIGH · **Essentiality:** supporting
- **Guidance Mode:** compact
  - "extend #73's sent-request canary" (bc it already exists)
- **Depth-link:** none

### R17 — the live check on an affected worker read
- **Goal:** as above.
- **engagement-type:** TEST
- **Move:** one affected worker read with `max_refused_files=1`, gated on the maintainer's go.
- **Lands:** the group passes the photo, and the mark names `FLOOD_WAIT_X` or `Timeout`.
- **Basis:** `critique.md § Test strategy` last item (defines the check).
- **WHY:** only Telegram shows that the dialects mark as designed, so the end goal gains a real-world confirmation for `plan.md`'s last step.
- **Priority:** MED · **Confidence:** HIGH · **Essentiality:** supporting
- **Guidance Mode:** none
- **Depth-link:** none

### R18 — the size cap (`too_large`)
- **Goal:** as above.
- **engagement-type:** PURSUE-SEED
- **Move:** put Q3 to the maintainer. Include `too_large` with a byte-cap parameter now, or defer it and accept a later v3-when-used.
- **Lands:** a recorded choice.
- **Basis:** [S2] Q3 (records the trade).
- **WHY:** indirect. It does not affect the stuck reads; it only fixes the format's evolution path.
- **Priority:** LOW · **Confidence:** HIGH · **Essentiality:** peripheral
- **Guidance Mode:** none
- **Depth-link:** none

### R19 — exposure through the pool's strict sources
- **Goal:** as above.
- **engagement-type:** PURSUE-SEED
- **Move:** record the pool as the natural next surface. Its sources are strict, so the predicate applies there, but it needs the 30 s attempt-timeout question answered.
- **Lands:** a deferred note in `desc.md`'s scope boundaries.
- **Basis:** [S2] Q2 (records the scope question); [S3] R7 (records the timing concern).
- **WHY:** indirect. It widens adoption later; #81 lands without it.
- **Priority:** LOW · **Confidence:** MED · **Essentiality:** peripheral
- **Guidance Mode:** none
- **Depth-link:** none

### R20 — stuck files on `get_message_batch`'s ordinary client
- **Goal:** as above.
- **engagement-type:** INVESTIGATE-FRONTIER
- **Move:** open, as a separate concern, the fact that the ordinary client sleeps a stuck file's waits up to six times and then raises `ValueError('Request was unsuccessful …')`.
- **Lands:** a frontier note, or a later issue.
- **Basis:** [S4] premise 3 — `telegrambaseclient.py` defaults `request_retries=5`, `flood_sleep_threshold=60`, `raise_last_call_error=False` (establishes the behaviour).
- **WHY:** indirect. It explains why #81 is worker-only; the goal lands without solving it.
- **Priority:** LOW · **Confidence:** MED · **Essentiality:** peripheral
- **Guidance Mode:** none
- **Depth-link:** none

### R21 — the failing message's id, reported as a diagnostic
- **Goal:** as above.
- **engagement-type:** PURSUE-SEED
- **Move:** hand the candidate to #82: the worker error names the message being processed when a read fails.
- **Lands:** a note on #82.
- **Basis:** `critique.md § Deferred items` AR-P1 (records the deferral).
- **WHY:** indirect. It is diagnostics, and #82 owns it.
- **Priority:** LOW · **Confidence:** HIGH · **Essentiality:** peripheral
- **Guidance Mode:** none
- **Depth-link:** none

### R22 — deterministic local "not obtainable" cases
- **Goal:** as above.
- **engagement-type:** DIAGNOSE
- **Move:** examine why a photo with no usable size, and a declared-size mismatch, still stop a read. Should either become a later reason, or a `downloadable=false` correction?
- **Lands:** a recorded diagnosis.
- **Basis:** [S3] R8 (records the concern).
- **WHY:** indirect. Neither is observed in the stuck groups.
- **Priority:** LOW · **Confidence:** MED · **Essentiality:** peripheral
- **Guidance Mode:** none
- **Depth-link:** none

---

## Excluded

- **Download tolerance (waiting or retrying before marking):** killed by the boundary (#79 closed) and the evidence (the waits recur). It advances nothing.
- **Leaving the format unchanged, or `downloadable=false`, as the mark:** killed; it drops or misstates the message, or hides the absence.
- **Writing v2 whenever the option is on:** killed; it breaks the identity of unmarked observations.
- **Marking on any exception at the file boundary:** killed; it marks local and connection failures.
- **An envelope-level failure list:** killed; records travel alone into posts and views.
- **A durable file-refusal ledger, and a separate file-observation value or retrieval sub-object:** preserved in `innovation.md` and `critique.md` as deferred or frontier. They do not advance a desc-ready shape for #81, so they are left out of the map.
- **Any move that acts on the inquiry's own process** (conclude, iterate, re-run): out of this discipline's kind.

## Telemetry

- **Mode:** root / project-space; entry fresh; index created.
- **Identities:** 22.
  - **Teleological:** 10 (DEVELOP 6, PURSUE-SEED 3, INVESTIGATE-FRONTIER 1).
  - **Epistemic:** 12 (CONSOLIDATE 3, REFINE 3, TEST 5, DIAGNOSE 1).
- **High priority:** 8. **Essentiality:** core 12, supporting 5, peripheral 5.
- **Individuations:**
  - **Splits:** exposure (R8, R19, R20); the rule vs its acceptance (R2 / R3).
  - **Merges:** the inquiry's mark shape, names and token rule into R4.
  - **Uncertain:** 0. **Stale:** 0.
- **Convergence:** met. A second sweep over `critique.md` and `innovation.md` yielded no new identity.
- **Frontier flags:** none.
- **Basis entries:** 27 pointer (via [S1]–[S5] or direct), 0 excerpt, 0 paraphrase, 0 not-recovered. No route needs none.
- **Failure modes checked:**
  - **LAYER 1:** over-merge, under-coverage (R3 found by checking the warm conflict against the critique's question list), wrong grain, goal loss, type misassignment, basis.
  - **LAYER 2:** selection creep (no route chosen), process coupling (process moves excluded), description collapse, manifestation dump.

**Self-assessment: PROCEED.**
