from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / 'data'
HISTORY_PATH = DATA_DIR / 'order_history.json'
CHANNELS_PATH = DATA_DIR / 'youtube_channels.json'
ORDER_STATUSES_PATH = DATA_DIR / 'order_statuses.json'
CONFIG_PATH = DATA_DIR / 'config.json'
AUTO_RULES_PATH = DATA_DIR / 'auto_rules.json'
AUTO_ORDERED_PATH = DATA_DIR / 'auto_ordered.json'
SEEN_VIDEOS_PATH = DATA_DIR / 'seen_videos.json'
NOTIFICATIONS_PATH = DATA_DIR / 'notifications.json'
USER_PREFS_PATH = DATA_DIR / 'user_prefs.json'


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {} if default is None else default


def _write_json(path: Path, data: Any) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def _canonical_channel_id(value: str, fallback: dict[str, Any] | None = None) -> str:
    raw = str(value or '').strip()
    if raw.startswith('UC') and len(raw) >= 20:
        return raw
    fb = fallback or {}
    for candidate in (fb.get('feed_url'), fb.get('source_input'), fb.get('channel_id')):
        text = str(candidate or '')
        marker = 'channel_id='
        if marker in text:
            tail = text.split(marker, 1)[1]
            cid = tail.split('&', 1)[0].strip()
            if cid.startswith('UC') and len(cid) >= 20:
                return cid
    if raw and not raw.startswith('UC') and len(raw) >= 20:
        maybe = 'UC' + raw
        if len(maybe) >= 22:
            return maybe
    return raw


def _merge_channel_records(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    merged = dict(old)
    merged.update(new)
    old_videos = old.get('latest_videos') if isinstance(old.get('latest_videos'), list) else []
    new_videos = new.get('latest_videos') if isinstance(new.get('latest_videos'), list) else []
    merged['latest_videos'] = new_videos or old_videos
    merged['latest_video_count'] = len(merged['latest_videos']) if merged['latest_videos'] else max(int(old.get('latest_video_count') or 0), int(new.get('latest_video_count') or 0))
    merged['pinned'] = bool(old.get('pinned') or new.get('pinned'))
    merged['created_at'] = old.get('created_at') or new.get('created_at') or _now_iso()
    merged['updated_at'] = _now_iso()
    merged['channel_id'] = _canonical_channel_id(merged.get('channel_id'), merged)
    return merged


def _normalize_channel_doc(doc: dict[str, Any]) -> dict[str, Any]:
    items = doc.get('items', [])
    merged_map: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        normalized = dict(item)
        normalized['channel_id'] = _canonical_channel_id(normalized.get('channel_id'), normalized)
        key = normalized['channel_id'] or str(normalized.get('source_input') or normalized.get('feed_url') or '').strip()
        if not key:
            continue
        if key in merged_map:
            merged_map[key] = _merge_channel_records(merged_map[key], normalized)
        else:
            merged_map[key] = normalized
            order.append(key)
    doc['items'] = [merged_map[key] for key in order]
    return doc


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
        doc = json.loads(CHANNELS_PATH.read_text(encoding='utf-8'))
    except Exception:
        return {'items': []}
    original = json.loads(json.dumps(doc, ensure_ascii=False))
    normalized = _normalize_channel_doc(doc)
    if normalized != original:
        write_channels(normalized)
    return normalized


def write_channels(payload: dict[str, Any]) -> None:
    _ensure_channels_file()
    normalized = _normalize_channel_doc(payload)
    CHANNELS_PATH.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding='utf-8')


def upsert_channel(channel: dict[str, Any]) -> dict[str, Any]:
    doc = read_channels()
    items = doc.get('items', [])
    prepared = dict(channel)
    prepared['channel_id'] = _canonical_channel_id(prepared.get('channel_id'), prepared)
    cid = str(prepared.get('channel_id') or '')
    found = False
    for idx, it in enumerate(items):
        existing_cid = _canonical_channel_id(it.get('channel_id'), it)
        if existing_cid == cid:
            items[idx] = _merge_channel_records(it, prepared)
            found = True
            break
    if not found:
        items.insert(0, _merge_channel_records({'pinned': bool(prepared.get('pinned', False)), 'created_at': _now_iso()}, prepared))
    doc['items'] = items
    write_channels(doc)
    return _normalize_channel_doc(dict(doc))


def remove_channel(channel_id: str) -> dict[str, Any]:
    doc = read_channels()
    items = doc.get('items', [])
    target = _canonical_channel_id(channel_id)
    doc['items'] = [x for x in items if _canonical_channel_id(x.get('channel_id'), x) != target]
    write_channels(doc)
    return _normalize_channel_doc(dict(doc))


def read_order_statuses() -> dict[str, Any]:
    return _read_json(ORDER_STATUSES_PATH)


def write_order_statuses(statuses: dict[str, Any]) -> None:
    _write_json(ORDER_STATUSES_PATH, statuses)


def update_order_statuses(new_statuses: dict[str, Any]) -> dict[str, Any]:
    existing = read_order_statuses()
    existing.update({str(k): v for k, v in new_statuses.items()})
    write_order_statuses(existing)
    return existing


def read_config() -> dict[str, Any]:
    return _read_json(CONFIG_PATH)


def write_config(data: dict[str, Any]) -> None:
    _write_json(CONFIG_PATH, data)


def read_auto_rules() -> dict[str, list]:
    return _read_json(AUTO_RULES_PATH)


def write_auto_rules(rules: dict[str, list]) -> None:
    _write_json(AUTO_RULES_PATH, rules)


def read_auto_ordered() -> dict[str, Any]:
    return _read_json(AUTO_ORDERED_PATH)


def mark_auto_ordered(key: str, data: dict[str, Any]) -> None:
    ordered = read_auto_ordered()
    ordered[key] = data
    _write_json(AUTO_ORDERED_PATH, ordered)


def mark_auto_ordered_batch(entries: dict[str, Any]) -> None:
    ordered = read_auto_ordered()
    ordered.update(entries)
    _write_json(AUTO_ORDERED_PATH, ordered)


def read_seen_videos() -> dict[str, str]:
    return _read_json(SEEN_VIDEOS_PATH)


def mark_seen_videos(video_ids: dict[str, str]) -> None:
    existing = read_seen_videos()
    existing.update(video_ids)
    if len(existing) > 10000:
        sorted_items = sorted(existing.items(), key=lambda x: x[1], reverse=True)[:8000]
        existing = dict(sorted_items)
    _write_json(SEEN_VIDEOS_PATH, existing)


def read_notifications() -> list:
    return _read_json(NOTIFICATIONS_PATH, default=[])


def write_notifications(items: list) -> None:
    _write_json(NOTIFICATIONS_PATH, items[:500] if len(items) > 500 else items)


def read_user_prefs() -> dict[str, Any]:
    return _read_json(USER_PREFS_PATH)


def write_user_prefs(prefs: dict[str, Any]) -> None:
    _write_json(USER_PREFS_PATH, prefs)


def patch_channel(channel_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    doc = read_channels()
    items = doc.get('items', [])
    target = _canonical_channel_id(channel_id)
    for i, it in enumerate(items):
        if _canonical_channel_id(it.get('channel_id'), it) == target:
            items[i] = _merge_channel_records(it, {**updates, 'channel_id': target})
            break
    doc['items'] = items
    write_channels(doc)
    return _normalize_channel_doc(dict(doc))
