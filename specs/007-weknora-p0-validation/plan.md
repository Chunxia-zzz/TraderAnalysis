# Implementation Plan: WeKnora P0 验证接入

**Branch**: `007-weknora-p0-validation` | **Date**: 2026-11-27 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/007-weknora-p0-validation/spec.md`

## Summary

P0 只做一件事：**在本机把 WeKnora 跑起来，手动上传 TraderAnalysis 的几篇 docs，验证「静态知识接入 WeKnora 语义检索」这条路走不走得通**。不写业务代码、不做证据锚定、不做增量同步、不对外暴露 MCP。

本机环境实测：Windows 11 专业版（Build 26300）、Hyper-V 已启用（HypervisorPresent=True）、无 Docker、无 Go、无 Ollama、有 Python 3.13 + Node 22。

**部署方式（2026-11-27 变更）**：用户远程操作、不在电脑前，Docker Desktop 路线（需 BIOS 设置 + 管理员权限 + 重启）不可行，**改为 Go 源码编译 Lite 版本**（`EDITION=lite`，单进程 + SQLite + 内存队列，零 Docker）。编译环境已就绪：Go 1.26.5（zip 免安装）+ MinGW gcc 16.2.0（winget 用户级）+ Node 22。

关键依赖已确认：
- Lite 编译**必须 CGO**（`CGO_ENABLED=1`，依赖 `mattn/go-sqlite3`）→ 需 MinGW gcc，已装
- `-tags "sqlite_fts5"` → SQLite FTS5 全文检索
- Lite **不内置模型**，问答环节仍需连 LLM（本机 Ollama 或远程 API）→ 用户确认用**远程 OpenAI 兼容 API**

## Technical Context

**Language/Version**: WeKnora 后端为 Go（本机编译需 Go 1.26.5 + CGO/MinGW gcc），前端 Vue（Node 22）

**Primary Dependencies**: Go 1.26.5、MinGW-w64 gcc（CGO，mattn/go-sqlite3）、Node 22、远程 OpenAI 兼容 API（对话模型 + embedding 模型）

**Storage**: WeKnora Lite 用 SQLite（`DB_DRIVER=sqlite` + FTS5 + sqlite-vec），本地文件存储；本仓库 docs/ 作为上传数据源（只读，不改动）

**Testing**: 手动验证（Web UI 上传 + 语义问答），无自动化测试；本仓库 `pytest` 不涉及

**Target Platform**: 本机 Windows 11，Go Lite 单二进制，监听 localhost:8080

**Project Type**: 环境部署 + 验证（非代码功能开发）

**Performance Goals**: N/A（P0 不涉及性能指标）

**Constraints**: 敏感信息红线——上传的 docs 不得含账户信息/持仓/acc_id/token；`docs/guides/reports-index.md` 排除

**Scale/Scope**: 1 个知识库、3-5 篇文档、2 个口径验证问题

## Constitution Check

*GATE: 逐条对照 `.specify/memory/constitution.md`，每条一行。*

| 原则 | 结论 | 说明 |
|---|---|---|
| I. 两套信号体系不可合并 | ✅ 不适用 | P0 只做环境部署，不碰评分/信号代码 |
| II. 口径是事实，不是可调参数 | ✅ 不适用 | 不改口径；反而要把「高分=恐慌」等口径作为验证问题，确保检索能正确召回 |
| III. 术语精确，混称即缺陷 | ✅ 不适用 | 不改代码/文案；上传文档保持原样 |
| IV. 单一真相源，派生物不入库 | ✅ 遵守 | WeKnora 部署产物（数据卷、镜像）不落入本仓库；部署文档归入 `docs/proposals/` 或 `docs/guides/` |
| V. 文档与代码必须同时为真 | ✅ 遵守 | P0 产出部署文档必须与「实际跑通的结果」一致，验证结果如实记录 |
| VI. 规范先行 | ✅ 遵守 | 本 plan + spec 先于任何实现动作 |
| 安全红线（不入库） | ⚠️ 重点遵守 | 上传 docs 前必须人工核对不含 acc_id/持仓/token；`reports-index.md` 明确排除；部署文档中的 token/密钥用占位符 |

**结论：无原则违反。** 唯一需要额外警惕的是「安全红线」，在任务清单里设独立检查步骤。

## Project Structure

### Documentation (this feature)

```text
specs/007-weknora-p0-validation/
├── spec.md                  # 需求规范（已完成）
├── plan.md                  # 本文件
├── checklists/
│   └── requirements.md      # 质量检查清单（已完成）
└── tasks.md                 # 任务清单（下一步 /speckit-tasks 生成）

docs/proposals/
└── weknora-integration.md   # 已有：整体技术方案（P0 需求输入）

docs/guides/
└── weknora-p0-deploy.md     # P0 产出：可复现的部署与验证文档（含踩坑记录）
```

### 部署产物（不入本仓库）

- Docker Desktop、WeKnora 镜像、数据卷：落在 Docker 环境内，**不进入 TraderAnalysis 仓库**
- WeKnora 的 `.env`（含 JWT_SECRET 等）：本地文件，**不入库**

**Structure Decision**: P0 不新增本仓库源码，唯一入库产出是 `docs/guides/weknora-p0-deploy.md`（部署/验证文档）与 spec/plan/tasks 三份规范文件。WeKnora 本体及数据全部在 Docker 内，与本仓库隔离。

## 实施步骤（Phase 划分）

### Phase 0 — 编译环境准备（gate，阻塞性前置）

| 步骤 | 动作 | 验证标准 | 状态 |
|---|---|---|---|
| 0.1 | 下载 Go 1.26.5 zip 免安装版，解压到用户目录 | `go version` 有输出 | ✅ 完成 |
| 0.2 | 安装 MinGW-w64 gcc（winget 用户级） | `gcc --version` 有输出 | ✅ 完成 |
| 0.3 | 配置 GOPROXY（goproxy.cn）+ GOSUMDB=off | `go env GOPROXY` 正确 | ✅ 完成 |
| 0.4 | CGO 冒烟测试 | 编译运行 C 代码输出 ok | ✅ 完成 |
| 0.5 | 克隆 WeKnora 仓库 + 准备 .env / .env.lite | 密钥已注入 | ✅ 完成 |
| 0.6 | 确认远程 API key 可用（对话 + embedding） | key 有效 | ⏳ 待用户提供 |

**Gate 判定**：0.1-0.5 已通过；0.6 的远程 API key 待用户提供（不影响编译，只影响最终问答验证）。

### Phase 1 — 编译并启动 WeKnora Lite

| 步骤 | 动作 | 验证标准 | 状态 |
|---|---|---|---|
| 1.1 | 前端构建：`cd frontend && npm ci && npm run build`，产物拷到 `web/` | `web/index.html` 生成 | ⏳ 进行中（后台） |
| 1.2 | Go 依赖下载 `go mod download` | 依赖拉齐 | ⏳ 进行中（后台） |
| 1.3 | 编译 Lite：`EDITION=lite CGO_ENABLED=1 go build -tags "sqlite_fts5" -o WeKnora-lite ./cmd/server` | 生成 `WeKnora-lite` 二进制 | ⏳ 待 1.2 完成 |
| 1.4 | 启动：`set -a && . ./.env.lite && set +a && ./WeKnora-lite` | 监听 8080，`/health` 返回 ok | ⏳ 待 1.3 |
| 1.5 | 访问 Web UI 注册账号登录 | 进入工作空间 | ⏳ 待 1.4 |

### Phase 2 — 上传 docs 建库验证

| 步骤 | 动作 | 验证标准 |
|---|---|---|
| 2.1 | 建知识库「交易系统知识」 | 知识库创建成功 |
| 2.2 | 从 docs/ 挑选 3-5 篇代表性文档（含 market-temperature.md、scoring 相关）上传 | 文档解析状态 completed |
| 2.3 | 检查分块结果 | 文档被切成可检索段落 |

### Phase 3 — 语义检索验证（P0 核心判据）

| 步骤 | 动作 | 验证标准 |
|---|---|---|
| 3.1 | 提问「温度分数为什么越高越恐慌越该加仓」 | 命中正确口径 + 给出出处 |
| 3.2 | 提问「评分系统由哪几个因子构成」 | 正确列出 6 因子 + 可溯源 |
| 3.3 | 记录验证结论（命中/未命中/踩坑） | 结论写入部署文档 |

### Phase 4 — 沉淀文档

| 步骤 | 动作 | 验证标准 |
|---|---|---|
| 4.1 | 写 `docs/guides/weknora-p0-deploy.md`（部署步骤 + 验证结论 + 踩坑） | 他人照做能复现 |
| 4.2 | 更新 CHANGELOG 记一行 | 符合 V 原则 |

## 关键决策记录

1. **部署方式（最终）**：本机 Go 源码编译 Lite 版本（`EDITION=lite`）。变更原因：用户远程操作，Docker Desktop 需管理员+重启不可行。备选（已放弃）：Docker Desktop、Linux 服务器部署。
2. **模型来源**：远程 OpenAI 兼容 API（DeepSeek 等），需 api_key。本机 Ollama 因资源未知 + 需单独安装未采用。
3. **MCP 能力延后**：P0 只验证检索问答，MCP 端点验证留到 P4。**注意：Lite 模式是否支持 MCP Server 端点需在 P4 前单独验证**（Lite 用 SQLite + 内存队列，MCP 的限流依赖 Redis，可能受限）。
4. **编译环境**：Go 1.26.5（zip 免安装）+ MinGW gcc 16.2.0（winget）+ 国内 GOPROXY。详见 WeKnora/BUILD_ENV.md。
