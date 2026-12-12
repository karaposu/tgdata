"""Planning probe for #82 — offline, in the worker's real composition (Worker →
owned operation → BatchEngine → Telethon 1.45.0's real _call and download
iterator) over test_37 / test_49's synthetic sender. Never Telegram.

  P1  A tgdata mixin placed outermost on _call sees every request with the raw
      sender: history pages (which came through __call__) and file chunks (which
      did not), and can tell the two apart by request identity.
  P2  A connection drop under a file chunk reaches the worker as the same
      exception object that passed through that _call hook, so a tag set there
      is readable by describe_error. Today's record for it.
  P3  Today: a flood wait on a file produces no health frame (marked or not).
  P4  The main sender is client._sender inside _call; its data centre is
      client.session.dc_id.

Run from the repository root:  python devdocs/work/82-worker-download-diagnostics/plan_probe.py
"""
import asyncio
import contextvars
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

from telethon import errors
from tgdata import connection_engine as ce
from tgdata.smoke_tests import test_37_worker as t37
from tgdata.smoke_tests import test_49_worker_media as t49

SEEN = []
VIA_CALL = contextvars.ContextVar('probe_via_call', default=None)


class Recorder:
    async def _call(self, sender, request, ordered=False, flood_sleep_threshold=None):
        inner = request
        while hasattr(inner, 'query'):
            inner = inner.query
        row = {'request': type(inner).__name__, 'via___call__': VIA_CALL.get() is request,
               'main_sender': sender is self._sender, 'sender_type': type(sender).__name__,
               'dc': self.session.dc_id, 'error': None}
        SEEN.append(row)
        try:
            return await super()._call(sender, request, ordered=ordered, flood_sleep_threshold=flood_sleep_threshold)
        except BaseException as error:
            row['error'] = type(error).__name__
            try:
                error._probe_tag = row['request']
            except Exception:  # noqa: BLE001
                pass
            raise


original_answer_call = ce._AnswerEvidence.__call__


async def answer_call(self, request, ordered=False, flood_sleep_threshold=None):
    token = VIA_CALL.set(request)
    try:
        return await original_answer_call(self, request, ordered=ordered, flood_sleep_threshold=flood_sleep_threshold)
    finally:
        VIA_CALL.reset(token)


def patched_class(base):
    return type(f"Tgdata{base.__name__}",
                (ce._ProxyAnswerClient, ce._AnswerEvidence, Recorder, ce.JoinClientMixin,
                 ce.BudgetClientMixin, ce.BatchHeartbeatMixin, ce._PerCallFloodThreshold, base), {})


async def read(file_error, cap=0):
    SEEN.clear()
    async with t37.Setup() as s:
        t49.enable(s)
        item = s.items[111]
        t49.configure_media(item)
        item.file_errors = {t49.ASSET_PHOTO: file_error}
        item.attach_sent_request = True
        params = dict(group_id='@synthetic_room', after_id='100', limit=2, download_media=True)
        if cap:
            params['max_refused_files'] = cap
        value, events = await s.call(**params)
        return value, events


async def main():
    ce._AnswerEvidence.__call__ = answer_call
    original = ce._client_class
    ce._client_class = patched_class
    try:
        # P1, P3, P4
        value, events = await read(errors.FloodWaitError(request=None, capture=9), cap=1)
        print('P1/P4 requests seen at the outermost _call hook:')
        for row in SEEN:
            print('   ', row)
        print('P3 health frames for a marked file flood wait:', events, '| ok:', value['ok'])
        value, events = await read(errors.FloodWaitError(request=None, capture=9))
        print('P3 health frames when the file flood wait fails the read:', events, '| error:', value['error'])
        # P2
        drop = asyncio.IncompleteReadError(b'', 8)
        value, events = await read(drop)
        rows = [r for r in SEEN if r['error']]
        print('P2 the hook saw:', rows)
        print('P2 the worker reported:', value['error'], '| partial messages:',
              len((value['partial_result'] or {}).get('messages', [])))
        print('P2 the tag survives on the object the worker described:', getattr(drop, '_probe_tag', None))
    finally:
        ce._client_class = original
        ce._AnswerEvidence.__call__ = original_answer_call


if __name__ == '__main__':
    import logging
    logging.disable(logging.CRITICAL)
    asyncio.run(main())
