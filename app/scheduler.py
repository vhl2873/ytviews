"""Background scheduler — refreshes YouTube channels and auto-places orders."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.services.one_dg import OneDGClient
from app.store import (
    append_event,
    mark_auto_ordered_batch,
    mark_seen_videos,
    read_auto_ordered,
    read_auto_rules,
    read_channels,
    read_config,
    read_seen_videos,
    write_channels,
)
from app.youtube_feed import fetch_channel_feed

logger = logging.getLogger('ytviews.scheduler')

INTERVAL = 60
MAX_VIDEOS = 20
_client = OneDGClient()

state: dict[str, Any] = {
    'running': False,
    'last_run': None,
    'last_error': None,
    'orders_placed': 0,
    'cycles': 0,
    'interval': INTERVAL,
    'has_api_key': False,
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _fetch_one(ch: dict[str, Any]) -> dict[str, Any]:
    # Prefer the already-resolved feed_url so @handle channels don't re-scrape
    feed_url = ch.get('feed_url', '')
    if 'feeds/videos.xml' in feed_url and 'channel_id=' in feed_url:
        source = feed_url
    else:
        source = ch.get('source_input') or feed_url or ch.get('channel_id')
    if not source:
        return ch
    try:
        data = fetch_channel_feed(str(source))
        videos = (data.get('videos') or [])[:MAX_VIDEOS]
        return {
            **ch,
            'channel_id': data.get('channel_id') or ch.get('channel_id', ''),
            'title': data.get('title') or ch.get('title', ''),
            'feed_url': data.get('feed_url') or ch.get('feed_url', ''),
            'latest_videos': videos,
            'latest_video_count': len(videos),
            'last_scan_at': videos[0].get('published', '') if videos else ch.get('last_scan_at', ''),
            'last_scan_status': 'ok',
        }
    except Exception as exc:
        logger.debug('Channel refresh error %s: %s', source, exc)
        return {**ch, 'last_scan_status': 'error'}


async def _refresh_all_channels() -> list[dict[str, Any]]:
    doc = read_channels()
    items = doc.get('items', [])
    if not items:
        return []
    loop = asyncio.get_event_loop()
    refreshed = list(await asyncio.gather(
        *[loop.run_in_executor(None, _fetch_one, ch) for ch in items]
    ))
    doc['items'] = refreshed
    write_channels(doc)
    return refreshed


async def _run_auto_orders(channels: list[dict[str, Any]], api_key: str) -> int:
    rules_map = read_auto_rules()
    ordered_map = read_auto_ordered()
    seen_map = read_seen_videos()
    now = _now()
    new_seen: dict[str, str] = {}
    new_ordered: dict[str, Any] = {}
    placed = 0

    for ch in channels:
        cid = str(ch.get('channel_id') or '')
        rules = [r for r in (rules_map.get(cid) or []) if r and r.get('enabled') is not False]

        for v in (ch.get('latest_videos') or []):
            vid = str(v.get('video_id') or '')
            if not vid:
                continue
            is_new = vid not in seen_map
            new_seen[vid] = now

            if not is_new or not rules:
                continue

            for rule in rules:
                rule_id = str(rule.get('id') or '')
                service = rule.get('service')
                quantity = rule.get('quantity')
                if not rule_id or service is None or quantity is None:
                    continue

                auto_key = f'{vid}::{rule_id}'
                stable_key = f'{cid}::{vid}::{service}::{quantity}'
                if auto_key in ordered_map or stable_key in ordered_map:
                    continue

                video_url = v.get('url') or v.get('link') or ''
                if not video_url:
                    continue

                try:
                    result = await _client.add_order(
                        service=int(service),
                        link=video_url,
                        quantity=int(quantity),
                        api_key=api_key,
                    )
                    order_id = (result or {}).get('order') or (result or {}).get('order_id')
                    if not order_id:
                        continue
                    record = {
                        'orderId': order_id, 'ts': now,
                        'channelId': cid, 'ruleId': rule_id,
                        'videoId': vid, 'service': service, 'quantity': quantity,
                        'source': 'scheduler',
                    }
                    new_ordered[auto_key] = record
                    new_ordered[stable_key] = record
                    ordered_map[auto_key] = record
                    ordered_map[stable_key] = record
                    append_event('auto_order_placed', {
                        'channelId': cid, 'videoId': vid, 'ruleId': rule_id,
                        'service': service, 'quantity': quantity, 'link': video_url,
                    }, result)
                    placed += 1
                    await asyncio.sleep(2)
                except Exception as exc:
                    logger.warning('Auto order failed cid=%s vid=%s: %s', cid, vid, exc)

    if new_seen:
        mark_seen_videos(new_seen)
    if new_ordered:
        mark_auto_ordered_batch(new_ordered)

    return placed


async def scheduler_loop() -> None:
    logger.info('Scheduler started (interval=%ss)', INTERVAL)
    while True:
        await asyncio.sleep(INTERVAL)
        cfg = read_config()
        api_key = cfg.get('api_key')
        state['has_api_key'] = bool(api_key)
        if not api_key:
            continue

        rules_map = read_auto_rules()
        has_enabled_rules = any(
            r.get('enabled') is not False
            for rules in rules_map.values()
            for r in (rules or [])
            if r
        )
        if not has_enabled_rules:
            state['cycles'] += 1
            state['last_run'] = _now()
            continue

        state['running'] = True
        try:
            channels = await _refresh_all_channels()
            placed = await _run_auto_orders(channels, api_key)
            state['orders_placed'] += placed
            state['cycles'] += 1
            state['last_run'] = _now()
            state['last_error'] = None
            if placed:
                logger.info('Scheduler cycle done: %d order(s) placed', placed)
        except Exception as exc:
            state['last_error'] = str(exc)
            logger.error('Scheduler cycle error: %s', exc)
        finally:
            state['running'] = False
