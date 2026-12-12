"""Opt-in worker diagnostics (issue #82): sanitised JSON lines written by
tgdata's own hooks, never forwarded log records.

Inert unless the worker opens a DiagnosticsLog (its manifest's
`diagnostics_log`) and scopes a job with job_scope(). Every line holds `time`
(UTC, ISO 8601) and `event`, then exactly that event's keys from SCHEMA, absent
ones as null. A value must be null, a boolean, an integer, or a short token
([A-Za-z0-9_.:-], at most 128 characters); anything else drops the whole line.
So no hook can write free text: never message text, file references, session
data, credentials, proxy addresses or IPs. A failed write disables the log and
never reaches the work it observes. Imports only the standard library.
"""

import contextvars
import json
import re
import time
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = {
    'job_start': ('job', 'operation', 'account_id'),
    'job_end': ('job', 'ok', 'category', 'type', 'elapsed_ms'),
    'connect': ('job', 'outcome', 'proxy_failure', 'proxy_status'),
    'proxy_handshake': ('job', 'dc_id', 'outcome'),
    'request': ('job', 'request', 'dc_id', 'connection', 'outcome', 'wait_seconds', 'bytes', 'elapsed_ms'),
    'file': ('job', 'message_id', 'media', 'declared_size', 'outcome', 'error', 'bytes', 'elapsed_ms'),
}
_TOKEN = re.compile(r'[A-Za-z0-9_.:-]{0,128}\Z')
_LIMIT = 1 << 63

# (log, job id) while a worker job runs. Tasks Telethon creates during the job
# (a download connection's reconnects) inherit it, as asyncio copies context.
_SINK = contextvars.ContextVar('tgdata_diagnostics', default=None)


def _plain(value):
    if value is None or type(value) is bool:
        return True
    if type(value) is int:
        return -_LIMIT <= value < _LIMIT
    return type(value) is str and _TOKEN.fullmatch(value) is not None


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


class DiagnosticsLog:
    """Append-only JSON lines in one local file, one line per write.

    Writes are synchronous and line-buffered on the caller's event loop, so
    keep the file on local disk. No rotation: that is the operator's concern."""

    def __init__(self, path):
        self.path = str(path)
        self.dropped = 0          # lines refused by the schema
        self.failed = False       # a write failed; the log is off from then on
        self._file = open(self.path, 'a', encoding='ascii', newline='\n', buffering=1)

    def write(self, event, fields):
        try:
            if self.failed or self._file is None:
                return
            keys = SCHEMA.get(event)
            if keys is None or not set(fields) <= set(keys):
                self.dropped += 1
                return
            line = {'time': _now(), 'event': event}
            for key in keys:
                value = fields.get(key)
                if not _plain(value):
                    self.dropped += 1
                    return
                line[key] = value
            self._file.write(json.dumps(line, ensure_ascii=True, separators=(',', ':')) + '\n')
        except Exception:  # noqa: BLE001 — diagnostics never reach the work they observe
            self.failed = True

    def close(self):
        handle, self._file = self._file, None
        if handle is not None:
            try:
                handle.close()
            except Exception:  # noqa: BLE001
                self.failed = True


def active():
    """Whether a job is being logged now (callers skip computing fields otherwise)."""
    return _SINK.get() is not None


def emit(event, **fields):
    """Write one line for the current job, if one is being logged. Never raises."""
    try:
        sink = _SINK.get()
        if sink is None:
            return
        log, job = sink
        fields.setdefault('job', job)
        log.write(event, fields)
    except Exception:  # noqa: BLE001
        pass


def elapsed_ms(started):
    return int((time.monotonic() - started) * 1000) if started is not None else None


@contextmanager
def job_scope(log, job):
    """Log the enclosed work as one job; a no-op without a log."""
    if log is None:
        yield
        return
    token = _SINK.set((log, job))
    try:
        yield
    finally:
        _SINK.reset(token)
