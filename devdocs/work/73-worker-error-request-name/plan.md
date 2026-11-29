---
model: claude-opus-5-5[1m]
effort: unknown
---

# Plan — issue #73: the `request` key on worker RPC-error records

**Critic folded:** 2026-11-29 — 2 mitigations (3 steps changed: 2, 3, 4; 0 added; safe-in-nature unchanged). Revision 2.

## What is the task

When a worker job fails with a Telegram RPC error, its failure record
(`worker_protocol.describe_error()`, `category: 'telegram_error'`) does not say which Telegram
request failed, so a repeating failure (a flood wait on every read of one group) cannot be traced
to the history fetch or to a media download. The task adds one key, `request`, holding the
innermost request's namespaced name — the same form the worker's health frames already use. It
changes no behaviour and no other field, so a consumer can see which request failed and decide
what to do about it from evidence.

## Huge Hard Blockers

#### Planning Blockers

None identified. Each premise the steps rest on was checked by reading the code or running a
probe on 2026-11-29, against the worktree at `bea03ea` and Telethon 1.45.0:

- **The worker's requests are wrapped. CLOSED — yes.** A probe hooked the fixture sender under
  the real worker (`Worker.execute` → `TgData._account_health_operation` → the strict client →
  Telethon's real `_call`). Every request reached the sender as
  `InvokeWithoutUpdatesRequest(...)`, `GetHistoryRequest` and each `GetFileRequest` download
  included.
- **`owned_health._request_key` unwraps and names correctly. CLOSED — yes.** Probe results:
  - bare `upload.GetFileRequest` → `upload.GetFileRequest`;
  - wrapped once → the same;
  - `InvokeWithLayer(InitConnection(auth.ImportAuthorization))` → `auth.ImportAuthorizationRequest`;
  - top-level `PingRequest` → `PingRequest`;
  - `None`, a non-request object, a self-referencing envelope, or nine envelopes deep → `None`;
  - eight envelopes deep → `upload.GetFileRequest`.
- **A bound can be found that every real name fits. CLOSED — yes.** All 816 non-envelope request
  classes in Telethon 1.45.0 fit `(?:[a-z_][a-z_0-9]{0,63}\.)?[A-Za-z_][A-Za-z_0-9]{0,127}\Z`. The
  longest is `communities.ToggleCommunityCollapsedInDialogsRequest`, at 52 characters.
- **Importing `owned_health` from `worker_protocol` is safe. CLOSED — yes.** `owned_health`
  imports only `health` and Telethon, and `import tgdata.owned_health, tgdata.worker_protocol`
  succeeds in either order. `owned_health` is already loaded wherever `worker_protocol` is,
  through `TgData`.

#### Execution Blockers

None identified. Nothing contacts Telegram or a real account.

## How this implementation moves toward desired state

Today the error record has everything except the request. The name is already on the error
(`error.request`), and tgdata already has the one function that turns a possibly-wrapped request
into a bounded, field-free name (`owned_health._request_key`, which the worker's health frames
use). So step 1 connects the two in `describe_error()`'s RPC-error branch. It reads the
attribute through the same `_optional` guard as every other key and accepts only a name matching
a new bound. Nothing about waiting, health or the other keys changes.

Steps 2–3 prove it two ways:
- **Directly:** unit cases for every shape of `error.request`.
- **Through the real worker:** the request on the error is the object Telethon actually sent,
  attached the way Telethon's sender attaches it. It is never a wrapper built by hand. That
  observes the strict client's real wrapping rather than supplying it.

Step 4 documents the key. Step 5 runs the suites.

## High-Level Summary

| Step | Description | Expected Output |
|------|-------------|-----------------|
| 1 | Add `request` to `describe_error()`'s RPC-error branch, with its own bound | `worker_protocol.py`: `_REQUEST` and 3 lines in the branch |
| 2 | Unit tests: every shape of `error.request`; non-RPC records unchanged; Telethon's real sender attaching the request | 3 new test groups in `test_37_worker.py` |
| 3 | Through the real worker: a history flood wait, its `delivery_failed` projection, and a media-download flood wait | 1 new test group in `test_37_worker.py`, 1 in `test_49_worker_media.py`, an opt-in fixture flag |
| 4 | Docs: `docs/worker.md` and the smoke-test README entries | the key, its form and when it is omitted, documented |
| 5 | Verify: worker suites, then the full offline suite | all green, results recorded |

---

## Step 1 — the key

### Proposed changes

In `tgdata/worker_protocol.py`:

```python
from . import health, owned_health
...
_NAME = re.compile(r'[A-Za-z_][A-Za-z_0-9]{0,127}\Z')
# A Telegram request's namespaced name, as owned_health._request_key gives it:
# 'upload.GetFileRequest', or a bare class name for a top-level function.
_REQUEST = re.compile(r'(?:[a-z_][a-z_0-9]{0,63}\.)?[A-Za-z_][A-Za-z_0-9]{0,127}\Z')
```

At the end of the `elif isinstance(error, RPCError):` branch, after `wait_seconds`:

```python
        # The innermost request's name only, never its fields: the worker's
        # client wraps every request (InvokeWithoutUpdatesRequest).
        request = _optional(lambda: owned_health._request_key(error.request))
        if type(request) is str and _REQUEST.fullmatch(request):
            result['request'] = request
```

- **No copy of the helper.** `_request_key` already unwraps the seven envelopes, bounds depth,
  stops cycles and catches its own faults. `_optional` adds the guard for reading
  `error.request` itself, which an odd error object can make raise.
- **The key goes last.** The existing keys keep their order and bytes.
- **`_NAME` is unchanged.** It still bounds `type` and `name`.

### Output

`describe_error()` returns `request` for any RPC error with a nameable request and omits it
otherwise. No other branch changes.

### Safe in nature
False — it changes the `telegram_error` record every consumer receives, additively.

### Peripheral concepts
describe_error's projection rule (no arbitrary text), `_optional` metadata guard, owned health's
request naming, the four producers sharing the projection (result, refusal,
delivery_failed.source_error, fatal frame), protocol key order

### Hardness Lvl
1

---

## Step 2 — unit tests

### Proposed changes

In `tgdata/smoke_tests/test_37_worker.py`, two test groups.

**`test_rpc_error_names_its_request`** — on `protocol.describe_error()` directly. The file
location carries `file_reference=SECRET.encode()` and a distinctive id, so leaks are visible.

- **Exact records:**
  - `FloodWaitError(request=InvokeWithoutUpdatesRequest(upload.GetFileRequest(location, 0, 1024)), capture=7)`
    gives exactly `{'category': 'telegram_error', 'type': 'FloodWaitError', 'name': 'FLOOD_WAIT_X', 'code': 420, 'wait_seconds': 7, 'request': 'upload.GetFileRequest'}`.
  - The same request bare gives the same `request`.
  - Neither `SECRET` nor the location id appears in `json.dumps(result)`.
- **Nesting:**
  `InvokeWithLayerRequest(…, InitConnectionRequest(…, auth.ImportAuthorizationRequest(…)))`
  gives `auth.ImportAuthorizationRequest`.
- **Top level:** `PingRequest` gives `PingRequest`.
- **Not only flood waits:**
  - `ChannelPrivateError(request=InvokeWithoutUpdatesRequest(f.history()))` gives
    `messages.GetHistoryRequest`, with its other keys unchanged.
  - The existing `sdk_error(403, …)` path (real TL decoding) gives `users.GetUsersRequest`.
- **Omitted:**
  - `request=None`;
  - a request attribute whose read raises `asyncio.CancelledError(SECRET)`, after which the
    current task is not cancelling (the existing metadata-fault pattern);
  - a non-request object (a string carrying `SECRET`);
  - a self-referencing envelope;
  - nine nested envelopes;
  - over-bound names, built with `type()` and an explicit `__module__` so the outcome does not
    depend on how the suite is launched: a 129-character class name under
    `'telethon.tl.functions.upload'`, and a class under an uppercase module (`'Vendor'`).
    [folded: Risk 1, robust]

  Each gives the record with no `request` key and no `SECRET`.
- **The contract, stated:** a request class in a single-segment module (`__module__ = 'custom'`)
  is named `custom.X`. The bound checks shape, not origin, and a class name is code-defined
  text, never request content. [folded: Risk 1, robust]

**`test_non_rpc_records_unchanged`** — exact dicts, so these keep their pre-#73 bytes:
- `WorkerError('unknown_account')`;
- `GroupReferenceError()`;
- `ProxyConfigError(...)` and `TransportConfigError(...)`;
- `ValueError(SECRET)` (`operation_error`);
- a `RuntimeError` whose `__cause__` is an RPC error with a request: still `operation_error`,
  no `request`, because only the RPC-error branch names one;
- an `AuthRequiredError` wrapping an SDK error: no `request`.

**`test_real_sender_attaches_the_sent_request`** — the one Telethon behaviour the key stands on,
observed in Telethon's real class, because the worker fixtures replace the sender:
1. Build a pending `telethon.network.requeststate.RequestState` for
   `InvokeWithoutUpdatesRequest(upload.GetFileRequest(...))`, with `msg_id` set and registered in
   a real `MTProtoSender`'s `_pending_state`.
2. Feed `_handle_rpc_result` an `RpcResult(msg_id, None, RpcError(420, 'FLOOD_WAIT_7'))`.
3. Assert that `state.future.exception()` is a `FloodWaitError` with `seconds == 7`, that its
   `.request` is the sent object, and that `protocol.describe_error()` of it names
   `upload.GetFileRequest`.

No network. A Telethon upgrade that changed how errors carry their request fails this named test
instead of silently emptying the key. It also covers owned health's naming, which stands on the
same behaviour. [folded: Risk 2, robust]

### Output

Criteria 1–6 checked offline, including the metadata-fault and leak cases, and the premise under
criterion 7 checked in Telethon's real sender.

### Safe in nature
True — tests only.

### Peripheral concepts
the SECRET leak convention, the metadata-fault pattern (`test_authentication_metadata_faults_are_omitted`),
real SDK decoding (`sdk_error`), Telethon TL request construction, `__module__` under `python -m`
(`'__main__'`), Telethon's `MTProtoSender` / `RequestState` / `RpcResult` (real classes, driven
offline) [folded: Risk 1, robust; Risk 2, robust]

### Hardness Lvl
2

---

## Step 3 — through the real worker

### Proposed changes

The request on the error must be the object Telethon actually sent — as `mtprotosender` does
(`rpc_message_to_error(rpc_error, state.request)`) — not a wrapper built by the test. The hook
supplies that attaching step, because the fixture replaces the sender. Step 2's
`test_real_sender_attaches_the_sent_request` observes it in Telethon's real class, so the two
together cover the chain. [folded: Risk 2, robust]

**In `test_37_worker.py`, `test_worker_result_names_the_failed_request`:**
- **The hook:** a helper installs an item hook (`item.hook(client, sender)`, the existing
  fixture point at line 146). It wraps `sender.send`: when the unwrapped request's class is the
  target, it sets `error.request = request` (the raw object as sent) before delegating. The
  scripted error is `errors.FloodWaitError(request=None, capture=7)` in
  `scripts['GetHistoryRequest']`.
- **The assertions:**
  - the attached request is an `InvokeWithoutUpdatesRequest`, which proves the wrapping in the
    real composition;
  - `value['ok'] is False`, `value['error']['request'] == 'messages.GetHistoryRequest'`, and the
    other keys are as before;
  - the health frame's `event['request']` is the same string, showing one vocabulary in both
    places.
- **The same failure under a failing result frame:** `encode_frame` is patched to refuse the
  `telegram_error` result, the pattern of `test_authentication_delivery_failure_uses_same_projection`.
  `result['source_error']['request']` is `messages.GetHistoryRequest`.

**In `test_49_worker_media.py`, `test_download_failure_names_its_request`:**
- **The flag:** add an opt-in flag to `configure_media`'s hook. When `item.attach_sent_request`
  is true, the per-download error gets `error.request = request`, the raw request as sent.
  Existing tests leave the flag unset and behave exactly as before; one of them deliberately
  uses `FileReferenceExpiredError(request=None)`.
- **The run:** `fail_asset=ASSET_VIDEO` with `file_error=errors.FloodWaitError(request=None, capture=30)`.
- **The assertions:** the raw request is an `InvokeWithoutUpdatesRequest`, and
  `value['error']['request'] == 'upload.GetFileRequest'`, with `wait_seconds == 30` and the
  partial result as in `test_download_failure_keeps_only_completed_prefix`.
- **What is not asserted:** whether a health frame appears. Downloads producing none is a known
  gap outside this issue.

Both result frames pass through `encode_frame` against `MAX_RESPONSE_BYTES` inside `s.call()`. A
frame that did not fit would come back as `delivery_failed`, so a plain `telegram_error` result is
the size check.

### Output

Criterion 7, observed in the real composition: Telethon's actual wrapping on the strict client,
the real worker, and the real frames.

### Safe in nature
True — tests and an opt-in fixture flag.

### Peripheral concepts
the fixture sender (`test_32_account_operation.Wire.send` unwraps before scripting), item hooks,
`configure_media`'s download hook, the owned health monitor's frames, `delivery_failed` projection

### Hardness Lvl
3

---

## Step 4 — docs

### Proposed changes

- **`docs/worker.md`:**
  - The example result's `error` gains `"request":"messages.GetHistoryRequest"`.
  - The error paragraph gains: "A `telegram_error` also names the Telegram request that failed,
    in `request`, when it can be named. The value is the innermost request's name, namespaced as
    in health frames (`upload.GetFileRequest`, `messages.GetHistoryRequest`; a top-level request
    has no namespace). Wrapper requests are unwrapped, and only the name is kept, never the
    request's content. The key is absent when the error carries no nameable request."
- **`tgdata/smoke_tests/README.md`:** the test_37 entry's group count goes from 33 to 37 (three
  groups from step 2, one from step 3), with one sentence naming request-name projection and the
  real-sender check. [folded: Risk 2, robust] The test_49 entry gets one clause on the
  request-named download failure.

### Output

Criterion 8; the test descriptions match the suites.

### Safe in nature
True.

### Peripheral concepts
worker protocol documentation, smoke-test index

### Hardness Lvl
1

---

## Step 5 — verify

### Proposed changes

Run `test_37_worker`, `test_49_worker_media` and `test_38_worker_process`, then every offline
suite (`tgdata/smoke_tests/test_*.py`, as in 0.1.5's qualification). Record the results in
`verify.md`. test_50 has a known intermittent failure under concurrent runs (#72), so the suites
run one after another.

### Output

Criterion 9: `verify.md` with per-suite results.

### Safe in nature
True.

### Peripheral concepts
offline suite runner, #72

### Hardness Lvl
1
