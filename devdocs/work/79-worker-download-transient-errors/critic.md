---
model: claude-opus-5-5[1m]
effort: unknown
---

# Critic — plan.md for issue #79

**Verdict: REORDER — TEST BEFORE BUILD**

Falsifier: on the affected accounts, one of the failing videos still does not complete when file chunks are given generous tolerance. Then tolerance does not address the stuck groups at all.
Affordable now: yes, with the maintainer's go — about an hour to turn `prototype_probe.py` into a measuring probe, then about 15 minutes per account, and a few messages of read budget.

```
Experiment: a measuring probe in the real composition — tgdata 0.1.6's owned-operation read path
            (Worker / TgData._account_health_operation → BatchEngine → Telethon 1.45.0 → Telegram),
            on each affected account, reading one failing video's message
            (after_id just before it, limit through its album), with a prototype tolerance that is
            GENEROUS and RECORDING:
            - waits ≤ 60 s;
            - up to 6 consecutive failures per chunk;
            - a hard stop at 10 minutes per file.
            For every GetFileRequest chunk it records: offset, outcome (ok / FLOOD_WAIT s / 503 /
            other), and the attempt's duration. It also records total elapsed time, and whether the
            file completed at its declared size. It does not move the saved position, and runs with
            the account's normal reader stopped.
Cost:       ~1 h to adapt the prototype; the maintainer's go; ~15 min per account; read budget of
            a few messages; one file download each.
Must precede: step 1 — the bounds are constants there, and step 3's bound tests encode them.
Disqualifying result: on every account tried, the video does not complete — some chunk keeps
            failing at the same offset until the probe's limits run out. Tolerance then does not
            address the observed failure, which lives where #81 (skip) and #80 (deadline) act:
            DO NOT IMPLEMENT — WRONG LAYER for #79 as the fix for the stuck groups.
Passing result: the video completes on at least one affected account. The record gives the real
            pattern — the longest single wait, waits per file, the most consecutive failures on
            one chunk, how long a 503 takes to arrive, and the total added time. The plan proceeds
            with its bounds set from those numbers, and with Risk 1's time budget folded in.
```

Result: FAIL — the file that blocks each stuck read never completes, on either affected account, with tolerance on. 2026-11-29, two rounds on both accounts (five runs).
- **The failing files are photos, not the videos the experiment named.** The videos completed in both rounds without a single wait or server error, so tolerance never acted on them, and their completion says nothing about it.
- **The blocking photos never returned a byte.**
  - On the TCP account, each one got 7 consecutive flood waits of 3–9 s at offset 0, each waited out in full, until the probe's chunk cap.
  - On the WebSocket account, the same photo got 14 consecutive 503 `Timeout`s, each arriving after about 7.3 s, over about 137 s, in both rounds.
- **It is the file, not the account, the connection or pacing:**
  - the same photo fails on both accounts, over both transports;
  - on the WebSocket account it failed two seconds after three neighbouring photos on the same data centre downloaded on the same connection;
  - routing downloads through the alternative `-1` web hostnames changed nothing.
- **Time does not clear it.** The flood-wait runs stopped at the count cap (about 40 s), not the 10-minute budget. But reads from those positions had already failed on flood waits 42 times between 2026-10-31 and 2026-11-28, cycles hours or days apart.

So: DO NOT IMPLEMENT — WRONG LAYER, as the disqualifying result defines. The stuck reads belong to #81 (skip with a marker), and the 14-minute hang belongs to #80 (deadline).

On the count: 14 timeouts against a cap of 6 is not a miscount. Telethon's download iterator retries a timeout once itself, which calls `_call` again, and the probe's per-call counter restarts. The 7th-to-8th gap is a second shorter than the others: that second is Telethon's own `TIMED_OUT_SLEEP`. This is the layering Risk 1 predicted.

## High level summary

The plan's mechanism is sound, and the offline prototype proves it in the real code composition:
- a scope around each download;
- a `_call` mixin limited to `GetFileRequest` on owned operations;
- a per-chunk count;
- the original error re-raised when tolerance runs out.

What the plan does not know is whether Telegram will let the failing files through, and on what terms. That decides both whether #79 is the fix at all and what its numbers must be. Telethon downloads files up to 100 MB in 128 KB parts, so a 9.87 MB video is **79 chunk requests**, not the ~20 the issue and desc say. At that size the plan's bounds are decisive. A probe of the bound arithmetic shows:
- **Waits:** a 6 s wait on every second chunk already exceeds the 120 s per-file cap, and the file fails.
- **Server errors:** they are bounded per chunk but not in time. Two 503s per chunk, each answered in 5 s, add about 24 minutes to one file; at 30 s per answer, about 90 minutes.

So the plan could turn today's fast failure (228 s) into the caller killing the worker at 14 minutes with nothing kept: the worst outcome #78 describes.

Hence REORDER: measure the real pattern first (the experiment), then build with bounds that bound time.

**Findings:**
1. **High:** the bounds do not bound time.
2. **Medium:** the planned test patching would leak into other code in the same process.
3. **Low:** longer reads meet more cuts on the WebSocket transport.
4. **Low:** the chunk count in the issue and desc is wrong.

**Declared execution blocker, carried unchanged:** step 7's live check, which needs the maintainer's go and the session that operates the accounts. The experiment above needs the same go. It is a different run (a measuring prototype, before building), and step 7 still confirms the built code afterwards.

## Premise Inventory

Ranked by waste if false.

### P1 — With tolerance, the failing videos complete (behavioural: Telegram)
- **First dependent step:** 1.
- **Waste if false:** steps 1–6 and a release built as "the fix" while both groups stay stuck. #79 is P1 ahead of #81 on this premise alone.
- **Test scheduled at:** step 7, after the build.
- **Cheapest earlier test:** the experiment above. About an hour plus the maintainer's go: affordable.
- **Coverage:** none. `prototype_probe.py` is **non-covering** for this: it scripts Telegram's answers ("one wait, then success"), and it is exactly the answer pattern that is unknown.

### P2 — 30 s, 3 consecutive failures and 120 s per file fit the real pattern (behavioural)
- **First dependent step:** 1 (the constants); step 3 encodes them in tests.
- **Waste if false:** reworked constants and bound tests. Worse, shipping bounds that refuse the real pattern, which makes P1 false in practice. The arithmetic probe shows how sensitive this is: a 6 s wait on every second chunk breaks the 120 s cap on a 79-chunk file.
- **Test scheduled at:** step 7.
- **Cheapest earlier test:** the same experiment.
- **Coverage:** none.

### P3 — The scope can be held to file chunks in owned operations (documentary)
- **First dependent step:** 2. **Waste if false:** steps 2–3.
- **Test scheduled at:** step 3 (cases 7–9).
- **Cheapest earlier test:** already run. The prototype's `_call` saw `GetFileRequest` only inside the scope. The marker exists only on owned operations: `connection_engine.py:735` is its only setter, and pool sources never set it.
- **Coverage:** covering for tgdata and Telethon code, since it runs the real `_call` and download iterator.

### P4 — Retrying at `_call` resumes the chunk and the bytes stay intact (documentary)
- **First dependent step:** 1.
- **Test scheduled at:** step 3.
- **Cheapest earlier test:** already run. SHA-256 matched after a tolerated wait and after a tolerated 503.
- **Coverage:** covering.

**Rule applied:** P1 and P2 each have an affordable earlier test, scheduled after their first dependent step. So the verdict is REORDER. One experiment settles both.

## Restart Check

### Row 1 — two groups stuck on file downloads, every read, for weeks
- **Established mechanism:** the strict client raises on the first temporary answer for any chunk (`telethon/client/users.py:104-123`, `downloads.py:96-110`). This is shown by reading and by the prototype. Separately, the consumer discards `partial_result` (reported by the consumer), so every read starts over.
- **Design element that addresses it:** steps 1–2 address the first. The second is consumer-side and out of scope; it is noted, not missing.

### Row 2 — 3–9 s `FLOOD_WAIT_X` on the TCP account
- **Established mechanism:** `flood_sleep_threshold=0` raises at once. Whether waiting lets the file finish is **not established**.
- **Design element that addresses it:** step 1's wait tolerance — conditional on the experiment.

### Row 3 — 503 `Timeout` on `upload.GetFileRequest` after 228 s and 530 s (WebSocket account)
- **Established mechanism:** the error type and request, from the record. Why Telegram times out, and how long each 503 takes to come back, are **not established**.
- **Design element that addresses it:** step 1's server-error retries. Unbounded in time; see Risk 1.

### Row 4 — a read that hung 14 minutes with no frame
- **Established mechanism:** **not established**: no log, no frame.
- **Design element that addresses it:** **none**, by declared scope (#80, #82). Risk 1 shows the plan as written could *create* this outcome from Row 3's pattern.

Most rows have a design element, so this is not WRONG LAYER; the experiment can still make it so.

## Inherited Lessons

desc.md carries none.

---

## Risk 1 — the bounds do not bound time

**Risk**

The plan lets a file download survive Telegram's temporary answers: short "please wait" answers are waited out, and server timeouts are retried. It limits this per file and per piece of the file. But only the *waiting* is capped for the whole file. Retries after server timeouts are limited per piece, never for the whole file, and never in time. A video of about 10 MB is downloaded in roughly 80 pieces. If Telegram times out on each piece once or twice, the download can take tens of minutes to an hour more than it does now. The calling system stops the reader after 14 minutes and keeps nothing.

So on the account that sees timeouts, the change could turn today's failure after about four minutes into the very hang the overall effort exists to remove. Separately, the waiting cap of two minutes may be too small for 80 pieces: a 6-second wait on every second piece already exceeds it.

`plan.md` step 1: `_FileScope.admit` refuses when `waited + delay > FILE_WAIT_CAP`, but a server error is admitted with `delay = 0` against that cap. The only limit on server errors is `CHUNK_FAILURES` per offset, and it resets on every successful chunk. Server-side time per tolerated error is the 503's own arrival time, plus Telethon's `await asyncio.sleep(2)` in `_call` (`users.py:95-104`), plus `SERVER_PAUSE`; Telethon's iterator adds `TIMED_OUT_SLEEP = 1` and one more attempt (`downloads.py:28`, `:96-110`). Files ≤ 100 MB download in 128 KB parts (`telethon/utils.py:1355-1361`), so 9.87 MB is 79 chunks.

Arithmetic probe (`bounds_probe.py` in this folder, applying the plan's rules to a 79-chunk file):

```
one 6 s wait on every 4th chunk      completed=True  waited=  120s  server-time=    0s
one 6 s wait on every 2nd chunk      completed=False waited=  120s  server-time=    0s
one 503 on every chunk (rtt 0 s)     completed=True  waited=    0s  server-time=  316s
two 503s per chunk, 503 takes  5 s   completed=True  waited=    0s  server-time= 1422s (= 24 min)
two 503s per chunk, 503 takes 30 s   completed=True  waited=    0s  server-time= 5372s (= 90 min)
```

**Severity** — High

**Category** — Pacing / Correctness of bounds

**Impact**
- On the WebSocket account, reads may run until the caller's 14-minute kill: nothing kept, other reads blocked.
- On either account, the waiting cap may refuse a file that would have completed.

**NoobEng** — Per-attempt and per-item counters don't bound wall-clock time when each attempt has unbounded latency. Bound the thing you care about, here elapsed time, directly.

**Affected areas** — `tgdata/download_tolerance.py` (step 1), the worker's read latency, the caller's timeout.

#### Mitigation — Quick
Count `SERVER_PAUSE` (and Telethon's 2 s) toward `FILE_WAIT_CAP`.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —

#### Mitigation — Robust
Give each file **one tolerance budget in elapsed time**: a monotonic clock started at the file's first tolerated failure. Tolerance stops when elapsed time would exceed the budget. That covers waits, pauses, Telethon's own sleeps and Telegram's response time alike.
- Keep the per-chunk consecutive limit, and add a cap on tolerated server errors per file.
- Set the numbers (time budget, wait bound, per-chunk limit, server-error cap) from the experiment's record, with the time budget well under the caller's read limit.
- Document all four.

**Why this is robust:** it bounds what actually matters — how long one file can extend a read — whatever mix of answers Telegram gives, in the same module and scope object the plan already adds.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* A class does exist: every wait or retry inside a read that no total time bounds, such as the dialog-sync and discovery retries, is bounded at once by a read deadline. But that deadline is #80, its own protocol-level issue. This budget closes the instance in the module and scope object the plan already adds, a few lines, so it has the best reach for its extent. It also survives #80, because it still bounds a single file inside a longer read.
*For future:* —

#### Mitigation — Long-term
A read-level deadline that bounds every read, whatever happens inside it, and returns the completed part (#80). Then no per-mechanism budget has to be exactly right for the caller to get an answer in time.
**Why this is long term effective:** one bound for every source of delay — downloads, waits, stalls, dead connections — present and future.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* Already filed as #80. Ship this plan's per-file time budget now; #80 then bounds the whole read. They complement each other, and neither replaces the other.

---

## Risk 2 — the planned test patching leaks into other code in the same process

**Risk**

To test waiting without really waiting, the plan makes sleeps instant and fakes the clock. But the sleep function it would patch is shared by everything in the test process. That includes the test harness's own fake network code, which uses short real sleeps to order its steps. Patching it globally would quietly change how unrelated parts of the existing tests behave. Tests could then pass or fail for reasons that have nothing to do with the change.

Faking the clock also changes *where* a retry is decided. With a real clock, a retry after a wait reaches the network. With a frozen clock, the library refuses the retry locally, before sending. So without care, the tests would measure something other than what happens in production.

`plan.md` step 3 patches "Telethon's `asyncio.sleep` in `telethon.client.users`". That module's `asyncio` is the package module, so patching `asyncio.sleep` there patches it process-wide; `prototype_probe.py` did exactly that. The fixtures the suites use call `asyncio.sleep` themselves (`test_32_account_operation.py`: 6 uses, `test_37_worker.py`: 2, `test_49_worker_media.py`: 1). Step 4 extends this to `test_49`'s runner.

Separately, Telethon's `_flood_waited_requests` pre-check (`users.py:40-57`) raises a stored wait locally when `round(due - time.time()) > 3`. With instant sleeps and a real clock, every tolerated retry becomes a local early raise that never reaches the fake sender. So step 3's "the same chunk retried" would not be observed.

**Severity** — Medium

**Category** — Test design

**Impact**
- Existing worker and media tests change meaning silently.
- New tests can pass without the retry ever reaching the sender.

**NoobEng** — Patch the narrowest name the code under test looks up, not the shared library function. A frozen clock also changes control flow wherever code compares timestamps.

**Affected areas** — `test_51` (new), `test_49`, the fixtures in `test_32`/`test_37`.

#### Mitigation — Quick
Patch only tgdata's own tolerance sleep, and leave Telethon's sleeps and clock real. That costs ~3 s per tolerated server error in tests.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* —

#### Mitigation — Robust
One small shared test helper, defined in `test_51` and imported by `test_49`, that:
- rebinds only the names Telethon's download path looks up — `telethon.client.users.asyncio`, `telethon.client.users.time` and `telethon.client.downloads.asyncio` — to forwarding proxies whose `sleep` is instant and recorded, plus a fake clock that those sleeps advance;
- patches tgdata's tolerance sleep at its own module;
- has each test assert that the retries reached the sender (attempt counts at the fake sender) and that no real sleep longer than zero ran.

**Why this is robust:** it patches exactly the code under test, keeps the fixtures' own timing real, and makes the clock-dependent pre-check behave as it does in production.
- [x] selected   - [x] elegant   - [ ] last_resort

**Note**
*Why chosen:* The instances are test_51 and test_49, both files this plan already touches. test_14 deliberately exercises Telethon's real short sleeps, so one shared fixture would need special cases for it (gate 2 fails). The helper in test_51, imported by test_49, closes the leak and the frozen-clock blind spot where they occur.
*For future:* —

#### Mitigation — Long-term
A shared offline Telethon-clock fixture in `tgdata/smoke_tests`, used by every suite that scripts waits: 14, 49, 51 and the pool suites.
**Why this is long term effective:** every suite that tests waiting does it the same, isolated way.
- [ ] selected   - [ ] elegant   - [ ] last_resort

**Note**
*Why chosen:* —
*For future:* Worth doing if more suites start scripting waits (the pool suites under #80 or #81). Move test_51's helper into a shared module then; the robust helper survives unchanged.

---

## Risk 3 — longer reads meet more connection cuts on the WebSocket transport (Low)

**Risk**

On the account that uses Telegram's WebSocket endpoint, connections are cut every few minutes, and the strict client does not reconnect. Tolerance makes reads longer, so more of them will be cut. A cut ends the read with a connection error, which this change deliberately does not tolerate. On that account, tolerance may turn some timeout failures into connection failures, rather than successes.

`_account_operation` uses `auto_reconnect=False` (`connection_engine.py:707-709`). The 0.1.5 live check observed cuts at about 4 minutes. The plan's scope excludes `ConnectionError` (desc, Scope Boundaries). The experiment should record any `ConnectionError` and when it happened, on that account.

**Severity** — Low (in scope only as something to measure; handled by #80 and the consumer keeping `partial_result`)

**Category** — Transport interaction

**Impact** — On the WebSocket account, #79 alone may not unstick the group.

**NoobEng** — Making work longer on a connection with a known lifetime raises the chance of hitting that lifetime.

**Affected areas** — the WebSocket-transport account's reads.

---

## Risk 4 — the chunk count in the issue and desc is wrong (Low)

**Risk**

The issue and the description say a 10 MB video is "about 20" chunk requests. The library actually uses 128 KB pieces for files up to 100 MB, so it is about 80. The bounds were reasoned from the smaller number.

`telethon/utils.py:1355-1361` (`get_appropriated_part_size`) returns 128 KB for files ≤ 100 MB; `client/downloads.py` uses it as the request size. Correct it in desc.md and in the issue comment, and reason the bounds from about 80 (Risk 1).

**Severity** — Low

**Category** — Documentation

**Impact** — Bounds reasoned from the wrong number (Risk 1).

**NoobEng** — Check the library's chunk size before reasoning about per-chunk budgets.

**Affected areas** — `desc.md`, issue #79's text.
