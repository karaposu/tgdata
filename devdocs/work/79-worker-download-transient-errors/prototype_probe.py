"""Gate-1 probe for #79: a scoped tolerance at tgdata's _call seam, in the real
worker composition (Telethon 1.45.0's real _call + download iterator, fake sender)."""
import asyncio, contextvars, hashlib, json, logging, socket, sys, types as pytypes
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
logging.disable(logging.CRITICAL)
from telethon import TelegramClient, errors, functions
from telethon.tl import types as tltypes
import telethon.client.users as tl_users
from tgdata import connection_engine as ce, batch_engine as be
from tgdata.smoke_tests import test_37_worker as w
from tgdata.smoke_tests import test_49_worker_media as m

SEEN, SLEPT = [], []
SCOPE = contextvars.ContextVar('probe_scope', default=None)
SERVER = (errors.ServerError, errors.RpcCallFailError, errors.RpcMcgetFailError,
          errors.InterdcCallErrorError, errors.TimedOutError, errors.InterdcCallRichErrorError)
cls = ce._client_class(TelegramClient)
base_call = cls._call
async def tolerant_call(self, sender, request, ordered=False, flood_sleep_threshold=None):
    SEEN.append((type(request).__name__, getattr(self, '_tgdata_account_operation', None) is not None,
                 SCOPE.get() is not None))
    scope = SCOPE.get()
    if scope is None or not isinstance(request, functions.upload.GetFileRequest) \
            or getattr(self, '_tgdata_account_operation', None) is None:
        return await base_call(self, sender, request, ordered, flood_sleep_threshold)
    failures = 0
    while True:
        try:
            result = await base_call(self, sender, request, ordered, flood_sleep_threshold)
            return result
        except (errors.FloodWaitError, errors.FloodPremiumWaitError) as e:
            failures += 1
            if e.seconds > 30 or failures > 3 or scope['waited'] + e.seconds > 120:
                raise
            scope['waited'] += e.seconds; SLEPT.append(('wait', e.seconds)); FAKE_CLOCK[0] += e.seconds
        except SERVER as e:
            failures += 1
            if failures > 3:
                raise
            SLEPT.append(('server', type(e).__name__))
cls._call = tolerant_call

orig_dl = TelegramClient.download_media
async def scoped_download(self, *a, **k):
    token = SCOPE.set({'waited': 0})
    try:
        return await orig_dl(self, *a, **k)
    finally:
        SCOPE.reset(token)
cls.download_media = scoped_download

FAKE_CLOCK = [1_800_000_000.0]
fake_time = pytypes.SimpleNamespace(time=lambda: FAKE_CLOCK[0])
async def no_sleep(*a, **k): return None

def injecting(item, errors_for_video):
    inner = item.hook
    def hook(client, sender):
        inner(client, sender)
        send = sender.send
        queue = list(errors_for_video)
        def wrapped(request, ordered=False):
            r = request
            while hasattr(r, 'query'): r = r.query
            if isinstance(r, functions.upload.GetFileRequest) and r.location.id == m.ASSET_VIDEO and queue:
                fut = asyncio.get_running_loop().create_future(); fut.set_exception(queue.pop(0)); return fut
            return send(request, ordered=ordered)
        sender.send = wrapped
    item.hook = hook

async def run(label, errs):
    SEEN.clear(); SLEPT.clear()
    async with w.Setup() as s:
        root = m.enable(s); item = s.items[111]; m.configure_media(item)
        injecting(item, errs)
        value, events = await s.call(**m.params())
        files = sorted(p.name for p in root.iterdir())
        print(label, '| ok', value['ok'], '| error', json.dumps(value['error']), '| slept', SLEPT)
        if value['ok']:
            blobs = [msg['media']['blob'] for msg in value['data']['messages'] if msg['media'] and msg['media']['blob']]
            for b in blobs:
                data = (root / b['path']).read_bytes()
                assert hashlib.sha256(data).hexdigest() == b['sha256']
            print('   files verified:', len(blobs), '| expected video hash ok:', any(b['sha256'] == hashlib.sha256(m.VIDEO).hexdigest() for b in blobs))
    print('   _call saw (request, owned, scoped):', sorted(set(SEEN)))

with patch.object(socket.socket, 'connect', side_effect=AssertionError('network forbidden')), \
     patch.object(tl_users, 'time', fake_time), patch.object(tl_users.asyncio, 'sleep', no_sleep):
    asyncio.run(run('flood 5s once      ', [errors.FloodWaitError(request=None, capture=5)]))
    asyncio.run(run('timeout once       ', [errors.rpc_message_to_error(tltypes.RpcError(-503, 'Timeout'), None)]))
    asyncio.run(run('flood 45s (> bound)', [errors.FloodWaitError(request=None, capture=45)]))
    asyncio.run(run('flood 5s x4        ', [errors.FloodWaitError(request=None, capture=5) for _ in range(4)]))
    asyncio.run(run('timeout x2 (iter retries 1)', [errors.rpc_message_to_error(tltypes.RpcError(-503, 'Timeout'), None) for _ in range(2)]))
    asyncio.run(run('timeout x8        ', [errors.rpc_message_to_error(tltypes.RpcError(-503, 'Timeout'), None) for _ in range(8)]))
