---
model: claude-opus-5-5[1m]
effort: unknown
---

# PR critic — PR #93 (issue #82), CONTRIBUTING §7.2

**Gate: PASS** — no High, no Medium. Six Lows are recorded and consciously left (§7.3).

**Subject:** the implemented diff of PR #93 (`origin/dev..feat/82-worker-download-diagnostics-pr`), in three commits:
- `3020cdc`: the source;
- `c61378b`: the docs;
- `e166bfb`: the tests.

It was read together with `plan.md` revision 2 and judged against tgdata at `784ff5c` with the diff applied, on Telethon 1.45.0. The review ran in-session (§7.5), after the merge check.

## Verdict: IMPLEMENT AS WRITTEN

For a diff, this means: merge as it stands.

Falsifier: a request whose health evidence is noted twice or not at all; a non-connection error that gains `failed_at`; or a log line that can carry free text.
Affordable now: yes — and already run, so this is not a REORDER.
- **Exactly-once evidence** is shown by test_53 groups 1–2 (one frame for a file flood wait, one for a history flood wait) and test_33's 62 owned-health contracts, unchanged.
- **The tag's scope** is shown by groups 6–8.
- **The schema's guard** is shown by group 10.
- **This pass checked the remaining path:** the only local writes Telethon makes inside `_call` are session saves. `StoredSession.save` never raises (`session_store.py:172-175`), and SQLite sessions raise `sqlite3` errors, which are not `OSError`s. So no local storage failure can be tagged as a connection failure.

## High-level summary

The diff does what `plan.md` revision 2 says, with the four deviations the merge check names. Read fresh, it is sound:
- **One seam.** `_RequestSeam` sits ahead of every `_call` overrider that wraps the sender. It adds no `await` before Telethon's enqueue, so request order, budget admission and join admission are unchanged. Every health and diagnostics call in it is exception-safe.
- **Owned evidence** is limited to requests that bypassed `__call__`, on owned clients only, so legacy `TgData` health and the pool are untouched.
- **The failure tag** names only connection-ending families, and `describe_error` reports it nested, validating every value.
- **The log** cannot write a free-text value, by construction. It is silent unless configured, and a broken log changes nothing.
- **All 39 offline suites pass.**

The six Lows concern log fidelity (an unusual Telegram error name drops its line; lines can trail `job_end`), file permissions, refused frames, and two test-coverage gaps the merge check already names.

## Premise Inventory

### 1. Each request is noted once
- **The premise:** request identity through `__call__` → `_call` separates already-noted requests from those that bypassed `__call__`.
- **Coverage:** covering. The probe (P1) and test_53 groups 1–2 ran the real stack.

### 2. A drop's exception reaches the worker as the tagged object
- **Coverage:** covering for the seam-to-worker half (groups 6, 7 and 7b, through real reads). The SDK half is documentary: `_disconnect` sets that same object on the future (`mtprotosender.py:343-345`).

### 3. Telethon reaches another data centre for a photo through `FILE_MIGRATE`
- **Coverage:** covering, through Telethon's real download iterator in group 7. It is read from `downloads.py`: `_download_photo` passes no `dc_id`, and `_request` borrows a sender on `FileMigrateError`.

### 4. Background tasks inherit the job's log context
- **Coverage:** not tested. This is standard-library behaviour, and it affects only post-job handshake lines (Low 2).

No premise has an affordable test left unrun.

## Restart Check

| Observed failure | Mechanism | Code that addresses it |
|---|---|---|
| A file flood wait produces no health frame | File chunks bypass `__call__` | `_RequestSeam`'s owned evidence. test_53 group 1: one `waiting` frame, marked or failing |
| A hang leaves no trace | `logging.disable(CRITICAL)` | `tgdata.diagnostics` plus the worker switch. test_53 groups 9–10 |
| A drop is reported as a type only | `describe_error` kept `category` and `type` only | `failed_at`. Groups 6–7b |
| Download connections retry silently | Telethon's defaults for exported senders | `proxy_handshake` lines (proxied accounts), and `failed_at.connection`. The direct-account boundary is documented |

## Inherited Lessons

None.

---

## Low findings — recorded and consciously left

### Low 1 — a Telegram error name that is not a token drops its whole `request` line
**Risk.** The `request` line's `outcome` for an RPC error is `health.telegram_error_name(error)`. For an error class Telethon does not name, that is Telegram's raw `message`. A message with spaces or other non-token characters fails the schema's token rule, so the whole line is dropped and counted only in `DiagnosticsLog.dropped`, which nothing reports. Telegram's error names are upper-case tokens in practice, so the loss is theoretical. The guard errs toward dropping, never toward writing free text.

**Severity:** Low. **Action:** none. A future refinement could write `outcome: "rpc_error"` instead of dropping the line.

### Low 2 — lines can trail `job_end`
**Risk.** A download connection's reconnect handshakes run in tasks Telethon creates, and those tasks inherit the job's log context. A `proxy_handshake` line can therefore appear after that job's `job_end`, still carrying that job's `job`. Each worker job's client is disconnected at the end of the job, which bounds this to the disconnect window. The docs do not mention it.

**Severity:** Low. **Action:** none. Correlation by `job` stays correct.

### Low 3 — the log is created with the process's umask
**Risk.** The file is typically world-readable. It holds account IDs, message IDs, request names and timings: no credentials or content.

**Severity:** Low. **Action:** none. The operator chooses the directory, next to their manifest.

### Low 4 — refused frames produce no log lines
**Risk.** A frame the decoder refuses (bad JSON, an unknown operation, a stale ID) never reaches `Worker.execute`, so it gets no `job_start` / `job_end` lines. Its protocol frame is the record.

**Severity:** Low. **Action:** none.

### Low 5 — the sensitive-data test seeds only some secrets
**Risk.** test_53 group 9 seeds the fixture's config secret and paths, and checks for IPs. Message text and file references are excluded structurally (group 10's guard), not seeded into a media read. This is named in the merge check.

**Severity:** Low. **Action:** none.

### Low 6 — the local-error check is direct
**Risk.** test_53 group 8 checks `describe_error(RuntimeError(...))`, not a mid-read `ReadBudgetExceeded`. The tag rule is class-based, and tgdata's local errors are `RuntimeError` / `ValueError`. This is named in the merge check.

**Severity:** Low. **Action:** none.

### Carried forward from `critic.md`
- **Low 2:** the release notes must flag two changes callers will see:
  - marked flood waits now produce health frames;
  - the error record gains `failed_at`.
- **Low 5:** one error object can be shared by several in-flight requests. Reads are serial.
