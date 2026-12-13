from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProductContentChanges(BaseModel):
    """只提供本次提议修改的商品字段。"""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=128)
    category: str | None = Field(default=None, min_length=1, max_length=64)
    short_description: str | None = Field(default=None, max_length=500)
    long_description: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(default=None, max_length=2048)
    attributes: dict[str, Any] | None = Field(
        default=None, description="仅传要修改的属性，嵌套对象递归合并，数组整体替换，键值为 null 时删除该键"
    )
    content_quality: Literal["good", "needs_work", "poor"] | None = None

    @model_validator(mode="after")
    def validate_patch(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("至少提供一个要修改的字段。")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("请省略未修改的字段，不能将其设为 null。")
        return self
