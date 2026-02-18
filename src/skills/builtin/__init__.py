"""
内置技能包
"""

from .code_execute import CodeExecuteSkill
from .code_generate import CodeGenerateSkill
from .qa import QASkill
from .web_search import WebSearchSkill

__all__ = [
    "CodeExecuteSkill",
    "CodeGenerateSkill",
    "QASkill",
    "WebSearchSkill",
]
