# Brief: the live check of `max_refused_files` (tgdata 0.1.8, #81)

For the session that runs the reading worker against the affected accounts. tgdata
plan step 10 moved here: on 2026-11-30 the maintainer decided to release 0.1.8 first
and run this check afterwards, where the accounts are.

## What is being checked

Two groups fail every read at one photo. On one account, Telegram answers that
photo's download with `FLOOD_WAIT_X` (3–9 s) on every attempt (TCP). On the other, it
answers with a 503 `Timeout` (about 7.3 s) (WebSocket through a proxy). Neighbouring
files download normally.

In 0.1.8, `read_batch` accepts `max_refused_files`. With it set, the read keeps the
refused photo's message with `"blob": null` and
`"not_downloaded": {"reason": "refused", "error": "<name>"}`, and carries on. The
next request goes out right away.

**The one open question:** right after the refusal, does Telegram answer the next
request on the same account (the next file, then the next history page)?
- **Yes:** the option unsticks these groups.
- **No:** it only moves the stall to the next file, and tgdata needs a follow-up
  that waits before the next request.

## Before you start

1. The worker runs tgdata **0.1.8**, with `telethon==1.45.0` pinned (`Worker` requires
   that exact version).
2. **Stop that account's normal reader** for the whole check. Never run two clients on
   one session.
3. Have at hand: the group, the stuck photo's message ID, and the first and last
   message IDs of the post that holds it (for an album, its first and last member).

These two reads are **side reads**:
- do not save the replies into the relay's store;
- do not move any position;
- do not pass them to album assembly.

Keep the raw replies locally as the record.

## The two reads, per account

Run both accounts. Frame fields as in `docs/worker.md`, "Submit jobs".

**Read A**, the post that holds the stuck photo:

```json
{"version":1,"request_id":1,"account_id":"<account>","operation":"read_batch","params":{"group_id":"<group>","after_id":"<post's first ID − 1>","limit":<post's last ID − first ID + 1>,"download_media":true,"max_refused_files":1}}
```

**Read B**, right after A's reply, one message past the post, with no download:

```json
{"version":1,"request_id":2,"account_id":"<account>","operation":"read_batch","params":{"group_id":"<group>","after_id":"<post's last ID>","limit":1}}
```

## Record

Keep the IDs in your private record. The report back (below) drops them.

- **A, the outcome:** `ok`, or the error frame (`category`, `name`, `request`,
  `wait_seconds`) and the last message in `partial_result`.
- **A, the stuck photo:** its `media.not_downloaded.error`, or a blob if it
  downloaded this time.
- **A, every later file in the post:** whether it has a blob.
- **A, the timing:** the UTC time A was submitted, and how long it took from submit to
  reply. Compare that with the relay's own time limit for a read: a refused 503 costs
  about 20 s.
- **B:** `ok`, or its error frame.
- **Anything else:** any health frame, and any connection or transport error, during
  A or B.

## Decide

- **PASS:** A is `ok`, the stuck photo is marked `FLOOD_WAIT_X` or `Timeout`, every
  later file in the post downloaded, and B is `ok`.
- **FAIL:** a later file is refused (A fails on it, since the cap is 1), B is refused,
  or the connection drops after the refusal.
- **Not reproduced:** the stuck photo downloaded. Record it. The premise stays
  untested on that account.

## Report back to tgdata

Post the outcome on issue #81:
- per account: PASS, FAIL or not reproduced;
- the transport (TCP or WebSocket through a proxy);
- the error names seen;
- A's duration;
- whether B was answered.

The tgdata repository is public. Include no group, account or proxy names, no
message IDs, no IPs.

## After a PASS: using it in production

- **Where to enable it:** only for positions that have failed repeatedly naming
  `upload.GetFileRequest`.
- **Your relay discards failed reads,** so a read must not fail on refusals alone. Set
  `max_refused_files` to at least the number of refused files one read of `limit`
  messages can meet. Past the cap the read fails, its marks are discarded with it,
  and the next read stops at the same place. At about 20 s per refused 503, that many
  must fit the relay's time limit for a read. The alternative is to keep
  `partial_result`'s records and continue from its `next_after_id`, which moves past
  every marked file.
- **Keep N no larger than that.** The read does not pause after a mark. If a flood wait
  ever covers the whole account rather than one file, each further mark is one more
  request sent while Telegram's wait is in force. N is the only limit on how many there
  are.
- **Upgrade consumers first.** Everything that validates batches
  (`MessageBatch.from_json`, the album and photo-trail helpers, any external
  validator) must run 0.1.8 before the first production read passes the option.
  Version 0.1.6 refuses a version-2 batch.
- **Replay, do not re-read.** Persist each reply before acting on it. After a crash,
  replay the saved reply. A re-read of a range that held marks is a new observation,
  and album assembly refuses a member observed differently.
- **Ranges skipped by a manual move** can be recovered with Read A's form over the
  skipped range, if your store accepts messages behind its position.
- **Before rolling back below 0.1.8,** acknowledge every pending sync or backfill
  batch that holds a mark.

## After a FAIL

- Do not raise the cap to push through. It would mark files that are healthy but
  refused only because Telegram is briefly refusing that account.
- Keep the group where it is, or move it by hand as before.
- Report back. tgdata then reopens the step after a mark: honour the returned wait,
  bounded, before the next request.
