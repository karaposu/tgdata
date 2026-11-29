#!/usr/bin/env python3
"""
Experiment for tgdata #79 (critic.md, REORDER): when a worker read's file chunks
are given GENEROUS tolerance, does a file that fails today complete — and what
pattern of temporary answers does Telegram actually give?

It runs tgdata's real worker (tgdata 0.1.6, Telethon 1.45.0) for ONE read_batch
job with download_media on, against the real account, using a COPY of the
account's session. A prototype tolerance is injected at the client's _call seam,
for upload.GetFileRequest chunks only:
  - flood waits up to --wait-bound seconds (default 60) are waited out;
  - server errors (503 Timeout and Telethon's other server-side errors) are retried
    after 2 s;
  - at most --chunk-failures consecutive failures per chunk (default 6);
  - a file stops being tolerated after --file-seconds (default 600);
  - any single attempt pending longer than --attempt-seconds (default 180) is
    recorded as a hang and given up.
Everything else stays as strict as the worker is today.

It records, per file: the message id, declared size, every chunk outcome (ok,
FLOOD_WAIT seconds, server error, other) with the attempt's duration, and
whether the file completed. It prints one JSON summary at the end. No message
text, no file contents, no session data and no addresses are printed.

SAFETY — read before running:
  * Nothing else may use this account's session while this runs. Telegram
    revokes a session key used from two places at once (AUTH_KEY_DUPLICATED),
    which logs the account out. Stop the account's normal reader first, then pass
    --exclusive-confirmed.
  * The session file is copied; the original is never opened.
  * It never logs in and never asks for a code (the worker refuses to).
  * It does not change any saved read position: worker reads are stateless.
  * Downloaded files go to a temporary directory, deleted at the end unless
    --keep-files is given.
  * It charges the copy's own temporary read budget, not the account's real one.

Usage (in a fresh virtual environment):
    pip install "tgdata[proxy]==0.1.6" "telethon==1.45.0"
    python experiment_download_probe.py --config /path/to/account.ini \\
        --account-id 123456789 --group @some_group --after-id 1000 --limit 10 \\
        --exclusive-confirmed > result.json

The config is the account's tgdata [Telegram] section, unchanged (proxy and
transport included). Its session_file is copied; the copy is what connects.
"""
from __future__ import annotations

import argparse
import asyncio
import configparser
import json
import logging
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

import contextvars

import telethon
from telethon import TelegramClient, errors, functions

import tgdata
from tgdata import ReadBudget, worker_protocol as wire
from tgdata.connection_engine import _client_class
from tgdata.worker_engine import Worker, WorkerAccount

SERVER = (errors.ServerError, errors.RpcCallFailError, errors.RpcMcgetFailError,
          errors.InterdcCallErrorError, errors.TimedOutError, errors.InterdcCallRichErrorError)
WAITS = (errors.FloodWaitError, errors.FloodPremiumWaitError)

FILES = []                       # one dict per file download, in order
CURRENT = {'file': None}         # the file being downloaded (downloads are sequential)
START = time.monotonic()
HOSTS = []                       # every WebSocket hostname a connection was built for (public Telegram names)
EXPORTING = contextvars.ContextVar('probe79_exporting', default=False)


def now():
    return round(time.monotonic() - START, 3)


def install(args):
    cls = _client_class(TelegramClient)
    strict_call = cls._call
    strict_download = cls.download_media

    async def tolerant_call(self, sender, request, ordered=False, flood_sleep_threshold=None):
        record = CURRENT['file']
        if (record is None or not isinstance(request, functions.upload.GetFileRequest)
                or getattr(self, '_tgdata_account_operation', None) is None):
            return await strict_call(self, sender, request, ordered, flood_sleep_threshold)
        failures = 0
        while True:
            began = time.monotonic()
            try:
                # asyncio.timeout keeps the attempt in this task: owned operations are task-scoped.
                async with asyncio.timeout(args.attempt_seconds):
                    result = await strict_call(self, sender, request, ordered, flood_sleep_threshold)
            except TimeoutError:
                record['chunks'].append(dict(t=now(), offset=request.offset, outcome='hang',
                                             seconds=round(time.monotonic() - began, 1)))
                record['stopped_by'] = 'attempt hang'
                raise
            except WAITS as error:
                failures += 1
                record['chunks'].append(dict(t=now(), offset=request.offset, outcome='wait',
                                             error=type(error).__name__, wait=error.seconds,
                                             seconds=round(time.monotonic() - began, 1)))
                if error.seconds > args.wait_bound:
                    record['stopped_by'] = 'wait over bound'
                    raise
                delay, last = error.seconds, error
            except SERVER as error:
                failures += 1
                record['chunks'].append(dict(t=now(), offset=request.offset, outcome='server',
                                             error=type(error).__name__, code=getattr(error, 'code', None),
                                             seconds=round(time.monotonic() - began, 1)))
                delay, last = 2, error
            except errors.FileMigrateError as error:
                record['chunks'].append(dict(t=now(), offset=request.offset, outcome='migrate',
                                             new_dc=error.new_dc,
                                             seconds=round(time.monotonic() - began, 1)))
                raise                           # Telethon switches to that data centre and retries
            except BaseException as error:
                record['chunks'].append(dict(t=now(), offset=request.offset, outcome='other',
                                             error=type(error).__name__,
                                             seconds=round(time.monotonic() - began, 1)))
                record['stopped_by'] = 'other error'
                raise
            else:
                record['chunks'].append(dict(t=now(), offset=request.offset, outcome='ok',
                                             seconds=round(time.monotonic() - began, 1)))
                return result
            if failures > args.chunk_failures:
                record['stopped_by'] = 'chunk failures'
                raise last                      # Telegram's own error, so the worker's record is today's
            if time.monotonic() - record['_began'] + delay > args.file_seconds:
                record['stopped_by'] = 'file time'
                raise last
            await asyncio.sleep(delay)

    async def scoped_download(self, message, *a, **k):
        media = getattr(message, 'document', None) or getattr(message, 'photo', None)
        record = dict(message_id=message.id, kind=type(media).__name__ if media else None,
                      declared_size=getattr(media, 'size', None), dc_id=getattr(media, 'dc_id', None),
                      started=now(),
                      _began=time.monotonic(), chunks=[], completed=False, stopped_by=None)
        FILES.append(record)
        CURRENT['file'] = record
        try:
            result = await strict_download(self, message, *a, **k)
            record['completed'] = True
            return result
        finally:
            record['seconds'] = round(time.monotonic() - record.pop('_began'), 1)
            CURRENT['file'] = None

    cls._call = tolerant_call
    cls.download_media = scoped_download

    try:
        from tgdata import websocket_transport as wt
    except ImportError:
        return
    plain_host_for = wt.host_for

    def recording_host_for(dc_id):
        host = plain_host_for(dc_id)
        exported = EXPORTING.get()
        if exported and args.media_host_suffix:
            name, _, domain = host.partition('.')
            host = name + args.media_host_suffix + '.' + domain
        HOSTS.append(dict(dc=dc_id, host=host, exported=exported))
        return host
    wt.host_for = recording_host_for

    plain_create = TelegramClient._create_exported_sender

    async def scoped_create(self, dc_id):
        token = EXPORTING.set(True)     # the connection for another data centre is built in here
        try:
            return await plain_create(self, dc_id)
        finally:
            EXPORTING.reset(token)
    TelegramClient._create_exported_sender = scoped_create


def summary(files):
    out = []
    for f in files:
        chunks = f['chunks']
        waits = [c['wait'] for c in chunks if c['outcome'] == 'wait']
        servers = [c for c in chunks if c['outcome'] == 'server']
        per_offset, worst = {}, 0
        for c in chunks:
            if c['outcome'] == 'migrate':
                continue
            if c['outcome'] == 'ok':
                per_offset.pop(c['offset'], None)
            else:
                per_offset[c['offset']] = per_offset.get(c['offset'], 0) + 1
                worst = max(worst, per_offset[c['offset']])
        out.append(dict(
            message_id=f['message_id'], kind=f['kind'], declared_size=f['declared_size'],
            dc_id=f['dc_id'], served_from_dc=next((c['new_dc'] for c in chunks if c['outcome'] == 'migrate'), None),
            completed=f['completed'], stopped_by=f['stopped_by'], seconds=f.get('seconds'),
            chunks_ok=sum(c['outcome'] == 'ok' for c in chunks),
            waits=len(waits), wait_total=sum(waits), wait_max=max(waits, default=0),
            server_errors=len(servers),
            server_error_seconds_max=max((c['seconds'] for c in servers), default=0),
            worst_consecutive_failures_one_chunk=worst,
            events=[c for c in chunks if c['outcome'] != 'ok']))
    return out


def verdict(files, result):
    if not files:
        return 'INCONCLUSIVE — the read downloaded no file (check after_id / limit)'
    if all(f['completed'] for f in files) and result.get('ok'):
        return 'PASS — every file completed with tolerance'
    stuck = [f for f in files if not f['completed'] and f['stopped_by'] in ('chunk failures', 'file time', 'attempt hang')]
    if stuck:
        return 'DISQUALIFYING — a file made no progress until the probe gave up: ' + stuck[0]['stopped_by']
    return 'INCONCLUSIVE — the read stopped for another reason (see result.error and stopped_by)'


async def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[1])
    p.add_argument('--config', required=True)
    p.add_argument('--account-id', type=int, required=True)
    p.add_argument('--group', required=True)
    p.add_argument('--after-id', required=True)
    p.add_argument('--limit', type=int, default=10)
    p.add_argument('--wait-bound', type=int, default=60)
    p.add_argument('--chunk-failures', type=int, default=6)
    p.add_argument('--file-seconds', type=int, default=600)
    p.add_argument('--attempt-seconds', type=int, default=180)
    p.add_argument('--run-seconds', type=int, default=900)
    p.add_argument('--media-host-suffix', default='',
                   help="diagnostic, WebSocket transport only: e.g. -1 builds other-DC (download) "
                        "connections to <planet>-1.web.telegram.org; the main connection is unchanged")
    p.add_argument('--keep-files', action='store_true')
    p.add_argument('--exclusive-confirmed', action='store_true')
    args = p.parse_args()
    if not args.exclusive_confirmed:
        sys.exit('Refusing: stop the account\'s normal reader first, then pass --exclusive-confirmed')
    if telethon.__version__ != '1.45.0' or tgdata.__version__ != '0.1.6':
        sys.exit('Needs tgdata 0.1.6 and Telethon 1.45.0 (found %s / %s)' % (tgdata.__version__, telethon.__version__))

    work = Path(tempfile.mkdtemp(prefix='tgdata-79-probe-'))
    try:
        parser = configparser.ConfigParser()
        parser.read(args.config)
        section = parser['Telegram']
        original = Path(os.path.expanduser(section['session_file']))
        source = original if original.suffix == '.session' else original.with_name(original.name + '.session')
        if not source.is_file():
            sys.exit('INVALID RUN — the session file named in the config does not exist')
        shutil.copy2(source, work / 'probe.session')
        section['session_file'] = str(work / 'probe')
        config = work / 'account.ini'
        with open(config, 'w') as handle:
            parser.write(handle)
        budget = ReadBudget(work / 'budget.db')
        budget.configure(args.account_id, max(args.limit, 1) * 4)
        install(args)
        worker = Worker([WorkerAccount(args.account_id, str(config))], worker_id='probe-79',
                        read_budget=budget, media_directory=str(work / 'media'))
        line = json.dumps(dict(version=wire.VERSION, request_id=1, account_id=str(args.account_id),
                               operation='read_batch',
                               params=dict(group_id=args.group, after_id=str(args.after_id),
                                           limit=args.limit, download_media=True))).encode() + b'\n'
        job = wire.RequestDecoder().decode(line)
        try:
            async with asyncio.timeout(args.run_seconds):
                frames = await worker.execute(job)
            result = json.loads(frames[-1])
        except TimeoutError:
            result = dict(ok=False, error=dict(category='probe', type='run time limit'))
        finally:
            await worker.close()
        written = sorted((f.stat().st_size for f in (work / 'media').glob('*') if f.is_file())) \
            if (work / 'media').exists() else []
        partial = result.get('partial_result') or {}
        report = dict(
            verdict=verdict(FILES, result),
            ok=result.get('ok'), error=result.get('error'),
            partial_next_after_id=partial.get('next_after_id'),
            data_next_after_id=(result.get('data') or {}).get('next_after_id'),
            files=summary(FILES), files_written_sizes=written,
            hosts_dialled=HOSTS,
            total_seconds=now(),
            settings=dict(wait_bound=args.wait_bound, chunk_failures=args.chunk_failures,
                          file_seconds=args.file_seconds, attempt_seconds=args.attempt_seconds,
                          media_host_suffix=args.media_host_suffix or None))
        print(json.dumps(report, indent=1))
    finally:
        if not args.keep_files:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    asyncio.run(main())
