"""
问答系统测试
"""

import pytest
from src.qa.rag import RAGSystem, Answer, SearchResult, VectorStore


class TestSearchResult:
    """搜索结果测试"""

    def test_create(self):
        """测试创建"""
        result = SearchResult(
            content="测试内容",
            score=0.9,
            metadata={"source": "test"}
        )
        assert result.content == "测试内容"
        assert result.score == 0.9


class TestAnswer:
    """回答结果测试"""

    def test_create_success(self):
        """测试成功回答"""
        answer = Answer(
            question="测试问题",
            answer="测试答案",
            sources=[],
            confidence=0.8
        )
        assert answer.success == True
        assert answer.confidence == 0.8

    def test_create_failure(self):
        """测试失败回答"""
        answer = Answer(
            question="测试",
            answer="",
            sources=[],
            confidence=0.0,
            success=False,
            error="测试错误"
        )
        assert answer.success == False
        assert answer.error == "测试错误"


class TestVectorStore:
    """向量存储测试"""

    def test_init(self):
        """测试初始化"""
        store = VectorStore("test")
        assert store.collection_name == "test"
        assert store.count() == 0

    def test_add(self):
        """测试添加文档"""
        store = VectorStore("test")
        store.add(
            documents=["文档1", "文档2"],
            metadatas=[{"a": 1}, {"b": 2}]
        )
        assert store.count() == 2

    def test_search(self):
        """测试搜索"""
        store = VectorStore("test")
        store.add(documents=["Python 是一门编程语言", "JavaScript 也是编程语言"])

        results = store.search("Python 编程", n_results=2)
        assert len(results) > 0
        assert results[0].score > 0

    def test_search_empty(self):
        """测试空搜索"""
        store = VectorStore("test")
        results = store.search("测试", n_results=5)
        assert len(results) == 0

    def test_clear(self):
        """测试清空"""
        store = VectorStore("test")
        store.add(documents=["测试"])
        store.clear()
        assert store.count() == 0


class TestRAGSystem:
    """RAG 系统测试"""

    @pytest.fixture
    def rag(self):
        """创建 RAG 实例"""
        return RAGSystem("test_collection")

    def test_init(self, rag):
        """测试初始化"""
        assert rag.collection_name == "test_collection"
        assert rag.vector_store is not None

    @pytest.mark.asyncio
    async def test_index_documents(self, rag):
        """测试索引文档"""
        count = await rag.index_documents(
            documents=["文档1", "文档2", "文档3"],
            metadatas=[{"source": "a"}, {"source": "b"}, {"source": "c"}]
        )
        assert count == 3

    @pytest.mark.asyncio
    async def test_search(self, rag):
        """测试搜索"""
        await rag.index_documents([
            "Python 是一门流行的编程语言",
            "JavaScript 用于 Web 开发",
            "Go 是 Google 开发的语言"
        ])

        results = await rag.search("Python 编程", n_results=2)
        assert len(results) > 0

    @pytest.mark.asyncio
    async def test_answer(self, rag):
        """测试回答"""
        await rag.index_documents([
            "AI 是人工智能的缩写",
            "机器学习是 AI 的一个分支"
        ])

        answer = await rag.answer("什么是 AI？")
        assert answer.success == True
        assert len(answer.answer) > 0

    @pytest.mark.asyncio
    async def test_answer_no_results(self, rag):
        """测试无结果回答"""
        answer = await rag.answer("这是一个完全不存在的问题 xyz123")
        # 空知识库时返回空结果
        assert answer.success == True

    @pytest.mark.asyncio
    async def test_add_knowledge(self, rag):
        """测试添加知识"""
        rag.add_knowledge(
            question="什么是 Python？",
            answer="Python 是一门编程语言"
        )

        results = await rag.search("Python", n_results=1)
        assert len(results) > 0

    @pytest.mark.asyncio
    async def test_get_stats(self, rag):
        """测试统计信息"""
        await rag.index_documents(["测试文档"])

        stats = rag.get_stats()
        assert "document_count" in stats
        assert stats["document_count"] == 1

    @pytest.mark.asyncio
    async def test_clear(self, rag):
        """测试清空"""
        await rag.index_documents(["测试"])
        rag.clear()

        stats = rag.get_stats()
        assert stats["document_count"] == 0

    def test_generate_simple(self, rag):
        """测试简单生成"""
        results = [
            SearchResult(content="测试内容", score=0.9, metadata={})
        ]
        answer = rag._generate_simple("测试问题", results)
        assert "测试内容" in answer

    def test_generate_simple_empty(self, rag):
        """测试空结果生成"""
        answer = rag._generate_simple("测试", [])
        assert "没有找到" in answer
