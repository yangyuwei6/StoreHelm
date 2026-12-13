import json
import logging
from uuid import UUID, uuid5

from langchain_core.tools import BaseTool

from ...approvals.models import Change, ExecutionResult, Values
from ...integrations.mcp import call_tool
from ...persistence.repositories.changes import ChangeRepository
from .schemas import ProductContentChanges

PRODUCT_CONTENT_UPDATE = "product_content_update"
logger = logging.getLogger(__name__)


class SnapshotError(ValueError):
    """当前快照无法作为提案依据，需要重新读取。"""


def merge_attributes(original: Values, patch: Values) -> Values:
    """按 MySQL JSON_MERGE_PATCH 的语义生成审批预览，不修改会话快照。"""
    result = original.copy()
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        elif isinstance(value, dict):
            previous = original.get(key)
            result[key] = merge_attributes(previous if isinstance(previous, dict) else {}, value)
        else:
            result[key] = value
    return result


def attribute_patch(before: Values, after: Values) -> Values:
    """从新旧提案共用的完整预览还原补丁，缺失的键表示删除。"""
    patch: Values = dict.fromkeys(before.keys() - after.keys())
    for key, value in after.items():
        previous = before.get(key)
        if isinstance(value, dict):
            nested = attribute_patch(previous if isinstance(previous, dict) else {}, value)
            if nested or not isinstance(previous, dict):
                patch[key] = nested
        elif key not in before or json.dumps(previous, sort_keys=True) != json.dumps(value, sort_keys=True):
            if value is None:
                raise ValueError("JSON Merge Patch 无法写入字面量 null")
            patch[key] = value
    return patch


class ProductProposalService:
    def __init__(self, proposals: ChangeRepository, detail_tool: BaseTool, update_tool: BaseTool):
        self._proposals = proposals
        self._detail_tool = detail_tool
        self._update_tool = update_tool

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
            raise SnapshotError("请先读取该商品的完整详情。")
        version = detail.get("version")
        if type(version) is not int or version < 1:
            raise SnapshotError("缺少商品版本，请重新读取商品详情。")

        # 只校验模型所依据的版本，不把新版本绑定到旧方案上。
        try:
            current = await call_tool(self._detail_tool, id=product_id)
        except Exception as exc:
            logger.exception("Failed to verify product %s before staging", product_id)
            raise SnapshotError("无法核实商品版本，未创建提案。请重新查询商品详情。") from exc
        if current.get("id") != product_id or type(current.get("version")) is not int:
            raise SnapshotError("商品详情返回异常，未创建提案。请重新查询商品详情。")
        if current["version"] != version:
            raise SnapshotError("商品资料已变化，未创建提案。请调用 get_product_detail 重新评估修改方案。")

        if "attributes" in patch:
            original = detail["attributes"] or {}
            preview = merge_attributes(original, patch["attributes"])
            if json.dumps(original, sort_keys=True) == json.dumps(preview, sort_keys=True):
                del patch["attributes"]
            else:
                patch["attributes"] = preview
        if not patch:
            raise ValueError("商品属性没有变化，未创建提案。")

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
            return ExecutionResult("failed", "旧提案缺少商品版本，请重新读取商品并提议。")
        try:
            product_id = int(change.target_id)
            patch = ProductContentChanges.model_validate(change.after_values)
            if patch.model_fields_set != change.before_values.keys():
                raise ValueError("Incomplete snapshot")
            changes = change.after_values.copy()
            if "attributes" in changes:
                before = change.before_values["attributes"] or {}
                diff = attribute_patch(before, changes["attributes"])
                if diff:
                    changes["attributes"] = diff
                else:
                    del changes["attributes"]
            if not changes:
                return ExecutionResult("failed", "商品属性没有变化，本次未写入。")
        except (TypeError, ValueError):
            logger.exception("Proposal %s is invalid", change.change_id)
            return ExecutionResult("failed", "提案数据无效，本次未写入。")

        try:
            result = await call_tool(
                self._update_tool,
                id=product_id,
                changes=changes,
                expected_version=change.expected_version,
            )
            updated = result.get("updated")
            if result.get("id") != product_id or not isinstance(updated, bool):
                raise ValueError("Missing product update confirmation")
        except Exception:
            logger.exception("Proposal %s write unconfirmed", change.change_id)
            return ExecutionResult("unknown", "写入结果待核实，请查询最新商品资料。")
        if not updated:
            return ExecutionResult("failed", "商品已变化或不存在，请重新读取商品并提议。")
        return ExecutionResult("applied")
