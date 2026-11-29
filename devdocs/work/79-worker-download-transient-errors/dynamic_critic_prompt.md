# Dynamic critic prompt — issue #79 (download tolerance on owned operations)

Critique `devdocs/work/79-worker-download-transient-errors/plan.md` against tgdata at `0a4ec56`
(worktree `.worktrees/79`), Telethon 1.45.0 and Python 3.11+.
- **Read in full:** `desc.md`, `triage.md` (feature-heavy; watch-for 1–11), `plan.md`,
  `prototype_probe.py`, `tgdata/batch_engine.py`, the client composition and strict options in
  `tgdata/connection_engine.py`, `tgdata/budget_client.py`, `tgdata/batch_heartbeat.py`, and
  `tgdata/pool_source.py`'s client options.
- **Read the relevant parts of** Telethon's `client/users.py` (`_call`) and `client/downloads.py`
  (`_download_file`, `_DirectDownloadIter`), and the test fixtures the plan relies on (test_32,
  test_37, test_49, test_14).
- **Probe** anything behavioural offline, with sockets blocked, and quote the output. Never
  contact Telegram or use a real account.

Ultrathink. The change is small in code but sits on a shared seam and changes how real accounts
pace requests. Question the premises, not only the steps.

## Concepts to judge the plan against

1. **Strictness as a contract.** Owned operations surface every wait and error to the caller on
   purpose. AccountPool sources say they never relax.
   - Does the plan relax exactly what it claims — file chunks, in owned operations — and nothing
     else?
   - Could the scope leak through task inheritance, a nested request, a reused client, or the
     pool's BatchEngine?
2. **What the bounds actually bound.** A file download is many chunk requests.
   - How many, for the files that actually fail? Check Telethon's part size.
   - Do the per-chunk and per-file bounds bound **time** — including Telegram's response time
     for a 503, and Telethon's own built-in sleeps and retries underneath — or only some kinds of
     waiting?
   - Could a tolerated read now outlast the caller's own limit, which is the failure mode #80
     exists for?
3. **Layering with Telethon.** `_call`'s strict-mode behaviour, the iterator's built-in timeout
   retry, `_flood_waited_requests`' pre-check, `raise_last_call_error`. Does the plan's
   arithmetic hold once all of them run, and does the error that finally surfaces equal today's?
4. **Behavioural premises.** Does tolerance get the actual failing files through, and are 30 s,
   3 and 120 s the right numbers? Telegram decides both, and they are unproven. The offline
   prototype supplies Telegram's answers, so it is non-covering for them.
   - What is the cheapest real observation that settles these before the constants and the
     bound tests are written?
   - Is it affordable now?
5. **The transport.** One affected account runs the WebSocket transport, whose connections are
   cut every few minutes, and the strict client does not reconnect. Does tolerance, which makes
   reads longer, change how often those reads die on a cut? Does the plan say so?
6. **Waiting correctly.** The heartbeat, cancellation and worker stop, the read budget, and no
   misleading health events.
7. **Test honesty and isolation.**
   - Do the planned tests observe behaviour, or supply it?
   - Can the planned patching of sleeps and clocks leak into other code in the same process?
     Note that `asyncio.sleep` is module-global, and the fixtures use it too.
   - Will the existing suites keep their meaning?
8. **Docs and facts.** Are the desc's and issue's factual claims, such as chunk counts, right?

## Required structure of `critic.md`

Create a `critic.md` file in the same directory as the implementation plan. And this output file
has high level summary on top.

1. **Frontmatter**, first:
   ```yaml
   ---
   model: [model id from session context; "unknown" if not derivable]
   effort: [effort setting from session context; "unknown" if not derivable]
   ---
   ```
   Read both from session context at write time. Write `unknown` rather than omitting a field or
   guessing.
2. **Verdict**, exactly one of: IMPLEMENT AS WRITTEN / IMPLEMENT AFTER FOLDING THESE IN /
   REORDER — TEST BEFORE BUILD / DO NOT IMPLEMENT — MEANING GAP (or — WRONG LAYER). It judges
   shape and sequence, not the count of findings.
3. **Falsifier line**, under the verdict (verdicts 1–3):
   ```
   Falsifier: [the cheapest observation that would flip this verdict to DO NOT IMPLEMENT]
   Affordable now: yes | no — [cost]
   ```
   If it is affordable now and the verdict is 1 or 2, the verdict is REORDER. On REORDER, add:
   Experiment / Cost / Must precede / Disqualifying result / Passing result. The experiment must
   run the real component in the real composition.
4. **High level summary.**
5. **Premise Inventory**, before any risk item.
   - Include the plan's declared working assumptions (scope; bounds), and every claim about
     Telegram's behaviour.
   - Per premise: First dependent step; Waste if false; Test scheduled at; Cheapest earlier
     test; Coverage, flagging non-covering tests. Rank by waste if false.
   - Rule: an affordable earlier test scheduled after its first dependent step means REORDER.
6. **Restart Check.** desc.md cites observed failures (two groups stuck on file downloads; 3–9 s
   flood waits on one account; 503 timeouts and a hang on the other). One row each: Observed
   failure | Established mechanism | Design element that addresses it.
7. **Inherited Lessons.** Only if desc.md carries lessons; otherwise say none.
8. **Declared execution blockers** carried unchanged as preconditions: step 7's live check.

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
**Category** — Breaking change / Import error / Circular import / Package discovery / Stale cache / Missing file / Phase ordering / Test design / Pacing / Documentation / (others as the codebase warrants)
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

(The Premise Inventory and Restart Check may use row forms; risk items may not.) Only flag real
risks.
