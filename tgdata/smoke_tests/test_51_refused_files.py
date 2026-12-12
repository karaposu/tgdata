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

from datetime import timedelta

from telethon import errors, functions, types
from telethon.errors import rpc_message_to_error

from tgdata import BatchFormatError, MessageBatch, SQLiteSyncStore
from tgdata import batch_files, worker_protocol as wire
from tgdata.album import AlbumAssemblyError, TelegramPost, assemble_albums
from tgdata.backfill import BackfillPrepareContext, BackfillStartRequest
from tgdata.backfill_engine import BackfillEngine
from tgdata.message_batch import _interrupted_prefix
from tgdata.photo_trails import PhotoTrailError, PhotoTrailPolicy, PhotoTrailView, fold_photo_trails
from tgdata.sync_engine import SyncEngine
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


# ---------------------------------------------------------------------------
# The format (criteria 2-4)
# ---------------------------------------------------------------------------
MARK = {'reason': 'refused', 'error': 'FLOOD_WAIT_X'}


def _marked_media(asset=9001, error='FLOOD_WAIT_X'):
    media = _media('photo', asset, size=len(PHOTO_BYTES))
    media['not_downloaded'] = {'reason': 'refused', 'error': error}
    return media


def marked_batch(error='FLOOD_WAIT_X', stop='limit'):
    return MessageBatch._from_records(CHAT, 100, [
        _record(101, media=_marked_media(error=error)),
        _record(102, media=_media('document', 9002, size=len(DOC_BYTES), blob=_blob(DOC_BYTES))),
    ], 'download', stop)


def refused(change, base=None, message=None):
    document = (base if base is not None else marked_batch()).to_dict()
    change(document)
    error = t18.rejected(BatchFormatError, lambda: MessageBatch.from_json(t19.signed(document)))
    if message is not None:
        assert str(error) == message, str(error)


def _first_media(document):
    return document['messages'][0]['media']


async def test_marked_batch_is_version_2_and_round_trips():
    batch = marked_batch()
    assert batch.version == 2 and batch.to_dict()['version'] == 2
    again = MessageBatch.from_json(batch.to_json())
    assert again.to_json() == batch.to_json() and again.batch_id == batch.batch_id
    media = batch.messages[0]['media']
    assert media['blob'] is None and media['not_downloaded'] == MARK
    assert set(media['not_downloaded']) == {'reason', 'error'}
    for name in (None, 'Timeout', 'INTERDC_X_CALL_RICH_ERROR', 'x' * 128):
        assert marked_batch(error=name).version == 2
    prefix = _interrupted_prefix(batch)
    assert prefix.version == 2 and prefix.stop_reason == 'interrupted' and prefix.messages == batch.messages


async def test_refined_rule_refuses_every_illegal_combination():
    blob = _blob(PHOTO_BYTES)
    refused(lambda d: _first_media(d).update(blob=blob), message='media cannot have both a blob and a file mark')
    refused(lambda d: d['messages'][1]['media'].update(blob=None))     # neither, beside another mark
    refused(lambda d: _first_media(d).update(kind='webpage', downloadable=False, id=None))
    refused(lambda d: _first_media(d).update(downloadable=False))
    references = MessageBatch._from_records(CHAT, 100, [_record(101, media=_media('photo', 9001))],
                                            'references', 'limit').to_dict()
    references['messages'][0]['media']['not_downloaded'] = dict(MARK)
    references['version'] = 2
    t18.rejected(BatchFormatError, lambda: MessageBatch.from_json(t19.signed(references)))
    refused(lambda d: d.update(version=1), message='file marks require a version-2 value')
    for mark in (None, 'refused', [], dict(MARK, seconds=9), {'reason': 'refused'},
                 dict(MARK, reason='too_large'), dict(MARK, reason=['refused']), dict(MARK, reason=None),
                 dict(MARK, error=420), dict(MARK, error=''), dict(MARK, error='Wait 9 seconds'),
                 dict(MARK, error='x' * 129), dict(MARK, error='9_STARTS_WITH_A_DIGIT')):
        refused(lambda d, mark=mark: _first_media(d).__setitem__('not_downloaded', mark))
    for version in (True, 3, 2.0, '2', None):
        refused(lambda d, version=version: d.update(version=version))
    unmarked = constructed_values()['batch_download']
    refused(lambda d: d.update(version=2), base=unmarked,
            message='message-batch version does not match its file marks')
    refused(lambda d: _first_media(d).update(blob=None), base=unmarked)  # 0.1.6's own mutation


def _v016_version_check(document):
    # tgdata 0.1.6's message_batch._validate_document, its first check, verbatim.
    if (document['schema'] != 'tgdata.message-batch' or type(document['version']) is not int
            or document['version'] != 1):
        raise BatchFormatError('unsupported message-batch schema or version')


async def test_0_1_6_validator_refuses_version_2_clearly():
    error = t18.rejected(BatchFormatError, lambda: _v016_version_check(marked_batch().to_dict()))
    assert str(error) == 'unsupported message-batch schema or version'
    _v016_version_check(constructed_values()['batch_download'].to_dict())


# ---------------------------------------------------------------------------
# The engine and the worker, real Telethon _call and iterator (criteria 5-9)
# ---------------------------------------------------------------------------
def wparams(refused=None, *, limit=2, media=True):
    value = dict(group_id='@synthetic_room', after_id='100', limit=limit, download_media=media)
    if refused is not None:
        value['max_refused_files'] = refused
    return value


def sent_files(item, asset):
    return sum(1 for sent, _, _ in item.file_requests if sent == asset)


def verify(root, data):
    batch = MessageBatch(data)
    for row in batch.messages:
        media = row['media']
        if media is None or media['blob'] is None:
            continue
        stored = (root / media['blob']['path']).read_bytes()
        assert len(stored) == media['blob']['size']
        assert hashlib.sha256(stored).hexdigest() == media['blob']['sha256']
    assert not list(root.glob('.tgdata-media-*'))
    return batch


def flood(seconds=9):
    return errors.FloodWaitError(request=None, capture=seconds)


def timeout():
    return rpc_message_to_error(types.RpcError(-503, 'Timeout'), None)


def file_waits(events):
    # #82: a flood wait on a file request produces a health frame, marked or not.
    return [(e['event']['verdict'], e['event']['request'], e['event']['wait_seconds']) for e in events]


async def test_flood_wait_marks_the_file_and_the_read_continues():
    async with t37.Setup() as s:
        root = t49.enable(s)
        item = s.items[111]
        t49.configure_media(item)
        error = flood()
        item.file_errors, item.attach_sent_request = {t49.ASSET_PHOTO: error}, True
        value, events = await s.call(**wparams(1))
        assert value['ok'] and value['partial_result'] is None
        assert file_waits(events) == [('waiting', 'upload.GetFileRequest', 9)]  # #82
        assert isinstance(error.request, functions.InvokeWithoutUpdatesRequest)
        batch = verify(root, value['data'])
        assert batch.version == 2 and batch.stop_reason == 'limit' and batch.next_after_id == 102
        photo, video = (row['media'] for row in batch.messages)
        assert photo['blob'] is None and photo['not_downloaded'] == MARK
        assert 'not_downloaded' not in video and video['blob']['size'] == len(t49.VIDEO)
        assert sent_files(item, t49.ASSET_PHOTO) == 1 and sent_files(item, t49.ASSET_VIDEO) >= 1
        assert 'wait_seconds' not in json.dumps(value['data']) and '"9"' not in json.dumps(photo)


async def test_canary_timeout_marks_after_telethons_single_retry():
    async with t37.Setup() as s:
        root = t49.enable(s)
        item = s.items[111]
        t49.configure_media(item)
        item.file_errors, item.attach_sent_request = {t49.ASSET_PHOTO: timeout()}, True
        value, events = await s.call(**wparams(1))
        assert value['ok'] and events == []
        photo = verify(root, value['data']).messages[0]['media']
        assert photo['not_downloaded'] == {'reason': 'refused', 'error': 'Timeout'}
        # Telethon 1.45.0/1.46.0 _DirectDownloadIter retries a timeout exactly once.
        assert sent_files(item, t49.ASSET_PHOTO) == 2


async def test_cap_reraises_the_next_refusal_with_the_marked_prefix():
    async with t37.Setup() as s:
        root = t49.enable(s)
        item = s.items[111]
        t49.configure_media(item, third=True)
        first, second = flood(9), flood(11)
        item.file_errors = {t49.ASSET_PHOTO: first, t49.ASSET_SECOND_PHOTO: second}
        item.attach_sent_request = True
        seen, original = [], s.worker._frames
        def frames(job, value, error, collector):
            seen.append(error)
            return original(job, value, error, collector)
        s.worker._frames = frames
        value, events = await s.call(**wparams(1, limit=3))
        assert not value['ok'] and seen[-1] is second
        assert file_waits(events) == [('waiting', 'upload.GetFileRequest', 9),
                                      ('waiting', 'upload.GetFileRequest', 11)]  # #82
        assert value['error']['wait_seconds'] == 11 and value['error']['request'] == 'upload.GetFileRequest'
        partial = verify(root, value['partial_result'])
        assert partial.version == 2 and partial.stop_reason == 'interrupted' and partial.next_after_id == 102
        assert partial.messages[0]['media']['not_downloaded'] == MARK
        assert partial.messages[1]['media']['blob']['size'] == len(t49.VIDEO)
    async with t37.Setup() as s:
        root = t49.enable(s)
        item = s.items[111]
        t49.configure_media(item, third=True)
        item.file_errors = {t49.ASSET_PHOTO: flood(9), t49.ASSET_SECOND_PHOTO: timeout()}
        item.attach_sent_request = True
        value, events = await s.call(**wparams(2, limit=3))
        batch = verify(root, value['data'])
        assert value['ok'] and batch.version == 2 and batch.next_after_id == 103
        assert [row['media'].get('not_downloaded', {}).get('error') for row in batch.messages] == \
            ['FLOOD_WAIT_X', None, 'Timeout']


async def _excluded(error, *, attach=True, configure=None, patch_link=False, budget=None):
    async with t37.Setup() as s:
        root = t49.enable(s)
        item = s.items[111]
        t49.configure_media(item)
        if configure is not None:
            configure(item)
        if error is not None:
            item.file_errors, item.attach_sent_request = {t49.ASSET_VIDEO: error}, attach
        if budget is not None:
            s.budget.configure(111, budget)
        if patch_link:
            original, calls = batch_files.os.link, []
            def link(source, destination):
                calls.append(destination)
                if len(calls) == 2:
                    raise OSError('synthetic link failure')
                return original(source, destination)
            with patch.object(batch_files.os, 'link', link):
                value, _ = await s.call(**wparams(1))
        else:
            value, _ = await s.call(**wparams(1, limit=1 if budget is not None else 2))
        assert not value['ok'], value
        partial = value['partial_result']
        if partial is not None and partial['messages']:
            batch = verify(root, partial)
            assert batch.version == 1 and all('not_downloaded' not in row['media'] for row in batch.messages)
        return value


async def test_exclusions_fail_the_read_as_today():
    other = flood()
    other.request = functions.InvokeWithoutUpdatesRequest(functions.help.GetConfigRequest())
    cases = [
        (flood(), dict(attach=False), 'FloodWaitError'),                       # local raise: bare request
        (other, dict(attach=False), 'FloodWaitError'),                         # an answer about another request
        (errors.FloodPremiumWaitError(request=None, capture=9), {}, 'FloodPremiumWaitError'),
        (errors.FrozenMethodInvalidError(request=None), {}, 'FrozenMethodInvalidError'),
        (errors.AuthKeyUnregisteredError(request=None), {}, 'AuthKeyUnregisteredError'),
        (ConnectionError('synthetic cut'), {}, 'ConnectionError'),
    ]
    for error, options, kind in cases:
        value = await _excluded(error, **options)
        assert value['error']['type'] == kind, (kind, value['error'])
        assert value['partial_result']['next_after_id'] == '101', kind
    value = await _excluded(None, patch_link=True)
    assert value['error']['type'] == 'OSError' and value['partial_result']['next_after_id'] == '101'
    def wrong_size(item):
        messages = t49.media_messages()
        messages[1].media.document.size += 1
        item.scripts['GetHistoryRequest'] = [t18.response(list(reversed(messages)))]
    value = await _excluded(None, configure=wrong_size)
    assert value['error']['type'] == 'BatchStorageError' and value['partial_result']['next_after_id'] == '101'
    def video_only(item):
        item.scripts['GetHistoryRequest'] = [t18.response([t49.media_messages()[1]])]
    value = await _excluded(errors.FileReferenceExpiredError(request=None), configure=video_only, budget=1)
    assert value['error']['type'] == 'ReadBudgetExceeded' and value['partial_result']['next_after_id'] == '100'


async def test_worker_parameter_is_strict_and_absent_equals_zero():
    async with t37.Setup() as s:
        t49.enable(s)
        bad = [dict(wparams(), max_refused_files=value) for value in (True, False, -1, 3, '1', 1.0, None, [])]
        bad += [wparams(1, media=False), dict(group_id='@synthetic_room', max_refused_files=1),
                dict(group_id='@synthetic_room', download_media=True, max_refused_files=201)]
        for options in bad:
            try:
                s.job(**options)
            except wire.WorkerError as error:
                assert (error.code, error.field) == ('invalid_parameters', 'max_refused_files'), options
            else:
                raise AssertionError('accepted {}'.format(options))
        assert s.job(**wparams()).parameters == s.job(**wparams(0)).parameters
        assert 'max_refused_files' not in s.job(**wparams(0)).options()
        assert s.job(**wparams(2)).options()['max_refused_files'] == 2
        default = s.job(group_id='@synthetic_room', download_media=True, max_refused_files=200)
        assert default.options()['max_refused_files'] == 200
        assert not s.items[111].clients


async def test_off_or_unused_matches_0_1_6():
    for refused in (None, 0, 1, 2):
        async with t37.Setup() as s:
            t49.enable(s)
            t49.configure_media(s.items[111])
            value, events = await s.call(**wparams(refused))
            assert value['ok'] and not events
            assert _identity(MessageBatch(value['data'])) == GOLDEN['worker_media_read'], refused
    for refused in (0, 1):
        tg, _, sender = t19.instance()
        sender.files[t19.ASSET_ID] = t19.PAYLOAD
        t19.script_messages(sender, [t19.document(101), t19.photo(102)])
        batch = await tg.batch_engine.fetch_batch(7, after_id=100, limit=2, download_media_to=t19.directory(),
                                                  max_refused_files=refused)
        assert _identity(batch) == GOLDEN['engine_download_read'], refused
    tg, _, sender = t19.instance()
    for options in (dict(max_refused_files=1), dict(max_refused_files=True, download_media_to=t19.directory())):
        try:
            await tg.batch_engine.fetch_batch(7, after_id=100, limit=2, **options)
        except BatchFormatError:
            pass
        else:
            raise AssertionError('accepted {}'.format(options))
    assert not sender.calls


# ---------------------------------------------------------------------------
# Containers (criterion 10)
# ---------------------------------------------------------------------------
def trail_batch(error='FLOOD_WAIT_X', blob=False):
    photo = (_media('photo', 9001, size=len(PHOTO_BYTES), blob=_blob(PHOTO_BYTES)) if blob
             else _marked_media(error=error))
    return MessageBatch._from_records(CHAT, 100, [_record(101, text='anchor'),
                                                  _record(102, text=None, media=photo)], 'download', 'limit')


def _keys_of(batch):
    return {'tg:{}:message:{}'.format(CHAT, row['id']): None for row in batch.messages}


async def test_posts_and_views_are_version_2_only_with_a_mark():
    batch = trail_batch()
    posts = assemble_albums(batch, previous=_keys_of(batch))
    assert [post.to_dict()['version'] for post in posts] == [1, 2]
    view = fold_photo_trails(list(posts), policy=PhotoTrailPolicy(enabled=True))
    assert view.to_dict()['version'] == 2 and view.folded_photos == 1
    assert view.groups == ((posts[0].post_id, posts[1].post_id),)
    assert PhotoTrailView.from_json(view.to_json()).to_json() == view.to_json()
    plain = fold_photo_trails([posts[0]], policy=PhotoTrailPolicy(enabled=True))
    assert plain.to_dict()['version'] == 1
    # Replaying the identical marked batch is idempotent.
    previous = {post.post_id: post for post in posts}
    again = assemble_albums(batch, previous=previous)
    assert [post.revision for post in again] == [post.revision for post in posts]
    # A re-observation that differs is a conflict, as for any changed member.
    for changed in (trail_batch(blob=True), trail_batch(error='Timeout')):
        t18.rejected(AlbumAssemblyError, lambda changed=changed: assemble_albums(changed, previous=previous))
    # Forged versions are refused.
    from tgdata.album import _revision
    forged = posts[1].to_dict()
    forged['version'] = 1
    forged['revision'] = _revision(forged)
    t18.rejected(AlbumAssemblyError, lambda: TelegramPost(forged))
    forged = posts[0].to_dict()
    forged['version'] = 2
    forged['revision'] = _revision(forged)
    error = t18.rejected(AlbumAssemblyError, lambda: TelegramPost(forged))
    assert str(error) == 'post version does not match its file marks'
    forged = view.to_dict()
    forged['version'] = 1
    forged['revision'] = _revision(forged)
    error = t18.rejected(PhotoTrailError, lambda: PhotoTrailView(forged))
    assert str(error) == 'view version does not match its posts'


# ---------------------------------------------------------------------------
# Persisted state (criterion 11)
# ---------------------------------------------------------------------------
async def _forbidden_reader(*args, **kwargs):
    raise AssertionError('replay must not read the source')


def _forbidden_clock():
    raise AssertionError('replay must not read the clock')


def _media_root():
    root = Path(tempfile.mkdtemp(dir=str(t18.TMP))).resolve()
    digest = hashlib.sha256(DOC_BYTES).hexdigest()
    (root / digest).write_bytes(DOC_BYTES)   # only the unmarked record has a file
    return root, root / digest


async def test_sync_saves_reloads_and_replays_a_version_2_pending_batch():
    batch, (root, blob) = marked_batch(), _media_root()
    path, calls = t18.TMP / 'sync.sqlite3', []
    async def reader(chat_id, **options):
        calls.append(options)
        return batch
    engine = SyncEngine(reader, SQLiteSyncStore(path))
    await engine.initialize(CHAT, after_id=100, media_mode='download')
    assert (await engine.prepare(CHAT, limit=2, download_media_to=root)).to_json() == batch.to_json()
    replay = await SyncEngine(_forbidden_reader, SQLiteSyncStore(path, create=False)).prepare(
        CHAT, download_media_to=root)
    assert replay.to_json() == batch.to_json() and replay.version == 2 and len(calls) == 1
    blob.unlink()   # replay verifies the unmarked record's file, and only that one
    try:
        await SyncEngine(_forbidden_reader, SQLiteSyncStore(path, create=False)).prepare(CHAT, download_media_to=root)
    except FileNotFoundError:
        pass
    else:
        raise AssertionError('replay skipped the unmarked file check')


async def test_backfill_saves_reloads_and_replays_a_version_2_pending_batch():
    batch, (root, _) = marked_batch(), _media_root()
    path, now = t18.TMP / 'backfill.sqlite3', t19.NOW + timedelta(seconds=10)
    async def reader(chat_id, **options):
        return batch
    request = BackfillStartRequest(collection_id='refused-files', chat_id=CHAT, run_id='run-1',
                                   destination_id='archive', pause_seconds=0, expected_predecessor=None,
                                   origin='imported', after_id=100, batch_size=2, media_mode='download',
                                   start_date=t19.NOW - timedelta(days=1), end_date=t19.NOW + timedelta(seconds=1))
    engine = BackfillEngine(SQLiteSyncStore(path), 'refused-files', read_batch=reader, clock=lambda: now)
    context = BackfillPrepareContext.from_status((await engine.start(request, submission='new')).status)
    turn = await engine.prepare(context, download_media_to=root)
    assert turn.batch.to_json() == batch.to_json()
    replay = await BackfillEngine(SQLiteSyncStore(path, create=False), 'refused-files',
                                  read_batch=_forbidden_reader, clock=_forbidden_clock).prepare(
        context, download_media_to=root)
    assert replay.batch.to_json() == batch.to_json() and replay.batch.version == 2


# ---------------------------------------------------------------------------
# Canaries (criterion 12). The first, "a file-chunk error carries the sent
# InvokeWithoutUpdatesRequest", is test_37's test_real_sender_attaches_the_sent_request.
# The second is test_canary_timeout_marks_after_telethons_single_retry above.
# ---------------------------------------------------------------------------
async def test_canary_strict_client_flood_memory_is_inert():
    async with t37.Setup() as s:
        t49.enable(s)
        item = s.items[111]
        t49.configure_media(item)
        item.file_errors, item.attach_sent_request = {t49.ASSET_PHOTO: flood(9)}, True
        value, _ = await s.call(**wparams(1))
        assert value['ok'] and sent_files(item, t49.ASSET_VIDEO) >= 1
        # Telethon stores the wait under the sent wrapper's id but checks the inner
        # request's id, so the strict client never refuses the next file locally.
        memory = item.clients[-1]._flood_waited_requests
        assert set(memory) == {functions.InvokeWithoutUpdatesRequest.CONSTRUCTOR_ID}
        assert functions.upload.GetFileRequest.CONSTRUCTOR_ID not in memory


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
