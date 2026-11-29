# Experiment for #79 — does a failing file come through with generous tolerance?

From `critic.md` (verdict REORDER — TEST BEFORE BUILD): this runs **before** any of #79 is built, and only with the maintainer's explicit go.

## What it answers

The worker downloads a file as many 128 KB chunk requests. Today it gives up on the first temporary answer from Telegram — a flood wait, or a 503 `Timeout` — on any chunk. The probe answers two questions:
1. **Does a file that fails today complete** if those answers are waited out and retried generously?
2. **What pattern does Telegram really give?** How long the waits are, how often they come, how many consecutive failures one chunk sees, and how long a 503 takes to arrive.

The answers decide whether #79 is the fix for the stuck reads at all, and what its bounds must be.

## What it does

`experiment_download_probe.py` runs **tgdata 0.1.6's real worker** for **one** `read_batch` job with `download_media: true`, against the real account, on a **copy** of the account's session.

A prototype tolerance is injected for **file chunks only** (`upload.GetFileRequest`):
- flood waits up to 60 s are waited out;
- server errors are retried after 2 s;
- at most 6 consecutive failures per chunk;
- at most 10 minutes per file;
- any single attempt pending over 3 minutes counts as a hang.

Everything else is as strict as the worker is today.

**Recorded since the first run.** Each file's own data centre (`dc_id`) and the data centre Telegram redirected it to (`served_from_dc`, from `FileMigrateError`, which Telethon handles). On the WebSocket transport, it also records every hostname a connection was built for (`hosts_dialled`). A redirect is shown as a `migrate` event; it is not a failure.

**Diagnostic option (WebSocket transport only):** `--media-host-suffix -1` builds the connections Telethon opens to *another* data centre — the ones file downloads use after a redirect — to `<planet>-1.web.telegram.org` instead of `<planet>.web.telegram.org`. The main connection is unchanged. It tests whether those download hostnames serve files that the plain ones do not.

It prints one JSON report:
- per file: message id, kind, declared size, completed or not, why it stopped, waits, server errors, the worst run of failures on one chunk, and every non-ok chunk event with its duration;
- the worker's result (`ok`, the sanitised `error`, `next_after_id`).

It prints no message text, file contents, session data or addresses.

## Safety

- **Stop the account's normal reader first.** Telegram revokes a session key used from two places at once (`AUTH_KEY_DUPLICATED`), which logs the account out. The probe refuses to run without `--exclusive-confirmed`.
- **The original session is never opened;** a copy connects.
- **It never logs in** or asks for a code.
- **It changes no saved read position.** Worker reads are stateless; pass `--after-id` explicitly.
- **Downloads go to a temporary directory,** deleted at the end unless `--keep-files` is given.
- **It uses its own temporary read budget,** not the account's.

## How to run

Run it in a fresh virtual environment, so the installed reader is untouched:

```bash
python -m venv probe-env && . probe-env/bin/activate
pip install "tgdata[proxy]==0.1.6" "telethon==1.45.0"
python experiment_download_probe.py \
    --config /path/to/the/account.ini --account-id <the account's numeric id> \
    --group <the group> --after-id <the message id just before the failing file's album> \
    --limit <enough to reach past that album, e.g. 11> \
    --exclusive-confirmed > result.json
```

Use the account's own config, unchanged: proxy, transport and device identity included. Run it once on each affected account, on a message where its reads fail today.

## Reading the result

- **`PASS`** — every file completed. #79 can unstick these reads. The recorded pattern sets its bounds.
- **`DISQUALIFYING`** — a file made no progress until the probe gave up (consecutive failures on one chunk, the 10-minute file limit, or a hang). Tolerance does not get it through, and #81 (skip with a marker) is the fix for that file.
- **`INCONCLUSIVE`** — the read stopped for another reason: a wait over 60 s (the account being paced), a connection cut, or another error. Read `error` and `stopped_by`.

Send back the JSON, the account's transport (`tcp` or `websocket`) and the date and time. Leave out addresses and anything account-identifying.
