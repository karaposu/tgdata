"""PR critic probe for #87 (PR #88): the README get_message_batch path, LoginFlow mapping,
and what a copy keeps. Offline, loopback only. Run: python <this> <repo root>"""
import asyncio, copy, os, pickle, sys, tempfile, time, logging
sys.path.insert(0, sys.argv[1])
logging.disable(logging.CRITICAL)
from tgdata import TgData, LoginFlow, LoginError, ProxyRefusedError

async def refuser():
    async def handle(r, w):
        await r.readuntil(b'\r\n\r\n'); w.write(b'HTTP/1.1 407 Proxy Authentication Required\r\n\r\n'); await w.drain(); w.close()
    s = await asyncio.start_server(handle, '127.0.0.1', 0)
    return s, s.sockets[0].getsockname()[1]

async def main():
    tmp = tempfile.mkdtemp()
    s, port = await refuser()
    ini = os.path.join(tmp, 'a.ini')
    open(ini, 'w').write(f'[Telegram]\napi_id = 12345\napi_hash = 0123456789abcdef0123456789abcdef\nsession_file = {tmp}/a\nphone = +10000000000\nproxy = http://127.0.0.1:{port}\n')
    # 1. README example path: TgData.get_message_batch
    tg = TgData(ini, interactive_login=False)
    t0 = time.monotonic()
    try:
        await tg.get_message_batch('@channelname', after_id=100)
    except Exception as e:
        print('get_message_batch ->', type(e).__name__, getattr(e, 'proxy_failure', None), getattr(e, 'proxy_status', None), f'{time.monotonic()-t0:.1f}s', 'partial:', getattr(e, 'partial_result', None))
    # 2. LoginFlow maps it to its own code
    flow = LoginFlow(ini)
    try:
        await flow.start(phone='+10000000000') if hasattr(flow, 'start') else None
    except LoginError as e:
        print('LoginFlow ->', e)
    except Exception as e:
        print('LoginFlow other ->', type(e).__name__, e)
    # 3. copy keeps annotations?
    e = ProxyRefusedError('http', 'refused', 407, 'x'); e.pool_account_id = 7
    print('copy keeps extra attr:', getattr(copy.copy(e), 'pool_account_id', None), '| pickle:', getattr(pickle.loads(pickle.dumps(e)), 'pool_account_id', None))
    s.close()

asyncio.run(main())
