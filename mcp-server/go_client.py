from typing import Any, Literal

import httpx


class GoBackendClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def sales_report(
        self, report: Literal["overview", "trend", "products", "skus"], **filters: Any
    ) -> dict[str, Any]:
        return await self._report(f"/api/v1/sales/{report}", filters)

    async def inventory_report(
        self, report: Literal["skus", "balances", "alerts"], **filters: Any
    ) -> dict[str, Any]:
        return await self._report(f"/api/v1/inventory/{report}", filters)

    async def _report(self, path: str, filters: dict[str, Any]) -> dict[str, Any]:
        params = {key: value for key, value in filters.items() if value is not None}
        response = await self._http.get(path, params=params)
        if response.status_code == 400:
            raise ValueError(response.json()["error"])
        response.raise_for_status()
        return response.json()

    async def adjust_inventory(
        self, warehouse_id: int, product_id: int, quantity_delta: int, request_id: str,
        expected_qty: int | None = None,
    ) -> dict[str, Any]:
        operation = {
            "warehouse_id": warehouse_id, "product_id": product_id,
            "quantity_delta": quantity_delta, "request_id": request_id,
        }
        body = operation if expected_qty is None else {**operation, "expected_qty": expected_qty}
        response = await self._http.post("/api/v1/inventory/adjustments", json=body)
        if response.status_code in (400, 404, 409):
            return {**operation, "applied": False, "reason": response.json()["error"]}
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError("无法确认库存调整结果")
        result = response.json()
        if result.get("applied") is not True or any(
            type(result.get(key)) is not type(value) or result[key] != value for key, value in operation.items()
        ):
            raise ValueError("无法核对库存调整结果")
        return result

    async def search_products(self, **filters: str | int | None) -> dict[str, Any]:
        params = {key: value for key, value in filters.items() if value not in (None, "")}
        response = await self._http.get("/api/v1/products", params=params)
        response.raise_for_status()
        return response.json()

    async def get_product_detail(self, product_id: int) -> dict[str, Any]:
        response = await self._http.get(f"/api/v1/products/{product_id}")
        response.raise_for_status()
        return response.json()

    async def update_product_content(
        self, product_id: int, changes: dict[str, Any], expected_version: int
    ) -> dict[str, Any]:
        response = await self._http.patch(
            f"/api/v1/products/{product_id}", json={**changes, "expected_version": expected_version}
        )
        if response.status_code in (400, 404, 409):
            return {"id": product_id, "updated": False, "reason": response.json()["error"]}
        response.raise_for_status()
        if response.status_code != 204:
            raise ValueError("无法确认商品更新结果")
        return {"id": product_id, "updated": True}
