"""API Schema 定义与输入校验。"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from config.security import MAX_CODE_LENGTH, MAX_MESSAGE_LENGTH


CHAT_REQUEST_MAX_LENGTH = min(MAX_MESSAGE_LENGTH, 10000)
SQLI_PATTERNS = (
    re.compile(r"(?i)(?:'|%27)\s*or\s+1\s*=\s*1"),
    re.compile(r"(?i)\bunion\b\s+\bselect\b"),
    re.compile(r"(?i)--\s*$"),
    re.compile(r"(?i);\s*drop\s+table\b"),
)


def contains_sql_injection_payload(text: str) -> bool:
    """检测常见 SQL 注入载荷（保守规则，避免误伤正常文本）。"""
    if not text:
        return False
    normalized = text.strip()
    return any(pattern.search(normalized) for pattern in SQLI_PATTERNS)


class ChatRequest(BaseModel):
    """对话请求"""

    message: str = Field(..., max_length=CHAT_REQUEST_MAX_LENGTH)
    session_id: Optional[str] = Field(default=None, min_length=1)

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        if len(v) > CHAT_REQUEST_MAX_LENGTH:
            raise ValueError(f"消息长度不能超过 {CHAT_REQUEST_MAX_LENGTH} 字符")
        if contains_sql_injection_payload(v):
            raise ValueError("检测到疑似 SQL 注入载荷")
        return v


class ChatResponse(BaseModel):
    """对话响应"""

    response: str
    session_id: str
    intent: Optional[str] = None


class ExecuteRequest(BaseModel):
    """代码执行请求"""

    code: str = Field(..., max_length=MAX_CODE_LENGTH)
    language: str = "python"
    timeout: int = Field(default=30, ge=1, le=60)

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        if len(v) > MAX_CODE_LENGTH:
            raise ValueError(f"代码长度不能超过 {MAX_CODE_LENGTH} 字符")
        return v


class ExecuteResponse(BaseModel):
    """代码执行响应"""

    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    execution_time: float
    code: str = "OK"
    message: str = "ok"


class SkillCallRequest(BaseModel):
    """技能调用请求"""

    name: str
    arguments: Dict[str, Any] = {}


class SkillCallResponse(BaseModel):
    """技能调用响应"""

    success: bool
    result: Optional[Any] = None
    error: Optional[str] = None
    code: str = "OK"
    message: str = "ok"


class SkillInfo(BaseModel):
    """技能信息"""

    name: str
    description: str
    parameters: Dict[str, Any]


class HealthResponse(BaseModel):
    """健康检查响应"""

    status: str
    version: str
    components: Dict[str, Any]
    dependencies: Dict[str, Any] = {}
    security: Optional[Dict[str, Any]] = None
    uptime_seconds: Optional[float] = None
    timestamp: Optional[int] = None


class ReadyResponse(BaseModel):
    """就绪检查响应"""

    status: str
    ready: bool
    version: str
    components: Dict[str, Any]
    dependencies: Dict[str, Any]
    timestamp: int
