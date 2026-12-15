import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PACKAGE_DIR = Path(__file__).resolve().parent
RESOURCE_ROOT = PACKAGE_DIR if (PACKAGE_DIR / "migrations").is_dir() else PACKAGE_DIR.parents[1]


@dataclass(frozen=True)
class Settings:
    model: str
    mcp_url: str
    postgres_dsn: str
    max_tool_rounds: int


def load_settings() -> Settings:
    load_dotenv((Path.cwd() if RESOURCE_ROOT == PACKAGE_DIR else RESOURCE_ROOT) / ".env")
    model = os.getenv("AGENT_MODEL", "deepseek:deepseek-v4-flash")
    if model.startswith("deepseek:") and (api_key := os.getenv("deepseek_API_key")):
        os.environ.setdefault("DEEPSEEK_API_KEY", api_key)

    postgres_dsn = os.getenv("POSTGRES_DSN")
    if not postgres_dsn:
        raise RuntimeError("请在 Agent 环境变量中配置 POSTGRES_DSN")

    max_tool_rounds = int(os.getenv("MAX_TOOL_ROUNDS", "8"))
    if max_tool_rounds < 1:
        raise ValueError("MAX_TOOL_ROUNDS 必须为正整数")

    return Settings(
        model=model,
        mcp_url=os.getenv("MCP_URL", "http://127.0.0.1:8081/mcp"),
        postgres_dsn=postgres_dsn,
        max_tool_rounds=max_tool_rounds,
    )
