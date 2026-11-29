> Session warmed at `0a4ec56` (2026-11-29) — carried from #67/#73 earlier in this session (/arch-small-summary + /arch-intro at `784d851`); for this change re-read in full at `0a4ec56`: batch_engine.py, connection_engine.py's client composition and strict options, budget_client.py's and batch_heartbeat.py's _call overrides, pool_source.py's client options, health.py's sleep capture, Telethon 1.45.0's _call and download iterator. No archaeology refresh run.

# Worker file downloads: wait out short flood waits and retry server timeouts — issue #79

Part of #78.

## Problem Statement

A worker `read_batch` with `download_media: true` runs as an owned account operation, on a strict client (`connection_engine._account_operation`): `flood_sleep_threshold=0`, `request_retries=0`, `raise_last_call_error=True`. That strictness is deliberate. A wait or an error on a history, resolve or join request reaches the caller at once, and the caller decides about pacing.

For a file download it is fatal by accident. Telethon downloads a file as a series of chunk requests (`upload.GetFileRequest`; a 10 MB video is about 20). Each chunk goes through the client's `_call` (`telethon/client/downloads.py:89`), and under the strict options:
- **A flood wait of any length** raises immediately (`telethon/client/users.py:104-123`).
- **A 503-type server error** (`TimedOutError`, `ServerError`, …) is slept for 2 s and then raised. Telethon's download iterator retries a timeout once more, then gives up (`downloads.py:96-110`).

So a single temporary answer on any chunk of any file ends the whole read. The next read starts from the same position, downloads the same files again, and fails again.

Two groups have been stuck like this for about 4 weeks, on two accounts with different connection setups (#78). One account sees 3–9 s `FLOOD_WAIT_X`; the other sees Telegram's 503 `Timeout` on `upload.GetFileRequest`. A normal Telethon client would have recovered from both: it sleeps waits up to 60 s and retries server errors 5 times.

## User Value Proposition

A worker read no longer dies on a temporary answer in the middle of a file. Short "please wait" answers are waited out, and server timeouts are retried, as long as the file keeps arriving. Stuck groups can then progress without anything being skipped or lost, and with no change to the batch format, the worker protocol, or how the caller treats every other kind of wait.

If tolerance alone does not get the failing files through, that is learned cheaply, here, before the larger skip-with-marker change (#81) is built.

## Success Criteria

All are verifiable offline against Telethon 1.45.0's real `_call` and download iterator, over the existing fake senders and with sleeps patched — except criterion 8.

1. **Short waits on file chunks are waited out.** In an owned account operation, a `FloodWaitError` on an `upload.GetFileRequest` chunk with `seconds` at or under the wait bound is slept and the same chunk retried. The file completes, with the same bytes and hash as an undisturbed download.
2. **Server errors on file chunks are retried.** A 503-type server error on a chunk (`TimedOutError` and Telethon's other server-error classes in `_call`'s retry list) is retried after a short pause, and the file completes.
3. **Progress resets the count.** Tolerance counts consecutive failures of the same chunk. A chunk that succeeds resets the count, so a long file with scattered temporary answers completes.
4. **It is bounded, and the original error still surfaces.** The read fails exactly as today — same error record, `partial_result` and `wait_seconds` — when any of these happens:
   - a wait exceeds the bound;
   - a chunk fails more than the allowed consecutive times;
   - the file's total tolerated waiting exceeds its cap.
5. **Only file chunks.** Every other request in the same owned operation keeps today's behaviour: waits raise at once, and there are no retries. That covers history, resolve, `GetChannels`/`GetUsers`, and the `auth.ExportAuthorization`/`ImportAuthorization` a download triggers for another data centre.
6. **Only owned account operations.** These are unchanged:
   - **`AccountPool`'s owned sources**, whose client code says they never relax their wait/retry policy;
   - **ordinary `TgData` clients**, where Telethon already tolerates;
   - **the stepwise-login client.**

   Their file downloads behave exactly as before.
7. **Waiting behaves.**
   - Waits go through `heartbeat_sleep`, so the batch heartbeat keeps beating.
   - A cancelled or stopping job is not held by a wait: the worker's stop path and cancellation still end a read promptly.
   - The read budget is not charged for retries; file bytes are already outside the allowance.
8. **Live check, gated on the maintainer's go.** On the account where downloads fail, one of the failing videos is downloaded with tolerance on. The result is recorded either way: completes, or fails after tolerance, with the waits and retries seen.
9. **Docs.** `docs/worker.md`'s download-failure section says that short waits and server timeouts on file chunks are tolerated, gives the bounds, and says a read fails only after tolerance runs out.
10. **Suites.**
    - The worker, media, flood-threshold (test_14) and pool suites pass, along with the full offline suite.
    - test_14's invariants hold, including "lookup waits never slept".
    - No test sleeps in real time.

## Scope Boundaries

- **No skipping files.** A file that still fails after tolerance fails the read as today (#81).
- **No read deadline** (#80) and **no health events or logging for downloads** (#82). tgdata's waits stay invisible, as Telethon's own sleeps already are on owned calls.
- **No change for non-file requests**, and none for pool sources, ordinary clients or the login client.
- **No connection-cut handling.** A `ConnectionError` mid-download keeps failing the read as today.
- **No change** to the batch format, the worker protocol, the read budget, or the Telethon pin (exactly 1.45.0).

**[ASSUMPTION] Scope across clients — for the maintainer to correct.**
- **What applies:** the tolerance applies to owned account operations only, identified by the marker `_account_operation` already sets (`client._tgdata_account_operation`), which the budget and join mixins already use. That is the worker's path.
- **What stays strict:** `AccountPool`'s owned sources (`pool_source.py:61-62`) and ordinary clients.
- **Why:** it is the smallest change covering the observed failures, and it leaves the pool's rule intact. The pool could opt in later, under its own issue.

**[ASSUMPTION] Bounds, as starting points the plan may refine:**
- **Wait bound:** 30 s. A wait over 30 s is the account being paced, not a bad chunk, and still raises.
- **Consecutive failures:** at most 3 tolerated failures of the same chunk.
- **Total waiting:** at most 120 s per file.
- **Pause before a server-error retry:** a few seconds.

## Priority Level

**High (P1, confirmed).**
- Two groups fail on every read now.
- This may be the whole fix, and it is the cheapest of #78's four parts: no format, protocol or consumer change.
- Its result tells us how urgent #81 is.

## Known Blockers

### Does tolerance get the failing files through? — CLOSED (no)
**What must be known:** whether the files that block the stuck reads complete when file chunks wait out short flood waits and retry server timeouts.
**Why it blocks planning:** if they don't, this change does not address the failures that motivate it, and the plan's steps have nothing to fix.
**Found by:** /critic-d on plan.md, 2026-11-29 (REORDER — TEST BEFORE BUILD); answered by the experiment the same day.
**Answer:** no. The file that blocks each stuck read is a photo.
- With generous tolerance it never returns a byte: repeated short flood waits on one account, repeated 503 `Timeout`s on the other.
- The same photo fails on both accounts and over both transports.
- Neighbouring files on the same data centre download fine.
- The same reads have failed this way for four weeks.

The failure lives in the file, where #81 (skip with a marker) acts, not in pacing. No observed failure is one that tolerance rescues. Full record: `critic.md`, the `Result:` line.

