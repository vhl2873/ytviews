from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException, Request

from app.config import get_settings

COOKIE_NAME = 'ytviews_session'


def _sign(payload: str, secret: str) -> str:
    return hmac.new(secret.encode('utf-8'), payload.encode('utf-8'), hashlib.sha256).hexdigest()


def encode_session(data: dict[str, Any]) -> str:
    settings = get_settings()
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    sig = _sign(payload, settings.session_secret)
    return f'{payload}.{sig}'


def decode_session(raw: str | None) -> dict[str, Any] | None:
    if not raw or '.' not in raw:
        return None
    payload, sig = raw.rsplit('.', 1)
    settings = get_settings()
    expected = _sign(payload, settings.session_secret)
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    return data


def get_current_user(request: Request) -> dict[str, Any] | None:
    return decode_session(request.cookies.get(COOKIE_NAME))


def require_user(request: Request) -> dict[str, Any]:
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail='Unauthorized')
    return user


def _candidate_urls() -> list[str]:
    settings = get_settings()
    urls = [settings.auth_api_url]
    raw = (settings.auth_api_url_candidates or '').strip()
    if raw:
        urls.extend([x.strip() for x in raw.split(',') if x.strip()])

    # auto-expand common login routes from the base host of AUTH_API_URL
    try:
        parsed = urlparse(settings.auth_api_url)
        base = f'{parsed.scheme}://{parsed.netloc}' if parsed.scheme and parsed.netloc else ''
        if base:
            urls.extend([
                f'{base}/auth/login',
                f'{base}/api/auth/login',
                f'{base}/login',
                f'{base}/api/login',
                f'{base}/signin',
                f'{base}/api/signin',
            ])
    except Exception:
        pass

    dedup: list[str] = []
    seen = set()
    for u in urls:
        if u and u not in seen:
            seen.add(u)
            dedup.append(u)
    return dedup


def _extract_error_message(data: Any) -> str | None:
    if isinstance(data, dict):
        for key in ('detail', 'message', 'error', 'msg', 'description'):
            val = data.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    if isinstance(data, str) and data.strip():
        return data.strip()
    return None


async def login_via_main_api(email: str, password: str) -> dict[str, Any]:
    settings = get_settings()
    urls = _candidate_urls()
    connection_errors: list[str] = []
    last_auth_error: str | None = None

    if any('1dg.me/signin' in (u or '') for u in urls):
        raise HTTPException(
            status_code=400,
            detail='1DG dùng form web + reCAPTCHA tại /signin, không hỗ trợ đăng nhập ngầm qua backend. Hãy đăng nhập trên 1DG rồi dùng API key.',
        )

    async with httpx.AsyncClient(timeout=20.0, verify=settings.auth_api_verify_ssl) as client:
        for url in urls:
            try:
                resp = await client.post(url, json={'email': email, 'password': password})
            except httpx.ConnectError:
                connection_errors.append(f'Không kết nối được {url}')
                continue
            except httpx.RequestError as exc:
                connection_errors.append(f'{url}: {exc.__class__.__name__}')
                continue

            try:
                data = resp.json()
            except Exception:
                data = {'raw': resp.text}

            if resp.status_code == 404:
                connection_errors.append(f'Endpoint không tồn tại: {url}')
                continue

            if resp.status_code >= 500:
                connection_errors.append(f'API lỗi {resp.status_code} tại {url}')
                continue

            if resp.status_code >= 400:
                last_auth_error = _extract_error_message(data) or f'Đăng nhập thất bại tại {url}'
                continue

            if isinstance(data, dict) and data.get('ok') is False:
                last_auth_error = _extract_error_message(data) or 'Sai tài khoản hoặc mật khẩu'
                continue

            if isinstance(data, dict):
                result = dict(data)
                result['_auth_url_used'] = url
                return result
            return {'data': data, '_auth_url_used': url}

    if last_auth_error:
        raise HTTPException(status_code=401, detail=last_auth_error)

    if connection_errors:
        raise HTTPException(
            status_code=503,
            detail='Không kết nối được web chính hoặc sai endpoint login. ' + ' | '.join(connection_errors[:4]),
        )

    raise HTTPException(status_code=401, detail='Đăng nhập thất bại từ API chính')
