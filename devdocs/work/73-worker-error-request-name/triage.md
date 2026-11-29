# Triage — issue #73

## User Input

Triage for issue #73 (CONTRIBUTING step T) in karaposu/tgdata, worktree /Users/ns/Desktop/projects/telegram-group-scraper/.worktrees/73, branch feat/73-worker-error-request-name at bea03ea. Territory (explicit-bounded, artifact case): the code a worker job's failure record passes through — tgdata/worker_protocol.py (describe_error, _NAME, encode_frame, MAX_RESPONSE_BYTES), tgdata/worker_engine.py (refusal, _frames, _delivery_failure), tgdata/worker.py (_fatal), tgdata/owned_health.py (_request_key, _ENVELOPES, note_rpc_error), tgdata/health.py (_request_name, classify, _TELEGRAM_NAMES), tgdata/connection_engine.py (_account_operation's strict client, the _AnswerEvidence request seam), the worker tests (tgdata/smoke_tests/test_37_worker.py, test_38_worker_process.py, test_49_worker_media.py), README's worker error-record documentation, and Telethon 1.45.0's request wrapping (client/users.py _call, network/mtprotosender.py rpc_message_to_error, client/downloads.py). Purpose: decide how much system is in play (light vs heavy, CONTRIBUTING §4.4) for adding one bounded key 'request' — the innermost Telegram request's namespaced name, e.g. 'upload.GetFileRequest', reusing owned_health._request_key — to describe_error()'s RPCError branch; and what to watch for. SAVE the artifact as /Users/ns/Desktop/projects/telegram-group-scraper/.worktrees/73/devdocs/work/73-worker-error-request-name/triage.md (it is CONTRIBUTING's triage.md: it must also carry Weight, Surfaced, Why light/heavy, Watch for).

---

**Weight:** feature-light

**Surfaced:** `worker_protocol.describe_error` (the one place the key is added), its four
callers — the result frame and the refusal frame in `worker_engine`, `delivery_failed.source_error`
in `worker_engine._delivery_failure`, the fatal frame in `worker._fatal` —
`owned_health._request_key` (reused, unchanged), the strict client in
`connection_engine._account_operation`, Telethon 1.45.0's request wrapping, the worker tests,
and `docs/worker.md`'s error-record section.

**Why light:** every §4.4 test comes out light.
- **Blast radius:** one concept (the worker's error record) at one seam (`describe_error`'s
  RPC-error branch). The naming helper already exists and is only read.
- **Observability:** an offline test sees a missing key, a wrong form, or an unwrapped wrapper
  name directly.
- **Consumers:** one surface, the worker protocol's `error` object. The key is additive.
  `docs/worker.md` lists the error metadata as open ("selected fixed metadata such as…"), so a
  reader that keeps only known fields loses nothing.
- **Model contact:** none.
- **Reversibility:** undoable; no money, records or user data. Once consumers mirror it, the
  key's name and form are a protocol commitment, which is why the form is decided now:
  namespaced, the same as the worker's health frames.

**Watch for:**
1. **The wrapper is the common case, not an edge case.** The worker's client has updates off
   (`connection_engine.py:709`), so Telethon wraps every request in `InvokeWithoutUpdatesRequest`
   (`telethon/client/users.py:59-64`), and that wrapper is what `rpc_message_to_error` puts on
   `error.request` (`telethon/network/mtprotosender.py:653`). The existing worker fixtures build
   their errors around the bare request (`FloodWaitError(request=f.history(), …)`), so they could
   never catch a missing unwrap. The new test must use the wrapped form.
2. **The bound.** The namespaced form has a dot. `_NAME` refuses dots, and `error_type()` and the
   `name` key both depend on `_NAME`, so the request needs its own bound rather than a looser
   `_NAME`.
3. **Names only.** `_request_key` returns the class path and never reads fields. Nothing may
   `str()` or `repr()` the request (file references, ids, text).
4. **Metadata faults.** `error.request` is an attribute an odd error can make raise (test_37's
   `BadMetadata` pattern). Read it through `_optional`, as the other keys are.
5. **Two forms of `request` already exist in health events.** The owned monitor (the worker's)
   emits the namespaced, unwrapped form (`owned_health.py:105`). The ordinary `TgData` monitor
   emits `type(error.request).__name__`, unwrapped (`health._request_name`; README.md:1273 shows
   `'GetHistoryRequest'`). The new key matches the worker's own health frames. Changing
   `health._request_name` is out of scope.
6. **Four producers share the projection.** The key appears in result errors, refusals,
   `delivery_failed.source_error` and the fatal frame alike. `docs/worker.md` already says the
   same rules apply to all of them.
7. **Docs.** `docs/worker.md`'s error paragraph and its example result should name `request`.

**Traverse (step 0):** not needed — this adds one field inside an existing projection, reusing an
existing helper. No structure is created or changed, no two structures are joined (§5).

---

## Surfacing artifact

**Mode:** artifact · **Entry point:** signal-first · **Territory:** explicit-bounded (as given
above) · **Boundary-discovery:** not fired.

### Traversal Trace

Recency: repository files carry their last git commit time (a worktree's filesystem mtime is
its checkout time, which says nothing); Telethon files carry their installed filesystem mtime.

| # | Region | Item | Tag | Conf. | Note | Recency |
|---|---|---|---|---|---|---|
| 1 | protocol | `worker_protocol.describe_error` | core | HIGH | the RPC-error branch builds `name`, `code`, `wait_seconds`; the key goes here | git 2026-10-22 |
| 2 | protocol | `worker_protocol._NAME` | core | HIGH | refuses dots; shared by `error_type()` and `name` | git 2026-10-22 |
| 3 | protocol | `worker_protocol._optional` | sub | HIGH | the guard every metadata read uses | git 2026-10-22 |
| 4 | protocol | `worker_protocol.encode_frame`, `MAX_RESPONSE_BYTES` (64 MiB) | side | HIGH | a key of under 200 bytes cannot approach it | git 2026-10-22 |
| 5 | protocol | `worker_protocol.health_event` | side | MEDIUM | the health-frame projection; leaves `request` as the monitor wrote it | git 2026-10-22 |
| 6 | engine | `worker_engine.Worker.refusal` | sub | HIGH | a caller of `describe_error` | git 2026-10-22 |
| 7 | engine | `worker_engine.Worker._frames` | sub | HIGH | a caller; the result frame's `error` | git 2026-10-22 |
| 8 | engine | `worker_engine.Worker._delivery_failure` | sub | HIGH | a caller; `source_error` | git 2026-10-22 |
| 9 | engine | `worker_engine.Worker._read` | sub | HIGH | the read runs inside `_account_health_operation`, so on the owned (strict) client | git 2026-10-22 |
| 10 | process | `worker._fatal` | sub | HIGH | a caller; overrides `category`, keeps the other keys | git 2026-10-22 |
| 11 | health | `owned_health._request_key` | core | HIGH | unwraps the seven envelopes, cycle- and depth-bounded, guarded, names only; returns `namespace.Class` | git 2026-10-10 |
| 12 | health | `owned_health._ENVELOPES` | core | HIGH | the same seven classes as Telethon's `_NESTS_QUERY` | git 2026-10-10 |
| 13 | health | `owned_health._OwnedCall.note_rpc_error` | sub | HIGH | where the worker's health frames get the namespaced form (`owned_health.py:105`) | git 2026-10-10 |
| 14 | health | `health._request_name` | side | HIGH | the ordinary monitor's bare, unwrapped form; not changed | git 2026-10-10 |
| 15 | health | `health._TELEGRAM_NAMES` | side | HIGH | source of the `name` key; unaffected | git 2026-10-10 |
| 16 | health | `health.classify` | side | MEDIUM | unaffected; the key is not a verdict | git 2026-10-10 |
| 17 | client | `connection_engine._account_operation` | core | HIGH | `receive_updates=False` → Telethon wraps every request | git 2026-11-26 |
| 18 | client | `connection_engine._AnswerEvidence.__call__` | sub | HIGH | the request seam where owned health notes RPC errors; downloads bypass it | git 2026-11-26 |
| 19 | telethon | `client/users.py` `_call` (lines 52-64) | core | HIGH | the `InvokeWithoutUpdatesRequest` wrap; the early local flood raise uses the bare request | fs 2026-10-03 |
| 20 | telethon | `network/mtprotosender.py:653` | core | HIGH | `rpc_message_to_error(..., state.request)`: the wrapped request lands on the error | fs 2026-10-03 |
| 21 | telethon | `errors/rpcbaseerrors.py` `_NESTS_QUERY`, `_fmt_request` | sub | HIGH | Telethon's own unwrap; matches `_ENVELOPES` | fs 2026-10-03 |
| 22 | telethon | `client/downloads.py:89` | sub | HIGH | `self._client._call(self._sender, self.request)` — every download bypasses `__call__` | fs 2026-10-03 |
| 23 | tests | `test_37_worker.py` (`sdk_error`, `assert_auth_error`, the exact-match auth test at 390) | core | HIGH | home for the new unit tests; no existing exact-match on a `telegram_error` dict | git 2026-10-12 |
| 24 | tests | `test_38_worker_process.py` | sub | MEDIUM | process-level frames; checks keys individually, so additive-safe | git 2026-10-12 |
| 25 | tests | `test_49_worker_media.py` | sub | MEDIUM | a download flood wait fixture (`GetFileRequest`) | git 2026-10-22 |
| 26 | docs | `docs/worker.md` (example result line 210; error paragraph 233-245) | core | HIGH | must name `request` | git 2026-10-22 |
| 27 | docs | `README.md` health-event example (1268-1279) | side | HIGH | shows the ordinary monitor's bare form; not changed | git 2026-11-26 |

### State Summary

- **Coverage map:** protocol — confirmed, core; engine — confirmed, sub; process — confirmed,
  sub; health — confirmed, core (naming) and side (classification); client — confirmed, core;
  telethon — confirmed, core; tests — confirmed for test_37, scanned for test_38 and test_49;
  docs — confirmed.
- **Confirmed absent:** no other producer of the worker's `error` object (grep across
  `tgdata/`: `describe_error` has the four callers above). No existing test asserts a whole
  `telegram_error` dict, so the key breaks no test.
- **Concept names:**
  - `request` key — vocabulary (#1);
  - envelope / wrapper request — structural-reference (#11, #21);
  - namespaced request name — vocabulary (#11);
  - owned monitor vs ordinary monitor — structural-reference (#13, #14);
  - request seam — structural-reference (#18).
- **Recency distribution:** protocol/engine/process 2026-10-22; health 2026-10-10; client
  2026-11-26; tests 2026-10-12 to 2026-10-22; docs 2026-10-22 to 2026-11-26; telethon
  2026-10-03 (no-mtime count 0 of 27).
- **Workspace-populated:** `{populated: true, populated-at: 2026-11-29T07:45Z, extent: all 27 items read}`.

### Frontier

- **Downloads produce no health event at all.** `downloads.py:89` sends every download through
  `_call` directly, on the main data centre as well as another one. `_AnswerEvidence`'s docstring
  says only "an exported sender for media on another data centre". A flood wait on a media
  download therefore reaches the worker's result but never its health frames. Not in scope (#73
  changes no behaviour); a candidate for its own issue.

### Telemetry

1 cycle per region (8 regions); 27 items: 9 core, 11 sub, 7 side, 0 umbrella. Sub-phase not
fired. Convergence met; workspace overload not approached. Failure modes checked:
missed-relevance, territory-mis-binding, artifact under-specification, both recency modes.

**Self-assessment: PROCEED.**
