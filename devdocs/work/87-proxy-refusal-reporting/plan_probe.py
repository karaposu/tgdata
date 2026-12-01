"""Planning probe for #87 — offline, loopback only, never Telegram.

Settles four behavioural questions before the plan is written:

  P1  What `Connection._proxy_connect` raises for each kind of proxy answer
      (HTTP 407 / 502, SOCKS5 reply 2, SOCKS5 auth failure, closed port,
      silent proxy), and whether the classes are Telethon's patched ones or
      python-socks' originals — in both import orders.
  P2  Whether `client._sender._connection` is still the connection the failed
      connect() used, so a client-level hook can read what it recorded.
  P3  Whether a wrapper that records and re-raises the same object leaves
      Telethon's retry count unchanged (connection_retries=2 -> 3 tunnels).
  P4  Whether a refusal recorded on attempt 1 is cleared when attempt 2's
      handshake succeeds (the tunnel opens, then the peer closes).

Run from the repository root:  python devdocs/work/87-proxy-refusal-reporting/plan_probe.py
"""
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)


class Proxy:
    """A local proxy whose answer is fixed per mode. Counts the requests."""

    def __init__(self, mode):
        self.mode, self.requests = mode, 0

    async def start(self):
        self.server = await asyncio.start_server(self.handle, '127.0.0.1', 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def close(self):
        self.server.close()
        await self.server.wait_closed()

    async def handle(self, reader, writer):
        try:
            if self.mode.startswith('http'):
                await reader.readuntil(b'\r\n\r\n')
                self.requests += 1
                if self.mode == 'http_silent':
                    await asyncio.sleep(30)
                elif self.mode == 'http_ok_then_close' or (self.mode == 'http_502_then_ok' and self.requests > 1):
                    writer.write(b'HTTP/1.1 200 Connection established\r\n\r\n')
                    await writer.drain()
                    await asyncio.sleep(0.05)
                else:
                    line = {'http_502': '502 upstream-407', 'http_502_then_ok': '502 upstream-407',
                            'http_407': '407 Proxy Authentication Required'}[self.mode]
                    writer.write(f'HTTP/1.1 {line}\r\nContent-Length: 0\r\n\r\n'.encode())
                    await writer.drain()
            else:
                _, n = await reader.readexactly(2)
                methods = await reader.readexactly(n)
                if self.mode == 'socks5_auth':
                    writer.write(b'\x05\x02')
                    await writer.drain()
                    _, ulen = await reader.readexactly(2)
                    await reader.readexactly(ulen)
                    plen = (await reader.readexactly(1))[0]
                    await reader.readexactly(plen)
                    self.requests += 1
                    writer.write(b'\x01\x01')
                    await writer.drain()
                    return
                writer.write(b'\x05\x02' if 2 in methods else b'\x05\x00')
                await writer.drain()
                if 2 in methods:
                    _, ulen = await reader.readexactly(2)
                    await reader.readexactly(ulen)
                    plen = (await reader.readexactly(1))[0]
                    await reader.readexactly(plen)
                    writer.write(b'\x01\x00')
                    await writer.drain()
                _, _, _, atyp = await reader.readexactly(4)
                await reader.readexactly({1: 4, 4: 16}.get(atyp) or (await reader.readexactly(1))[0])
                await reader.readexactly(2)
                self.requests += 1
                writer.write(b'\x05\x02\x00\x01' + b'\x00' * 6)
                await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()


def closed_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def describe(error):
    cause = error.__cause__
    return {
        'type': type(error).__name__,
        'module': type(error).__module__,
        'mro': [c.__name__ for c in type(error).__mro__[1:4]],
        'error_code': getattr(error, 'error_code', '<absent>'),
        'errno': getattr(error, 'errno', None),
        'str': str(error)[:90],
        'cause': type(cause).__name__ if cause is not None else None,
        'cause_module': type(cause).__module__ if cause is not None else None,
        'cause_error_code': getattr(cause, 'error_code', '<absent>') if cause is not None else None,
        'is_timeout': isinstance(error, TimeoutError) or isinstance(cause, TimeoutError),
        'is_oserror': isinstance(error, OSError),
    }


async def p1(order):
    """Raw `_proxy_connect` outcomes; order='telethon_first' or 'socks_first'."""
    if order == 'socks_first':
        import python_socks.async_.asyncio  # noqa: F401 — bind the original classes first
    from telethon.network.connection.tcpfull import ConnectionTcpFull

    class Loggers(dict):
        def __missing__(self, key):
            import logging
            return logging.getLogger(key)

    out = {}
    for mode in ('http_502', 'http_407', 'socks5_refuse', 'socks5_auth', 'closed', 'http_silent'):
        proxy = None
        if mode == 'closed':
            port, kind = closed_port(), 'http'
        else:
            proxy = await Proxy(mode).start()
            port, kind = proxy.port, ('http' if mode.startswith('http') else 'socks5')
        conn = ConnectionTcpFull('149.154.167.51', 443, 2, loggers=Loggers(),
                                 proxy={'proxy_type': kind, 'addr': '127.0.0.1', 'port': port,
                                        'rdns': True, 'username': 'probe-user', 'password': 'probe-pass'})
        try:
            await conn._proxy_connect(timeout=2)
            out[mode] = 'NO ERROR'
        except Exception as e:  # noqa: BLE001
            out[mode] = describe(e)
        finally:
            if proxy:
                await proxy.close()
    return out


async def p2_p3_p4():
    from tgdata.connection_engine import ConnectionEngine
    from telethon.network.connection.tcpfull import ConnectionTcpFull

    calls = []

    class Recording(ConnectionTcpFull):
        async def _proxy_connect(self, *args, **kwargs):
            try:
                sock = await super()._proxy_connect(*args, **kwargs)
            except Exception as error:  # noqa: BLE001
                self._probe_failure = type(error).__name__
                calls.append(('failed', id(self)))
                raise
            self._probe_failure = None
            calls.append(('ok', id(self)))
            return sock

    tmp = tempfile.mkdtemp(prefix='tgdata_87_probe_')
    results = {}
    for mode in ('http_502', 'http_ok_then_close', 'http_502_then_ok'):
        proxy = await Proxy(mode).start()
        ini = os.path.join(tmp, f'{mode}.ini')
        with open(ini, 'w') as f:
            f.write('[Telegram]\napi_id = 12345\napi_hash = 0123456789abcdef0123456789abcdef\n'
                    f'session_file = {os.path.join(tmp, mode)}\nproxy = http://127.0.0.1:{proxy.port}\n')
        engine = ConnectionEngine(ini)
        client = engine._new_client(connection=Recording, connection_retries=2, retry_delay=0,
                                    auto_reconnect=False, timeout=2)
        calls.clear()
        try:
            await asyncio.wait_for(client.connect(), 30)
            error = None
        except Exception as e:  # noqa: BLE001
            error = e
        conn = client._sender._connection
        results[mode] = {
            'error': f'{type(error).__name__}: {error}' if error else None,
            'proxy_requests': proxy.requests,
            'hook_calls': [c[0] for c in calls],
            'same_connection_each_attempt': len({c[1] for c in calls}) == 1,
            'sender_connection_is_that_connection': calls and id(conn) == calls[-1][1],
            'recorded_on_sender_connection': getattr(conn, '_probe_failure', '<absent>'),
            'error_has_cause_or_context': bool(error is not None and (error.__cause__ or error.__context__)),
        }
        try:
            await client.disconnect()
        except Exception:  # noqa: BLE001
            pass
        await proxy.close()
    return results


def main():
    if '--p1' in sys.argv:
        print(json.dumps(asyncio.run(p1(sys.argv[-1])), indent=1))
        return
    for order in ('telethon_first', 'socks_first'):
        out = subprocess.run([sys.executable, __file__, '--p1', order], capture_output=True, text=True, cwd=ROOT)
        print(f'== P1 ({order}) ==')
        print(out.stdout or out.stderr[-2000:])
    print('== P2 / P3 / P4 ==')
    print(json.dumps(asyncio.run(p2_p3_p4()), indent=1))


if __name__ == '__main__':
    main()
