"""Critic probe for #87 — offline, loopback only, never Telegram.

  C1  The WebSocket transport's handshake goes through `_proxy_connect`, so a
      recording mixin placed before ConnectionWebSocket sees the proxy's answer
      when the connect runs through tgdata's real client factory.
  C2  What `_proxy_connect` raises when a REACHABLE proxy resets the connection
      in the middle of the handshake (HTTP and SOCKS5), versus a closed port.
  C3  Whether the Telethon module records which proxy library it uses
      (`python_socks` set, PySocks unused) — the gate for a classifier that
      must not label PySocks errors.

Run from the repository root:  python devdocs/work/87-proxy-refusal-reporting/critic_probe.py
"""
import asyncio
import os
import socket
import struct
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)


async def serve(handler):
    server = await asyncio.start_server(handler, '127.0.0.1', 0)
    return server, server.sockets[0].getsockname()[1]


def reset(writer):
    sock = writer.get_extra_info('socket')
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
    writer.close()


async def http_refuse(reader, writer):
    await reader.readuntil(b'\r\n\r\n')
    writer.write(b'HTTP/1.1 502 upstream-407\r\n\r\n')
    await writer.drain()
    writer.close()


async def http_reset(reader, writer):
    await reader.readuntil(b'\r\n\r\n')
    reset(writer)


async def socks_reset(reader, writer):
    await reader.readexactly(2)
    reset(writer)


class Loggers(dict):
    def __missing__(self, key):
        import logging
        return logging.getLogger(key)


async def c1():
    from tgdata.connection_engine import ConnectionEngine
    import tgdata.websocket_transport as wt
    seen = []

    class Recording(wt.ConnectionWebSocket):
        async def _proxy_connect(self, *args, **kwargs):
            try:
                return await super()._proxy_connect(*args, **kwargs)
            except Exception as error:  # noqa: BLE001
                seen.append((type(error).__name__, getattr(error, 'error_code', None), str(error)))
                self._probe = seen[-1]
                raise

    server, port = await serve(http_refuse)
    tmp = tempfile.mkdtemp(prefix='tgdata_87_critic_')
    ini = os.path.join(tmp, 'ws.ini')
    with open(ini, 'w') as f:
        f.write('[Telegram]\napi_id = 12345\napi_hash = 0123456789abcdef0123456789abcdef\n'
                f'session_file = {os.path.join(tmp, "ws")}\nproxy = http://127.0.0.1:{port}\n'
                'transport = websocket\n')
    original = wt.ConnectionWebSocket
    wt.ConnectionWebSocket = Recording          # what _new_client imports for websocket accounts
    try:
        client = ConnectionEngine(ini)._new_client(connection_retries=0, retry_delay=0, auto_reconnect=False)
        try:
            await asyncio.wait_for(client.connect(), 20)
        except Exception as e:  # noqa: BLE001
            print('C1 connect raised:', type(e).__name__, e)
        print('C1 class used:', type(client._sender._connection).__name__,
              '| hook saw:', seen, '| record on sender connection:', getattr(client._sender._connection, '_probe', None))
    finally:
        wt.ConnectionWebSocket = original
        server.close()


async def c2():
    from telethon.network.connection.tcpfull import ConnectionTcpFull
    for name, handler, kind in (('http reset mid-handshake', http_reset, 'http'),
                                ('socks5 reset mid-handshake', socks_reset, 'socks5'),
                                ('closed port', None, 'http')):
        if handler is None:
            s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close(); server = None
        else:
            server, port = await serve(handler)
        conn = ConnectionTcpFull('149.154.167.51', 443, 2, loggers=Loggers(),
                                 proxy={'proxy_type': kind, 'addr': '127.0.0.1', 'port': port, 'rdns': True})
        try:
            await conn._proxy_connect(timeout=3)
        except Exception as e:  # noqa: BLE001
            cause = e.__cause__
            print(f'C2 {name}: {type(e).__module__}.{type(e).__name__} error_code={getattr(e, "error_code", "<absent>")} '
                  f'errno={getattr(e, "errno", None)} cause={type(cause).__name__ if cause else None} str={str(e)[:70]!r}')
        if server:
            server.close()


def c3():
    import telethon.network.connection.connection as c
    print('C3 telethon connection module: python_socks =', getattr(c, 'python_socks', '<absent>'))


async def main():
    await c1()
    await c2()
    c3()


if __name__ == '__main__':
    asyncio.run(main())
