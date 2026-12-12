# Smoke Tests for TgData

This directory contains smoke tests for the TgData Telegram message extraction library.

## Test Coverage

### 1. **test_00_connection.py**
Tests basic connection functionality:
- Connection initialization
- Connecting to Telegram
- Authentication validation
- Session persistence

### 2. **test_01_list_group_chats.py**
Tests group listing functionality:
- Listing all accessible groups/channels
- Group metadata retrieval
- Group filtering and sorting

### 3. **test_02_get_message_count.py**
Tests message counting:
- Get total message count without fetching all messages
- Efficient count retrieval using Telethon's API

### 4. **test_03_get_all_messages.py**
Tests basic message retrieval:
- Fetching all messages from a group
- Message data structure validation
- Basic filtering and limits

### 5. **test_04_get_all_messages_in_batches.py**
Tests batch processing:
- Fetching messages in configurable batches
- CSV export with incremental writes
- Progress tracking
- Using `after_id` for incremental fetching

### 6. **test_06_advanced_features.py**
Tests advanced features:
- Connection pooling
- Progress tracking callbacks
- Date-based filtering
- Message caching behavior
- Metrics and logging
- Health checks and validation

### 7. **test_10_polling.py**
Tests polling and real-time features:
- Polling for new messages at intervals
- Real-time event handlers
- Error handling in polling
- Multiple handler registration

## Running Tests

### Terminal account login (offline)

`python -m tgdata.smoke_tests.test_48_terminal_login` combines actual LoginFlow,
Telethon1.45.0/SRP/session codecs, native SQLite publication and ordinary-reader
authentication with controlled source replies. It also runs real PTY children for
hidden input, EOF, first/repeated Ctrl-C and interruption around publication.
Its 26 groups include 25 retained PTY scenarios, 17 source/file histories, 8 stop
transitions and 14 publication-stop combinations. Three matrix groups add 50 terminal
cases, 19 other profile/control cases, 11 initial-PENDIN contexts, 46 framing
histories and 7 real-component handoffs. The PENDIN contexts include native 2FA,
restoration after normal/EOF input, cancellation, overflow and unrelated-flag refusal.
The private `_terminal_login_*` helpers run native children and observe actual
input/mode transitions; they do not supply successful restoration or saved outcomes.
Coverage includes both earlier interruption regressions, 500,000-byte pastes with
partial-write producers, irreversible invalid-line discard, UTF-8 editing and bounds,
physical Ctrl-C/quit/suspend bytes, exact restoration and truthful cleanup failures.
Cases also cover native password proofs, task registration/retirement, optional
account-cache data, save retry without extra login requests, replacement/conflict/
sidecar refusal, sync barriers, recovery files, safe diagnostics and module entry.
Sockets are forbidden; these cases do not qualify live Telegram code delivery.
See [terminal login](../../docs/terminal_login.md).

### Group activity and engagement (offline)

`python -m tgdata.smoke_tests.test_46_group_activity` exercises bounded public
measurement on real Telethon 1.45.0 dispatch/TL decoding and SQLite budgets.
It covers exact/fractional date boundaries, pagination and cap evidence, unavailable
slots, raw albums/services, author populations, zero/missing counters, daily exposure,
immutable JSON, malformed-page atomicity, source errors, account ownership, budget,
heartbeat and cancellation/cleanup. Sockets and login are forbidden; synthetic
replies are not live qualification. See [the contract](../../docs/group_activity.md).

### Richer group profiles (offline)

`python -m tgdata.smoke_tests.test_45_group_profile` exercises the public profile
operation on Telethon 1.45.0 with actual SDK/TL decoding, both session backends and
SQLite budgets. Covers basic groups/channels, expected identity, unknown/zero
counts, one bounded optional pin search, exact/inexact totals, unavailable rows,
partial metadata on failure, source-only health, heartbeat and cancellation/cleanup.
Sockets and login are forbidden. Synthetic replies do not qualify live visibility.
See [the profile contract](../../docs/group_profiles.md).

### Reading worker (offline)

`python -m tgdata.smoke_tests.test_37_worker` runs 37 test groups for strict framing and
explicit-account execution on actual Telethon 1.45.0 and SQLite, with sockets
blocked. It covers four operations, bounded resolution, source ownership, retained
charges and partial batches, exact IDs, health isolation/capacity, and cleanup
failure/cancellation without changing the source result. Real SDK decoding tests
unknown 401/406/403 text and known authentication reasons for all four verbs,
including delivery-failure and fatal projections. An ordinary-library control
preserves the original reason. Direct serialization faults, faulty metadata and
collector-capacity faults are explicitly injected. RPC-error records name the failed
request (`request`): every shape of the request on the error, unchanged non-RPC records,
Telethon's real `MTProtoSender` attaching the sent request, and history and
`delivery_failed` failures through the worker with the request as Telethon sent it.

`python -m tgdata.smoke_tests.test_38_worker_process` runs 25 test groups using
actual subprocesses and pipes. Its test-only bootstrap replaces the SDK transport,
not the worker executor. Cases include stock CLI startup, EOF and malformed input,
all four jobs across two synthetic accounts, partial reply correlation, JavaScript
ID precision (when Node is available), custom session stores, failed native cleanup,
broken stdout, idle signals, a quiet selector waiting on a real SDK request,
stops before task creation/publication, repeated signals during native/final cleanup,
repeated direct cancellation and output backpressure without draining the pipe.
Authentication cases cover all verbs and secondary diagnostic paths. The parent
explicitly releases held cleanup; there is no child polling helper to mask a
missing event-loop wake-up. Test instrumentation observes actual loop settlement
and restoration of signal/logging state. Process watchdogs own the test children.
These are offline process/SDK qualifications, not live Telegram tests or deployment.
See [worker setup and protocol](../../docs/worker.md).

### Account operation foundation (offline)

`python -m tgdata.smoke_tests.test_32_account_operation` runs 28 contract tests
on Telethon 1.45.0 with sockets forbidden and synthetic credentials/replies:

- expected account versus stale cache and actual authenticated identity;
- policy before authentication, preserved proxy/device/file/store settings,
  and unchanged ordinary-client defaults;
- explicit missing/revoked/banned authentication, with no login prompts or codes;
- fresh read-budget admission, terminal identity refusal and real task overlap;
- actual SDK disconnect on success, failure and cancellation, including repeated
  cancellation and sanitized cleanup errors.

See [the internal operation contract](../../docs/account_operations.md). These
tests do not contact Telegram or exercise group joining.

### Account-owned health foundation (offline)

`python -m tgdata.smoke_tests.test_33_owned_health` runs 62 contract tests on
Telethon 1.45.0. Sockets are forbidden; only the network sender is synthetic.
The suite composes the real facade, Stage 1 handle, SDK requests, read-budget
verification, health ledger and disconnect. It covers fixed owner/query isolation,
caught RPC and real MultiError failures, pre-proof and local-error exclusion,
foreign/stale task contexts, explicit group recovery, forced older/newer overlaps,
caught handle invalidation, and callbacks after cleanup without altering results
or cancellation. Revision 4 adds sender-built RPC errors through Telethon's real
RequestState/result handling, namespaced and wrapped request matching, immutable
evidence during batch mutation, refused-action recovery, and neutral exception
forwarding across tasks without hiding independent RPC failures. Malformed metadata
and observer-failure cases also use direct unit fixtures. Existing suites16 and32
remain separate regression checks.

### Group lookup and access (offline)

`python -m tgdata.smoke_tests.test_34_group_access` runs 49 public lookup/access test
groups on Telethon 1.45.0 through actual SDK dispatch, TL reply decoding and sender-built
RPC errors. It covers expected/cached/actual identity, bounded reference grammar and
numeric namespaces, invite/minimal/forbidden/community forms, qualified immutable values,
one-message history evidence, real file/store sessions and SQLite read budgets.
Forced overlaps, cancelled reads, delayed/failed cleanup and callback failures check
source-owned health and conservative recovery. Socket, login-code, join/import and dialog
requests are forbidden. Malformed replies/local faults include explicitly injected cases.
No live Telegram permission claim is made; suites32/33 remain foundation regressions.
See [the public contract](../../docs/group_operations.md).

### Join allowance (offline)

`python -m tgdata.smoke_tests.test_35_join_budget` runs 35 test groups on actual
SQLite, including forced competing processes and process exits before/after commit.
It covers explicit provisioning/reopening, shared ReadBudget storage, rolling expiry,
policy changes, backward clocks, malformed state refusal, commit/cleanup uncertainty,
sanitized local errors, cancellation and public status/exports. Fault wrappers delegate
to real storage. An Exception-derived cancellation fixture covers the older hierarchy;
it is not a native Python3.7 run. These tests need no git history, credentials or network.
Process exits do not establish physical power-loss durability or live Telegram behavior.
See [the allowance contract](../../docs/join_budget.md).

### Group joining (offline)

`python -m tgdata.smoke_tests.test_36_group_join` runs 44 test groups on Telethon
1.45.0 and actual SQLite. It exercises the public facade, temporary owner proof,
real SDK dispatch/TL decoding/RPC construction, and file/store sessions with a
synthetic network boundary. Coverage includes join/import outcomes and exact error
origins, preflight metadata, conservative admission/retry accounting, missing or
corrupt state, identity changes, unsupported envelopes, cancellation, cleanup,
callbacks and forced shared-cap/different-owner overlaps. Membership never substitutes
for history-access evidence. Explicit malformed/local fixtures are labeled, including
the older cancellation hierarchy; no native Python3.7 run is claimed. Sockets, login
and bot web-view requests are blocked. No live joining or safe-rate claim is made.
See [joining groups](../../docs/group_joining.md).

### WebSocket transport (offline)

`python -m tgdata.smoke_tests.test_50_websocket_transport` proves the WebSocket
transport (`transport = websocket`) on Telethon 1.45.0 with loopback sockets only.
A local TLS WebSocket server stands in for Telegram's door, and a local proxy
(HTTP CONNECT and SOCKS5) records every destination it is asked for.

- **The opener** (`ws_stream`): the handshake and the framing.
- **The connection class:** naming each DC at construction, and the DC map.
- **No IP on any path:** main connect and Telethon's reconnect, an exported sender,
  owned operations, `LoginFlow`, pool sources, a mixed `tcp` + `websocket` pool, and
  the direct case.
- **Classification:** through Telethon's real retry loop and `AccountPool._failure`,
  plus polling and the worker.
- **No health noise.**
- **The default path is byte-identical** to values captured before #67.
- **The login binding.**

**Needs** the `openssl` command, to make a throwaway test certificate authority in a
temp folder. Without it, the TLS items are reported SKIPPED.

**Item 11 is a canary: RUN IT AFTER ANY TELETHON UPGRADE.** It checks the Telethon
internals the transport relies on.

### Refused files (offline)

`python -m tgdata.smoke_tests.test_51_refused_files` checks a worker media read with
`max_refused_files` (#81), using Telethon's own `_call` and download iterator over
synthetic replies, real files and no sockets.

- **Unmarked identity:** batches, an interrupted prefix, posts, a photo-trail view, a
  worker media read and a `get_message_batch` download read keep the exact bytes and
  ids captured from tgdata 0.1.6, with the parameter absent, 0, or unused.
- **The version-2 format:** exactly one of a blob or a `not_downloaded` mark; every
  illegal combination refused; version 2 only when a mark is present; 0.1.6's own
  check refuses it clearly.
- **Marking:** `FLOOD_WAIT_X` and a 503 `Timeout` on a file's own request mark it and
  the read continues. The cap re-raises the next refusal's own error with the marked
  prefix. Waits raised locally, answers about other requests, premium and frozen
  waits, account verdicts, connection cuts, local I/O, size mismatches and the read
  budget fail as before. A marked read emits no health frame.
- **Strict parameter:** booleans, out-of-range values and use without `download_media`
  are refused.
- **Containers and persisted state:** posts and views at version 2 only with a mark,
  idempotent replay, conflicts on a changed re-observation, and sync and backfill
  pending replay of a version-2 batch.

**Its canaries: RUN THEM AFTER ANY TELETHON UPGRADE.** They are
`test_canary_timeout_marks_after_telethons_single_retry` (the iterator retries a timeout
once) and `test_canary_strict_client_flood_memory_is_inert` (the strict client never
refuses the next file locally), plus test_37's `test_real_sender_attaches_the_sent_request`
(a file-chunk error carries the sent `InvokeWithoutUpdatesRequest`).

### Proxy refusals (offline)

`python -m tgdata.smoke_tests.test_52_proxy_refusals` checks that a proxy which does
not open the tunnel is reported as `ProxyRefusedError` (#87). It runs Telethon 1.45.0's
real sender and connections, python-socks' real handshake, the real worker process and
a real `AccountPool` against local proxies with fixed answers. Any connect outside
loopback fails the test.

- **The type:** a `ConnectionError` with four facts (`proxy_type`, `proxy_failure`,
  `proxy_status`, `proxy_reason`), a facts-only message, and copy, deepcopy and pickle
  round trips.
- **The classifier:** python-socks' original and Telethon-patched error classes,
  python-socks 2.x's message format, a reset mid-handshake (`refused`), and the PySocks
  gate (never named).
- **Where it surfaces:**
  - the worker's `proxy_error` frame, over TCP and the WebSocket transport, with no
    health frame;
  - owned operations, `ephemeral_client` and the persistent client;
  - the pool's `proxy` outcome, with the account held back and the next tried.
- **What it must not do:**
  - leak the proxy's address, port, user name or password anywhere;
  - change Telethon's retry count;
  - relabel a failure after a good handshake, or read an earlier connect's record;
  - produce a health verdict.

**Its canary (`test_13_canary`): RUN IT AFTER ANY TELETHON OR PYTHON-SOCKS UPGRADE.**
It checks the internals the capture relies on:
- Telethon's connect loop swallowing the handshake's error;
- `MTProtoSender.connect` keeping its connection;
- `_proxy_connect`'s signature and its callers;
- the `python_socks` gate.

### Worker diagnostics (offline)

`python -m tgdata.smoke_tests.test_53_worker_diagnostics` checks #82 with Telethon's
real `_call` and download iterator over the synthetic sender, real files and the real
worker process (test_38's harness), with sockets blocked. It covers four areas:

- **File requests produce health frames:**
  - a flood wait on a file is one `waiting` frame for `upload.GetFileRequest`, whether
    marked or failing the read;
  - a history flood wait is still one frame;
  - a 503 `Timeout` and a file-reference error produce none;
  - a later successful download sends the `ok`;
  - clients that are not an owned operation's note nothing at the request seam.
- **Where a connection failed:** `failed_at` (request, data centre, `main` or
  `download`) for:
  - a drop under a history page;
  - a drop on a download connection Telethon borrowed after `FILE_MIGRATE`;
  - each of Telethon's connection-ending classes, with a canary on their bases.

  RPC, local and proxy errors never gain it.
- **The diagnostics log:**
  - off by default: no file, stderr empty;
  - on with the manifest key: schema lines only, with no secret, path or IP;
  - media lines (a marked file, chunk bytes);
  - the schema drops free text and unknown keys;
  - a log that stops writing never changes a job.
- **The manifest key is validated.**

### Run Individual Test:
```bash
# Basic tests
python -m tgdata.smoke_tests.test_00_connection
python -m tgdata.smoke_tests.test_01_list_group_chats
python -m tgdata.smoke_tests.test_02_get_message_count
python -m tgdata.smoke_tests.test_03_get_all_messages
python -m tgdata.smoke_tests.test_04_get_all_messages_in_batches

# Advanced tests
python -m tgdata.smoke_tests.test_06_advanced_features
python -m tgdata.smoke_tests.test_10_polling
```

### 8. **test_11_discover_groups.py**
Tests group discovery (`python -m tgdata.smoke_tests.test_11_discover_groups [config.ini]`):
- `build_search_queries` and the empty/unresolved frame shapes (no network)
- `search_groups`, `similar_groups`, `linked_groups` (unresolved, then resolved with a budget of 3)
- `discover_groups` with `found_callback`, `heartbeat` and the link-source cap
- a `get_messages` round-trip on a discovered room

Cost: about a dozen requests and three username resolutions on the live account. Do not scale it up.

### 9. **test_12_proxy.py**
Tests proxy support (`python -m tgdata.smoke_tests.test_12_proxy [config.ini]`):
- proxy URL parsing, masking, and the forms that are refused (no network)
- config loading: no key = direct, `require_proxy` refusal, inline comments, password kept out of `repr` (no network)
- every client (main and pool) is built with the proxy (no network)
- a dead proxy and a proxy that refuses the tunnel both FAIL; nothing falls back to a direct line (loopback only)
- a local SOCKS5 relay with a user name and password carries a full round trip to Telegram for a throwaway, never-logged-in session
- a real proxy from the config, when the config has a `proxy` key (pending a real proxy)

Items 3–6 need `pip install 'tgdata[proxy]'`. Item 6 reads only `api_id`/`api_hash` from the config; the account's own session is never opened.

### 10. **test_13_device_identity.py**
Tests the fixed device identity (`python -m tgdata.smoke_tests.test_13_device_identity [config.ini]`):
- no keys: Telethon's machine defaults, unchanged (no network)
- pinned keys presented as written: spaces kept, quotes and inline comments stripped, `lang_code` alone sets `system_lang_code` (no network)
- the use-and-close, persistent and pool clients all carry it — driven through the real code paths with a stand-in client that refuses to connect (no network)
- `device_identity()`: pasting its `config_lines` back pins exactly the same identity (no network)
- `health_check()` reports the presented identity (no network)
- Telegram accepts a connection presenting a pinned identity (throwaway session, no login)

Whether Telegram's active-sessions list *shows* the pinned values needs a logged-in account and is not checked here.

### 11. **test_16_health_events.py**
Tests account health events (`python -m tgdata.smoke_tests.test_16_health_events`) — entirely offline, no config needed:
- the verdict table, by Telegram's own error names, through tgdata's wrappers
- the event shape and its delivery: the same exception re-raised, the event first, a raising callback harmless
- Telethon's silent sleeps become events, per account and per call, with console output unchanged
- "ok" only on recovery; the summary in `health_check()["health"]`; the log mirror's levels
- polling stops on what retrying cannot fix; `validate_connection()` and `health_check()` find a logout Telethon's `get_me()` hides, and say why

Engine methods are replaced by stand-ins, and Telethon's real request code runs on a scripted connection.

### 12. **test_17_session_store.py**
Tests pluggable session storage (`python -m tgdata.smoke_tests.test_17_session_store`),
entirely offline with synthetic credentials and Telethon 1.45.0:
- file sessions remain the default; a supplied store serves persistent, pooled,
  and short-lived clients without creating `.session` files
- login keys, data centres, update states, and cached groups survive a restart;
  message senders are excluded and large access hashes remain exact
- disconnect and auth-key changes save; unchanged state is not written again
- load failures raise, save/delete failures are logged without credentials,
  and first-login rules still hold
- real Telethon log-out calls the optional delete method; stale clients cannot
  overwrite or delete a login already changed in the store, including when the
  current record cannot be read; mixed cache rows serialize
  deterministically; session copies stay in memory; health events keep their names

Socket connections are blocked by the test. Telegram replies and login prompts
are supplied by stand-ins; this does not verify a live login.

### 13. **test_18_read_budget.py**
Tests per-account read budgets (`python -m tgdata.smoke_tests.test_18_read_budget`),
entirely offline with synthetic credentials, temporary SQLite files and a
controlled clock:
- persistent policy, warm-up, rolling expiry, clock rollback, refunds and
  conservative failed/cancelled claims
- independent managers and four processes cannot spend the same allowance
- fresh authenticated identity, request-resolution delays, hidden retries,
  forward/reverse pages and resumed ID chunks through real Telethon code
- bounded request families, invoke wrappers, metadata batches, unsupported
  requests, oversized replies and storage failures
- partial fetch/search/media/discovery output, polling delivery and terminal
  stopping, local errors without invented account-health verdicts
- primary, pooled and short-lived clients share the guard; omitted budgets
  preserve existing behavior

The suite blocks socket connections. Scripted senders replace Telegram replies,
not the budget adapter or SDK request/iterator flow. Verified on Telethon 1.45.0
and 1.33.1; it does not establish live Telegram behavior or safe numeric quotas.

### 14. **test_19_message_batches.py**
Tests stable versioned batches (`python -m tgdata.smoke_tests.test_19_message_batches`),
entirely offline on **Telethon 1.45.0**, with synthetic credentials and real
temporary files:
- fixed golden JSON/hash, exact large IDs, UTC dates, nulls, senderless/service
  records and no sender enrichment
- immutable values, strict schema/hash validation, complete manifest save/reload
  and a receiver stand-in demonstrating replay after a lost acknowledgment
- bounded oldest-first reads, explicit groups, cursor limits, empty/end results,
  real read-budget exhaustion/resume and original exceptions with raw partials
- real SDK photo/document downloads, digest filenames, equal-content reuse,
  changed bytes, corrupt/symlink destinations, missing/truncated files,
  concurrent publication and cancellation cleanup
- implicit media-reference refreshes remain subject to the budget; local errors
  do not invent account-health verdicts; legacy DataFrame/media contracts remain
- native local I/O errors under incidental RPC context, including SDK stream
  writes/flushes, preserve their identity without false health events; actual
  transport causes still report correctly
- permission-denied cleanup, close/read double failures, cancellation,
  cleanup-only failures and raising logging handlers preserve the chosen error;
  secondary warning content is limited to operation/type

Socket connections are blocked. Scripted transport supplies Telegram replies;
the actual SDK iterator, downloader, budget guard and batch implementation run.
This does not establish live server behavior or a deployed receiver's guarantees.

### 15. **test_22_daily_continuation.py**

Tests durable daily continuation (`python -m tgdata.smoke_tests.test_22_daily_continuation`),
offline on Telethon **1.45.0**, with real SQLite, process exits and synthetic transport:
- explicit enrollment, immutable status, initial-position protection and exact group binding
- pending batches survive restart, replay without a client, and advance only on acknowledgment
- repeated/stale acknowledgments, storage conflicts, invalid/corrupt/missing state and schema
- real read-budget prefixes, original read errors, failed prefix persistence and cancellation
- enforced request overlap, source/mode mismatch and local operations without false health recovery
- actual downloaded media replay from another root and missing/corrupt/symlink refusal
- actual process termination before/after acknowledgment commit, lost receiver replies,
  SQLite cleanup precedence and an offline destination example

The example receiver demonstrates transactional duplicate handling; it does not verify
the deployed ScrapeOps destination. No Telegram sockets or real account configs are used.

### 16. **test_23_fixed_windows.py**

Tests fixed historical windows (`python -m tgdata.smoke_tests.test_23_fixed_windows`),
offline on Telethon **1.45.0** with the actual SDK, budget adapter and SQLite:
- UTC normalization, inclusive start/exclusive end, date seek and message-ID resume
- shared timestamps across pages/batches, full excluded pages, fractional boundaries
- media filtering, empty/end/limit results, real budget prefixes and read failures
- relative dates frozen across restart, repeat/conflicting initialization, uncertain commits
- exact pending replay and process exits during acknowledgment, independent daily/history stores
- unchanged v1 daily records and rejection of corrupt windows or out-of-window pending data

Synthetic transport supplies server replies; sockets are blocked and no real config
or Telegram account is used. No live server-selection or deployed receiver claim.

### Custom Test Scripts:
- **my_test.py** - Custom test script for specific scenarios

## Important Notes

1. **Authentication Required**: Live tests require valid Telegram credentials in `config.ini`.
   The offline login, flood-threshold, health-event, session-store, read-budget and message-batch suites use
   synthetic credentials. Proxy and device-identity suites also contain live checks.

2. **Non-Destructive**: Tests only read data, they don't send messages or modify groups

3. **Rate Limits**: Tests respect Telegram's rate limits with appropriate delays

4. **Real Data**: Tests work with your actual Telegram groups, so results vary based on your account

## Configuration

Create a `config.ini` file in the project root:

```ini
[Telegram]
api_id = YOUR_API_ID
api_hash = YOUR_API_HASH
session_file = YOUR_USERNAME
phone = YOUR_PHONE_NUMBER
```

## Expected Results

Each test will show:
- ✓ for passed tests
- ✗ for failed tests
- Test-specific output (message counts, group names, etc.)

Tests are designed to be informative, showing real data from your Telegram account while validating the library's functionality.

### Test 24: backfill state (Stage 2, offline)

```bash
python -m tgdata.smoke_tests.test_24_backfill_state
```

Exercises immutable creation/reference/status values, strict lifecycle snapshots,
SQLite start/reopen/CAS and actual before/after-commit process exits. Unknown retries,
stale predecessors, malformed state, uncertain results, local-error privacy and legacy
state isolation are covered. Existing-only store reopening and conservative sub-microsecond
pacing representation are included. No Telegram/config/login is used. Snapshot fixtures
for later lifecycle facts do not test their unimplemented transitions; no live gate passes.

### Test 25: backfill delivery (Stage 3, offline)

```bash
python -m tgdata.smoke_tests.test_25_backfill_delivery
```

Exercises durable source admission, exact restart/replay, complete delivery references,
atomic acknowledgment, preserved failure prefixes and cancellation. Real SQLite
process exits surround publication/ack commits; a real receiver transaction exercises
a lost acceptance reply. The actual SDK iterator, budget and artifact paths use
synthetic transport. Media relocation/corruption/removal, control-state preservation,
equal hashes across runs, counter/clock edges and local health isolation are covered.
No account/login/network is used. Future control/recovery snapshots are labeled fixtures;
positive timing eligibility and the next live gate remain their later stages.


### Test 26: backfill completion (Stage 4, offline)

```bash
python -m tgdata.smoke_tests.test_26_backfill_completion
```

Exercises empty/final completion, declared fresh/imported scope, failed full-batch
follow-up and confirmed ambiguous writes. The real SQLite matrix includes exceptions
and malformed replies before/after commit, absent/old/newer/corrupt/unreadable read-back,
no-send admission uncertainty, cancellation and original source-prefix exceptions.
Owned processes exit immediately before/after actual create/publication/empty-completion/
final-ack commits. Reopen checks owed work, unresolved attempts and durable completion.
Sockets are blocked; source replies are synthetic through Telethon 1.45.0. Seeded
operator states test preservation only; live Gate B is a separate required execution.


### Test 27: backfill pacing and recovery (Stage 5, offline)

```bash
python -m tgdata.smoke_tests.test_27_backfill_pacing
```

Exercises positive/zero/sub-microsecond pacing, independent UTC/monotonic evidence,
early/late acknowledgment, restart and nonblocking waits. Actual recovery methods
check quiescence and exact run/attempt/command/control identity, preserve known ends
or create one conservative unknown-end interval, and recognize lost replies without
refreshing it. Real SQLite process exits surround recovery commits; concurrent recovery,
newer attempts, wrong/stale context, clock failures and original error provenance are
covered. Actual SDK/budget code uses synthetic transport to verify prefixes, indefinite/
expired hints, account changes and retained cancelled charges. Sockets are blocked.
A short real elapsed-time case is local evidence; it does not pass live Gate C.


### Test 28: backfill operator controls (Stage 6, offline)

```bash
python -m tgdata.smoke_tests.test_28_backfill_controls
```

Runs actual pause/resume/cancel/abandon transitions with SQLite and the real SDK over
synthetic transport. Covers exact command retries, no-change decisions, stale contexts,
opposing controls and delayed replies; controls during admission/source/publication;
both final-ack/cancel orders; explicit retirement and equal-hash successor isolation.
Near-limit revisions preserve owed settlement/ack capacity. Actual SQLite close failures
and process exits exercise lost control replies. Controls preserve pacing/budgets and
create no Telegram health evidence. Sockets are blocked. Real timing, actual allowance
exhaustion and owned-worker recovery remain separately measured by mandatory Gate C.


### Test 29: public backfill API and receiver example (Stage 7, offline)

```bash
python -m tgdata.smoke_tests.test_29_backfill_public
python examples/backfill_runs.py --demo
```

Exercises all six TgData operations, typed exports, disabled/malformed configuration,
preserved engine guards/timing, exact retries, local health isolation and source error
provenance. The SDK transport is synthetic; SQLite and receiver transactions are real.
The example exits an owned process after receiver acceptance, reopens/replays without
a source call, deduplicates complete observations, separates daily/history namespaces
and completes after ack. Completed repeats have zero source reads; missing known state
and repeated provisioning refuse. Sockets are blocked. The separate Stage 8 public/live
Gate D passed; this suite itself does not infer Telegram behavior from synthetic inputs.

### Test 30: combined public backfill failures (Stage 8, offline)

```bash
python -m tgdata.smoke_tests.test_30_backfill_integration
```

Fifteen groups combine public operations with real SQLite and Telethon 1.45.0 using
synthetic transport. Owned processes exit before and after commits for creation,
admission, publication, empty completion, acknowledgment, control, recovery,
abandonment and successor creation. Admission uncertainty sends nothing; receiver
transactions precede acknowledgments. Additional histories cover source errors with
failed publication, cancelled replies, late final data, opposing controls, identical
successor batches, missing/corrupt media after acceptance and storage cleanup errors.
Sockets are forbidden. These process tests do not simulate a disk power failure or
certify another backend. Mandatory real public Gate D passed on 2026-10-07 with the
selected SQLite/receiver composition; its feature-branch evidence is recorded in
`devdocs/work/19-backfill-run-lifecycle/validation/gate-d.md`.

### Test 31: existing-access account routing (offline)

```bash
python -m tgdata.smoke_tests.test_31_account_pool
python examples/account_pool.py --demo
```

Forty-six groups exercise the actual Telethon 1.45 factory/request path, budget
ledger, SQLite pool state and daily/backfill facades over synthetic wire replies.
They cover drain/spread, scoped failure/restart, stale identity and changed identity
at admission, duplicate credentials, quota races, canonical groups, timeout prefixes,
secondary health-finalization faults, real overlap/cancellation, uncertain writes, owned process
exits around admission/settlement, exact recovery retries, login reload and source-free
delivery. Native SDK teardown is held to verify repeated cancellation, failed/internal-
cancelled retirement, blocked reuse, successful retry and credential preservation.
Controlled reader-finalizer faults check actual child settlement before another
source or shutdown; context-exit tests distinguish caller cancellation from cleanup
errors. An older cancellation-hierarchy fixture is not a native Python3.7 run.
Sockets are blocked. Three legacy live skips elsewhere are not evidence
for this suite; #17's two-account live gate remains pending.


### Test 39: account-pool operation and storage lifetime (offline)

```bash
python -m tgdata.smoke_tests.test_39_pool_lifecycle
```

48 groups use the actual pool, Telethon 1.45, ReadBudget and SQLite progress stores.
They retain the prior 37 counterexample/control groups and add source/pool/daily/
backfill storage histories before and after real commits, held provider finalizers
under repeated caller cancellation, source-free replay/ack, exact account/backfill
recovery, 45 same-pool provider control refusals, pre-start cancellation and synchronous
session load interruption. They assert data, durable state, charges, source traffic
and task completion separately. Bounded passive event capture and ordinary TgData
callback controls are included. `pool_storage_cases.py` supplies the additional
actual-component histories; no helper supplies source results or permission receipts.

The suite is the permanent form of the full prebuild composition, run on Python 3.11
with sockets blocked. Cancellation-count instrumentation is test-only, not a runtime
compatibility dependency. A parent watchdog is used by the recorded prebuild/full
verification runners; an unresponsive child is failure, not proof of cleanup.
Two-account live qualification remains pending.

### Test 40: caller-owned pool data and invocation completion (offline)

```bash
python -m tgdata.smoke_tests.test_40_pool_outcomes
```

25 groups exercise the real pool, Telethon 1.45, SQLite stores, ReadBudget, downloads
and progress engines with controlled replies and blocked sockets. They preserve the
17 public-ownership prebuild groups and eight earlier review controls. Cases cover
required one-shot captures, prestart and repeated cancellation, immutable snapshots,
early page/media/monitor/store visibility, direct/shield/gather/timeout and late
observers, application continuation after the library call, stale stop requests,
progress publication after source closure, paired write failures, exact receipts,
source-free replay, attempt identity/error metadata and bounded retained diagnostics.

Data, signals, real task/client termination, quota and durable state are asserted
separately. A retained capture never supplies a fabricated batch or receipt. Running
snapshots contain complete interrupted data; finalization belongs to the outer public
call. A parent watchdog bounds the complete verification run. These are offline tests
on Python 3.11, not two-account live qualification or native Python 3.7 execution.

### Test 41: explicit step-by-step login (offline)

```bash
python -m tgdata.smoke_tests.test_41_stepwise_login
python examples/stepwise_login.py --demo
```

23 test groups run the actual Telethon 1.45 client, raw auth requests, SRP proof
generation/independent verification, native migration and cleanup, and StoredSession
round-trips with controlled wire replies. Sockets and console input are blocked.
The cases cover restored code/password calls, wrong input, waits, unsupported
interactions, uncertain-result checks without code resend, configured proxy/device
continuity, cancellation at connect/request/cleanup, failed cleanup retention/retry,
native diagnostics, health isolation and explicit final credential publication.
The example keeps all credentials private and performs no real login.

This is offline SDK-composition evidence, not live code-delivery or real-account 2FA
acceptance. Execution uses Python 3.11; native Python 3.7 is not qualified.

### Test 42: observed album assembly (offline)

```bash
python -m tgdata.smoke_tests.test_42_album_assembly
python examples/album_assembly.py --demo
```

57 tests cover partition-independent album revisions, multiple captions, large IDs,
nonadjacent members, singleton/service records, strict immutable serialization,
required prior lookup, conflict/refusal behavior and exact member/UTF-8 bounds.
Actual Telethon 1.45 serialization, history iteration and cached-photo download
compose with the new assembler, SQLite receiver and daily/backfill engines.
Fault histories cover strict reopening, collection separation, competing writers,
transaction rollback, process exits before/after commit, lost acknowledgment,
replay after later album growth, raised limits through restart, cancellation,
budget refusal and available partial data without source receipt authority.

The receiver stores immutable canonical member records in local schema2 and
returns None from both new acceptance and exact confirmation. The20 added histories
cover unchanged byte/member limits on replay, default16MiB inputs, later larger
post views, no merge/post scan/DML on confirmation, integrity refusals, known-v1
and index refusal, byte-exact collection lookup, bounded payload loading, consistent read snapshots, source
publication committed with a lost reply, and real process exits at the byte boundary.

Socket connections are blocked; source responses are synthetic. No live Telegram
completeness, deployed receiver or hardware power-loss guarantee is claimed.
See [the album contract](../../docs/album_assembly.md).

### Test 43: optional photo-trail views (offline)

```bash
python -m tgdata.smoke_tests.test_43_photo_trails
python examples/photo_trails.py --demo
```

53 tests exercise the default-disabled policy, exact photo/user/reply/time rules,
whole follower albums, interleaved users, original-member barriers, late caption
withdrawal and separate folded-post/photo counts. Original records, both media
modes, immutable values, strict/forged serialization, input order/partition
invariance, exact UTF-8 limits and raised 10001-member reload/getters are covered.

Actual Telethon 1.45 values, SQLite and daily/backfill engines compose with the
candidate. Cases include closed-range refusal, missing/corrupt state, exact
collations, metadata preflight, consistent snapshots, read-lock release, zero
view writes, cleanup precedence, original replay after view refusal, source
publication/read failures, cancellation, commit-response loss and child-process
loss after acceptance. The mixed-post chronology case preserves each individual
known sender's timestamps even when the whole post cannot anchor.

Source responses are synthetic and sockets are blocked. These checks do not
claim live intent accuracy, deployed consumer compatibility or physical
power-loss durability. See [the photo-trail contract](../../docs/photo_trails.md).

### Test 44: batch-reader heartbeat (offline)

```bash
python -m tgdata.smoke_tests.test_44_batch_heartbeat
```

31 tests use real Telethon1.45 request/download loops, SQLite and pool sources
with synthetic wire replies and blocked sockets. Slow active downloads outlast
a scaled silence watchdog; stalled chunks still cancel and clean up. Cases cover
messages/window/dialog phases, repeated/cached waits, callback and logger errors,
async callback refusal, cancellation, concurrent/background isolation, budget
charges, source pending/replay, all pool APIs and existing injected readers.
See [the heartbeat contract](../../docs/batch_heartbeat.md).

`python -m tgdata.smoke_tests.test_49_worker_media` checks optional worker media
reads on Telethon 1.45.0. It covers strict boolean/path refusal, trusted directory
loading/lazy creation, actual sequential photo/video downloads and file hashes,
partial results, local failures, quota refresh, cancellation and completed-file
retention after failed replies, and a failed download's record naming
`upload.GetFileRequest`. CLI subprocesses verify config-to-reader forwarding
from a different working directory. All accounts, replies and files are synthetic
or temporary; external sockets are forbidden. Live checks require separate approval.
