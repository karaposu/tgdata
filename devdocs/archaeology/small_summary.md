# What This Project Is — Plain-Language Summary

*Based entirely on what the code does (tgdata 0.1.6, commit `0a4ec56`), not on what the documentation claims.*

## In one sentence

**`tgdata` is a Python toolkit for reading messages, and the photos and files attached to them, out of Telegram groups and channels.** It reads them with real Telegram accounts, carefully and within limits, so that a program can keep a reliable, resumable copy of what those groups say.

## The shape of it

- **A library, not an app.** There is no window and no website. A programmer imports it into their own program. It also ships two small command-line tools:
  - a **"worker"** that another program can run in the background and send reading jobs to;
  - a **login command** for signing an account in by hand.
- **Built on Telethon,** a mature open-source tool that does the low-level talking to Telegram. tgdata pins one exact version of it (1.45.0) for its most careful features, because it relies on how that version behaves inside.
- **Two generations side by side.**
  - **The original layer:** simple "give me this group's messages as a spreadsheet-like table" methods. These are still present and working.
  - **The newer layer, most of the code:** a stricter, more careful one. It returns sealed, versioned message bundles ("batches") instead of tables, and it treats every account, every wait and every failure explicitly.

## What it does today

**Reading messages**
- Reads a group's messages in bounded, oldest-first chunks ("batches"). Each batch has a fingerprint, a clear "where to continue from" marker, and a reason it stopped: it hit its size limit, reached the end, or was interrupted.
- Can download each message's photo or file alongside it. Files are stored by a fingerprint of their contents, so the same file is never stored twice.
- Can limit a read to a date range.
- If a read fails halfway, it hands back the part it finished, so nothing completed is lost.

**Keeping track of progress, durably**
- **"Daily continuation":** remembers, per group, how far it has read. The position moves forward only when the receiving program confirms it has safely stored the batch.
- **"Backfill runs":** long historical reads, with pause, resume, cancel and recovery after a crash, and pacing between reads.
- Both save their state in small local databases, or in a storage system the caller supplies.

**Looking after the accounts**
- **Daily read allowance per account,** shared across programs on the same machine, with a gradual warm-up for new accounts so they don't read too much too soon.
- **Separate allowance for joining groups.**
- **Account pool:** several accounts can share the reading. If one is rate-limited, logged out, banned or can't see a group, tgdata notes why and tries another account.
- **Health reports:** every time Telegram says "no" to an account (a wait, a logout, a ban, no access to a group), tgdata reports it in plain data, and later reports when it ended.
- **Proxies and connection routes:**
  - every connection can go through a configured proxy, and tgdata never quietly falls back to a direct connection;
  - an account can use Telegram's web-style "WebSocket" connection instead of the usual one;
  - an account can always present the same device identity to Telegram.

**Logging in, safely**
- tgdata never asks Telegram for a login code on its own in the background, which would spam the account owner with codes.
- Login is a deliberate, step-by-step process (phone, then code, then password), run by hand or by an application that keeps the secret state itself.

**Group information**
- Looks up a group, checks whether an account can read it, joins it (only within the join allowance), and reads its profile and pinned messages.
- Measures how active a group is over a period.
- Finds new groups through Telegram's search, its "similar channels" suggestions, and links posted in groups. The lookups Telegram punishes are paced and budgeted.

**Turning raw messages into posts**
- Optional helpers stitch multi-photo albums into one "post".
- They can also fold a quick run of follow-up photos from the same person into the post they belong to.

## What looks in progress or rough

- **The background worker gives up on a whole batch if one file won't download.**
  - It deliberately never waits or retries on its own, so one failed file ends the whole read.
  - The next read starts from the same place and fails again, so a single unavailable photo can stop a group from ever moving forward.
  - That is exactly what is happening to two groups now, and it is the open problem this branch addresses.
- **Reads have no time limit of their own.** If a download stalls, the job can hang until whoever started it gives up and kills it.
- **The worker is silent by design.** It turns off all logging while it runs, and file downloads produce no health reports, so a stall leaves no trace.
- **The original table-based layer has a different, looser style** (it waits out rate limits itself, and logs and skips failures) from the strict newer layer. Two philosophies live in one package.
- **Labelled "Alpha"** in its packaging. The packaging also still claims it works on Python 3.7, although the code is written and tested for much newer Python.

## Who would use it, and why

- **Teams that collect what public or member-only Telegram groups say,** for example listings, prices or community news. They need a dependable stream of messages and photos into their own database, without losing anything or getting accounts blocked.
- **Anyone running several Telegram accounts for reading,** who needs each one kept within safe limits and wants to know immediately when Telegram restricts one.
- **Researchers and archivists** who want a resumable, verifiable copy of group history.

The accounts must already be members (or the groups public). tgdata only reads and, when explicitly allowed, joins. It never posts.

## An honest read on the state of things

- **The careful reading machinery is substantial and thorough.** Strict data formats, crash-safe progress, per-account allowances, health reporting and proxy guarantees are all real and heavily guarded.
- **The weak spot is what happens when Telegram won't serve one particular file.** Today the whole read fails, and nothing moves on. Not knowing why (no logs, no health events) makes it harder to diagnose.
- **No credentials, login sessions or harvested data are committed to the repository** at this commit.
