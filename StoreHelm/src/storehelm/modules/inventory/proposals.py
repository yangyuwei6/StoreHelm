from uuid import UUID, uuid5

from langchain_core.tools import BaseTool

from ...approvals.models import Change, ExecutionResult
from ...integrations.mcp import call_tool
from ...persistence.repositories.changes import ChangeRepository

INVENTORY_ADJUSTMENT = "inventory_adjustment"
MAX_INVENTORY_QTY = 2**63 - 1


class InventoryProposalService:
    def __init__(self, store: ChangeRepository, lookup_tool: BaseTool, update_tool: BaseTool):
        self._store = store
        self._lookup_tool = lookup_tool
        self._update_tool = update_tool

    async def create(
        self,
        session_id: UUID,
        tool_call_id: str,
        product_id: int,
        quantity_delta: int,
        note: str,
        replaces: UUID | None = None,
    ) -> Change:
        if quantity_delta == 0:
            raise ValueError("库存调整数量不能为零。")

        data = await call_tool(self._lookup_tool, product_ids=[product_id])
        items = data["items"]
        if len(items) != 1 or items[0]["product_id"] != product_id:
            raise ValueError("未找到对应 SKU，请重新核对商品规格。")
        item = items[0]
        if item["is_enabled"] != 1:
            raise ValueError("该 SKU 已停用，不能调整库存。")
        before = item["on_hand_qty"]
        if before is None:
            raise ValueError("该 SKU 尚未建账，不能调整库存。")
        after = before + quantity_delta
        if after < 0:
            raise ValueError(f"当前库存仅有 {before} {item['unit']}，无法出库。")
        if after > MAX_INVENTORY_QTY:
            raise ValueError("入库后数量超出库存上限。")

        action = "入库" if quantity_delta > 0 else "出库"
        change = Change(
            change_id=uuid5(session_id, tool_call_id),
            session_id=session_id,
            kind=INVENTORY_ADJUSTMENT,
            target_id=f"{data['warehouse_id']}:{product_id}",
            target_name=f"{data['warehouse_name']} · {item['name']}",
            before_values={"on_hand_qty": before},
            after_values={"on_hand_qty": after},
            note=f"{action} {abs(quantity_delta)} {item['unit']}，{note}",
        )
        return await self._store.save(change, replaces)

    async def apply(self, change: Change) -> ExecutionResult:
        warehouse_id, product_id = map(int, change.target_id.split(":"))
        before = change.before_values["on_hand_qty"]
        operation = {
            "warehouse_id": warehouse_id,
            "product_id": product_id,
            "quantity_delta": change.after_values["on_hand_qty"] - before,
            "request_id": str(change.change_id),
        }
        # 通信异常由通用审批服务记录为 unknown，不重试。
        result = await call_tool(self._update_tool, **operation, expected_qty=before)
        if result.get("applied") is False:
            return ExecutionResult("failed", f"库存调整被拒绝，请重新核对库存。{result['reason']}")
        if result.get("applied") is not True or result.get("request_id") != operation["request_id"]:
            return ExecutionResult("unknown", "库存写入结果待核实。")
        return ExecutionResult("applied")
