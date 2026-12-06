# Tasks: Docker Compose 标准部署

**Feature**: [spec.md](./spec.md)
**Created**: 2026-12-07
**Status**: 全部完成（事后补记，实现先于本清单落地）

---

## 已完成任务

- [x] **T1** 编写后端 Dockerfile（`deploy/docker/backend.Dockerfile`）：python:3.11-slim、pip 阿里源、`serve --host 0.0.0.0`、healthcheck
- [x] **T2** 编写前端 Dockerfile（`deploy/docker/frontend.Dockerfile`，前端仓库）：node:20-alpine → nginx:alpine、npm npmmirror
- [x] **T3** 编写 nginx 配置（`deploy/docker/nginx.conf`）：反代 /api /v1 /health + history 路由回退
- [x] **T4** 编写 compose（`deploy/docker/docker-compose.yml`）：backend + frontend、bind mount、healthcheck 依赖
- [x] **T5** 编写 .dockerignore（两个仓库各一份）：排除 DB/密钥/.venv/日志/node_modules
- [x] **T6** 编写部署文档（`docs/guides/ops/docker-compose.md`）：设计边界、快速开始、国内加速、FAQ
- [x] **T7** WSL 内安装 Docker（29.10.1 + Compose v5.8.1），配置 registry mirror
- [x] **T8** 构建两镜像并启动 compose，端到端验证（/health + /api 反代 + Windows 侧 8080）
- [x] **T9** 两个仓库按规范提交并 push origin

## 验证记录

见 [plan.md](./plan.md) §5「验证结果」，端到端 3 项全过。
