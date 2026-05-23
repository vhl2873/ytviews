from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    ok: bool
    api_url: str
    has_api_key: bool


class AddOrderRequest(BaseModel):
    service: int
    link: str
    quantity: int = Field(gt=0)


class MultiStatusRequest(BaseModel):
    orders: list[int] = Field(min_length=1, max_length=100)


class RefillRequest(BaseModel):
    order: int


class MultiRefillRequest(BaseModel):
    orders: list[int] = Field(min_length=1, max_length=100)


class RefillStatusRequest(BaseModel):
    refill: int


class MultiRefillStatusRequest(BaseModel):
    refills: list[int] = Field(min_length=1, max_length=100)


class AddProductOrderRequest(BaseModel):
    product: int
    quantity: int = Field(gt=0)
    require: str = ''


class ProductOrderStatusRequest(BaseModel):
    orders: list[int] = Field(min_length=1, max_length=100)


class ProductResultRequest(BaseModel):
    order: int


class ProxyResponse(BaseModel):
    data: Any


class LoginRequest(BaseModel):
    api_key: str = Field(min_length=10, max_length=500)


class LoginResponse(BaseModel):
    ok: bool
    message: str = ''
    user: Any = None


class YouTubeChannelRequest(BaseModel):
    channel_input: str
    alias: str = ''


class YouTubeChannelResponse(BaseModel):
    items: list[Any]


class YouTubeChannelAliasRequest(BaseModel):
    channel_id: str
    alias: str


class YouTubeChannelPinRequest(BaseModel):
    channel_id: str
    pinned: bool


class MyOrdersRefreshRequest(BaseModel):
    orders: list[int] = Field(min_length=1, max_length=100)


class AutoRulesPayload(BaseModel):
    rules: dict


class HistoryResponse(BaseModel):
    items: list


class UserPrefsPayload(BaseModel):
    prefs: dict
