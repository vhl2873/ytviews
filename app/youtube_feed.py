from __future__ import annotations

import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

ATOM = {'atom': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
MAX_CHANNEL_VIDEOS = 20


def _fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 ytviews/0.3'})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode('utf-8', 'ignore')


def _channel_id_from_html(html: str) -> str:
    m = re.search(r'"channelId"\s*:\s*"(UC[\w-]+)"', html)
    if m:
        return m.group(1)
    m2 = re.search(r'channel_id=(UC[\w-]+)', html)
    if m2:
        return m2.group(1)
    return ''


def extract_channel_id(value: str) -> str:
    raw = (value or '').strip()
    if not raw:
        return ''
    if raw.startswith('UC') and len(raw) >= 20:
        return raw
    if 'channel_id=' in raw:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw).query)
        return (qs.get('channel_id') or [''])[0]
    m = re.search(r'/channel/(UC[\w-]+)', raw)
    if m:
        return m.group(1)

    # Support @handle links by scraping channel page for channelId
    if 'youtube.com/@' in raw or raw.startswith('@'):
        url = raw
        if raw.startswith('@'):
            url = f'https://www.youtube.com/{raw}'
        if not raw.startswith('http'):
            url = f'https://www.youtube.com/{raw.lstrip('/')}'
        try:
            html = _fetch_text(url)
            cid = _channel_id_from_html(html)
            if cid:
                return cid
        except Exception:
            return ''

    return ''


def build_feed_url(value: str) -> str:
    raw = (value or '').strip()
    if not raw:
        raise ValueError('Thiếu thông tin kênh')
    if 'youtube.com/feeds/videos.xml' in raw and 'channel_id=' in raw:
        return raw
    channel_id = extract_channel_id(raw)
    if not channel_id:
        raise ValueError('Chỉ hỗ trợ channel_id, link feed RSS hoặc link channel dạng /channel/UC...')
    return f'https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}'


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        if it and it not in seen:
            seen.add(it)
            out.append(it)
    return out


def _extract_title_for_video(html: str, video_id: str, fallback_index: int) -> str:
    if not video_id:
        return f'Video {fallback_index + 1}'
    pos = html.find(f'"videoId":"{video_id}"')
    if pos >= 0:
        snippet = html[pos:pos + 1800]
        m_runs = re.search(r'"title":\{"runs":\[\{"text":"(.*?)"\}', snippet)
        if m_runs:
            return m_runs.group(1).encode('utf-8', 'ignore').decode('unicode_escape', 'ignore')
        m_simple = re.search(r'"title":\{"simpleText":"(.*?)"\}', snippet)
        if m_simple:
            return m_simple.group(1).encode('utf-8', 'ignore').decode('unicode_escape', 'ignore')
    return f'Video {fallback_index + 1}'


def _fetch_videos_from_channel_html(value: str, channel_id: str) -> dict[str, Any]:
    raw = (value or '').strip()
    page_url = raw
    if channel_id:
        page_url = f'https://www.youtube.com/channel/{channel_id}/videos'
    elif raw.startswith('@'):
        page_url = f'https://www.youtube.com/{raw}'
    elif not raw.startswith('http'):
        page_url = f'https://www.youtube.com/{raw.lstrip('/')}'

    html = _fetch_text(page_url)
    title_match = re.search(r'<title>(.*?)</title>', html, re.S)
    page_title = (title_match.group(1).replace('- YouTube', '').strip() if title_match else '')

    ids = re.findall(r'watch\?v=([\w-]{11})', html)
    ids = _dedupe_keep_order(ids)
    now_iso = datetime.now(timezone.utc).isoformat()
    videos = [
        {
            'video_id': vid,
            'title': _extract_title_for_video(html, vid, i),
            'published': now_iso,
            'thumbnail': f'https://i.ytimg.com/vi/{vid}/mqdefault.jpg',
            'url': f'https://www.youtube.com/watch?v={vid}',
        }
        for i, vid in enumerate(ids[:MAX_CHANNEL_VIDEOS])
    ]
    return {
        'channel_id': channel_id or extract_channel_id(raw),
        'title': page_title,
        'feed_url': '',
        'videos': videos,
        'source': 'html-fallback',
    }


def fetch_channel_feed(value: str) -> dict[str, Any]:
    feed_url = build_feed_url(value)
    try:
        xml_text = _fetch_text(feed_url)
        root = ET.fromstring(xml_text)

        channel_title = root.findtext('atom:title', default='', namespaces=ATOM)
        channel_id = root.findtext('yt:channelId', default='', namespaces=ATOM)
        entries = []
        for entry in root.findall('atom:entry', ATOM):
            video_id = entry.findtext('yt:videoId', default='', namespaces=ATOM)
            title = entry.findtext('atom:title', default='', namespaces=ATOM)
            published = entry.findtext('atom:published', default='', namespaces=ATOM)
            link = ''
            link_node = entry.find('atom:link', ATOM)
            if link_node is not None:
                link = link_node.attrib.get('href', '')
            entries.append({
                'video_id': video_id,
                'title': title,
                'published': published,
                'thumbnail': f'https://i.ytimg.com/vi/{video_id}/mqdefault.jpg' if video_id else '',
                'url': link or (f'https://www.youtube.com/watch?v={video_id}' if video_id else ''),
            })

        return {
            'channel_id': channel_id or extract_channel_id(value),
            'title': channel_title,
            'feed_url': feed_url,
            'videos': entries,
            'source': 'rss',
        }
    except Exception:
        channel_id = extract_channel_id(value)
        return _fetch_videos_from_channel_html(value, channel_id)
