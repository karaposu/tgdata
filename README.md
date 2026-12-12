# tgdata

A production-grade Python library for extracting and processing Telegram group and channel messages. Designed for ETL pipelines, data analysis, and archival purposes.

> **New in 0.0.8 — group discovery.** tgdata can now *find* groups and channels, not only read
> them: Telegram's name search, its "similar channels" recommendations, and links mined from
> posts, on the same persistent session, paced, flood-safe and budgeted. Four calls —
> `search_groups`, `similar_groups`, `linked_groups`, `discover_groups` — return candidate rooms
> in the `list_groups` row shape, already usable by `get_messages`. Quick start below under
> [Group discovery](#group-discovery--finding-groups-you-are-not-in); the full guide to using it
> properly is [`devdocs/guides/group_discovery.md`](devdocs/guides/group_discovery.md).

## Features

- 🚀 **Production-Ready**: Built for reliability and scale in ETL pipelines
- 🆔 **Flexible Identification**: Use numeric IDs or usernames (@channelname) for all operations
- 📊 **Efficient Data Extraction**: Fetch messages with automatic rate limit handling
- 🔄 **Incremental Updates**: Fetch only new messages with `after_id` parameter
- 📈 **Progress Tracking**: Monitor long-running operations with real-time progress
- 🔌 **Clean Architecture**: Focused on data extraction with minimal dependencies
- 🛡️ **Robust Error Handling**: Automatic retries with exponential backoff
- 📁 **Multiple Export Formats**: Export to CSV, JSON, or integrate with your data pipeline
- 🔔 **Real-time Updates**: Listen for new messages with event handlers
- ⏱️ **Polling Support**: Poll for new messages at configurable intervals
- 🎯 **Batch Processing**: Handle large groups with configurable batch sizes and delays
- 🖼️ **Media Detection & Download**: Flag photos/videos per message (no download needed) and pull the files on demand or during the fetch
- 🔎 **Group Discovery**: Find rooms you are not in — Telegram's name search, its "similar channels", and links mined from posts — paced, flood-safe, budgeted
- 🛡️ **Proxy Support**: An optional per-account SOCKS5/SOCKS4/HTTP proxy for every connection, with `require_proxy` and no silent fallback to a direct line
- 🪪 **Fixed Device Identity**: Optionally pin the device model, system and app version an account presents, so it looks the same from every machine and after Telethon upgrades
- 🩺 **Account Health Events**: Every wait, logout, ban, restriction or lost group is reported as a plain-data event — through one callback, a log line and a per-account summary — and "ok" when it ends
- **Per-account read budgets**: An optional shared SQLite ledger limits message pulls over a rolling 24 hours, with persistent warm-up steps and recoverable partial results
- **Versioned message batches**: Read bounded raw snapshots with canonical JSON, replayable batch IDs, safe continuation cursors and optional content-addressed media
- **Album assembly across batches**: Combine observed album members into stable post revisions, preserving every caption and media reference with explicit caller-owned persistence
- **Optional photo trails**: Associate a user's following photo-only posts in a provisional view, retaining all originals and explicit heuristic provenance
- **Durable daily continuation**: Keep per-group progress and pending batches in a pluggable store, replay after restart, and advance only after explicit acknowledgment
- **Reading worker**: Run a serial process that accepts explicit-account JSON jobs for batches, group lookup, access checks and joining, with correlated health replies

- **Account routing and failover**: An optional pool chooses among distinct existing accounts, enforces their budgets and preserves daily/backfill delivery; automatic joining is excluded

## Installation

```bash
pip install tgdata
```

## Reading worker

Run `python -m tgdata.worker --config worker.json` to accept serial JSON-line
jobs for an explicitly selected account: read a message batch, look up a group,
check access or join. The worker reuses existing sessions, proxy/device settings
and provisioned budgets, verifies the account for each job, and returns correlated
results and health events. It never requests a login code or retries a lost job.

See [the worker protocol and setup](docs/worker.md) for Telethon 1.45.0, inventory,
reply/exit semantics and session-store bootstrap. Try
`python examples/reading_worker.py --demo` for an offline process demonstration.
Scheduling, result storage and continuation acknowledgments stay with the caller.

**When a read fails or hangs**, the worker says more:
- **Flood waits on files** produce health frames, as they do on history requests.
- **A dropped connection** names where it happened in its error, as `failed_at`: the
  request, the data centre and the connection.
- **An optional log.** `"diagnostics_log": "<file>"` in the manifest turns on
  sanitised JSON lines covering jobs, connects, every request and every file. They
  never hold message text, file references, credentials, proxy addresses or IPs.

See "Diagnostics log" in [docs/worker.md](docs/worker.md).

## Authentication

Use terminal login for a local first run, or the explicit `LoginFlow` API for
an application that collects the phone, code and optional password itself.

1. get telegram development credentials in telegram API Development Tools from [https://my.telegram.org/apps](https://my.telegram.org/apps)

2. Create a `config.ini` file with your Telegram API credentials like this:

```ini
[Telegram]

# you can get telegram development credentials in telegram API Development Tools
api_id = 1234566
api_hash = a24adjfakjdfakjshdflkajsbdflk
phone = +905064004949 # use full phone number including + and country code

# Where the Telethon session lives (".session" is appended automatically).
# Use an ABSOLUTE path — a bare name creates the file in whatever directory
# the process happens to run from. Do not quote values: INI values are raw
# text, so quotes become part of the value (tgdata strips them defensively
# since 0.0.4, but don't rely on it).
session_file = /absolute/path/to/my_session
```

**Session naming precedence** (since 0.0.4): an explicit `session_file`
always wins. A legacy `username` key is used as the session name only when
no `session_file` is set — configs that relied on username-named sessions
keep working, but new configs should set `session_file` and omit `username`
(it plays no part in authentication).

### Logging in

For a deliberate terminal login that saves the configured native session, run:

```bash
tgdata-login --config config.ini
# Re-login at an existing destination, with explicit replacement confirmation:
tgdata-login --config config.ini --replace
```

The command reuses `LoginFlow`, hides phone/code/password input and saves a native
`.session` file for ordinary readers. Replacement requires stopped readers;
failed saves never trigger another code request automatically. See
[terminal login](docs/terminal_login.md) for destination rules, safe retry,
publication uncertainty, supported local POSIX filesystems and exit codes.

The existing reader's first-run login behavior also remains available:

The first run of a new session, started by hand in a terminal, asks for the
code Telegram sends you. After that, tgdata never asks Telegram for a login
code on its own: before connecting it checks with Telegram whether the session
is logged in, and if it is not, it raises `AuthRequiredError` instead of
prompting.

- `.reason` is Telegram's own name for the problem — `AUTH_KEY_UNREGISTERED`
  or `SESSION_REVOKED` when Telegram logged the account out,
  `USER_DEACTIVATED_BAN` when it is banned. `.banned` is true when logging in
  again cannot help.
- To log back in after Telegram logged the account out, run once by hand in a
  terminal with `TgData("config.ini", interactive_login=True)`.
  `interactive_login=False` forbids even the first-run prompt.
- A background job should stop and alert someone on `AuthRequiredError`.
  Retrying cannot log it back in — and, unlike before, it no longer sends the
  owner a fresh login code on every retry.

### Step-by-step login without console prompts

`LoginFlow` lets your application supply each input in a separate call:

```python
from tgdata import LoginFlow

flow = LoginFlow("config.ini")
status = await flow.start(phone)              # Deliberately requests one code.
status = await flow.submit_code(code)
if status.step == "password":
    status = await flow.submit_password(password)
if status.step == "complete" and not status.cleanup_pending:
    # session_name must equal the configured session_file store key.
    store.save(session_name, flow.session_data)
```

Inspect `status` after every call: waits, expired codes and unsupported Telegram
interactions need application handling. The flow uses the configured proxy and
device settings and never loads or replaces an existing session automatically.
The application saves the finished credential explicitly.

You can keep the flow in memory or store `flow.export_state()` privately and
restore it with `LoginFlow("config.ini", state=saved_state)`. Use only the latest
state with one owner at a time. The state is secret, not a browser token; restoring
it does not make an interrupted request safe to repeat. See the
[login guide](docs/stepwise_login.md) for errors, cancellation, cleanup and
session-store integration. Qualified offline against Telethon 1.45.0; live code
delivery and password acceptance remain unqualified.

### Keeping sessions out of files

Pass a store once to keep each account's session in your application's storage:

```python
import sqlite3
from tgdata import TgData

class SessionStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS sessions "
                "(name TEXT PRIMARY KEY, data TEXT NOT NULL)"
            )

    def load(self, name):
        row = self.db.execute(
            "SELECT data FROM sessions WHERE name = ?", (name,)
        ).fetchone()
        return row[0] if row else None

    def save(self, name, data):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO sessions (name, data) VALUES (?, ?)",
                (name, data),
            )

    def delete(self, name):            # optional; used on Telegram log-out
        with self.db:
            self.db.execute("DELETE FROM sessions WHERE name = ?", (name,))

store = SessionStore("accounts.sqlite3")
tg = TgData("config.ini", session_store=store)
# Use tg as usual. When finished, await tg.close(), then store.db.close().
```

This example keeps sessions in a small SQLite table across restarts. Supply
your own store to use another database or storage service. The methods are
synchronous, not `async def`, and run on the
event loop: keep them quick, for example with a local database or an in-memory
cache that writes behind. tgdata ships no storage backend.

- **Names:** `session_file` is the store key, used as configured; no `.session`
  suffix is added. The existing fallback to `username`, then `telegram_session`,
  still applies. Persistent and short-lived clients share that name; pool
  connections use `<name>_1`, `<name>_2`, and so on.
- **Contents:** one opaque, versioned string containing the login key, data
  centre, update states, groups and channels with their access hashes, and the
  account's own identity rows. Message senders are excluded from this session
  cache. The temporary key and sent-file cache are not persisted.
- **Keep the string as text.** It is not Telethon's `StringSession` format or a
  JSON document for the store to interpret. Its encoding is not encryption;
  access control and any encryption belong to your store.
- **Save points:** whenever Telethon saves (connect, data-centre changes, new
  login keys, and periodically while connected), plus disconnect/`close()`.
  Unchanged state causes no write. Always close the client when finished.
- **Failures:** a store load error or unreadable saved string raises before a
  connection opens. A failed save is logged at ERROR and retried at the next
  save point; failed deletes are logged too. Save/delete logs contain the
  session name and error type, never the error text or traceback, which could
  contain the login key.
- **Two clients:** with the same login, the later save wins for the cache.
  Before a changed save or deletion, a client re-reads the stored key. If it
  changed or was removed, the client skips the mutation and warns once. Logging
  out an older client therefore preserves a newer login saved by another client.
  This check and save are separate operations, not an atomic guarantee across
  processes. Telethon's session copies for side connections stay in memory and
  never write to the store.
- **Login rules stay the same:** `None` from `load` means a new session; an
  existing session that Telegram logged out still raises `AuthRequiredError`.
  If `delete` is provided, Telegram log-out removes the stored record only when
  it still holds the login that client last loaded or saved.

Without `session_store`, existing `.session` files work exactly as before.
There is no automatic migration from files to a store. This option is designed
and tested against Telethon 1.45.0.

### Connecting through a proxy (optional)

With no `proxy` key, tgdata connects directly, exactly as before. Add one, and
**every** connection to Telegram goes through it — the persistent client, each
pool connection, and every short lookup. All of them are built by one function
in the connection engine, so there is no second way in.

```ini
[Telegram]
api_id = 1234566
api_hash = a24adjfakjdfakjshdflkajsbdflk
session_file = /absolute/path/to/my_session
proxy = socks5://user:password@203.0.113.7:1080
require_proxy = true
```

- **Forms:** `socks5://host:port`, `socks5://user:pass@host:port`,
  `socks4://…`, `http://…` (an HTTP CONNECT proxy). Percent-encode special
  characters in the user name or password (`@` as `%40`, `:` as `%3A`).
- **`require_proxy = true`** refuses to connect when no proxy is configured.
  Use it on accounts that must never touch Telegram from the machine's own
  IP.
- **No fallback, ever.** A malformed URL, a missing proxy library, or
  `require_proxy` without a proxy raises `tgdata.ProxyConfigError` before any
  connection opens. Nothing retries without the proxy.
- **A proxy that does not open the tunnel says why.** The connect raises
  `tgdata.ProxyRefusedError`, which is still a `ConnectionError`, after Telethon's
  usual retries. Its attributes:
  - `proxy_type`: `http`, `socks5` or `socks4`;
  - `proxy_failure`: `refused`, `unreachable` or `timed_out`;
  - `proxy_status`: the HTTP status, or the SOCKS reply code;
  - `proxy_reason`: the proxy's answer in full, as python-socks reports it. It is
    untrusted text.

  The error never carries the proxy's address or credentials. The worker reports it
  as `proxy_error`, and the account pool as the outcome `proxy`.

  ```python
  try:
      batch = await tg.get_message_batch("@channelname", after_id=100)
  except tgdata.ProxyRefusedError as e:
      print(e.proxy_failure, e.proxy_status, e.proxy_reason)   # refused 407 Proxy Authentication Required
  ```

  Only a connect reports it. A connection opened in the middle of a read (a
  download from another data centre) still fails that read with a plain
  `ConnectionError`. This needs python-socks, which the extra below installs.
- **Install the extra:** `pip install 'tgdata[proxy]'`, which pulls in
  `python-socks[asyncio]`.
- **Logs and health checks show the proxy masked**
  (`socks5://user:***@203.0.113.7:1080`); the password never appears in a
  log line or a repr. The engine logs once whether connections are direct or
  via a proxy.
- **Not supported:** MTProto proxies (`tg://proxy?…`, `t.me/proxy?…`); they
  are refused with a clear error.
- One `proxy` per config file, and the account pool has one config per
  account, so each account gets its own proxy.
- An existing session keeps working through a proxy; a session file is not
  tied to an IP.

### Connecting through Telegram's WebSocket door (optional)

By default, tgdata (through Telethon) connects to each Telegram data centre by
**IP address**. Some proxies send a connection out from an account's assigned
exit address only when the target is a **hostname**. For those, set the account's
network transport to Telegram's WebSocket door, which is reached by name:

```ini
[Telegram]
api_id = 1234566
api_hash = a24adjfakjdfakjshdflkajsbdflk
session_file = /absolute/path/to/my_session
proxy = http://user:password@proxy.example:8080
transport = websocket
```

**How it connects.**
- Every connection the account opens goes to
  `wss://<name>.web.telegram.org/apiws`: login, reads, downloads from other data
  centres, owned operations, the account pool, the worker, and every reconnect.
- The names are `pluto`, `venus`, `aurora`, `vesta` and `flora` (`.web.telegram.org`),
  for data centres 1–5. They are chosen when each connection is built.
- **Never an IP, and no fallback.** A data centre with no known name is an error,
  never a guess, and nothing falls back to the ordinary connection.

**What the proxy must allow:** a tunnel to `*.web.telegram.org:443`, by HTTP CONNECT
or SOCKS. tgdata always asks the proxy to resolve names (SOCKS4 is sent as
SOCKS4a). `pip install 'tgdata[proxy]'` is needed for every proxy kind, `http://`
included.

**Inside the tunnel:**
- TLS to the hostname, with the certificate verified against the system's trust
  store;
- a WebSocket upgrade, `GET /apiws` with `Sec-WebSocket-Protocol: binary` and no
  `Origin` header;
- Telethon's own obfuscated transport, carried in binary frames.

**What stays as it is:**
- session files, the device identity, and every other setting;
- `require_proxy`. With no proxy, the transport connects directly, by name, from
  the machine's own address.
- The default is `transport = tcp`, exactly the behaviour before this option
  existed.

**Failures:**
- **`tgdata.TransportConfigError`** stops at once: it is never retried when
  connecting. After a dropped connection, Telethon's own reconnect loop may try a
  few times, logging each attempt, before giving up. It covers an
  unknown `transport` value, a data centre with no WebSocket name, and a certificate
  that does not verify (a proxy that intercepts TLS, or a missing trust store). It is
  a `ProxyConfigError`, so polling stops on it, the worker reports a
  `configuration_error`, and the account pool stops the account.
- **Anything else** — a refused upgrade, a reset, the door closing the connection —
  is a `ConnectionError`, retried like any network failure.
- **Discovery** waits out connect errors until its `max_offline` limit, as it does for
  any connection error.

**Confirming it is active:**
- the engine logs once "…, over Telegram's WebSocket transport by hostname";
- `health_check()['transport']` is `'websocket'`;
- with Telethon's INFO logging on, every connection appears as
  `Connecting to vesta.web.telegram.org:443/WebSocket...`. That line never shows
  an IP.

**Expect reconnects.** Connections through the door have been seen cut every few
minutes, even with Telethon's keep-alive pings running.
- An ordinary `TgData` client reconnects on its own, by name.
- Strict clients never reconnect in the middle of an operation: owned operations,
  `AccountPool` sources and the stepwise login. A request after a cut fails as a
  retryable transport error, and the client reconnects on its next use. A pool
  account takes a `transport` outcome and the 30 s default cooldown.

**Verified on Telethon 1.45.0.** The transport relies on Telethon's connection
internals. After any Telethon upgrade, run the canary:
`python -m tgdata.smoke_tests.test_50_websocket_transport`.

**Risks to accept:**
- **The names are not published by Telegram,** and could change. A renamed endpoint
  looks exactly like an outage: every attempt fails at the proxy's name lookup.
- **Telegram's treatment of an account** whose earlier sessions came from a desktop
  app, and which now arrives through the web transport, is not documented.
- **The web relays may have rate limits of their own.**
- **A login key made over the ordinary connection** worked over the door in a live
  check (2026-11-26). Keys belong to a data centre, not to a transport.
- **A policy refusal could look like an account problem.** If Telegram ever refuses
  the web transport with an error on the first request, the health events could
  report it as `unclassified`. Compare against `transport = tcp` before reading it as
  an account verdict.

### A fixed device identity (optional)

Every connection tells Telegram what device it is running on — a device
model, a system version, an app version and language codes. Telegram shows
them in the account's active-sessions list. Unless you pin them, Telethon
derives them from the machine and from its own version, so the same account
presents a different device on another machine, after an OS update, and after
every Telethon upgrade. On a Mac today that is `arm64`, `25.6.0`, `1.40.0`.

Pin them in the account's config, and every connection presents exactly
that, from any machine:

```ini
[Telegram]
device_model = PC 64bit
system_version = Windows 11
app_version = 4.16.8 x64
lang_code = en
system_lang_code = en
```

- **All five keys are optional.** No keys means Telethon's defaults, exactly
  as before; a key you leave out keeps its default. `lang_code` alone also
  sets `system_lang_code`. Values may contain spaces; quotes and an inline
  `; comment` are stripped.
- **You can add it later.** The identity is sent on every connection, not
  only at login, so an existing session picks it up on its next connection —
  no new login.
- **To keep what an account shows today**, pin its current values instead of
  inventing new ones (switching identity is itself a visible change). Run
  this on the machine the account normally runs on and paste the output into
  its config:

```python
print(TgData("config.ini").device_identity()['config_lines'])
```

  `device_identity()` needs no network and no session; it also returns the
  presented values and which ones are pinned. `health_check()` reports the
  presented identity too.
- Whether Telegram cares about a changing identity has not been measured;
  pinning is a precaution for accounts that move between machines.


## Per-account read budgets

Pass a `ReadBudget` to limit explicit message pulls across jobs for the same
Telegram account. Every persistent, pooled and short-lived client built by
that `TgData` uses it. Without `read_budget`, existing behavior is unchanged.

```python
import asyncio
from tgdata import TgData, ReadBudget, ReadBudgetExceeded

async def main():
    budget = ReadBudget("/absolute/path/read-budgets.sqlite3")
    tg = TgData("config.ini", read_budget=budget)
    try:
        # Policy setup: get the authenticated account ID using metadata only.
        client = await tg.connection_engine.get_client()
        me = await client.get_me()
        budget.configure(
            account_id=me.id,
            daily_limit=2000,
            warmup=[(0, 100), (2, 300), (7, 2000)],
        )

        try:
            messages = await tg.get_messages("@channelname", limit=2000)
        except ReadBudgetExceeded as error:
            messages = error.partial_result
            print(error.status.to_dict())
            print("Retry after seconds:", error.retry_after)

        if messages is not None:
            print(messages)
        print((await tg.get_read_budget()).to_dict())
    finally:
        await tg.close()

asyncio.run(main())
```

The numbers above illustrate configuration; they are **not Telegram-safe rate
recommendations**. Warm-up days are completed 24-hour periods since enrollment,
not calendar days. The example starts at 100, rises to 300 after two days, and
to 2,000 after seven. Without `warmup`, the full `daily_limit` applies immediately.
A zero cap pauses reads. A curve starts at day zero, has unique nonnegative
integer days and nondecreasing caps, and never exceeds `daily_limit`.

`configure()` deliberately replaces the limit and curve, while retaining usage
and the original start time. Omit it in later jobs to keep the stored policy.
Pass `started_at` explicitly to set a known enrollment time: a timezone-aware
datetime or UTC timestamp, no later than now. The last curve cap continues
until the policy changes; it does not automatically rise to `daily_limit`.

- **Shared identity and storage:** use the same SQLite file on the same host
  for every reader that should share an allowance. Keys are authenticated
  Telegram account IDs, not session names or pool suffixes. Different accounts
  have separate policies. A missing policy stops message reads. The parent
  directory must exist; `:memory:` is not supported. The ledger stores account
  IDs, policies and counters, never login keys or message content.
- **What spends the allowance:** history, message search, replies, explicit
  message-ID lookups, discovery post reading, and message re-fetches during
  media operations. Repeated reads, service/empty message slots and messages
  later filtered out still count. A count operation that fetches a message
  counts too. User/group/dialog metadata and incidental dialog previews,
  passive updates and update recovery, and downloading file bytes are excluded.
- **When it counts:** before each actual send, tgdata reserves the request's
  maximum number of messages. Successful replies settle to the returned slot
  count and release unused capacity. Failed, cancelled or crashed attempts
  retain their full claim; each retry needs another reservation. Cached flood
  waits do not spend capacity before a send. An oversized reply is charged at
  its actual count and raises a local error.
- **Rolling expiry:** each claim expires 24 hours after its send admission,
  regardless of when the reply arrives. There is no midnight reset. A persisted
  clock high-water mark prevents backward clock changes from restoring spent
  capacity. Keep the host clock accurate; forward jumps advance expiry and
  warm-up. No SQLite transaction stays open while awaiting Telegram. Operations
  are synchronous and normally short, but contention can block the event loop
  for up to the five-second SQLite busy timeout before raising.
- **Status and stopping:** `budget.status(account_id)` is local;
  `await tg.get_read_budget()` verifies the active account and returns its
  status, or `None` without connecting when disabled. `used` includes outstanding
  `reserved` capacity; `remaining` is the available allowance. `to_dict()` adds
  ISO timestamps and `retry_after` for one message. An exhaustion exception
  also has `requested`, `account_id`, `next_available_at` and `retry_after` for
  that request. Retry times are estimates assuming no new claims or policy
  changes; `None` means a smaller request or policy change is needed.
- **Partial results:** fetch/search/discovery errors carry the processed
  DataFrame in `partial_result`; media-by-ID errors carry completed entries
  in a dictionary. Batch callbacks may already have seen some of those rows.
  Polling delivers and deduplicates its partial frame, then raises exhaustion
  instead of automatically retrying. Other `ReadBudgetError` subclasses also
  stop polling. These are local policy/storage errors, not Telegram health
  verdicts; actual Telegram errors keep their existing health reporting.
- **Request boundaries:** history/search pages shrink to the available
  allowance while preserving their cursors. ID chunks and raw request bounds
  are not silently truncated, so a chunk larger than the remaining allowance
  is refused. Use smaller ID lists when needed. Unbounded or unsupported raw
  message-returning calls and message-bearing batches raise
  `UnsupportedBudgetRequest`; metadata-only batches still work. Supported
  invoke wrappers retain the inner message bound.
- **Identity verification:** each message send uses a fresh Telegram self
  lookup, including retries; page sizing and status can add another lookup.
  Cached session identities are not billing authority. Storage/configuration
  errors fail closed before further message sends; failed settlement retains
  the prior full claim. Clients created separately, other ledger files and
  direct use of private transport internals are outside this guard.

The budget suite exercises real Telethon request/iterator code with scripted
replies on 1.45.0. It does not test live Telegram response bounds or
whether any chosen limit prevents account restrictions.

### Joining with an account allowance

`JoinBudget` provides persistent per-account policy and status for admitted join
attempts in a rolling 24-hour window. Provision explicitly with
`JoinBudget("allowances.sqlite3", create=True)`, then reopen without `create=True`
in later jobs. `configure(account_id, daily_limit)` retains spent allowance;
zero pauses admission. `status(account_id).to_dict()` returns a local snapshot.

Pass that ledger to `TgData(config_path, join_budget=budget)` and call
`await tg.join_group(target, account_id=expected_numeric_id)`. A temporary client
verifies the account, resolves the target, and claims one attempt immediately before
each new SDK join/import send. Known membership or a known payment requirement
returns without a mutation or charge. Failed or interrupted admitted attempts are
not refunded.

The portable result distinguishes `joined`, `already_joined`, `requested`,
`payment_required` and `interaction_required`. Its group metadata is from preflight;
joining does not prove history access. Payments and bot interactions are left to the
caller. The join guard applies to this operation; raw clients remain outside it.
See [joining and outcomes](docs/group_joining.md) and
[the allowance contract](docs/join_budget.md) for configuration and failure behavior.

## Account routing and failover

Use `AccountPool` when tgdata should choose among distinct, already logged-in accounts
for a group read. Supply account configurations, existing budget policies, canonical
groups and persistent pool state. It supports raw batches and existing daily/backfill
operations. Plain `TgData` connection pooling still means sessions of one account.

```python
from tgdata import (
    AccountPool, PoolAccount, PoolGroup, PoolReadCapture,
    ReadBudget, SQLiteAccountPoolStore,
)

pool = AccountPool(
    [PoolAccount(111111, "account-a.ini"), PoolAccount(222222, "account-b.ini")],
    [PoolGroup(-1001234567890, "@my_existing_group")],
    read_budget=ReadBudget("existing-read-budgets.sqlite3"),
    state_store=SQLiteAccountPoolStore("existing-pool.sqlite3", create=False),
)
capture = PoolReadCapture()  # Keep this reference outside the awaited read.
try:
    result = await pool.read(-1001234567890, capture=capture, after_id=500, limit=100)
    print(result.account_id, result.batch.batch_id)
finally:
    snapshot = capture.snapshot()  # Available complete records also survive failure/cancellation.
    await pool.close()
```

Pool `read`, `get_message_batch`, `sync_group` and `prepare_backfill` require a new
`capture=` for each call, including stored replay. Its synchronous `snapshot()` returns
immutable state and available data independently of exceptions or asyncio wrappers.
While the call is running, its batch contains only complete records with an
`interrupted` stop reason. Final success preserves the actual batch; errors and
cancellation preserve the complete interrupted prefix. A snapshot is not an
acknowledgment receipt. Ordinary `TgData` calls keep their signatures.

For first provisioning, create a new pool store and explicitly call `initialize()`;
do not recreate missing known state on restart. Completed partial batches stop failover
so their data can be delivered first. Unknown attempts require explicit recovery.
No eligible account raises structured `PoolUnavailable`, not empty history.

The adapter requires Telethon **1.45.0**, one owning process and exclusive sessions.
It never joins or prompts. Results describe the selected account's visible history.
Cancellation waits for the call's owned source/storage work to settle. Closing the
pool joins its own operation and retires clients without waiting for unrelated
application work after that operation ends. A daily/backfill publication can still
be running under its caller; its capture becomes final when that public call ends.
Provider-owned interruption is a local storage error, not caller cancellation.
Completed data remains available through the retained capture without implying a
durable receipt. Captures are kept in memory; existing progress stores govern replay.
Failed client retirement blocks reuse until an explicit recheck or close succeeds.
Use synchronous `pool.drain_health_events()` for bounded passive health observations;
AccountPool does not accept application health callbacks.
Offline tests pass; two-account live qualification remains pending. See
[Account pools](docs/account_pool.md) for selection, recovery and delivery contracts.
Run the offline example with `python examples/account_pool.py --demo`.

## Quick Start

### List All Group Chats 

This is required for finding chat id for the chat of interest. 

```python
from tgdata import TgData
import asyncio

async def main():
    # Initialize the client
    tg = TgData("config.ini")
    
    # List available groups and channels
    groups = await tg.list_groups()

    print(groups)

```

Outputs:

```
Python Devs 10012312313
```

### Look up a group and check access

Use an expected numeric Telegram account ID for a short-lived, read-only observation:

```python
async with TgData("config.ini", interactive_login=False) as tg:
    access = await tg.check_group_access("@example_group", account_id=123456789)
    print(access.status)  # readable, denied, or unprobed
    if access.lookup is not None:
        print(access.group.title, access.member)
```

`check_group_access` includes lookup details and probes at most one message of history
through the existing read budget. `lookup_group(target, account_id=...)` returns only
metadata and membership hints, without reading history. Both verify the actual account,
close their temporary client, and never log in or join. Operational failures still raise;
`unprobed` means there was no usable peer, and `denied` means a classified Telegram refusal.

Handles, supported Telegram links and deterministic numeric references are accepted.
Numeric channel IDs need a cached access hash. Readability is distinct from membership
and does not promise future access. See [the group-operations contract](docs/group_operations.md)
for input rules, result fields, errors, budget costs and the known SDK cache limitation.

### Richer group profiles

`await tg.get_group_profile("@example_group", account_id=expected_id, pinned_limit=5)`
returns the description, available member/online counts and a bounded pinned-message
observation. Pins default off; the explicit limit is 1–100 and uses the existing
read budget. Returned IDs/text/dates, coverage status, count accuracy and separate
observation times distinguish empty, limited, unavailable and failed reads.

The method verifies the account and closes its temporary client. Optional pin
failures raise their original error with completed metadata on `partial_result`
when supported. Profile success makes no general history-access claim. See
[group profiles](docs/group_profiles.md) for fields, errors and heartbeat support.

### Activity and engagement measurement

`await tg.measure_group_activity("@example_group", account_id=expected_id,
start_date=start, end_date=end, max_messages=3000)` returns raw message observations,
daily activity, author counts and views/reactions/forwards/replies distributions.
Dates are explicit aware datetimes; the publication window includes start and excludes end.

Check `coverage_complete` and `stop_reason` before treating the result as a whole-window
measurement. The cap counts every source slot; missing counters remain distinct from
zero. Counters are observed at collection time, and albums count as raw messages.
The operation uses the existing verified account, read allowance, heartbeat and
cleanup policies. See [activity measurement](docs/group_activity.md) for the example,
precise populations, partial failures and visibility limits.

### Group discovery — finding groups you are not in

`list_groups` shows what the account already follows. To find *new* rooms there are three
routes, all returning the same columns as `list_groups` plus `FoundVia` and `FoundBy`.
This is the quick start; the rules for running discovery on a real account without earning
a block — pacing, budgets, resumable runs, reading the output — are in
[`devdocs/guides/group_discovery.md`](devdocs/guides/group_discovery.md).

```python
from tgdata import TgData, build_search_queries

tg = TgData("config.ini")

# 1. Telegram's global search — matches room NAMES and @usernames only, never post text
df = await tg.search_groups("Анталия аренда")

# 2. Telegram's "similar channels" — rooms whose subscribers overlap the seeds', no keyword needed
df = await tg.similar_groups(["@antalyadaa", "@sprout_antalya"], rounds=2)

# 3. t.me links found in a room's recent posts — usernames only (free), or resolved
df = await tg.linked_groups(group_id, posts=100, resolve=False)

# All three on one session, deduplicated by id, in cost order
df = await tg.discover_groups(
    seeds=["@antalyadaa"],
    queries=build_search_queries(["Анталия", "Antalya"], topics=["чат", "аренда", "новости"],
                                 prefixes=["Турция"]),
    mine_links=True,
    heartbeat=lambda phase: print(phase),      # liveness ticks: search / similar / links / pause / flood-wait Ns
    found_callback=lambda row: rows.append(row),  # each room as it is found — persist as you go
)
```

**The name-only rule.** Telegram's search matches names and @usernames, never what a room
posts. A perfect room under an unrelated name is invisible to every query — that is what
`similar_groups` and `linked_groups` are for. Rooms name themselves "place + topic", so
`build_search_queries` combines your place spellings with topic words, in both word orders.

| Column | Meaning |
|---|---|
| `GroupID` … `ParticipantsCount` | the `list_groups` columns; `ParticipantsCount` is present on search and similar-channel results, absent (`NA`) on rooms resolved from links — Telegram's lookup reply does not carry it |
| `FoundVia` | `search` · `similar` · `link` — the cheapest route that found the room |
| `FoundBy` | the query, the seed's `@name`, or the source room |

Unresolved link rows carry only `Username`/`Identifier`; `GroupID` and the flags are `NA`
(the columns are nullable, so dtypes never drift). Every row with an id is already usable
by `get_messages(row['GroupID'])` — Telegram results land in the session cache with their
access hash, no dialog sync needed.

**Pacing and waits.** Every request is followed by `pace` seconds (default 2, the proven
pace for a personal account). A rate-limit wait up to `max_flood_wait` is obeyed exactly,
with heartbeat ticks so a watchdog sees life; a longer one raises `DiscoveryInterrupted`,
which carries `.found` (everything collected so far) and `.retry_after`. Two steps keep
Telethon's own handling: reading a room's posts for links, and the dialog sync for a numeric
id — a wait of up to a minute there is slept without ticks. A dropped connection
is waited out up to `max_offline` and the same request retried. Nothing found is ever lost.

**The budget.** Resolving a username to a room is the request Telegram punishes hardest —
a production account lost 8 and 21 hours of lookups to it. So every call has `max_resolve`
(default 100), `discover_groups` mines links from the first `link_sources` rooms only
(default 50), `resolve_links` is off by default (mined names come back as text, which costs
nothing), and a wait on a lookup is skipped or stopped, never waited out — for a
`linked_groups` source it ends the call with `DiscoveryInterrupted`. A truncating cap
logs a warning telling you which parameter lifts it.

**Similar channels** work on channels and megagroups, not basic groups; two rounds by
default (a third drifts off topic); the seeds themselves are never returned. Yield depends
on the account — a Premium account got 64 recommendations from one seed, a normal account
reportedly about 10.

**Links** are read from the visible text, from hyperlinked text (where channels put nearly
all of them) and from URL buttons. Accepted: `t.me/name`, `t.me/name/123`, `t.me/s/name`,
`t.me/boost/name`, `telegram.me/name`. Skipped: invite links (`t.me/+…`), `t.me/c/…`,
reserved paths, and bots (`…bot`). Discovery reads; it never joins.


### Get all messages of a chat 

You can use either the numeric chat ID or the username (if the chat has one).

**Note:** For large groups (2500+ messages), use batch processing with rate limit protection. 


```python
from tgdata import TgData
import asyncio

async def main():
    # Initialize the client
    tg = TgData("config.ini")

    # Fetch messages using numeric ID
    messages = await tg.get_messages(
        group_id=-1001234567890,  # Numeric ID
        limit=1000,
        with_progress=True
    )
    
    # OR using username (if the chat has one)
    messages = await tg.get_messages(
        group_id="@channelname",  # Username with @
        limit=1000,
        with_progress=True
    )
    
    # Export to CSV
    tg.export_messages(messages, "messages.csv")

asyncio.run(main())
```

### Get message count of a chat 



```python
from tgdata import TgData
import asyncio

async def main():
    # Initialize the client
    tg = TgData("config.ini")

    # Get count using numeric ID or username
    message_count = await tg.get_message_count(
        group_id=-1001234567890,  # Numeric ID
        # OR: group_id="@channelname"  # Username
    )

    print(message_count)

asyncio.run(main())
```




## Advanced Usage

### Using Usernames vs Numeric IDs

```python
# Both approaches work identically:

# Option 1: Using username (recommended if available)
messages = await tg.get_messages(
    group_id="@channelname",
    limit=100
)

# Option 2: Using numeric ID
messages = await tg.get_messages(
    group_id=-1001234567890,
    limit=100
)
```

A numeric id resolves only if the session can actually see the group. On a
cache miss tgdata syncs the account's chat list once and retries — so fresh
sessions work for groups the account belongs to. If the group still can't be
found it raises `tgdata.GroupAccessError` (the account is not a member, or
the id is wrong) instead of Telethon's generic "Could not find the input
entity" ValueError.

### get_messages with start_date parameter

```python
    tg = TgData("config.ini")
    # Fetch recent messages for ETL processing
    yesterday = datetime.now() - timedelta(days=1)
    messages = await tg.get_messages(
        group_id="@channelname",  # Can use username
        start_date=yesterday,
        with_progress=True
    )
    

```

### Incremental Message Fetching

```python
from tgdata import TgData

async def incremental_fetch():
    tg = TgData("config.ini")
    
    # Get the latest message ID from your storage, or db
    last_processed_id = load_checkpoint()  # Your implementation
    
    # Fetch only messages after that ID
    new_messages = await tg.get_messages(
        group_id="@channelname",  # Can use username or numeric ID
        after_id=last_processed_id
    )

    save_checkpoint(new_messages['MessageId'].max())   # Your implementation


asyncio.run(incremental_fetch())
```

### Stable message batches for storage and delivery

Use `get_message_batch` for a versioned raw snapshot that can be saved and
replayed. It keeps senderless and service messages, reads oldest first after an
exclusive cursor, and uses the same client and optional read budget. Designed
and tested with Telethon **1.45.0**.

```python
from tgdata import TgData, MessageBatch

async def prepare_batch():
    tg = TgData("config.ini")
    try:
        batch = await tg.get_message_batch(
            "@channelname", after_id=100, limit=200,
            download_media_to="out/media",  # omit for references only
        )
        manifest = batch.save("out/batches")
        replay = MessageBatch.from_json(manifest.read_bytes())
        assert replay.batch_id == batch.batch_id
        return manifest, batch.next_after_id
    finally:
        await tg.close()
```

Send the saved batch using `batch_id` for receiver deduplication, and advance
your stored cursor only after acknowledgment. If acknowledgment is lost, replay
that file: a fresh Telegram fetch can produce a different observation. Requested
photo/document files are named by their content hash; saving the manifest does
not copy its media. Blob paths are relative to `out/media` in this example.

Ordinary failures after group resolution carry the completed prefix as a
`MessageBatch` in `error.partial_result` and still raise. `next_after_id` never
passes an unfinished record/file. Local file errors keep their type without
inventing a Telegram health verdict. A secondary cleanup failure is logged by
operation/type and preserves the original error or cancellation; storage that
refuses cleanup may leave a private temporary file. The exact schema, limits,
interruption rules
and delivery protocol are in [Message batch v1](docs/message_batch_v1.md).
A worker read can opt in to keeping a message whose file Telegram refuses, as a
marked record; only such a batch is written as
[version 2](docs/message_batch_v1.md#version-2--files-not-downloaded).

### Albums across message batches

Use the opt-in assembler to keep one logical post as more album members arrive:

```python
from tgdata import album_post_ids, assemble_albums

# In-memory illustration for a new collection; retain these posts across calls.
known_posts = {}
for batch in batches:
    previous = {key: known_posts.get(key) for key in album_post_ids(batch)}
    for post in assemble_albums(batch, previous=previous):
        known_posts[post.post_id] = post
        print(post.post_id, post.revision, post.member_ids)
```

Album IDs include the chat; each post retains all original member records and
captions. Identical replay keeps the same revision. Album membership remains
`unconfirmed`: a batch limit, fixed window or history end cannot prove that every
member was seen. Assembly performs no additional reads and changes no raw batch
hash, cursor or acknowledgment.

For restartable collection, commit the original records and input recognition in
your destination **before** acknowledging the raw delivery. Confirm an already
accepted input from those records without rebuilding a growing album. The SQLite
example's `accept` returns no post payload; `load(post_id)` reads the current view
separately. Do not replace lost destination state with an empty dictionary. The
[album contract](docs/album_assembly.md) explains updates, limits and storage;
`python examples/album_assembly.py --demo` demonstrates SQLite restart and lost-ack
replay without Telegram.

### Batch-reader liveness

Pass a quick synchronous `heartbeat(phase)` to `get_message_batch`, `sync_group`
or `prepare_backfill` (also through AccountPool) to observe message, media-chunk
and request progress. This lets a caller distinguish a slow download from a
silent read. Defaults, batch hashes and acknowledgments stay unchanged. See
[heartbeat and watchdog guidance](docs/batch_heartbeat.md) for callback isolation,
replay behavior and the SDK-wait limit.

### Optional photo trails

For a text or album followed by additional photo-only posts, explicitly enable
the conservative heuristic over your current original observations:

```python
from tgdata import PhotoTrailPolicy, fold_photo_trails

view = fold_photo_trails(current_posts, policy=PhotoTrailPolicy(enabled=True))
print(view.groups)          # tuples of original post IDs, anchor first
print(view.folded_posts, view.folded_photos)
```

The default policy is disabled. Every original `TelegramPost` and caption remains
in `view.posts`. A later observation can withdraw an inferred association; replace
the earlier view for your chosen scope instead of appending final posts. Counts
describe the current view, not additional work on each retry.

The helper makes no source requests or acknowledgments. The optional SQLite
example reuses saved original records and refuses a range that cuts a known
album, preserving intervening context. See [photo-trail views](docs/photo_trails.md)
for policy, limits and restart/acknowledgment guidance, or run
`python examples/photo_trails.py --demo` without Telegram.

### Daily continuation across restarts

Use a progress store when tgdata should remember unfinished delivery and the last
accepted message for each group:

```python
from tgdata import TgData, SQLiteSyncStore

tg = TgData("config.ini", interactive_login=False,
            sync_store=SQLiteSyncStore("daily-progress.sqlite3"))
chat_id = -1001234567890  # canonical MessageBatch.chat_id

# Initial setup: your existing archive's last accepted ID, or explicit 0.
await tg.initialize_sync(chat_id, after_id=48213)
try:
    batch = await tg.sync_group(chat_id, limit=200)
    if batch is not None:
        await destination.accept(batch)  # your durable, duplicate-safe destination
        await tg.acknowledge_sync(chat_id, batch.batch_id)
finally:
    await tg.close()
```

The next run replays a pending batch without contacting Telegram, or reads after
the acknowledged position. Preparing a batch never advances progress. Matching
repeated initialization does not reset it. `destination.accept` is your application
function; acknowledge only after its effects and duplicate markers are committed.

This first delivery supports one reader per group. Scheduling remains with the
caller; backfill is separate and edits/deletions are not reconciled. Optional media,
partial budget failures, custom storage and exact acknowledgment rules are covered
in [Daily continuation](docs/daily_continuation.md). Run the local example without
Telegram using `python examples/daily_continuation.py --demo`.

### Fixed historical windows

Give a historical collection its own progress store, then freeze its window at
first enrollment:

```python
from tgdata import TgData, SQLiteSyncStore

tg = TgData("config.ini", sync_store=SQLiteSyncStore("historical-progress.sqlite3"))
try:
    await tg.initialize_sync(chat_id, after_id=0, last_days=30)
    batch = await tg.sync_group(chat_id, limit=200)
    if batch is not None:
        await destination.accept(batch)
        await tg.acknowledge_sync(chat_id, batch.batch_id)
finally:
    await tg.close()
```

Repeated matching initialization reuses the saved dates. You can instead enroll
with timezone-aware `start_date` and `end_date`; the start is included and end
excluded. Daily and historical collections use separate stores, so their bookmarks
stay independent. See [Fixed historical windows](docs/fixed_windows.md) for date
limits, restart rules and direct batch reads. Scheduling and pacing remain with
the caller.

### Durable backfill runs

For historical reads with pause/cancel, restart recovery, pacing and explicit delivery
acknowledgments, configure a separate backfill progress store:

```python
from uuid import uuid4
from tgdata import TgData, SQLiteSyncStore, BackfillStartRequest, BackfillPrepareContext

tg = TgData("config.ini", interactive_login=False,
            backfill_store=SQLiteSyncStore("backfill-progress.sqlite3"))
request = BackfillStartRequest(
    collection_id="archive-history", chat_id=chat_id, run_id=uuid4().hex,
    destination_id="my-archive", pause_seconds=240, expected_predecessor=None,
    last_days=30, batch_size=200,
)
# Durably retain request.to_dict() in your application before submitting it.
try:
    started = await tg.start_backfill(request, submission="new")
    # Retain started.status.run.to_dict() for reopening and subsequent calls.
    turn = await tg.prepare_backfill(BackfillPrepareContext.from_status(started.status))
    if turn.batch is not None:
        await destination.deliver_and_commit(turn.batch, turn.delivery)
        await tg.acknowledge_backfill(turn.delivery)
finally:
    await tg.close()
```

`destination.deliver_and_commit` is your application's durable receiver, not a tgdata
method. The full delivery reference identifies the obligation. Until acknowledged,
preparation replays the saved batch; a local wait returns without sleeping. The caller
schedules one source reader per group and keeps daily/backfill namespaces separate.
Collection identity does not automatically partition a backend; custom stores can use
separate namespaces in one database.

See [Backfill runs](docs/backfill_runs.md) for all six operations, status/error meanings,
exact retries, operator controls and recovery. Run the real SQLite receiver/restart
example without Telegram: `python examples/backfill_runs.py --demo`. The public API
passed offline fault tests and read-only live validation with Telethon 1.45.0, SQLite
and the selected test receiver. Your deployment must establish its own receiver
durability, reliable clock and single-reader ownership.

### Detecting & Downloading Media (photos / videos)

Every fetched message carries media-reference columns, so you can tell whether a
message has a photo **without downloading anything**:

| Column | Meaning |
|---|---|
| `MediaType` | `'photo'`, `'video'`, `'document'`, `'webpage'`, … or `None` (text-only) |
| `GroupedId` | album tag — rows sharing the same value are one multi-photo post (else `None`) |
| `MessageLink` | `t.me` deep link to the original message |
| `MediaPath` | local file path once media is downloaded (else `None`) |

> ⚠️ **`'webpage'` is NOT a real photo.** It is a link-preview thumbnail, not an
> attached image. Filter on the actual attachment type (`'photo'` / `'video'`) —
> **never** on "`MediaType` is not null" — or you will count URL previews as media.

```python
messages = await tg.get_messages(group_id="@channelname", limit=100)

# ✅ correct — real attached photos only
photos = messages[messages['MediaType'] == 'photo']

# ❌ wrong — also catches 'webpage' link previews, which are NOT real images
# media = messages[messages['MediaType'].notna()]

# how many photos each album/listing has
photos.groupby('GroupedId').size()
```

Get the actual media in one of three ways:

```python
# A) On demand — fetch references cheaply, then download only what you keep.
#    Pass every MessageId sharing a GroupedId to grab a whole album.
paths = await tg.download_media_by_id("@channelname", [12345, 12346], output_dir="media")
# -> {12345: "media/photo_....jpg", 12346: None}   (None = nothing downloadable, e.g. a webpage)

# B) During the fetch, to disk — one call returns the data AND writes the files.
messages = await tg.get_messages(
    group_id="@channelname",
    limit=100,
    download_media_to="media",   # each file's path is recorded in the MediaPath column
)

# C) During the fetch, in memory — bytes land in the DataFrame itself (MediaData column).
#    Great for small scrapes; holds every file in RAM, so scope it.
messages = await tg.get_messages(
    group_id="@channelname",
    limit=100,
    include_media=True,          # MediaData = raw bytes per row (None for text/webpage)
)
# Note: CSV export drops MediaData; JSON stores a "[Binary data]" placeholder.
```

Downloaded files (modes A and B) are named `<ChatId>_<MessageId>.<ext>` — e.g.
`1707717812_183019.jpg` — so every file is traceable to its exact message and
group from the filename alone (and won't collide across groups sharing a folder).
The precise path is also recorded per row in the `MediaPath` column.

**Re-scraping is idempotent:** if a message's file is already on disk, it is
reused, not re-downloaded — so pulling the same (or an overlapping) range again
never duplicates files or re-fetches bytes. Each message maps to exactly one file.

### Progress Monitoring

```python
async def monitor_extraction():
    tg = TgData()
    
    def progress_callback(current, total, rate):
        percent = (current / total * 100) if total else 0
        print(f"Progress: {current}/{total} ({percent:.1f}%) - {rate:.1f} msg/s")
    
    messages = await tg.get_messages(
        group_id=-1001234567890,
        limit=10000,
        progress_callback=progress_callback
    )
```

### Batch Processing for Large Groups

```python
# For groups with 100k+ messages, use batch processing with rate limit protection
async def process_large_group():
    tg = TgData("config.ini")
    
    async def save_batch(batch_df, batch_info):
        # Process each batch (e.g., save to database)
        print(f"Batch {batch_info['batch_num']}: {len(batch_df)} messages")
        batch_df.to_csv(f"batch_{batch_info['batch_num']}.csv")
    
    await tg.get_messages(
        group_id="@largechannel",  # Works with username
        batch_size=500,  # Process 500 messages at a time
        batch_callback=save_batch,
        batch_delay=2.0,  # Wait 2 seconds between batches
        rate_limit_strategy='exponential'  # Handle rate limits gracefully
    )
```

### Custom callback 




### Polling for New Messages

```python
async def poll_messages():
    tg = TgData()
    
    # Define callback for new messages
    async def process_batch(messages_df):
        print(f"Got {len(messages_df)} new messages")
        # Process messages here
    
    # Poll every 30 seconds
    await tg.poll_for_messages(
        group_id="@channelname",  # Works with username
        interval=30,
        callback=process_batch,
        max_iterations=10  # Stop after 10 polls
    )
```

Polling stops, raising the error, when polling again cannot help:
- the account is logged out, banned or restricted;
- it cannot read the group (`CHANNEL_PRIVATE`, `GroupAccessError`, ...);
- the session is not logged in (`AuthRequiredError`);
- the proxy setting is unusable (`ProxyConfigError`).

Network errors, rate-limit waits and server errors are logged and retried at
the next interval, as before. An exception raised by your callback now reaches
you; it used to be logged, and those messages were skipped.


### Real-time Message Events

```python
# Monitor messages in real-time
tg = TgData("config.ini")

@tg.on_new_message(group_id="@channelname")  # Works with username
async def handle_message(event):
    print(f"New message: {event.message.text}")

await tg.run_with_event_loop()
```


### Account health events

This section describes the existing public read methods and `health_check()`.
Verified temporary operations have the separate local view described below.

Every time Telegram says no to an account, tgdata tells you:
- which verdict;
- about what — the account, one kind of request, or one group;
- from which call;
- for how long;
- when it ended.

It reports and never acts. No exception changes, and nothing is paused or
retried because of a verdict.

```python
def on_health(event):                # or an async function
    print(event['verdict'], event['scope'], event['error'], event['call'])

tg = TgData("config.ini", health_callback=on_health, account_label="reader-7")
```

| Verdict | About | Telegram's names |
|---|---|---|
| `waiting` | one request type | `FLOOD_WAIT_X`, `FLOOD_PREMIUM_WAIT_X`, `SLOWMODE_WAIT_X`, `FLOOD_TEST_PHONE_WAIT_X` — with the seconds |
| `logged out` | the account | `AUTH_KEY_UNREGISTERED`, `SESSION_REVOKED`, `SESSION_EXPIRED`, `AUTH_KEY_INVALID`, `AUTH_KEY_DUPLICATED` |
| `banned` | the account | `USER_DEACTIVATED_BAN`, `USER_DEACTIVATED`, `PHONE_NUMBER_BANNED` |
| `restricted` | the account | `FROZEN_METHOD_INVALID`, `FROZEN_PARTICIPANT_MISSING`, `USER_RESTRICTED`, `PEER_FLOOD` |
| `no access` | one group | `CHANNEL_PRIVATE`, `CHAT_FORBIDDEN`, `CHANNEL_INVALID`, `USER_BANNED_IN_CHANNEL`, `CHANNEL_PUBLIC_GROUP_NA`, `CHANNEL_BANNED`, and tgdata's `GroupAccessError` |
| `unclassified` | — | any other Telegram error in the 401, 403, 406 or 420 categories, with its name (file-reference errors excepted) |
| `ok` | what recovered | — |

Nothing else is an event: bad requests (400), server errors, network and proxy
errors, a lookup that found nothing, or a session that was never logged in.

An event is a plain dict that survives `json.dumps`:

```python
{'kind': 'health', 'time': '2026-10-03T14:02:11.418523+00:00',
 'account': {'label': 'reader-7', 'session': 'reader7', 'user_id': 123456789},
 'verdict': 'no access', 'scope': 'group', 'group': 'somegroup',
 'call': 'get_messages', 'request': 'GetHistoryRequest',
 'wait_seconds': None, 'error': 'CHANNEL_PRIVATE', 'source': 'error'}
```

- **`group`** is the group as you named it: an int stays an int; `@Name` and
  t.me links become `name`.
- **`call`** is the `TgData` method; **`request`** is Telegram's request type.
- **`source`** says where it came from:
  - `error` — it ended the call, and you also get the exception;
  - `sleep` — Telethon slept through a wait of up to a minute, silently;
  - `handled` — tgdata waited it out itself;
  - `swallowed` — tgdata skipped the item and carried on, such as a
    discovery seed or link;
  - `recovery` — an `ok`.

**"ok" only when Telegram shows a condition ended:**
- **a wait** — the call that waited completes successfully;
- **logged out or banned** — a call completes that Telegram answered after
  the problem was recorded;
- **restricted** — the same, from the method that was refused;
- **no access** — the same, from a call naming that group.

A call that merely completes proves nothing. A call Telegram answered before
the problem was seen, or one that sent no request at all, never sends `ok`.

**Delivery.** The event that ends a call is delivered before its exception
reaches you. The callback may be a function or a coroutine function. If it
raises, the error is logged — first at WARNING with its traceback, then at
DEBUG — and nothing else changes. A wait Telethon sleeps through is delivered
from inside the request: a function runs there, a coroutine is scheduled.
The callback may call tgdata itself. Events caused by those calls are logged
and counted, but not delivered back to it, so it never calls itself.

**Summary.** `(await tg.health_check())['health']` holds, for this `TgData`,
in memory:
- the account's verdict, and since when;
- the open waits per request type;
- the groups without access;
- the wait count and total seconds;
- the event count;
- the last unclassified name.

**Log lines.** Each event is also logged on `tgdata.tgdata.health`, so
`log_file=` receives it: WARNING for logged out, banned, restricted and
unclassified; INFO for waiting, no access and ok. Your own logging output is
otherwise unchanged. The INFO lines in which Telethon logs its silent sleeps
stay hidden unless you asked for them.

**`validate_connection()` and `health_check()` ask Telegram directly.**
Telethon's `get_me()` answers a logout or a ban with `None` instead of an
error, so both now confirm with Telegram whether the session is logged in.
- `validate_connection()` still returns `True` or `False`. On `False` it says
  why: at WARNING with Telegram's name when it is a verdict, and as an event.
- `health_check()` marks such a connection unhealthy and names the verdict in
  `errors`, e.g. `logged out (AUTH_KEY_UNREGISTERED)`. It reports it as an
  event, and the same result's `['health']` already includes it.

**Not covered yet.**
- Signals that Telethon's background update loop only logs: an account banned
  in one channel, and waits while catching up.
- `restricted` follows Telegram's documentation; how a frozen account behaves
  when it only reads has not been observed.
- Capturing Telethon's silent sleeps relies on Telethon creating its INFO
  record: `logging.disable(logging.INFO)` or higher turns the capture off, and
  a level set on `telethon.client.users` during a call applies from the next
  call.

### Health for verified account operations

`tg.get_account_health(account_id)` returns this instance's local health snapshot
for a **verified numeric account ID**, or `None` if it has not observed that account.
The ID must be a positive integer, not a string or boolean. The call is synchronous:
it does no connection, authentication or recovery. The returned dictionaries are
independent copies, with the same fields as the health summary above.

`lookup_group`, `check_group_access`, `get_group_profile`, `measure_group_activity` and `join_group` populate this account-owned view. Existing
message reads and `health_check()` still use their existing health view; the views
are not combined. A join, profile or activity result does not clear an earlier history-access failure.

Internally, an observation begins after a temporary client proves the expected
account. Its event and retained state keep that numeric owner even if a cached
identity changes later. The session name and account label are descriptive. Setup
failures before proof remain errors to the caller, without inventing a condition
for an unverified account. Forwarding those failures through another task or an
exception wrapper preserves that neutral attribution. A separate Telegram error
raised while handling one still reports normally; diagnostic classification of
the original failure remains available.

Owned events use **`source: "rpc"`** for an actual health-related Telegram request
failure, including one the operation subsequently handles. Local errors and their
causes do not create these events. Recovery is conservative: successful work from
an operation started before a condition was recorded cannot clear it; neither can
the call that reported it. Owned event `request` and snapshot `waiting` keys name
the logical request with its SDK namespace, such as `messages.GetHistoryRequest`
or `channels.GetMessagesRequest`. Transport envelopes do not change that key;
legacy health keeps its existing request names.

Waits require the matching request to succeed. A restriction requires that the
previously refused request succeeds in a later operation with the same method.
Another identity check cannot clear a history-read restriction. Group access
requires explicit confirmation by the internal operation after an actual access
result; self verification and metadata alone never imply access. The private
[operation contract](docs/account_operations.md#owned-health-composition-stage-2)
describes how request evidence is captured.

Owned state is updated before the operation returns. Both synchronous and async
health callbacks run in separate tasks **after the source's disconnect attempt
finishes**. A callback may run after the result or error reaches its caller. Its
ordinary errors or cancellation cannot change that outcome; callback re-entry is
suppressed as above. Unequal cleanup durations can make callbacks arrive in a
different order from the observations; use event times and the local snapshot to
interpret state. Notification delivery is not durable or guaranteed at process
exit. Finish ongoing operations before `await tg.close()`, which cooperatively
cancels and awaits pending owned notifications. A callback may itself call close.
These timing rules apply to the new owned path; the existing public health callback
timing remains as documented above.

### Performance Tips

- The client authenticates once and keeps a single **persistent connection**,
  reused across all calls; release it with `await tg.close()` or use
  `async with TgData("config.ini") as tg:`
- Implement checkpoint logic for incremental processing
- Implement progress callbacks for visibility
- Export data incrementally for large datasets

## Requirements

- Python 3.7+
- Telegram API credentials (not bot tokens)
- Group/channel membership

## License

MIT License - see LICENSE file for details

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
