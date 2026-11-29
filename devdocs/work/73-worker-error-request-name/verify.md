# Verify — issue #73

Run on 2026-11-29, worktree at `ee7677a`, Telethon 1.45.0, Python 3.11, sockets blocked by each
suite. The 36 offline suites ran one after another (not concurrently, because of #72).

## Changed suites first

- `test_37_worker`: **37/37** (33 before, plus 4 new groups)
- `test_49_worker_media`: **17/17** (16 before, plus 1)
- `test_38_worker_process`: **25/25** (unchanged; it checks error keys individually, so the
  additive key is safe)

## Full offline suite — 36 of 36 pass

```
test_12_proxy exit=0 13s | Passed: 7/7
test_13_device_identity exit=0 1s | Passed: 6/6
test_14_flood_threshold exit=0 10s | Passed: 11/11
test_15_login_checks exit=0 3s | Passed: 11/11
test_16_health_events exit=0 9s | Passed: 21/21
test_17_session_store exit=0 1s | Passed: 12/12
test_18_read_budget exit=0 4s | Passed: 28/28
test_19_message_batches exit=0 1s | Passed: 33/33
test_22_daily_continuation exit=0 2s | Passed: 25/25
test_23_fixed_windows exit=0 2s | Passed: 22/22
test_24_backfill_state exit=0 2s | Passed: 23/23
test_25_backfill_delivery exit=0 3s | Passed: 41/41
test_26_backfill_completion exit=0 4s | Passed: 16/16
test_27_backfill_pacing exit=0 3s | Passed: 32/32
test_28_backfill_controls exit=0 2s | Passed: 32/32
test_29_backfill_public exit=0 7s | Passed: 23/23
test_30_backfill_integration exit=0 9s | Passed: 15/15
test_31_account_pool exit=0 5s | Passed: 46/46
test_32_account_operation exit=0 1s | Passed: 28/28
test_33_owned_health exit=0 1s | Passed: 62/62
test_34_group_access exit=0 1s | 49 passed; 0 failed
test_35_join_budget exit=0 3s | OK
test_36_group_join exit=0 8s | 44 passed; 0 failed
test_37_worker exit=0 2s | Passed: 37/37
test_38_worker_process exit=0 42s | Passed: 25/25
test_39_pool_lifecycle exit=0 3s | Passed: 48/48
test_40_pool_outcomes exit=0 4s | Passed: 25/25
test_41_stepwise_login exit=0 4s | Passed: 23/23
test_42_album_assembly exit=0 6s | OK
test_43_photo_trails exit=0 4s | OK
test_44_batch_heartbeat exit=0 2s | OK
test_45_group_profile exit=0 1s | 38 passed; 0 failed
test_46_group_activity exit=0 1s | 35 passed; 0 failed
test_48_terminal_login exit=0 87s | 26 passed; 0 failed
test_49_worker_media exit=0 5s | Passed: 17/17
test_50_websocket_transport exit=0 5s | 71/71 checks passed
```

## Fixes made during implementation

Both fixes were to how the new tests construct their errors. Neither touches the product code,
and neither changes what any test expects.

1. **A hang on a cyclic request.** The first run hung in `test_rpc_error_names_its_request`.
   - Telethon's `RPCError` constructors format their message with `_fmt_request(self.request)`,
     which walks `.query` with no bound. Constructing `FloodWaitError(request=<self-referencing envelope>)`
     therefore never returns.
   - The test has no `await`, so `wait_for(…, 30)` could not interrupt it.
   - Fix: the omitted-request cases attach the request after construction, which is the state the
     guard is there for.
   - This cannot happen in production: Telethon builds every error around the request it sent,
     and that is never cyclic.
2. **A faulty-attribute test tripped too early.** The constructor also reads `.request`, so the
   deliberately raising property fired inside `__init__` and escaped as `CancelledError`, past the
   runner's `except Exception`.
   - Fix: the property raises only once armed, after construction.

## Deviation from the plan

`docs/worker.md`'s example result also gains `"name":"FLOOD_WAIT_X"`, so the example matches the
record the worker actually emits (the old example omitted `name`). It is one string in the step 4
edit.

## Observation, not acted on

`test_37`'s fixture `Wire.send` binds a scripted error to the **unwrapped** request
(`response.request = request` after its `while hasattr(request, 'query')` loop). Its comment says
"the SDK wire decoder binds errors to their actual request", but the real sender binds the
wrapped object it was given (`test_real_sender_attaches_the_sent_request`). The new worker-level
tests bind the wrapped object before `Wire.send` runs, so they are unaffected. The existing tests
do not depend on the difference.
