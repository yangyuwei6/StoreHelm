from collections.abc import AsyncIterator
from datetime import datetime

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph


def session_config(session_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": session_id}}


async def get_session_messages(agent: CompiledStateGraph, session_id: str) -> list[dict[str, str]]:
    state = await agent.aget_state(session_config(session_id))
    messages = []
    for message in state.values.get("messages", []):
        if isinstance(message, HumanMessage):
            if message.additional_kwargs.get("lc_source") == "summarization":
                continue
            messages.append({"role": "user", "text": message.text})
        elif isinstance(message, AIMessage) and message.text:
            messages.append({"role": "assistant", "text": message.text})
    return messages


async def stream_turn(
    agent: CompiledStateGraph, session_id: str, message: str, received_at: datetime
) -> AsyncIterator[str]:
    user = HumanMessage(message, additional_kwargs={"received_at": received_at})
    async for part in agent.astream(
        {"messages": [user]},
        config=session_config(session_id),
        stream_mode="messages",
        version="v2",
    ):
        chunk, _ = part["data"]
        if isinstance(chunk, AIMessageChunk) and chunk.text:
            yield chunk.text
