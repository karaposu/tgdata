# Innovation — issue #81

## User Input

devdocs/work/81-worker-undownloadable-files/traverse/_branch.md — inputs also in that folder: articulate_simple.md, surfacing.md, articulate_warm.md, sensemaking.md (SV6 stabilized model), decomposition.md (pieces P1–P8 with interfaces, three hidden couplings, open V1–V6). Generate ideas that could make the #81 design MORE elegant or SAFER without harming the existing design — alternatives to the SV6 choices (mark location/shape/name, version-only-when-used, opt-in form, classifier predicate, pacing guard V1, exposure V2, container versions V3, size cap V4, worker parameter V6, re-fetch) and unrealised concerns — for Critique to evaluate. Worktree .worktrees/81. SAVE the output as devdocs/work/81-worker-undownloadable-files/traverse/innovation.md. Public repo: no absolute local paths, no private names.

---

## Phase 1 — Seed

**Seed (gap and dissatisfaction).** SV6 settles the core: an in-record mark, the refined accounting rule, version only when used, an opt-in `BatchEngine` capability, and a predicate of "Telegram refused the file's own request". Six choices are open:
- V1 — the pacing guard;
- V2 — exposure beyond the worker and `get_message_batch`;
- V3 — container versions;
- V4 — the size cap;
- V5 — names;
- V6 — the worker parameter's form.

Three couplings are also live: the flag must not leak into content; prefixes inherit marks; the exception must keep its identity.

**Direction (why it matters).** The maintainer judges by elegance: fewest seams, most reuse, no harm. The candidates that matter make the open choices *collapse into existing mechanisms*, or make the change *safer for consumers that are not upgraded*.

**Methodology mode.**
- **Inherited:** Standard default (the seed says "generate ideas … alternatives … for Critique").
- **Alternative:** Contrarian-rethink, Framer-weighted.
- **What would follow:** the candidates would mostly attack SV6's committed core (in-record mark, opt-in, version rule) rather than fill V1–V6. That is useful as a guard against frame lock, but it would under-serve the six open choices.
- **Decision:** default. The Inherited Frame Audit and the piece-level inversions below supply the contrarian pressure.

**Meta-decision pieces** (from decomposition):
- **P1** — mark shape and version: an evaluation criterion, and property (v) via the ADD-CONTENT shape;
- **P3** — the predicate: an evaluation criterion;
- **P5** — exposure: property (v), a scope shape.

Each gets a piece-level inversion.

---

## Phase 2 — Generate (seven mechanisms × generic / focused / contrarian)

### Lens Shifting (Framer)
- **L-G (generic): the durable-pipeline lens.** Evaluate the mark as a receiver that acknowledges batches would see it.
  - **What follows:** the mark must replay identically (already true) and must let the receiver schedule a re-fetch. The record already carries the message id and the media id, so the mark needs no extra fields.
  - **Effect:** confirms the minimal mark.
- **L-F (focused): one knob for opt-in and guard.** Evaluate V1 under two caller lenses: the caller turns the option on *after N failures at a position*, or keeps it *always on*.
  - **Gated use:** a pacing storm is unlikely, and a guard is noise.
  - **Always on:** a guard matters.
  - **Candidate:** carry both in one value. The opt-in is an integer `max_unobtained_files` (name open):
    - `0` (the default) means off, exactly today's behaviour;
    - `N` means mark up to N refused files in this read;
    - the (N+1)th refusal fails the read as today, with the prefix.
  - **Effect:** V1 and V6 collapse into one JSON-safe scalar.
- **L-C (contrarian): the purist lens.** "tgdata surfaces, the caller decides" makes even opt-in marking a tgdata decision. The purest form: tgdata *reports* the failing message's id, and the caller tells the next read what to skip. This revives the skip list that K8 killed, by first fixing K8.

### Combination (Generator)
- **C-G (generic): one encoding rule for every container.** Combine `sync_store`'s v2-only-with-a-window with `LoginFlow`'s transport-in-hash-only-when-non-default to get a single rule: a canonical value is written at its next version only when it holds the new content.
  - **Applied:** `MessageBatch` (v2 iff a mark), `TelegramPost` (v2 iff a marked member) and `PhotoTrailView` (v2 iff it embeds a v2 post). The version is computed from content in each constructor.
  - **Effect:** V3 becomes the same rule, three times.
- **C-F (focused): one token vocabulary.** Combine the mark with `describe_error`'s vocabulary.
  - **The mark's error token:** `health._TELEGRAM_NAMES` (`FLOOD_WAIT_X`, `Timeout`, …), checked with the same `_NAME` pattern the worker uses.
  - **Effect:** the mark and the worker's error speak one dialect that consumers already parse, and there is no second sanitiser.
- **C-C (contrarian): share the predicate with the legacy layer.** Give the legacy `download_media_by_id` and `_process_message` the same file-refusal predicate, so legacy logs tell a refused file from a local failure.

### Inversion (Framer)
- **I-G (generic, system level).** Invert "the read downloads files":
  - **First inversion:** the read never downloads, and files are a separate observation.
  - **Second inversion, about the system:** a batch observes *messages*, and a separate "file observation" value records retrieval per media id. Batches stay references-only.
  - **Effect:** a redesign that removes the format change for batches but adds a value type and changes the download-mode pipelines.
- **I-P1 (piece level, P1, intervention-shape axis).** P1 commits to ADD-CONTENT (a new field, and v2).
  - **Inverted to DO-NOTHING:** no format change; report undownloaded files in a side channel (a worker frame field) next to an unchanged v1 batch.
  - **What follows:** the record would still hold a downloadable attachment without a blob in download mode, which v1 refuses. To stay valid it would have to drop the message (data loss) or set `media=null` (a misstatement). So DO-NOTHING on the format is impossible while the message is kept.
  - **Inverted to "v2 always when the option is on":** an opted-in read with no refusals would differ in identity from an ordinary read (hidden coupling 1).
- **I-P3 (piece level, P3).** Invert "mark only on Telegram's answer about the file" to "mark on any exception at the file boundary except cancellation". It is the simplest predicate, and a single `except`.
- **I-C (contrarian, the decision owner).** Invert "tgdata keeps no cross-read state". tgdata keeps a small durable *file-refusal ledger*, a SQLite file like `ReadBudget`, recording (chat, message, media id, count). It marks only when the same file was refused at least N times across reads. "Stuck" becomes an evidenced tgdata verdict, and the caller needs no logic.

### Constraint Manipulation (Framer; both directions)
- **CM-ADD-1 (generic):** "the option has one name and one meaning in the worker and in `get_message_batch`". This forces V6's form to match the library keyword (an integer, per L-F).
- **CM-ADD-2 (focused):** "#81 touches no sync, backfill or pool code". This forces V2 to be deferred. P2 reduces to tests and docs: persisted states already accept v2 through `MessageBatch`.
- **CM-REMOVE (contrarian):** remove "no waiting". Wait out one flood wait (≤ 10 s) on the same chunk once before marking. It costs 3–9 s per stuck file, and might spare a healthy file under one-off pacing.

### Absence Recognition (Generator; patch and redesign, both directions)
- **AR-P1 (patch): the missing failing-message id.** The failing message's id is not reported (K8).
  - **Candidate:** `BatchEngine` attaches the id of the message being processed to the raised error, and the worker adds `message_id` to the error record when present.
  - **What it gives:** a relay could log exactly which message blocks, choose a re-fetch, or build a skip list. It is useful even with marking off. It overlaps #82.
- **AR-P2 (patch): no way to list marks without a scan.** A consumer can't list a batch's marked records without scanning. Candidate: a computed property, for example `batch.unobtained_ids`, stored nowhere.
- **AR-R1 (redesign, what's missing).** Designed from scratch, a media record would separate the *attachment* (kind, id, mime, name, size, downloadable) from the *retrieval*: null in references mode, `{blob}` when obtained, `{mark}` when not. SV6's blob-or-mark is the incremental form of this; a full record redesign is the clean form.
- **AR-R2 (redesign, already present in another form).** The project already expresses retrieval outcomes in partial form:
  - a blob means "obtained";
  - references mode means "not attempted";
  - legacy `None` means "not obtained, reason lost";
  - `partial_result` means "the read stopped before this file".

  The mark is not new machinery. It names the one outcome missing from that set, "attempted and refused", in the place the others live.

### Domain Transfer (Generator; one native source, two distant)
- **DT-N (native, version control): large-file pointers.** A repository keeps a pointer (object id and size) when the object is not fetched, and fetching is a separate command. The media record with its id and size is already such a pointer.
  - **The mark:** "pointer kept, object not fetched".
  - **Re-fetch:** the one-message read (K7).
  - **Effect:** confirms re-fetch as a separate step, and that the mark carries no volatile data.
- **DT-F (data systems): schema evolution and nulls.**
  - **Writer schemas:** schema-evolving formats use a newer writer schema only when new fields are needed, which is version-only-when-used in another domain.
  - **Nulls without reasons:** SQL's NULL-without-reason is a known pain, which supports a closed reason in the mark.
  - **The contrast:** those formats let old readers ignore unknown fields, while tgdata's exact keys refuse them deliberately. That is the reason an explicit version error beats an additive key.
- **DT-C (digital preservation): failed captures.** Web archives keep a *failed capture* as a record of what was attempted and what the server answered (status, time), never as a verdict on the resource. This supports the observation-fact meaning (A1), and an error token rather than "unavailable".

### Extrapolation (Generator)
- **E-G (generic): larger files.** As media grows (1 GB+ videos), a size cap becomes necessary for worker throughput. Candidate: include `too_large` (V4) in #81's closed reason set, with the caller-passed cap.
- **E-F (focused): old history refuses more often.** As groups age, old media more often returns file-reference or location errors, so marks become common in backfill (old history) and sync exposure will be wanted soon. Candidate: make the option a plain JSON-safe scalar now (L-F's integer), so `BackfillStartRequest` or sync enrolment can persist it later without redesign.
- **E-C (contrarian): stuck files become rare.** If Telegram stops refusing these files, the option becomes dead weight. Candidate: keep the footprint to one guarded `try` at the file boundary, one validator rule and one version computation.

---

## Inherited Frame Audit

**Seed-level central assumption:** "keep the message, mark the file in-record, opt-in, caller owns stuck".

**Challenged by:**
- I-G: a separate file observation, so no in-batch mark;
- I-C: a tgdata-owned ledger, so the caller does not own "stuck";
- L-C and AR-P1: a caller skip list, so no in-read marking;
- CM-REMOVE: one wait before marking.

Challenged.

**Piece-level commitments:**

| Piece | Commitment | Challenged by |
|---|---|---|
| P1 | an in-record field; v2 only when used | I-P1 (DO-NOTHING; v2 always), AR-R1 (a retrieval object), DT-F (lenient readers, considered and contrasted) |
| P3 | the predicate is "Telegram's answer about the file" | I-P3 (any exception) |
| P5 | the worker plus `get_message_batch` only | CM-ADD-2 (forces deferral) and E-F (pressure to widen) |

All challenged. **The audit does not fire.**

---

## Phase 3 — Test

Legend for the five tests:
- **N** — novelty;
- **S** — scrutiny survival: the strongest objection, and whether it survives;
- **F** — fertility;
- **A** — actionability;
- **MI** — mechanism independence.

| Id | N | S (strongest objection → outcome) | F | A | MI | Disposition |
|---|---|---|---|---|---|---|
| **L-F** integer opt-in carrying the guard | yes | "N is arbitrary." → The caller chooses it; 0 keeps today's contract; and under real pacing the damage is bounded to N files per read. Survives. | high: one scalar persists later (E-F) | yes | Lens + Constraint (CM-ADD-1) + Extrapolation (E-F) | **ACTIONABLE** |
| **C-F** reuse `describe_error`'s tokens | moderate | "It couples the batch format to Telethon's error tables." → Already the case for health and worker errors, and tokens are pattern-bounded. Survives. | medium | yes | Combination + DT-F | **ACTIONABLE** |
| **C-G** one encoding rule for batch, post and view | yes | "Posts are local projections; versioning them is churn." → A post *is* persisted by consumers (the album SQLite example), and without its version an older tgdata refuses it as corruption ("missing or unsupported fields"). Survives. | high | yes | Combination + DT-F + Constraint | **ACTIONABLE** (settles V3) |
| **CM-ADD-2** no sync, backfill or pool code | low | "Sync and backfill users hit stuck files too." → Their policy is persisted; widening needs state changes and the pool's timeout question. E-F keeps the door open. Survives. | medium | yes | Constraint + sensemaking A8 | **ACTIONABLE** (settles V2 as deferred) |
| **CM-ADD-1** one name in both surfaces | low | none material | low | yes | Constraint + L-F | **ACTIONABLE** (folds into L-F) |
| **AR-R2** the mark names the one missing outcome | moderate | none: it is a framing, not a mechanism | high: explains the change in one sentence for the docs | yes (doc framing) | Absence + DT-N + DT-C | **ACTIONABLE** (doc framing for P7) |
| **DT-N** re-fetch is a separate one-message read | low | "Callers want convenience." → The existing read is exactly the operation. Survives. | medium | yes | Domain Transfer + sensemaking K7 | **ACTIONABLE** (confirms A9; P7 doc) |
| **AR-P2** computed list of marked ids | yes | "API growth for a one-liner." → It helps a relay schedule re-fetches without knowing the record schema, and stores nothing. Weakly survives. | medium | yes | single mechanism | **DEFERRED** — revival: a consumer asks for it, or the docs' re-fetch example needs it |
| **AR-P1 / L-C** report the failing message's id | yes | "Scope creep into #82." → It is diagnostics, and #82 owns sanitised diagnostics. But it is tiny, and it unlocks caller policy even with marking off. Survives, in #82's scope. | high | yes | Absence + Lens | **DEFERRED to #82** — revival: #82's desc. Recorded in the concern register. |
| **E-G** `too_large` in #81 | low | "Scope creep; the stuck files are photos." → A later reason means a v3 under the same rule, which is clean. No evidence today needs a cap. | medium | yes | single | **DEFERRED** — revival: a caller needs a size cap; it then lands as v3-when-used. Do not reserve the token now. |
| **E-F** a JSON-safe scalar option | low | none | medium | yes | merged into L-F | merged |
| **E-C** minimal footprint | low | none | low | yes | supports the assembly | merged (constraint on the assembly) |
| **C-C** shared predicate in the legacy layer | moderate | "Touches the legacy layer; out of #81's scope." | low | partly | single | **DEFERRED** — revival: the legacy download path is next changed |
| **I-C** a durable file-refusal ledger | yes | "Adds a store, state and a schema; makes tgdata own a verdict it can't verify per read; violates P5." → Has merit if relays struggle, but heavy. | medium | partly | single | **DEFERRED** — revival: relay evidence that the caller-side N-failure policy is a burden |
| **I-G** a separate file observation | yes | "A redesign of download mode across sync, backfill and albums, for a problem a field solves." | high | no (multi-phase) | Inversion + AR-R1 | **RESEARCH FRONTIER** |
| **AR-R1** a retrieval sub-object | yes | "A full record redesign; SV6's blob-or-mark is its incremental form." | high | no (needs a major format version) | Absence + I-G | **RESEARCH FRONTIER** (note SV6's forward path) |
| **I-P1** DO-NOTHING format / v2 always | — | DO-NOTHING drops or misstates the message; v2-always breaks identity | — | — | — | **KILLED**. The new seed: it *proves* the format change is necessary, and that the flag must stay out of content. |
| **I-P3** mark any file-boundary exception | yes | "A disk-full `OSError` or a connection cut would mark — and lose — files whose failure is ours, silently for the operator." | — | — | — | **KILLED** (re-affirms A6's predicate) |
| **CM-REMOVE** one wait before marking | — | It reintroduces tolerance, excluded (#79 closed). #79 showed the wait recurs 7 times, so one wait spares nothing for stuck files. | — | — | — | **KILLED** (boundary and evidence) |

**Shared-input check (mechanism independence).**
- **C-G and L-F** draw on different upstream grounds: C-G on two code precedents; L-F on calibration (Ph1) and an operational lens. Independent.
- **DT-N and K7** are independent: an external pattern, and a code reading.
- **CM-ADD-2 and A8** share sensemaking's input (C7). Flagged as partly spurious. Adversarial check: the strongest counter (E-F's pressure to widen) was tested and does not overturn deferral.

**RE-TEST trigger.** Does any survivor contradict a committed SV6 claim?
- **L-F refines SV6** "opt-in boolean (V6 open)" into an integer, and makes V1 a parameter rather than a separate rule. Re-tested: SV6's "off by default" holds (0), the predicate is unchanged, and the identity coupling holds (the integer is not content). No contradiction.
- **C-G** settles V3 in favour of version-only-when-used for containers. Re-tested against decomposition's F|C interface: `_validate_record` needs a "marks allowed" signal, which each container derives from its own computed version. Consistent.

---

## Assembly check

**Assembled design A\*, SV6 plus survivors:**

1. **The mark** (P1) is an in-record field:
   - a closed reason (one refusal reason for now; `too_large` deferred);
   - an optional Telegram error token from `_TELEGRAM_NAMES` (C-F).
   - It exists only in v2 batches, and v2 is computed from content (SV6).
2. **One encoding rule** across `MessageBatch`, `TelegramPost` and `PhotoTrailView` (C-G): each is written at its next version only when it holds marked content, and each derives `_validate_record`'s "marks allowed" from its own version.
3. **One integer knob** (L-F, CM-ADD-1, E-F), the same in `get_message_batch` and the worker's `read_batch`:
   - `0` (default) is today's contract;
   - `N` marks up to N refused files per read;
   - the next refusal fails the read as today.

   It also carries the pacing guard (V1) and is JSON-safe for later persistence.
4. **The predicate** (P3) stays "Telegram's answer to the file's own request" (I-P3 killed).
5. **Exposure** is the worker and `get_message_batch` only (CM-ADD-2). Sync, backfill and the pool are deferred, with the scalar ready for them (E-F).
6. **Re-fetch** is a one-message read, documented (DT-N).
7. **The docs explain the mark** as "the one missing retrieval outcome: attempted and refused" (AR-R2).
8. **Deferred:**
   - the failing-message id (#82);
   - the computed list of marked ids;
   - the size cap (a later v3-when-used);
   - the legacy predicate;
   - the ledger.

**Emergent value** — what no single survivor gives alone:
- **One scalar** expresses opt-in, guard and the caller's policy, and is persistable.
- **One encoding rule** governs every container's evolution.
- **One token vocabulary** spans marks and errors.

Together they make #81 three small extensions of existing mechanisms (the `sync_store` version precedent, `describe_error`'s tokens, `BatchEngine`'s options) rather than three new concepts. That is the maintainer's elegance criterion.

**Axis coverage:**

| Axis | Variants |
|---|---|
| mark location and shape | I-P1, AR-R1, I-G |
| version policy | I-P1 v2-always, C-G |
| decision owner | I-C, L-C, L-F |
| predicate | I-P3 |
| exposure | CM-ADD-2, E-F |
| guard | L-F, CM-REMOVE |
| re-fetch | DT-N, AR-P1 |
| reason vocabulary | C-F, E-G |

Every axis has at least one variant.

**Unrealised concerns surfaced (for Critique's concern register):**
- **U1. Pool timing.** About 16 s per stuck 503 file versus the pool's 30 s `attempt_timeout`. Moot while the pool is deferred; it must be addressed when it is exposed.
- **U2. A v2 `partial_result`.** When the (N+1)th refusal fails a read, `partial_result` holds the earlier marked records, so it is v2. The relay must handle v2 prefixes as well as v2 data.
- **U3. Release semantics.** A format version is a breaking-for-old-readers change. It needs a tgdata minor bump and a release note on consumer-first order (P7).
- **U4. Heartbeat phases.** A marked file produces a `request-error` beat followed by more progress, so watchdogs keyed on silence are unaffected. Confirm in a test.
- **U5. The fixture.** test_49's `attach_sent_request` fixture is the existing way to give injected file errors a real `request`. Reuse it in P8.

---

## Telemetry

- **Generators applied:** 4/4 (Combination, Absence Recognition, Domain Transfer, Extrapolation).
- **Framers applied:** 3/3 (Lens Shifting, Inversion, Constraint Manipulation; both directions for Constraint Manipulation).
- **Convergence:** YES.
  - **On the integer knob:** Lens, Constraint and Extrapolation converge.
  - **On the version rule for every container:** Combination, Domain Transfer and Constraint converge.
  - **On the observation-fact meaning:** two Domain Transfers and Absence Recognition re-converge.
- **Survivors tested:** 19/19.
- **Piece-level inversion compliance:**
  - **P1 (meta-decision, property v):** satisfied; I-P1 on the intervention-shape axis (ADD-CONTENT → DO-NOTHING; v2-always).
  - **P3 (meta-decision):** satisfied (I-P3).
  - **P5 (meta-decision, property v, scope):** satisfied. CM-ADD-2 and E-F cover the scope axis, and the inversion "expose everywhere" is E-F's pressure, tested.
- **Failure modes observed:** none. Early frame lock was avoided (the contrarians were tested). Survival bias was checked: the most uncomfortable survivor, I-C (a ledger), was deferred on its merits, not killed.

**Overall: PROCEED.**
