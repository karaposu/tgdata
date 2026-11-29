# Articulate (warm) — issue #81

## User Input

devdocs/work/81-worker-undownloadable-files/traverse/_branch.md + devdocs/work/81-worker-undownloadable-files/traverse/surfacing.md + devdocs/work/81-worker-undownloadable-files/traverse/articulate_simple.md (worktree .worktrees/81; triage.md in the parent folder is surfacing's prior artifact) — SAVE the output as devdocs/work/81-worker-undownloadable-files/traverse/articulate_warm.md. Public repo: no absolute local paths, no private names.

---

**Warm round:** 0 (first warm run, on the first surface plus triage's 36 items).
**Substrate:**
- *Information:* `surfacing.md` (regions A–G, 42 items), `../triage.md` (36 items), and the step-W full read of `tgdata/`.
- *Constraints:* the cold MQ answers and Deconstruct in `articulate_simple.md`.

## Carried unchanged (class a)

- **Itemize:** count 1 — I1.
- **Deconstruct:**
  - *Deliverable:* a decided design framing — the meaning and shape of an unfetched downloadable file in tgdata's batch reads.
  - *Kinds:* per-point decisions or maintainer questions; a concern register; a test strategy; doc corrections.
  - *Bounds:* the batch read path and every producer, validator, store and consumer of the format; Telethon 1.45.0 and Python 3.11+; no code, no live tests.
- **MultiDepth literal:** "What is the most elegant meaning and shape for 'a downloadable file the read could not fetch' in tgdata's batch reads? Keep the message as a marked record (no blob plus a bounded reason) and let the read carry on, instead of failing the whole read, without harming the existing design."

## Re-anchor — MQ2, committed

**Q:** What context does the response need, now that the project material is in view?

**Committed context-need.** The task bears on five concrete facets:

1. **The media record's validity rule and identity.**
   - **The rule:** `message_batch._validate_record`'s blob rule (`(blob is not None) != required`), the exact `_MEDIA_KEYS`, `VERSION = 1`, and `_validate_document`'s version refusal.
   - **Identity:** `batch_id` covers media, so a marked read and a fetched read are different observations (surfacing B1, C3, C4).
   - **The split:** `downloadable` describes the *attachment* and `blob` the *outcome*; the format's own "null means unavailable" (A1, A2).
2. **The producer and its error surface.**
   - **The download step:** `BatchEngine._fetch_batch`, with `download_blob` around `client.download_media`.
   - **The strict client:** it raises the first flood wait or server error as itself (E3).
   - **Telethon's iterator:** one built-in timeout retry, and file-reference refresh for documents only (E1).
   - **The observed dialects of "won't serve":** `FLOOD_WAIT_X` on one account, 503 `Timeout` on the other, at offset 0 (E4).
   - **A photo with no usable size** fails locally today (E2, G2).
3. **Everything that re-validates or interprets a record:**
   - `TelegramPost` and `assemble_albums`' full-record equality, and the album doc's "separate collections for independent observation policies" (B5, B6, F2);
   - photo-trail followers, which check `kind` and never the blob (F1);
   - the persisted pending batches in sync and backfill state, revalidated on load;
   - `_verify_media`, which skips null blobs (B3);
   - the pool's capture, the worker's `partial_batch`, and external `from_json`;
   - the examples, which build media dicts by hand (F3).
4. **The house precedents for evolving a persisted value safely:**
   - *version only when used:* `sync_store` writes v2 only when a window exists, and `LoginFlow` adds `transport` to the binding only when it isn't the default (C1, C2);
   - *keep going, record None:* the legacy per-file rule, with `ReadBudgetError` still raising (A8);
   - *bounded failure vocabularies:* `describe_error`, `backfill_engine._failure`, `health._TELEGRAM_NAMES`, `account_pool._failure` (D1–D5).
5. **Classification:**
   - **Health:** a file flood wait classifies as an account-scope request wait in health (E5), although downloads bypass `__call__`, so owned operations record none.
   - **Account vs file vs connection:** the pool's `_failure` already separates `waiting`, `transport`, `local` and account verdicts (D5).

**Also in the step-W workspace and bearing on the caller side** (already read, so no new territory):
- `worker_protocol._parameters`' allowed `read_batch` keys;
- `BatchEngine.fetch_batch`'s signature;
- `SyncEngine.initialize`'s fixed `media_mode`;
- `BackfillStartRequest`'s immutable media and batch policy.

These decide where a caller option would have to live, and whether sync and backfill would persist it.

**Material-change judgment:** unchanged territory. Every facet above lies in regions surfacing already traversed, or in the step-W full source read. The anchor sharpened from "the batch format and its consumers" to these five facets, but did not move to new territory. **Fixpoint at round 0: no re-surface needed.**

## On-trigger re-runs (class b)

### MQ4 — boundary (re-run: context revealed concrete exclusions)
**Identified ambiguities and exclusions:**
- **Carried from cold:**
  - no harm to the listed invariants;
  - no tolerance (#79 closed);
  - no #80 or #82 built here;
  - no code, no live tests;
  - no absolute paths or private names.
- **Newly concrete from context:**
  - **Existing batches keep their identity.** Batches without a mark must keep their exact bytes and `batch_id` (C1, C2, B1).
  - **No downgrade on replay.** A saved observation is never stripped or re-fetched (B2, B4).
  - **No silent re-fetch into saved album posts.** Album assembly's conflict refusal stays (B5).
  - **`interrupted` keeps its meaning.** It must not be repurposed for "file not obtained" (A6).
  - **Not every unobtainable file is the file's fault.** `ReadBudgetError` and local storage failures stay failures, as the legacy rule already carves out (A8, triage watch-for 7).
- **Still unclear:** whether "instead of failing the whole read" excludes only whole-read failure, or every failure-shaped outcome.

### MQ1 — verdict (re-run: context made its ambiguities concrete)
**Identified ambiguities:**
- **Premise or candidate.** Context makes the marked record the reading closest to existing precedent: the attachment-vs-outcome split (A1) and the legacy per-file rule (A8). But a caller-driven skip stays plausible, because no caller input to skip files exists (surfacing's confirmed-absent list). Open.
- **Meaning or shape.** Both are concrete now:
  - **Meaning:** a fresh observation lacking bytes, not a downgrade (B4); a different observation from a fetched one (B1, B5).
  - **Shape:** a new key, a version, a reason vocabulary.
- **Which reads.**
  - **The shared engine:** `BatchEngine` serves the worker, `get_message_batch`, the pool, sync and backfill.
  - **Caller policy is persisted:** sync and backfill persist their media policy (`media_mode` at initialisation; `BackfillStartRequest`).
  - **So scope is a real choice:** a worker-only option, or a library-wide read option that durable progress would also have to persist.
- **The standard for "elegant".** Context supplies a project-specific candidate: the version-only-when-used precedent (C1, C2), next to the maintainer's criterion (fewest seams, most reuse, no harm) and conceptual clarity.

### MQ3 — intent (not re-run)
Surfaced context did not change the action endpoints. The decision set, ranked shapes, maintainer questions, concern register, test strategy and doc corrections all carry over unchanged.

### MultiDepth-WHY (not re-run)
Surfaced context did not change the motivation set: operational, data completeness, design integrity, future-proofing, observability, risk minimisation.

### MQA (re-run: MQ2, MQ4 and MQ1 re-ran)
- **Reconcile.** MQ1's "which reads" and MQ4's "batches without a mark keep their identity" share one joint axis: **where the new behaviour is switched on**, and whether a batch that never uses it is byte-identical to today's. This is the version-only-when-used axis. It is identifiable with confidence from C1 and C2.
- **Surface (irreducible).** MQ1's "premise or candidate" and MQ4's unclear exclusion still overlap without a clear joint axis, as in the cold pass.
- **Surface (irreducible).** MQ2 facet 5 (classification) and MQ4's "not every unobtainable file is the file's fault" overlap. Which errors count as "the file" is the same question seen from two sides. The joint axis — a classification rule — is not identifiable without evidence the inquiry doesn't have (whether file waits are ever transient; frontier).

## Conflict detection (class c)

**Identified conflicts:**

1. **"No blob for a downloadable file" vs "don't harm the blob-iff-downloadable rule."**
   - **What the request says:** keep a downloadable file's message with no blob, in download mode, *and* leave "the blob-iff-downloadable rule" unharmed.
   - **What the code says:** v1's validator encodes that rule as exactly the combination the request wants to permit. In download mode a downloadable record must have a blob (`_validate_record` `:144-147`; `docs/message_batch_v1.md` "each downloadable attachment must have a complete blob").
   - **Every keep-the-message reading changes the rule's literal text,** even the caller-driven skip. Only "end the batch before the file" leaves the text intact, and it does not unstick a read.
   - **Severity: resolvable by re-anchoring.** Re-anchor the invariant onto its purpose: never a blob without a supported attachment, and never a silently missing blob in download mode. Downstream must then choose between refining the rule ("a blob iff downloadable and obtained; otherwise an explicit mark") and any alternative that keeps the literal rule by other means. **MED-FLAG, `content-conflict`.**
2. **"Keep v1 and its `batch_id` identity unharmed" vs "a format change".** The version-only-when-used precedent (C1, C2) shows the two are compatible: unmarked batches keep v1 bytes and ids, and only batches with a mark differ. **No conflict, only a gap,** which the re-anchor fills.
3. **"Album assembly's refusal of conflicting observations" vs "re-fetch".** Re-fetching a marked member and assembling the result into the same saved post collides with the refusal (B5). But the album doc already prescribes separate collections for independent observation policies (B5, B6). **A gap for the re-fetch decision, not a contradiction of the premise.**

No severe conflict.

**`content-conflict` flag:** raised, **severity: resolvable** (MED-FLAG), for conflict 1. No clarifying-question payload, since it is not severe.

## Rephrase — re-fired (the anchor has settled)

**Considered articulations,** in project vocabulary. Each is a plausible reading; none is committed.

1. **Minimal, additive.**
   - **The switch:** a strict `read_batch` option in the worker protocol, defaulting off. With it on, `BatchEngine` keeps a downloadable record whose `upload.GetFileRequest` fails with a file signature: no blob, plus a bounded reason.
   - **The format:** the batch is written as a new version only when it holds such a record, so every other batch keeps v1 bytes and its `batch_id`.
   - **Out of scope:** sync, backfill and the pool are untouched.
2. **Format-level.**
   - **The record:** the media record gains a first-class "not obtained" state: blob null with a reason from a bounded vocabulary like `describe_error`'s.
   - **The readers:** every strict reader may emit it. `TelegramPost`, photo trails, and the persisted sync and backfill states accept both shapes.
   - **The upgrade:** the version change is consumer-first and written only when used.
3. **Caller-driven.**
   - **Who decides:** tgdata never decides that a file is stuck. The caller — the worker's relay, after N failed reads — names messages whose files to skip.
   - **What tgdata does:** `BatchEngine` emits those records with a "skipped by request" reason, and an in-read file failure still fails the read as today.
   - **Re-fetch** is the caller dropping the id from its list.
4. **Meaning-first.**
   - **What a mark is:** a complete observation whose attachment exists (`downloadable` true) and whose bytes were not obtained (`blob` null, with a reason).
   - **What follows:**
     - the cursor passes it;
     - replay returns it unchanged;
     - `interrupted` keeps its meaning;
     - a later successful fetch is a different observation, belonging to a separate collection, so album assembly's refusal stays correct.
   - **Shape follows meaning.**
5. **Decision-routing.** Sort the ten points:
   - **Decidable from code and evidence:**
     - cursor semantics;
     - local and budget errors stay failures;
     - account verdicts and connection cuts fail the read;
     - version only when used;
     - `interrupted` unchanged.
   - **The maintainer's:**
     - opt-in or default;
     - worker-only or library-wide;
     - in-read first failure or a caller-driven cross-read decision;
     - re-fetch;
     - accepting the rule refinement in conflict 1.

**Composition check:**
- **Deliverable shape:** every variant keeps the framing deliverable.
- **Ambiguity span:** together they span MQ1 (premise or candidate, meaning or shape, which reads), MQ2's facets, and MQ4's new boundaries.
- **NOT-list:** none reintroduces tolerance, builds #80 or #82, alters an unmarked batch's identity, or repurposes `interrupted`.
- **Substrate:** project vocabulary only.

## Loop telemetry

- **Rounds:** 0 re-surfaces (fixpoint at round 0).
- **Anchor moved?** Sharpened within the surfaced territory, not moved.
- **Content-conflict:** resolvable (1), on the blob rule; none severe.
- **Termination:** fixpoint.

## Self-check (inherited LAYER 1 plus warm-specific)

- **LAYER 1 modes 1–9:** none fired. The MQ2 commitment is the warm pass's sanctioned commitment, not a 2-shape violation; MQ1 and MQ4 remain ambiguity lists.
- **False-positive conflict:** checked. Conflict 1 is a literal contradiction between two stated requirements, not a gap.
- **Crying wolf:** checked. Graded resolvable, not severe.
- **Adjudicate instead of identify:** checked. Neither side is declared right; two resolutions are named.
- **Ignore the trigger:** checked. MQ3 and the WHY axis were not re-run.

## Self-assessment verdict

**MED-FLAG** — `content-conflict`, severity resolvable: the request both protects the blob-iff-downloadable rule and asks for a downloadable record without a blob. Re-anchored onto the rule's purpose; downstream must decide its refinement. No question payload. Proceed.
