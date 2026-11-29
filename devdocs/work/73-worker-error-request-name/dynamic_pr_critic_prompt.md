# Dynamic PR critic prompt — PR #74 (issue #73)

Subject: the implemented diff of PR #74 (`feat/73-worker-error-request-name-pr` into `dev`;
saved as `pr-74.diff`) **together with** `plan.md` revision 2. Judge both fresh, against the
codebase the diff lands in. `.worktrees/73-pr` holds exactly the PR's code; the docs live on
`feat/73-worker-error-request-name`. Use Telethon 1.45.0 and Python 3.11+. Read the diff in full,
and read in full every file it changes. Probe anything behavioural offline and quote the output.
A Medium stands only on a line of code or a probe. Never contact Telegram or use a real account.
This runs in-session (CONTRIBUTING §7.5).

Ultrathink. You owe the plan nothing. Read the diff the way a stranger would, and tell a
deviation (the code differs from the plan) from a decision (the plan chose this).

## What to judge, in this codebase's terms

1. **The projection rule holds in code, not only in intent.** `describe_error()`'s values cross a
   process boundary. Check every path a value can take into `request`:
   - What can `owned_health._request_key` return for objects that defeat `isinstance` or `type`,
     have a strange `__module__`, or raise during attribute access?
   - Can the regex admit anything that is not a code-defined identifier path?
   - Is every metadata read guarded the way its sibling keys are?
2. **Byte stability for everything else.**
   - Are the existing keys, their order, and every non-RPC category byte-identical?
   - Could the import added to `worker_protocol` change import order or import-time behaviour for
     `tgdata.worker` (the CLI) or `tgdata.worker_engine`? Probe a fresh interpreter.
3. **Every producer.** Result frames, refusals, `delivery_failed.source_error` and the fatal frame
   share the projection. Does the key behave correctly in each, and does the subprocess worker
   (`tgdata.worker.serve`) carry it unchanged?
4. **Fidelity to the real composition.** The record's value depends on Telethon wrapping requests
   (strict client) and attaching the object it sent (`MTProtoSender`). Do the tests observe these,
   or supply them? Are any of the tests' Telethon-internal dependencies brittle in a way that would
   fail silently rather than loudly?
5. **The tested tree is the PR's tree.** The PR branch was rebuilt from `dev` plus the code
   commits. Confirm the code is identical to what `verify.md` tested, and rerun the changed suites
   on the PR worktree itself.
6. **The tests are honest and stable.**
   - Would each new case pass for the right reason under the real runner?
   - Can any case hang, depend on timing, or leak state into later tests (hooks left installed,
     patched globals, worker `stopping` flags)?
   - Do the cases cover the decided contract: namespaced, unwrapped, bounded, omitted-not-guessed,
     names only, every RPC error, nothing else moved?
7. **The docs tell the truth.**
   - Is every sentence `docs/worker.md` now says about `request` true of the code: namespacing,
     unwrapping, when the key is absent, which categories carry it?
   - Are the smoke-test index counts and claims accurate?
8. **Scope.** Is anything in the diff beyond desc.md's scope (waiting, health, `_NAME`, the
   Telethon pin, other keys)? Is anything the plan promised missing?

## Required structure of `pr-critic.md`

Create the file in the same directory as the implementation plan (named `pr-critic.md`; `critic.md`
belongs to step 3). Put a high level summary on top.

1. **Frontmatter**, first:
   ```yaml
   ---
   model: [model id from session context; "unknown" if not derivable]
   effort: [effort setting from session context; "unknown" if not derivable]
   ---
   ```
2. **A Gate line** (CONTRIBUTING §7.3): `Gate: PASS` (Low only) or `Gate: REJECTED` (any High or
   Medium).
3. **The verdict** on the diff and plan together, one of: IMPLEMENT AS WRITTEN / IMPLEMENT AFTER
   FOLDING THESE IN / REORDER — TEST BEFORE BUILD / DO NOT IMPLEMENT — MEANING GAP (or WRONG
   LAYER). At this gate, verdict 1 with Low-only findings means "merge as is".
4. **The falsifier line** under the verdict:
   ```
   Falsifier: [the cheapest observation that would flip this verdict to DO NOT IMPLEMENT]
   Affordable now: yes | no — [cost]
   ```
   If it is affordable now, run it before writing the verdict.
5. **High level summary.**
6. **Premise Inventory**, before any finding. Re-check the premises the plan and critic.md
   declared closed. Rank by waste if false, and flag any non-covering test.
7. **Restart Check** for the observed failures desc.md cites. **Inherited Lessons**, if any;
   otherwise say none.
8. **Findings**, ranked High / Medium / Low, in this format:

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

Only flag real risks. Pre-existing issues outside the diff are reported as Low context at most,
never as reasons to reject this PR.
