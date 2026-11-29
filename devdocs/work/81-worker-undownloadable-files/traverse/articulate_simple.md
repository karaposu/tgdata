# Articulate (simple) — issue #81

## User Input

Issue #81 in karaposu/tgdata, branch feat/81-worker-undownloadable-files, worktree .worktrees/81 (absolute path omitted from artifacts; all paths below are relative to it; never write absolute local paths into the artifacts — public repo, technical only, no group/account/vendor/private project names, no IPs). Write all output to devdocs/work/81-worker-undownloadable-files/traverse/ (CONTRIBUTING.md §5). Inputs already on the branch: devdocs/work/81-worker-undownloadable-files/triage.md (feature-heavy; watch-for 1–12; traverse called), devdocs/archaeology/small_summary.md and intro2codebase.md (warmed at 0a4ec56 this session), issue #81's body and comments (https://github.com/karaposu/tgdata/issues/81, incl. comment 7261598960 on what #79's closure changed and 7261731256 with triage's findings), umbrella #78, and #79's closing evidence (comment https://github.com/karaposu/tgdata/issues/79#issuecomment-7261590440; devdocs on branch feat/79-worker-download-transient-errors: critic.md Result line, experiment_download_probe.py). The question: what is the most ELEGANT meaning and shape for "a downloadable file the read could not fetch" in tgdata's batch reads — keep the message as a marked record (no blob + a bounded reason) and let the read carry on, instead of failing the whole read — WITHOUT harming the existing design the maintainer considers elegant (strict immutable canonical values with total validation; MessageBatch v1 and its batch_id identity; the blob-iff-downloadable rule; partial_result / interrupted-prefix protocol; sync/backfill durable progress with persisted pending batches revalidated on load; album assembly's refusal of conflicting member observations; photo trails; AccountPool's failure classification and no-failover-after-prefix; the strict owned client that surfaces every wait/error; sanitised worker error vocabulary; Telethon==1.45.0 pins). Evidence: the stuck files are photos that never return a byte — repeated FLOOD_WAIT_X 3–9 s at offset 0 on one account (TCP), repeated 503 Timeout ~7.3 s on the other (WebSocket via proxy) — while neighbouring files on the same DC download fine; the same reads failed 42 times over four weeks; tolerance (#79) does not rescue them. Open points to settle or route: (1) record shape: new media key(s) vs reuse, reason vocabulary, whether the request name/error is kept; (2) version: v1 additive vs v2, mixed-version consumers, persisted pending batches and rollback, the consumer-first upgrade order; (3) who marks: the worker only, BatchEngine for every strict reader, opt-in parameter vs default; (4) when a file counts as stuck: first failure, bounded in-read retry, or a cross-read decision (e.g. the caller passes known-stuck message ids, or N consecutive failed reads), and which errors qualify (flood wait on GetFile, 503/5xx, file-reference errors for photos, LOCATION/FILE_ID invalid) vs which still fail the read (account verdicts, waits on non-file requests, connection cuts, local storage/budget errors, size mismatch ambiguity); (5) the size cap (too_large) — caller-passed, known before download; (6) re-fetch: whether skipped files are fetched again, by what, and album assembly's conflict refusal; (7) observability: the mark's reason as the only trace, overlap with #82; (8) interplay with #80's deadline and the pool's attempt_timeout; (9) docs/tests whose stated rule flips (message_batch_v1.md, worker.md, daily_continuation.md, album_assembly.md; test_19, test_49 and the sync/backfill/pool/album suites); (10) cursor semantics: a mark is complete data, not an interruption. Consumers to keep in view: the worker's relay, TgData.get_message_batch callers, SyncEngine, BackfillEngine, AccountPool, album/photo-trail users, external validators. Telethon baseline 1.45.0; Python 3.11+ only. Goal for the onward route-field (_branch.md): a stable, decided meaning-and-shape from which desc.md and plan.md for #81 can be written — decisions (or maintainer questions) on the open points, a concern register, a test strategy, doc corrections.

---

**Context treatment (Edge 1):** warm. This session warmed at `0a4ec56`, read every module under `tgdata/` in full, and wrote `triage.md` for this issue. So project vocabulary (`MessageBatch`, `_validate_record`, `BatchEngine`, `partial_result`, pending batches, `assemble_albums`, the owned client) is substrate, not invention.

## Stage 1 — Itemize

- **Count:** 1
- **Item I1:** "the most elegant meaning and shape for 'a downloadable file the read could not fetch' in tgdata's batch reads: keep the message as a marked record and let the read carry on, instead of failing the whole read, without harming the existing design."

**Why one item (keep-together):** the ten open points and the four deliverable kinds (decisions or maintainer questions, a concern register, a test strategy, doc corrections) are facets of one design. Every open point constrains the others: the record shape depends on the version; who marks depends on opt-in and on when a file counts as stuck; re-fetch depends on the album conflict rule. Splitting them would force cross-item interpretation (Mode 1).

## Stage 2 — Meta-questions (I1)

### MQ1 — verdict axis
**Q:** What is the user asking for?
**A — identified ambiguities:**
- **What kind of output.** Either one chosen design with its decisions, or a design space with trade-offs where the choices stay open.
- **"Meaning" or "shape".**
  - *Meaning:* what an unfetched file *is* in the batch's model. A complete observation that lacks bytes? An absence? A recorded failure?
  - *Shape:* the record's fields, the reason vocabulary, the version.
  - *Or both,* in sequence: meaning first, then shape.
- **Premise or candidate.** Is "keep the message as a marked record (no blob plus a bounded reason)" the given premise, or one candidate to test against others? Others include a caller-supplied skip list, a separate list of failures outside the records, or a references-only fallback for a single file.
- **Which reads "batch reads" covers:**
  - the worker's `read_batch` only;
  - every strict `BatchEngine` reader: `get_message_batch`, `AccountPool`, sync, backfill;
  - the legacy DataFrame layer as well, which already keeps a row whose file fails.
- **The standard for "elegant".** It could mean the maintainer's stated criterion (fewest seams touched, most reuse, no harm to the existing design), or minimal format change, or conceptual clarity of the batch's model.

### MQ2 — context-need axis
**Q:** What context does the response need that is not in the statement?
**A — identified ambiguities:**
- **verdict (is outside context needed?):** yes, in part. Some choices depend on facts not reachable from the repository or offline.
- **kinds (which context):**
  - **Consumers' own validators** outside this repository: whether they call `MessageBatch.from_json`, and whether they can upgrade first.
  - **Telegram's behaviour:** whether a `FLOOD_WAIT_X` or 503 on `upload.GetFileRequest` is ever ordinary pacing or transient (#79's data shows only stuck files), and how often a stuck file appears.
  - **The maintainer's decisions:** re-fetch; opt-in or default; whether a format version change is acceptable; worker-only or library-wide.
  - **#80's deadline design**, which is not yet written and interacts with time bounds.
  - **The real stuck files:** whether they belong to albums. That decides whether album assembly's conflict refusal is hit in practice.
- **stance (how to hold it):**
  - decide everything decidable and route the rest as maintainer questions, or route every policy choice;
  - conservative (no format change, smallest blast radius) or pragmatic (unstick the two groups now, and accept a format change);
  - design for the observed signatures only, or for the whole class of file failures Telethon can raise.

### MQ3 — intent axis (WHAT)
**Q:** What is the user trying to accomplish?
**A — identified ambiguities (action endpoints):**
- **A desc-ready decision set:** each open point decided, so `desc.md` and `plan.md` can be written directly.
- **A ranked comparison of shapes** (additive v1, v2, caller-driven skip, a separate failure list) with a recommended survivor.
- **A list of maintainer questions,** sharp enough to answer in one sitting, and an inventory of what can be decided without them.
- **A concern register** of the risks to existing consumers, and a **test strategy** that observes the real composition.
- **The doc corrections** needed where a stated rule flips (`message_batch_v1.md`, `worker.md`, `daily_continuation.md`, `album_assembly.md`).

### MQ4 — boundary axis
**Q:** What is the user explicitly excluding?
**A — identified ambiguities (the NOT-list):**
- **In the statement:**
  - harming the existing design: strict immutable values with total validation; `MessageBatch` v1 identity; the blob-iff-downloadable rule; the interrupted-prefix protocol; sync and backfill persisted-pending replay; album conflict refusal; photo trails; pool classification and no failover after a prefix; the strict owned client; the sanitised worker errors; the Telethon 1.45.0 pins;
  - absolute local paths and private names in artifacts;
  - Telethon other than 1.45.0; Python below 3.11.
- **In session context:**
  - download tolerance: #79 is closed and must not return through a back door;
  - #80's deadline and #82's diagnostics as deliverables here (overlap is noted, not built);
  - live tests without the maintainer's go;
  - implementation: this is a traverse, so it produces framing, not code.
- **Unclear source:** whether "marked record" excludes the alternative of failing only that message's file while keeping the batch format unchanged (for example, ending the batch just before it). The statement says "instead of failing the whole read". That could exclude only whole-read failure, or every failure-shaped outcome.

### MQA
**Reconcile.** MQ1's "chosen design or open design space" and MQ3's "decision set or list of maintainer questions" share one joint axis: **decision authority**. Which open points this inquiry may settle, and which belong to the maintainer? The answer on that axis determines both the shape of the output and the action endpoint.

**Surface (irreducible overlap).** MQ1's "premise or candidate" and MQ4's unclear exclusion ("instead of failing the whole read") overlap, but their joint axis is not clear. Whether alternatives to a marked record are in scope depends on reading the exclusion narrowly (no whole-read failure) or broadly (no failure-shaped outcome at all). No forced joint identification.

## Stage 3 — Deconstruct + MultiDepth (I1)

**Deconstruct:**
- **Deliverable:** a decided design framing: the meaning and the shape of an unfetched downloadable file in tgdata's batch reads.
- **Kinds:** per-open-point decisions or maintainer questions; a concern register; a test strategy; doc corrections.
- **Bounds:**
  - the batch read path (`BatchEngine`) and everything that produces, validates, stores or consumes the batch format;
  - Telethon 1.45.0 and Python 3.11+;
  - no code, and no live tests.

**Late-split check:** the tuple is single-structured. Its four kinds are sections of one framing, each depending on the same decisions, so there is no late-split signal.

**MultiDepth — literal statement:** "What is the most elegant meaning and shape for 'a downloadable file the read could not fetch' in tgdata's batch reads? Keep the message as a marked record (no blob plus a bounded reason) and let the read carry on, instead of failing the whole read, without harming the existing design."

**MultiDepth — WHY-axis (identified purpose and motivation ambiguities):**
- **operational:** unstick the two groups that have failed every read for four weeks;
- **data completeness:** keep every message's text and metadata, even when its file can't be fetched;
- **design integrity:** preserve a design the maintainer considers elegant, and add no special case that erodes it;
- **future-proofing:** serve consumers beyond the worker (sync, backfill, the pool, albums, external validators) and leave room for re-fetch;
- **observability:** make it knowable which files were skipped and why, when nothing else (logs, health) records it;
- **risk minimisation:** avoid format churn that breaks consumers or makes persisted state impossible to roll back.

## Stage 4 — Rephrase (I1)

**Considered articulations.** Each is a reading the discipline considered plausible; none is committed.

1. **Minimal, additive.** What is the smallest change that keeps a message whose file Telegram won't serve, with no blob and a bounded reason? It would be opt-in, for the worker's media reads, and would leave v1's meaning unchanged for every caller that doesn't opt in.
2. **Format-level.** What should the batch format say about "a downloadable file that was not obtained", as a first-class state? That covers the version, how mixed-version consumers and persisted pending batches behave, and the upgrade order, for every strict reader.
3. **Caller-driven.** Should the decision that a file is stuck belong to the caller, made across reads, with tgdata only honouring a caller-supplied list of messages whose files to skip? And what then appears in the record?
4. **Meaning-first.** What is an unfetched file in the batch's model: a complete observation lacking bytes, or an incomplete one? What follows for cursors, re-fetch, album conflicts and photo-trail counting, before any field is chosen?
5. **Decision-routing.** Which of the ten open points can be decided from the code and the evidence, and which are the maintainer's to decide? Phrase the latter as answerable questions, with the trade-offs each answer carries.

**Composition check:**
- **Deliverable shape:** every variant keeps the framing deliverable.
- **Ambiguity span:** together they span MQ1 (premise or candidate, scope, meaning or shape), MQ2 (stance), MQ3 (endpoint) and the WHY axis (operational, integrity, future-proofing, risk).
- **NOT-list:** none reintroduces tolerance, builds #80 or #82, or harms the listed design invariants.
- **Substrate:** each stays within session vocabulary.

---

## Bundle

- **Itemize count:** 1 · **Items:** I1
- **I1:** MQ1–MQ4 all identified ambiguities (none empty); MQA reconciles one overlap (decision authority) and surfaces one (premise vs exclusion breadth); Deconstruct (framing; decisions, register, test strategy, doc corrections; the batch read path, Telethon 1.45.0, no code); MultiDepth literal + six WHY ambiguities; five considered articulations.

## LAYER 1 self-check (single light pass)

| Mode | Fired? | Note |
|---|---|---|
| 1 Premature Itemize split | no | count 1 |
| 2 Late-detected multi-item | no | the ten points are facets of one design; the tuple is single |
| 3 MQ extension | no | four canonical axes only |
| 4 Per-operation firing missed | no | every field present |
| 5 MQ2 missing preparation content | no | verdict, kinds and stance all present |
| 6 MQ2 missing kinds or stance | no | both present |
| 7 2-shape violation | no | no commitments; the recommendation wording in the input is preserved as an ambiguity (premise vs candidate) |
| 8 AMBIGUITY-NATURE conflation | no | MQ3 holds action endpoints only; MultiDepth holds motivations only |
| 9 Composition drift | no | five variants within bounds |

**Friction:** moderate. The input is long and pre-structures its own open points, which made it tempting to commit to its framing. MQ1's "premise or candidate" ambiguity keeps that open.

## Self-assessment verdict

**HIGH-PROCEED**
