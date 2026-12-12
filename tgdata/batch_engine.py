"""Bounded raw-message preparation through tgdata's existing guarded client."""

import asyncio
from datetime import datetime, timezone
import operator
import os
import time

from telethon import errors as tl_errors, utils as tl_utils
from telethon.tl import functions, types

from . import diagnostics, health
from .batch_files import download_blob, prepare_directory
from .batch_heartbeat import heartbeat_scope
from .message_batch import (
    BatchFormatError, MessageBatch, MAX_BATCH_MESSAGES, MAX_MESSAGE_ID, MAX_LONG,
    MIN_LONG, _ERROR_NAME, _MARK, _identifier, _validate_record,
)
from .message_engine import GroupAccessError, MessageEngine
from .history_window import _HistoryWindow, _utc


def _integer(value, name, minimum, maximum):
    try:
        if isinstance(value, bool):
            raise TypeError
        number = int(operator.index(value))
        if not minimum <= number <= maximum:
            raise ValueError
        return number
    except (TypeError, ValueError, OverflowError):
        raise BatchFormatError('{} must be an integer from {} to {}'.format(name, minimum, maximum)) from None


# Telegram's own answers that refuse one file's download. Every class here is a
# server answer with no account verdict in health's table. FloodPremiumWaitError
# and the other FloodErrors are not FloodWaitErrors, so they are excluded.
# ServerError and TimedOutError include their subclasses, as Telethon's _call does.
_REFUSED = (tl_errors.FloodWaitError, tl_errors.ServerError, tl_errors.TimedOutError,
            tl_errors.FileReferenceExpiredError, tl_errors.FileReferenceInvalidError,
            tl_errors.FileReferenceEmptyError, tl_errors.FilerefUpgradeNeededError,
            tl_errors.LocationInvalidError, tl_errors.FileIdInvalidError)


def _file_refusal(error):
    """A file mark when Telegram itself refused this file's own request, else None.

    The strict owned client sends every request wrapped in
    InvokeWithoutUpdatesRequest, and Telethon's sender attaches the object it sent
    to Telegram's answer. A wait Telethon raises locally carries the bare request,
    and an error on any other request names that request, so neither marks.
    The mark keeps Telegram's bounded name only: no seconds, code or text.
    """
    if not isinstance(error, _REFUSED):
        return None
    request = getattr(error, 'request', None)
    if (type(request) is not functions.InvokeWithoutUpdatesRequest
            or type(getattr(request, 'query', None)) is not functions.upload.GetFileRequest):
        return None
    name = health._TELEGRAM_NAMES.get(type(error))
    return {'reason': 'refused',
            'error': name if type(name) is str and _ERROR_NAME.fullmatch(name) else None}


def _group_argument(value):
    if isinstance(value, str):
        value = value.strip()
        if not value:
            raise BatchFormatError('an explicit group ID or name is required')
        if not value.lstrip('-').isdigit():
            return value
        try:
            value = int(value)
        except ValueError:
            raise BatchFormatError('group ID is outside its integer range') from None
    value = _integer(value, 'group_id', MIN_LONG, MAX_LONG)
    if value == 0:
        raise BatchFormatError('group_id must not be zero')
    return value


def _id_text(value):
    if value is None:
        return None
    return str(_integer(value, 'message identifier', MIN_LONG, MAX_LONG))


def _peer_text(peer):
    return str(tl_utils.get_peer_id(peer)) if peer is not None else None


def _timestamp(value):
    if value is None:
        return None
    if not isinstance(value, datetime):
        raise BatchFormatError('message date must be a datetime or absent')
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _sender(message):
    # Use the wire peer, not an SDK-inferred self ID from a possibly stale
    # cache. Missing authors remain null; no enrichment request is sent.
    ident = _peer_text(getattr(message, 'from_id', None))
    result = {'id': ident, 'name': None, 'username': None}
    if ident is None:
        return result
    sender = message.sender
    if sender is None or _peer_text(sender) != ident:
        return result
    if isinstance(sender, types.User):
        name = ' '.join(part for part in (sender.first_name, sender.last_name) if part)
    else:
        name = getattr(sender, 'title', None)
    result['name'] = name or None
    result['username'] = getattr(sender, 'username', None)
    return result


def _photo_size(client, photo):
    # Match the SDK's selected representation, including cached/progressive
    # sizes. A photo without a usable size can still be a raw reference.
    try:
        selected = client._get_thumb(photo.sizes + (photo.video_sizes or []), None)
    except (ValueError, IndexError):
        return None
    if isinstance(selected, types.PhotoStrippedSize):
        return len(tl_utils.stripped_photo_to_jpg(selected.bytes))
    if isinstance(selected, types.PhotoCachedSize):
        return len(selected.bytes)
    if isinstance(selected, types.PhotoSizeProgressive):
        return max(selected.sizes)
    return getattr(selected, 'size', None)


def _media(message, client):
    raw = message.media
    if raw is None or isinstance(raw, types.MessageMediaEmpty):
        return None
    result = {
        'kind': MessageEngine._detect_media_type(message), 'id': None,
        'mime_type': None, 'file_name': None, 'size': None,
        'downloadable': False, 'blob': None,
    }
    if isinstance(raw, types.MessageMediaPhoto):
        asset = raw.photo
        result['id'] = _id_text(getattr(asset, 'id', None) or None)
        if isinstance(asset, types.Photo):
            result['downloadable'] = True
            result['size'] = _photo_size(client, asset)
    elif isinstance(raw, types.MessageMediaDocument):
        asset = raw.document
        result['id'] = _id_text(getattr(asset, 'id', None) or None)
        if isinstance(asset, types.Document):
            result['downloadable'] = True
            result['mime_type'] = asset.mime_type
            result['size'] = asset.size
            result['file_name'] = next((a.file_name for a in asset.attributes
                                        if isinstance(a, types.DocumentAttributeFilename)), None)
    return result


def _record(message, client):
    action = getattr(message, 'action', None)
    forward = getattr(message, 'fwd_from', None)
    return {
        'id': _id_text(message.id), 'kind': 'service' if action is not None else 'message',
        'date': _timestamp(message.date), 'edit_date': _timestamp(getattr(message, 'edit_date', None)),
        'text': message.message, 'sender': _sender(message),
        'post_author': getattr(message, 'post_author', None),
        'reply_to_id': _id_text(message.reply_to_msg_id),
        'forward_from_id': _peer_text(getattr(forward, 'from_id', None)),
        'grouped_id': _id_text(message.grouped_id),
        'service_action': type(action).__name__ if action is not None else None,
        'media': _media(message, client),
    }


class BatchEngine:
    def __init__(self, connection_engine, *, _resolve_entity=None, _retain_cancelled_prefix=False):
        self.connection_engine = connection_engine
        self._resolve_entity = _resolve_entity
        self._retain_cancelled_prefix = _retain_cancelled_prefix

    async def fetch_batch(self, group_id, *, after_id=0, limit=200, download_media_to=None,
                          start_date=None, end_date=None, heartbeat=None, max_refused_files=0,
                          _capture=None):
        """Read one bounded batch; see TgData.get_message_batch for the contract.

        max_refused_files (default 0: today's behaviour) lets a download-mode read
        keep up to that many records whose file Telegram itself refused, each with
        a file mark instead of a blob, and carry on. The next refusal re-raises
        Telegram's original error with the completed prefix in partial_result.
        Only the worker passes it, on its strict owned client (receive_updates=False),
        whose errors carry the wrapped request it sent. TgData's ordinary client
        retries and replaces Telegram's error, so its refusals never mark.
        """
        with heartbeat_scope(heartbeat) as beat:
            return await self._fetch_batch(group_id, after_id=after_id, limit=limit,
                download_media_to=download_media_to, start_date=start_date,
                end_date=end_date, max_refused_files=max_refused_files,
                _capture=_capture, _beat=beat)

    async def _fetch_batch(self, group_id, *, after_id=0, limit=200, download_media_to=None,
                           start_date=None, end_date=None, max_refused_files=0,
                           _capture=None, _beat=None):
        beat = _beat if _beat is not None else lambda phase: None
        group_id = _group_argument(group_id)
        after_id = _integer(after_id, 'after_id', 0, MAX_MESSAGE_ID)
        limit = _integer(limit, 'limit', 1, MAX_BATCH_MESSAGES)
        max_refused_files = _integer(max_refused_files, 'max_refused_files', 0, MAX_BATCH_MESSAGES)
        window = _HistoryWindow.from_dates(start_date, end_date)
        media_directory = None
        if download_media_to is not None:
            if not isinstance(download_media_to, (str, os.PathLike)) or download_media_to == '':
                raise BatchFormatError('download_media_to must be an explicit directory path')
            media_directory = prepare_directory(download_media_to)
        mode = 'download' if media_directory is not None else 'references'
        if max_refused_files and media_directory is None:
            raise BatchFormatError('max_refused_files requires download_media_to')
        chat_id = None
        records = []
        refused = 0
        scan_id = after_id
        try:
            beat("connect")
            async with self.connection_engine.session() as client:
                beat("connected")
                beat("resolve")
                if self._resolve_entity is not None:
                    entity = await self._resolve_entity(client, group_id)
                else:
                    try:
                        entity = await client.get_entity(group_id)
                    except ValueError:
                        entity = await MessageEngine._entity_after_dialog_sync(client, group_id, beat)
                beat("resolved")
                if isinstance(entity, (types.ChatForbidden, types.ChannelForbidden)):
                    raise GroupAccessError('account has no access to the requested group')
                if not isinstance(entity, (types.Chat, types.Channel)):
                    raise BatchFormatError('group_id must resolve to a group or channel')
                resolved_id = tl_utils.get_peer_id(entity)
                _identifier(str(resolved_id), 'chat_id', MIN_LONG, -1)
                chat_id = resolved_id
                if _capture is not None:
                    _capture.attach(chat_id, after_id, mode, records)
                if after_id == MAX_MESSAGE_ID:
                    # No representable message ID can follow this cursor. The
                    # SDK's reverse iterator otherwise increments it past int32.
                    return MessageBatch._from_records(chat_id, after_id, records, mode, 'end')

                while len(records) < limit:
                    remaining = limit - len(records)
                    options = dict(min_id=scan_id, reverse=True, limit=remaining)
                    if window is not None and scan_id == 0:
                        options['offset_date'] = window.seek_date
                    scanned = 0
                    end_reached = False
                    async for message in client.iter_messages(entity, **options):
                        if tl_utils.get_peer_id(message.peer_id) != chat_id:
                            raise BatchFormatError('message belongs to a different chat')
                        ident = _integer(message.id, 'message.id', 1, MAX_MESSAGE_ID)
                        if ident <= scan_id:
                            raise BatchFormatError('message IDs did not advance after the cursor')
                        scan_id = ident
                        scanned += 1
                        beat("message scanned")
                        if window is not None:
                            date = _utc(message.date, 'message.date', allow_naive=True)
                            if date >= window.end_date:
                                end_reached = True
                                break
                            if date < window.start_date:
                                continue
                        record = _record(message, client)
                        _validate_record(record, 'references')
                        media = record['media']
                        marked = False
                        if media_directory is not None and media is not None and media['downloadable']:
                            async def writer(output):
                                options = {} if _beat is None else {"progress_callback": lambda current, total: beat("media")}
                                return await client.download_media(message, file=output, **options)

                            started = time.monotonic() if diagnostics.active() else None
                            line = dict(message_id=ident, media=media['kind'], declared_size=media['size'])
                            try:
                                media['blob'] = await download_blob(media_directory, writer, expected_size=media['size'])
                            except Exception as error:
                                # Only Telegram's own refusal of this file, within the
                                # caller's cap, is kept; anything else ends the read
                                # with the same object, as before.
                                mark = _file_refusal(error) if refused < max_refused_files else None
                                if mark is None:
                                    if started is not None:
                                        diagnostics.emit('file', outcome=type(error).__name__,
                                                         elapsed_ms=diagnostics.elapsed_ms(started), **line)
                                    raise
                                media[_MARK] = mark
                                refused += 1
                                marked = True
                                if started is not None:
                                    diagnostics.emit('file', outcome='marked', error=mark['error'],
                                                     elapsed_ms=diagnostics.elapsed_ms(started), **line)
                            else:
                                if started is not None:
                                    diagnostics.emit('file', outcome='ok', bytes=media['blob']['size'],
                                                     elapsed_ms=diagnostics.elapsed_ms(started), **line)
                        _validate_record(record, mode, marks=marked)
                        records.append(record)
                        beat("messages")
                    if end_reached or scanned < remaining or scan_id == MAX_MESSAGE_ID:
                        break
                    # A full page of excluded lower-bound messages is not the
                    # end. Resume its scanned ID, without advancing delivered
                    # progress past the last completely prepared record.
            reason = 'limit' if len(records) == limit else 'end'
            return MessageBatch._from_records(chat_id, after_id, records, mode, reason)
        except (Exception, asyncio.CancelledError) as error:
            if isinstance(error, asyncio.CancelledError) and not self._retain_cancelled_prefix:
                raise
            if chat_id is not None:
                error.partial_result = MessageBatch._from_records(chat_id, after_id, records, mode, 'interrupted')
            raise
