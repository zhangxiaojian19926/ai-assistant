"""
技能注册表
管理所有可用技能
"""

from typing import Dict, List, Optional, Type, Any
import logging
import importlib
import os
import asyncio
from pathlib import Path

from .base import BaseSkill, SkillResult
from src.errors import ErrorCode
from src.observability.otel_compat import get_tracer as get_otel_tracer, safe_set_attribute, mark_span_ok, mark_span_error

logger = logging.getLogger(__name__)
_TRACER = get_otel_tracer(__name__)

# 动态技能模块白名单：通过环境变量覆盖，默认空（不允许动态加载）
# 示例：ALLOWED_SKILL_MODULES=weather_skill,finance_skill
ALLOWED_SKILL_MODULES = {
    name.strip()
    for name in os.getenv("ALLOWED_SKILL_MODULES", "").split(",")
    if name.strip()
}


class SkillRegistry:
    """
    技能注册表
    
    负责：
    - 技能注册
    - 技能发现
    - 技能调用
    """
    
    def __init__(self):
        """初始化注册表"""
        self.skills: Dict[str, BaseSkill] = {}
        self._load_builtin_skills()
        logger.info(f"技能注册表初始化完成，已加载 {len(self.skills)} 个技能")
    
    def register(self, skill: BaseSkill) -> None:
        """
        注册技能
        
        Args:
            skill: 技能实例
        """
        if skill.name in self.skills:
            logger.warning(f"技能已存在，将被覆盖: {skill.name}")
        
        self.skills[skill.name] = skill
        logger.info(f"技能注册: {skill.name}")
    
    def unregister(self, name: str) -> bool:
        """
        注销技能
        
        Args:
            name: 技能名称
        
        Returns:
            是否成功
        """
        if name in self.skills:
            del self.skills[name]
            logger.info(f"技能注销: {name}")
            return True
        return False
    
    def get(self, name: str) -> Optional[BaseSkill]:
        """
        获取技能
        
        Args:
            name: 技能名称
        
        Returns:
            技能实例
        """
        return self.skills.get(name)
    
    def has(self, name: str) -> bool:
        """检查技能是否存在"""
        return name in self.skills
    
    def list(self) -> List[Dict[str, Any]]:
        """
        列出所有技能
        
        Returns:
            技能信息列表
        """
        return [skill.get_info() for skill in self.skills.values()]
    
    async def call(self, name: str, **kwargs) -> SkillResult:
        """
        调用技能
        
        Args:
            name: 技能名称
            **kwargs: 参数
        
        Returns:
            执行结果
        """
        with _TRACER.start_as_current_span("skill.call") as span:
            safe_set_attribute(span, "skill.name", name)
            safe_set_attribute(span, "skill.kwargs_count", len(kwargs))
            safe_set_attribute(span, "skill.timeout_sec", 30)

            skill = self.get(name)
            
            if not skill:
                safe_set_attribute(span, "skill.exists", False)
                safe_set_attribute(span, "skill.success", False)
                mark_span_error(span, description=f"skill_not_found:{name}")
                return SkillResult(
                    success=False,
                    error=f"技能不存在: {name}"
                )

            safe_set_attribute(span, "skill.exists", True)
            safe_set_attribute(span, "skill.class", skill.__class__.__name__)
            
            # 验证参数
            if not skill.validate(**kwargs):
                safe_set_attribute(span, "skill.validation_passed", False)
                safe_set_attribute(span, "skill.success", False)
                mark_span_error(span, description="parameter_validation_failed")
                return SkillResult(
                    success=False,
                    error=f"参数验证失败"
                )
            safe_set_attribute(span, "skill.validation_passed", True)
            
            # 执行
            task = None
            try:
                # 显式创建 task，避免 wait_for 被 monkeypatch/异常短路时泄漏未等待协程。
                task = asyncio.create_task(skill.execute(**kwargs))
                result = await asyncio.wait_for(task, timeout=30)
                safe_set_attribute(span, "skill.success", bool(getattr(result, "success", False)))
                if not getattr(result, "success", False):
                    mark_span_error(span, description=getattr(result, "error", "skill_result_failed"))
                else:
                    mark_span_ok(span)
                logger.info(f"技能执行成功: {name}")
                return result
            except asyncio.TimeoutError as e:
                # 兜底取消 task（如果已定义且仍在运行）
                if task is not None and hasattr(task, "cancel") and not task.done():
                    task.cancel()
                    try:
                        await task
                    except BaseException:
                        pass
                safe_set_attribute(span, "skill.success", False)
                safe_set_attribute(span, "skill.error_code", ErrorCode.SKILL_TIMEOUT.value)
                mark_span_error(span, e)
                logger.error(
                    "技能执行超时: %s, timeout=30s, error_code=%s",
                    name,
                    ErrorCode.SKILL_TIMEOUT.value,
                )
                return SkillResult(
                    success=False,
                    error="技能执行超时（30秒）",
                    data={"error_code": ErrorCode.SKILL_TIMEOUT.value},
                )
            except Exception as e:
                safe_set_attribute(span, "skill.success", False)
                mark_span_error(span, e)
                logger.error(f"技能执行失败: {name}, 错误: {e}")
                return SkillResult(
                    success=False,
                    error=str(e)
                )
    
    def _load_builtin_skills(self) -> None:
        """加载内置技能"""
        # 导入内置技能
        try:
            from .builtin.code_execute import CodeExecuteSkill
            from .builtin.code_generate import CodeGenerateSkill
            from .builtin.qa import QASkill
            from .builtin.web_search import WebSearchSkill
            
            self.register(CodeExecuteSkill())
            self.register(CodeGenerateSkill())
            self.register(QASkill())
            self.register(WebSearchSkill())
            
        except ImportError as e:
            logger.warning(f"部分内置技能加载失败: {e}")
    
    def load_from_directory(self, directory: str) -> int:
        """
        从目录加载技能
        
        Args:
            directory: 目录路径
        
        Returns:
            加载的技能数量
        """
        loaded = 0
        skill_dir = Path(directory)
        
        if not skill_dir.exists():
            logger.warning(f"技能目录不存在: {directory}")
            return 0
        
        if not ALLOWED_SKILL_MODULES:
            logger.warning("动态技能加载已禁用：ALLOWED_SKILL_MODULES 为空")
            return 0
        
        for file_path in skill_dir.glob("*.py"):
            if file_path.name.startswith("_"):
                continue
            
            try:
                module_name = file_path.stem
                if module_name not in ALLOWED_SKILL_MODULES:
                    logger.info(f"跳过非白名单技能模块: {module_name}")
                    continue

                spec = importlib.util.spec_from_file_location(module_name, file_path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                # 查找 Skill 类
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if isinstance(attr, type) and issubclass(attr, BaseSkill) and attr != BaseSkill:
                        skill = attr()
                        self.register(skill)
                        loaded += 1
            
            except Exception as e:
                logger.error(f"加载技能失败: {file_path}, 错误: {e}")
        
        return loaded
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "total_skills": len(self.skills),
            "skill_names": list(self.skills.keys())
        }
