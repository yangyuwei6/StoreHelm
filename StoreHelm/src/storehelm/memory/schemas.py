from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

MemoryCategory = Literal["profile", "preference", "constraint"]


# 后台队列中的单条消息，只有用户消息携带服务端接收时间。
@dataclass(frozen=True)
class Message:
    id: str | None
    role: Literal["user", "assistant"]
    text: str
    received_at: datetime | None = None


# 已持久化的长期记忆，来源时间取自用户消息的服务端接收时间。
@dataclass(frozen=True)
class Memory:
    id: UUID
    content: str
    category: MemoryCategory
    source_session_id: UUID
    source_message_at: datetime
    created_at: datetime
    updated_at: datetime


# 每次变更都要提供本批用户消息的编号和对应原话。
class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str
    evidence: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


# 新增和修改共用的记忆正文、分类和写入准入标签。
class Fact(Evidence):
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    category: MemoryCategory
    scope: Literal["merchant", "task"]
    durability: Literal["durable", "temporary"]
    authority: Literal["descriptive", "transactional"]


# 新增记忆时，由数据库生成 UUID。
class Add(Fact):
    action: Literal["add"]


# 用已有 UUID 修改记忆，或确认商家重申的原要求。
class Update(Fact):
    action: Literal["update"]
    id: UUID


# 商家明确要求忘记某条记忆时，用 UUID 指定删除目标。
class Delete(Evidence):
    action: Literal["delete"]
    id: UUID


# Pydantic 根据 action 选择对应的操作类型进行校验。
Operation = Annotated[Add | Update | Delete, Field(discriminator="action")]


# 提取模型一次返回的全部操作，没有变更时返回空列表。
class Extraction(BaseModel):
    """本批商家原话支持的长期记忆变更。"""

    model_config = ConfigDict(extra="forbid")
    operations: list[Operation]
