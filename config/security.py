"""
安全配置模块
企业级安全设置
"""

import os
from typing import List


def _get_bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}

# ==================== API 认证配置 ====================

# API Key（从环境变量读取）
DEFAULT_API_KEY = "change-me-in-production"
API_KEY = os.getenv("API_KEY", "").strip()

# API Key 头部名称
API_KEY_HEADER = "X-API-Key"

# 是否启用认证（开发环境可关闭）
ENABLE_AUTH = os.getenv("ENABLE_AUTH", "true").lower() == "true"

# 公开路由（不需要认证）
PUBLIC_ROUTES = ["/", "/health", "/docs", "/openapi.json", "/redoc"]


# ==================== Docker 隔离配置 ====================

# 默认启用 Docker 隔离
USE_DOCKER = os.getenv("USE_DOCKER", "true").lower() == "true"

# 是否允许访问宿主机 Docker Socket（默认禁止；仅限本地调试显式开启）
ALLOW_HOST_DOCKER_SOCKET = os.getenv("ALLOW_HOST_DOCKER_SOCKET", "false").lower() == "true"

# 内存限制 (MB)
MEMORY_LIMIT = int(os.getenv("MEMORY_LIMIT", "256"))

# CPU 限制 (核心数)
CPU_LIMIT = float(os.getenv("CPU_LIMIT", "1.0"))

# 执行超时 (秒)
EXECUTION_TIMEOUT = int(os.getenv("EXECUTION_TIMEOUT", "30"))

# 禁用网络
DISABLE_NETWORK = True


# ==================== 代码验证配置 ====================

# 危险模块黑名单
DANGEROUS_MODULES: List[str] = [
    "os.system",
    "subprocess",
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",  # 文件操作
    "input",
    "breakpoint",
]

# 危险代码模式
DANGEROUS_PATTERNS: List[str] = [
    "import os",
    "import subprocess",
    "import sys",
    "__import__",
    "eval(",
    "exec(",
    "compile(",
    "open(",
    ".system(",
    ".popen(",
    "rm -rf",
    "mkfs",
    "dd if=",
    ":(){:|:&};:",  # Fork bomb
]


# ==================== 输入限制配置 ====================

# 代码最大长度 (字符)
MAX_CODE_LENGTH = int(os.getenv("MAX_CODE_LENGTH", "50000"))  # 50KB

# 消息最大长度 (字符)
MAX_MESSAGE_LENGTH = int(os.getenv("MAX_MESSAGE_LENGTH", "10000"))  # 10KB

# 请求数据最大大小 (字节)
MAX_REQUEST_SIZE = int(os.getenv("MAX_REQUEST_SIZE", "1048576"))  # 1MB


# ==================== HTTPS 配置 ====================

# 是否强制 HTTPS
FORCE_HTTPS = os.getenv("FORCE_HTTPS", "false").lower() == "true"

# SSL 证书路径
SSL_CERT_FILE = os.getenv("SSL_CERT_FILE", "")

# SSL 密钥路径
SSL_KEY_FILE = os.getenv("SSL_KEY_FILE", "")


# ==================== 错误处理配置 ====================

# 是否为生产环境
IS_PRODUCTION = os.getenv("ENV", "development") == "production"

# 是否隐藏详细错误
HIDE_ERROR_DETAILS = _get_bool_env("HIDE_ERROR_DETAILS", IS_PRODUCTION)


# ==================== 安全头配置 ====================

# 安全响应头
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'self'",
}


def get_security_info() -> dict:
    """获取安全配置信息（用于健康检查）"""
    return {
        "auth_enabled": ENABLE_AUTH,
        "docker_enabled": USE_DOCKER,
        "allow_host_docker_socket": ALLOW_HOST_DOCKER_SOCKET,
        "https_enabled": FORCE_HTTPS,
        "is_production": IS_PRODUCTION,
        "hide_error_details": HIDE_ERROR_DETAILS,
        "memory_limit_mb": MEMORY_LIMIT,
        "cpu_limit": CPU_LIMIT,
        "max_code_length": MAX_CODE_LENGTH,
        "max_message_length": MAX_MESSAGE_LENGTH,
        "max_request_size": MAX_REQUEST_SIZE,
    }


def validate_security_startup() -> None:
    """启动时校验关键安全配置"""
    if ENABLE_AUTH and (not API_KEY or API_KEY == DEFAULT_API_KEY):
        raise RuntimeError(
            "API_KEY 未设置或仍为默认值，已拒绝启动。请设置安全的 API_KEY 后再启动。"
        )

    if IS_PRODUCTION and ALLOW_HOST_DOCKER_SOCKET:
        raise RuntimeError(
            "生产环境禁止启用宿主机 Docker socket（ALLOW_HOST_DOCKER_SOCKET=true）。"
        )
