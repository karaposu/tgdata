---
model: claude-opus-5-5[1m]
effort: unknown
---

# PR critic — PR #74 (issue #73), CONTRIBUTING §7.2

**Gate: PASS** — Low findings only (§7.3). Three Lows are recorded below and consciously left.

**Verdict: IMPLEMENT AS WRITTEN** — merge as is.

Falsifier: the PR's own tree failing the worker suites, or Telethon's real sender not attaching
the sent request, either of which would leave the key empty in production.
Affordable now: yes — minutes, offline. **Run on 2026-11-29, held.**
- On `.worktrees/73-pr` (exactly the PR's code): `test_37_worker` 37/37, `test_38_worker_process`
  25/25, `test_49_worker_media` 17/17.
- `test_real_sender_attaches_the_sent_request` drives the real `MTProtoSender` and passes.

Run in-session (§7.5), from the diff (`pr-74.diff`, 304 lines, read in full), every changed file
read in full, and `plan.md` revision 2.

## High level summary

The diff is what the plan promised, and it is sound as a stranger reads it.
- **The code change** is five lines in `describe_error()`'s RPC-error branch, plus one bound
  (`worker_protocol.py:52-54`, `:280-284`). It reuses `owned_health._request_key` unchanged,
  guards the attribute read with `_optional`, and keeps the new key last.
- **Hostile inputs.** Probed:
  - a spoofed `__class__`;
  - a non-string `__module__`;
  - a non-ASCII class name;
  - a two-segment module;
  - an envelope whose `.query` raises.

  Each either yields a code-defined name or omits the key, and none leaks the secret text.
- **Nothing else moves.** The other keys, `_NAME`, every non-RPC category, waiting, health and the
  Telethon pin are untouched. A fresh interpreter imports `tgdata.worker_protocol`,
  `tgdata.worker`, `tgdata.worker_engine` and `tgdata` cleanly. `owned_health` was already loaded
  through the package import (`tgdata/__init__.py:8` → `tgdata/tgdata.py:21`), so import order is
  unchanged.
- **The tested tree is the PR's tree.**
  `git diff feat/73-worker-error-request-name-pr feat/73-worker-error-request-name -- tgdata docs README.md setup.py`
  is empty.
- **The tests observe the real composition where it matters.** Telethon's real `_call` wraps the
  request on the strict client; both worker-level tests assert the sent request is an
  `InvokeWithoutUpdatesRequest`. Telethon's real `MTProtoSender` attaches the object it sent. The
  one step the worker fixtures supply (attaching) is the step the real-sender test observes.

The three Lows:
1. The new tests' Telethon-internal imports sit at module level, so an upgrade that moved them
   would take down the whole `test_37` suite rather than one named group.
2. The docs still do not state the "ignore unknown keys" rule (carried from critic.md Risk 3).
3. Context only: a pre-existing fixture comment that the new helper's docstring now contradicts.

**Follow-up, not a finding:** the gap critic.md's Restart Check recorded — a flood wait on a
media download produces no health event — still needs its own issue. This PR deliberately does
not change health.

## Premise Inventory

Re-checked against the PR's tree, ranked by waste if false.

### P1 — Telethon puts the object it sent on the error
- **Coverage:** **covering.** `test_real_sender_attaches_the_sent_request`
  (`test_37_worker.py:775`) drives `MTProtoSender._handle_rpc_result` with a pending
  `RequestState` for a wrapped `GetFileRequest`, and asserts `error.request is sent` and the
  named result. It passes on the PR tree.

### P2 — The worker's client wraps every request
- **Coverage:** **covering.**
  - `test_worker_result_names_the_failed_request` asserts that the request Telethon's real `_call`
    sent is `InvokeWithoutUpdatesRequest`.
  - `test_download_failure_names_its_request` asserts the same for the download.
  - The scripted error is attached to that real object, never to a hand-built wrapper.

### P3 — `_request_key` unwraps and names correctly, field-free
- **Coverage:** **covering.** Real helper, every shape: wrapped, nested, top-level, none,
  non-request, cyclic, nine deep, over-bound, unreadable. The hostile-object probe above adds
  spoofed and malformed classes.

### P4 — The bound admits every real name and nothing unsafe
- **Coverage:** **covering** for the shapes in the suite. All 816 Telethon names fit (planning
  probe). By decision, the bound checks shape, not origin (`custom.X`, `:718`).

### P5 — One vocabulary with the worker's health frames
- **Coverage:** **covering** for reads in the suite (`:789`, the health frame's `request` equals
  the record's). `lookup_group` was probed at step 3. `check_group_access` and `join_group` share
  `TgData._account_health_operation`.

### P6 — Additive keys do not break consumers
- **Coverage:** documentation only. `docs/worker.md` presents the error metadata as an open list;
  no rule is stated. → Low 2.

No premise is untested before work that depends on it.

## Restart Check

### Row 1 — a repeating flood wait cannot be attributed to a request
- **Established mechanism:** `describe_error` had no request key (`dev`'s
  `worker_protocol.py:264-276`).
- **Design element that addresses it:** the key (`:280-284`), shown through the real worker for
  the history fetch (`:789`) and the media download (`test_49_worker_media.py:185`).

### Row 2 — no health frame for a download flood wait
- **Established mechanism:** `telethon/client/downloads.py:89` bypasses the client's `__call__`,
  where `owned_health.note_rpc_error` runs.
- **Design element that addresses it:** none in health, by declared scope. The attribution need is
  met through the record, which sees every failed request. The health gap stays open; see the
  follow-up above.

## Inherited Lessons

desc.md carries none.

---

## Low 1 — the new tests' Telethon-internal imports are module-level

**Risk**

To check that the Telegram library attaches the request it sent to the error, one new test uses
three of the library's internal building blocks. Those are imported at the top of the test file,
which is shared by the worker's 37 test groups. The test exists to fail loudly if a future
library upgrade changes that behaviour. But an upgrade that merely moved one of those internal
pieces would stop the whole file from loading. All 37 groups would then report as broken
instead of the one that checks the library, which makes the failure harder to read.

`tgdata/smoke_tests/test_37_worker.py:73-75` import
`telethon.network.mtprotosender.MTProtoSender`, `telethon.network.requeststate.RequestState` and
`telethon.tl.core.rpcresult.RpcResult` at module level. They are used only by
`test_real_sender_attaches_the_sent_request` (`:775`). If Telethon relocated any of them, the
import of `test_37_worker` fails, and `test_49_worker_media` fails with it, because it imports
`test_37_worker as f`. Telethon is pinned at exactly 1.45.0, and 1.46.0's networking code is
byte-identical, so nothing breaks today.

**Severity** — Low (loud, not silent; no effect at the pinned version or the next one)

**Category** — Test design

**Impact** — On a future Telethon upgrade that moves these modules, two suites fail at import
instead of one named group failing.

**NoobEng** — Imports only one test needs belong inside that test when they are imports of
another library's internals. Then breakage is reported where it belongs.

**Affected areas** — `test_37_worker.py`, and `test_49_worker_media.py` through its import of
`test_37_worker`.

(Low: no mitigation tiers. If touched again, move the three imports into the test function.)

## Low 2 — no stated rule for unknown error keys (carried from critic.md Risk 3)

**Risk**

The worker's documentation describes the failure record's extra fields as an open list ("such
as…"), but it never tells consumers to ignore fields they do not recognise. This change adds
such a field. Consumers that already keep only the fields they know, like the one known to want
this field, are unaffected. A consumer that rejected unexpected fields would not be.

`docs/worker.md:233-244` names categories and says "Treat unknown categories/types as errors". It
is silent on unknown keys inside `error`. `VERSION` stays 1. Consciously left at the plan stage
(merge-check §3). Adding a compatibility rule to the protocol is a separate decision.

**Severity** — Low

**Category** — Protocol contract / Documentation

**Impact** — A hypothetical strict consumer would reject records that carry `request`.

**NoobEng** — An additive protocol field is safe only under an explicit "ignore what you do not
know" rule.

**Affected areas** — `docs/worker.md`.

## Low 3 — a fixture comment the new helper contradicts (context, outside the diff)

**Risk**

The worker tests' stand-in for the network layer has a comment claiming it attaches errors to
the request "as the library does". It actually attaches them to the unwrapped inner request,
which the real library does not do. The new tests work around this correctly and say so. But
the old comment stays, and a later reader could trust it.

`tgdata/smoke_tests/test_37_worker.py` `Wire.send` binds `response.request = request` after its
`while hasattr(request, 'query')` loop. Its comment reads "The SDK wire decoder binds errors to
their actual request". The real `MTProtoSender` binds the wrapped object it was given, which
`:775` demonstrates. The new `attach_sent_request` docstring (`:675`) states the difference. The
existing tests do not depend on it (`verify.md`, observation).

**Severity** — Low (pre-existing, outside the diff; recorded as context, not a reason to reject)

**Category** — Test documentation

**Impact** — A future test author could rely on the fixture's binding as if it were the SDK's.

**NoobEng** — A fixture's comments are part of its contract. When a fixture deliberately departs
from the real component, the comment should say how.

**Affected areas** — `test_37_worker.py` (`Wire.send`).
