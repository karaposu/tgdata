# tgdata 0.1.8 — release notes (draft for the release step)

Drafted at #81 plan step 9, for the separate release step after merge. That step changes
`__version__` and the exact-version assertions in test_42, test_43, test_45 and test_46.

## New: a worker read can keep a file Telegram refuses (#81)

The worker's `read_batch` accepts `max_refused_files` (an integer from 0 to `limit`,
only with `"download_media": true`). With N ≥ 1, a download-mode read keeps up to N
messages whose file Telegram itself refused, and carries on. The record keeps all of its
message data, with `blob: null` and
`not_downloaded: {"reason": "refused", "error": "<Telegram's name or null>"}`.

- **Who it is for:** relays whose groups fail every read on one file that Telegram
  refuses, either as repeated `FLOOD_WAIT_X` or as repeated 503 `Timeout`.
- **What marks:** only Telegram's own answer to that file's own download request.
  Everything else fails the read exactly as before: local waits, other requests,
  premium waits, account verdicts, connection errors, local I/O, size mismatches, the
  read allowance and cancellation.
- **The cap:** the (N+1)th refusal fails the read with its own error, and the marked
  prefix is in `partial_result`.
- **Unchanged without it:** with the parameter absent or 0, replies are byte-identical
  to 0.1.6.

## Format: message-batch version 2, written only when used

A batch holding a mark is `tgdata.message-batch` **version 2**. So are an
`interrupted` prefix that holds one, an album post holding a marked member
(`tgdata.telegram-post` v2), and a photo-trail view embedding such a post. Every value
without a mark keeps its exact 0.1.6 bytes, `batch_id` and `revision`.
`MessageBatch.version` is new. See `docs/message_batch_v1.md`, "Version 2 — files not
downloaded".

## Upgrade order (consumers first)

tgdata 0.1.6 and earlier refuse a version-2 batch with "unsupported message-batch
schema or version". Upgrade every consumer that validates batches before any producer
passes `max_refused_files`:
- `MessageBatch.from_json`;
- the album and photo-trail helpers;
- external validators.

## Rollback rule

Sync and backfill state persist a pending batch and validate it on every load. Before
rolling back to 0.1.6 or earlier, acknowledge every pending batch that holds a mark;
otherwise the older version refuses the saved state.

## Relay guidance

A relay that keeps a failed read's `partial_result` moves past every marked file. A
relay that discards failed reads must set `max_refused_files` to at least the number
of refused files one read can meet; one more fails the read and discards its marks.
Each refused 503 file adds about 20 s, so that many must fit the relay's own time
limit for a read.

Persist each reply and replay it after a crash, rather than re-reading the range. A
re-read of a range that held marks is a new observation, and album and photo-trail
assembly refuse a member observed differently. A marked file can be fetched later with
a one-message side read that never moves the cursor. See `docs/worker.md`, "Files
Telegram refuses".
