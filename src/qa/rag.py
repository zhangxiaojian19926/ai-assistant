"""
RAG 检索增强生成系统
"""

from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import logging
import os
import json
import asyncio

from src.errors import ErrorCode

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """搜索结果"""
    content: str
    score: float
    metadata: Dict[str, Any]
    source: Optional[str] = None


@dataclass
class Answer:
    """回答结果"""
    question: str
    answer: str
    sources: List[SearchResult]
    confidence: float
    success: bool = True
    error: Optional[str] = None


class VectorStore:
    """向量存储（简化实现）"""

    def __init__(self, collection_name: str = "default"):
        self.collection_name = collection_name
        self.documents: List[Dict[str, Any]] = []

    def add(self, documents: List[str], metadatas: List[Dict] = None, ids: List[str] = None):
        """添加文档"""
        for i, doc in enumerate(documents):
            self.documents.append({
                "id": ids[i] if ids else f"doc_{i}",
                "content": doc,
                "metadata": metadatas[i] if metadatas else {}
            })

    def search(self, query: str, n_results: int = 5) -> List[SearchResult]:
        """搜索（简化：关键词匹配）"""
        results = []
        query_words = set(query.lower().split())

        for doc in self.documents:
            content_words = set(doc["content"].lower().split())
            overlap = len(query_words & content_words)
            if overlap > 0:
                score = overlap / max(len(query_words), 1)
                results.append(SearchResult(
                    content=doc["content"],
                    score=score,
                    metadata=doc["metadata"],
                    source=doc["metadata"].get("source")
                ))

        # 按分数排序
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:n_results]

    def count(self) -> int:
        """文档数量"""
        return len(self.documents)

    def clear(self):
        """清空"""
        self.documents = []


class RAGSystem:
    """
    检索增强生成系统

    职责：
    - 文档索引
    - 语义检索
    - 答案生成
    """

    def __init__(self, collection_name: str = "ai_assistant"):
        """
        初始化 RAG 系统

        Args:
            collection_name: 集合名称
        """
        self.collection_name = collection_name
        self.vector_store = VectorStore(collection_name)
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.api_base = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")

        # 知识库
        self.knowledge_base: List[Dict[str, str]] = []

        logger.info(f"RAG 系统初始化: collection={collection_name}")

    async def index_documents(
        self,
        documents: List[str],
        metadatas: List[Dict[str, Any]] = None,
        ids: List[str] = None
    ) -> int:
        """
        索引文档

        Args:
            documents: 文档列表
            metadatas: 元数据列表
            ids: ID 列表

        Returns:
            索引的文档数量
        """
        try:
            self.vector_store.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )

            # 同时存储到知识库
            for i, doc in enumerate(documents):
                self.knowledge_base.append({
                    "content": doc,
                    "metadata": metadatas[i] if metadatas else {}
                })

            logger.info(f"索引文档: {len(documents)} 篇")
            return len(documents)

        except Exception as e:
            logger.error(f"索引失败: {e}")
            return 0

    async def index_file(self, file_path: str) -> bool:
        """
        索引文件

        Args:
            file_path: 文件路径

        Returns:
            是否成功
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            await self.index_documents(
                documents=[content],
                metadatas=[{"source": file_path}]
            )

            return True

        except Exception as e:
            logger.error(f"索引文件失败: {file_path}, {e}")
            return False

    async def search(
        self,
        query: str,
        n_results: int = 5,
        min_score: float = 0.0
    ) -> List[SearchResult]:
        """
        搜索相关文档

        Args:
            query: 查询文本
            n_results: 返回数量
            min_score: 最小分数

        Returns:
            搜索结果列表
        """
        results = self.vector_store.search(query, n_results)

        # 过滤低分结果
        if min_score > 0:
            results = [r for r in results if r.score >= min_score]

        return results

    async def answer(
        self,
        question: str,
        n_sources: int = 3,
        include_sources: bool = True
    ) -> Answer:
        """
        回答问题

        Args:
            question: 问题
            n_sources: 引用来源数量
            include_sources: 是否包含来源

        Returns:
            回答结果
        """
        try:
            # 1. 检索相关文档
            search_results = await self.search(question, n_results=n_sources)

            if not search_results:
                return Answer(
                    question=question,
                    answer="抱歉，我没有找到相关的信息来回答这个问题。",
                    sources=[],
                    confidence=0.0
                )

            # 2. 构建上下文
            context = "\n\n".join([
                f"[来源 {i+1}]\n{r.content}"
                for i, r in enumerate(search_results)
            ])

            # 3. 生成答案
            if self.api_key:
                answer_text = await self._generate_with_ai(question, context)
            else:
                answer_text = self._generate_simple(question, search_results)

            # 4. 计算置信度
            confidence = sum(r.score for r in search_results) / len(search_results)

            return Answer(
                question=question,
                answer=answer_text,
                sources=search_results if include_sources else [],
                confidence=confidence
            )

        except Exception as e:
            logger.error(f"回答失败: {e}")
            return Answer(
                question=question,
                answer="",
                sources=[],
                confidence=0.0,
                success=False,
                error=str(e)
            )

    async def _generate_with_ai(self, question: str, context: str) -> str:
        """使用 AI 生成答案"""
        import aiohttp

        prompt = f"""基于以下上下文回答问题。如果上下文中没有相关信息，请说明。

上下文：
{context}

问题：{question}

答案："""

        try:
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    f"{self.api_base}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "gpt-3.5-turbo",
                        "messages": [
                            {"role": "system", "content": "你是一个专业的问答助手，基于提供的上下文回答问题。"},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.5
                    }
                ) as response:
                    result = await response.json()
                    return result["choices"][0]["message"]["content"]

        except asyncio.TimeoutError:
            logger.warning(
                "RAG AI 请求超时: timeout=15s, error_code=%s",
                ErrorCode.AI_API_TIMEOUT.value,
            )
            return f"基于检索到的内容，相关度最高的信息是：{context[:200]}..."
        except Exception as e:
            logger.error(f"AI 生成失败: {e}")
            return f"基于检索到的内容，相关度最高的信息是：{context[:200]}..."

    def _generate_simple(self, question: str, results: List[SearchResult]) -> str:
        """简单生成（无 AI 时）"""
        if not results:
            return "没有找到相关信息。"

        best = results[0]
        return f"根据相关文档，最相关的信息是：\n\n{best.content[:500]}..."

    def add_knowledge(self, question: str, answer: str, source: str = None):
        """
        添加知识

        Args:
            question: 问题
            answer: 答案
            source: 来源
        """
        doc = f"问题: {question}\n答案: {answer}"
        metadata = {"type": "qa", "source": source or "manual"}

        self.vector_store.add(
            documents=[doc],
            metadatas=[metadata]
        )

        logger.info(f"添加知识: {question[:50]}...")

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "collection": self.collection_name,
            "document_count": self.vector_store.count(),
            "knowledge_base_size": len(self.knowledge_base)
        }

    def clear(self):
        """清空知识库"""
        self.vector_store.clear()
        self.knowledge_base = []
        logger.info("知识库已清空")
