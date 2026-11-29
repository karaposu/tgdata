# Surfacing — issue #81 (traverse stage Su, first surface)

## User Input

devdocs/work/81-worker-undownloadable-files/traverse/_branch.md (in worktree .worktrees/81). Traverse stage Su (first surface), driven by the cold MQ2 + MQ4 in _branch.md. Purpose: draw into attention what bears on the MEANING of "a downloadable file the read could not fetch" in tgdata's batch reads and on its candidate shapes — the batch's existing vocabulary for media that is present-but-not-obtained (references mode, downloadable=false, null blob, interrupted prefix, legacy MediaPath=None), identity and replay semantics, the format's versioning precedents, every consumer that re-validates or interprets a media record, the strict client's file error surface, and the docs/tests that state today's rule. Territory (explicit-bounded, artifact case): tgdata/ source (already read in full this session), docs/*.md, examples/*.py, README.md's batch/worker sections, tgdata/smoke_tests relevant to batches/media, Telethon 1.45.0 client/downloads.py, and the inputs named in _branch.md (triage.md, #81/#78/#79 issue text, #79's experiment devdocs). Save to devdocs/work/81-worker-undownloadable-files/traverse/surfacing.md, with triage.md as the prior artifact (do not re-tag its items unless the purpose changes their relevance). Public repo: no absolute local paths, no private names.

---

**Mode:** artifact · **Entry point:** signal-first · **Territory:** explicit-bounded · **Boundary-discovery:** not fired.

**Reception:**
- **Purpose:** the meaning, and the candidate shapes, of a downloadable file a batch read could not fetch, biased by the cold MQ2 (outside context: consumers' validators, Telegram's behaviour, the maintainer's decisions, #80, albums) and MQ4 (no harm to the listed invariants; no tolerance; no #80 or #82; no code).
- **Prior artifact:** `../triage.md`, 36 items, used as an exclusion filter. Its items are not re-listed unless this purpose changes their relevance. Where that happens they are marked "re-tagged" with the triage item number.
- **Prior workspace:** this session. Every source module was read in full at step W, and triage's docs and tests were read then.

## Traversal Trace

Recency: repository files carry their last git commit date. Telethon is the installed 1.45.0 (filesystem 2026-10-03). Issue inputs have no file.

### Region A — the batch's existing vocabulary for media that is present but not obtained

| # | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|
| A1 | `docs/message_batch_v1.md` § media: `downloadable` = "this observation has a supported full Photo or Document attachment" | core | HIGH | `downloadable` describes the *attachment*, `blob` the *download outcome*: two separable facts | git 2026-10-07 |
| A2 | same doc: "Null means unavailable or inapplicable; it is not replaced with a display label" | core | HIGH | the format's own meaning of null; a null blob already means "no bytes here" in references mode | git 2026-10-07 |
| A3 | `media_mode = 'references'`: every blob null, no download | core | HIGH | the whole-batch state "file not obtained, by choice" | git 2026-10-13 |
| A4 | non-downloadable kinds (`webpage`, `contact`, `geo`, `poll`, `other`) keep null blobs even in download mode | sub | HIGH | per-record "nothing to obtain" | git 2026-10-13 |
| A5 | `downloadable` is false for empty assets (`batch_engine._media`: `types.Photo` / `types.Document` only) | sub | HIGH | an observation-level "not downloadable" already exists | git 2026-10-15 |
| A6 | `_interrupted_prefix` / `stop_reason='interrupted'` | core | HIGH | "the read stopped": the record set is incomplete, which is not the same as "this record lacks its file" (re-tagged from triage #3, now core: it is the meaning a mark must *not* take) | git 2026-10-13 |
| A7 | legacy `MessageEngine._process_message`: file failure is logged, row kept, `MediaPath=None` | sub | HIGH | precedent: the row survives, and the absence is silent (re-tagged from triage #9: sub, as a meaning precedent) | git 2026-10-15 |
| A8 | legacy `MessageEngine.download_media_by_id`: each failure is caught, `results[mid] = None`, the loop continues (`ReadBudgetError` still raises) | core | HIGH | the library already has a per-file "keep going, record None" rule, with a carve-out for local policy errors | git 2026-10-15 |
| A9 | README "Detecting & Downloading Media": `None = nothing downloadable` | side | MEDIUM | in the legacy API, None conflates "nothing to download" with "download failed" | git (README) |

### Region B — identity and replay semantics

| # | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|
| B1 | `batch_id` = SHA-256 of the canonical payload; the same messages with media off and on have different ids (`docs/worker.md`) | core | HIGH | a mark is part of the observation's identity: a marked read and a fetched read are different observations | git 2026-11-29 |
| B2 | docs/message_batch_v1 § delivery: a saved observation replays with the same id; a fresh read can differ | core | HIGH | a mark is replayed exactly as saved, never re-fetched on replay | git 2026-10-07 |
| B3 | `sync_engine` / `backfill_engine._verify_media`: replay verifies only non-null blobs | sub | HIGH | a marked record replays without any file check, and needs none | git 2026-10-15 |
| B4 | docs/daily_continuation: "Tgdata never downgrades it to references or downloads replacement observations" | core | HIGH | the stated principle a per-file mark must reconcile with: the mark is not a downgrade *of a saved observation*, it is a fresh observation | git 2026-10-13 |
| B5 | docs/album_assembly § conflicts: "A repeated member whose raw record differs raises… media observations… no 'last value wins'"; "Use separate collections for independent observation policies" | core | HIGH | a later fetch of a marked member is a *different observation* of the same member, so album assembly refuses by design | git 2026-10-14 |
| B6 | the album doc also says: retrying the saved batch differs from fetching overlapping history again, which may produce new records | sub | HIGH | the doc already anticipates divergent observations | git 2026-10-14 |

### Region C — versioning precedents in this codebase

| # | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|
| C1 | `sync_store._State.encode`: writes `version: 2` **only when a window exists**, else version 1; `_decode` accepts {1, 2} | core | HIGH | the precedent for "the new version only when the new feature is used": old states keep their exact bytes | git 2026-10-07 |
| C2 | `login.LoginFlow`: `transport` joins the binding hash only when not `tcp`, "so every TCP checkpoint keeps the exact hash it had before (#67)" | core | HIGH | the same principle applied to an identity hash | git (login.py) |
| C3 | `message_batch` `VERSION = 1`; `_validate_document` rejects any other version as "unsupported message-batch schema or version" | core | HIGH | an old validator facing v2 fails with a clear, intended error (re-tagged from triage #2, now at meaning level) | git 2026-10-13 |
| C4 | an old validator facing an extra v1 media key fails with "message.media has missing or unsupported fields" | sub | HIGH | an additive v1 key fails too, but less explicitly: it reads as corruption, not as "newer format" | git 2026-10-13 |
| C5 | `backfill_state` `VERSION = 1`, `TelegramPost` version 1, `PhotoTrailView` version 1 | sub | HIGH | the nested values carry their own versions; a member record's shape shows through all of them | git 2026-10-07…15 |
| C6 | docs/album_assembly: the SQLite example uses "local schema version 2… refuses version 1 databases from the rejected, unmerged example" | side | MEDIUM | a precedent for refusing an old shape explicitly | git 2026-10-14 |

### Region D — bounded, sanitised vocabularies (precedents for a reason)

| # | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|
| D1 | `worker_protocol.describe_error`: fixed categories plus a `type` (class name, `_NAME` regex), a `name` from `health._TELEGRAM_NAMES`, a `code`, `wait_seconds`, a `request` (`_REQUEST` regex); never exception text | core | HIGH | the house pattern for describing a failure safely | git 2026-11-29 |
| D2 | `backfill_engine._failure`: category ∈ {storage, budget, media, source}, `error_type` a class-name regex | sub | HIGH | a persisted, bounded failure record inside a canonical value | git 2026-10-15 |
| D3 | `backfill_state._record` validates `last_failure` (category choice, class-name regex) | sub | HIGH | a bounded vocabulary enforced by total validation | git 2026-10-07 |
| D4 | `health._TELEGRAM_NAMES` (Telethon's tables; `FLOOD_WAIT_(\d+)` → `FLOOD_WAIT_X`) | sub | HIGH | Telegram's error name as a bounded token | git 2026-10-10 |
| D5 | `account_pool._failure` outcomes (`waiting`, `transport`, `no_access`, `logged_out`, `local`, `unknown`…) | sub | HIGH | the pool's classification of "whose fault", already in the code | git 2026-10-15 |

### Region E — the file error surface on the strict client

| # | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|
| E1 | `downloads._DirectDownloadIter._request`: `TimedOutError` retried once and then raised; `FileMigrateError` handled; file-reference expiry refreshed only for documents | core | HIGH | (triage #28) unchanged; its relevance for meaning: photos never self-heal a reference | fs 2026-10-03 |
| E2 | `downloads._download_photo` → `_get_thumb`: a photo with no usable size produces no output, and `download_blob` raises `BatchStorageError('…did not produce its output file')` | sub | HIGH | a "not obtainable" outcome that is local-looking today (test_19 `test_missing_and_truncated_media`) | fs 2026-10-03 |
| E3 | `users._call` under `flood_sleep_threshold=0`, `request_retries=0`, `raise_last_call_error=True`: the first flood wait or server error is raised as itself | core | HIGH | there is no in-read retry today; "stuck" can only be observed, never waited out | fs 2026-10-03 |
| E4 | #79's evidence: the TCP account sees `FLOOD_WAIT_X` 3–9 s at offset 0; the WebSocket account sees 503 `Timeout` ~7.3 s at offset 0; zero bytes; neighbours fine; 42 failures over four weeks | core | HIGH | the observed meaning: "Telegram will not serve this file", in two dialects | none |
| E5 | `health.classify`: `FLOOD_WAIT_X` → waiting (scope request, request name); 5xx → None; `FILE_REFERENCE_*` excluded from unclassified | sub | HIGH | a file flood wait reads as an *account* wait to the health ledger, a meaning conflict | git 2026-10-10 |

### Region F — consumers that interpret a media record

| # | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|
| F1 | `photo_trails._relation`: a follower requires `media is not None and media['kind'] == 'photo'`; the blob is not consulted | sub | HIGH | a marked photo still counts as a photo follower, so trails are unaffected by meaning | git 2026-10-15 |
| F2 | `album.assemble_albums`: members compared by full record equality | core | HIGH | (triage #19) unchanged | git 2026-10-14 |
| F3 | `examples/photo_trails.py:100` builds `media(kind='photo', size=None, downloadable=False, blob=None)` | side | MEDIUM | examples construct media dicts by hand, so they are consumers of the exact key set | git (examples) |
| F4 | `examples/daily_continuation.py`, `examples/backfill_runs.py`, `examples/album_assembly.py` refuse `media_mode != 'references'` | side | MEDIUM | the shipped receiver examples are references-only, so they are unaffected | git (examples) |
| F5 | `examples/reading_worker.py --download-media` | side | MEDIUM | the worker example prints replies; it is a download-mode consumer | git (examples) |
| F6 | README "Stable message batches": "`next_after_id` never passes an unfinished record/file" | sub | HIGH | a third doc stating the cursor rule | git (README) |

### Region G — tests stating today's rule (beyond triage)

| # | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|
| G1 | test_19: the `('blob', None)` mutation of a download-mode downloadable record is rejected (`:248-252`) | core | HIGH | the exact assertion a mark would contradict | git 2026-10-05 |
| G2 | test_19 `test_missing_and_truncated_media`: `photo(sizes=[])` and a truncated document → `BatchStorageError`, cursor before them | core | HIGH | covers two "not obtainable" cases a mark might absorb, or must not | git 2026-10-05 |
| G3 | test_42: several `AlbumAssemblyError` refusals, conflicting members included (`:189-225`) | sub | HIGH | the conflict rule is pinned | git 2026-11-29 |
| G4 | test_22: pending-replay blob checks (`:432-444`) | side | MEDIUM | replay of non-null blobs only | git 2026-10-07 |

### Confirmed absent (this purpose)

- **No representation in v1 of "the attachment is downloadable, but this observation has no bytes for it".** In download mode that state is only reachable as a failure.
- **No caller input to a batch read names messages whose files to skip,** or a size cap. The only per-read media switch is the whole-batch `download_media_to`.
- **No tgdata value records *why* a file is absent.** The legacy None and the references-mode null carry no reason.
- **No re-fetch operation exists on the strict path.**

## State Summary

- **Coverage map:** regions A–F confirmed; G confirmed for 19, 42 and 22. The triage items not re-tagged keep their tags.
- **Aggregate by region:**
  - A, B, C, D: core-heavy. They carry the meaning and its precedents.
  - E: core (observed meaning and strictness).
  - F: sub or side.
  - G: core for 19, sub or side elsewhere.
- **Concept names:**

  | Name | Type | Provenance | Gloss |
  |---|---|---|---|
  | attachment vs outcome | coined-term | A1 | `downloadable` and `blob` say different things |
  | null means unavailable | vocabulary | A2 | the format's own null semantics |
  | observation, not downgrade | coined-term | B4 | a fresh read may lack bytes; a saved one is never stripped |
  | divergent observations | structural-reference | B5, B6 | album assembly's refusal of the same member observed two ways |
  | version only when used | structural-reference | C1, C2 | the house precedent for evolving a persisted value |
  | intended refusal vs corruption-looking refusal | coined-term | C3, C4 | how an old validator fails on v2 vs on an extra key |
  | bounded failure vocabulary | structural-reference | D1–D5 | the house pattern for a reason |
  | two dialects of "won't serve" | coined-term | E4 | flood wait vs 503, the same meaning |
  | file wait read as account wait | coined-term | E5 | health's classification conflict |
  | keep going, record None | structural-reference | A8 | the legacy per-file rule with a policy carve-out |

- **Recency distribution:**
  - A–D: git 2026-10-05…2026-11-29;
  - E: fs 2026-10-03, plus one item with no mtime;
  - F, G: git 2026-10-05…2026-11-29;
  - README and examples: git, undated in this trace.
- **Workspace-populated:** `{populated: true, populated-at: 2026-11-30, extent: all regions above, on top of step W's full source read and triage's 36 items}`.

## Frontier

- **Consumers' validators** live outside the repository and can't be traversed here. C3 and C4 say how they *would* fail; whether they can upgrade first is unknown.
- **Whether a file flood wait or 503 is ever transient** can't be settled offline. E4 shows only the persistent case.
- **Whether the real stuck photos are album members** can't be settled here. B5 only bites if they are.
- **Re-fetch, opt-in, and whether a version change is acceptable** are the maintainer's decisions.

## Telemetry

- **Shape:** 7 regions, 42 new or re-tagged items: 21 core, 14 sub, 7 side, 0 umbrella. Re-tagged from triage: #3 (now core), #9 (now sub), #2 (meaning level).
- **Traversal:** sub-phase not fired; convergence met; workspace-overload trigger not fired.
- **Failure modes checked:** missed-relevance (consumer interpretation, versioning precedents), territory-mis-binding, artifact under-specification, recency (no filtering by date).
- **Recency values:** items_with_mtime 40 (38 git, 2 fs); items_without_mtime 2 (E4, plus undated README/example rows counted as git).

**Self-assessment: PROCEED.**
