# Docker Compose 部署指南

> 目标：把 TraderAnalysis 的「API 服务 + 前端展示」标准化为 Docker 三件套部署，
> 与现有的线上 systemd + nginx 部署（见本目录 `trader-api.service`）**并行共存**，
> 供本地 WSL/开发验证与未来容器化迁移使用。

## 1. 设计边界（先读这段，避免踩坑）

| 组件 | 容器里跑什么 | 不跑什么 |
|---|---|---|
| `backend` | FastAPI，`trader-analysis serve --host 0.0.0.0 --port 8000`，**只读**挂载 `data/indicators.db` | 行情采集（update/temperature/score/scan-signals）、futu SDK、OpenD |
| `frontend` | Vue 构建产物（`dist/`）由 nginx 托管，反代 `/api` `/v1` `/health` 到 backend | Vite dev server |
| 数据 | `data/` 与 `logs/` 通过 bind mount 与宿主机共享 | — |

**核心原则**：容器只负责「服务」，不负责「采集」。行情采集继续在宿主机
（Windows/WSL）跑，产出的 `indicators.db` 由 backend 容器**只读**读取。
这样彻底绕开了「Linux 容器如何接 Windows 版 OpenD」这个依赖地狱。

> ⚠️ futu SDK **不在** `requirements.txt` / `pyproject.toml` 里（它只在宿主机采集端需要），
> 所以 backend 镜像里**没有 futu**，`grid_trader`、晨星、K 线更新等采集功能
> **在容器内不可用**，这是预期行为，不是 bug。

## 2. 文件清单

| 文件 | 位置 | 说明 |
|---|---|---|
| `backend.Dockerfile` | `deploy/docker/`（后端仓库） | FastAPI 后端镜像 |
| `frontend.Dockerfile` | `deploy/docker/`（前端仓库 `F:\TraderAnalysisFrontend`） | Vue 多阶段构建镜像 |
| `nginx.conf` | `deploy/docker/`（前端仓库） | 前端静态托管 + 反代 |
| `docker-compose.yml` | `deploy/docker/`（后端仓库） | 三件套编排 |
| `.dockerignore` | 两个仓库根各一份 | 排除产物/密钥/大文件 |

> 前后端是两个**独立 Git 仓库**，所以 Docker 相关文件也分散在两处。
> compose 里的 `build.context` 用相对路径跨仓库引用前端目录。

## 3. 快速开始

### 3.1 前置

- 已装好 WSL + Docker（Docker Desktop 的 WSL2 backend，或 WSL 内原生 docker engine）
- 宿主机已有一份 `data/indicators.db`（跑过至少一次 `init` 或日更）

### 3.2 构建并启动

```bash
# 在 WSL 里，cd 到后端仓库根
cd /mnt/f/TraderAnalysis   # 或你的实际路径

docker compose -f deploy/docker/docker-compose.yml up -d --build
```

首次构建会拉取基础镜像 + 装依赖，约 3–5 分钟。

### 3.3 验证

```bash
# 查看容器状态（backend 应为 healthy）
docker compose -f deploy/docker/docker-compose.yml ps

# 浏览器访问前端
#   http://localhost:8080
# 直接探后端健康（backend 未对外暴露端口，需进入容器或用前端反代）
curl http://localhost:8080/health
```

### 3.4 停止

```bash
docker compose -f deploy/docker/docker-compose.yml down        # 停止并移除容器
docker compose -f deploy/docker/docker-compose.yml down -v     # 连 volume 一起删（慎用，会删数据卷）
```

## 4. 路径调整

compose 里的 `build.context` 用了相对路径，假定目录结构为：

```
F:\
├── TraderAnalysis\          # 后端仓库（compose 在这里 deploy/docker/）
└── TraderAnalysisFrontend\  # 前端仓库
```

如果你的两个仓库不在同级目录，改 `docker-compose.yml` 里 frontend 的
`context` 为绝对路径（Docker 支持）：

```yaml
  frontend:
    build:
      context: /mnt/f/TraderAnalysisFrontend
      dockerfile: deploy/docker/frontend.Dockerfile
```

## 4.5 国内环境加速（2026-12-06 实测必配）

直连 Docker Hub 和 PyPI 在国内会**极慢甚至超时**（实测 pypi.org 直连 52 KB/s，
scipy 35MB 要 18 分钟；阿里镜像 67 MB/s，1 分钟内完成）。两个 Dockerfile 已内置
国内源，但 Docker 拉基础镜像仍需配 registry mirror（`/etc/docker/daemon.json`）：

```json
{
  "registry-mirrors": [
    "https://docker.1panel.live",
    "https://docker.m.daocloud.io",
    "https://docker.1ms.run",
    "https://hub.rat.dev"
  ]
}
```

配完 `systemctl restart docker`。镜像内 pip 已设 `PIP_INDEX_URL` 阿里源、
npm 已设 npmmirror，无需再改。

## 5. 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 前端 502 | backend 未 healthy 或未就绪 | `depends_on: condition: service_healthy` 已保证顺序；等 `ps` 显示 healthy |
| 前端刷新子路由 404 | history 路由需 nginx 回退 | `nginx.conf` 已配 `try_files ... /index.html` |
| backend 读不到数据 | bind mount 路径错 | 确认 `../../data` 指向宿主真实 data 目录 |
| 容器内 `database is locked` | 宿主机采集进程正写 DB | 采集端（update）运行期间会锁库；等采集完成 |
| 想容器内跑采集 | 需要 futu + OpenD | 本方案不支持，见下节 |

## 6. 未来接 OpenD 的路径（暂不实施）

若要在纯 Linux 服务器上完整容器化（含采集），需要：

1. 在 backend 镜像补装 `futu-api`（`pip install futu-api`，Linux 版）
2. 单独起一个 OpenD 容器（富途官方 Linux 版 OpenD 镜像），或
   从 backend 容器访问宿主机 OpenD：`OPEND_HOST` 改 `host.docker.internal`
3. `config.py` 的 `OPEND_HOST` 目前是**常量**（不支持 env 覆盖），需先改成
   读环境变量（`os.environ.get("OPEND_HOST", "127.0.0.1")`）

这些属于「采集端容器化」的独立改造，不在当前「先不接 OpenD」范围内。

## 7. 与现有线上部署的关系

- 现有线上：systemd `trader-api.service` + nginx 反代（见 `trader-api.service`、
  `nginx-trader.conf`），**不受本 compose 影响**，两者可并存。
- 本 compose 是「本地/WSL 容器化验证 + 未来迁移」的标准化模板，
  上线迁移需另行评估（如线上用 `docker compose` 还是保留 systemd）。
