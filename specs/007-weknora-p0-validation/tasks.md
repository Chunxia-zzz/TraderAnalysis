# Tasks: WeKnora P0 验证接入

**Input**: Design documents from `/specs/007-weknora-p0-validation/`
**Prerequisites**: plan.md ✅, spec.md ✅

**说明**: P0 是环境部署 + 验证，非代码功能开发。任务中标注 `[手动]` 的步骤需要用户在本机操作系统层面操作（BIOS 设置、安装软件），AI 无法在沙箱内代劳；其余步骤 AI 可辅助执行。

> ⚠️ **勘误（2026-12-13）**：本 tasks 是「Docker Desktop + Hyper-V」草案。实际落地时因本机 Docker Desktop 不可用，改走 **WSL Docker + 本地 Ollama**。对应差异：部署后端 = WSL Docker（非 Docker Desktop）；app 端口 = **8090**（非 8080）；对话模型 = **qwen2.5:3b**（非 qwen3:8b）；embedding = **nomic-embed-text**（非 bge-m3）；知识库名 = **TraderAnalysis知识库**（非「交易系统知识」）；沉淀文档 = **docs/guides/weknora-env-startup.md**（非 weknora-p0-deploy.md）。真实落地过程见 `docs/proposals/weknora-p0-validation-report.md`。

---

## Phase 0: Docker 环境验证（gate，阻塞性前置）

**Purpose**: 确认本机能否跑起 Docker Desktop 的 Hyper-V 后端，这是 P0 的物理前提

- [ ] T001 [手动] 确认 BIOS 固件虚拟化（VT-x）已开启；若 `VirtualizationFirmwareEnabled=False` 需重启进 BIOS 开启
- [ ] T002 [手动] 安装 Docker Desktop（Windows 版，Hyper-V 后端）
- [ ] T003 启动 Docker Desktop，执行 `docker info` 确认引擎运行（验证 `ServerVersion` 有返回）
- [ ] T004 决策模型来源：本机装 Ollama（离线）或准备 OpenAI 兼容 API key（DeepSeek 等）

**Gate**: T001-T003 任一失败 → 阻塞，回到备选方案（Linux 服务器 / 源码编译 Lite），需用户重新拍板。

---

## Phase 1: 部署 WeKnora

**Purpose**: 用 Docker Compose 拉起 WeKnora 全栈服务

- [ ] T005 下载 WeKnora 官方仓库（`git clone` 或下载 release 压缩包），解压到本机英文无空格路径
- [ ] T006 准备 `.env`：生成 `SYSTEM_AES_KEY`（`openssl rand -hex 16`）与 `JWT_SECRET`，其余按默认
- [ ] T007 执行 `docker compose up -d` 启动 app / frontend / postgres / redis / docreader
- [ ] T008 执行 `docker compose ps` 确认各服务 healthy，`curl http://localhost:8080/health` 返回 ok
- [ ] T009 访问 Web UI 注册账号并登录，进入工作空间

---

## Phase 2: 配置模型（US1 依赖）

**Purpose**: 配置对话模型 + embedding 模型，问答链路才能跑通

- [ ] T010 [手动/辅助] 准备对话模型（Ollama 拉取如 qwen3:8b，或配置远程 API base_url + key）
- [ ] T011 [手动/辅助] 准备 embedding 向量模型（Ollama 如 bge-m3，或远程 API）
- [ ] T012 在知识库初始化向导中配置两类模型，用「测试」按钮确认连通

---

## Phase 3: 上传 docs 建库（US2）

**Purpose**: 手动上传 TraderAnalysis 的 docs，验证入库链路

- [ ] T013 建知识库「交易系统知识」（type=document）
- [ ] T014 [手动] 从 `docs/` 挑选 3-5 篇代表性文档（**必须含** `docs/modules/market-temperature.md` 与评分相关文档）
- [ ] T015 [手动] 上传前核对：所选文档不含 acc_id / 持仓明细 / token；`docs/guides/reports-index.md` 明确排除
- [ ] T016 上传文档，轮询至解析状态 `completed`
- [ ] T017 检查分块结果，确认文档被切成可检索段落

---

## Phase 4: 语义检索验证（US3，P0 核心判据）

**Purpose**: 验证语义检索能否命中关键口径

- [ ] T018 提问「为什么温度分数越高代表越恐慌越该加仓」，核对答案命中该口径并给出出处
- [ ] T019 提问「评分系统由哪几个因子构成」，核对答案正确列出 6 因子且可溯源
- [ ] T020 记录验证结论（命中 / 未命中 / 踩坑），作为 P0 成败判据

---

## Phase 5: 沉淀文档

**Purpose**: 把可复现的部署与验证过程落盘

- [ ] T021 写 `docs/guides/weknora-p0-deploy.md`：部署步骤 + 验证结论 + 踩坑记录（含 Docker/模型配置的坑）
- [ ] T022 更新 `docs/history/CHANGELOG.md` 记一行（`docs:` 前缀）
- [ ] T023 汇总 P0 结论：是否值得继续 P1-P3，形成一句话建议给用户决策

---

## 依赖关系

- Phase 0（gate）→ Phase 1 → Phase 2 → Phase 3 → Phase 4 → Phase 5，顺序执行
- T010/T011 可与 T005-T009 并行（模型下载耗时，可提前启动）
- T014/T015 有依赖：先选文档，再核对敏感信息

## 验收对应

| 任务 | 对应 spec 验收 |
|---|---|
| T003 | US1 场景1（服务稳定运行） |
| T008/T009 | US1 场景2（健康检查/登录） |
| T013-T017 | US2（上传建库） |
| T018-T020 | US3（语义检索命中口径） |
| T021 | SC-004（可复现文档） |
