"""
Smoke test for issue #82: worker diagnostics.

  1. file requests produce health frames: a flood wait on a file is one
     `waiting` frame for upload.GetFileRequest, marked or failing the read
  2. exactly once: a history flood wait is still one frame
  3. same classification: a 503 Timeout or a file-reference error, none
  4. recovery: a later successful download sends the `ok`
  5. no change elsewhere: a client that is not an owned operation's notes
     nothing at the request seam
  6. a drop under a history page: failed_at {request, dc_id, connection: main}
  7. a drop on a download connection to another data centre: connection
     `download`, its data centre
  7b. Telethon's own connection-ending classes are tagged, with a canary
  8. nothing else gains failed_at: RPC errors, local errors, proxy_error
  9. the real worker process: off by default (no file, stderr empty), and on
     with the manifest key (schema lines only, no secrets)
 10. the schema refuses leaks; a broken log never breaks a job; the manifest
     key is validated

Offline: Telethon 1.45.0's real _call and download iterator over test_37 /
test_49's synthetic sender, real files, the real worker process (test_38's
harness). Sockets are blocked. Never Telegram.
"""
# To run: python -m tgdata.smoke_tests.test_53_worker_diagnostics

import asyncio
import inspect
import json
import logging
import os
from pathlib import Path
import re
import socket
import sys
import tempfile
import traceback
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from telethon import errors, functions, types
from telethon.errors import rpc_message_to_error
from telethon.errors import common as telethon_common

from tgdata import ProxyRefusedError, diagnostics, health, worker
from tgdata import worker_protocol as wire
from tgdata.connection_engine import ConnectionEngine, _CONNECTION_ENDED
from tgdata.smoke_tests import test_37_worker as t37
from tgdata.smoke_tests import test_38_worker_process as t38
from tgdata.smoke_tests import test_49_worker_media as t49

MEDIA = dict(group_id='@synthetic_room', after_id='100', limit=2, download_media=True)


def frames(events):
    return [(e['event']['verdict'], e['event']['request'], e['event']['wait_seconds']) for e in events]


def flood(seconds=9):
    return errors.FloodWaitError(request=None, capture=seconds)


async def media_read(s, file_error=None, cap=0, **extra):
    item = s.items[111]
    t49.configure_media(item)
    item.file_errors = {t49.ASSET_PHOTO: file_error} if file_error is not None else {}
    item.attach_sent_request = True
    params = dict(MEDIA, **extra)
    if cap:
        params['max_refused_files'] = cap
    return await s.call(**params)


async def test_01_a_file_flood_wait_is_one_waiting_frame():
    async with t37.Setup() as s:
        t49.enable(s)
        value, events = await media_read(s, flood(), cap=1)
        assert value['ok'] and frames(events) == [('waiting', 'upload.GetFileRequest', 9)], events
    async with t37.Setup() as s:
        t49.enable(s)
        value, events = await media_read(s, flood())
        assert not value['ok'] and value['error']['request'] == 'upload.GetFileRequest'
        assert frames(events) == [('waiting', 'upload.GetFileRequest', 9)], events


async def test_02_a_history_flood_wait_is_still_one_frame():
    async with t37.Setup() as s:
        error = errors.FloodWaitError(request=None, capture=7)
        s.items[111].scripts['GetHistoryRequest'] = [error]
        t37.attach_sent_request(s.items[111], 'GetHistoryRequest', error)
        value, events = await s.call()
        assert frames(events) == [('waiting', 'messages.GetHistoryRequest', 7)], events


async def test_03_timeouts_and_file_reference_errors_are_not_events():
    for error in (rpc_message_to_error(types.RpcError(-503, 'Timeout'), None),
                  errors.FileReferenceExpiredError(request=None)):
        async with t37.Setup() as s:
            t49.enable(s)
            value, events = await media_read(s, error, cap=1)
            assert value['ok'] and events == [], (error, events)


async def test_04_a_later_successful_download_recovers_the_wait():
    async with t37.Setup() as s:
        t49.enable(s)
        first, events = await media_read(s, flood(), cap=1)
        assert frames(events) == [('waiting', 'upload.GetFileRequest', 9)]
        second, events = await media_read(s, None)
        assert second['ok'] and ('ok', 'upload.GetFileRequest', None) in frames(events), events


async def test_05_clients_that_are_not_owned_note_nothing_at_the_seam():
    calls = []
    real = (health.capture_request_evidence, health.note_answer, health.note_rpc_error)
    with tempfile.TemporaryDirectory() as tmp:
        ini = Path(tmp) / 'a.ini'
        ini.write_text('[Telegram]\napi_id = 1\napi_hash = 0123456789abcdef0123456789abcdef\n'
                       f'session_file = {tmp}/a\n')
        client = ConnectionEngine(str(ini))._new_client()

        class Sender:
            def send(self, request, ordered=False):
                future = asyncio.get_running_loop().create_future()
                future.set_result(types.upload.File(types.storage.FileUnknown(), 0, b'x'))
                return future
        client._sender = Sender()
        with patch.object(health, 'capture_request_evidence', lambda *a: calls.append('capture')), \
                patch.object(health, 'note_answer', lambda *a: calls.append('answer')):
            await client._call(client._sender, t37.file_request())
    assert calls == [], calls
    assert real == (health.capture_request_evidence, health.note_answer, health.note_rpc_error)


async def test_06_a_drop_under_a_history_page_names_where():
    async with t37.Setup() as s:
        s.items[111].scripts['GetHistoryRequest'] = [asyncio.IncompleteReadError(b'', 8)]
        value, events = await s.call()
        assert value['error'] == {'category': 'operation_error', 'type': 'IncompleteReadError',
                                  'failed_at': {'request': 'messages.GetHistoryRequest', 'dc_id': 2,
                                                'connection': 'main'}}, value['error']
        assert 'request' not in value['error']


async def test_07_a_drop_on_a_download_connection_names_it():
    async with t37.Setup() as s:
        t49.enable(s)
        item = s.items[111]
        t49.configure_media(item)
        # As Telegram routes it: the main connection answers FILE_MIGRATE_4, and
        # Telethon borrows a download connection to data centre 4 for the file.
        item.file_errors = {t49.ASSET_PHOTO: errors.FileMigrateError(request=None, capture=4)}
        media_hook = item.hook

        class Borrowed:
            dc_id = 4
            def send(self, request, ordered=False):
                future = asyncio.get_running_loop().create_future()
                future.set_exception(asyncio.IncompleteReadError(b'', 8))
                return future

        def hook(client, sender):
            media_hook(client, sender)
            async def borrow(dc_id):
                assert dc_id == 4
                return Borrowed()
            async def give_back(sender):
                return None
            client._borrow_exported_sender = borrow
            client._return_exported_sender = give_back
        item.hook = hook
        value, events = await s.call(**MEDIA)
        assert value['error']['failed_at'] == {'request': 'upload.GetFileRequest', 'dc_id': 4,
                                               'connection': 'download'}, value['error']


async def test_07b_telethons_connection_ending_classes_are_tagged():
    cases = [telethon_common.InvalidBufferError(b'\x53\xfe\xff\xff'),        # the transport-level 429
             telethon_common.AuthKeyNotFound(),
             telethon_common.SecurityError('canary'),
             telethon_common.InvalidChecksumError(1, 2),
             telethon_common.TypeNotFoundError(0x1234, b'')]
    for error in cases:
        async with t37.Setup() as s:
            t49.enable(s)
            value, events = await media_read(s, error)
            assert value['error']['category'] == 'operation_error'
            assert value['error']['failed_at']['request'] == 'upload.GetFileRequest', (error, value['error'])
    # CANARY — after any Telethon upgrade: the classes and their bases the tag rule relies on.
    for name, base in (('InvalidBufferError', BufferError), ('AuthKeyNotFound', Exception),
                       ('SecurityError', Exception), ('InvalidChecksumError', Exception),
                       ('TypeNotFoundError', Exception)):
        cls = getattr(telethon_common, name)
        assert issubclass(cls, base) and issubclass(cls, _CONNECTION_ENDED), name


async def test_08_nothing_else_gains_failed_at():
    async with t37.Setup() as s:
        t49.enable(s)
        value, events = await media_read(s, flood())
        assert value['error']['category'] == 'telegram_error' and 'failed_at' not in value['error']
    assert 'failed_at' not in wire.describe_error(RuntimeError('local'))
    refused = ProxyRefusedError('http', 'refused', 502, 'x')
    refused._tgdata_failed_at = ('upload.GetFileRequest', 2, 'main')
    detail = wire.describe_error(refused)
    assert detail['category'] == 'proxy_error' and 'failed_at' not in detail
    drop = asyncio.IncompleteReadError(b'', 8)
    drop._tgdata_failed_at = ('upload.GetFileRequest', 2, 'main')
    assert wire.describe_error(drop)['failed_at'] == {'request': 'upload.GetFileRequest', 'dc_id': 2,
                                                      'connection': 'main'}
    drop._tgdata_failed_at = ('not a request name!', 'x', 'elsewhere')
    assert 'failed_at' not in wire.describe_error(drop)


def _log_lines(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


async def test_09_the_worker_process_off_by_default_and_on_with_the_key():
    with t38.setup() as (p, budget, join):
        assert p.line()['kind'] == 'ready'
        p.send(t38.request(1))
        assert p.line()['kind'] == 'result'
        p.eof()
        p.wait()                                   # asserts an empty stderr
        assert not list(p.root.glob('*.log'))
    def edit(root, manifest):
        manifest['diagnostics_log'] = 'worker-diagnostics.log'
    with t38.setup(edit=edit) as (p, budget, join):
        assert p.line()['kind'] == 'ready'
        p.send(t38.request(1))
        result = p.line()
        assert result['kind'] == 'result' and result['ok'], result
        p.eof()
        p.wait()
        lines = _log_lines(p.root / 'worker-diagnostics.log')
        events = [line['event'] for line in lines]
        assert events[0] == 'job_start' and events[-1] == 'job_end' and 'request' in events, events
        assert 'connect' in events, events
        for line in lines:
            assert set(line) == {'time', 'event', *diagnostics.SCHEMA[line['event']]}, line
            assert line['job'] == 1
        requests = [line['request'] for line in lines if line['event'] == 'request']
        assert 'messages.GetHistoryRequest' in requests, requests
        text = (p.root / 'worker-diagnostics.log').read_text()
        assert t37.SECRET not in text and str(p.root) not in text
        assert not re.search(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', text), 'an IP in the log'


async def test_10_media_lines_the_schema_and_a_broken_log():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'd.log'
        async with t37.Setup() as s:
            s.worker = worker.Worker(s.worker.accounts, worker_id='test-worker', read_budget=s.budget,
                                     join_budget=s.join, media_directory=s.root / 'media',
                                     diagnostics_log=path)
            value, events = await media_read(s, flood(), cap=1)
            assert value['ok']
            lines = _log_lines(path)
            files = [line for line in lines if line['event'] == 'file']
            assert [(f['outcome'], f['error']) for f in files] == [('marked', 'FLOOD_WAIT_X'), ('ok', None)], files
            chunks = [line for line in lines if line['event'] == 'request' and line['request'] == 'upload.GetFileRequest']
            assert chunks[0]['outcome'] == 'FLOOD_WAIT_X' and chunks[0]['wait_seconds'] == 9
            assert any(c['outcome'] == 'ok' and c['bytes'] for c in chunks), chunks
            assert all(c['connection'] == 'main' and c['dc_id'] == 2 for c in chunks)
            # A log that stops writing never changes a job.
            s.worker._diagnostics._file.close()
            again, _ = await media_read(s, None)
            assert again['ok'] and s.worker._diagnostics.failed
    # The schema drops anything that is not a short token, and unknown keys.
    with tempfile.TemporaryDirectory() as tmp:
        log = diagnostics.DiagnosticsLog(Path(tmp) / 'x.log')
        log.write('request', {'request': 'free text with spaces'})
        log.write('request', {'request': 'ok', 'proxy': 'host'})
        log.write('nonsense', {})
        log.write('file', {'message_id': 5, 'outcome': 'ok'})
        log.close()
        lines = _log_lines(Path(tmp) / 'x.log')
        assert log.dropped == 3 and len(lines) == 1 and lines[0]['message_id'] == 5
    # The manifest key: resolved, its directory must exist; unknown keys still refused.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        t37.fixture(root, 111)
        (root / 'read.sqlite3').touch()
        base = dict(version=1, worker_id='w', read_budget='read.sqlite3',
                    accounts=[dict(account_id='111', config_path='account-111.ini')])
        (root / 'w.json').write_text(json.dumps(dict(base, diagnostics_log='diag.log')))
        assert worker.load_inventory(root / 'w.json')['diagnostics_log'] == (root / 'diag.log').resolve()
        for bad in ('missing/diag.log', '.'):
            (root / 'w.json').write_text(json.dumps(dict(base, diagnostics_log=bad)))
            try:
                worker.load_inventory(root / 'w.json')
                raise AssertionError(bad)
            except wire.WorkerError as error:
                assert error.field == 'diagnostics_log', error.field
        (root / 'w.json').write_text(json.dumps(dict(base, diagnostics='x')))
        try:
            worker.load_inventory(root / 'w.json')
            raise AssertionError('unknown key accepted')
        except wire.WorkerError:
            pass


async def main():
    tests = [value for name, value in globals().items()
             if name.startswith('test_') and inspect.iscoroutinefunction(value)]
    passed = 0
    with patch.object(socket.socket, 'connect', side_effect=AssertionError('network forbidden')), \
            patch.object(socket.socket, 'connect_ex', side_effect=AssertionError('network forbidden')):
        for test in tests:
            try:
                await asyncio.wait_for(test(), 120)
                print('PASS', test.__name__, flush=True)
                passed += 1
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                print('FAIL', test.__name__, flush=True)
    print('Passed: {}/{}'.format(passed, len(tests)), flush=True)
    return int(passed != len(tests))


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    raise SystemExit(asyncio.run(main()))
