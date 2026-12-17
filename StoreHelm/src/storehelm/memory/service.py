import json
import logging
import re
from collections import Counter
from uuid import UUID

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.messages.utils import count_tokens_approximately
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from ..persistence.repositories.memories import MemoryRepository
from ..persistence.repositories.sessions import SessionRepository
from .prompts import EXTRACTION_PROMPT, MEMORY_CONTEXT_TEMPLATE
from .schemas import Add, Delete, Extraction, Memory, Message, Operation

logger = logging.getLogger(__name__)

CREDENTIAL = re.compile(
    r"sk-[\w-]{12,}|Bearer\s+\S+|-----BEGIN [\w ]*PRIVATE KEY-----|"
    r"(?:密码|密钥|口令|password|api[_ -]?key|access[_ -]?token|secret|token)"
    r"""["']?\s*(?:[:：=]|是|为)\s*\S+""", re.I,
)
LABELS = {"constraint": "约束", "profile": "画像", "preference": "偏好"}
TOKEN_BUDGET = 2_000
MAX_MEMORIES = 100


def filter_messages(messages: list[BaseMessage]) -> list[Message]:
    result = []
    for message in messages:
        meta = message.additional_kwargs
        if meta.get("lc_source") == "summarization" or meta.get("hidden"):
            continue
        if isinstance(message, HumanMessage):
            role = "user"
        elif isinstance(message, AIMessage):
            if (message.tool_calls or message.invalid_tool_calls
                    or meta.get("tool_calls") or meta.get("function_call")):
                continue
            role = "assistant"
        else:
            continue
        text = message.text.strip()
        if text and not CREDENTIAL.search(text):
            received_at = meta.get("received_at") if role == "user" else None
            result.append(Message(message.id, role, text, received_at))
    return result


def render_snapshot(memories: list[Memory]) -> str:
    """仓储已按约束优先、更新时间倒序排列。"""
    if not memories:
        return ""
    lines = []
    # 中文记忆按约 1.5 字符一个 Token 估算。
    empty = MEMORY_CONTEXT_TEMPLATE.format(facts="")
    tokens = count_tokens_approximately([HumanMessage(empty)], chars_per_token=1.5)
    for memory in memories:
        line = f"- [{LABELS[memory.category]}] {memory.content}"
        cost = count_tokens_approximately([HumanMessage(line)], chars_per_token=1.5)
        if memory.category != "constraint" and tokens + cost > TOKEN_BUDGET:
            continue
        lines.append(line)
        tokens += cost
    if tokens > TOKEN_BUDGET:
        logger.warning("Memory constraints exceed token budget: %d", tokens)
    return MEMORY_CONTEXT_TEMPLATE.format(facts="\n".join(lines)) if lines else ""


def admitted(operations: list[Operation], sources: dict[str, Message], existing: dict[UUID, Memory]):
    targets = Counter(op.id for op in operations if not isinstance(op, Add))
    for op in operations:
        source = sources.get(op.source_id)
        if not source or op.evidence not in source.text:
            continue
        if not isinstance(op, Add) and (op.id not in existing or targets[op.id] > 1):
            continue
        if not isinstance(op, Delete):
            if (op.scope, op.durability, op.authority) != ("merchant", "durable", "descriptive"):
                continue
        yield op, source.received_at


class MemoryService:
    def __init__(
        self, pool: AsyncConnectionPool, sessions: SessionRepository, model: BaseChatModel
    ):
        self.pool = pool
        self.sessions = sessions
        self.memories = MemoryRepository(pool)
        self.model = model.bind(response_format={"type": "json_object"})
        schema = json.dumps(Extraction.model_json_schema(), ensure_ascii=False)
        self.prompt = f"{EXTRACTION_PROMPT}\n只返回满足以下 JSON Schema 的 JSON 对象：\n{schema}"

    async def snapshot(self) -> str:
        return render_snapshot(await self.memories.list_memories())

    async def consume(self, thread_id: UUID, messages: list[Message]):
        last_id = messages[-1].id
        if not last_id:
            logger.warning("Missing memory message ID for %s", thread_id)
            return
        watermark = await self.sessions.memory_watermark(thread_id)
        if watermark:
            start = next((i + 1 for i, m in enumerate(messages) if m.id == watermark), 0)
            messages = messages[start:]
        if not messages:
            return

        existing, changes = await self._extract(messages)
        async with self.pool.connection() as conn, conn.transaction():
            await self._apply(conn, thread_id, existing, changes)
            await self.sessions.advance_watermark(conn, thread_id, last_id)

    async def _extract(self, messages: list[Message]):
        dialogue = []
        sources = {}
        for i, message in enumerate(messages, 1):
            entry = {"role": message.role, "text": message.text}
            if message.role == "user" and message.received_at:
                entry["source_id"] = f"E{i}"
                sources[entry["source_id"]] = message
            dialogue.append(entry)

        if not sources:
            return {}, []
        memories = await self.memories.list_memories()
        # 提取模型只需要记忆编号、正文和分类。
        facts = [
            {"id": str(memory.id), "content": memory.content, "category": memory.category}
            for memory in memories
        ]
        data = json.dumps({"memories": facts, "messages": dialogue}, ensure_ascii=False)
        reply = await self.model.ainvoke([("system", self.prompt), ("user", data)])
        result = Extraction.model_validate_json(reply.text)
        existing = {memory.id: memory for memory in memories}
        return existing, list(admitted(result.operations, sources, existing))

    async def _apply(self, conn: AsyncConnection, thread_id: UUID, existing: dict[UUID, Memory], changes):
        # 单消费者串行写入，先处理已有记录，再按实际剩余容量新增。
        contents = {memory.content.strip().casefold() for memory in existing.values()}
        additions = []
        for op, at in changes:
            if isinstance(op, Add):
                additions.append((op, at))
                continue

            old = existing[op.id]
            previous = old.content.strip().casefold()
            if isinstance(op, Delete):
                if await self.memories.delete(conn, op.id, at):
                    contents.remove(previous)
                continue

            key = op.content.casefold()
            if key == previous and op.category == old.category:
                await self.memories.confirm(conn, op.id, at)
            elif key == previous or key not in contents:
                if await self.memories.update(conn, op.id, op.content, op.category, thread_id, at):
                    contents.remove(previous)
                    contents.add(key)

        skipped = 0
        for op, at in additions:
            key = op.content.casefold()
            if key in contents:
                continue
            if len(contents) >= MAX_MEMORIES:
                skipped += 1
                continue
            await self.memories.add(conn, op.content, op.category, thread_id, at)
            contents.add(key)
        if skipped:
            logger.info("Memory limit reached for %s, skipped %d", thread_id, skipped)
