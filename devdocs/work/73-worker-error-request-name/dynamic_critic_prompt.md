# Dynamic critic prompt — issue #73 (the `request` key on worker RPC-error records)

You are critiquing `devdocs/work/73-worker-error-request-name/plan.md` against the tgdata codebase
at `bea03ea` (worktree `.worktrees/73`, Telethon 1.45.0, Python 3.11+ only). Read in full:
`desc.md`, `triage.md`, `plan.md`, `tgdata/worker_protocol.py`, `tgdata/owned_health.py`,
`tgdata/worker_engine.py`, `tgdata/worker.py`. Read the relevant parts of `tgdata/health.py`,
`tgdata/connection_engine.py`, `tgdata/tgdata.py` and `tgdata/group_operations.py`, the worker
tests (`test_37_worker.py`, `test_38_worker_process.py`, `test_49_worker_media.py`, and the
`test_32_account_operation.py` fixtures they build on), and `docs/worker.md`. Probe anything
behavioural offline, with sockets blocked. Never contact Telegram and never use a real account.
Quote what the probes print.

Ultrathink. This is a small, additive change. Your job is not to inflate it. Find what would make
it wrong, misleading, or impossible to implement as written, and question whether its premises
hold.

## What this codebase cares about — judge the plan against these concepts

1. **The worker protocol's projection rule.** `describe_error()` turns an exception into a
   plain, bounded dict that crosses a process boundary to consumers. Its rule: fixed metadata
   only, never arbitrary text, never a message, repr or traceback; every read of exception
   metadata is guarded (`_optional`); every string value is bounded by a regex.
   - Does the new key keep that rule in every case?
   - Can any value reach the key that is not a code-defined name — for example a request's
     field, a module path a third party controls, or a string from Telegram?
   - Is the new bound right: too loose (admits things it should not) or too tight (drops real
     Telethon names)?
2. **One projection, four producers.** The same `describe_error()` feeds result frames,
   refusals, `delivery_failed.source_error` and the fatal frame (`worker._fatal`).
   - Does the plan account for each?
   - Does any producer see an RPC error whose record would now say something misleading?
3. **The request seam and the owned health monitor.** tgdata observes requests at the client's
   `__call__` (`_AnswerEvidence`). The owned monitor names requests with
   `owned_health._request_key`. Downloads bypass `__call__`.
   - Does the plan's claim of "one vocabulary in both places" hold for every worker operation
     (`read_batch`, `lookup_group`, `check_group_access`, `join_group`), or only for reads?
   - Probe the health frame's `request` for at least one non-read operation.
4. **Telethon's request wrapping.** On the worker's strict client (`receive_updates=False`),
   Telethon wraps requests (`InvokeWithoutUpdatesRequest`, and the connect-time
   `InvokeWithLayer(InitConnection(...))`). The error's `request` is the object the sender was
   given.
   - Is unwrapping complete and bounded?
   - Does any path produce an `RPCError` whose `request` is something else: a list, a request
     built by tgdata, or a locally raised error?
5. **Errors the worker wraps before projecting.** Some Telegram errors reach the worker inside
   tgdata's own exceptions (group access, authentication, budget). The new key lives only in the
   RPC-error branch.
   - Is that boundary stated where a consumer will read it?
   - Will consumers expect `request` on a `group_error` that a Telegram error caused?
6. **Protocol compatibility.** `VERSION = 1`, and the key is additive.
   - Does `docs/worker.md` promise a closed key set, or tell consumers how to treat unknown keys?
   - Would an existing strict consumer break?
7. **Test honesty.** The plan claims its worker-level tests observe Telethon's real wrapping,
   rather than supplying it.
   - Check each planned test case: does it observe or supply the behaviour?
   - Would each case pass for the right reason when run as the suites are actually run
     (`python -m tgdata.smoke_tests.test_37_worker`)? Module names, `__main__`, fixture unwrapping
     (`Wire.send` unwraps before scripting), reuse of exception objects, and hook installation
     order all matter.
   - Would a planned case fail as written? Per `/task-impl`, a step that is wrong as written halts
     implementation, so that is a real risk, not a nit.
8. **No behaviour change.** Waiting (`flood_sleep_threshold=0`), health, `_NAME`, the other keys,
   the key order and the Telethon pin must not move. Check that the plan's edits cannot move them.
9. **Docs that become incomplete.** The worker protocol documentation and the smoke-test index.

Also check whether any step is too high-level for the code it touches; if so, that is a Medium
risk.

## Required structure of `critic.md`

Create a `critic.md` file in the same directory as the implementation plan. And this output file
has high level summary on top.

1. **Frontmatter**, the very first thing:
   ```yaml
   ---
   model: [model id from session context; "unknown" if not derivable]
   effort: [effort setting from session context; "unknown" if not derivable]
   ---
   ```
   Read both from session context at write time. Write `unknown` rather than omitting a field or
   guessing.
2. **Verdict**, immediately after the frontmatter, exactly one of:
   1. **IMPLEMENT AS WRITTEN** — no changes needed.
   2. **IMPLEMENT AFTER FOLDING THESE IN** — the plan's shape survives; the findings get absorbed.
   3. **REORDER — TEST BEFORE BUILD** — the plan builds on an untested premise before testing it.
      Name the experiment, its cost, the step it must precede, and the result that converts this
      to verdict 4.
   4. **DO NOT IMPLEMENT — MEANING GAP** (or **— WRONG LAYER**) — the plan rests on a wrong or
      unestablished premise, or does not address the failures it cites.

   The verdict judges shape and sequence, not the count of findings.
3. **Falsifier line**, directly under the verdict (verdicts 1–3):
   ```
   Falsifier: [the cheapest observation that would flip this verdict to DO NOT IMPLEMENT]
   Affordable now: yes | no — [cost]
   ```
   If the falsifier is affordable now and the verdict is 1 or 2, run it. If it has not been run,
   the verdict is REORDER.
4. **High level summary.**
5. **Premise Inventory**, before any risk item. Include:
   - every premise the plan hedges;
   - every claim about a vendor or stochastic component;
   - the premises the plan declares CLOSED by probe — re-check those rather than inheriting them.

   Per premise: Premise; First dependent step; Waste if false; Test scheduled at; Cheapest earlier
   test; Coverage, flagging any non-covering test that supplies the behaviour. Rank by waste if
   false.

   Rule: an affordable earlier test scheduled after its first dependent step means REORDER. If
   the inventory is empty, say what was checked.
6. **Restart Check.** desc.md cites an observed failure (a repeating flood wait that the record
   cannot attribute, and no health frame for download waits). One row per observed failure:
   Observed failure | Established mechanism | Design element that addresses it. An empty cell is a
   finding.
7. **Inherited Lessons.** Only if `desc.md` carries lessons or prior conclusions; otherwise say
   so.

## Output Format

For each risk found, document these fields:

**Risk** — written as TWO paragraphs, in this order. This is the field readers hit
first, so it carries both registers itself rather than deferring the plain one to
a box further down.

  *Paragraph 1 — plain.* What goes wrong, for someone who has not read this plan
  and does not know this codebase's vocabulary. Self-contained. Every
  project-specific name — a module, class, config key, feature, table — is
  introduced with what it IS before it is used. Not "the resolver drops the
  trailing scope" but "the part that turns a login into a list of permissions
  drops the last permission on the list." State the consequence in terms someone
  would actually notice: what breaks, for whom, when. No file paths, no symbol
  names, no line numbers.

  *Paragraph 2 — precise.* The same risk stated technically: file paths, function
  and class names, config keys, the call path or data flow involved, and the exact
  conditions under which it fires. This is the paragraph the implementer and the
  AI work from.

  Both paragraphs describe the SAME risk at two resolutions. Paragraph 1 is not a
  summary of paragraph 2 — it is a genuine explanation of it. Test: could someone
  who has never opened this repository read paragraph 1 alone and understand what
  would go wrong and why it matters? If not, it has failed, and the usual cause is
  internally-referential shorthand — phrasing that works for whoever has been
  living with this codebase's vocabulary and fails for everyone else.

**Severity** — Low / Medium / High
**Category** — Breaking change / Import error / Circular import / Package discovery / Stale cache / Missing file / Phase ordering / Test design / Protocol contract / Documentation / (others as the codebase warrants)
**Impact** — possible effects if this risk materialises
**NoobEng** — for an engineer who reads code fine but does not know THIS system's dynamics. The middle register between the two Risk paragraphs: assumes engineering literacy, assumes no familiarity with this project.
**Affected areas** — which existing features, modules, or endpoints are affected
**Mitigation** (Medium/High only) — three proposals: quick fix, robust fix, long-term fix. Keep the existing "why this is robust:" and "why this is long term effective:" subfields.

  Under EACH of the three proposals — quick, robust and long-term alike — emit this scaffold, boxes unticked and both note sections empty. Do not fill them; a later pass does that.

      - [ ] selected   - [ ] elegant   - [ ] last_resort

      **Note**
      *Why chosen:* —
      *For future:* —


Dont use tabular format,  it should be sections with subsections and detailed enough.

(The Premise Inventory, Restart Check and Inherited Lessons may use the row forms given above;
risk items may not.)

Only flag real risks. Low-severity noise that obscures the real ones is itself a defect of the
critique.
