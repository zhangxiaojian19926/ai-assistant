"""pytest 配置文件"""
import os
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 为测试提供安全且非默认的 API_KEY，避免导入 src.api.routes 时启动校验失败。
os.environ.setdefault("API_KEY", "test-key-123")
