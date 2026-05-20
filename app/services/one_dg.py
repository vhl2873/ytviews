from typing import Any

import httpx

from app.config import get_settings


class OneDGClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def _post(self, payload: dict[str, Any], api_key: str | None = None) -> Any:
        key = (api_key or self.settings.one_dg_api_key or '').strip()
        if not key:
            raise ValueError('API key is missing')

        data = {
            'key': key,
            **payload,
        }

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(self.settings.one_dg_api_url, data=data)
            response.raise_for_status()
            return response.json()

    async def services(self, api_key: str | None = None) -> Any:
        return await self._post({'action': 'services'}, api_key)

    async def add_order(self, service: int, link: str, quantity: int, api_key: str | None = None) -> Any:
        return await self._post({
            'action': 'add',
            'service': service,
            'link': link,
            'quantity': quantity,
        }, api_key)

    async def order_status(self, order: int, api_key: str | None = None) -> Any:
        return await self._post({'action': 'status', 'order': order}, api_key)

    async def multi_status(self, orders: list[int], api_key: str | None = None) -> Any:
        return await self._post({'action': 'status', 'orders': ','.join(map(str, orders))}, api_key)

    async def balance(self, api_key: str | None = None) -> Any:
        return await self._post({'action': 'balance'}, api_key)

    async def refill(self, order: int, api_key: str | None = None) -> Any:
        return await self._post({'action': 'refill', 'order': order}, api_key)

    async def multi_refill(self, orders: list[int], api_key: str | None = None) -> Any:
        return await self._post({'action': 'refill', 'orders': ','.join(map(str, orders))}, api_key)

    async def refill_status(self, refill: int, api_key: str | None = None) -> Any:
        return await self._post({'action': 'refill_status', 'refill': refill}, api_key)

    async def multiple_refill_status(self, refills: list[int], api_key: str | None = None) -> Any:
        return await self._post({'action': 'refill_status', 'refills': ','.join(map(str, refills))}, api_key)

    async def products(self, api_key: str | None = None) -> Any:
        return await self._post({'action': 'products'}, api_key)

    async def add_product_order(self, product: int, quantity: int, require: str, api_key: str | None = None) -> Any:
        return await self._post({
            'action': 'add_product_order',
            'product': product,
            'quantity': quantity,
            'require': require,
        }, api_key)

    async def product_order_status(self, order: int, api_key: str | None = None) -> Any:
        return await self._post({'action': 'product_order_status', 'order': order}, api_key)

    async def multiple_product_order_status(self, orders: list[int], api_key: str | None = None) -> Any:
        return await self._post({'action': 'product_order_status', 'orders': ','.join(map(str, orders))}, api_key)

    async def result_product(self, order: int, api_key: str | None = None) -> Any:
        return await self._post({'action': 'result_product', 'order': order}, api_key)
