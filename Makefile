.PHONY: help install test run clean docker-build docker-run docker-stop lint format

# 默认目标
help:
	@echo "AI Assistant - Makefile 命令"
	@echo ""
	@echo "使用: make [target]"
	@echo ""
	@echo "目标:"
	@echo "  help           显示此帮助信息"
	@echo "  install        安装依赖"
	@echo "  test           运行所有测试"
	@echo "  test-cov       运行测试并生成覆盖率报告"
	@echo "  run            启动开发服务器"
	@echo "  run-prod       启动生产服务器"
	@echo "  clean          清理临时文件"
	@echo "  docker-build   构建 Docker 镜像"
	@echo "  docker-run     运行 Docker 容器"
	@echo "  docker-stop    停止 Docker 容器"
	@echo "  lint           代码检查"
	@echo "  format         代码格式化"
	@echo ""

# 安装依赖
install:
	@echo "📦 安装依赖..."
	python3 -m venv venv
	. venv/bin/activate && pip install -r requirements.txt
	@echo "✅ 依赖安装完成"

# 运行测试
test:
	@echo "🧪 运行测试..."
	. venv/bin/activate && pytest tests/ -v

# 运行测试（带覆盖率）
test-cov:
	@echo "🧪 运行测试（覆盖率）..."
	. venv/bin/activate && pytest --cov=src tests/ --cov-report=html
	@echo "✅ 覆盖率报告: htmlcov/index.html"

# 启动开发服务器
run:
	@echo "🚀 启动开发服务器..."
	. venv/bin/activate && uvicorn src.api.routes:app --reload --host 0.0.0.0 --port 8000

# 启动生产服务器
run-prod:
	@echo "🚀 启动生产服务器..."
	. venv/bin/activate && gunicorn src.api.routes:app \
		--workers 4 \
		--worker-class uvicorn.workers.UvicornWorker \
		--bind 0.0.0.0:8000 \
		--access-logfile logs/access.log \
		--error-logfile logs/error.log

# 清理临时文件
clean:
	@echo "🧹 清理临时文件..."
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name "htmlcov" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name ".coverage" -delete
	@echo "✅ 清理完成"

# Docker 构建
docker-build:
	@echo "🐳 构建 Docker 镜像..."
	docker build -t ai-assistant:latest .
	@echo "✅ 镜像构建完成"

# Docker 运行
docker-run:
	@echo "🐳 运行 Docker 容器..."
	docker run -d \
		--name ai-assistant \
		-p 8000:8000 \
		-e API_KEY=${API_KEY} \
		-v /var/run/docker.sock:/var/run/docker.sock \
		ai-assistant:latest
	@echo "✅ 容器已启动"
	@echo "📍 访问: http://localhost:8000"
	@echo "📖 文档: http://localhost:8000/docs"

# Docker 停止
docker-stop:
	@echo "🐳 停止 Docker 容器..."
	docker stop ai-assistant
	docker rm ai-assistant
	@echo "✅ 容器已停止"

# Docker Compose 启动
docker-up:
	@echo "🐳 启动 Docker Compose..."
	docker-compose up -d
	@echo "✅ 服务已启动"
	@echo "📍 访问: http://localhost:8000"

# Docker Compose 停止
docker-down:
	@echo "🐳 停止 Docker Compose..."
	docker-compose down
	@echo "✅ 服务已停止"

# 代码检查（需要安装 flake8）
lint:
	@echo "🔍 代码检查..."
	. venv/bin/activate && flake8 src/ tests/ --max-line-length=88 --ignore=E203,W503
	@echo "✅ 代码检查通过"

# 代码格式化（需要安装 black）
format:
	@echo "✨ 代码格式化..."
	. venv/bin/activate && black src/ tests/
	@echo "✅ 代码格式化完成"

# 查看日志
logs:
	@echo "📋 查看日志..."
	tail -f logs/app.log

# 查看状态
status:
	@echo "📊 服务状态..."
	@curl -s http://localhost:8000/health | python3 -m json.tool || echo "❌ 服务未运行"
