---
model: claude-opus-5-5[1m]
effort: unknown
---

# Plan — issue #81: keep a message whose file Telegram refuses, marked, instead of failing the read

**Critic folded:** 2026-11-30 — 4 mitigations (5 steps changed, 0 added): Risks 1–4, robust each (`critic.md`).

## What is the task

A worker media read (`read_batch` with `download_media: true`) must stop failing as a whole when Telegram refuses one file.

**What should happen instead:** when the caller opts in with `max_refused_files = N`, a downloadable file whose own `upload.GetFileRequest` Telegram refuses is kept as an explicit mark in its media record, and the read carries on:

```
"not_downloaded": {"reason": "refused", "error": "<Telegram's name or null>"}
```

**The rules around it:**
- **The format's accounting rule is refined.** In download mode, a downloadable record has exactly one of a blob or a mark.
- **Version 2 only when used.** Only batches, album posts and photo-trail views that actually hold a mark carry version 2. Everything else stays byte-identical version 1, so existing observations, persisted state and old validators are untouched.
- **Only Telegram's own answer marks.** That means a server answer whose `request` is the strict client's sent `InvokeWithoutUpdatesRequest(upload.GetFileRequest)`. Everything else fails the read exactly as today.

**Why:** two groups have failed every read for four weeks on photos Telegram refuses. #79 showed that waiting does not help, and the maintainer settled the design on 2026-11-30 (`desc.md`).

## Huge Hard Blockers

### Planning Blockers

None open. Every premise the steps depend on is closed:

- **Question:** Does a Telegram refusal of a file chunk reach `BatchEngine`'s download step as the original exception, with the strict client's sent wrapper as its `request`, so a server answer can be told from a local raise?
  - **Why the steps can't survive it:** the marking predicate (step 4) is that test. Without it, step 4 needs a different discriminator.
  - **Status:** CLOSED. Yes, confirmed by running `plan_probe.py` offline in the real composition (Worker → owned operation → `BatchEngine` → Telethon 1.45.0 `_call` and download iterator over test_49's fake sender):
    - `FloodWaitError` and the 503 `TimeoutError` both arrive as the *same object*, with `request` = `InvokeWithoutUpdatesRequest` and `query` = `GetFileRequest`;
    - an error with a bare or absent request arrives without the wrapper.
  - **Source:** discovered during planning.
  - **Who can close it:** closed.
- **Question:** After one file's flood wait, is the next file's request really sent, or does Telethon's flood memory refuse it locally?
  - **Why the steps can't survive it:** "mark one file, carry on" (step 4) would otherwise mark every following file.
  - **Status:** CLOSED. The next file is sent. Probe case A: after the photo's `FLOOD_WAIT`, the video's two `GetFileRequest`s were sent and the read completed. The client's flood memory held only `0xbf9459b7` (`InvokeWithoutUpdatesRequest`), never `0xbe5335be` (`GetFileRequest`). The predicate does not rely on this anyway, because a local raise never marks; step 6's canary pins it.
  - **Source:** found in code (`telethon/client/users.py:44-60`, `:110-114`) and confirmed by probe.
  - **Who can close it:** closed.
- **Question:** Which Telethon 1.45.0 classes and Telegram names make up the inclusion list?
  - **Why the steps can't survive it:** the predicate's lists (step 4).
  - **Status:** CLOSED, from the installed Telethon:
    - **Flood waits:** `FloodWaitError` (420, `FLOOD_WAIT_X`). `FloodPremiumWaitError` is *not* a subclass, so it is excluded by construction.
    - **Server family:** `ServerError` (500 base; unknown 500s arrive as the base, with no Telegram name) and its subclasses `RpcCallFail`, `RpcMcgetFail`, `InterdcCallError`, `InterdcCallRichError`.
    - **Timeouts:** `TimedOutError` (503 base), whose subclass `TimeoutError` is named `Timeout`.
    - **File references and locations:** `FileReferenceExpired`, `FileReferenceInvalid` and `FileReferenceEmpty` (400), `LocationInvalid` and `FileIdInvalid` (400). Also `FilerefUpgradeNeeded`, which is a **406 `AuthKeyError` subclass**, so it is listed by class and never excluded as an "auth error".
  - **Source:** found in vendor code.
  - **Who can close it:** closed.

The maintainer's decisions (rule refinement, no re-fetch API, worker-only scope, size cap deferred, names, 0.1.8) are recorded as decided in `desc.md`.

### Execution Blockers

- **What must happen:** the maintainer's explicit go for the live check on **each** affected account, with that account's normal reader stopped for exclusive use of the session. [folded: Risk 1, robust] Per account, the check is two side reads that are not saved into the relay's store: the refused photo's post with `max_refused_files=1`, then one message after it.
  - **Who:** the maintainer, and the session operating each account.
  - **Blocks:** step 10. If the go comes before step 4 has been implemented, step 10's observation runs first, as a no-code probe.
  - **Status:** MOVED, 2026-11-30, by the maintainer's decision. Release 0.1.8 first; the consuming repository, where the accounts are, then runs step 10 from `live_check_brief.md` and reports on #81. The check no longer gates the PR or the release. A FAIL opens a follow-up (step 4's continuation), not a revert.

**Not part of this plan's PR:** the release. Version 0.1.8 is the repository's separate release step after merge, following the 0.1.6 pattern (`c3a279e`): `__version__` plus the four exact-version assertions in test_42, test_43, test_45 and test_46, on a `release/0.1.8` branch. Its release notes carry the consumer-first order and the rollback rule; step 9 drafts that text.

## How this implementation moves toward desired state

**Today:**
- `_validate_record` demands a blob for every downloadable attachment in download mode.
- `BatchEngine._fetch_batch` lets any download exception end the read.
- The worker has no way to ask for anything else.

**The change has four layers, inside out:**
1. **The format learns the second accounting** (a mark) and the version-when-used rule, computed from content inside `MessageBatch._from_records`. Every producer of a batch (the engine, `_interrupted_prefix`, the pool's capture) therefore gets the version right without change.
2. **The two containers that re-validate records** (album posts, photo-trail views) apply the same rule through the same helper.
3. **The engine gains one guarded `try`** at the file boundary. Under an opt-in cap, it turns a server-answered refusal of the file's own request into a mark. Anything else re-raises the same object, so `partial_result` and `interrupted` keep their meaning.
4. **The worker protocol** admits one strict integer parameter and passes it through.

**What carries v2 for free:** sync, backfill and the pool load and replay batches through `MessageBatch`, so they carry v2 with no code change. Tests prove it.

**What proves identity is untouched:** a golden test captured *before* the format changes shows unmarked batches keep their exact bytes and ids.

**The docs** then describe exactly that, and the release (separate) bumps the version.

## High-Level Summary

| Step | Description | Expected Output |
|------|-------------|-----------------|
| 1 | Capture the golden identity of unmarked values with today's code, including two real reads (worker media read, `get_message_batch` download read) | `test_51_refused_files.py` with golden canonical JSON and `batch_id`s, passing on 0.1.6 code |
| 2 | Format: mark key, closed reason, error pattern, refined rule, version from content, shared helper | `message_batch.py` accepts v1 and v2 exactly as specified; golden still passes |
| 3 | Containers: album posts and photo-trail views at version 2 only when they hold a marked member | `album.py`, `photo_trails.py` use the shared helper; existing test_42/43 unchanged |
| 4 | Engine: `max_refused_files` option, the server-answer predicate, the guarded `try` | `batch_engine.py` marks refused files under the cap; off is today's path |
| 5 | Worker: the `max_refused_files` job parameter | `worker_protocol._parameters` admits it strictly; the worker passes it through |
| 6 | New tests: format, engine (real Telethon), worker, containers, persisted state, canaries; per-asset failures in the media fixture | `test_51_refused_files.py` complete; test_49's `configure_media` extended backward-compatibly; smoke_tests README updated |
| 7 | Existing suites | every existing suite passes unchanged |
| 8 | Docs | v2 section, worker parameter, README pointer, album and trail notes, rollback notes |
| 9 | Verify and draft the release text | full suite, flake check, diff review; the 0.1.8 notes drafted for the release step |
| 10 | Live check (gated), on each affected account | each read passes the refused photo with a mark, and the next file and history page are answered; results recorded |

---

## Step 1 — Capture the golden identity of unmarked batches (before any code change)

### Proposed changes
Create `tgdata/smoke_tests/test_51_refused_files.py`, following test_19 and test_49's layout: a `main()` that blocks socket connects and runs `test_*` functions, the same `PASS`/`FAIL` lines, and the `Passed: n/m` exit code.

Its first section builds a representative set of unmarked batches from fixed record dictionaries, through `MessageBatch._from_records` and `from_json`:
- a download-mode batch with a photo blob and a document blob;
- a references-mode batch with a downloadable photo, a link preview and a poll;
- a service record;
- an empty `end` batch;
- an `interrupted` prefix (via `_interrupted_prefix`).

It also builds a `TelegramPost` and a `PhotoTrailView` from them (via `assemble_albums` and `fold_photo_trails`).

**Two real reads join the goldens** [folded: Risk 3, robust]. Hand-built values prove only the envelope, so step 1 also records two reads in the real composition: Telethon's iterator, real files, network forbidden.
- **The worker read:** test_49's media fixture through the real worker (`m.enable`, `m.configure_media`, `s.call(**m.params())`), recording `value['data']`.
- **The engine read:** test_19's download fixture through `TgData.get_message_batch(..., download_media_to=...)`.

Their goldens are what step 6 asserts against the new code with the parameter absent, at 0, and at ≥ 1 with no refusal. That makes "byte-identical to today's" a comparison with 0.1.6, not new code against itself.

**Recording the golden values.** Run the module once **on the unmodified code**. Record each value's canonical JSON SHA-256 and its `batch_id`, `revision`, as literal constants in the test, with a comment saying they were computed from tgdata 0.1.6. The test asserts the constants. This is criterion 1's golden; it must be captured before step 2 touches `message_batch.py`.

### Output
`test_51_refused_files.py` with `test_unmarked_values_keep_their_0_1_6_identity` (and the module scaffold), passing on today's code. It covers the constructed values and the two real reads. Commit it alone, so the golden's provenance is in history.

### Safe in nature
True. A new test only; it imports test_19's and test_49's fixtures without changing them.

### Peripheral concepts
canonical JSON, `batch_id` payload digest, `TelegramPost.revision`, `PhotoTrailView.revision`, `_interrupted_prefix`, test_49's `Setup`/`configure_media`, test_19's download fixture (`instance`, `script_messages`, `document`)

### Hardness Lvl
2

---

## Step 2 — Format: the mark, the refined rule, version from content

### Proposed changes
In `tgdata/message_batch.py`.

**New constants:**
```python
VERSION = 1                      # unchanged: the version every unmarked value keeps
MARKED_VERSION = 2               # written only when a record holds a file mark
_MARK = 'not_downloaded'
_MARK_KEYS = frozenset({'reason', 'error'})
MARK_REASONS = frozenset({'refused'})
_ERROR_NAME = re.compile(r'[A-Za-z_][A-Za-z_0-9]{0,127}\Z')   # the worker's name pattern
```

**`_marked(record)`.** True when `record['media']` is a dict containing `_MARK`. This is the shared helper:
```python
def _content_version(records):
    return MARKED_VERSION if any(_marked(r) for r in records) else VERSION
```

**`_validate_record(record, media_mode, *, marks=False)`.**
- **Keys:** media keys must be exactly `_MEDIA_KEYS`, or `_MEDIA_KEYS | {_MARK}` when `marks` is true. A mark when `marks` is false raises `BatchFormatError('file marks require a version-2 value')`.
- **Mark content:** `_keys(mark, _MARK_KEYS, 'media.not_downloaded')`; `reason` in `MARK_REASONS`; `error` is `None` or a `str` matching `_ERROR_NAME`.
- **The rule:** `required = media_mode == 'download' and media['downloadable']`.
  - If required: exactly one of `blob is not None` or a mark.
  - Otherwise: neither. Both together are refused.
  - The existing message `'media blob does not match the batch mode and downloadability'` is kept for every combination today's rule already refused. A record with a blob and a mark gets `'media cannot have both a blob and a file mark'`.
- **Unchanged:** the blob's own checks.

**`_validate_document`.**
- **Version:** `document['version']` must be an `int` (not a `bool`) in `{VERSION, MARKED_VERSION}`; otherwise the existing "unsupported message-batch schema or version".
- **Records:** validated with `marks=(version == MARKED_VERSION)`.
- **Consistency:** after the loop, `version != _content_version(messages)` raises `BatchFormatError('message-batch version does not match its file marks')`. This covers both "v2 without a mark" and "v1 with a mark". The second is already refused at record level; the check is the single statement of the iff.

**`MessageBatch._from_records`:** `version` becomes `_content_version(records)`. **`MessageBatch.version`** becomes a new property returning the int.

**The engine's per-record call** (step 4) uses `_validate_record(record, mode, marks=True)` for a record it just marked, and today's call otherwise.

**Docstrings:** the module and class docstrings name v1/v2.

### Output
`message_batch.py` admits exactly the desc's version-2 records, and refuses every illegal combination from criterion 2/3. The step 1 golden still passes, because unmarked values are bit-identical.

### Safe in nature
False. It changes the validator every batch, post, view and persisted state goes through.

### Peripheral concepts
`_validate_record` callers (`BatchEngine`, `TelegramPost`, `PhotoTrailView` via posts, sync and backfill pending replay via `MessageBatch`), `_interrupted_prefix`, `PoolReadCapture.available`, `BatchFormatError`

### Hardness Lvl
3

---

## Step 3 — Containers: version 2 only when they hold a marked member

### Proposed changes
**`tgdata/album.py`:**
- **`_validate`.** The version must be an int in `{1, 2}`. Members are validated with `_validate_record(member, value['media_mode'], marks=value['version'] == 2)`. Then `value['version'] != _content_version(members)` raises `AlbumAssemblyError('post version does not match its file marks')`.
- **`assemble_albums`.** The document's `version=1` becomes `version=_content_version(ordered)`.

**`tgdata/photo_trails.py`:**
- **`PhotoTrailView.__init__`.** It accepts `value['version'] in (1, 2)`. After the posts are rebuilt, the view's version must equal `2 if any(post version is 2) else 1` (the shared helper over the embedded members, or over the posts' versions). Mismatch raises `PhotoTrailError`.
- **`fold_photo_trails`.** `version=1` becomes the same derivation.

Import `_content_version` and `MARKED_VERSION` from `message_batch`, the same way `album.py` already imports `_validate_record`.

**Unchanged:** the album conflict rule (full-record equality of members), byte for byte. A member observed marked and later with a blob is still refused as a conflicting observation.

### Output
Posts and views carry v2 iff they hold a marked member; existing test_42 and test_43 pass unchanged; the step 1 golden for post and view still passes.

### Safe in nature
False. It edits two validated value types.

### Peripheral concepts
`TelegramPost`, `_revision`, `PhotoTrailView._relation` (photo followers key on `kind`, not blob, so they are unaffected), `AlbumAssemblyError`, `PhotoTrailError`

### Hardness Lvl
2

---

## Step 4 — Engine: the opt-in cap, the server-answer predicate, the guarded `try`

### Proposed changes
In `tgdata/batch_engine.py`.

**Signature.**
- `fetch_batch(..., max_refused_files=0)` and `_fetch_batch(..., max_refused_files=0)`.
- Validated with `_integer(max_refused_files, 'max_refused_files', 0, MAX_BATCH_MESSAGES)`, beside `limit`.
- A non-zero value without a media directory raises `BatchFormatError('max_refused_files requires download_media_to')`. It is strict, like the worker.

**The predicate,** a private module function:
```python
_REFUSED = (errors.FloodWaitError, errors.ServerError, errors.TimedOutError,
            errors.FileReferenceExpiredError, errors.FileReferenceInvalidError,
            errors.FileReferenceEmptyError, errors.FilerefUpgradeNeededError,
            errors.LocationInvalidError, errors.FileIdInvalidError)

def _file_refusal(error):
    """A mark when Telegram itself refused this file's own request, else None.

    Server answers on the strict owned client carry the request it sent:
    InvokeWithoutUpdatesRequest(upload.GetFileRequest). A wait Telethon raises
    locally carries the bare request, and is never a refusal.
    """
    request = getattr(error, 'request', None)
    if not (isinstance(error, _REFUSED)
            and type(request) is functions.InvokeWithoutUpdatesRequest
            and type(request.query) is functions.upload.GetFileRequest):
        return None
    name = health._TELEGRAM_NAMES.get(type(error))
    return {'reason': 'refused',
            'error': name if isinstance(name, str) and _ERROR_NAME.fullmatch(name) else None}
```
- `FloodPremiumWaitError` is excluded by class: it is not a `FloodWaitError` subclass.
- None of the included classes carries an account verdict (`health.classify` gives `waiting` for the flood wait and `None` for the rest). State this in the docstring.
- `_ERROR_NAME` is imported from `message_batch`.

**The download step** (`:230-236`):
```python
if media_directory is not None and media is not None and media['downloadable']:
    async def writer(output): ...                     # unchanged
    try:
        media['blob'] = await download_blob(media_directory, writer, expected_size=media['size'])
    except Exception as error:
        mark = _file_refusal(error) if refused < max_refused_files else None
        if mark is None:
            raise                                      # the same object: partial_result as today
        media[_MARK] = mark
        refused += 1
_validate_record(record, mode, marks=_MARK in (media or {}))
```
- `refused = 0` is initialised beside `records`.
- `CancelledError` is a `BaseException` and is never caught.
- The outer `except` (`:246-251`) is untouched. It still attaches `partial_result` (now `_from_records`, so v2 when the prefix holds marks) to the re-raised exception.
- `download_blob` has already removed its temporary file before the exception reaches here (`_owned_stream`).

**The flag never enters content.** `max_refused_files` is not stored anywhere in the batch.

**The continuation is the premise step 10 tests** [folded: Risk 1, robust]. After a mark, the next request goes out at once: nothing waits, and the strict client's flood memory is inert. Whether Telegram answers it is the one behavioural premise offline tests cannot observe (`critic.md` P-A).
- **If step 10 fails** (the next file is refused, or the connection drops after the refusal), this continuation reopens. The candidate change is to honour the returned wait before the next request, bounded, using `heartbeat_sleep`. Its tests and docs then change with it.
- **The format, containers, parameter and docs do not depend on it.**

**Docstrings:** the `fetch_batch` docstring gains one paragraph. `TgData.get_message_batch` is **not** changed (worker-only scope: its ordinary client turns refusals into `ValueError`).

### Output
A worker read with `max_refused_files ≥ 1` keeps refused files as marks and continues. At 0 (and in every other caller: `get_message_batch`, the pool, sync, backfill) the code path and outcomes are today's.

### Safe in nature
False. It edits the single strict batch reader.

### Peripheral concepts
the strict owned client options (`connection_engine._account_operation`), Telethon `_DirectDownloadIter._request` (its one timeout retry), `_call`'s 2 s server-error sleep, `download_blob`/`_owned_stream` cleanup, `BatchHeartbeatMixin` observer (beats `request-error`), `health._TELEGRAM_NAMES`, `partial_result` protocol, step 10's live premise P-A (continuation right after a refusal), `heartbeat_sleep`

### Hardness Lvl
3

---

## Step 5 — Worker: the `max_refused_files` job parameter

### Proposed changes
In `tgdata/worker_protocol.py`:
- **`_FIELDS`** gains `'max_refused_files'`.
- **`_parameters`** for `read_batch`. `allowed` gains it, and its value must be an `int` (not a `bool`) with `0 ≤ value ≤ limit`; otherwise `invalid_parameters`, field `max_refused_files`. A non-zero value without `download_media: true` is refused the same way. Only a non-zero value is added to `options`, so `0` and absence produce identical `Job.options()` (as `download_media: false` does today).

In `tgdata/worker_engine.py`, nothing changes. `_read` passes the remaining `options` to `engine.fetch_batch(..., **options)`, and `max_refused_files` flows through. Verify this rather than assume it (step 6 test).

### Output
`read_batch` accepts the parameter strictly; replies are byte-identical when it is absent or 0.

### Safe in nature
False. It changes the protocol's accepted parameter set (additively).

### Peripheral concepts
`RequestDecoder`, `Job.options`, `WorkerError` codes and fields, `describe_error` (unchanged), `partial_batch` (gets v2 prefixes for free)

### Hardness Lvl
1

---

## Step 6 — New tests: format, engine, worker, containers, persisted state, canaries

### Proposed changes
Complete `test_51_refused_files.py`. Reuse test_49's `configure_media` harness (`item.fail_asset`, `item.file_error`, `item.attach_sent_request`) and test_37's `Setup`. Build errors with `rpc_message_to_error(types.RpcError(...), None)` or the error classes. With `attach_sent_request = True`, the fake sender binds the wrapped request, as Telethon's `MTProtoSender` does.

**First, extend the harness backward-compatibly** [folded: Risk 4, robust]. Today it can fail only one asset, with one shared error object, over two messages. That cannot show which refusal ended a read.
- **Per-asset errors:** an optional `item.file_errors = {asset_id: error}`. When it is absent, `fail_asset`/`file_error` behave exactly as today, so every existing test_49 test is unchanged.
- **A third message:** an optional third downloadable message (a second photo), so one read can show "mark, then the following file downloads, then a further refusal".

Coverage:

1. **Format** (criteria 2–4):
   - a v2 round-trip;
   - refusals: both blob and mark; neither; a mark in references mode; a mark on a non-downloadable kind; a mark in a v1 document; a v2 document with no mark; an unknown reason; an `error` that is not a string or does not match the pattern; extra or missing mark keys; `version` as `True` or as `3`;
   - today's `('blob', None)` mutation still refused;
   - `_interrupted_prefix` of a marked batch is v2;
   - a copy of 0.1.6's `_validate_document` version check (inlined) refuses the v2 document with "unsupported message-batch schema or version".
2. **Engine and worker** (criteria 5–9, real Telethon composition):
   - `FLOOD_WAIT_X` (attached) on the photo → `ok`, two messages, the photo marked `{'reason': 'refused', 'error': 'FLOOD_WAIT_X'}`, the video's blob present and verified on disk, data `version` 2;
   - the 503 `Timeout` → the mark names `Timeout`; exactly two photo `GetFile` sends (Telethon's single retry);
   - cap exceeded (two refused files with **distinct** error objects via `file_errors`, `max_refused_files=1`) [folded: Risk 4, robust]:
     - `ok: false`;
     - the raised error `is file_errors[second_asset]`, the second refusal's own object;
     - `partial_result` is v2 and holds the first mark (`not_downloaded.error == 'FLOOD_WAIT_X'`);
     - the file between the two refusals has its blob on disk;
   - a marked read emits no health frame (`events == []`). Downloads bypass the client's `__call__` hook, as `critic_probe_events.py` shows, so the mark is the only trace [folded: Risk 4, robust];
   - each exclusion fails as today with `partial_result` stopping before the file:
     - an unattached `FloodWaitError` (bare request);
     - `FloodPremiumWaitError` (attached);
     - an account verdict (`AuthKeyUnregisteredError` attached);
     - a `ConnectionError`;
     - an `OSError` from `os.link` (patched, as test_49 does);
     - a declared-size mismatch;
     - `ReadBudgetExceeded` through the reference-refresh path (as test_49);
   - with the parameter absent, at 0, and at ≥ 1 with no refusal, the worker read's `data` and the `get_message_batch` download read equal **step 1's 0.1.6 goldens** (canonical JSON SHA-256 and `batch_id`), not merely each other [folded: Risk 3, robust];
   - no `.tgdata-media-*` temporary files remain;
   - parameter validation: `True`, `-1`, `limit + 1`, `'1'`, and non-zero without `download_media` → `invalid_parameters`, field `max_refused_files`.
3. **Containers** (criterion 10):
   - `assemble_albums` over a v2 batch with a marked album member gives post v2;
   - `fold_photo_trails` over it gives view v2, and the marked photo still counts as a photo follower;
   - re-assembling with the same member now carrying a blob raises `AlbumAssemblyError` (conflict);
   - replaying the identical marked batch through `assemble_albums` and `fold_photo_trails` is idempotent (same `revision`) [folded: Risk 2, robust];
   - the same member with the same mark but a different `error` name (another account or transport) is refused as a conflict [folded: Risk 2, robust];
   - a post or view with a forged wrong version is refused.
4. **Persisted state** (criterion 11): `SyncEngine` with a stub reader returning the v2 batch saves it as pending, reloads it (fresh engine on the same `SQLiteSyncStore`) and replays it without touching the media directory for the marked record. The same through `BackfillEngine`'s pending replay, with a stub `read_batch` and an in-memory async store, as test_25 does.
5. **Canaries** (criterion 12):
   - a file-chunk error from the strict client carries `InvokeWithoutUpdatesRequest(GetFileRequest)`: **cite** test_37's existing `test_real_sender_attaches_the_sent_request` as this canary rather than copying it, and name it in the canary list of the smoke-test README [folded: Risk 4, robust];
   - the download iterator retries a timeout exactly once;
   - after a flood-waited file, the next file's `GetFileRequest` is sent, and `client._flood_waited_requests` keys are the wrapper's constructor id (pinned as Telethon 1.45.0 behaviour).

Update `tgdata/smoke_tests/README.md` (the test list and the count).

### Output
`test_51_refused_files.py` passes. test_49's `configure_media` gains the optional `file_errors` mapping and third message, and every existing test_49 test still passes. The README lists test_51 and the canaries.

### Safe in nature
False [folded: Risk 4, robust]. It edits test_49's shared fixture, so it can break existing media tests unless the extension stays strictly optional; run test_49 in full after the change.

### Peripheral concepts
test_37 `Setup` / `attach_sent_request`, test_49 `configure_media` / `check_files`, test_19 builders, test_25 backfill store fixture, `SQLiteSyncStore`, `rpc_message_to_error`, step 1's 0.1.6 goldens, worker health frames (`events`), `assemble_albums` / `fold_photo_trails` idempotency

### Hardness Lvl
4 [folded: Risk 4, robust]

---

## Step 7 — Existing suites keep their meaning

### Proposed changes
Run every smoke suite. Expected: all pass unchanged. In particular:
- test_19 (its version and blob mutations stay refused);
- test_22–30 (sync and backfill);
- test_31, 39, 40 (pool);
- test_37, 38, 49 (worker);
- test_42 and 43 (albums and trails);
- test_14 and 50 (canaries).

If any existing assertion fails, decide by the plan:
- **Expected changed behaviour:** fix the expectation only if the plan changes that behaviour, for example a test that asserted version 2 is *always* unsupported now meets "v2 without a mark", which is still refused, so it should pass as is.
- **Anything else is a regression:** fix the code, not the test.

### Output
The full smoke suite passes; any expectation change is listed with its reason.

### Safe in nature
True.

### Peripheral concepts
all batch consumers

### Hardness Lvl
2

---

## Step 8 — Docs

### Proposed changes
- **`docs/message_batch_v1.md`:**
  - v1 text unchanged;
  - a new section, "Version 2 — files not downloaded": the refined rule; the `not_downloaded` key; `reason` (`refused`); `error` (Telegram's name or null; never wait seconds, codes, request fields or text); version-only-when-used, with the `batch_id` consequence; how a v1 reader refuses v2 (the exact error text); the one case where the cursor passes a record whose file was not obtained.
- **`docs/worker.md`:**
  - `max_refused_files` in the `read_batch` row, and in the media section with the pacing trade: at most N marks per read, then the read fails visibly. Enable it per position after repeated file failures, or keep N small;
  - the download-failure paragraph qualified: unchanged without the parameter;
  - the consumer-first order;
  - the re-fetch pattern: a one-message read, checking the returned id, as a side read that never moves the cursor;
  - the about 20 s cost per refused 503 file (Telethon's own sleeps and retry);
  - **the relay rule** [folded: Risk 2, robust]: persist the reply before acting on it, and after a crash replay the saved reply rather than re-reading the range. A re-read of a range that held marks is a new observation, which album and photo-trail assembly may refuse: a mark later seen as a blob, or a mark with another error name from another account or transport;
  - **what a mark does not tell** [folded: Risk 2, robust; Risk 6]:
    - it carries no wait seconds, so an account-wide wait can mark a healthy file;
    - a stale photo file reference marks too;
    - a one-message side read usually obtains such a file;
    - `error` is an opaque bounded name, to be treated as data, not matched against a fixed list.
- **README "Stable message batches":** one sentence pointing to version 2. The "never passes an unfinished record/file" sentence stays.
- **`docs/album_assembly.md` and `docs/photo_trails.md`:** posts and views at v2 when they hold marked members; the re-fetch conflict note (a re-fetched member is a new observation, for a separate collection or a deliberate replacement), cross-linked to `docs/worker.md`'s relay rule [folded: Risk 2, robust].
- **`docs/daily_continuation.md`, `docs/backfill_runs.md`, `docs/backfill_state.md`:** they carry v2 pending batches; the rollback rule (acknowledge pending batches holding marks before rolling back).

### Output
Docs state the decided shape and nothing else.

### Safe in nature
True.

### Peripheral concepts
the public contract

### Hardness Lvl
2

---

## Step 9 — Verify, and draft the release text

### Proposed changes
- **Run:** the full smoke suite, `pyflakes` on the touched modules, and a diff review against criteria 1–14.
- **Check the scope boundaries:** no change to `TgData.get_message_batch`, `AccountPool`, sync, backfill or the strict client's options.
- **Draft the 0.1.8 release notes** in the work folder (`release_notes_0.1.8.md`, a devdoc, used by the separate release step):
  - the new parameter;
  - version 2 written only when used;
  - consumer-first order;
  - the rollback rule.

### Output
A verified branch, and the release text ready for the release step.

### Safe in nature
True.

### Peripheral concepts
CONTRIBUTING step 6 (merge-check) inputs

### Hardness Lvl
1

---

## Step 10 — Live check (gated), on each affected account

**Moved after the release (maintainer, 2026-11-30):** this step runs in the consuming repository after 0.1.8 is released, from `live_check_brief.md`, which states this step's reads, records, and pass and failure results for that session.

### Proposed changes
[folded: Risk 1, robust] A defined experiment, run once on **each** affected account: the `FLOOD_WAIT_X` account over TCP, and the 503 `Timeout` account over the proxied WebSocket transport. Each run has the maintainer's go and exclusive use of that account's session (its normal reader stopped):
- **The read:** one worker `read_batch`, with `download_media: true` and `max_refused_files: 1`, as a side read of the post that holds the refused photo. `after_id` is one less than the post's first message ID, and `limit` covers every message of the post. When the photo is one member of an album, the members after it are the next files, requested right after the refusal. The read takes its range from `after_id`, not from the relay's durable position, so it runs the same whether or not the relay has already moved past the post.
- **The follow-up read:** right after it, a second side read starting after the post (`after_id` is the post's last message ID, `limit` 1, no download). Its history request is the next history page after the refusal. [2026-11-30: the stuck file can be an album member, and a relay may already have moved past it.]
- **Neither reply is kept:** both are recorded for this check only. They are not saved into the relay's store, so the relay's own later read of that range stays its first observation.
- **Record:**
  - the mark and its `error` name;
  - what the **next** file's `GetFileRequest` received, and how long after the refusal;
  - what the follow-up read's history request received;
  - whether the connection stayed up;
  - the first read's total time, against the relay's own time limit (a refused 503 costs about 20 s).
- **Pass:** on both accounts, the reply is `ok`, the photo's message carries `not_downloaded.error` naming `FLOOD_WAIT_X` or `Timeout`, the next file downloads, and the follow-up read is answered.
- **Failure:** the next file is refused, the follow-up read's history request is refused, or the connection drops after the refusal. This reopens step 4's continuation (honour the returned wait before the next request, bounded); its tests and docs change with it. It is recorded as the result, not worked around.
- **Timing:** the observation needs no code. It can run as soon as the go is given, as a probe with `plan_probe.py`'s stand-in wrapper on the real worker, before step 4 if implementation has not reached it. After implementation it runs as the real read.

The check moves no position and does not depend on one. Whether to move a position stays the caller's decision.

### Output
Recorded live results for both accounts in the work folder, with no group, account or message identifiers, each compared against the pass and failure results above.

### Safe in nature
False. It contacts Telegram with a real account.

### Peripheral concepts
session exclusivity (`AUTH_KEY_DUPLICATED`), read budget

### Hardness Lvl
2

**Execution blocker:** OPEN — the maintainer's go and exclusive session use.
