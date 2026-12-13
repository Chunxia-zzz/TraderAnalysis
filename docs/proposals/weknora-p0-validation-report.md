# WeKnora P0 验证报告

> 日期：2026-12-07 ~ 12-08
> 对应 spec：`specs/007-weknora-p0-validation/`
> 结论：**P0 验证通过**——部署成功、检索精确命中，但暴露了「生成环节不可控」这一关键问题，为 P1-P3 提供了明确方向。

---

## 一、P0 目标回顾

验证「TraderAnalysis 静态知识接入 WeKnora 语义检索」这条路走不走得通。判据：部署能跑、docs 能入库、语义检索能命中关键口径。

## 二、部署结果（全部成功）

### 部署形态（最终）

**WSL Docker + 本地 Ollama**，与前两次方案（Docker Desktop / Go 源码编译 Lite）均不同。

| 组件 | 地址 | 状态 |
|---|---|---|
| WeKnora app | localhost:8090 | ✅ healthy |
| WeKnora frontend | localhost:8081 | ✅ |
| WeKnora postgres / redis / docreader | 容器内 | ✅ healthy |
| Ollama 服务 | localhost:11434 | ✅ |
| 对话模型 qwen2.5:3b | 1.9GB | ✅ |
| embedding 模型 nomic-embed-text | 274MB | ✅ |
| rerank 模型 dengcao/Qwen3-Reranker-0.6B:Q8_0 | 639MB | ✅ |

### 知识库

- 名称：`TraderAnalysis知识库`（type=document，RAG 策略）
- 上传 3 篇：`architecture.md` / `scoring.md` / `market-temperature.md`，全部 `completed`
- 分块：chunk_size 2048 / overlap 0 / 父子块 4096/384

## 三、验证结论（核心）

### ✅ 通过的判据

1. **部署链路全通**：WeKnora 5 容器 + Ollama 3 模型，端到端问答可用
2. **语义检索精确命中**：纯检索（`knowledge-search`）问「三维权重」，第一条就返回含「50/35/15」的准确段落

### ⚠️ 暴露的关键问题（P0 最大价值）

**「检索好 ≠ 回答好」——生成环节不可控。**

| 现象 | 说明 |
|---|---|
| 问「三维权重」 | 检索命中了 50/35/15，但 `ask` 模式生成的答案却说「需查源码」，没引用已检索到的值 |
| 问「评分因子」 | 生成答案把「温度三维 50/35/15」张冠李戴到评分上，还编造了不存在的函数 `_score_asset_daily`、`_map_position` |

**根因**：用户走的是 `ask`（快速问答）模式，服务端 RAG 生成答案时未忠实引用检索结果，转而用模型先验知识脑补。

**这精确验证了方案文档 §3.4 的判断**：
> WeKnora 不负责「想」，只负责「找」。`search_knowledge` 时写答案的是大模型；`ask` 时 WeKnora 内部也跑一遍模型。

## 四、暴露的两个真实痛点（P1-P3 的方向）

1. **`scoring.md` 太薄（64 行）**：评分问题答错、张冠李戴。对比 `market-temperature.md`（1309 行，检索命中率高）——**文档厚度决定答案质量**。
2. **生成环节无「证据锚定」约束**：AI 编造函数名、张冠李戴权重，没有任何机制让它「只能引用检索到的原文」。

## 五、P1-P3 的明确行动

| 阶段 | 要做什么 | 解决什么问题 |
|---|---|---|
| P1 证据锚定 | 给 docs 补 `repo://` 代码位置引用，补厚 `scoring.md` | 让生成有据可依，减少编造 |
| P3 状态管理 | 加 status 字段 + `[推断]`/`[需确认]` 标注 | 提示 AI 哪些内容不能当结论 |
| 检索调优 | 排查 `ask` vs `search_knowledge` 模式差异，考虑默认用 search_knowledge | 让生成忠实引用检索结果 |

## 六、遗留事项

> ⚠️ 勘误（2026-12-13）：以下事项在 P1-P4 推进中大部分已完成，仅「更新 CHANGELOG」一度遗漏（已于 2026-12-13 补上）。

- [x] 修复 `scoring.md` 文档过薄问题（P1 已完成：消除 F/C 编号不一致 + 概念消歧）
- [x] 验证 `search_knowledge`（MCP 工具）路径下生成质量（P4 已验证：MCP search 返回带出处结构化结果）
- [x] 沉淀正式部署文档（已产出 `docs/guides/weknora-env-startup.md`，替代原计划的 weknora-p0-deploy.md）
- [x] 更新 CHANGELOG（2026-12-13 补记）

## 七、关键踩坑记录（复用）

1. **WSL + Docker 铁律**：仓库必须放 WSL 原生 ext4（`~/`），不能放 `/mnt/c`，否则 Docker 报 read-only。
2. **C 盘 0 空间连锁只读**：WSL vhdx 无法增长 → 整个 WSL 只读。解法：`wsl --export/import` 迁移到 F 盘。
3. **端口冲突**：WeKnora 默认 app 8080 与 trader-frontend 冲突，改 8090/8081。
4. **Ollama 模型名坑**：rerank 模型官方未发布，需用社区版 `dengcao/Qwen3-Reranker-0.6B`（带作者前缀）。
5. **容器内连 Ollama**：WeKnora app 容器里填 Ollama 地址要用 `host.docker.internal:11434`，不是 localhost。
6. **注册入口**：前端只显登录按钮是缓存/渲染问题，API 层 `self_serve` 实际开启，可直接 API 注册。
