# Implementation Plan: WeKnora 知识质量状态管理

**Branch**: `010-weknora-status-mgmt` | **Date**: 2026-12-12 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/010-weknora-status-mgmt/spec.md`

## Summary

给 WeKnora 知识库加「质量状态管理」：① 每篇文档带 `status`（有效/需复核）状态字段；② 正文标注 `[推断]`/`[需确认]`；③ 建「已认可问答库」存 QA 验证过的问答（带认可日期+代码依据）。

解决 P0 暴露的核心痛点：AI 会把过时/推断内容自信讲成结论。通过显式状态标记，让检索结果能提示「这条能不能信」。

## Technical Context

**Language/Version**: Python 3.11+（与项目一致），复用 P2 的 `scripts/weknora_sync_docs.py`

**Primary Dependencies**: 现有 WeKnora HTTP API（登录/上传/删除/建库）、markdown frontmatter 解析

**Storage**: 
- 状态字段：文档头部 frontmatter（`---\nstatus: 有效\n---`）
- 标注：正文内 `[推断]`/`[需确认]` 文本标记
- 认可问答库：独立 WeKnora 知识库

**Testing**: 手动验证（改状态 → 同步 → 检索确认状态可见；建问答库 → 检索命中）

**Target Platform**: WSL Ubuntu-24.04 + WeKnora Docker

**Project Type**: 知识库治理（文档约定 + 脚本扩展）

**Performance Goals**: N/A

**Constraints**: 红线——认可问答库同样不含账户信息/持仓/token

**Scale/Scope**: docs/ 约 24 篇文档 + 1 个认可问答库

## Constitution Check

*GATE: 逐条对照 `.specify/memory/constitution.md`。*

| 原则 | 结论 | 说明 |
|---|---|---|
| I. 两套信号体系不可合并 | ✅ 不适用 | 只加状态标记，不碰评分/信号逻辑 |
| II. 口径是事实，不是可调参数 | ✅ 遵守 | 状态标记不改口径，只标注可信度 |
| III. 术语精确，混称即缺陷 | ✅ 强化 | `[推断]`/`[需确认]` 正是为了让「推断」和「结论」不混称 |
| IV. 单一真相源，派生物不入库 | ✅ 遵守 | 状态字段在 docs 源文件里（单一真相源）；不产生新派生物 |
| V. 文档与代码必须同时为真 | ✅ 强化 | status=需复核 就是「文档可能跟不上代码」的显式信号 |
| VI. 规范先行 | ✅ 遵守 | 本 plan + spec 先于实现 |
| 安全红线（不入库） | ⚠️ 重点遵守 | 认可问答库内容同样做红线自查 |

**结论：无原则违反。** 状态管理本质是 constitution 第 III/V 条原则的「工具化落地」——用显式标记把「术语混称」「文档过时」这两个风险显性化。

## 关键设计决策

1. **状态字段格式**：文档头部 frontmatter：
   ```markdown
   ---
   status: 有效          # 或 需复核
   ---
   ```
   理由：markdown 原生 frontmatter，不破坏正文，可被脚本解析，可被 AI 检索到。

2. **标注语法**：`[推断]` / `[需确认]` 加在结论句尾，如「温度三维权重 50/35/15（2026-10-19 口径反转）[需确认]」。理由：轻量、可读、不引入复杂语法。

3. **重点结论清单**（FR-004，4 个必标「需重点核对」）：
   - 温度三维权重 50/35/15（改过口径：六维→三维）
   - 评分口径反转（高分=恐慌=加仓）
   - IBIT > 45 暂停 BTC 加仓
   - 仓位映射 30%~120%

4. **认可问答库**：新建独立 WeKnora 知识库 `TraderAnalysis认可问答库`，存 QA 验证过的问答。每条用固定 markdown 结构：
   ```markdown
   ---
   认可日期: 2026-12-12
   代码依据: scorer.py:27-34
   status: 有效
   ---
   # Q: 个股评分的 6 因子是什么？
   A: ...（经 QA 验证的答案）
   ```

5. **与 P2 同步脚本的关系**：状态字段和标注都在 docs 源文件里，P2 的 hash 检测会自动感知变化并 re-index，**无需改 P2 脚本逻辑**（状态变了 = 文件 hash 变了 = 触发同步）。

## 实施步骤

1. 给 docs/ 下文档加 frontmatter status 字段（默认「有效」）
2. 标注 4 个重点结论为「需重点核对」
3. 写认可问答库的内容（≥2 条 QA 验证问答）
4. 扩展或复用同步脚本，把认可问答库也纳入同步（或手动建库）
5. 验证：检索能体现状态 + 认可问答库能命中
6. 沉淀文档 + CHANGELOG
