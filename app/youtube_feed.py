from __future__ import annotations

import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any

ATOM = {'atom': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
MAX_CHANNEL_VIDEOS = 20


_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Cache-Control': 'no-cache',
    'Pragma': 'no-cache',
}


def _fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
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
        if raw.startswith('@'):
            url = f'https://www.youtube.com/{raw}'
        elif raw.startswith('http'):
            url = raw
        else:
            url = f'https://{raw}'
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


def _parse_relative_time(text: str) -> str:
    """Convert YouTube relative time ('2 hours ago') to UTC ISO timestamp."""
    now = datetime.now(timezone.utc)
    t = re.sub(r'^(streamed|premiered|live|started)\s+', '', (text or '').lower().strip())
    units = [
        (r'(\d+)\s+second', 1),
        (r'(\d+)\s+minute', 60),
        (r'(\d+)\s+hour', 3600),
        (r'(\d+)\s+day', 86400),
        (r'(\d+)\s+week', 604800),
        (r'(\d+)\s+month', 2592000),
        (r'(\d+)\s+year', 31536000),
    ]
    for pattern, secs in units:
        m = re.search(pattern, t)
        if m:
            return (now - timedelta(seconds=int(m.group(1)) * secs)).isoformat()
    return now.isoformat()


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


def _extract_publish_time_for_video(html: str, video_id: str) -> str:
    """Extract relative publish time from ytInitialData and convert to ISO."""
    pos = html.find(f'"videoId":"{video_id}"')
    if pos < 0:
        return ''
    snippet = html[pos:pos + 2000]
    m = re.search(r'"publishedTimeText":\{"simpleText":"([^"]+)"\}', snippet)
    if m:
        return _parse_relative_time(m.group(1))
    return ''


def _fetch_rss(feed_url: str) -> tuple[str, str, dict[str, dict]]:
    """Returns (channel_id, channel_title, {video_id: video_dict})."""
    xml_text = _fetch_text(feed_url)
    root = ET.fromstring(xml_text)
    channel_title = root.findtext('atom:title', default='', namespaces=ATOM) or ''
    channel_id = root.findtext('yt:channelId', default='', namespaces=ATOM) or ''
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(feed_url).query)
    if not channel_id:
        channel_id = (qs.get('channel_id') or [''])[0]
    videos: dict[str, dict] = {}
    for entry in root.findall('atom:entry', ATOM):
        vid = entry.findtext('yt:videoId', default='', namespaces=ATOM) or ''
        if not vid:
            continue
        link = ''
        link_node = entry.find('atom:link', ATOM)
        if link_node is not None:
            link = link_node.attrib.get('href', '')
        videos[vid] = {
            'video_id': vid,
            'title': entry.findtext('atom:title', default='', namespaces=ATOM) or '',
            'published': entry.findtext('atom:published', default='', namespaces=ATOM) or '',
            'thumbnail': f'https://i.ytimg.com/vi/{vid}/mqdefault.jpg',
            'url': link or f'https://www.youtube.com/watch?v={vid}',
        }
    return channel_id, channel_title, videos


def _fetch_html_page(channel_id: str) -> tuple[str, list[str], dict[str, str], dict[str, str]]:
    """Returns (page_title, ordered_ids, {id: title}, {id: published_iso})."""
    page_url = f'https://www.youtube.com/channel/{channel_id}/videos'
    html = _fetch_text(page_url)
    title_match = re.search(r'<title>(.*?)</title>', html, re.S)
    page_title = title_match.group(1).replace('- YouTube', '').strip() if title_match else ''
    ids = _dedupe_keep_order(re.findall(r'watch\?v=([\w-]{11})', html))[:MAX_CHANNEL_VIDEOS]
    titles = {vid: _extract_title_for_video(html, vid, i) for i, vid in enumerate(ids)}
    times = {vid: t for vid in ids if (t := _extract_publish_time_for_video(html, vid))}
    return page_title, ids, titles, times


def fetch_channel_feed(value: str) -> dict[str, Any]:
    feed_url = ''
    try:
        feed_url = build_feed_url(value)
    except Exception:
        pass

    channel_id = ''
    if feed_url:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(feed_url).query)
        channel_id = (qs.get('channel_id') or [''])[0]
    if not channel_id:
        channel_id = extract_channel_id(value)

    channel_title = ''
    rss_videos: dict[str, dict] = {}
    html_ids: list[str] = []
    html_titles: dict[str, str] = {}
    html_times: dict[str, str] = {}

    # Fetch RSS (accurate timestamps, may be 5-15 min stale)
    if feed_url:
        try:
            rss_cid, rss_title, rss_videos = _fetch_rss(feed_url)
            if not channel_id:
                channel_id = rss_cid
            channel_title = rss_title
        except Exception:
            pass

    # Fetch channel HTML page (video list updated ~1 min after publish)
    if channel_id:
        try:
            page_title, html_ids, html_titles, html_times = _fetch_html_page(channel_id)
            if not channel_title:
                channel_title = page_title
        except Exception:
            pass

    now_iso = datetime.now(timezone.utc).isoformat()

    # Merge: HTML ordering (most recent first) + RSS metadata (accurate timestamps)
    merged: dict[str, dict] = {}
    for vid, data in rss_videos.items():
        merged[vid] = data

    for vid in html_ids:
        if vid not in merged:
            # New video not yet indexed in RSS — use HTML publish time estimate
            merged[vid] = {
                'video_id': vid,
                'title': html_titles.get(vid, ''),
                'published': html_times.get(vid, now_iso),
                'thumbnail': f'https://i.ytimg.com/vi/{vid}/mqdefault.jpg',
                'url': f'https://www.youtube.com/watch?v={vid}',
            }
        else:
            # Fill missing title from HTML if RSS didn't have it
            if not merged[vid].get('title') and html_titles.get(vid):
                merged[vid] = {**merged[vid], 'title': html_titles[vid]}

    # Preserve HTML ordering (newest first), then append RSS-only videos
    result_ids = list(html_ids) + [v for v in rss_videos if v not in set(html_ids)]
    videos = [merged[v] for v in result_ids if v in merged][:MAX_CHANNEL_VIDEOS]

    if not videos and not channel_id:
        raise ValueError('Không lấy được dữ liệu kênh')

    return {
        'channel_id': channel_id,
        'title': channel_title,
        'feed_url': feed_url,
        'videos': videos,
        'source': 'merged',
    }
