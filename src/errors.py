"""
统一错误码定义。
"""

from typing import Any, Dict, Optional, Union
from enum import Enum


class ErrorCode(str, Enum):
    """系统通用错误码。"""

    SUCCESS = "SUCCESS"
    TIMEOUT = "TIMEOUT"
    SANDBOX_UNAVAILABLE = "SANDBOX_UNAVAILABLE"
    SKILL_TIMEOUT = "SKILL_TIMEOUT"
    AI_API_TIMEOUT = "AI_API_TIMEOUT"


class AppException(Exception):
    """统一应用异常模型。"""

    def __init__(
        self,
        status_code: int,
        code: Union[str, ErrorCode],
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.status_code = status_code
        self.code = code.value if isinstance(code, ErrorCode) else str(code)
        self.message = message
        self.details = details or {}
        super().__init__(message)

    def to_dict(self, trace_id: Optional[str] = None, include_details: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "code": self.code,
            "message": self.message,
        }
        if trace_id:
            payload["trace_id"] = trace_id
        if include_details and self.details:
            payload["details"] = self.details
        return payload
