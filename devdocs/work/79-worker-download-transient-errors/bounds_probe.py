"""Critic probe for #79: the plan's bounds on a 79-chunk file (9.87 MB at 128 KB parts),
modelled exactly as plan step 1 specifies (per-offset count, waits capped per file,
server errors counted per chunk only). Pure arithmetic over a scripted answer pattern."""
CHUNKS = 79
WAIT_BOUND, CHUNK_FAILURES, FILE_WAIT_CAP, SERVER_PAUSE, TELETHON_SERVER_SLEEP, ITER_TIMEOUT_SLEEP = 30, 3, 120, 2, 2, 1

def run(pattern, server_rtt=0.0):
    """pattern(chunk, attempt) -> 'ok' | ('wait', s) | 'server'. Returns (completed, waited, extra_seconds, attempts)."""
    waited = extra = 0.0; attempts = 0
    for c in range(CHUNKS):
        failures = 0; attempt = 0; iter_retry_used = False
        while True:
            attempts += 1; ans = pattern(c, attempt); attempt += 1
            if ans == 'ok':
                break
            if ans == 'server':
                extra += server_rtt + TELETHON_SERVER_SLEEP           # the 503 itself + Telethon's own 2 s
                failures += 1
                if failures > CHUNK_FAILURES:
                    if not iter_retry_used:                           # Telethon's iterator: one more try
                        iter_retry_used = True; extra += ITER_TIMEOUT_SLEEP; continue
                    return False, waited, extra, attempts
                extra += SERVER_PAUSE
                continue
            kind, s = ans
            failures += 1
            if s > WAIT_BOUND or failures > CHUNK_FAILURES or waited + s > FILE_WAIT_CAP:
                return False, waited, extra, attempts
            waited += s
    return True, waited, extra, attempts

cases = {
    'one 6 s wait on every 4th chunk':  lambda c, a: ('wait', 6) if c % 4 == 0 and a == 0 else 'ok',
    'one 6 s wait on every 2nd chunk':  lambda c, a: ('wait', 6) if c % 2 == 0 and a == 0 else 'ok',
    'one 9 s wait on every chunk':      lambda c, a: ('wait', 9) if a == 0 else 'ok',
    'one 503 on every chunk (rtt 0 s)': lambda c, a: 'server' if a == 0 else 'ok',
}
for name, p in cases.items():
    ok, waited, extra, attempts = run(p)
    print(f'{name:36s} completed={ok!s:5s} waited={waited:5.0f}s  server-time={extra:5.0f}s  attempts={attempts}')
for rtt in (5, 30, 60):
    ok, waited, extra, attempts = run(lambda c, a: 'server' if a < 2 else 'ok', server_rtt=rtt)
    print(f'two 503s per chunk, 503 takes {rtt:2d} s     completed={ok!s:5s} waited={waited:5.0f}s  server-time={extra:5.0f}s (= {extra/60:.0f} min)  attempts={attempts}')
