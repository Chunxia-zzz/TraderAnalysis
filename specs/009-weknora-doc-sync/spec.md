# Feature Specification: WeKnora docs 增量同步

**Feature Branch**: `009-weknora-doc-sync`

**Created**: 2026-12-10

**Status**: Draft

**Input**: User description: "推进 P2：把 docs/ 目录的文档变更增量同步到 WeKnora 知识库，让知识库跟着文档走。"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 检测 docs 变更（Priority: P1）

作为维护者，我要能知道 `docs/` 下哪些文档自上次同步以来发生了变化（新增 / 修改 / 删除），以便只同步有变化的文档，而不是全量重传。

**Why this priority**: 这是增量同步的前提——先要能「知道变了什么」，才能「只传变的」。

**Independent Test**: 独立可测——运行检测命令，对比某个「同步状态基线」，能列出新增/修改/删除的文档清单。

**Acceptance Scenarios**:

1. **Given** docs/ 下某文档内容被修改，**When** 运行变更检测，**Then** 该文档被识别为「已修改」。
2. **Given** docs/ 下新增一个文档，**When** 运行变更检测，**Then** 该文档被识别为「新增」。
3. **Given** docs/ 下删除一个文档，**When** 运行变更检测，**Then** 该文档被识别为「已删除」。

---

### User Story 2 - 同步变更到 WeKnora（Priority: P1）

作为维护者，我要能把「有变化的文档」自动同步到 WeKnora 知识库：新增/修改的重新上传，删除的从知识库移除，保持知识库与 docs/ 一致。

**Why this priority**: 这是增量同步的核心动作——检测到的变更要真正落地到 WeKnora。

**Independent Test**: 独立可测——修改一篇文档后运行同步，在 WeKnora 知识库里能看到该文档内容已更新，且没有产生重复文档。

**Acceptance Scenarios**:

1. **Given** 某文档被修改，**When** 运行同步，**Then** WeKnora 中该文档被更新为新内容（旧的被替换，不产生重复）。
2. **Given** 某文档被删除，**When** 运行同步，**Then** WeKnora 中对应文档被移除。
3. **Given** 某文档新增，**When** 运行同步，**Then** WeKnora 中出现该文档。

---

### User Story 3 - 同步状态可追溯（Priority: P2）

作为维护者，我要能知道「上次同步到了哪个状态」，以便下次增量同步以此为基线，且能审计「同步是否成功」。

**Why this priority**: 没有基线就没法「增量」，这是让增量同步可持续的关键。

**Independent Test**: 独立可测——运行一次同步后，存在一个可读的状态记录，记录了本次同步的文件清单和结果。

**Acceptance Scenarios**:

1. **Given** 完成一次同步，**When** 查看同步状态记录，**Then** 能看到本次同步了哪些文件、结果如何（成功/失败）。
2. **Given** 连续两次同步之间无文档变更，**When** 再次运行同步，**Then** 识别为「无变更」，不重复上传。

---

### Edge Cases

- docs/ 下某文件内容变了，但只是空格/换行变化（实质无差异），是否应跳过？
- WeKnora 端某文档被手动删除了，但本地 docs/ 还有该文件——下次同步如何处理（重新上传 or 跳过）？
- 同步过程中 WeKnora 服务不可用（容器未起），应如何处理（报错、重试、记录失败）？
- 上传后解析是异步的（pending → completed），同步脚本如何确认「真的同步成功了」？
- `docs/guides/reports-index.md`（含账户信息，红线）是否应被排除在同步范围外？

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: 系统 MUST 能对比 docs/ 目录与「同步基线」，识别出新增、修改、删除的文档。
- **FR-002**: 系统 MUST 能对「新增/修改」的文档执行「删除旧文档 + 上传新文档」到 WeKnora 指定知识库。
- **FR-003**: 系统 MUST 能对「已删除」的文档从 WeKnora 知识库移除对应文档。
- **FR-004**: 系统 MUST 维护一个「同步状态基线」，记录已同步文档的内容指纹（hash），用于下次增量对比。
- **FR-005**: 系统 MUST 支持幂等——连续两次运行且无变更时，第二次不产生任何上传动作。
- **FR-006**: 系统 MUST 排除红线内容（`docs/guides/reports-index.md` 及任何含账户信息的文档）出同步范围。
- **FR-007**: 系统 MUST 在同步失败时给出明确错误信息，且不破坏「同步基线」（失败的文件下次仍会被重试）。
- **FR-008**: 同步脚本 MUST 不依赖 `git add -A`，且同步状态基线文件不入库（属运行期产物）。

### Key Entities

- **同步基线（Sync Baseline）**: 记录每个已同步文档的路径 + 内容 hash 的文件，是增量对比的基准。运行期产物，不入库。
- **文档（Document）**: docs/ 下的 markdown 文件，同步到 WeKnora 的对象。
- **知识库（Knowledge Base）**: WeKnora 中的目标知识库（当前为 `TraderAnalysis知识库`）。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 修改 docs/ 下一篇文档后运行同步，WeKnora 知识库中该文档内容更新，且文档总数不因重复而增加。
- **SC-002**: 连续两次运行同步（无中间变更），第二次识别为「无变更」，不产生上传动作。
- **SC-003**: 同步基线文件能正确记录已同步文档的 hash，删除基线后重跑能识别全部文档为「新增」。
- **SC-004**: 红线文档（reports-index.md）从不出现在同步清单中。

## Assumptions

- **同步目标**: 当前只同步到 WeKnora 的 `TraderAnalysis知识库`（id 见 P0 报告），暂不考虑多知识库。
- **范围**: 只同步 `docs/` 下的 markdown 文件，不涉及 `src/` 代码的自动文档生成（那属后续「代码→文档」能力，非本 spec 范围）。
- **同步方式**: 通过 WeKnora HTTP API（登录拿 token → 删旧文档 → 传新文档），复用 P0 已验证的 API 路径。
- **运行环境**: 脚本在 WSL 内运行（能访问 WeKnora 的 localhost:8090 和 docs/ 路径），或 Windows 侧运行但需访问 WSL 的端口。
- **红线**: `docs/guides/reports-index.md` 及任何含账户信息/持仓/token 的文档，硬编码排除。
- **基线存储**: 同步基线存本地（不入库），路径待实现阶段确定（建议 `data/weknora_sync_baseline.json` 或 scripts 目录下）。
