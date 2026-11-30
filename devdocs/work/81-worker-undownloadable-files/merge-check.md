# Merge-check — issue #81 (CONTRIBUTING §7.1)

Read together: `desc.md`, `triage.md`, `plan.md` (revision 2) and `critic.md`, with the diff
`0a4ec56..c48c769`. The code commits are `7029f61`, `14bb2de`, `22efc4d` and the `docs/` part
of `66ae6d2`. Everything else is under `devdocs/work/81-worker-undownloadable-files/`.

**Gate: PASS**

## 0. Was the work done warm, and was it weighed? — yes

- **The warming record.** `desc.md`'s first line names `0a4ec56`, the branch's base on `dev`
  (`git merge-base --is-ancestor` holds). It records the re-warm at `9231589`:
  `/arch-small-summary` and `/arch-intro` rewritten, and every module under `tgdata/` read in
  full.
- **This check's own warmth.** The session's context was compacted again after implementation.
  For this check it re-read in full `desc.md`, `triage.md`, `plan.md`, `critic.md` and the whole
  diff (source, test fixture, smoke-test index). It also re-ran every offline suite. `dev` has
  not moved since the warm-up (`origin/dev` is still `0a4ec56`), so the archaeology still
  describes the tree.
- **The weight.** `triage.md` says **feature-heavy**, and the issue carries the `heavy` and
  `enhancement` labels.

## 0b. Did the diff stay inside what triage surfaced? — yes, with three small files triage did not name

| File | Surfaced in triage |
|---|---|
| `tgdata/message_batch.py` | yes (#1–3) |
| `tgdata/batch_engine.py` | yes (#5–6) |
| `tgdata/album.py` | yes (#19) |
| `tgdata/photo_trails.py` | yes (#20) |
| `tgdata/worker_protocol.py` | yes (#11) |
| `tgdata/smoke_tests/test_49_worker_media.py` | yes (#30) |
| `docs/message_batch_v1.md`, `docs/worker.md` | yes (#4, #13) |
| `docs/daily_continuation.md`, `docs/backfill_runs.md`, `docs/backfill_state.md` | yes (#18) |
| `docs/album_assembly.md`, `docs/photo_trails.md` | yes (#21) |
| `tgdata/smoke_tests/test_51_refused_files.py` | **no**: the new suite (plan steps 1 and 6) |
| `tgdata/smoke_tests/README.md` | **no**: the smoke-test index |
| `README.md` | **no**: a one-sentence pointer to version 2 (plan step 8) |

None of the unsurfaced files is a seam. The surfaced modules that were meant to stay
untouched are untouched:
- `tgdata.py` and `worker_engine.py`;
- `sync_engine`, `sync_store`, `backfill_engine` and `backfill_state`;
- `account_pool`, `pool_source` and `pool_result`;
- `health` and `connection_engine`.

The weight stays heavy, and it was right: the blast radius is the format, as triage said.

## 1. Does the implementation match the plan? — yes; six deviations, all named

- **Step 1** (`7029f61`, committed alone, before any code change).
  - `test_unmarked_values_keep_their_0_1_6_identity`, with `GOLDEN` (`test_51:53`) computed
    on 0.1.6 code.
  - It includes the two real reads the fold added: `worker_media_read` (`:72`, `:132`) and
    `engine_download_read` (`:62`, `:136`).
- **Step 2** (`message_batch.py`).
  - **The constants:** `:23-24` and `:44-48`.
  - **The helpers:** `_marked` (`:117`), `_content_version` (`:123`), `_validate_mark`
    (`:128`).
  - **The record rule:** `_validate_record(..., *, marks=False)` (`:137`) refuses a mark
    outside version 2 before the key check, and enforces "exactly one of blob or mark".
  - **The document rule:** `_validate_document` (`:217`) admits versions 1 and 2, and refuses
    a version that does not match the content (`:240`).
  - **Construction:** `_from_records` derives the version from content. `MessageBatch.version`
    is new (`:324`).
- **Step 3.**
  - **`album.py`:** the version check (`:62`), members validated with `marks` (`:79`), the
    content check (`:85`), and `assemble_albums` deriving the version (`:238`).
  - **`photo_trails.py`:** `_view_version` (`:30`), the view check, and `fold_photo_trails`
    deriving the version. The conflict rules are unchanged.
- **Step 4** (`batch_engine.py`).
  - **The predicate:** `_REFUSED` (`:38`) and `_file_refusal` (`:44`).
  - **The parameter:** `max_refused_files` on `fetch_batch` and `_fetch_batch`, through
    `_integer`. `'max_refused_files requires download_media_to'` (`:220`).
  - **The guarded `try`:** it marks only within the cap (`:290`) and otherwise re-raises the
    same object. It is followed by `_validate_record(record, mode, marks=marked)` (`:296`).
- **Step 5** (`worker_protocol.py`).
  - `_FIELDS` and `allowed` gain the parameter (`:47`, `:137`).
  - It is strict against the effective `limit` and requires `download_media` (`:151-153`).
  - Only a non-zero value reaches `options` (`:161`).
  - `worker_engine.py` is unchanged; `**options` carries the parameter through, and test_51
    shows it.
- **Step 6.**
  - **The fixture:** test_49's `configure_media` gains `item.file_errors` and `third`. All 17
    existing test_49 groups pass unchanged.
  - **The suite:** test_51 has 14 groups. The cap test uses distinct errors and asserts
    `seen[-1] is second` (`:313-323`). Marked reads assert `events == []` (`:284`, `:302`).
    Exclusions run from `:372`, and the off-or-unused comparison against the 0.1.6 goldens is at
    `:422-436`.
  - **The canaries:** test_37's real-sender test is cited, not copied (`:557`).
  - **The index:** the smoke-test README lists the suite and its canaries.
- **Step 7.** All 37 offline suites pass with no expectation changed: test_12–19 and
  test_22–51 (there is no test_20, 21 or 47). Python 3.11.10, Telethon 1.45.0.
- **Step 8** (`22efc4d`, plus `66ae6d2`'s `docs/worker.md` paragraph). Every document the plan
  lists.
- **Step 9.** Verified, and the 0.1.8 notes drafted (`release_notes_0.1.8.md`).
- **Step 10.** Moved after the release (deviation 6).

**Deviations:**
1. **No pyflakes** (step 9). It is not installed in the venv, and no package was installed for
   this. The touched modules were checked with `py_compile` and an import instead.
2. **The predicate's order** (step 4). It checks the class before the request, reads `query`
   with `getattr`, and tests `type(name) is str`. This is equivalent to the plan's snippet, and
   safe against an error whose `request` has no `query`.
3. **The per-record flag** (step 4). The validation uses a local `marked` flag instead of
   `_MARK in (media or {})`. It is equivalent, and it does not re-derive what the `try` just
   decided.
4. **The view version** (step 3). It is derived over the embedded members. The plan allowed
   members or posts' versions, and Risk 5 asked for one to be picked. The posts' versions are
   themselves validated against their members, so both give the same answer.
5. **The exclusions test** also covers `FrozenMethodInvalidError` (`:379`), a `FloodError`
   that is not a `FloodWaitError`, next to the premium wait.
6. **Step 10 changed twice after implementation, by the maintainer's decisions of 2026-11-30.**
   - **Reworded as side reads:** the stuck file can be an album member, and the consuming relay
     may already have moved past it. The check is now the refused photo's post, then one
     message after it, and neither reply is saved into the relay's store.
   - **Moved after the release:** the accounts are in the consuming repository, which runs the
     check from `live_check_brief.md` and reports on #81. A FAIL opens a follow-up (step 4's
     continuation), not a revert. The same evidence gave `docs/worker.md` one paragraph,
     "Choosing N if you discard failed reads": that relay keeps nothing from a failed read.

**Fixes made during verification (step 9), before commit:** a stray line in test_51's sync
test was removed, and that test now asserts `FileNotFoundError` precisely. One inaccurate
`fetch_batch` docstring sentence was corrected: it said other clients never mark, but the
pool's strict source also wraps requests.

## 2. Does the plan still make sense against what the code turned out to be? — yes

The premises held, and implementation overturned none of them:
- the version derived at the single constructor reaches every producer, including the
  interrupted prefix and the pool's capture;
- the containers needed only the shared helper;
- the predicate needed no Telethon change;
- persisted sync and backfill state carry version 2 with no code change.

Three things were learned. None changes the rationale:
- **The cost figure.** `desc.md`'s Scope gives "about 16 s per refused 503 file". The real
  composition costs about 20 s: two server timeouts of about 7.3 s, Telethon's 1 s
  `TIMED_OUT_SLEEP`, and `_call`'s 2 s sleep after each server error. The docs use 20 s.
  `desc.md`'s figure is superseded. It matters only for the deferred pool decision (its 30 s
  attempt timeout).
- **Relays that discard failed reads.** The consuming relay keeps nothing from a failed read.
  The plan's cap semantics assumed `partial_result` would be used. They are right as designed,
  but such a relay must size N to cover every refusal one read can meet, within its own time
  limit. The docs now say so.
- **Albums.** A stuck file can be one member of an album. This is the case step 3 and its
  tests already cover: a post at version 2, and the marked member still counts as a photo.

**The one premise still open:** P-A, whether Telegram answers the next request right after a
refusal. Only the live check settles it, and it runs after the release. The plan already
isolates it: a FAIL reopens step 4's continuation only. The format, containers, parameter and
docs do not depend on it.

## 3. Did the critic's findings get answered? — yes

- **Risk 1 (Medium)** — the live check was too narrow. Answered in the plan:
  - step 10 is a per-account experiment, with pass and failure defined in advance;
  - it is now written for the session that runs it, in `live_check_brief.md`.

  It is a live check, not code, so nothing in the diff answers it. Its execution moved after
  the release by the maintainer's decision (deviation 6).
- **Risk 2 (Medium)** — marks make re-observations differ.
  - **In `docs/worker.md`:** "Replay, do not re-read" (`:234`) and "What a mark does not tell
    you" (`:220`).
  - **Cross-links:** from `docs/album_assembly.md` (`:97`) and `docs/photo_trails.md`.
  - **Pinned in test_51** (`test_posts_and_views_are_version_2_only_with_a_mark`): idempotent
    replay of the identical marked batch; refusal of the same member with a blob; refusal of
    the same mark with another `error`.
- **Risk 3 (Medium)** — "unchanged" checked only new against new.
  - Step 1's goldens include the real worker read and the real `get_message_batch` download
    read, captured on 0.1.6.
  - `test_off_or_unused_matches_0_1_6` asserts both with the parameter absent, at 0, and at 1
    with nothing refused.
- **Risk 4 (Medium)** — the harness could not express the cap test.
  - `file_errors` and a third message were added to test_49's fixture.
  - The cap test asserts the second refusal's own object, a version-2 prefix holding the first
    mark, and the file between the two on disk.
  - `events == []` is asserted for marked reads.
  - test_37's real-sender canary is cited, not copied.
- **Risk 5 (Low)** — settled while implementing:
  - the mark-outside-v2 refusal comes before the key check;
  - the view version is derived over members;
  - the bound uses the effective `limit`;
  - the docs call `error` an opaque bounded name.

  **Consciously left:** `_ERROR_NAME` duplicates `worker_protocol._NAME`. It is commented as
  the worker's pattern, and joining the two would couple the format module to the worker
  protocol.
- **Risk 6 (Low)** — answered in `docs/worker.md`, "What a mark does not tell you": an
  account-wide wait can mark a healthy file; a stale photo reference marks; a later read
  usually obtains it.

## 4. Is the issue's status block complete and honest? — yes, once updated with this check

- **Boxes T and 0–5** are ticked, each with the commit that holds its artifact: `cacbbca`,
  `c0147bc`, `8502c66`, `4193117`, `55025dc`, `8a6804d`, and `7029f61` / `14bb2de` / `22efc4d`.
- **The Direction line was stale.** It still said "Next: step 2", and it called the live check
  "step 7". It is updated together with this check.
- **Box 5's note** now records that the live check moved after the release.
- **Box 6** is ticked when this file commits and the PR opens. **Box 7** is ticked after the PR
  critic.

## The PR

Code only, under §7.6: branch `feat/81-worker-undownloadable-files-pr`, made from `dev` with the
non-devdocs changes of this branch, into `dev`. No `devdocs/`.
