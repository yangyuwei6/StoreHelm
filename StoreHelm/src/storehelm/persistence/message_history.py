"""升级旧会话时，从已有检查点恢复可展示的原始消息。"""

import logging

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph.state import CompiledStateGraph
from psycopg_pool import AsyncConnectionPool

from ..agent.runtime import assistant_reply, session_config
from .repositories.messages import MessageRepository

logger = logging.getLogger(__name__)


async def legacy_messages(agent: CompiledStateGraph, thread_id: str):
    # 检查点从新到旧返回。保留每条消息的最新版本，合并压缩前的历史。
    history = {}
    async for state in agent.aget_state_history(session_config(thread_id)):
        for message in reversed(state.values.get("messages", [])):
            if message.id and not message.additional_kwargs.get("hidden"):
                history.setdefault(message.id, message)

    sources = {}
    for message in reversed(history.values()):
        if isinstance(message, HumanMessage):
            meta = message.additional_kwargs
            if meta.get("lc_source") != "summarization" and message.text.strip():
                yield message.id, {"role": "user", "text": message.text, "received_at": meta.get("received_at")}
        elif isinstance(message, AIMessage):
            if reply := assistant_reply(message):
                yield message.id, reply
        elif isinstance(message, ToolMessage) and message.status == "success" and isinstance(message.artifact, dict):
            ref = message.artifact
            if "structured_content" in ref:
                sources[message.id] = ref["structured_content"]
            elif "view" in ref and ref.get("source_message_id") in sources:
                view = {**ref["view"], "data": sources[ref["source_message_id"]]}
                yield message.id, {"role": "ui", "view": view}


async def backfill_messages(pool: AsyncConnectionPool, agent: CompiledStateGraph, messages: MessageRepository):
    async with pool.connection() as conn:
        cursor = await conn.execute("SELECT session_id FROM sessions WHERE memory_watermark IS NULL")
        for row in await cursor.fetchall():
            session_id = row["session_id"]
            async with conn.transaction():
                cursor = await conn.execute(
                    """SELECT legacy_memory_watermark FROM sessions
                       WHERE session_id = %s AND memory_watermark IS NULL FOR UPDATE""",
                    (session_id,),
                )
                if not (session := await cursor.fetchone()):
                    continue
                previous = session["legacy_memory_watermark"]
                progress = 0
                async for old_id, entry in legacy_messages(agent, str(session_id)):
                    new_id = await messages.append(conn, session_id, **entry)
                    if old_id == previous:
                        progress = new_id
                if previous and not progress:
                    logger.warning("Cannot map legacy memory watermark for %s, replaying available history", session_id)
                await conn.execute(
                    "UPDATE sessions SET memory_watermark = %s WHERE session_id = %s",
                    (progress, session_id),
                )
