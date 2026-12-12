# Tasks: WeKnora 知识质量状态管理

**Input**: Design documents from `/specs/010-weknora-status-mgmt/`
**Prerequisites**: plan.md ✅, spec.md ✅

---

## Phase 1: 状态字段 + 标注

- [ ] T001 给 docs/ 下文档头部加 frontmatter `status` 字段（默认「有效」）
- [ ] T002 标注 4 个重点结论为「需重点核对」（温度权重、口径反转、IBIT>45、仓位映射）
- [ ] T003 在正文标 `[推断]`/`[需确认]` 提示（重点结论句尾）

## Phase 2: 认可问答库

- [ ] T004 写认可问答内容（≥2 条 QA 验证问答，带认可日期+代码依据）
- [ ] T005 在 WeKnora 建「认可问答库」并上传内容
- [ ] T006 扩展同步脚本，支持同步认可问答库（或独立脚本）

## Phase 3: 验证 + 沉淀

- [ ] T007 验证：检索能体现 status 状态
- [ ] T008 验证：认可问答库能命中高可信答案
- [ ] T009 更新 docs/guides/weknora-env-startup.md 补状态管理说明
- [ ] T010 更新 CHANGELOG

---

## 验收对应

| 任务 | 对应 spec 验收 |
|---|---|
| T001-T003 | US1（状态字段）+ US2（标注）+ FR-001/002/004 |
| T004-T006 | US3（认可问答库）+ FR-003 |
| T007-T008 | SC-001~SC-003 |
| T009-T010 | 沉淀 |
