from collections.abc import AsyncIterator
from datetime import datetime

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph


def session_config(session_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": session_id}}


async def get_session_messages(agent: CompiledStateGraph, session_id: str) -> list[dict]:
    state = await agent.aget_state(session_config(session_id))
    messages = []
    sources = {}
    for message in state.values.get("messages", []):
        if isinstance(message, HumanMessage):
            if message.additional_kwargs.get("lc_source") == "summarization":
                continue
            messages.append({"role": "user", "text": message.text})
        elif isinstance(message, AIMessage) and message.text:
            messages.append({"role": "assistant", "text": message.text})
        elif isinstance(message, ToolMessage) and message.status == "success":
            if not isinstance(message.artifact, dict):
                continue
            if "structured_content" in message.artifact:
                sources[message.id] = message.artifact["structured_content"]
            elif "source_message_id" in message.artifact and "view" in message.artifact:
                ref = message.artifact
                if data := sources.get(ref["source_message_id"]):
                    messages.append({"role": "ui", **ref["view"], "data": data})
    return messages


async def stream_turn(
    agent: CompiledStateGraph, session_id: str, message: str, received_at: datetime
) -> AsyncIterator[tuple[str, dict]]:
    user = HumanMessage(message, additional_kwargs={"received_at": received_at})
    async for part in agent.astream(
        {"messages": [user]},
        config=session_config(session_id),
        stream_mode=["messages", "custom"],
        version="v2",
    ):
        if part["type"] == "custom":
            yield "ui", part["data"]
            continue
        chunk, _ = part["data"]
        if isinstance(chunk, AIMessageChunk) and chunk.text:
            yield "token", {"text": chunk.text}
