# Implementation Plan: WeKnora 对外只读 MCP 服务

**Branch**: `011-weknora-mcp-expose` | **Date**: 2026-12-12 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/011-weknora-mcp-expose/spec.md`

## Summary

用 WeKnora 原生 MCP 端点能力，发布一个**只读** MCP 服务，让第三方能通过 MCP 协议只读提问，获取带出处、可信度可判断的答案。

三个安全要点：只读工具白名单（9 读工具，关 3 写工具）、库范围隔离（只授权主库 + 认可问答库）、限流。

## Technical Context

**Language/Version**: 无需写代码——纯 WeKnora API 配置操作

**Primary Dependencies**: WeKnora MCP endpoint API（`POST /mcp-endpoints` 等）

**Storage**: 端点配置存 WeKnora；token 一次性返回，不入库

**Testing**: 创建端点 → 验证工具清单只含读工具 → 验证库授权 → 验证限流

**Target Platform**: WSL Docker WeKnora（localhost:8090）

**Project Type**: 配置操作（无代码）

**Performance Goals**: N/A

**Constraints**: 红线——token 不入库；只读端点不可写

**Scale/Scope**: 1 个端点，2 个库授权，9 个读工具

## Constitution Check

*GATE: 逐条对照 `.specify/memory/constitution.md`。*

| 原则 | 结论 | 说明 |
|---|---|---|
| I. 两套信号体系不可合并 | ✅ 不适用 | 只读检索，不碰评分/信号逻辑 |
| II. 口径是事实，不是可调参数 | ✅ 遵守 | MCP 不改任何口径 |
| III. 术语精确 | ✅ 遵守 | 只读端点，工具名用 WeKnora 原生名 |
| IV. 单一真相源，派生物不入库 | ✅ 遵守 | token 不入库（一次性凭证） |
| V. 文档与代码同时为真 | ✅ 遵守 | 端点配置会沉淀成文档 |
| VI. 规范先行 | ✅ 遵守 | 本 plan + spec 先于配置 |
| 安全红线（不入库） | ⚠️ 重点遵守 | token 不入库；端点只读，防止越权写 |

**结论：无原则违反。** 重点遵守「token 不入库」和「只读」两条安全红线。

## 关键设计决策

1. **工具白名单**：用 WeKnora 的 `default_tools`（9 个读工具，不含 3 个写工具），或显式传 9 个读工具名。经侦察确认：`default_tools` 恰好就是 9 个读工具（写工具 destructive=True 默认不勾选）。

2. **库授权**：
   - 主库 `TraderAnalysis知识库` = `32bfb452-c949-4c50-b954-b6a4ba5bb70e`
   - 认可问答库 = `40e6fc78-a128-4aa3-acf2-875090ac32eb`

3. **限流阈值**：`rate_limit_per_minute = 60`（保守值，供第三方正常提问，又防明显滥用）。

4. **default_agent_id**：暂不绑定（不传，用默认）；若 ask 工具需要 agent，实测后再补。

5. **token 处理**：创建响应里的 token 只返回一次，**立即记录到本地（不入库）**，并在文档里只写「如何获取/重建」，不写 token 值。

## 实施步骤

1. 创建 MCP 端点（POST /mcp-endpoints，只读工具 + 2 库 + 限流 60）
2. 记录一次性 token 到本地（不入库）
3. 验证：GET 端点确认工具清单只含读工具 + 库授权正确 + 限流生效
4. 测试 MCP 端点可连通（可选：用 MCP 客户端测试）
5. 沉淀接入文档（endpoint_id、工具清单、接入方式，token 不入库）
6. 更新 CHANGELOG
