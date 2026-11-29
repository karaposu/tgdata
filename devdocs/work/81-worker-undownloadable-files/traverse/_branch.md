# Branch: 81 — a downloadable file the read could not fetch

## Source Input
The user's raw request, preserved verbatim. It also lives in `articulate_simple.md`'s `## User Input` section; both copies are authoritative for transcription audit. The absolute local path was omitted at source.

```text
Issue #81 in karaposu/tgdata, branch feat/81-worker-undownloadable-files, worktree .worktrees/81 (absolute path omitted from artifacts; all paths below are relative to it; never write absolute local paths into the artifacts — public repo, technical only, no group/account/vendor/private project names, no IPs). Write all output to devdocs/work/81-worker-undownloadable-files/traverse/ (CONTRIBUTING.md §5). Inputs already on the branch: devdocs/work/81-worker-undownloadable-files/triage.md (feature-heavy; watch-for 1–12; traverse called), devdocs/archaeology/small_summary.md and intro2codebase.md (warmed at 0a4ec56 this session), issue #81's body and comments (https://github.com/karaposu/tgdata/issues/81, incl. comment 7261598960 on what #79's closure changed and 7261731256 with triage's findings), umbrella #78, and #79's closing evidence (comment https://github.com/karaposu/tgdata/issues/79#issuecomment-7261590440; devdocs on branch feat/79-worker-download-transient-errors: critic.md Result line, experiment_download_probe.py). The question: what is the most ELEGANT meaning and shape for "a downloadable file the read could not fetch" in tgdata's batch reads — keep the message as a marked record (no blob + a bounded reason) and let the read carry on, instead of failing the whole read — WITHOUT harming the existing design the maintainer considers elegant (strict immutable canonical values with total validation; MessageBatch v1 and its batch_id identity; the blob-iff-downloadable rule; partial_result / interrupted-prefix protocol; sync/backfill durable progress with persisted pending batches revalidated on load; album assembly's refusal of conflicting member observations; photo trails; AccountPool's failure classification and no-failover-after-prefix; the strict owned client that surfaces every wait/error; sanitised worker error vocabulary; Telethon==1.45.0 pins). Evidence: the stuck files are photos that never return a byte — repeated FLOOD_WAIT_X 3–9 s at offset 0 on one account (TCP), repeated 503 Timeout ~7.3 s on the other (WebSocket via proxy) — while neighbouring files on the same DC download fine; the same reads failed 42 times over four weeks; tolerance (#79) does not rescue them. Open points to settle or route: (1) record shape: new media key(s) vs reuse, reason vocabulary, whether the request name/error is kept; (2) version: v1 additive vs v2, mixed-version consumers, persisted pending batches and rollback, the consumer-first upgrade order; (3) who marks: the worker only, BatchEngine for every strict reader, opt-in parameter vs default; (4) when a file counts as stuck: first failure, bounded in-read retry, or a cross-read decision (e.g. the caller passes known-stuck message ids, or N consecutive failed reads), and which errors qualify (flood wait on GetFile, 503/5xx, file-reference errors for photos, LOCATION/FILE_ID invalid) vs which still fail the read (account verdicts, waits on non-file requests, connection cuts, local storage/budget errors, size mismatch ambiguity); (5) the size cap (too_large) — caller-passed, known before download; (6) re-fetch: whether skipped files are fetched again, by what, and album assembly's conflict refusal; (7) observability: the mark's reason as the only trace, overlap with #82; (8) interplay with #80's deadline and the pool's attempt_timeout; (9) docs/tests whose stated rule flips (message_batch_v1.md, worker.md, daily_continuation.md, album_assembly.md; test_19, test_49 and the sync/backfill/pool/album suites); (10) cursor semantics: a mark is complete data, not an interruption. Consumers to keep in view: the worker's relay, TgData.get_message_batch callers, SyncEngine, BackfillEngine, AccountPool, album/photo-trail users, external validators. Telethon baseline 1.45.0; Python 3.11+ only. Goal for the onward route-field (_branch.md): a stable, decided meaning-and-shape from which desc.md and plan.md for #81 can be written — decisions (or maintainer questions) on the open points, a concern register, a test strategy, doc corrections.
```

## Articulation Reference

- **File:** `devdocs/work/81-worker-undownloadable-files/traverse/articulate_simple.md`
- **Itemize count:** 1
- **Per-item identifiers:** I1
- **Verdict:** HIGH-PROCEED
- **Flagged conditions:** none

## Question

**Literal statement:** "What is the most elegant meaning and shape for 'a downloadable file the read could not fetch' in tgdata's batch reads? Keep the message as a marked record (no blob plus a bounded reason) and let the read carry on, instead of failing the whole read, without harming the existing design."

**What kind of ask it is (MQ1, still open):**
- one chosen design with decisions, or a design space with trade-offs left open;
- the *meaning* of an unfetched file in the batch's model (a complete observation without bytes, an absence, a recorded failure), its *shape* (fields, reason vocabulary, version), or both in sequence;
- the marked record as the *given premise*, or as *one candidate* against others (a caller-supplied skip list, a separate failure list outside the records, a references-only fallback for a single file);
- which reads it covers: the worker's `read_batch` only; every strict `BatchEngine` reader (`get_message_batch`, `AccountPool`, sync, backfill); or the legacy DataFrame layer too;
- "elegant" as the maintainer's criterion (fewest seams touched, most reuse, no harm), as minimal format change, or as conceptual clarity of the batch's model.

**Plausible endpoints (MQ3, still open):**
- a desc-ready decision set, each open point decided;
- a ranked comparison of shapes (additive v1, v2, caller-driven skip, separate failure list) with a recommended survivor;
- sharp maintainer questions, plus an inventory of what can be decided without them;
- a concern register and a test strategy that observes the real composition;
- doc corrections where a stated rule flips.

**The ten open points the input names, kept as facets of the same item:**
1. record shape;
2. version and upgrade order;
3. who marks;
4. when a file counts as stuck, and which errors qualify;
5. the size cap;
6. re-fetch and album conflicts;
7. observability;
8. the interplay with #80 and the pool's attempt timeout;
9. docs and tests whose rule flips;
10. cursor semantics.

## Goal

**Deliverable shape (Deconstruct):**
- **What it is:** a decided design framing — the meaning and shape of an unfetched downloadable file in tgdata's batch reads.
- **Kinds:** a decision or maintainer question per open point; a concern register; a test strategy; doc corrections.
- **Bounds:** the batch read path (`BatchEngine`) and everything that produces, validates, stores or consumes the batch format; Telethon 1.45.0 and Python 3.11+; no code and no live tests.

From it, `desc.md` and `plan.md` for #81 can be written.

**Motivations a good answer might serve (WHY axis, still open):**
- **operational:** unstick the two groups that have failed every read for four weeks;
- **data completeness:** keep every message's text and metadata even when its file can't be fetched;
- **design integrity:** preserve the design the maintainer considers elegant, with no erosive special case;
- **future-proofing:** serve consumers beyond the worker, and leave room for re-fetch;
- **observability:** make it knowable which files were skipped and why;
- **risk minimisation:** avoid format churn that breaks consumers, or persisted state that can't be rolled back.

**Context the answer needs that the input lacks (MQ2):**
- **verdict:** outside context is needed in part.
- **kinds:**
  - **consumers' validators:** those outside this repository, and whether those consumers can upgrade first;
  - **Telegram:** whether a file flood wait or 503 is ever ordinary pacing or transient, and how often stuck files occur;
  - **the maintainer's decisions:** re-fetch; opt-in or default; a format version change; worker-only or library-wide;
  - **#80:** its deadline design is still unwritten;
  - **albums:** whether the real stuck files belong to albums.
- **stance:**
  - decide what's decidable and route the rest, or route every policy choice;
  - conservative (no format change) or pragmatic (unstick now, accept a format change);
  - design for the observed signatures, or for the whole class of file failures Telethon can raise.

**What would explicitly fail (MQ4):**
- harming any invariant listed in the input: strict immutable values with total validation; v1 identity; blob-iff-downloadable; the interrupted-prefix protocol; persisted-pending replay; album conflict refusal; photo trails; pool classification and no failover after a prefix; the strict owned client; the sanitised worker errors; the Telethon 1.45.0 pins;
- reintroducing download tolerance (#79 is closed);
- building #80's deadline or #82's diagnostics here;
- live tests without the maintainer's go; code;
- absolute local paths or private names in artifacts.

**Open:** whether "instead of failing the whole read" excludes only whole-read failure, or every failure-shaped outcome (for example, ending the batch just before the file).

## Considered Articulations

- **Item I1 — the meaning and shape of an unfetched downloadable file:**
  1. **Minimal, additive.** The smallest change that keeps a message whose file Telegram won't serve, with no blob and a bounded reason. It is opt-in, for the worker's media reads, and leaves v1's meaning unchanged for every caller that doesn't opt in.
  2. **Format-level.** What the batch format should say about "a downloadable file that was not obtained" as a first-class state. That covers the version, how mixed-version consumers and persisted pending batches behave, and the upgrade order, for every strict reader.
  3. **Caller-driven.** The caller owns the "stuck" decision, made across reads, and tgdata only honours a caller-supplied list of messages whose files to skip. What then appears in the record.
  4. **Meaning-first.** What an unfetched file is in the batch's model, a complete observation lacking bytes or an incomplete one, and what follows for cursors, re-fetch, album conflicts and photo-trail counting, before any field is chosen.
  5. **Decision-routing.** Which of the ten open points can be decided from the code and evidence, and which are the maintainer's, phrased as answerable questions with their trade-offs.

## Scope Check

**In scope (Deconstruct bounds):**
- the batch read path and every producer, validator, store and consumer of the batch format: `message_batch.py`, `batch_engine.py`, `batch_files.py`, the worker, `TgData.get_message_batch`, sync, backfill, album assembly, photo trails, the pool;
- their docs and tests;
- Telethon 1.45.0's download error surface.

**Out of scope (MQ4):** tolerance, #80's deadline, #82's diagnostics, code, live tests, and harming the listed invariants.

Question covers goal. The goal asks for decisions or maintainer questions on the ten points, a concern register, a test strategy and doc corrections. The question asks for the meaning and shape across exactly those points.

**Specific vs pattern:** the evidence is two specific photos in two groups. The inquiry addresses the broader pattern: any downloadable file a strict read cannot fetch, of any media kind. The two photos are the observed instance, and the design must handle them. The size cap (`too_large`) extends the pattern to files that are deliberately not fetched.
