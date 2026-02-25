"""
API 中间件组件。
"""

import uuid

from starlette.middleware.base import BaseHTTPMiddleware


TRACE_ID_HEADER = "X-Trace-Id"


class TraceIDMiddleware(BaseHTTPMiddleware):
    """为每个请求注入 trace_id 并回写到响应头。"""

    async def dispatch(self, request, call_next):
        trace_id = request.headers.get(TRACE_ID_HEADER) or uuid.uuid4().hex
        request.state.trace_id = trace_id

        response = await call_next(request)
        response.headers[TRACE_ID_HEADER] = trace_id
        return response
