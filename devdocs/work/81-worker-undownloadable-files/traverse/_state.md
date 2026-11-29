# State: 81 — a downloadable file the read could not fetch
## Flow-type
articulated-surfacing-routed
## Pipeline
A → Su → W → S → D → I → C → R (always)
## Progress
- [x] Articulate-Simple
- [x] Surfacing
- [x] Warm
- [x] Sensemaking
- [x] Decomposition
- [x] Innovation
- [x] Critique
- [ ] Routelister
## Warm Loop
round: 0/2 | last-anchor: media record rule + identity; producer + strict file error surface; re-validating consumers; version-only-when-used precedents; file/account/connection classification | status: settled
## Iteration
1
## Status
ACTIVE
## Next Discipline
Routelister
## Relationships
- CONTINUES FROM: devdocs/work/81-worker-undownloadable-files/triage.md (step T; feature-heavy; traverse called)
- RELATED: devdocs/work/79-worker-download-transient-errors/ on branch feat/79-worker-download-transient-errors (the experiment that closed #79 and located the failure in the file)
## History
- 2026-11-29_23-59: Created. Question: the most elegant meaning and shape for a downloadable file a batch read could not fetch, kept as a marked record instead of failing the read, without harming the existing design. Articulation: HIGH-PROCEED (Itemize count = 1; flagged: none). Fail-safe: item, MQ1–MQ4 ambiguities, MQ4 exclusions (Goal), WHY axis (Goal) and all 5 variants present in _branch.md. Inquiry root is the issue's traverse/ folder (CONTRIBUTING §5), not devdocs/inquiries/.
- 2026-11-30_00-01: Surfacing (first surface) complete — 7 regions, 42 new/re-tagged items (21 core, 14 sub, 7 side); key finds: the 'version only when used' precedent (sync_store state v2 only with a window; LoginFlow binding adds transport only when non-default), attachment-vs-outcome split in the format (downloadable vs blob), the legacy per-file 'keep going, record None' rule, health reading a file flood wait as an account wait. Structural check: manual (no tools/structural_check.sh) — User Input, Trace, State Summary, Frontier, Telemetry, verdict present: 6/6. Verdict PROCEED. Next: Warm.
- 2026-11-30_00-03: Warm complete — 0 re-surfaces (fixpoint at round 0: anchor sharpened inside surfaced territory, not moved). Re-ran MQ2 (committed: 5 facets), MQ4, MQ1, MQA; carried Itemize/Deconstruct/literal; MQ3 and WHY not moved. content-conflict raised, severity RESOLVABLE (MED-FLAG): the request protects the blob-iff-downloadable rule while asking for a downloadable record without a blob — re-anchored onto the rule's purpose; refinement left to downstream. Conflict gate: non-severe → proceed. Structural check (manual): re-anchored MQ2, on-trigger re-runs, content-conflict flag + severity, verdict — 4/4. Next: Sensemaking.
- 2026-11-30_00-08: Sensemaking complete — SV1→SV6: from 'a worker flag + field' to a refinement of the format's accounting rule (download mode: a downloadable attachment has exactly one of blob or mark), mark = in-record observation fact, version 2 only when a batch holds a mark (unmarked batches byte-identical v1), opt-in in BatchEngine (worker + get_message_batch exposure), mark only on Telegram's refusal of the file's own GetFileRequest (not premium waits/account verdicts/cuts/local/integrity), 'stuck' owned by the caller. New mechanics: strict-client flood memory inert (keyed by InvokeWithoutUpdates wrapper; users.py:44-60,110-114) — needs a canary; failing message id is not reported (kills skip-list). 13 collapses (8 HIGH, 1-2 MED, 4 LOW routed); open V1–V6 (pacing guard, exposure beyond worker, container versions, size cap, names, worker param form). Structural check (manual): SV1–SV6, 5 phases, per-ambiguity counter/structural/confidence entries, telemetry — 4/4. Next: Decomposition.
- 2026-11-30_00-11: Decomposition complete — 8 pieces (P1 format, P2 containers/state, P3 classifier+guard, P4 engine step, P5 exposure, P6 size cap (optional), P7 docs/re-fetch/release order, P8 tests); order P1 contract → P2/P3/P6/P8 parallel → P4 → P5 → P7; 3 hidden couplings captured (opt-in flag ≠ content; prefixes inherit marks → version from content; exception identity at the file boundary); one medium-confidence boundary (F|C — validator interface for envelope-less containers), resolved by ordering. Self-eval 7/7 pass (mild skew). Structural check (manual): coupling map, question tree with criteria, interface map, dependency order, self-evaluation — 5/5. Next: Innovation.
- 2026-11-30_00-14: Innovation complete — 7/7 mechanisms, 19 candidates tested. ACTIONABLE: L-F (one integer opt-in `0`=off/`N`=mark up to N refused files, next refusal fails as today — carries the guard V1 and V6), C-F (mark's error token = describe_error/_TELEGRAM_NAMES vocabulary), C-G (version-only-when-used for MessageBatch, TelegramPost, PhotoTrailView — settles V3), CM-ADD-2 (no sync/backfill/pool code — V2 deferred), DT-N (re-fetch = one-message read), AR-R2 (doc framing: the mark names the one missing retrieval outcome). DEFERRED: failing-message id (#82), computed marked-ids helper, too_large (later v3-when-used), legacy predicate, refusal ledger. FRONTIER: separate file observation; retrieval sub-object. KILLED: DO-NOTHING/v2-always, any-exception predicate, one-wait-before-mark. Inherited frame audit: not fired. Structural check (manual): seed+mode, 7 mechanisms×3, audit, 5-test table with dispositions, assembly, telemetry — 6/6. Next: Critique.
- 2026-11-30_00-18: Critique complete — 8 dimensions (4 critical), frame-premise test on 3 premises with quoted anchors; premise 2 (K5 inert flood memory) fragile → CR-1 SURVIVE (mark only a server answer: error.request is the strict client's sent InvokeWithoutUpdatesRequest — fail-safe both ways); premise 3 FAILS for get_message_batch (ordinary client: request_retries=5, flood_sleep_threshold=60, raise_last_call_error=False → stuck file becomes ValueError) → CR-2 SURVIVE (worker-only exposure; RE-TEST of sensemaking A8). SURVIVE: L-F, C-F, C-G (one shared helper), CM-ADD-2, DT-N, AR-R2, assembly A-final (clean). REFINE: S0 (absorbed), E-G (→ maintainer question). KILL confirmed: I-P1 (both), I-P3, CM-REMOVE. 5 maintainer questions, 10-row concern register, test strategy, doc corrections. Signal TERMINATE; telemetry PROCEED. Structural check (manual): dimensions+weights, landscape, per-candidate prosecution/defense/collision/verdict, assembly, coverage map, signal, telemetry — 7/7. Next: Routelister.
