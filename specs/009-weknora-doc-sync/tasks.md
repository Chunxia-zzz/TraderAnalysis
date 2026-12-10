# Tasks: WeKnora docs 增量同步

**Input**: Design documents from `/specs/009-weknora-doc-sync/`
**Prerequisites**: plan.md ✅, spec.md ✅

**说明**: 单脚本实现，任务按「实现 → 验证 → 沉淀」组织。

---

## Phase 1: 实现同步脚本

- [ ] T001 写 `scripts/weknora_sync_docs.py`：扫描 `docs/` 下所有 .md，计算内容 md5
- [ ] T002 实现变更检测：对比基线 JSON，识别新增/修改/删除三类
- [ ] T003 实现红线排除：`docs/guides/reports-index.md` 显式排除 + 关键词兜底告警
- [ ] T004 实现同步动作：新增/修改 → 删旧传新；删除 → 调删除 API
- [ ] T005 实现基线维护：同步成功的写入基线 hash；失败的跳过（下次重试）
- [ ] T006 实现幂等：无变更时直接退出，不调 API

## Phase 2: 验证

- [ ] T007 改一篇 docs（如 scoring.md 加一行）→ 跑脚本 → 查 WeKnora 确认更新且无重复
- [ ] T008 连续跑两次，第二次确认「无变更」不产生上传
- [ ] T009 删基线文件重跑，确认全部识别为「新增」
- [ ] T010 确认 reports-index.md 从不出现在同步清单

## Phase 3: 沉淀

- [ ] T011 更新 docs/guides/weknora-env-startup.md，补「docs 同步」操作说明
- [ ] T012 更新 CHANGELOG 记一行

---

## 验收对应

| 任务 | 对应 spec 验收 |
|---|---|
| T001-T003 | US1（检测变更）+ FR-006（红线） |
| T004 | US2（同步到 WeKnora）+ FR-002/003 |
| T005-T006 | US3（状态可追溯）+ FR-004/005 |
| T007-T010 | SC-001~SC-004 |
