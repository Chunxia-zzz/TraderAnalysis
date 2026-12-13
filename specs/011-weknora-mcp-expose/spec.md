# Feature Specification: WeKnora 对外只读 MCP 服务

**Feature Branch**: `011-weknora-mcp-expose`

**Created**: 2026-12-12

**Status**: Implemented（2026-12-12 已实现只读端点）— 2026-12-13 决策：**放弃对外**，MCP 仅保留本地使用（线上服务器 1.8GB 内存无法承载 Ollama + WeKnora）。

**Input**: User description: "继续 P4：把 WeKnora 知识库通过只读 MCP 端点对外提供，让第三方能只读提问。"

> ⚠️ 决策记录（2026-12-13）：本 spec 原始意图是「对外提供 MCP」。实现后因线上服务器资源不足，改为「仅本地使用、不对外」。本 spec 的「第三方/对外」表述保留为原始设计意图，实际操作状态见 `docs/guides/weknora-mcp-access.md`。

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 发布只读 MCP 端点（Priority: P1）

作为知识库维护者，我要能发布一个**只读** MCP 端点，只暴露读工具（检索/问答），不暴露任何写工具（增删改文档），让第三方只能提问不能改库。

**Why this priority**: 这是对外服务的安全底线——只读是前提，写工具一开就等于把知识库控制权交给第三方。

**Independent Test**: 独立可测——创建端点后，端点暴露的工具清单里不含任何 `destructive: true` 的写工具。

**Acceptance Scenarios**:

1. **Given** 创建一个 MCP 端点，**When** 查看该端点的工具清单，**Then** 只含 9 个读工具（list_knowledge_bases/search_knowledge/grep_chunks/list_documents/read_document/ask/wiki_search/wiki_read_page/wiki_index），不含 add/update/delete_document。
2. **Given** 端点 token 被第三方持有，**When** 第三方尝试调写工具，**Then** 无法执行写操作（写工具不在端点暴露范围）。

---

### User Story 2 - 库范围隔离（Priority: P1）

作为知识库维护者，我要让 MCP 端点只授权「交易系统知识库」相关的库（主库 + 认可问答库），不让第三方触及其他库。

**Why this priority**: 库隔离是红线的一部分——只暴露该暴露的库，防止越权访问。

**Independent Test**: 独立可测——创建端点时指定 knowledge_base_ids，端点只能检索这些库的内容。

**Acceptance Scenarios**:

1. **Given** 端点只授权主库 + 认可问答库，**When** 第三方检索，**Then** 只能命中这两个库的内容，检索不到其他库。

---

### User Story 3 - 限流（Priority: P2）

作为知识库维护者，我要给端点设限流阈值，防止第三方滥用（恶意刷接口）。

**Why this priority**: 限流是防滥用的保护，但优先级低于「只读」和「库隔离」这两个安全底线。

**Independent Test**: 独立可测——设 rate_limit_per_minute，超出阈值的请求被拒绝。

**Acceptance Scenarios**:

1. **Given** 端点限流为 N 次/分钟，**When** 请求超过 N 次，**Then** 超出部分被限流拒绝。

---

### Edge Cases

- 端点的 token 只返回一次（创建响应里），如果 token 丢失怎么办？（重新生成 or 重建端点？）
- 限流阈值设多少合适？（太低影响正常使用，太高防不住滥用）
- 端点是否需要 `enabled: true` 还是先建了再启用？
- 只读端点是否还需要 default_agent_id？（ask 工具是否需要绑定 agent）
- MCP 端点对外发布后，是否要记录在文档里供第三方接入？

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: 系统 MUST 创建一个**只读** MCP 端点，工具白名单只含 9 个读工具，不含 3 个写工具（add/update/delete_document）。
- **FR-002**: 系统 MUST 指定端点授权范围为主库（`TraderAnalysis知识库`）+ 认可问答库，不授权其他库。
- **FR-003**: 系统 MUST 设置限流阈值（rate_limit_per_minute）。
- **FR-004**: 端点 token MUST 走安全存储（不硬编码入库），token 只返回一次，丢失需能重建。
- **FR-005**: 端点配置 MUST 沉淀成文档，供第三方接入（记录 endpoint_id、接入方式、工具清单）。

### Key Entities

- **MCP 端点（MCP Endpoint）**: WeKnora 对外发布的只读 MCP 服务入口，含 name/description/enabled/knowledge_base_ids/tools/rate_limit_per_minute。
- **工具白名单（Tools）**: 端点暴露的工具列表，只读端点只含 9 个读工具。
- **Token**: 端点的一次性访问凭证，创建时返回一次，用于第三方接入认证。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 端点工具清单不含任何 `destructive: true` 的写工具。
- **SC-002**: 端点 knowledge_base_ids 只含主库 + 认可问答库两个 id。
- **SC-003**: 端点设置了限流阈值（非 0）。
- **SC-004**: 端点配置（endpoint_id、工具清单、接入方式）已沉淀到文档，token 不入库。

## Assumptions

- **工具白名单**: 用 WeKnora 的 `default_tools`（恰好就是 9 个读工具），或显式传 9 个读工具名。
- **限流阈值**: 采用一个保守值（如 60 次/分钟），具体数值在实现时确定并记录。
- **库授权**: 主库 id `32bfb452-c949-4c50-b954-b6a4ba5bb70e` + 认可问答库 id `40e6fc78-a128-4aa3-acf2-875090ac32eb`。
- **default_agent_id**: 暂不绑定 agent（ask 工具可能用默认），或按需配置，实现时确认。
- **红线**: 端点 token 不入库，只在文档里记录「如何获取 token」，不记录 token 值本身。
