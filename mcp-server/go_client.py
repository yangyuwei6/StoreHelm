from typing import Any, Literal

import httpx


class GoBackendClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def sales_report(
        self, report: Literal["overview", "trend", "products", "skus"], **filters: Any
    ) -> dict[str, Any]:
        params = {key: value for key, value in filters.items() if value is not None}
        response = await self._http.get(f"/api/v1/sales/{report}", params=params)
        if response.status_code == 400:
            raise ValueError(response.json()["error"])
        response.raise_for_status()
        return response.json()

    async def search_products(
        self,
        *,
        keyword: str,
        category: str,
        content_quality: str | None,
        cursor: str,
        page_size: int | None,
    ) -> dict[str, Any]:
        params = {
            key: value
            for key, value in {
                "keyword": keyword,
                "category": category,
                "content_quality": content_quality,
                "cursor": cursor,
                "page_size": page_size,
            }.items()
            if value is not None and value != ""
        }
        response = await self._http.get("/api/v1/products", params=params)
        response.raise_for_status()
        return response.json()

    async def get_product_detail(self, product_id: int) -> dict[str, Any]:
        response = await self._http.get(f"/api/v1/products/{product_id}")
        response.raise_for_status()
        return response.json()

    async def update_product_content(
        self, product_id: int, changes: dict[str, Any], expected_version: int
    ) -> bool:
        response = await self._http.patch(
            f"/api/v1/products/{product_id}", json={**changes, "expected_version": expected_version}
        )
        if response.status_code == 409:
            return False
        response.raise_for_status()
        return True
