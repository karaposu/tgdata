# Merge-check — issue #82 (CONTRIBUTING §7.1)

Read together: `desc.md`, `triage.md`, `plan.md` (revision 2) and `critic.md`, with the diff `784ff5c..HEAD` outside `devdocs/`. The code is in three commits:
- `c1e8db0`: the source;
- `a887ec7`: `docs/` and the README;
- `e2080ef`: the tests and the smoke-test index.

Everything else is under `devdocs/work/82-worker-download-diagnostics/` and does not merge (§7.6).

**Gate: PASS**

## 0. Was the work done warm, and was it weighed? — yes

- **The warming record.** `desc.md`'s first line names `784ff5c`, the branch's base on `dev`; `git merge-base --is-ancestor 784ff5c HEAD` holds. It records warmth by other means:
  - the session that did #87, with its reads of the connection, worker, pool and owned-health modules still in context;
  - for #82, full reads of health, the batch engine, the `_call` mixins, the pool observation buffer, and Telethon 1.45.0's `_call`, download, exported-sender and receive-loop code.

  No archaeology refresh was run, and the record says so.
- **This check's own warmth.** The same session. `origin/dev` is still `784ff5c`.
- **The weight.** `triage.md` says **feature-heavy**, and the issue carries `heavy` and `enhancement`.

## 0b. Did the diff stay inside what triage surfaced? — yes, plus one new module, the new suite and its index

| File | Surfaced in `surfacing.md` |
|---|---|
| `tgdata/connection_engine.py` | yes (#8, #11) |
| `tgdata/batch_engine.py` | yes (#12) |
| `tgdata/worker.py` | yes (#14) |
| `tgdata/worker_engine.py` | yes (#15) |
| `tgdata/worker_protocol.py` | yes (#16) |
| `docs/worker.md`, `README.md` | yes (#20, #21) |
| `tgdata/smoke_tests/test_51_refused_files.py` | yes (#23) |
| `tgdata/diagnostics.py` | **no**: the new module (plan step 4) |
| `tgdata/smoke_tests/test_53_worker_diagnostics.py`, `tgdata/smoke_tests/README.md` | **no**: the new suite and the index (plan step 9) |

None of the unsurfaced files is a seam: the new module imports only the standard library.

The surfaced modules that were meant to stay untouched are untouched:
- `health.py` and `owned_health.py` (the seam reuses their functions);
- `batch_heartbeat.py`, `budget_client.py` and `join_client.py` (they stay inner to the seam);
- `pool_*`, `account_pool.py` and `tgdata.py`.

The weight stays heavy, and it was right: the change crosses the request seam, owned health, the worker protocol and the worker's configuration.

## 1. Does the implementation match the plan? — yes; four deviations, all named

- **Step 1.** `_VIA_CALL` (`connection_engine.py:114`); `_AnswerEvidence.__call__` sets and resets it around its call (`:134`).
- **Step 2.** `_RequestSeam` (`:169`) sits third in `_client_class` (`:239`), ahead of every `_call` overrider that wraps the sender.
  - Owned evidence is noted only for requests that bypassed `__call__`, and only on clients carrying `_tgdata_account_operation`.
  - `_AnswerEvidence`'s docstring is updated (Low 6).
- **Step 3.**
  - `_CONNECTION_ENDED` (`:153`): `OSError`, `EOFError`, `BufferError` and Telethon's `AuthKeyNotFound`, `SecurityError`, `InvalidChecksumError` and `TypeNotFoundError` (Risk 1).
  - `_where` (`:159`) gives the request name, the data-centre number, and `main` or `download`; the innermost tag wins.
  - `describe_error` reports the tag as a nested `failed_at` on `operation_error` only (`worker_protocol.py:316`, Risk 2).
- **Step 4.** `tgdata/diagnostics.py`:
  - `SCHEMA`, the token rule, `DiagnosticsLog` (failure-safe, line-buffered);
  - `emit`, `job_scope`, `active`.
- **Step 5.**
  - `request` lines from the seam;
  - `connect` lines (`connection_engine.py:426-431`) and `proxy_handshake` lines (`:389`, `:393`);
  - `file` lines (`batch_engine.py:296-307`).
- **Step 6.**
  - The manifest key `diagnostics_log` (`worker.py:53`, `:76-80`: its directory must exist, and it must not be a directory).
  - The `serve` and `Worker` argument.
  - The log opens at construction; a failure is `invalid_config`, field `diagnostics_log`.
  - `job_start` and `job_end` inside `job_scope` (`worker_engine.py:278-296`), with `job_end` guarded so it can never replace a result.
  - The log closes in `Worker.close` (`:326`).
  - `_FIELDS` gains `diagnostics_log`.
- **Step 7.** `docs/worker.md`:
  - "File requests produce health frames too";
  - the marked-refusal change in "Files Telegram refuses";
  - `failed_at`, its families, and the kept rule for the top-level `request`;
  - a new "Diagnostics log (opt-in)" section with the exact schema, what is never written, failures, and boundaries (Lows 1, 3, 4).

  README: one paragraph.
- **Step 8.** test_51's two file flood-wait cases expect their frames.
- **Step 9.** test_53, eleven groups. **Step 10:** see below.

**Deviations:**
1. **Test 7 routes the photo through `FILE_MIGRATE_4`** (`e2080ef`, recorded in its commit message, and corrected in plan step 9 in this commit). Telethon 1.45.0 requests a photo on the main connection and borrows a download connection only after Telegram's migrate answer; it ignores the photo's `dc_id`. The test now follows Telegram's real routing.
2. **The seam catches `Exception`, not `BaseException`.** The plan's sketch had `except BaseException` and said non-`Exception`s are never tagged. The code reaches the same tagging with `except Exception`. As a consequence, a cancelled request writes no `request` line, and cancellation is not reported to the log as an outcome. `job_end` is skipped on cancellation too, since the job raises.
3. **No separate flood-storm test.** Plan step 9 item 5's "a flood of refusals stays within `MAX_HEALTH_EVENTS`" is not a test_53 case. The bound is the worker collector's, unchanged and already pinned by test_37 (`:581`, `:627`, `:666`). The new frames go through the same collector.
4. **The local-error check is direct.** Plan step 9 item 8's "a mid-read `ReadBudgetExceeded`" is checked as `describe_error(RuntimeError(...))` carrying no `failed_at`, rather than through a mid-read budget refusal. The tag rule is class-based, and every tgdata local error is a `RuntimeError` or `ValueError`, verified in planning.

**On criterion 9 (no sensitive data).** The process test checks the fixture's secret, its root path (which contains the session file) and that no IP appears. Message text and file references are excluded by construction: no call site passes them, and the schema test (test_53 group 10) shows that any free-text value drops the line. That is a structural guarantee plus a test of the guard, not a test that seeds every kind of secret into a media read.

## 2. Does the plan still make sense against what the code turned out to be? — yes, with one statement corrected in this commit

The seam design held as planned:
- the probe's premises P1–P4;
- the real stack's results: one frame for a file flood wait, marked or failing; none for a timeout; `failed_at` for a drop and for a transport flood.

Plan step 9 item 7 described the download-connection route wrongly: Telethon ignores a photo's `dc_id`. It now describes the `FILE_MIGRATE` route. Nothing else in the plan describes something the code does not do.

## 3. Did the critic's findings actually get answered? — yes

- **Risk 1 (Medium), robust: the tag missed Telethon's own connection-ending classes.**
  - `_CONNECTION_ENDED` (`connection_engine.py:153`) covers every family.
  - test_53 group 7b tags each class through a real read, and its canary pins their bases.
- **Risk 2 (Medium), robust: a top-level `request` would break #73's rule.**
  - The location is the nested `failed_at` (`worker_protocol.py:316`).
  - test_53 groups 6–8 assert it, including no top-level `request` on a drop.
  - `docs/worker.md` keeps the sentence that `request` appears only on `telegram_error`.
  - `desc.md` criterion 11 was revised in the fold, and #82 has a comment saying so.
- **The Lows:**
  - **Low 1:** an account verdict on a download connection; a docs sentence.
  - **Low 3:** keep the log on local disk; docs.
  - **Low 4:** `connect` lines per client connect for accounts without a proxy; docs, plus `desc.md` criterion 8's wording.
  - **Low 6:** the docstring.
  - **Low 2** is left for the release notes: per-file floods become `waiting` frames that a relay may count.
  - **Low 5** is left as recorded: one error object shared by several in-flight requests; reads are serial.

## 4. Is the issue's status block complete and honest? — yes, up to this step

| Step | Commit |
|---|---|
| T | `9ce6e67` |
| 0 | "not needed", with the reason |
| 1 | `a3b8d90` |
| 2 | `efe994c` |
| 3 | `40b6a19` |
| 4 | `abc01b1` |
| 5 | `c1e8db0`, `a887ec7`, `e2080ef` |

Each exists on the branch. Step 6 is ticked once this file is committed and the PR is open. Step 7 follows the PR.

## Verification

On the final tree (`e2080ef`), Python 3.11, Telethon 1.45.0:
- **All 39 numbered offline suites pass:** test_12–19, test_22–46, test_48–53.

  | Suite | Result |
  |---|---|
  | test_16 | 21/21 |
  | test_33 | 62/62 |
  | test_37 | 37/37 |
  | test_38 | 25/25 |
  | test_49 | 17/17 |
  | test_50 | 73/73 |
  | test_51 | 14/14, with its two planned expectation changes |
  | test_52 | 13/13 |
  | new test_53 | 11/11 |
- **The real client stack** shows:
  - one `waiting` frame for a file flood wait, marked or failing;
  - none for a marked 503 `Timeout`;
  - `failed_at {request: upload.GetFileRequest, dc_id: 2, connection: main}` for a drop and for a transport-level flood.
