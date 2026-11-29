"""Planning probe for #81 — offline, in the real composition.

Runs tgdata 0.1.6's real Worker → TgData owned operation → BatchEngine →
Telethon 1.45.0 `_call` and download iterator, over test_49's fake sender
(network forbidden). It settles the behavioural premises the plan builds on:

  A. a Telegram flood wait on a photo's first chunk reaches BatchEngine's
     download step as the original FloodWaitError object, whose `request` is
     the strict client's sent InvokeWithoutUpdatesRequest(GetFileRequest);
  B. with that file stood in for, the read continues and the NEXT file's
     GetFileRequests are really sent — the strict client's flood memory is
     stored under the wrapper's constructor id, so its pre-check never refuses
     the next file (K5);
  C. a 503 Timeout reaches the download step only after the iterator's single
     retry (two GetFile sends), with the sent wrapper attached, and costs
     _call's own 2 s sleep twice plus the iterator's 1 s;
  D. an error carrying the bare inner request (what a local pre-check raise
     looks like) is distinguishable from a server answer.

It changes no tgdata code: it wraps batch_engine.download_blob to record the
exception and return a stand-in blob, so the read can continue. Run from the
worktree root:  python devdocs/work/81-worker-undownloadable-files/plan_probe.py
"""
import asyncio
import json
import logging
from pathlib import Path
import socket
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from telethon import errors, functions, types  # noqa: E402
from telethon.errors import rpc_message_to_error  # noqa: E402
from tgdata import batch_engine  # noqa: E402
from tgdata.smoke_tests import test_49_worker_media as m  # noqa: E402

f = m.f


def recorder():
    seen = []
    original = batch_engine.download_blob

    async def probe_blob(directory, writer, expected_size=None):
        try:
            return await original(directory, writer, expected_size=expected_size)
        except Exception as error:  # noqa: BLE001 — the probe records, the plan decides
            request = getattr(error, 'request', None)
            seen.append(dict(error=error, type=type(error).__name__,
                             request=type(request).__name__ if request is not None else None,
                             inner=(type(getattr(request, 'query', None)).__name__
                                    if request is not None and hasattr(request, 'query') else None)))
            digest = '0' * 64
            return {'sha256': digest, 'size': expected_size, 'path': digest}
    return seen, patch.object(batch_engine, 'download_blob', probe_blob)


async def case(file_error, attach=True):
    async with f.Setup() as s:
        m.enable(s)
        item = s.items[111]
        m.configure_media(item)
        item.fail_asset = m.ASSET_PHOTO
        item.file_error = file_error
        item.attach_sent_request = attach
        seen, wrap = recorder()
        began = time.monotonic()
        with wrap:
            value, _ = await s.call(**m.params())
        elapsed = time.monotonic() - began
        photo_sends = sum(1 for asset, _, _ in item.file_requests if asset == m.ASSET_PHOTO)
        video_sends = sum(1 for asset, _, _ in item.file_requests if asset == m.ASSET_VIDEO)
        client = item.clients[-1]
        flood_keys = sorted(client._flood_waited_requests)
        return dict(
            ok=value['ok'], messages=len(value['data']['messages']) if value['ok'] else None,
            seen=[{k: v for k, v in row.items() if k != 'error'} for row in seen],
            same_object=bool(seen) and seen[0]['error'] is file_error,
            photo_sends=photo_sends, video_sends=video_sends, seconds=round(elapsed, 1),
            flood_memory_keys=[hex(k) for k in flood_keys],
            wrapper_id=hex(functions.InvokeWithoutUpdatesRequest.CONSTRUCTOR_ID),
            getfile_id=hex(functions.upload.GetFileRequest.CONSTRUCTOR_ID))


async def main():
    report = {}
    report['A_B_flood_wait'] = await case(errors.FloodWaitError(request=None, capture=9))
    report['C_timeout_503'] = await case(rpc_message_to_error(types.RpcError(-503, 'Timeout'), None))
    report['D_bare_request'] = await case(errors.FloodWaitError(request=None, capture=9), attach=False)
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    with patch.object(socket.socket, 'connect', side_effect=AssertionError('network forbidden')), \
         patch.object(socket.socket, 'connect_ex', side_effect=AssertionError('network forbidden')):
        asyncio.run(main())
