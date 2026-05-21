from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.auth import COOKIE_NAME, encode_session, get_current_user, require_user
from app.config import get_settings
from app.schemas import (
    AddOrderRequest,
    AddProductOrderRequest,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    MultiRefillRequest,
    MultiRefillStatusRequest,
    MultiStatusRequest,
    ProductOrderStatusRequest,
    ProxyResponse,
    RefillRequest,
    RefillStatusRequest,
    YouTubeChannelAliasRequest,
    YouTubeChannelPinRequest,
    YouTubeChannelRequest,
    YouTubeChannelResponse,
)
from app.services.one_dg import OneDGClient
from app.store import append_event, patch_channel, read_channels, read_history, remove_channel, upsert_channel
from app.youtube_feed import fetch_channel_feed

MAX_SCANNED_YOUTUBE_VIDEOS = 20

app = FastAPI(title='ytviews 1DG Wrapper', version='0.3.0')
settings = get_settings()
client = OneDGClient()
app.mount('/static', StaticFiles(directory='app/static'), name='static')

NO_CACHE_HEADERS = {
    'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
    'Pragma': 'no-cache',
    'Expires': '0',
}


class HistoryResponse(BaseModel):
    items: list


@app.get('/')
async def index() -> FileResponse:
    return FileResponse('app/static/login.html', headers=NO_CACHE_HEADERS)


@app.get('/dashboard')
async def dashboard(request: Request):
    user = get_current_user(request)
    if not user:
        return FileResponse('app/static/login.html', headers=NO_CACHE_HEADERS)
    return FileResponse('app/static/index.html', headers=NO_CACHE_HEADERS)


@app.post('/api/auth/login', response_model=LoginResponse)
async def auth_login(payload: LoginRequest, response: Response) -> LoginResponse:
    try:
        balance_data = await client.balance(payload.api_key)
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f'API key không hợp lệ hoặc bị từ chối: {exc}') from exc

    if isinstance(balance_data, dict):
        err = balance_data.get('error') or balance_data.get('message')
        if err:
            raise HTTPException(status_code=401, detail=f'API key không hợp lệ: {err}')
        if 'balance' not in balance_data and 'currency' not in balance_data:
            # Một số panel trả structure khác khi key lỗi nhưng vẫn HTTP 200
            raise HTTPException(status_code=401, detail='API key không hợp lệ hoặc chưa có quyền truy cập balance')

    session_payload = {
        'api_key': payload.api_key,
        'user': balance_data,
    }
    response.set_cookie(
        key=COOKIE_NAME,
        value=encode_session(session_payload),
        httponly=True,
        samesite='lax',
        max_age=60 * 60 * 24 * 7,
    )
    return LoginResponse(ok=True, message='Kết nối API key thành công', user=balance_data)


@app.post('/api/auth/logout', response_model=LoginResponse)
async def auth_logout(response: Response) -> LoginResponse:
    response.delete_cookie(COOKIE_NAME)
    return LoginResponse(ok=True, message='Đã đăng xuất')


@app.get('/api/auth/me', response_model=LoginResponse)
async def auth_me(request: Request) -> LoginResponse:
    user = get_current_user(request)
    if not user:
        return LoginResponse(ok=False, message='Chưa đăng nhập', user=None)

    api_key = str(user.get('api_key') or '')
    masked_key = ''
    if api_key:
        masked_key = api_key[:4] + '...' + api_key[-4:] if len(api_key) > 10 else '***'

    return LoginResponse(
        ok=True,
        message='Đã đăng nhập',
        user={
            'masked_api_key': masked_key,
            'balance_snapshot': user.get('user'),
        },
    )


@app.post('/api/auth/update-key', response_model=LoginResponse)
async def auth_update_key(payload: LoginRequest, response: Response) -> LoginResponse:
    try:
        balance_data = await client.balance(payload.api_key)
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f'API key không hợp lệ hoặc bị từ chối: {exc}') from exc

    if isinstance(balance_data, dict):
        err = balance_data.get('error') or balance_data.get('message')
        if err:
            raise HTTPException(status_code=401, detail=f'API key không hợp lệ: {err}')
        if 'balance' not in balance_data and 'currency' not in balance_data:
            raise HTTPException(status_code=401, detail='API key không hợp lệ hoặc chưa có quyền truy cập balance')

    session_payload = {
        'api_key': payload.api_key,
        'user': balance_data,
    }
    response.set_cookie(
        key=COOKIE_NAME,
        value=encode_session(session_payload),
        httponly=True,
        samesite='lax',
        max_age=60 * 60 * 24 * 7,
    )
    return LoginResponse(ok=True, message='Đã cập nhật API key', user=balance_data)


@app.get('/api/history', response_model=HistoryResponse)
async def get_history(request: Request, limit: int = 100) -> HistoryResponse:
    require_user(request)
    doc = read_history()
    items = doc.get('items', [])[-max(1, min(limit, 500)):]
    return HistoryResponse(items=list(reversed(items)))


@app.get('/api/youtube/channels', response_model=YouTubeChannelResponse)
async def get_youtube_channels(request: Request) -> YouTubeChannelResponse:
    require_user(request)
    doc = read_channels()
    return YouTubeChannelResponse(items=doc.get('items', []))


@app.post('/api/youtube/channels', response_model=ProxyResponse)
async def add_youtube_channel(request: Request, payload: YouTubeChannelRequest) -> ProxyResponse:
    require_user(request)
    try:
        data = fetch_channel_feed(payload.channel_input)
        videos = (data.get('videos', []) or [])[:MAX_SCANNED_YOUTUBE_VIDEOS]
        item = {
            'channel_id': data.get('channel_id', ''),
            'title': data.get('title', '') or payload.alias or data.get('channel_id', ''),
            'alias': payload.alias or data.get('title', ''),
            'source_input': payload.channel_input,
            'feed_url': data.get('feed_url', ''),
            'latest_videos': videos,
            'latest_video_count': len(videos),
            'last_scan_at': videos[0].get('published', '') if videos else '',
            'last_scan_status': 'ok',
        }
        doc = upsert_channel(item)
        append_event('youtube_channel_upsert', payload.model_dump(), item)
        return ProxyResponse(data={'channel': item, 'items': doc.get('items', [])})
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/youtube/channels/refresh', response_model=ProxyResponse)
async def refresh_youtube_channels(request: Request) -> ProxyResponse:
    require_user(request)
    doc = read_channels()
    items = doc.get('items', [])
    refreshed = []
    for item in items:
        source = item.get('source_input') or item.get('feed_url') or item.get('channel_id')
        data = fetch_channel_feed(str(source))
        videos = (data.get('videos', []) or [])[:MAX_SCANNED_YOUTUBE_VIDEOS]
        updated = {
            **item,
            'channel_id': data.get('channel_id', '') or item.get('channel_id', ''),
            'title': data.get('title', '') or item.get('title', ''),
            'feed_url': data.get('feed_url', '') or item.get('feed_url', ''),
            'latest_videos': videos,
            'latest_video_count': len(videos),
            'last_scan_at': videos[0].get('published', '') if videos else item.get('last_scan_at', ''),
            'last_scan_status': 'ok',
        }
        upsert_channel(updated)
        refreshed.append(updated)
    refreshed.sort(key=lambda x: (not bool(x.get('pinned')), x.get('alias') or x.get('title') or x.get('channel_id') or ''))
    append_event('youtube_channels_refresh', {'count': len(refreshed)}, {'count': len(refreshed)})
    return ProxyResponse(data={'items': refreshed, 'count': len(refreshed)})


@app.post('/api/youtube/channels/pin', response_model=ProxyResponse)
async def pin_youtube_channel(request: Request, payload: YouTubeChannelPinRequest) -> ProxyResponse:
    require_user(request)
    doc = patch_channel(payload.channel_id, {'pinned': bool(payload.pinned)})
    return ProxyResponse(data={'items': doc.get('items', [])})


@app.post('/api/youtube/channels/alias', response_model=ProxyResponse)
async def rename_youtube_channel(request: Request, payload: YouTubeChannelAliasRequest) -> ProxyResponse:
    require_user(request)
    doc = patch_channel(payload.channel_id, {'alias': payload.alias.strip()})
    return ProxyResponse(data={'items': doc.get('items', [])})


@app.post('/api/youtube/channels/delete', response_model=ProxyResponse)
async def delete_youtube_channel(request: Request, payload: YouTubeChannelRequest) -> ProxyResponse:
    require_user(request)
    doc = remove_channel(payload.channel_input)
    return ProxyResponse(data={'items': doc.get('items', [])})


@app.get('/health', response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    user = require_user(request)
    return HealthResponse(
        ok=True,
        api_url=settings.one_dg_api_url,
        has_api_key=bool(user.get('api_key') or settings.one_dg_api_key),
    )


@app.get('/api/services', response_model=ProxyResponse)
async def services(request: Request) -> ProxyResponse:
    user = require_user(request)
    try:
        return ProxyResponse(data=await client.services(user.get('api_key')))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/orders', response_model=ProxyResponse)
async def add_order(request: Request, payload: AddOrderRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.add_order(payload.service, payload.link, payload.quantity, user.get('api_key'))
        append_event('social_add_order', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get('/api/orders/{order_id}', response_model=ProxyResponse)
async def order_status(request: Request, order_id: int) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.order_status(order_id, user.get('api_key'))
        append_event('social_order_status', {'order_id': order_id}, data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/orders/status', response_model=ProxyResponse)
async def multi_status(request: Request, payload: MultiStatusRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.multi_status(payload.orders, user.get('api_key'))
        append_event('social_multi_status', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get('/api/balance', response_model=ProxyResponse)
async def balance(request: Request) -> ProxyResponse:
    user = require_user(request)
    try:
        return ProxyResponse(data=await client.balance(user.get('api_key')))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/refill', response_model=ProxyResponse)
async def refill(request: Request, payload: RefillRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.refill(payload.order, user.get('api_key'))
        append_event('social_refill', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/refills', response_model=ProxyResponse)
async def multi_refill(request: Request, payload: MultiRefillRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.multi_refill(payload.orders, user.get('api_key'))
        append_event('social_multi_refill', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/refill-status', response_model=ProxyResponse)
async def get_refill_status(request: Request, payload: RefillStatusRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.refill_status(payload.refill, user.get('api_key'))
        append_event('social_refill_status', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/refill-statuses', response_model=ProxyResponse)
async def get_multiple_refill_status(request: Request, payload: MultiRefillStatusRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.multiple_refill_status(payload.refills, user.get('api_key'))
        append_event('social_multi_refill_status', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get('/api/products', response_model=ProxyResponse)
async def products(request: Request) -> ProxyResponse:
    user = require_user(request)
    try:
        return ProxyResponse(data=await client.products(user.get('api_key')))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/product-orders', response_model=ProxyResponse)
async def add_product_order(request: Request, payload: AddProductOrderRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.add_product_order(payload.product, payload.quantity, payload.require, user.get('api_key'))
        append_event('product_add_order', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get('/api/product-orders/{order_id}', response_model=ProxyResponse)
async def product_order_status(request: Request, order_id: int) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.product_order_status(order_id, user.get('api_key'))
        append_event('product_order_status', {'order_id': order_id}, data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post('/api/product-orders/status', response_model=ProxyResponse)
async def multiple_product_order_status(request: Request, payload: ProductOrderStatusRequest) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.multiple_product_order_status(payload.orders, user.get('api_key'))
        append_event('product_multi_status', payload.model_dump(), data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get('/api/product-orders/{order_id}/result', response_model=ProxyResponse)
async def result_product(request: Request, order_id: int) -> ProxyResponse:
    user = require_user(request)
    try:
        data = await client.result_product(order_id, user.get('api_key'))
        append_event('product_result', {'order_id': order_id}, data)
        return ProxyResponse(data=data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
