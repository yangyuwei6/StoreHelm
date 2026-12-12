import logging
from typing import Protocol
from uuid import UUID, uuid5

from ...changes.models import Change, ChangeStore, ExecutionResult, Values
from .schemas import ProductContentChanges

PRODUCT_CONTENT_UPDATE = "product_content_update"
logger = logging.getLogger(__name__)


class ProductGateway(Protocol):
    async def update_content(self, product_id: int, patch: Values, expected_version: int) -> bool: ...


class ProductProposalService:
    def __init__(self, proposals: ChangeStore, products: ProductGateway):
        self._proposals = proposals
        self._products = products

    async def create(
        self,
        session_id: UUID,
        tool_call_id: str,
        product_id: int,
        detail: Values,
        changes: ProductContentChanges,
        replaces: UUID | None = None,
        note: str | None = None,
    ) -> UUID:
        patch = changes.model_dump(exclude_unset=True)
        if detail.get("id") != product_id or not {"name", *patch} <= detail.keys():
            raise ValueError("请先读取该商品的完整详情。")
        version = detail.get("version")
        if type(version) is not int or version < 1:
            raise ValueError("缺少商品版本，请重新读取商品详情。")
        proposal = Change(
            note=note,
            expected_version=version,
            change_id=uuid5(session_id, tool_call_id),
            session_id=session_id,
            kind=PRODUCT_CONTENT_UPDATE,
            target_id=str(product_id),
            target_name=detail["name"],
            before_values={field: detail[field] for field in patch},
            after_values=patch,
        )
        await self._proposals.save(proposal, replaces)
        return proposal.change_id

    async def apply(self, change: Change) -> ExecutionResult:
        if change.expected_version is None:
            return ExecutionResult("conflict", "旧提案缺少商品版本，请重新读取商品并提议。")
        try:
            product_id = int(change.target_id)
            patch = ProductContentChanges.model_validate(change.after_values)
            if patch.model_fields_set != change.before_values.keys():
                raise ValueError("Incomplete snapshot")
        except (TypeError, ValueError):
            logger.exception("Proposal %s is invalid", change.change_id)
            return ExecutionResult("failed", "提案数据无效，本次未写入。")

        try:
            updated = await self._products.update_content(product_id, change.after_values, change.expected_version)
        except Exception:
            logger.exception("Proposal %s write unconfirmed", change.change_id)
            return ExecutionResult("unknown", "写入结果待核实，请查询最新商品资料。")
        if not updated:
            return ExecutionResult("conflict", "商品已变化或不存在，请重新读取商品并提议。")
        return ExecutionResult("applied")
