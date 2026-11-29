# Merge-check — issue #73 (CONTRIBUTING §7.1)

Read together, in the session that did the work (warm; §4.1): `desc.md`, `plan.md` (revision 2),
`critic.md`, `verify.md`, and the diff `bea03ea..236a722`. The code commits are `bfbdcb2` and
`ee7677a`; everything else is under `devdocs/work/73-worker-error-request-name/`.

**Gate: PASS**

## 0. Was the work done warm, and was it weighed? — yes

- **The warming record.** `desc.md`'s first line names `bea03ea`, which is this branch's base on
  `dev` and so an ancestor. It records that the session was warm from #67 (`/arch-small-summary`
  + `/arch-intro` at `784d851`), and that after a context compaction the touched modules were
  re-read in full.
- **The weight.** `triage.md` (`f96bb93`) says **feature-light**, and the issue carries the
  `light` label.

## 0b. Did the diff stay inside what triage surfaced? — yes, with one file triage did not name

| File | Surfaced in triage |
|---|---|
| `tgdata/worker_protocol.py` | yes (#1–4) |
| `tgdata/smoke_tests/test_37_worker.py` | yes (#23) |
| `tgdata/smoke_tests/test_49_worker_media.py` | yes (#25) |
| `docs/worker.md` | yes (#26) |
| `tgdata/smoke_tests/README.md` | **no**: the smoke-test index, updated because a suite's group count changed |

The unsurfaced file is a test index, not a seam. The weight stays light.

## 1. Does the implementation match the plan? — yes; three deviations, all named

- **Step 1** matches the plan's code exactly.
  - `from . import health, owned_health` (`worker_protocol.py:11`).
  - `_REQUEST` with the planned pattern (`:52-54`).
  - The guarded read and bound check at the end of the RPC-error branch, after `wait_seconds`
    (`:280-284`).
- **Step 2**, revision 2: three groups in `test_37_worker.py`.
  - `test_rpc_error_names_its_request` (`:694`).
  - `test_non_rpc_records_unchanged` (`:752`).
  - `test_real_sender_attaches_the_sent_request` (`:775`).
  - Every case the plan lists is present.
- **Step 3.**
  - `test_37`: `attach_sent_request` (`:675`) and `test_worker_result_names_the_failed_request`
    (`:789`), covering the history flood wait, its health frame, and the `delivery_failed`
    `source_error`.
  - `test_49`: the opt-in `item.attach_sent_request` flag in `configure_media`'s hook (`:64`) and
    `test_download_failure_names_its_request` (`:185`).
- **Step 4.** `docs/worker.md`'s example and error paragraph; `smoke_tests/README.md`'s count
  (33 → 37) and coverage sentences.
- **Step 5.** `verify.md`: 36 of 36 offline suites green.

**Deviations:**
1. **Test construction.** Telethon's `RPCError` constructors format their message by walking
   `.query` without a bound, and they read `.request`. So the cyclic case and the
   faulty-attribute case attach or arm the request after construction. Without that, the first
   hangs and the second raises inside `__init__`. What each test expects is unchanged
   (`verify.md`, fixes 1–2).
2. **The docs example.** It also gains `"name":"FLOOD_WAIT_X"`, the key the worker already emits
   and the old example left out.
3. **The docs paragraph.** It adds one clause the plan did not spell out: the key "appears only
   on `telegram_error`, not on errors that tgdata wraps". That is the boundary desc.md's scope
   states, written where a consumer reads.

## 2. Does the plan still make sense against what the code turned out to be? — yes

Implementation confirmed each premise and overturned none:
- the wrapping;
- the naming helper;
- the bound (816 of 816 Telethon names fit);
- the real sender attaching the object it sent;
- one vocabulary with the health frames, for reads and lookups.

Two things were learned, neither of which changes the rationale:
- **Telethon's own `_fmt_request` loops forever on a cyclic request.** Only a hand-built object
  can be cyclic, so this matters in tests only.
- **`test_37`'s `Wire.send` binds scripted errors to the unwrapped request**, unlike the real
  sender. The new tests bind the wrapped object first, so they observe the real shape. The old
  tests do not depend on the difference (`verify.md`, observation).

## 3. Did the critic's findings get answered? — yes

- **Risk 1 (Medium)** — the "omitted" case built from a test-module class could not pass under
  `python -m`. Answered in `test_rpc_error_names_its_request`:
  - over-bound names built with explicit `__module__`: a 129-character class under
    `telethon.tl.functions.upload` (`:726`) and an uppercase `Vendor` module;
  - the shape-not-origin contract stated as a passing case (`custom.X`, `:718`).
- **Risk 2 (Medium)** — no test observed Telethon attaching the request. Answered by
  `test_real_sender_attaches_the_sent_request` (`:775`). It drives the real
  `MTProtoSender._handle_rpc_result` with a wrapped request and asserts `error.request is sent`
  and the named result.
- **Risk 3 (Low)** — the docs do not tell consumers to ignore unknown error keys. **Consciously
  left.** `docs/worker.md` already presents the metadata as an open list ("such as"), and the one
  consumer known to mirror this key keeps a fixed list of fields. Adding a compatibility rule to
  the protocol is a separate decision.

## 4. Is the issue's status block complete and honest? — yes, up to this step

Boxes T and 0–5 are ticked, each with the commit that holds its artifact:
- T: `f96bb93`;
- 0: traverse not needed, with the reason;
- 1: `c35c428`, posted as a comment;
- 2: `09682d8`;
- 3: `d7bab42`;
- 4: `2bb54de`;
- 5: `bfbdcb2`, `ee7677a`, `236a722`.

Box 6 is ticked when this file commits and the PR opens. Box 7 is ticked after the PR critic. The
Weight, Branch, Docs and Session-warmth fields carry real values.

## The PR

Code only, under §7.6: branch `feat/73-worker-error-request-name-pr`, made from `dev` plus the two
code commits `bfbdcb2` and `ee7677a`, into `dev`. No `devdocs/`.
