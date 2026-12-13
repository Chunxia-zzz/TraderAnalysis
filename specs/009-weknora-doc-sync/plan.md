# Implementation Plan: WeKnora docs 增量同步

**Branch**: `009-weknora-doc-sync` | **Date**: 2026-12-10 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/009-weknora-doc-sync/spec.md`

## Summary

写一个同步脚本，把 `docs/` 目录的 markdown 文档变更**增量同步**到 WeKnora 知识库：对比「同步基线」识别新增/修改/删除，只处理有变化的文档（删旧传新），维护内容 hash 基线，红线文档排除，失败可重试、幂等。

不做代码→文档自动生成（那属后续能力），只同步已存在的 docs 文件。

## Technical Context

**Language/Version**: Python 3.11+（与项目一致），或 bash + curl（复用 P0 已验证的 API 调用方式）

**Primary Dependencies**: WeKnora HTTP API（登录 `/api/v1/auth/login`、列表/上传/删除 knowledge 端点）、`requests` 或 `curl`、`hashlib`（内容指纹）

**Storage**: 同步基线文件（本地 JSON，不入库，建议 `data/weknora_sync_baseline.json`）

**Testing**: 手动验证（改一篇 docs → 跑同步 → 查 WeKnora 文档列表确认更新且无重复）

**Target Platform**: WSL Ubuntu-24.04（能访问 WeKnora localhost:8090 和 docs/ 路径）

**Project Type**: 运维脚本（CLI 单脚本）

**Performance Goals**: N/A（docs/ 约 20 篇 markdown，秒级完成）

**Constraints**: 红线——`docs/guides/reports-index.md` 及含账户信息的文档硬编码排除；同步基线不入库

**Scale/Scope**: 单知识库 `TraderAnalysis知识库`，docs/ 下约 20 篇 markdown

## Constitution Check

*GATE: 逐条对照 `.specify/memory/constitution.md`。*

| 原则 | 结论 | 说明 |
|---|---|---|
| I. 两套信号体系不可合并 | ✅ 不适用 | 只同步文档，不碰评分/信号代码 |
| II. 口径是事实，不是可调参数 | ✅ 遵守 | 同步不改任何口径，只搬运文档原文 |
| III. 术语精确，混称即缺陷 | ✅ 遵守 | 不改文档内容，保持原样 |
| IV. 单一真相源，派生物不入库 | ✅ 遵守 | 同步基线文件不入库（FR-008）；脚本本身入 scripts/ |
| V. 文档与代码必须同时为真 | ✅ 遵守 | 本 spec 正是让「WeKnora 里的文档」与「docs/」保持一致的工具 |
| VI. 规范先行 | ✅ 遵守 | 本 plan + spec 先于实现 |
| 安全红线（不入库） | ⚠️ 重点遵守 | FR-006 硬编码排除 reports-index.md；同步基线里只存 hash 不存内容 |

**结论：无原则违反。** 需额外警惕红线文档排除（FR-006），在实现时用显式排除列表 + 关键词兜底。

## Project Structure

### Documentation (this feature)

```text
specs/009-weknora-doc-sync/
├── spec.md
├── plan.md              # 本文件
├── checklists/
│   └── requirements.md
└── tasks.md             # 下一步生成

scripts/
└── weknora_sync_docs.py  # 同步脚本（实现产物，入库）
```

**Structure Decision**: 单脚本实现，放在 `scripts/` 下。同步基线文件放 `data/`（不入库）。不引入新依赖目录。

## 关键设计决策

1. **实现语言**：Python（与项目一致，hashlib + requests 标准库即可，无需新增重依赖）。复用 P0 已验证的 WeKnora API 路径。
2. **变更检测**：对比「文档相对路径 → md5 hash」的基线 JSON。新增=基线无此路径；修改=hash 不同；删除=基线有但 docs/ 已无此文件。
3. **同步动作**：
   - 新增/修改 → 先按标题匹配删除 WeKnora 旧文档（`GET knowledge` 列表里找同名 title），再上传新文件
   - 删除 → 调 `/api/v1/knowledge/{id}` 删除
4. **红线排除**：显式排除列表 `["docs/guides/reports-index.md"]` + 关键词兜底（正文含 acc_id/持仓/token 的跳过并告警）。
5. **幂等**：无变更时直接退出，不调任何 API。
6. **失败处理**：单文件失败不影响其他文件；失败的文件不写入基线（下次重试）；全程打印清晰日志。

## 实施步骤

1. 写 `scripts/weknora_sync_docs.py`（检测 + 同步 + 基线维护）
2. 手动验证：改一篇 docs → 跑脚本 → 查 WeKnora 确认更新无重复
3. 验证幂等：连续跑两次，第二次「无变更」
4. 验证红线：确认 reports-index.md 不在同步清单
5. 沉淀到 docs + CHANGELOG
