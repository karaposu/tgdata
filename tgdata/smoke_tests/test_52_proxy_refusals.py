"""
Smoke test for issue #87: a proxy's refusal is reported as ProxyRefusedError
(worker category proxy_error, pool outcome proxy) instead of a bare
ConnectionError.

Everything runs OFFLINE: loopback sockets only, never Telegram, never an
account. Local proxies with fixed answers stand in for the network; Telethon
1.45.0's real sender and connections, python-socks' real handshake, tgdata's
real client factory, the real worker process and a real AccountPool run
against them. Every socket connect outside loopback fails the test.

  1. the type: base classes, four facts, message, copy / deepcopy / pickle
  2. the classifier over both python-socks class families, python-socks 2.x's
     message format, a mid-handshake reset, the PySocks gate, untrusted text
  3. no proxy address, port, user name or password anywhere
  4. the worker process, over TCP and the WebSocket transport
  5. owned operations and ephemeral_client, over both transports
  6. the persistent client (get_client) keeps the type
  7. the account pool: outcome proxy, the account held back, the next tried
  8. each kind of answer: HTTP 407, SOCKS5 reply and authentication failure,
     a closed port, a silent proxy, a reset mid-handshake
  9. the retry count is Telethon's own
 10. no relabelling: a failure after a good handshake, a stale record
 11. no health verdict
 12. python-socks imported before Telethon (its original classes)
 13. CANARY — RUN AFTER ANY TELETHON OR PYTHON-SOCKS UPGRADE: the internals
     the capture relies on
"""
# To run: python -m tgdata.smoke_tests.test_52_proxy_refusals

import asyncio
import copy
import inspect
import json
import logging
import os
import pickle
import socket
import struct
import subprocess
import sys
import tempfile
import traceback
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import python_socks
from python_socks._protocols.errors import ReplyError
from python_socks._protocols.socks5 import ReplyCode
from telethon import TelegramClient
from telethon.network import MTProtoSender
from telethon.network.connection import connection as telethon_connection
from telethon.network.connection.tcpfull import ConnectionTcpFull as TelethonTcpFull
from telethon.sessions import StringSession

from tgdata import (AccountPool, PoolAccount, PoolGroup, PoolPolicy, PoolReadCapture,
                    PoolUnavailable, ProxyRefusedError, ReadBudget, SQLiteAccountPoolStore, health)
from tgdata import worker_protocol as wire
from tgdata.connection_engine import ConnectionEngine, ConnectionTcpFull, _proxy_failure
from tgdata.websocket_transport import ConnectionWebSocket

TMP = None
API_HASH = '0123456789abcdef0123456789abcdef'
USER, PASSWORD = 'zz-user-87', 'zz-pass-87'          # distinctive: must never surface
ACCOUNT = 123456789
STRICT = dict(connection_retries=0, retry_delay=0, auto_reconnect=False)


# ------------------------------------------------------------------ proxies --

class Proxy:
    """A local proxy with a fixed answer. Counts the requests it receives."""

    def __init__(self, mode):
        self.mode, self.requests = mode, 0

    async def start(self):
        self.server = await asyncio.start_server(self.handle, '127.0.0.1', 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def close(self):
        self.server.close()
        await self.server.wait_closed()

    def url(self, scheme=None):
        scheme = scheme or ('socks5' if self.mode.startswith('socks') else 'http')
        return f'{scheme}://{USER}:{PASSWORD}@127.0.0.1:{self.port}'

    @staticmethod
    def _reset(writer):
        writer.get_extra_info('socket').setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
        writer.close()

    async def handle(self, reader, writer):
        try:
            if self.mode.startswith('http'):
                await reader.readuntil(b'\r\n\r\n')
                self.requests += 1
                if self.mode == 'http_silent':
                    await asyncio.sleep(30)
                    return
                if self.mode == 'http_reset':
                    return self._reset(writer)
                if self.mode == 'http_ok_close' or (self.mode == 'http_refuse_once' and self.requests > 1):
                    writer.write(b'HTTP/1.1 200 Connection established\r\n\r\n')
                    await writer.drain()
                    await asyncio.sleep(0.05)
                    return
                line = {'http_502': '502 upstream-407', 'http_refuse_once': '502 upstream-407',
                        'http_407': '407 Proxy Authentication Required'}[self.mode]
                writer.write(f'HTTP/1.1 {line}\r\nContent-Length: 0\r\n\r\n'.encode())
                await writer.drain()
                return
            _, n = await reader.readexactly(2)
            methods = await reader.readexactly(n)
            if self.mode == 'socks5_reset':
                return self._reset(writer)
            if 2 in methods:
                writer.write(b'\x05\x02')
                await writer.drain()
                _, ulen = await reader.readexactly(2)
                await reader.readexactly(ulen)
                plen = (await reader.readexactly(1))[0]
                await reader.readexactly(plen)
                if self.mode == 'socks5_auth':
                    self.requests += 1
                    writer.write(b'\x01\x01')
                    await writer.drain()
                    return
                writer.write(b'\x01\x00')
            else:
                writer.write(b'\x05\x00')
            await writer.drain()
            _, _, _, atyp = await reader.readexactly(4)
            if atyp == 3:
                await reader.readexactly((await reader.readexactly(1))[0])
            else:
                await reader.readexactly(4 if atyp == 1 else 16)
            await reader.readexactly(2)
            self.requests += 1
            writer.write(b'\x05\x02\x00\x01' + b'\x00' * 6)      # 2: not allowed by ruleset
            await writer.drain()
        except Exception:  # noqa: BLE001 — a test proxy never raises
            pass
        finally:
            if not writer.is_closing():
                writer.close()


def closed_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def ini(name, proxy_url, transport='tcp'):
    path = os.path.join(TMP, f'{name}.ini')
    with open(path, 'w') as f:
        f.write('[Telegram]\napi_id = 12345\n'
                f'api_hash = {API_HASH}\nsession_file = {os.path.join(TMP, name)}\n'
                f'proxy = {proxy_url}\nrequire_proxy = true\ntransport = {transport}\n')
    return path


async def owned_error(proxy_url, transport='tcp', name=None):
    engine = ConnectionEngine(ini(name or f'owned_{transport}_{os.urandom(4).hex()}', proxy_url, transport))
    try:
        async with engine._account_operation(ACCOUNT):
            raise AssertionError('connected through a refusing proxy')
    except Exception as error:  # noqa: BLE001
        return error


def assert_facts(error, proxy_type, failure, status=None, reason=None):
    assert type(error) is ProxyRefusedError, f'{type(error).__name__}: {error}'
    got = (error.proxy_type, error.proxy_failure, error.proxy_status, error.proxy_reason)
    assert got == (proxy_type, failure, status, reason), got


def assert_clean(error, *extra):
    """None of the proxy's address, port or credentials, anywhere."""
    assert error.__cause__ is None and error.__context__ is None, (error.__cause__, error.__context__)
    texts = [str(error), repr(error), repr(error.args), repr(vars(error)),
             json.dumps(wire.describe_error(error))] + [str(x) for x in extra]
    for text in texts:
        for secret in (USER, PASSWORD, '127.0.0.1'):
            assert secret not in text, (secret, text)


# -------------------------------------------------------------------- tests --

def test_01_the_type():
    e = ProxyRefusedError('http', 'refused', 502, 'upstream-407')
    assert isinstance(e, ConnectionError) and isinstance(e, OSError)
    assert str(e) == 'the http proxy refused the connection to Telegram: 502 upstream-407'
    assert e.errno is None and e.args == (str(e),)
    assert str(ProxyRefusedError('socks5', 'unreachable')) == 'the socks5 proxy could not be reached'
    assert str(ProxyRefusedError('http', 'timed_out')) == 'the http proxy did not answer in time'
    assert str(ProxyRefusedError('socks5', 'refused')) == 'the socks5 proxy refused the connection to Telegram'
    for clone in (copy.copy(e), copy.deepcopy(e), pickle.loads(pickle.dumps(e))):
        assert type(clone) is ProxyRefusedError and str(clone) == str(e)
        assert (clone.proxy_type, clone.proxy_failure, clone.proxy_status, clone.proxy_reason) == \
            ('http', 'refused', 502, 'upstream-407')
    try:
        raise ProxyRefusedError('http', 'refused', 407, 'x')
    except ConnectionError as caught:          # existing handlers keep catching it
        assert caught.proxy_status == 407


def test_02_the_classifier():
    http, socks = {'proxy_type': 'http'}, {'proxy_type': 'socks5'}

    def caused(error, cause):
        error.__cause__ = cause
        return error
    cases = [
        # python-socks' original classes (imported before Telethon's patch)
        (caused(python_socks.ProxyError('502 upstream-407', error_code=502), ReplyError('502 upstream-407', 502)),
         http, ('refused', 502, 'upstream-407')),
        (python_socks.ProxyError('Proxy error: 502 upstream-407', 502), http, ('refused', 502, 'upstream-407')),
        (python_socks.ProxyError('403 ', 403), http, ('refused', 403, None)),
        (python_socks.ProxyError('Connection not allowed by ruleset', error_code=ReplyCode(2)), socks,
         ('refused', 2, 'Connection not allowed by ruleset')),
        (python_socks.ProxyError('Username and password authentication failure'), socks,
         ('refused', None, 'Username and password authentication failure')),
        (python_socks.ProxyError('502 bad \udcff bytes', error_code=502), http, ('refused', 502, 'bad � bytes')),
        (caused(python_socks.ProxyConnectionError(61, 'Could not connect to proxy 127.0.0.1:1 [x]'),
                ConnectionRefusedError(61, 'refused')), http, ('unreachable', None, None)),
        (caused(python_socks.ProxyTimeoutError('Proxy connection timed out: 2'), TimeoutError()), http,
         ('timed_out', None, None)),
        # Telethon's patched classes: plain ConnectionErrors
        (caused(ConnectionError(61, 'Could not connect to proxy 127.0.0.1:1 [x]'), ConnectionRefusedError()), http,
         ('unreachable', None, None)),
        (caused(ConnectionError('Proxy connection timed out: 2'), TimeoutError()), http, ('timed_out', None, None)),
        # python-socks 2.x: its ProxyTimeoutError is a plain Exception
        (caused(type('ProxyTimeoutError', (Exception,), {})('t'), asyncio.TimeoutError()), http,
         ('timed_out', None, None)),
        # a reachable proxy that resets mid-handshake: raw, with no cause
        (ConnectionResetError(54, 'Connection reset by peer'), socks, ('refused', None, None)),
    ]
    for error, proxy, expected in cases:
        got = _proxy_failure(error, proxy)
        assert got is not None, (error, expected)
        assert (got['proxy_failure'], got.get('proxy_status'), got.get('proxy_reason')) == expected, (error, got)
        assert got['proxy_type'] == proxy['proxy_type']
        assert type(got.get('proxy_status')) in (int, type(None))
    assert _proxy_failure(ValueError('not a proxy answer'), http) is None
    assert _proxy_failure(python_socks.ProxyError('x', 1), None) is None
    assert _proxy_failure(python_socks.ProxyError('x', 1), {'proxy_type': 'mtproto'}) is None
    with patch.object(telethon_connection, 'python_socks', None):    # PySocks in use: never named
        assert _proxy_failure(OSError('socks error'), http) is None
        assert _proxy_failure(python_socks.ProxyError('x', 1), http) is None


async def test_03_no_address_or_credentials_anywhere():
    for mode in ('http_502', 'socks5_refuse'):
        proxy = await Proxy(mode).start()
        try:
            error = await owned_error(proxy.url(), name=f'clean_{mode}')
            assert_clean(error, proxy.port)
            assert str(proxy.port) not in json.dumps(wire.describe_error(error))
        finally:
            await proxy.close()
    port = closed_port()
    error = await owned_error(f'http://{USER}:{PASSWORD}@127.0.0.1:{port}', name='clean_closed')
    assert_facts(error, 'http', 'unreachable')
    assert_clean(error)
    assert str(port) not in str(error) + json.dumps(wire.describe_error(error))


async def _worker_job(config_path, budget):
    manifest = os.path.join(TMP, f'worker_{os.urandom(4).hex()}.json')
    with open(manifest, 'w') as f:
        json.dump({'version': 1, 'worker_id': 'proxy-test', 'read_budget': budget,
                   'accounts': [{'account_id': str(ACCOUNT), 'config_path': config_path}]}, f)
    env = dict(os.environ, PYTHONPATH=ROOT)
    proc = await asyncio.create_subprocess_exec(
        sys.executable, '-m', 'tgdata.worker', '--config', manifest, cwd=TMP, env=env,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    ready = json.loads(await asyncio.wait_for(proc.stdout.readline(), 30))
    assert ready['kind'] == 'ready', ready
    job = {'version': 1, 'request_id': 1, 'account_id': str(ACCOUNT), 'operation': 'read_batch',
           'params': {'group_id': '@example_group', 'limit': 1}}
    proc.stdin.write((json.dumps(job) + '\n').encode())
    await proc.stdin.drain()
    frames = []
    while True:
        frame = json.loads(await asyncio.wait_for(proc.stdout.readline(), 60))
        frames.append(frame)
        if frame.get('kind') == 'result':
            break
    proc.stdin.close()
    await asyncio.wait_for(proc.wait(), 30)
    return frames


async def test_04_the_worker_process_both_transports():
    budget = os.path.join(TMP, 'read.sqlite3')
    ReadBudget(budget).configure(ACCOUNT, 100)
    for transport in ('tcp', 'websocket'):
        proxy = await Proxy('http_502').start()
        try:
            frames = await _worker_job(ini(f'worker_{transport}', proxy.url(), transport), budget)
        finally:
            await proxy.close()
        assert [f['kind'] for f in frames] == ['result'], frames          # no health frame
        result = frames[-1]
        assert result['ok'] is False and result['partial_result'] is None, result
        assert result['error'] == {'category': 'proxy_error', 'type': 'ProxyRefusedError',
                                   'proxy_type': 'http', 'proxy_failure': 'refused',
                                   'proxy_status': 502, 'proxy_reason': 'upstream-407'}, result['error']
        assert proxy.requests == 1, proxy.requests
        text = json.dumps(frames)
        for secret in (USER, PASSWORD, '127.0.0.1', str(proxy.port)):
            assert secret not in text, secret


async def test_05_owned_operations_and_ephemeral_client():
    for transport in ('tcp', 'websocket'):
        proxy = await Proxy('http_502').start()
        try:
            error = await owned_error(proxy.url(), transport, name=f'owned5_{transport}')
            assert_facts(error, 'http', 'refused', 502, 'upstream-407')
            engine = ConnectionEngine(ini(f'ephemeral_{transport}', proxy.url(), transport))
            try:
                async with engine.ephemeral_client():
                    raise AssertionError('connected')
            except ProxyRefusedError as e:
                assert_facts(e, 'http', 'refused', 502, 'upstream-407')
        finally:
            await proxy.close()


async def test_06_the_persistent_client_keeps_the_type():
    proxy = await Proxy('http_407').start()
    try:
        engine = ConnectionEngine(ini('persistent', proxy.url()), interactive_login=False)
        try:
            await engine.get_client()
            raise AssertionError('connected')
        except ProxyRefusedError as e:                 # not ConnectionError("Failed to …")
            assert_facts(e, 'http', 'refused', 407, 'Proxy Authentication Required')
        assert engine._primary_client is None          # a failed login leaves nothing behind
        assert proxy.requests == 6, proxy.requests     # Telethon's default: 1 + 5 retries
    finally:
        await proxy.close()


async def test_07_the_account_pool():
    proxies = [await Proxy('http_502').start(), await Proxy('socks5_refuse').start()]
    try:
        budget = ReadBudget(os.path.join(TMP, 'pool_read.sqlite3'))
        accounts = []
        for i, proxy in enumerate(proxies, 1):
            budget.configure(i, 100)
            accounts.append(PoolAccount(i, ini(f'pool_{i}', proxy.url())))
        group = -1001234567890
        pool = AccountPool(accounts, [PoolGroup(group)], read_budget=budget,
                           state_store=SQLiteAccountPoolStore(os.path.join(TMP, 'pool.sqlite3')),
                           policy=PoolPolicy(transient_retry_seconds=45))
        await pool.initialize()
        try:
            await pool.read(group, capture=PoolReadCapture())
            raise AssertionError('read through refusing proxies')
        except PoolUnavailable as e:
            assert [(a.account_id, a.outcome, a.error_type) for a in e.attempts] == \
                [(1, 'proxy', 'ProxyRefusedError'), (2, 'proxy', 'ProxyRefusedError')], e.attempts
            assert 40 <= e.retry_after <= 45, e.retry_after
        status = await pool.get_pool_status(group)
        for row in status.accounts:
            assert row.reasons == ('waiting',) and row.error_type == 'ProxyRefusedError', row
        assert all(p.requests == 1 for p in proxies), [p.requests for p in proxies]
        stub = type('Stub', (), {'policy': PoolPolicy(transient_retry_seconds=45)})()
        assert AccountPool._failure(stub, ProxyRefusedError('http', 'unreachable'), None) == ('proxy', True, 45.0)
        await pool.close()
    finally:
        for proxy in proxies:
            await proxy.close()


async def test_08_each_kind_of_answer():
    cases = [('http_407', ('http', 'refused', 407, 'Proxy Authentication Required')),
             ('socks5_refuse', ('socks5', 'refused', 2, 'Connection not allowed by ruleset')),
             ('socks5_auth', ('socks5', 'refused', None, 'Username and password authentication failure')),
             ('http_reset', ('http', 'refused', None, None)),
             ('socks5_reset', ('socks5', 'refused', None, None))]
    for mode, facts in cases:
        proxy = await Proxy(mode).start()
        try:
            assert_facts(await owned_error(proxy.url(), name=f'kind_{mode}'), *facts)
        finally:
            await proxy.close()
    assert_facts(await owned_error(f'socks5://127.0.0.1:{closed_port()}', name='kind_closed'),
                 'socks5', 'unreachable')
    proxy = await Proxy('http_silent').start()
    try:
        client = ConnectionEngine(ini('silent', proxy.url()))._new_client(timeout=1, **STRICT)
        try:
            await asyncio.wait_for(client.connect(), 20)
            raise AssertionError('connected')
        except ProxyRefusedError as e:
            assert_facts(e, 'http', 'timed_out')
    finally:
        await proxy.close()


async def test_09_the_retry_count_is_telethons_own():
    counts = []
    for build in ('tgdata', 'telethon'):
        proxy = await Proxy('http_502').start()
        try:
            if build == 'tgdata':
                client = ConnectionEngine(ini('retries', proxy.url()))._new_client(
                    connection_retries=2, retry_delay=0, auto_reconnect=False)
            else:
                client = TelegramClient(StringSession(), 12345, API_HASH, connection_retries=2, retry_delay=0,
                                        auto_reconnect=False,
                                        proxy={'proxy_type': 'http', 'addr': '127.0.0.1', 'port': proxy.port,
                                               'rdns': True, 'username': USER, 'password': PASSWORD})
            try:
                await asyncio.wait_for(client.connect(), 20)
            except Exception as e:  # noqa: BLE001
                assert isinstance(e, ProxyRefusedError) == (build == 'tgdata'), e
            counts.append(proxy.requests)
        finally:
            await proxy.close()
    assert counts == [3, 3], counts


async def test_10_no_relabelling():
    proxy = await Proxy('http_refuse_once').start()
    try:
        client = ConnectionEngine(ini('relabel', proxy.url()))._new_client(
            connection_retries=1, retry_delay=0, auto_reconnect=False, timeout=3)
        try:
            await asyncio.wait_for(client.connect(), 20)
            raise AssertionError('connected')
        except ProxyRefusedError:
            raise AssertionError('a failure after a good handshake was relabelled')
        except Exception:  # noqa: BLE001 — whatever Telethon raised, as it was
            pass
        assert proxy.requests == 2, proxy.requests
        assert client._sender._connection._tgdata_proxy_failure is None
    finally:
        await proxy.close()
    proxy = await Proxy('http_502').start()
    try:
        client = ConnectionEngine(ini('stale', proxy.url()))._new_client(**STRICT)
        try:
            await client.connect()
        except ProxyRefusedError:
            pass
        assert client._sender._connection._tgdata_proxy_failure is not None
        client.session = None                          # the next connect fails before building one
        try:
            await client.connect()
            raise AssertionError('connected')
        except ValueError:
            pass                                       # raised as it was: the old record is not read
    finally:
        await proxy.close()


def test_11_no_health_verdict():
    for failure in ('refused', 'unreachable', 'timed_out'):
        assert health.classify(ProxyRefusedError('http', failure, 407, 'x'), include_reported=True) is None


def test_12_python_socks_imported_first():
    script = f"""
import asyncio, os, sys
import python_socks.async_.asyncio   # binds python-socks' ORIGINAL classes before Telethon patches them
sys.path.insert(0, {ROOT!r})
from tgdata import ProxyRefusedError
from tgdata.connection_engine import ConnectionEngine

async def main():
    async def handle(reader, writer):
        await reader.readuntil(b'\\r\\n\\r\\n')
        writer.write(b'HTTP/1.1 502 upstream-407\\r\\n\\r\\n'); await writer.drain(); writer.close()
    server = await asyncio.start_server(handle, '127.0.0.1', 0)
    path = os.path.join({TMP!r}, 'first.ini')
    open(path, 'w').write('[Telegram]\\napi_id = 12345\\napi_hash = {API_HASH}\\n'
                          'session_file = ' + os.path.join({TMP!r}, 'first') + '\\n'
                          'proxy = http://127.0.0.1:%d\\n' % server.sockets[0].getsockname()[1])
    try:
        async with ConnectionEngine(path)._account_operation(1):
            print('CONNECTED')
    except ProxyRefusedError as e:
        print('OK', e.proxy_failure, e.proxy_status, e.proxy_reason)
    except Exception as e:
        print('WRONG', type(e).__module__, type(e).__name__, e)
asyncio.run(main())
"""
    out = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == 'OK refused 502 upstream-407', (out.stdout, out.stderr[-1500:])


async def test_13_canary():
    # Telethon's connect loop swallows the handshake's error: the reason this exists.
    class Loggers(dict):
        def __missing__(self, key):
            return logging.getLogger(key)
    proxy = await Proxy('http_502').start()
    try:
        conn = TelethonTcpFull('149.154.167.51', 443, 2, loggers=Loggers(),
                               proxy={'proxy_type': 'http', 'addr': '127.0.0.1', 'port': proxy.port, 'rdns': True})
        try:
            await conn._proxy_connect(timeout=3)
        except Exception as e:  # noqa: BLE001
            assert hasattr(e, 'error_code') and int(e.error_code) == 502, (type(e), vars(e))
        sender = MTProtoSender(None, loggers=Loggers(), retries=0, delay=0, auto_reconnect=False)
        recorded = ConnectionTcpFull('149.154.167.51', 443, 2, loggers=Loggers(),
                                     proxy={'proxy_type': 'http', 'addr': '127.0.0.1', 'port': proxy.port, 'rdns': True})
        try:
            await sender.connect(recorded)
            raise AssertionError('connected')
        except ConnectionError as e:
            assert e.__cause__ is None and not hasattr(e, 'error_code'), e   # Telethon's new, bare error
        assert sender._connection is recorded, 'MTProtoSender.connect keeps the connection it was given'
        assert recorded._tgdata_proxy_failure['proxy_status'] == 502
    finally:
        await proxy.close()
    params = list(inspect.signature(telethon_connection.Connection._proxy_connect).parameters)
    assert params == ['self', 'timeout', 'local_addr'], params
    assert 'self._proxy_connect(' in inspect.getsource(telethon_connection.Connection._connect)
    assert 'self._proxy_connect(' in inspect.getsource(ConnectionWebSocket._connect)
    assert telethon_connection.python_socks is python_socks                 # the classifier's gate
    assert issubclass(ConnectionTcpFull, TelethonTcpFull) and ConnectionTcpFull.__name__ == 'ConnectionTcpFull'
    assert str(ConnectionTcpFull('h', 1, 2, loggers=Loggers())) == 'h:1/TcpFull'


# ------------------------------------------------------------------- runner --

_real_connect, _real_connect_ex = socket.socket.connect, socket.socket.connect_ex


def _loopback_only(address):
    host = address[0] if isinstance(address, tuple) else address
    if host not in ('127.0.0.1', '::1', 'localhost'):
        raise AssertionError(f'network forbidden: {address!r}')


def _guarded_connect(self, address):
    _loopback_only(address)
    return _real_connect(self, address)


def _guarded_connect_ex(self, address):
    _loopback_only(address)
    return _real_connect_ex(self, address)


def main():
    global TMP
    tests = [test for name, test in globals().items() if name.startswith('test_')]
    passed = 0
    with tempfile.TemporaryDirectory(prefix='tgdata_proxy_refusals_') as tmp, \
            patch.object(socket.socket, 'connect', _guarded_connect), \
            patch.object(socket.socket, 'connect_ex', _guarded_connect_ex):
        TMP = tmp
        for test in tests:
            try:
                if inspect.iscoroutinefunction(test):
                    asyncio.run(asyncio.wait_for(test(), 120))
                else:
                    test()
                print('PASS', test.__name__, flush=True)
                passed += 1
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                print('FAIL', test.__name__, flush=True)
    print('Passed: {}/{}'.format(passed, len(tests)), flush=True)
    return int(passed != len(tests))


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    raise SystemExit(main())
