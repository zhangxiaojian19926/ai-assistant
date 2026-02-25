"""
AI Assistant - 企业级自动化助手
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# 加载项目根目录的 .env 文件
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

__version__ = "0.4.0"
__author__ = "AI Assistant Team"
__email__ = "support@example.com"
__license__ = "MIT"
