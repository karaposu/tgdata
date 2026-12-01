"""PR critic probe for #87 (PR #88): the worker keeps serving after a proxy refusal, and
lookup_group reports proxy_error too. Offline, loopback only. Run: python <this> <repo root>"""
import asyncio, json, os, sys, tempfile
ROOT = sys.argv[1]; sys.path.insert(0, ROOT)
from tgdata import ReadBudget
async def main():
    tmp = tempfile.mkdtemp()
    async def handle(r, w):
        await r.readuntil(b'\r\n\r\n'); w.write(b'HTTP/1.1 502 upstream-407\r\n\r\n'); await w.drain(); w.close()
    s = await asyncio.start_server(handle, '127.0.0.1', 0); port = s.sockets[0].getsockname()[1]
    open(f'{tmp}/a.ini', 'w').write(f'[Telegram]\napi_id = 12345\napi_hash = 0123456789abcdef0123456789abcdef\nsession_file = {tmp}/a\nproxy = http://127.0.0.1:{port}\nrequire_proxy = true\n')
    ReadBudget(f'{tmp}/r.sqlite3').configure(5, 10)
    json.dump({'version': 1, 'worker_id': 'w', 'read_budget': 'r.sqlite3', 'accounts': [{'account_id': '5', 'config_path': 'a.ini'}]}, open(f'{tmp}/w.json', 'w'))
    p = await asyncio.create_subprocess_exec(sys.executable, '-m', 'tgdata.worker', '--config', f'{tmp}/w.json', cwd=tmp,
        env=dict(os.environ, PYTHONPATH=ROOT), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
    await p.stdout.readline()
    for i, op in ((1, 'read_batch'), (2, 'lookup_group')):
        params = {'group_id': '@example_group', 'limit': 1} if op == 'read_batch' else {'target': '@example_group'}
        p.stdin.write((json.dumps({'version': 1, 'request_id': i, 'account_id': '5', 'operation': op, 'params': params}) + '\n').encode())
        await p.stdin.drain()
        f = json.loads(await p.stdout.readline())
        print(op, '->', f['error'], 'worker_stopping:', f['worker_stopping'])
    p.stdin.close(); print('exit', await p.wait()); s.close()
asyncio.run(main())
