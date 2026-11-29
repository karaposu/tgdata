"""Refused files (#81): a worker read keeps a message whose file Telegram refuses.

Offline, in the real composition: Telethon's own _call and download iterator
over the existing fake senders, real files, network forbidden.
Run: python -m tgdata.smoke_tests.test_51_refused_files
"""

import asyncio
import hashlib
import inspect
import json
import logging
import os
from pathlib import Path
import socket
import sys
import tempfile
import traceback
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tgdata import MessageBatch
from tgdata.album import assemble_albums
from tgdata.message_batch import _interrupted_prefix
from tgdata.photo_trails import PhotoTrailPolicy, fold_photo_trails
from tgdata.smoke_tests import test_18_read_budget as t18
from tgdata.smoke_tests import test_19_message_batches as t19
from tgdata.smoke_tests import test_49_worker_media as t49

t37 = t49.f
CHAT = -1000000000007
DATE = '2023-11-14T22:13:20.000000Z'
PHOTO_BYTES = b'synthetic-photo\x00' * 64
DOC_BYTES = b'synthetic-document\x00' * 80


# ---------------------------------------------------------------------------
# Unmarked values: identity fixed against tgdata 0.1.6 (#81 plan step 1).
# Computed by running this module's golden_values() on unmodified 0.1.6 code
# (branch feat/81-worker-undownloadable-files before the format change), then
# frozen here: canonical-JSON SHA-256 and the value's own id (batch_id/revision).
# ---------------------------------------------------------------------------
GOLDEN = {
    'batch_download': ['b00fe74a80d32ba0b40ae99591680ed76d20a81fda6aefe0195d431c94adbfa8',
                         '3967d3f9de550dbea3ebfd6fb66698da6c0739f07f4ff7b62bb18af59f633b75'],
    'batch_empty_end': ['81ee7985418e4c3d18e33ad99dbfab0ad95e5dbd9366f97ae22dc0b2be4efd91',
                          'a4ff02d39dbd0dacc79b0672ca2609b1b49c7ff3aab81b58d85dbfb77453e258'],
    'batch_interrupted_prefix': ['b98306398b19cfdd28185d6e171023fab6cc1fea149989e2386cfff876fe6679',
                                   '1e1f0ded6bf0fe2dce9fec1c5daf67057c745baec98a9c84088a0293808cd9a0'],
    'batch_references': ['a7d67cb3e409060b12a035814a59d557ae8494b8340cb07c239c79bdecd092dc',
                           '6339f462b100bbcfd4395e3322c707bb3ade7ebed06f9240adbada855acb76e4'],
    'engine_download_read': ['95f9254e59966549f5550c8c53b0455aa5561d97ae7e15e5e8a1370c64daea33',
                               '29da754b869ed47927920024a52d1e8e77fc1f3031d4942c775802344d818add'],
    'post_0': ['e6f4193adb83a29cd97298ced9ec10d3f21ac398f7e4b5bee4e1aa7b52322b1b',
                 '3a6f4cfeda32db5581515d4cd23afb626222bf1eafa34f82b4403555daf13dc2'],
    'post_1': ['3bb51b0b95ff5cb4c6f4d801bd46c057772b656ebb8a0b9d25675b5426ce4df8',
                 'cb9d4f94706cda734fc0283f1d0cf87c3991076c241fe11e6d4c32191fc70947'],
    'post_2': ['2d622589e4ec226dc2f0dab795fcabf74ef74a1d5d34de9ab64b9df9fb9c74ac',
                 'cfaab2d3e68427cc7acf44e91579c69906fbc68563f9c47adf87394f1f6d7c5c'],
    'view': ['8ab5b06f2e44182e07a066d3332423ac77e8aa66f7b6efc2e56a32e4f437542d',
               '4aa0d5319c32b608b8c469e86fb4a534d3956bdfde4acd01a2eac45b810fb22d'],
    'worker_media_read': ['5a8d52cea840b57b25743048ac2bb50c6c4e04a4c8dec39c9d2fb4436662670a',
                            '68cdd83c6ce7caefb7a98c8464af2af8f565b741799e7c0ec022364e8d199309'],
}


def _blob(data):
    digest = hashlib.sha256(data).hexdigest()
    return {'sha256': digest, 'size': len(data), 'path': digest}


def _media(kind, asset, *, size=None, downloadable=True, blob=None, mime=None, name=None):
    return {'kind': kind, 'id': str(asset) if asset is not None else None, 'mime_type': mime,
            'file_name': name, 'size': size, 'downloadable': downloadable, 'blob': blob}


def _record(mid, *, media=None, grouped=None, action=None, text='synthetic', sender='88'):
    return {'id': str(mid), 'kind': 'service' if action else 'message', 'date': DATE, 'edit_date': None,
            'text': text, 'sender': {'id': sender, 'name': 'Author', 'username': None},
            'post_author': None, 'reply_to_id': None, 'forward_from_id': None,
            'grouped_id': str(grouped) if grouped is not None else None,
            'service_action': action, 'media': media}


def constructed_values():
    """Representative unmarked values built through the public constructors."""
    group = (1 << 60) + 7
    download = MessageBatch._from_records(CHAT, 100, [
        _record(101, grouped=group, media=_media('photo', 9001, size=len(PHOTO_BYTES), blob=_blob(PHOTO_BYTES))),
        _record(102, grouped=group, media=_media('document', 9002, size=len(DOC_BYTES), mime='application/pdf',
                                                 name='a.pdf', blob=_blob(DOC_BYTES))),
        _record(103, media=_media('photo', 9003, size=len(PHOTO_BYTES), blob=_blob(PHOTO_BYTES))),
        _record(104, text='caption-free text'),
    ], 'download', 'limit')
    references = MessageBatch._from_records(CHAT, 200, [
        _record(201, media=_media('photo', 9101, size=len(PHOTO_BYTES))),
        _record(202, media=_media('webpage', None, downloadable=False)),
        _record(203, media=_media('poll', None, downloadable=False)),
        _record(204, action='MessageActionChatAddUser', text=''),
    ], 'references', 'end')
    empty = MessageBatch._from_records(CHAT, 300, [], 'download', 'end')
    prefix = _interrupted_prefix(download)
    previous = {key: None for key in dict.fromkeys(
        'tg:{}:{}'.format(CHAT, part) for part in ('album:{}'.format(group), 'message:103', 'message:104'))}
    posts = assemble_albums(download, previous=previous)
    view = fold_photo_trails(list(posts), policy=PhotoTrailPolicy(enabled=True))
    values = {'batch_download': download, 'batch_references': references, 'batch_empty_end': empty,
              'batch_interrupted_prefix': prefix, 'view': view}
    for index, post in enumerate(posts):
        values['post_{}'.format(index)] = post
    return values


async def real_reads():
    """Two unmarked reads in the real composition (critic Risk 3)."""
    values = {}
    async with t37.Setup() as s:
        t49.enable(s)
        t49.configure_media(s.items[111])
        value, events = await s.call(**t49.params())
        assert value['ok'] and not events
        values['worker_media_read'] = MessageBatch(value['data'])
    tg, _, sender = t19.instance()
    sender.files[t19.ASSET_ID] = t19.PAYLOAD
    t19.script_messages(sender, [t19.document(101), t19.photo(102)])
    values['engine_download_read'] = await tg.get_message_batch(
        7, after_id=100, limit=2, download_media_to=t19.directory())
    return values


def _identity(value):
    text = value.to_json()
    ident = value.batch_id if isinstance(value, MessageBatch) else value.revision
    return [hashlib.sha256(text.encode('utf-8')).hexdigest(), ident]


async def golden_values():
    values = constructed_values()
    values.update(await real_reads())
    return {name: _identity(value) for name, value in sorted(values.items())}


async def test_unmarked_values_keep_their_0_1_6_identity():
    assert GOLDEN, 'goldens not recorded'
    assert await golden_values() == GOLDEN


def main():
    tests = [test for name, test in globals().items() if name.startswith('test_')]
    passed = 0
    with tempfile.TemporaryDirectory(prefix='tgdata_refused_files_') as tmp, \
            patch.object(socket.socket, 'connect', side_effect=AssertionError('network forbidden')), \
            patch.object(socket.socket, 'connect_ex', side_effect=AssertionError('network forbidden')):
        t18.TMP = Path(tmp)
        if '--print-goldens' in sys.argv:
            print(json.dumps(asyncio.run(golden_values()), indent=1, sort_keys=True))
            return 0
        for test in tests:
            try:
                if inspect.iscoroutinefunction(test):
                    asyncio.run(asyncio.wait_for(test(), 60))
                else:
                    test()
                print('PASS', test.__name__, flush=True)
                passed += 1
            except Exception:
                traceback.print_exc()
                print('FAIL', test.__name__, flush=True)
    print('Passed: {}/{}'.format(passed, len(tests)), flush=True)
    return int(passed != len(tests))


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    raise SystemExit(main())
