# Critique — issue #81

## User Input

devdocs/work/81-worker-undownloadable-files/traverse/_branch.md — inputs also in that folder: articulate_simple.md, surfacing.md, articulate_warm.md, sensemaking.md (SV6), decomposition.md (P1–P8), innovation.md (ACTIONABLE L-F, C-F, C-G, CM-ADD-2, DT-N, AR-R2; DEFERRED AR-P1/L-C (#82), AR-P2, E-G, C-C, I-C; FRONTIER I-G, AR-R1; KILLED I-P1, I-P3, CM-REMOVE; assembled design A*; concerns U1–U5). Evaluate SV6 plus these candidates against the maintainer's elegance criterion (fewest seams touched, most reuse, no harm to the existing design) and the design's invariants (strict values with total validation, unmarked-batch identity, partial_result protocol, persisted-pending replay, album refusal, pool classification, strict owned client, sanitised vocabularies, Telethon 1.45.0); produce SURVIVE / REFINE / KILL verdicts and the final assembled design for desc.md/plan.md, with the maintainer questions, concern register, test strategy and doc corrections. Worktree .worktrees/81. SAVE the output as devdocs/work/81-worker-undownloadable-files/traverse/critique.md. Public repo: no absolute local paths, no private names.

---

## Phase 0 — Dimension construction

**Extracted from SV6** (constraints C1–C10, principles P1–P5, the warm conflict, #79's evidence).

| # | Dimension | Weight | Success criteria (substance and external-anchor criteria marked †) |
|---|---|---|---|
| D1 | **Correctness:** unsticks the observed reads, and marks only real refusals | critical (5) | † Applied literally to #79's two dialects on the *real* client the consumer uses, the read carries on. † Nothing that is not Telegram's answer about the file ever marks. |
| D2 | **Invariant preservation:** no harm | critical (5) | † An unmarked batch's canonical bytes and `batch_id` are unchanged. `partial_result` and `interrupted` keep their meaning. Persisted-pending replay works. Album refusal unchanged. Strict client unchanged. Pool classification unchanged. |
| D3 | **No silent absence** (P2; a project-specific risk axis) | critical (5) | Every downloadable attachment in download mode is accounted for (a blob or a mark); no consumer can lose a file without a machine-readable statement. |
| D4 | **Consumer safety:** mixed versions, rollback | critical (4) | † Old validators refuse new content with an explicit version error (quoting `_validate_document`). There is a stated consumer-first order and a stated rollback rule. |
| D5 | **Elegance:** fewest seams, most reuse, one rule (the maintainer's criterion) | high (4) | Each new behaviour is an extension of an existing mechanism. The number of touched modules and concepts is minimal. |
| D6 | **Robustness:** pacing, Telethon drift, transient errors | high (4) | † The behaviour under real pacing is bounded and visible. † The design does not depend on a Telethon internal that could silently flip. |
| D7 | **Testability:** offline, in the real composition | medium (3) | Each claim is provable with real Telethon 1.45.0 `_call` and the download iterator over the existing fake sender, plus real files. |
| D8 | **Scope fit:** no tolerance, not #80, not #82 | medium (3) | No waiting or retrying is added; no diagnostics or deadline is built. |

**Dimension validation:**
- **Perspective coverage:** sensemaking's perspectives (technical, user, strategic, risk, resource, systemic, definitional, frame-exit, calibration) each map to a dimension: D1 and D7 / D1 / D4 / D6 / D5 and D7 / D3 / D2 / D2 and D8 / D6.
- **Project-specific risk axes:** D3 (silent absence) and D4 (mixed versions).
- **External-anchor criteria** are stated on D1, D2, D4 and D6 (†).
- **Failure-plane check (axis absence):** the axis on which failure would ride, "which client the consumer actually uses", has no home in SV6. It is added to D1's substance criterion ("on the real client the consumer uses") and probed in Phase 2. This is sub-mechanism (i): upstream under-coverage. Sensemaking's A8 assumed `get_message_batch` was "same layer".

**Frame-premise test** (the candidate space rests on SV6's inherited commitments):

1. **The failure is per file.**
   - *What if wrong:* an account- or connection-level fault would make marks drop healthy files wholesale.
   - *External anchor:* #79's WebSocket run downloaded three neighbouring photos from DC 5 on the same connection, and the blocking photo failed about 2 s later (the run's report: three `completed: true`, then 14 × 503). The TCP account failed the same photo. **Holds.**
2. **The strict client's flood memory is inert (K5).**
   - *What if wrong:* if the pre-check fired, the next file within the wait window would raise a *local* `FloodWaitError(request=GetFileRequest)`. SV6's predicate ("an `RPCError` whose innermost request is `upload.GetFileRequest`") would mark it too, cascading marks across healthy files.
   - *External anchor:* `users.py` stores `self._flood_waited_requests[request.CONSTRUCTOR_ID]` where `request` is the already-wrapped `functions.InvokeWithoutUpdatesRequest(r)` (`:59-63`, `:113-114`), and checks `if r.CONSTRUCTOR_ID in self._flood_waited_requests` on the inner `r` (`:47`). **It holds today, but it is a Telethon internal that could flip.** This premise is fragile, and is prosecuted under S0 below.
3. **The consumer reads through the strict owned client.**
   - *What if wrong:* on Telethon's ordinary client, the observed dialects never reach the engine as Telegram's errors.
   - *External anchor:* `TelegramBaseClient.__init__` defaults are `request_retries=5`, `flood_sleep_threshold=60`, `raise_last_call_error=False` (`telegrambaseclient.py:255-261`). `_call` ends with `raise ValueError('Request was unsuccessful {} time(s)'…)` when `raise_last_call_error` is false (`users.py:133-135`). So `TgData.get_message_batch`, which reads through the persistent ordinary client, sleeps a stuck file's 3–9 s waits up to six times, then raises a plain `ValueError`, not an `RPCError`. **Holds for the worker** (`_account_operation` sets `raise_last_call_error=True`, `request_retries=0`, `flood_sleep_threshold=0`, `receive_updates=False`, `connection_engine.py:706-709`). **Fails for `get_message_batch`.** This RE-TESTs sensemaking A8.

---

## Phase 1 — Fitness landscape

- **Viable region:**
  - an in-record mark under a refined accounting rule;
  - written only into content-derived v2;
  - made by `BatchEngine` on an opt-in;
  - only for a server-answered refusal of the file's own request;
  - on the strict owned client;
  - with old consumers refusing explicitly.
- **Dead regions:**
  - **No format change** (D3, D2): a downloadable record without a blob is refused by v1. Quote: `required = media_mode == 'download' and media['downloadable']` / `if (blob is not None) != required: raise BatchFormatError(...)` (`message_batch.py:145-147`).
  - **`downloadable=false` as the mark** (D3: silent).
  - **Default-on** (D2: the strict contract).
  - **An any-exception predicate** (D1).
  - **Waiting or retrying** (D8; #79's Result line: "7 consecutive `FLOOD_WAIT_X` … each waited out in full").
  - **An envelope-only list** (records travel alone: `album._validate` → `_validate_record(member, value['media_mode'])`, `album.py:78`).
- **Boundary regions:**
  - the guard calibration (V1);
  - container versions (V3);
  - the size cap (V4);
  - exposure beyond the worker (V2);
  - names (V5).
- **Unexplored → explored here:**
  - **(u1)** telling a server answer from a local pre-check raise (premise 2);
  - **(u2)** the ordinary-client path (premise 3).

---

## Phase 2 — Adversarial evaluation

### S0 — SV6's core: in-record mark, refined rule, v2-when-used, opt-in, the "Telegram refused the file" predicate
- **Prosecution:**
  1. **The predicate is weaker than it reads (premise 2).** An `RPCError` with innermost `upload.GetFileRequest` includes a *locally raised* pre-check `FloodWaitError(request=r, capture=diff)` (`users.py:57`), which Telegram never answered. Today the pre-check is inert on strict clients only because of a key mismatch. One Telethon fix would turn a single marked file into a cascade of marks on healthy files for the wait window. That violates D1 and D3.
  2. **A8's exposure in `get_message_batch` doesn't work there** (premise 3). The ordinary client turns the observed dialects into `ValueError`, so marks never fire. Worse, docs would promise a feature that silently doesn't apply.
- **Defense:**
  - **The meaning is anchored:** an observation fact, matching surfacing A1–A2 and the v1 doc's "Null means unavailable or inapplicable".
  - **Location:** forced by records travelling alone.
  - **Version:** the house precedent, quoted: `if self.window is not None: value['version'] = 2` (`sync_store.py:180-181`).
  - **Opt-in:** the right default under missing calibration.
- **Collision.** The defense holds on meaning, location, rule and version. The prosecution wins on two specific edges, the predicate's server-answer test and the exposure surface. Both are fixable inside the frame.
- **Position:** boundary. **REFINE** (see CR-1, CR-2).

### CR-1 (new, from S0's prosecution) — the predicate requires a *server answer*: `error.request` is the strict client's sent wrapper
- **Mechanism.** On the strict owned client (`receive_updates=False` → `_no_updates=True`), every request is sent as `InvokeWithoutUpdatesRequest(r)` (`users.py:59-63`). `MTProtoSender` attaches the *sent* object to the error, verified in #73's `test_real_sender_attaches_the_sent_request`, and test_49 asserts `isinstance(item.file_error.request, functions.InvokeWithoutUpdatesRequest)`. A local pre-check raise carries the bare inner `r` (`users.py:57`). So "Telegram answered" is exactly this: `type(error.request) is InvokeWithoutUpdatesRequest`, and its `query` is an `upload.GetFileRequest`.
- **Prosecution.**
  - **It couples the predicate to a strict-client option and a Telethon internal (error attachment).**
  - **If either changes, what happens?** A local raise stops being distinguishable, or server answers stop carrying the wrapper.
- **Defense.** Both failure directions are **fail-safe**. If the wrapper stops appearing, nothing marks and reads fail exactly as today: no data claim, no silent loss. The coupling replaces a dependence on Telethon *keeping a bug* (K5) with a dependence on Telethon *keeping its attachment contract*, which #73 already relies on (the worker's `request` key) and already pins with a canary. One `isinstance` check reuses `owned_health._request_key`'s unwrap knowledge.
- **Collision.** The defense wins. It converts premise 2's silent-cascade failure into a fail-safe one, at the cost of one check.
- **Position:** viable. **SURVIVE.**

### CR-2 (new, RE-TEST of sensemaking A8) — expose only in the worker's `read_batch` (the strict owned client)
- **Prosecution.**
  - **The library's own `get_message_batch` callers have stuck files too,** and a worker-only feature looks inconsistent.
  - **Pool sources are strict too** (`pool_source._new_client` forces `raise_last_call_error=True`, `flood_sleep_threshold=0`, `receive_updates=False`), so the predicate would work there.
- **Defense.**
  - **The ordinary client can't support the predicate.** On `get_message_batch`'s ordinary client a stuck file surfaces only as `ValueError('Request was unsuccessful …')` after up to six attempts (premise 3). The only discriminator would be that string, which is fragile and not an answer. Exposing it there would ship a no-op.
  - **The pool is feasible but carries the 30 s `attempt_timeout` (U1),** plus sync and backfill's persisted policy. Each is a separate small decision.
  - **The worker is the consumer that needs it:** both stuck groups are worker reads.
- **Collision.** The defense wins for #81. The prosecution's consistency point becomes a documented path: the pool's strict sources are the natural next surface, and `get_message_batch` would need its own owned read path first.
- **Position:** viable. **SURVIVE** (it refines V2: worker only).

### L-F — one integer opt-in, `0` (default) off and `N` meaning "keep up to N refused files", with the (N+1)th refusal failing the read as today
- **Prosecution.**
  - **The cap doesn't stop cross-read damage.** Under real download pacing with `N=1`, each read marks one healthy file and then fails, and the next read marks the next one. A boolean is simpler.
- **Defense.**
  - **It turns silent mass-marking into bounded marking plus a *visible* failure.** The (N+1)th refusal surfaces Telegram's own error, with `wait_seconds` and `request`, so a pacing storm shows up as repeated failures the caller can back off from. A boolean on its own would mark the whole batch silently under pacing (D3, D6).
  - **The integer is the single persistable value future surfaces need** (E-F).
- **Specific failure case** (multi-axis): several stuck files in one batch. One of the stuck positions held more than one album member. With `N=1`, each read passes one stuck file, so progress continues one file per read, which is acceptable. With `N ≥` the number of stuck files, one read passes them all.
- **Collision.** The defense wins. The prosecution's cross-read point is real but bounded and visible. The docs must recommend that callers enable it per position after repeated file failures, or keep `N` small.
- **Position:** viable. **SURVIVE** (caveat: the docs state the pacing trade).

### C-F — the mark's error token is the worker's `describe_error` vocabulary (`health._TELEGRAM_NAMES`, the `_NAME` pattern)
- **Prosecution.** It couples the batch format to Telethon's error tables. Unknown 5xx errors have no table name.
- **Defense.**
  - **The coupling already exists** for health events and worker errors (`describe_error`: `name = health._TELEGRAM_NAMES.get(type(error))`, `worker_protocol.py:271`).
  - **Unknown names map to `null`,** the same rule `describe_error` uses.
  - **One sanitiser:** no exception text can reach a record (D2, C9).
- **Collision.** Defense.
- **Position:** **SURVIVE.**

### C-G — one encoding rule for `MessageBatch`, `TelegramPost` and `PhotoTrailView` (each at its next version only when it holds marked content)
- **Prosecution.**
  - **Two more containers gain version logic** (`album.py` `_validate`: `value['version'] != 1`; `photo_trails.py`: `value['version'] != 1`). That is more seams (D5).
  - **Posts only exist once a consumer has already upgraded.**
- **Defense.**
  - **A4's argument applies to every container.** A v1 document must not hold what v1 says cannot exist. The post format is exact (`_KEYS`, `album.py:20`), and is persisted by consumers (the album SQLite example).
  - **Rollback stays readable.** Without the version, a rolled-back tgdata reading a saved post fails as "post has missing or unsupported fields", which looks like corruption (D4).
  - **Little code.** One shared helper, "does this content hold a mark?", computes every container's version: three call sites of one rule.
- **Collision.** The defense wins if one helper is shared. Three ad-hoc implementations would lose on D5.
- **Position:** **SURVIVE**, provided a single shared helper.

### CM-ADD-2 — #81 touches no sync, backfill or pool code
- **Prosecution.** Persisted states might reject v2 pending batches.
- **Defense.**
  - **They accept v2 through `MessageBatch` itself:** `pending = MessageBatch(value['pending'])` (`sync_store.py:224`) and `pending = MessageBatch(row['pending'])` (`backfill_state.py:94`).
  - **Replay already skips null blobs:** `blob = media['blob'] if media is not None else None` / `if blob is None: continue` (`sync_engine.py:111-114`).
  - **They never produce marks,** because their reader isn't passed the option.
  - **Tests, not code,** prove they carry a v2 batch when one is handed to them.
- **Collision.** Defense.
- **Position:** **SURVIVE.**

### DT-N — re-fetch is a one-message read, documented
- **Prosecution.**
  - **The returned message may not be the target.** If the message was deleted, a read with `after_id = id − 1`, `limit = 1` returns the next message.
  - **It isn't progress.** A consumer could treat the re-fetch batch's `next_after_id` as a cursor advance.
- **Defense.** Both are documentation rules: check the returned id; a re-fetch is a side read that never moves the cursor. No API is needed.
- **Collision.** Defense, with two doc caveats.
- **Position:** **SURVIVE** (caveats in the docs).

### AR-R2 — the docs frame the mark as "the one missing retrieval outcome: attempted and refused"
- **Prosecution:** none material (low stakes).
- **Position:** **SURVIVE.**

### Deferred items (were the deferrals right?)

**AR-P1 / L-C — report the failing message's id** (deferred to #82).
- **Prosecution:** without it, a caller can't build a skip list.
- **Defense:**
  - the chosen policy gates on the *position* (`after_id`), not the id;
  - a marked record names its own message;
  - it is a diagnostic, which is #82's sanitised scope.
- **Verdict:** **SURVIVE as deferred** (record it in #82).

**E-G — `too_large` in #81.**
- **Prosecution of deferral:**
  - **The request asked for it.** The issue body names it: "over a size cap the caller passes (reason `too_large`)".
  - **Deferral means another encoding later,** so v1, v2 and v3 within months (D5).
- **Defense of deferral:**
  - no stuck file needs it (photos are small);
  - v3-when-used is clean under the same rule;
  - it adds a second caller parameter now.
- **Collision:** balanced. The version-churn cost is real, but small and clean. Its value is unevidenced.
- **Verdict: REFINE into a maintainer question** with the trade made explicit: include now (one more reason and one more parameter) or accept a later v3.

**AR-P2 — a computed list of marked ids.**
- **Verdict: SURVIVE as deferred.** A relay can scan; revive on request.

**C-C — the shared predicate in the legacy layer.**
- **Verdict: SURVIVE as deferred.** The legacy layer is out of scope. Note also that the legacy layer runs on the ordinary client (premise 3), so the predicate wouldn't apply there either.

**I-C — a durable file-refusal ledger.**
- **Prosecution:** it adds a store and lets tgdata own a verdict.
- **Defense:** the caller needs no logic.
- **Verdict:** **SURVIVE as deferred.** Revive on relay evidence that the caller-side policy is a burden.

### Frontier items

- **I-G (a separate file observation) and AR-R1 (a retrieval sub-object):** both are redesigns of download mode or the record. The SV6 mark is their incremental, forward-compatible form: a future record redesign can map `blob` and the mark into one retrieval field. **Frontier confirmed.**

### Kills (confirming innovation's)

- **I-P1, DO-NOTHING:** **KILL** confirmed by the quoted blob rule.
  - *Seed:* the format change is necessary iff the message is kept.
  - *I-P1's second variant, v2 always when the option is on:* **KILL** (D2: identity). Seed: the flag is policy, never content.
- **I-P3, the any-exception predicate:** **KILL** (D1, D3). A disk-full `OSError` from `download_blob` would mark a file whose failure is local.
  - *Seed:* marks require an answer *from Telegram*, which CR-1 makes precise.
- **CM-REMOVE, one wait before marking:** **KILL** (D8, plus the evidence that the waits recurred 7 times).
  - *Seed:* time-based leniency belongs to #80's deadline, not to marking.

---

## Phase 3.5 — Assembly (final design for `desc.md` / `plan.md`)

**A-final = S0 refined by CR-1 and CR-2, plus L-F, C-F, C-G, CM-ADD-2, DT-N and AR-R2.**

1. **Meaning.** A mark is an in-record statement of what one read obtained: the attachment exists (`downloadable: true`) and its bytes were not obtained, because Telegram refused the file's own request. It is not a verdict, an interruption or an absence.
2. **Rule.**
   - **In download mode,** a downloadable record has **exactly one** of `blob` or the mark.
   - **Otherwise** it has neither.
   - **Never both;** never a mark in references mode.
   - **The v1 test still holds:** test_19's `('blob', None)` mutation stays refused, because neither is present.
3. **Shape.** One new media key, present only when marked (name to the maintainer; recommended `not_downloaded`):
   - **Mark:** `{"reason": "refused", "error": <Telegram name or null>}`.
   - **Reason:** a closed set, `refused` only for now.
   - **Error:** `health._TELEGRAM_NAMES` names only, under the `_NAME` pattern.
   - **Never present:** wait seconds, codes, request fields or exception text.
4. **Version.**
   - **Batches:** a batch holding at least one mark is version 2; every other batch is byte-identical v1, with the same `batch_id`. The version is derived from content in `MessageBatch._from_records`, so `_interrupted_prefix` inherits it automatically.
   - **Validation:** the validator accepts both; it refuses a mark in v1 and a v2 without one.
   - **Containers:** `TelegramPost` and `PhotoTrailView` follow the same rule through one shared helper.
5. **Engine.** `BatchEngine.fetch_batch(…, max_refused_files=0)` (name to the maintainer).
   - **At 0:** the exact current path.
   - **At N > 0:** the download step catches at the file boundary only. A **server-answered** refusal of the file's own request (CR-1) becomes a mark, and the read continues. The (N+1)th refusal, and every other exception, re-raises the original exception object, so `partial_result` and `interrupted` are unchanged (and the prefix may be v2).
   - **The flag never enters content.**
6. **Predicate** — closed inclusions, on a server answer whose query is `upload.GetFileRequest`:
   - **Marks:**
     - `FLOOD_WAIT_X` (420);
     - the server family Telethon names (`TimedOutError` / 503 `Timeout`, and the internal-error classes in `_call`'s server list) after Telethon's own retry;
     - the file-reference and location 400s (`FILE_REFERENCE_*`, `FILEREF_UPGRADE_NEEDED`, `LOCATION_INVALID`, `FILE_ID_INVALID`).
   - **Still fails the read:**
     - account verdicts (`health.classify` → logged out, banned, restricted);
     - `FLOOD_PREMIUM_WAIT_X`;
     - any other error, any other request;
     - connection, transport, local, budget, format and integrity failures;
     - cancellation.
7. **Exposure.**
   - **In #81:** the worker's `read_batch` only, with a strict integer parameter, valid only with `download_media: true` and at most `limit`.
   - **Deferred,** with reasons:
     - `get_message_batch`: the ordinary client turns refusals into a `ValueError`;
     - the pool: its sources are strict, but the attempt timeout must be weighed;
     - sync and backfill: persisted policy.
8. **Re-fetch.** A one-message read: check the returned id; it is a side read that never moves the cursor. Album assembly's refusal is unchanged, so a re-fetched member is a new observation belonging to a separate collection or a deliberate replacement.
9. **Release.**
   - **Version:** a tgdata minor version.
   - **Order:** consumers that validate batches upgrade first; no producer sets the parameter before they do.
   - **Rollback:** only after any pending sync or backfill batch holding marks is acknowledged (an older tgdata refuses v2 at load).

**Prosecution of the assembly:**
- **Does the worker-only scope still harm no one?** Yes: no other surface changes.
- **Is anything left unprovable offline?** No. Every claim has a test route in the real composition (below).
- **Elegance:** in substance it touches four modules.
  - `message_batch.py`: rule, version, helper;
  - `batch_engine.py`: one guarded `try`, plus the predicate (or a small helper beside `owned_health`);
  - `worker_protocol.py` and `worker_engine.py`: one parameter;
  - `album.py` and `photo_trails.py`: a one-line version derivation each.

  Each reuses an existing mechanism:
  - `sync_store`'s version-when-used;
  - `describe_error`'s names;
  - `_request_key`'s unwrap;
  - `BatchEngine`'s options;
  - the worker's strict parameters.

**Defense:** it unsticks exactly the observed reads (D1, on the strict client the worker uses), makes every absence explicit (D3), and leaves every unmarked observation untouched (D2).

**Verdict on the assembly: SURVIVE (clean on every critical dimension).**

---

## Maintainer questions (to settle at `desc.md`)

1. **Re-fetch.** Confirm: no re-fetch API in #81; the one-message read is documented as the re-fetch. *(Recommended.)*
2. **Scope.** Confirm the worker only in #81.
   - *Pool next:* strict sources, so it is feasible, with the 30 s attempt-timeout question.
   - *`get_message_batch`:* not supportable on its ordinary client without an owned read path.
3. **Size cap.** Defer it, accepting that adding `too_large` later is a v3-when-used. Or include it now as a second reason with its own byte-cap parameter.
4. **Names.** Media key `not_downloaded`, reason `refused`, parameter `max_refused_files`. *(Recommended; alternatives welcome.)*
5. **Release.** A minor version bump (0.2.0), with the consumer-first note.

## Concern register

| # | Concern | Severity | Disposition |
|---|---|---|---|
| R1 | Real download pacing with plain `FLOOD_WAIT` marks up to N healthy files per read | medium | bounded and visible (the (N+1)th fails); docs recommend per-position enabling or a small N |
| R2 | Telethon drift: the pre-check (K5) or error attachment changes | medium → low | CR-1 makes both directions fail-safe; canaries pin the attachment and single-timeout-retry behaviour |
| R3 | An old consumer receives v2 | medium | explicit version refusal; consumer-first release order |
| R4 | Rollback with a v2 pending sync or backfill batch | medium | an older tgdata refuses state at load; rule: acknowledge marked pending batches before rollback |
| R5 | A re-fetched member conflicts with its marked observation in album assembly | low | refusal unchanged by design; docs: a separate collection or a deliberate replacement |
| R6 | A v2 `partial_result` (prefix holding marks when the cap is exceeded) | low | the relay validates `partial_result` with the same upgraded `MessageBatch` |
| R7 | About 16 s per stuck 503 file (Telethon's own retry) vs #80's future deadline and the pool's 30 s timeout | low (#81) | noted for #80; the pool is deferred |
| R8 | Deterministic local "not obtainable" cases (a photo with no usable size; a declared-size mismatch) still stop a read | low | unchanged; noted as candidates for a later reason |
| R9 | `get_message_batch` (ordinary client) stuck files surface as `ValueError` after about 36–56 s of retries | low (out of scope) | noted; a separate issue if wanted |
| R10 | Downloads produce no health event; the mark is the only trace | low | #82 (and AR-P1's failing-message id) |

## Test strategy (offline, the real composition)

- **Format (test_19 and a new test module):**
  - a golden check: an unmarked batch's canonical bytes and `batch_id` are computed by today's code and must not change;
  - a v2 round-trip;
  - refusals: blob plus mark; neither; a mark in references mode; a mark in v1; a v2 without a mark; an unknown reason; a bad error token; extra mark keys;
  - the old `('blob', None)` mutation is still refused;
  - the `_interrupted_prefix` of a marked batch is v2;
  - a simulated older validator (today's `_validate_document`) refuses v2 with the version error.
- **Engine** (real Telethon 1.45.0 `_call` and `_DirectDownloadIter` over test_49's fake sender, with errors from `rpc_message_to_error`, the sent request attached via the existing `attach_sent_request` path):
  - `FLOOD_WAIT_X` and 503 `Timeout` at a photo's offset 0 → marked; the read continues; the next file downloads;
  - the 503 reaches the engine only after Telethon's single retry;
  - with `max_refused_files=0` → today's outcome and `partial_result`, unchanged;
  - with the cap exceeded → the original exception, and the prefix holds the earlier marks (v2);
  - each exclusion fails as today: an account verdict, `FLOOD_PREMIUM_WAIT`, a non-file request error, a connection cut, an `OSError` from `download_blob`, `ReadBudgetExceeded`, a size mismatch;
  - a locally raised pre-check `FloodWaitError` (bare request) does **not** mark (CR-1);
  - no temporary file remains;
  - heartbeat phases continue.
- **Worker (test_49):**
  - the parameter accepted with `download_media: true`, refused without it and above `limit`;
  - a v2 reply;
  - replies byte-identical with the parameter absent.
- **Containers and state (test_42, test_43, test_22, test_25):**
  - a marked member assembles into post v2;
  - a view embedding it becomes view v2;
  - a re-observed blob is a conflict;
  - a v2 pending batch persists, reloads and replays without file checks.
- **Canaries:** the server-answer wrapper attachment for file chunks (extends #73's canary); the single timeout retry; K5, documented as current behaviour.
- **Live check** (gated on the maintainer's go): one affected worker read with `max_refused_files=1`. The group passes the photo, the mark names `FLOOD_WAIT_X` or `Timeout`, and later reads continue.

## Doc corrections

- **`docs/message_batch_v1.md`:**
  - v1 unchanged;
  - new section "Version 2 — files not downloaded": the rule, the key, the reasons and error tokens, version-when-used, how v1 readers refuse v2;
  - the failure section: the cursor passes a record whose file Telegram refused, only in v2 and only on request.
- **`docs/worker.md`:**
  - the new `read_batch` parameter and its pacing trade;
  - the download-failure section qualified (unchanged with the parameter absent);
  - the consumer-first order;
  - the re-fetch pattern.
- **README "Stable message batches":** keep "`next_after_id` never passes an unfinished record/file" (a marked record is finished); add a one-line pointer to v2.
- **`docs/album_assembly.md`, `docs/photo_trails.md`:** post and view v2 when they hold marked members; the re-fetch conflict note.
- **`docs/daily_continuation.md`, `docs/backfill_runs.md`, `docs/backfill_state.md`:** they carry v2 pending batches; the rollback rule.
- **Release notes:** the version bump, consumer-first order, rollback rule.

---

## Phase 4 — Coverage and convergence

**Accumulator:**

| Verdict | Candidates |
|---|---|
| SURVIVE | CR-1, CR-2, L-F, C-F, C-G (shared-helper condition), CM-ADD-2, DT-N (doc caveats), AR-R2, the A-final assembly |
| SURVIVE as deferred | AR-P1 (#82), AR-P2, C-C, I-C |
| REFINE | S0 (absorbed by CR-1 and CR-2); E-G (into a maintainer question) |
| Frontier | I-G, AR-R1 |
| KILL | I-P1 (both variants), I-P3, CM-REMOVE |

**Coverage:**
- **Every innovation candidate was evaluated,** and two regions unexplored upstream (u1: server answer vs local raise; u2: the ordinary-client path) were explored, producing CR-1 and CR-2.
- **No unexplored region adjacent to the viable region remains.** The remaining boundary items are maintainer decisions, not unexplored design space.

**Convergence:**
- **One clean SURVIVE exists** (A-final), with no caveats on critical dimensions.
- **This is a single critique pass.** Stability is judged within the pass: the landscape changed once (premises 2 and 3 → CR-1, CR-2), and re-checking A-final against all dimensions produced no further change.
- **External anchors are cited** for every load-bearing claim (source lines in `message_batch.py`, `sync_store.py`, `backfill_state.py`, `album.py`, `worker_protocol.py`, `connection_engine.py`, Telethon `users.py` and `telegrambaseclient.py`; #79's run data). So **mechanism independence: validated**, not quarantined.

**Signal: TERMINATE.** Ranked survivors:
1. **A-final** (the assembly above);
2. its components, CR-1 and L-F being the most load-bearing refinements.

## Convergence telemetry

- **Dimension coverage:** 8/8 dimensions applied; all four critical dimensions tested on every surviving candidate.
- **Adversarial strength:** STRONG. Two prosecutions changed the design: CR-1 from premise 2, and CR-2 from premise 3, a RE-TEST of sensemaking A8. Kills were confirmed with quoted code.
- **Landscape stability:** CHANGED in this pass (two new viable refinements), then STABLE on re-check.
- **Clean SURVIVE:** yes (A-final).
- **Failure modes:**
  - **#8 axis absence:** caught at Phase 0. "Which client the consumer uses" was missing upstream, then added.
  - **#2 rubber-stamping and #3 nitpicking:** not observed. There are 4 kills and several refines, and every survivor was defended.
  - **#9 external-grounding absence:** not observed (anchors quoted).
  - **#5 false convergence:** not observed (a clean survivor, with explored gaps).
  - **#7 self-reference:** not applicable.

**Output: PROCEED.**
