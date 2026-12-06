# Implementation Plan: Docker Compose 标准部署

**Feature**: [spec.md](./spec.md)
**Created**: 2026-12-07
**Status**: Implemented & Verified（事后补记，见 spec.md Status）

---

## Constitution Check

| 原则 | 判定 | 说明 |
|---|---|---|
| I. 两套信号体系不可合并 | ✅ 不冲突 | 纯部署改造，不触碰 `total_score` / `livermore_signal_log` 任何计算逻辑 |
| II. 口径是事实，不是可调参数 | ✅ 不冲突 | 不改温度口径、不改仓位映射、不改评分因子；容器只读挂载现有 DB |
| III. 术语精确 | ✅ 适用 | 文档统一用「采集 / 服务」「容器 / 宿主机」「镜像 / compose」，不混称 |
| IV. 单一真相源，派生物不入库 | ✅ 强化 | 新增 `.dockerignore` 挡住 `data/*.db`、`.env`、`.venv`、`logs` 进镜像；DB 仍由宿主机采集端产出，容器不复制副本 |
| V. 文档与代码同时为真 | ✅ 满足 | `docs/guides/ops/docker-compose.md` 与两份 Dockerfile + compose 实测一致；`docs/guides/ops/README.md` 需补指向 |
| VI. 规范先行 | ⚠️ 时序未满足 | 实现先于 spec 落地（本次会话已向用户说明并补记）；spec 内容以实测通过为准 |
| §二 安全与数据边界 | ✅ 满足 | 镜像不含 `.env`/DB/账户；spec 不写 acc_id、资产、仓位意图；无示例数据需虚构 |
| §三 质量门 | ✅ 满足 | 实测两容器 healthy + 端到端反代通过；未引入需 pytest 覆盖的代码路径（纯配置/部署文件） |

**违规项说明**：仅 VI 的「spec 先于实现」时序未满足，属事后补记；无内容层面的违规。
其余原则全部不冲突或满足。

---

## 技术方案

### 1. 总体架构

```
宿主机（Windows/WSL）                 Docker 网络
┌─────────────────────┐              ┌──────────────────────────────┐
│ 行情采集             │   写 SQLite   │  backend (FastAPI, 8000)      │
│ update/temperature   │ ──────────► │  只读挂载 data/indicators.db  │
│ score/scan-signals   │   bind mount │  不装 futu，不接 OpenD         │
└─────────────────────┘              │        ▲ 内部网络               │
                                     │        │ 反代 /api /v1 /health │
                                     │  frontend (nginx, 80)          │
                                     │  托管 Vue dist，8080→80 对外   │
                                     └──────────────────────────────┘
```

核心决策：**采集与服务分离**。容器只承担「读数据 + 供 API + 供前端」，行情采集留在宿主机，
通过 bind mount 共享 SQLite。这规避了「Linux 容器接 Windows 版 OpenD」的依赖地狱。

### 2. 文件清单（已落地）

| 文件 | 仓库 | 职责 |
|---|---|---|
| `deploy/docker/backend.Dockerfile` | TraderAnalysis | python:3.11-slim 跑 serve，`PIP_INDEX_URL` 阿里源 |
| `deploy/docker/docker-compose.yml` | TraderAnalysis | backend + frontend 编排，bind mount data/logs |
| `.dockerignore` | TraderAnalysis | 排除 DB/密钥/.venv/日志 |
| `docs/guides/ops/docker-compose.md` | TraderAnalysis | 部署指南（含国内加速小节） |
| `deploy/docker/frontend.Dockerfile` | TraderAnalysisFrontend | node:20-alpine → nginx:alpine，npm 走 npmmirror |
| `deploy/docker/nginx.conf` | TraderAnalysisFrontend | 反代 + Vue history 路由回退 |
| `.dockerignore` | TraderAnalysisFrontend | 排除 node_modules/dist/.env |

### 3. 关键实现点

1. **backend 镜像**：`python:3.11-slim`，`pip install -e .` 让 `trader-analysis` CLI 可用；
   `TA_DB_PATH=/app/data/indicators.db`、`TA_LOG_DIR=/app/logs` 指向挂载点；`EXPOSE 8000`。
   不装 futu，采集命令在容器内不可用是预期。
2. **frontend 镜像**：多阶段构建，`node:20-alpine` 跑 `npm run build` → `nginx:alpine` 托管 `dist/`；
   nginx 反代 `/api` `/v1` `/health` 到 `backend:8000`（compose 内部 DNS），
   `try_files ... /index.html` 支持 Vue history 路由。
3. **编排**：`depends_on: condition: service_healthy` 保证前端等后端健康；后端只 `expose` 不 `ports`，
   浏览器统一走 8080；bind mount `../../data`、`../../logs`。
4. **国内加速**（实测必配）：Docker registry mirror（daemon.json）、pip 阿里源、npm npmmirror。

### 4. 风险与对策

| 风险 | 对策 |
|---|---|
| 直连 Docker Hub / PyPI 超时 | daemon.json 配 4 个 mirror + Dockerfile 内置国内 pip/npm 源 |
| 采集端写 DB 时容器读锁库 | 采集仍在宿主机、容器只读；遇锁等采集完成（文档已注明） |
| 前后端独立仓库跨目录引用 | compose 用相对路径 `../../../TraderAnalysisFrontend`，路径可改绝对路径 |
| history 路由刷新 404 | nginx `try_files` 回退 index.html |

### 5. 验证结果（2026-12-07 实测）

- `docker compose config` 校验通过，路径全部正确解析。
- backend 构建 1m6s、frontend 构建 51s（国内源生效）。
- 两容器 `healthy`；端到端：前端静态页 OK、`/health`→`{"status":"ok"}`、
  `/api/market-temperature`→返回 `2026-12-04` 数据。
- Windows 侧 `http://localhost:8080/health` 返回 HTTP 200（WSL2 端口转发正常）。
