# Feature Specification: Docker Compose 标准部署

**Feature Branch**: `008-docker-compose-deploy`
**Created**: 2026-12-07
**Status**: Implemented & Verified（2026-12-07）— WSL2 内实测：backend + frontend 两容器 healthy，
端到端 `/health`、`/api/market-temperature` 反代通过；Windows 侧 `http://localhost:8080` 返回 200。
**Input**: User description: "我本地已经装好了 wsl 环境，目前希望装好 Docker，并为我们的 TraderAnalysis 项目的部署编成标准的 docker compose 部署。"

---

## 1. 问题陈述

TraderAnalysis 目前的运行形态是「Windows 本机手动起服务」：后端 `trader-analysis serve`（8000）
+ 前端 Vite dev server（5173），外加一行线上 systemd + nginx 部署。这套形态有三个痛点：

1. **环境不可复现**：新机器要重装 Python 依赖、futu 环境、前端 node_modules，步骤散落在记忆里，没有一键可跑的入口。
2. **服务/采集耦合**：行情采集（`update/temperature/score/scan-signals`）与 API 服务共用同一套本地环境，
   采集跑起来会锁 SQLite（`database is locked`），起停服务要手工杀进程树。
3. **缺标准化部署**：没有 Dockerfile 或 compose，无法「一次定义、到处运行」，与团队/CI 的容器化实践脱节。

目标：把「API 服务 + 前端展示」标准化为一套 Docker Compose 部署，让服务与采集解耦、
环境可复现、一键起停。

## 2. 用户故事

**US1 — 一键起停整套服务（P0）**
作为使用者，我要能用一条 `docker compose up -d` 启动「后端 API + 前端页面」，用一条
`docker compose down` 停掉，而不必记忆「先起后端再起前端、停的时候要杀进程树」的步骤。

**US2 — 采集与服务互不干扰（P0）**
作为使用者，我要在宿主机跑行情采集（会写 SQLite）的同时，让容器里的服务正常读数据，
两者不再因为共享同一份 Python 环境而互相锁库、互相打断。

**US3 — 环境可复现（P0）**
作为使用者，我要在任意装了 Docker 的机器上，只用仓库里的 Dockerfile + compose 文件，
就能构建出可运行的服务，不必手工重装依赖。

**US4 — 浏览器直接访问（P0）**
作为使用者，我要在浏览器打开一个固定地址（如 `http://localhost:8080`）就能看到前端页面，
且页面上的数据请求能正常打到后端。

## 3. 功能需求

**FR1 — 后端容器化**
后端（FastAPI）打包为独立镜像，运行 `trader-analysis serve`，监听 8000 端口。
镜像内包含运行 API 所需的全部 Python 依赖，可独立启动并响应 `/health`。

**FR2 — 前端容器化**
前端（Vue）构建产物由静态服务器托管，并将 `/api`、`/v1`、`/health` 请求转发到后端容器。

**FR3 — 数据通过挂载共享**
SQLite 数据库文件与日志目录通过宿主机目录挂载进后端容器，容器内的服务能读到宿主机
采集端写入的最新数据，无需在容器与宿主机之间做文件拷贝。

**FR4 — 服务不依赖行情采集环境**
后端容器**不包含** futu SDK、不依赖 OpenD 网关；行情采集仍在宿主机运行。容器只承担
「读数据 + 供 API」的职责，采集命令在容器内不可用是预期行为。

**FR5 — 一键编排**
提供一个 compose 文件，编排后端、前端两个服务，定义它们的构建方式、端口映射、
依赖顺序（前端等后端健康后再启动）与重启策略。

**FR6 — 构建上下文隔离**
构建过程不把运行产物（数据库、日志、密钥、`.env`、虚拟环境、node_modules）打进镜像。

## 4. 成功标准

- **SC1**：在装有 Docker 的干净环境，执行 `docker compose up -d --build` 后，
  两个服务在 5 分钟内进入健康状态。
- **SC2**：浏览器访问 `http://localhost:8080` 能加载前端页面，页面的 `/health` 请求返回
  `{"status":"ok"}`，`/api/market-temperature` 返回最新数据日期。
- **SC3**：宿主机正在跑行情采集（写入 SQLite）时，容器内的 API 服务仍能正常读取并响应，
  不因锁库中断。
- **SC4**：构建出的镜像不包含数据库文件、`.env` 内容或任何账户/密钥信息（可审计）。

## 5. 范围（非目标）

- **不含**行情采集容器化：`update/temperature/score/scan-signals` 仍由宿主机运行，
  未来是否把采集也搬进容器（需接 Linux 版 OpenD）不在本次范围。
- **不含**替换线上 systemd + nginx 部署：本 compose 是「本地/开发/迁移」的标准化模板，
  与现有线上部署并存。
- **不含** futu SDK / OpenD 的容器化接入。
- **不含**数据迁移或表结构改动。

## 6. 假设

- 前后端是两个独立 Git 仓库，Docker 文件分散在两处，compose 用相对路径跨仓库引用前端构建上下文。
- 部署目标是「本地 WSL/开发验证」，暂不承担生产上线。
- 宿主机已有一份可用的 `data/indicators.db`（跑过至少一次 `init` 或日更）。

## 7. 关键实体

| 实体 | 说明 |
|---|---|
| backend 镜像 | FastAPI 服务，读挂载的 SQLite，暴露 8000 |
| frontend 镜像 | nginx 托管 Vue 产物，反代到 backend，暴露 80 |
| 数据卷 | 宿主机 `data/`、`logs/` 目录，bind mount 进 backend |
| 网络 | 后端与前端之间的内部网络，后端不直接对外暴露 |
