"""Chat routes."""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Request, Response

from src.api.schemas import ChatRequest, ChatResponse
from src.errors import AppException

router = APIRouter(tags=["Chat"])


@router.post("/api/v1/chat", response_model=ChatResponse)
async def chat(
    request: Request,
    payload: ChatRequest,
    response: Response,
) -> ChatResponse | Response:
    from src.api import routes as routes_module

    limited = routes_module._check_rate_limit_compat(request)
    if limited is not None:
        return limited
    try:
        # 如果 session_id 为 None，自动生成一个
        session_id = payload.session_id or str(uuid.uuid4())

        agent = routes_module.get_agent()
        result = await agent.process(payload.message, session_id=session_id)
        routes_module._apply_rate_limit_headers(response, request.url.path)

        return ChatResponse(
            response=result if isinstance(result, str) else str(result),
            session_id=session_id,
            intent=None,
        )
    except ValueError as exc:
        routes_module.logger.warning("chat validation failed: %s", exc)
        raise AppException(
            status_code=400,
            code="INVALID_INPUT",
            message=str(exc),
        ) from exc
    except AppException:
        raise
    except Exception as exc:
        routes_module._log_api_error(
            "exception",
            request,
            message="chat failed",
            error_code="CHAT_FAILED",
            status_code=500,
            exc=exc,
        )
        raise AppException(
            status_code=500,
            code="CHAT_FAILED",
            message="请求处理失败",
        ) from exc
