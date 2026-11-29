---
model: claude-opus-5-5[1m]
effort: unknown
---

# Plan — issue #79: worker file downloads tolerate short waits and server timeouts

## What is the task

A worker read downloads each file as a series of chunk requests on a strict client that neither waits nor retries. So one temporary answer from Telegram — a few-second flood wait, or a 503 timeout — on any chunk ends the whole read, and the next read repeats it. Two groups have been stuck this way for weeks (#78).

The task is to give file chunks, and only file chunks, in owned account operations a bounded tolerance:
- wait out short flood waits;
- retry server errors;
- keep going while the file keeps arriving.

Everything else stays exactly as strict as it is, so the caller still sees and decides on every other wait.

## Huge Hard Blockers

#### Planning Blockers

None identified. The premises were settled by reading Telethon 1.45.0 and tgdata, and by an offline prototype (`prototype_probe.py` in this folder, 2026-11-29; run as `python prototype_probe.py <repo root>`). The prototype runs in the real worker composition: `Worker.execute`, the owned operation, Telethon's real `_call` and `_DirectDownloadIter`, and the test_37/49 fake sender.

- **Every file chunk reaches tgdata's client class through `_call`, as a bare `upload.GetFileRequest`. CLOSED.** The prototype's `_call` saw `GetFileRequest` only, and only inside the download. The `InvokeWithoutUpdatesRequest` wrap happens below, in Telethon's `_call`. The owned-operation marker (`_tgdata_account_operation`) is set before any download.
- **A download runs in the calling task, so a context-scoped tolerance reaches its chunks and nothing else. CLOSED.** In the prototype, a contextvar set around `download_media` was visible to every `GetFileRequest` and to no other request: history, resolve, `GetChannels` and `GetUsers` all ran unscoped.
- **Retrying at `_call` resumes the same chunk and the file completes intact. CLOSED.** Telethon's iterator keeps one request object and advances its offset only after a chunk succeeds.
  - A 5 s wait was waited out and the video's SHA-256 matched.
  - One and two 503 timeouts were retried and the file completed.
  - A 45 s wait, and a fourth wait on one chunk, failed with the same record as today.
- **Retry counts multiply unless counted per chunk. Found, and designed for.** Telethon's iterator retries a timeout once on its own (`downloads.py:96-110`), which restarts a per-call loop: eight timeouts were tolerated six times. The count therefore lives in the per-file scope, keyed by the chunk's offset, and resets when a chunk succeeds.

**Working assumptions** (from desc.md; they adjust one condition each, not the steps):
- **Scope:** owned account operations only. `AccountPool` sources and ordinary clients are unchanged.
- **Bounds:**
  - a 30 s wait bound;
  - 3 tolerated consecutive failures per chunk;
  - 120 s of total waiting per file;
  - a 2 s pause before a server-error retry (Telethon has already slept 2 s by then).

#### Execution Blockers

- **The live check (desc criterion 8).**
  - **What must happen:** the maintainer gives an explicit go. The session that operates the affected accounts then runs one worker read over one of the failing videos, using this branch's code.
  - **Who:** the maintainer, then that session.
  - **Blocks:** step 7.
  - **Status:** OPEN.

## How this implementation moves toward desired state

Today a chunk's flood wait or server error escapes Telethon's `_call` at once and ends the read. After this change:
1. `BatchEngine` marks each file download with a scope: one small object per file, held in a context variable and tied to the downloading task.
2. A new client mixin sits in the existing `_call` chain, next to the budget and heartbeat mixins. It acts only when all three hold: the client is an owned account operation, the request is `upload.GetFileRequest`, and a scope is active for the current task.
3. Inside that, it catches the two kinds of temporary answer. It decides against the scope's bounds, sleeps through `heartbeat_sleep`, and retries the same chunk.
4. When a bound is exceeded it re-raises the original error, so the read fails exactly as today.

Every other request, client and caller sees no difference. The new suite proves each bound and each "no difference" claim offline. The live check then shows whether the real failing videos come through.

## High-Level Summary

| Step | Description | Expected Output |
|------|-------------|-----------------|
| 1 | `tgdata/download_tolerance.py`: bounds, the per-file scope, the `_call` mixin | new module, not yet wired |
| 2 | Wire it: the mixin into `_client_class`; `BatchEngine` opens the scope around each download | tolerance live for owned operations |
| 3 | `test_51_download_tolerance.py`: every criterion offline, plus a canary for the Telethon internals relied on | new suite, green |
| 4 | Existing suites: test_49 sleeps patched and request-count expectations reviewed; others as needed | existing suites green with today's outcomes |
| 5 | Docs: `docs/worker.md`, docstrings, smoke-test index | the bounds documented |
| 6 | Verify: changed suites, then the full offline suite | `verify.md` |
| 7 | Live check on the affected account (gated) | result recorded either way |

---

## Step 1 — the tolerance module

### Proposed changes

New `tgdata/download_tolerance.py`:

```python
"""Bounded tolerance for file chunks in owned account operations (issue #79)."""

WAIT_BOUND = 30          # seconds; a longer wait is the account being paced, and raises
CHUNK_FAILURES = 3       # tolerated consecutive failures of one chunk
FILE_WAIT_CAP = 120      # seconds of tolerated waiting per file
SERVER_PAUSE = 2         # seconds before retrying a server error

_WAITS = (FloodWaitError, FloodPremiumWaitError)
_SERVER_ERRORS = (ServerError, RpcCallFailError, RpcMcgetFailError,
                  InterdcCallErrorError, TimedOutError, InterdcCallRichErrorError)  # = Telethon _call's list
_SCOPE = contextvars.ContextVar('tgdata_file_download', default=None)

class _FileScope:                      # one per file download
    task; waited = 0; offset = None; failures = 0
    def admit(self, request, delay) -> bool   # count by request.offset; reset when the offset moves
    def progressed(self, request)             # a chunk succeeded: failures = 0

@contextmanager
def file_download_scope(): ...         # sets _SCOPE to a new _FileScope(asyncio.current_task())

class FileRequestToleranceMixin:
    async def _call(self, sender, request, ordered=False, flood_sleep_threshold=None):
        scope = _SCOPE.get()
        if (scope is None or scope.task is not _current_task()
                or getattr(self, '_tgdata_account_operation', None) is None
                or not isinstance(request, functions.upload.GetFileRequest)):
            return await super()._call(sender, request, ordered=ordered,
                                       flood_sleep_threshold=flood_sleep_threshold)
        while True:
            try:
                result = await super()._call(...)
            except _WAITS as error:
                if not scope.admit(request, error.seconds if error.seconds <= WAIT_BOUND else None):
                    raise
                delay = error.seconds
            except _SERVER_ERRORS:
                if not scope.admit(request, 0):
                    raise
                delay = SERVER_PAUSE
            else:
                scope.progressed(request)
                return result
            await heartbeat_sleep(delay)     # outside the except block: no exception held while waiting
```

**`admit` refuses** when any of these holds:
- the wait is over `WAIT_BOUND`;
- this chunk has already failed `CHUNK_FAILURES` times;
- `waited + delay > FILE_WAIT_CAP`.

Otherwise it counts the failure, adds the delay, and returns `True`. A refusal re-raises the original exception object, so the error record, `wait_seconds`, `request` (#73) and `partial_result` are exactly today's.

**Two details:**
- **The task check** mirrors `_PerCallFloodThreshold`. A task Telethon starts during a download (for example an exported sender's connect) inherits the context variable but not the tolerance.
- **The fixed server-error list.** `_SERVER_ERRORS` is fixed to the list Telethon's `_call` itself treats as server-side. Step 3's canary checks that it still matches.

### Output

A self-contained module with no effect until it is wired in.

### Safe in nature
True.

### Peripheral concepts
Telethon `_call` retry semantics, contextvars scoped to a task (`_PerCallFloodThreshold`'s pattern), `heartbeat_sleep`, `raise_last_call_error`, the owned-operation marker

### Hardness Lvl
3

---

## Step 2 — wire it

### Proposed changes

- **`connection_engine._client_class`.** Insert `FileRequestToleranceMixin` after `BudgetClientMixin` and before `BatchHeartbeatMixin`:
  `(_AnswerEvidence, JoinClientMixin, BudgetClientMixin, FileRequestToleranceMixin, BatchHeartbeatMixin, _PerCallFloodThreshold, base)`.
  - **Why there:** each retry re-enters `BatchHeartbeatMixin._call`, so every attempt beats `request`. `BudgetClientMixin` sees one call per chunk, and file bytes cost nothing (`budget_client.py:48`).
  - Update the docstrings of `_client_class` and the module.
- **`batch_engine._fetch_batch`.** Wrap the writer's `client.download_media(...)` in `with file_download_scope():`.
  - `BatchEngine` opens the scope for every client. The mixin's owned-operation check is what keeps pool sources and ordinary clients unchanged; their `_call` path differs only by one `isinstance` check.
- **Nothing else changes:** `pool_source.py` stays as it is, its "never relax" rule intact.

### Output

Owned-operation downloads tolerate short waits and server errors on file chunks.

### Safe in nature
False — it changes download behaviour for owned operations, and the `_call` chain of every client.

### Peripheral concepts
`_client_class` MRO and its `lru_cache`, `BudgetClientMixin`, `BatchHeartbeatMixin`, `BatchEngine`'s writer and `download_blob`, `pool_source`'s strict client, the ordinary `TgData` client

### Hardness Lvl
3

---

## Step 3 — the new suite

### Proposed changes

New `tgdata/smoke_tests/test_51_download_tolerance.py`. It is offline and runs on test_37's `Setup` and test_49's media fixture, with sockets blocked. Sleeps are recorded and instant: `download_tolerance`'s sleep and Telethon's `asyncio.sleep` in `telethon.client.users` are patched. Telethon's `time` there is replaced by a fake clock that the sleep advances, so the `_flood_waited_requests` pre-check behaves as it would in real time.

The fake sender injects errors on chosen `GetFileRequest` calls. A multi-chunk asset is built by giving the fixture a file larger than one chunk.

**Files that complete:**
1. **A wait at or under the bound** (5 s, and exactly 30 s) on one chunk: the file completes with the undisturbed SHA-256, and exactly that wait was slept through `heartbeat_sleep`.
2. **Server errors:** one and two 503 `Timeout` errors (decoded through `rpc_message_to_error`), and one generic `ServerError`, each followed by success: the file completes.
3. **Progress resets the count:** a multi-chunk file with a wait on every chunk, each followed by success, completes. No chunk fails more than allowed.

**Bounds, where the read still fails as today:**

4. A 31 s wait fails at once, with no sleep.
5. A fourth consecutive failure of one chunk fails the read. A mix of waits and timeouts counts together, and Telethon's own timeout retry does not reset the count.
6. Total waiting over 120 s on one file fails the read.

In every bound case the error record (category, type, name, code, `wait_seconds`, `request`) and `partial_result` equal those of the same failure with tolerance disabled.

**Scope:**

7. **Only file chunks.** In the same owned read, a flood wait on `GetHistoryRequest` and one on `ResolveUsernameRequest` raise at once, with no sleep. Inside a download scope, a non-file request sent by the client (for example `auth.ExportAuthorizationRequest`) raises at once too.
8. **Only owned operations.**
   - An `AccountPool` read with media, given the same file wait, fails exactly as before.
   - An ordinary `TgData.fetch_batch` client engages no tgdata sleep.
   - The stepwise-login client is unchanged.
9. **Task isolation.** A task created inside a scope gets no tolerance.

**Waiting:**

10. During a wait the batch heartbeat beats (`flood-wait`).
11. Cancelling the job during a wait ends it promptly, with the worker's normal cancellation outcome.
12. The read budget's usage is identical with and without the injected failures.

**Canary — run after any Telethon upgrade:**

13. Each Telethon internal the tolerance relies on is checked:
    - `_DirectDownloadIter._request` calls `client._call(sender, request)` with one request object whose offset advances only after success;
    - under `flood_sleep_threshold=0`, `_call` raises a flood wait at once;
    - `_call`'s server-error tuple equals `_SERVER_ERRORS`;
    - the iterator retries a timeout exactly once.

### Output

Criteria 1–7 and 10 checked offline, with a canary.

### Safe in nature
True.

### Peripheral concepts
test_37 `Setup`/`Wire`, test_49 `configure_media`, `rpc_message_to_error`, the `AccountPool` read path, `heartbeat_scope`, worker cancellation

### Hardness Lvl
4

---

## Step 4 — existing suites

### Proposed changes

`test_49_worker_media`'s default download failure is `FloodWaitError(capture=30)`, which is now within the bound. Its `fail_asset` fails every attempt, so each such test still ends in the same failure, but only after three tolerated waits.
- **Patch the sleeps.** Patch `download_tolerance`'s sleep, and Telethon's sleep and clock, in test_49's runner, as in step 3, so nothing waits in real time.
- **Review every assertion on chunk-request counts** (`item.file_requests`, sender calls). A count that now includes the tolerated retries is updated, with a comment naming #79, because the plan changes that behaviour. An assertion on outcome (`ok`, the error, `partial_result`, files kept, budget used) must not change.

Then run test_37, test_38, test_14 and the pool suites (31, 39, 40). Any other expectation the change moves is reviewed the same way, recorded in `verify.md`, and fixed only if the plan's behaviour explains it.

### Output

The existing suites green, with today's outcomes.

### Safe in nature
True — tests only.

### Peripheral concepts
test_49 fixtures, test_14's invariants ("lookup waits never slept")

### Hardness Lvl
2

---

## Step 5 — docs

### Proposed changes

- **`docs/worker.md`, download-failure section.** Add: "File chunks tolerate temporary answers: a flood wait of up to 30 s is waited out and a server timeout retried, up to three consecutive failures per chunk and 120 s of waiting per file. A read fails only once that is exceeded, with the original error." Name the request scope (file chunks only) and the client scope (owned operations, which is the worker).
- **Docstrings:** the `connection_engine` module docstring and `_client_class`'s list of mixins.
- **`tgdata/smoke_tests/README.md`:** an entry for test_51.

### Output

Criterion 9.

### Safe in nature
True.

### Peripheral concepts
worker protocol documentation, smoke-test index

### Hardness Lvl
1

---

## Step 6 — verify

### Proposed changes

Run test_51, test_49, test_37, test_38, test_14, test_31, test_39 and test_40. Then run the 36 offline suites one after another (because of #72). Record per-suite results, fixes and observations in `verify.md`.

### Output

Criterion 10.

### Safe in nature
True.

### Peripheral concepts
offline suite runner

### Hardness Lvl
1

---

## Step 7 — live check (gated: execution blocker, maintainer's go)

### Proposed changes

Write `live_check.md`, a brief and the exact command, for the session that operates the affected accounts. On this branch's code, it runs one worker `read_batch` with `download_media: true`:
- `after_id` just before a failing video;
- `limit` covering the video's album;
- the saved position untouched.

Run it on the account that saw 503 timeouts and, if possible, on the one that saw flood waits.

**Record:** `ok`, the full `error`, `partial_result.next_after_id`, the files written with their sizes, and the elapsed time. Results go into `live_check.md`, either way:
- **completes** means #79 unsticks the groups;
- **fails after tolerance** means #81 is needed for these files, and the record says which bound was hit.

### Output

Criterion 8: a recorded live result.

### Safe in nature
True for the code. It runs on a real account, which is why it is gated.

### Peripheral concepts
worker CLI, read budget, the affected accounts' configs (never in the repo)

### Hardness Lvl
2
