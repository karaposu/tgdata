# Merge-check — issue #87 (CONTRIBUTING §7.1)

Read together: `desc.md`, `triage.md`, `plan.md` (revision 2) and `critic.md`, with the diff `5ea1ffe..HEAD` outside `devdocs/`. The code is in three commits:
- `b438f6e`: the source;
- `5ae40f5`: the tests and the smoke-test index;
- `6c3c222`: `docs/` and the README.

Everything else is under `devdocs/work/87-proxy-refusal-reporting/` and does not merge (§7.6).

**Gate: PASS**

## 0. Was the work done warm, and was it weighed? — yes

- **The warming record.** `desc.md`'s first line names `5ea1ffe`, the branch's base on `dev`; `git merge-base --is-ancestor 5ea1ffe HEAD` holds. It records how the session was warm: by other means, after a compaction.
  - It re-read the architecture notes it had written at `0a4ec56`.
  - It read in full every module on the connect, error and report path, plus Telethon 1.45.0's connect path and python-socks 3.1.1's errors.
  - No archaeology refresh was run, and the record says so.
- **This check's own warmth.** The same session, uncompacted since the warm-up. It re-read the four documents and the whole diff for this check, and the full offline suite ran on the final tree. `origin/dev` is still `5ea1ffe`, so nothing moved under the branch.
- **The weight.** `triage.md` says **feature-heavy**, and the issue carries the `heavy` and `enhancement` labels.

## 0b. Did the diff stay inside what triage surfaced? — yes, with two test files triage did not name

| File | Surfaced in `surfacing.md` |
|---|---|
| `tgdata/connection_engine.py` | yes (#10–14) |
| `tgdata/websocket_transport.py` | yes (#16) |
| `tgdata/__init__.py` | yes (#31) |
| `tgdata/worker_protocol.py` | yes (#21) |
| `tgdata/account_pool.py` | yes (#25) |
| `docs/worker.md`, `docs/account_pool.md`, `README.md` | yes (#32–34) |
| `tgdata/smoke_tests/test_12_proxy.py`, `test_37_worker.py`, `test_50_websocket_transport.py` | yes (#37–39) |
| `tgdata/smoke_tests/test_52_proxy_refusals.py` | **no**: the new suite (plan step 8) |
| `tgdata/smoke_tests/README.md` | **no**: the smoke-test index |

Neither unsurfaced file is a seam.

Surfaced modules that were expected to stay untouched are untouched:
- `login.py` (it gets the new behaviour through the shared client class and maps it to `transport_error`, as decided);
- `worker_engine.py` and `worker.py`;
- `pool_source.py`, `pool_state.py` and `pool_result.py`;
- `health.py` and `tgdata.py`;
- every persisted-format module.

The weight stays heavy, and it was right. The change crosses the client factory, the connection classes, the worker protocol and the pool. The one invariant that had to move (test_50's proxied baseline) is the one triage's watch-for 5 named.

## 1. Does the implementation match the plan? — yes; three deviations, all named

- **Step 1** (`connection_engine.py`):
  - `ProxyRefusedError` at `:172`, its message built from the facts only, and `__reduce__` at `:212` (Risk 2).
  - `_plain_text` at `:221`.
  - `_proxy_failure` at `:231`. It has the python-socks gate (`:251`), the five rules in the folded order, the `(?:Proxy error: )?<status>` strip (`:262`) and the "unreachable needs an `OSError` cause" rule (`:267`) (Risk 1).
- **Step 2:**
  - `_ProxyAnswer` (`:276`) records the result and re-raises the same object.
  - `ConnectionTcpFull(_ProxyAnswer, _TelethonTcpFull)` (`:297`) keeps Telethon's class name.
  - `_new_client` passes it only for a proxied TCP account (`:810`), and its docstring says which accounts carry which class.
  - `ConnectionWebSocket(_ProxyAnswer, ConnectionTcpObfuscated)` (`websocket_transport.py`).
- **Step 3:** `_ProxyAnswerClient` (`:303`) sits at the front of `_client_class` (`:143`). It has the `current is not before` guard, and raises after the `except` block, so the error has no context.
- **Step 4:** `_authenticate` (`:1038`) and `_ensure_connected` (`:1142`) keep the type.
- **Step 5:** exported, in `tgdata/__init__.py` and `__all__`.
- **Step 6:** `describe_error`'s `proxy_error` branch (`worker_protocol.py:275`), after `ProxyConfigError` and before `RPCError`.
- **Step 7:**
  - `AccountPool._failure` returns `('proxy', True, transient_retry_seconds)` right after the `PoolTimeoutError` branch (`account_pool.py:405`);
  - `_settle` includes `proxy` in the deadline outcomes.
- **Step 8:** `test_52_proxy_refusals`, 13 groups mapping to `desc.md` criteria 1–16, plus the test_50, test_12 and test_37 updates and the README entry.
- **Step 9:** the three documents, with the Low 1 and Low 2 wording.
- **Step 10:** see below.

**Deviations:**
1. **The SOCKS status is an `IntEnum`** (`b438f6e`, recorded in its commit message). python-socks 3.1.1 gives a SOCKS reply code as `ReplyCode(2)`. The plan's "if it is an `int`" (`type(...) is int`) dropped it: re-running this session's worker probe showed a SOCKS5 refusal with no `proxy_status`. The classifier now accepts integer subclasses (never `bool`) and stores a plain `int`. `test_02` and `test_08` pin it.
2. **The pool outcome is tested in `test_52`, not as a test_40 row** (`5ae40f5`, recorded in its commit message). test_40 has no `_failure` table to extend. `test_07_the_account_pool` runs a real two-account `AccountPool` instead, which is a stronger check than a table row.
3. **The README example** first used an `account_id` argument that `get_message_batch` does not take. It was corrected before commit (`6c3c222`). This is a documentation slip, not a plan change.

## 2. Does the plan still make sense against what the code turned out to be? — yes, with two statements corrected in this commit

The plan's reasoning held: record at the handshake, convert at connect, report everywhere above. Two statements in it were no longer true and are corrected in the same commit as this check:
- **P1's "the rule that holds in both".** It had called every other `OSError` `unreachable`. It now notes that the fold superseded this: an `OSError` *caused by* an `OSError` is `unreachable`, and any other is `refused`.
- **Step 1's status wording.** It now says "an integer, including the `IntEnum` python-socks uses, never a `bool`", with a note pointing at `b438f6e`.

Nothing else in the plan describes something the code does not do.

## 3. Did the critic's findings actually get answered? — yes

- **Risk 1 (Medium), robust: the classifier names the wrong cause.**
  - **The library gate:** `connection_engine.py:251`.
  - **The cause-shape rule:** `:267`. A reset with no cause is `refused`.
  - **The two-format reason strip:** `:262`.
  - **Tests:**
    - `test_02_the_classifier`: both class families, the 2.x format, a reset, the PySocks gate, surrogates;
    - `test_08_each_kind_of_answer`: real HTTP and SOCKS5 resets mid-handshake;
    - `test_12_python_socks_imported_first`: python-socks' original classes through a real owned operation.
- **Risk 2 (Medium), robust: the exception cannot be copied or pickled.** `__reduce__` at `:212`. `test_01_the_type` round-trips `copy`, `deepcopy` and `pickle` with the four facts and the message intact.
- **The Lows, as `critic.md` recorded them:**
  - **Low 1:** `docs/worker.md` and the README say "as python-socks reports it", and that the text is untrusted. No escaping, as decided.
  - **Low 2:** `docs/account_pool.md` says a held-back account shows `waiting` with `error_type` `ProxyRefusedError`. `test_07` asserts exactly that.
  - **Low 3:** left for the release notes. It is not part of this PR.
  - **Low 4:** the in-read boundary is documented in `docs/worker.md` and the README.
  - **Low 5:** Telethon's class is imported as `_TelethonTcpFull`, the docstring says why the name is shared, and test_50 item 9 asserts the subclass relation.

## 4. Is the issue's status block complete and honest? — yes, up to this step

Each tick names the commit that holds its artifact, and every one exists on the branch:

| Step | Commit |
|---|---|
| T | `557188a` |
| 0 | "not needed", with the reason |
| 1 | `719b49b` |
| 2 | `9865b20` |
| 3 | `e1de4dd` |
| 4 | `5c031d4` |
| 5 | `b438f6e`, `5ae40f5`, `6c3c222` |

Step 6 is ticked once this file is committed and the PR is open. Step 7, the PR critic, follows the PR. The Weight, Branch, Docs and Session warmth fields hold real values.

## Verification

Run on the final tree (`6c3c222`), Python 3.11, Telethon 1.45.0, python-socks 3.1.1:
- **All 38 numbered offline suites pass:** test_12–19, test_22–46, test_48–52. That is 0.1.8's 37 plus the new `test_52_proxy_refusals` (13/13).
- **The expectations that changed are exactly the planned ones:**
  - test_50's proxied baseline gains `connection`, now 73/73 with the two new class checks;
  - test_12 items 4–5 assert the new type, 7/7;
  - test_37 gains two `describe_error` rows, 37/37.
- **This session's original worker probe** (a local proxy, the real worker process) now returns `proxy_error` for HTTP 502 and 407, a SOCKS5 refusal and a closed port, over TCP and WebSocket.
