from dataclasses import dataclass

from langchain_core.tools import BaseTool

from ...changes.models import Values
from .client import call_tool


@dataclass(frozen=True)
class MCPProductGateway:
    update: BaseTool

    async def update_content(self, product_id: int, patch: Values, expected_version: int) -> bool:
        result = await call_tool(self.update, id=product_id, changes=patch, expected_version=expected_version)
        if result.get("id") != product_id or not isinstance(result.get("updated"), bool):
            raise ValueError("Missing product update confirmation")
        return result["updated"]
