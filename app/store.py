from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / 'data'
HISTORY_PATH = DATA_DIR / 'order_history.json'
CHANNELS_PATH = DATA_DIR / 'youtube_channels.json'


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_file() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not HISTORY_PATH.exists():
        HISTORY_PATH.write_text(json.dumps({'items': []}, ensure_ascii=False, indent=2), encoding='utf-8')


def read_history() -> dict[str, Any]:
    _ensure_file()
    try:
        return json.loads(HISTORY_PATH.read_text(encoding='utf-8'))
    except Exception:
        return {'items': []}


def write_history(payload: dict[str, Any]) -> None:
    _ensure_file()
    HISTORY_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def append_event(kind: str, request_data: dict[str, Any], response_data: Any) -> dict[str, Any]:
    doc = read_history()
    items = doc.get('items', [])
    record = {
        'id': len(items) + 1,
        'ts': _now_iso(),
        'kind': kind,
        'request': request_data,
        'response': response_data,
    }
    items.append(record)
    doc['items'] = items[-2000:]
    write_history(doc)
    return record


def _ensure_channels_file() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not CHANNELS_PATH.exists():
        CHANNELS_PATH.write_text(json.dumps({'items': []}, ensure_ascii=False, indent=2), encoding='utf-8')


def read_channels() -> dict[str, Any]:
    _ensure_channels_file()
    try:
        return json.loads(CHANNELS_PATH.read_text(encoding='utf-8'))
    except Exception:
        return {'items': []}


def write_channels(payload: dict[str, Any]) -> None:
    _ensure_channels_file()
    CHANNELS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def upsert_channel(channel: dict[str, Any]) -> dict[str, Any]:
    doc = read_channels()
    items = doc.get('items', [])
    cid = str(channel.get('channel_id') or '')
    found = False
    for idx, it in enumerate(items):
        if str(it.get('channel_id') or '') == cid:
            items[idx] = {**it, **channel, 'updated_at': _now_iso()}
            found = True
            break
    if not found:
        items.insert(0, {**channel, 'pinned': bool(channel.get('pinned', False)), 'created_at': _now_iso(), 'updated_at': _now_iso()})
    doc['items'] = items
    write_channels(doc)
    return doc


def remove_channel(channel_id: str) -> dict[str, Any]:
    doc = read_channels()
    items = doc.get('items', [])
    doc['items'] = [x for x in items if str(x.get('channel_id') or '') != str(channel_id or '')]
    write_channels(doc)
    return doc


def patch_channel(channel_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    doc = read_channels()
    items = doc.get('items', [])
    for i, it in enumerate(items):
        if str(it.get('channel_id') or '') == str(channel_id or ''):
            items[i] = {**it, **updates, 'updated_at': _now_iso()}
            break
    doc['items'] = items
    write_channels(doc)
    return doc
