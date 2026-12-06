# TraderAnalysis 后端镜像
#
# 职责边界（重要）：
#   - 本容器只负责「API 服务 + 前端数据供给」，只读挂载 SQLite（data/indicators.db）
#   - 行情采集（update / temperature / score / scan-signals）仍在宿主机（Windows/WSL）
#     运行，产出的 indicators.db 通过 bind mount 共享给本容器
#   - 因此本镜像**不安装 futu SDK、不依赖 OpenD**，规避了 Linux 容器接 Windows OpenD 的依赖地狱
#
# 构建：docker build -t trader-analysis-backend -f deploy/docker/backend.Dockerfile .
# 运行：docker compose -f deploy/docker/docker-compose.yml up -d

FROM python:3.11-slim

# 时区（日志/市场时钟相关）
# PIP_INDEX_URL 指向国内镜像，规避直连 PyPI 的龟速（实测阿里 67MB/s vs 直连 52KB/s）
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ \
    TZ=Asia/Shanghai

WORKDIR /app

# 先装依赖（利用 Docker 层缓存；requirements.txt 变动才重建这层）
COPY requirements.txt ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && pip install --no-cache-dir -r requirements.txt \
    && rm -rf /var/lib/apt/lists/*

# 拷贝源码（含 src/ 包）
COPY src/ ./src/
COPY pyproject.toml README.md ./

# 以可编辑方式安装，让 `trader-analysis` CLI 可用
RUN pip install --no-cache-dir -e .

# 持久化目录（data 由 compose 挂载；logs 可选挂载）
RUN mkdir -p /app/data /app/logs

# 数据目录默认指向挂载点
ENV TA_DB_PATH=/app/data/indicators.db \
    TA_LOG_DIR=/app/logs

EXPOSE 8000

# 健康检查（API 自带 /health）
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3).status==200 else 1)"

CMD ["trader-analysis", "serve", "--host", "0.0.0.0", "--port", "8000"]
