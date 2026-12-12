# Tasks: WeKnora 对外只读 MCP 服务

**Input**: Design documents from `/specs/011-weknora-mcp-expose/`
**Prerequisites**: plan.md ✅, spec.md ✅

---

## Phase 1: 创建只读端点

- [ ] T001 创建 MCP 端点：9 读工具白名单 + 2 库授权 + 限流 60 次/分钟
- [ ] T002 记录一次性 token 到本地（不入库）

## Phase 2: 验证

- [ ] T003 验证：端点工具清单只含 9 读工具，不含 3 写工具
- [ ] T004 验证：knowledge_base_ids 只含主库 + 认可问答库
- [ ] T005 验证：限流阈值已设置（非 0）

## Phase 3: 沉淀

- [ ] T006 写接入文档（endpoint_id、工具清单、接入方式，token 不入库）
- [ ] T007 更新 CHANGELOG

---

## 验收对应

| 任务 | 对应 spec 验收 |
|---|---|
| T001-T002 | US1（只读端点）+ FR-001/002/003 |
| T003-T005 | SC-001/002/003 |
| T006-T007 | SC-004 + 沉淀 |
