"""
问答技能
回答用户问题
"""

from ..base import BaseSkill, SkillResult
from src.qa.rag import RAGSystem


class QASkill(BaseSkill):
    """问答技能"""
    
    name = "qa"
    description = "回答问题"
    parameters = {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "问题内容"
            }
        },
        "required": ["question"]
    }
    version = "1.0.0"

    def __init__(self):
        super().__init__()
        self.rag_system = None

        try:
            self.rag_system = RAGSystem(collection_name="qa_skill")
            self._bootstrap_knowledge()
            self.logger.info("QASkill 已接入 RAGSystem")
        except Exception as e:
            self.logger.warning(f"RAGSystem 初始化失败，降级到简单问答: {e}")
    
    async def execute(self, question: str) -> SkillResult:
        """
        回答问题
        
        Args:
            question: 问题
        
        Returns:
            回答结果
        """
        answer = ""
        extra_data = {"question": question}

        if self.rag_system:
            try:
                rag_answer = await self.rag_system.answer(question)
                if rag_answer.success and rag_answer.answer:
                    answer = rag_answer.answer
                    extra_data.update(
                        {
                            "confidence": rag_answer.confidence,
                            "sources": [s.source for s in rag_answer.sources if s.source],
                        }
                    )
                else:
                    self.logger.warning(
                        f"RAG 回答失败，降级到简单问答: {rag_answer.error or 'no answer'}"
                    )
            except Exception as e:
                self.logger.warning(f"RAG 调用异常，降级到简单问答: {e}")

        if not answer:
            answer = self._simple_answer(question)
        
        return SkillResult(
            success=True,
            output=answer,
            data=extra_data
        )

    def _bootstrap_knowledge(self):
        """初始化内置知识，确保 RAG 可直接工作"""
        seed_qa_pairs = {
            "什么是 Python？": "Python 是一门高级编程语言，由 Guido van Rossum 于 1991 年创建。",
            "什么是 Java？": "Java 是一门面向对象的编程语言，由 Sun Microsystems 于 1995 年发布。",
            "什么是机器学习？": "机器学习是人工智能的一个分支，使计算机能够从数据中学习。",
            "什么是 AI？": "AI（人工智能）是模拟人类智能的计算机系统。",
        }

        for q, a in seed_qa_pairs.items():
            self.rag_system.add_knowledge(question=q, answer=a, source="builtin")
    
    def _simple_answer(self, question: str) -> str:
        """简单回答"""
        question_lower = question.lower()
        
        # 知识库
        qa_pairs = {
            "python": "Python 是一门高级编程语言，由 Guido van Rossum 于 1991 年创建。",
            "java": "Java 是一门面向对象的编程语言，由 Sun Microsystems 于 1995 年发布。",
            "机器学习": "机器学习是人工智能的一个分支，使计算机能够从数据中学习。",
            "ai": "AI（人工智能）是模拟人类智能的计算机系统。"
        }
        
        # 匹配关键词
        for keyword, answer in qa_pairs.items():
            if keyword in question_lower:
                return f"关于「{keyword}」：{answer}"
        
        # 默认回答
        return f"关于「{question}」，我正在学习中，暂时无法给出准确答案。"
