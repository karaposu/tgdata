"""critic-d probe for #81 — offline, in the real composition (network forbidden).

Question: does a refused file produce a worker health frame, today (the read
fails) or once the refusal is caught and the read continues (the stand-in for a
mark that plan_probe.py uses)?

Telethon's download iterator calls client._call directly, past the client's
__call__ hook where tgdata notes RPC errors for health, so neither should emit a
health frame. Run from the worktree root:
  python devdocs/work/81-worker-undownloadable-files/critic_probe_events.py
Observed with tgdata 0.1.6 and Telethon 1.45.0: both cases report events == [].
"""
import asyncio
import json
import logging
from pathlib import Path
import socket
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE))
from telethon import errors  # noqa: E402
import plan_probe as p  # noqa: E402

m, f = p.m, p.f


async def run(swallow):
    async with f.Setup() as s:
        m.enable(s)
        item = s.items[111]
        m.configure_media(item)
        item.fail_asset = m.ASSET_PHOTO
        item.file_error = errors.FloodWaitError(request=None, capture=9)
        item.attach_sent_request = True
        _, wrap = p.recorder()
        if swallow:
            with wrap:
                value, events = await s.call(**m.params())
        else:
            value, events = await s.call(**m.params())
        return dict(ok=value['ok'], error=(value.get('error') or {}).get('name'), events=events)


async def main():
    print(json.dumps({'today_fails': await run(False), 'caught_and_continued': await run(True)},
                     indent=1, default=str))


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    with patch.object(socket.socket, 'connect', side_effect=AssertionError('network forbidden')), \
         patch.object(socket.socket, 'connect_ex', side_effect=AssertionError('network forbidden')):
        asyncio.run(main())
