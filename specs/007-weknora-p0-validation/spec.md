# Feature Specification: WeKnora P0 验证接入

**Feature Branch**: `007-weknora-p0-validation`

**Created**: 2026-11-27

**Status**: Draft

**Input**: User description: "开发 P0：本地部署 WeKnora，手动上传 docs 试问答，验证「交易信号系统静态知识接入 WeKnora」这条路走不走得通"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 本地部署并跑通 WeKnora（Priority: P1）

作为 TraderAnalysis 的维护者，我要在本机把 WeKnora 服务跑起来，确认它在本机环境（Windows + Git Bash）能正常启动、Web 界面可访问，从而为后续「把静态知识接进去」打底。

**Why this priority**: 这是 P0 的物理前提。WeKnora 起不来，后面所有验证都无从谈起。

**Independent Test**: 独立可测 —— 启动 WeKnora 后访问其 Web 界面即可验证，不依赖任何代码或文档上传。

**Acceptance Scenarios**:

1. **Given** 本机已具备 WeKnora 运行所需的运行时环境，**When** 按部署步骤启动 WeKnora，**Then** 服务进程稳定运行、Web 界面可通过浏览器访问。
2. **Given** WeKnora 已启动，**When** 访问其健康检查/首页，**Then** 返回正常状态而非连接失败。

---

### User Story 2 - 手动上传几篇 docs 并建立知识库（Priority: P1）

作为维护者，我要把 TraderAnalysis 后端 `docs/` 里挑选的 3–5 篇代表性文档手动上传到 WeKnora，建成一个知识库，确认解析、分块、向量化这条入库链路在本机可用。

**Why this priority**: 这是验证「WeKnora 能不能吃下我们的文档」的核心一步，也是 P0 的唯一数据动作。

**Independent Test**: 独立可测 —— 上传完成后在知识库界面能看到文档列表与分块结果即可验证，不依赖检索问答。

**Acceptance Scenarios**:

1. **Given** WeKnora 已启动且已创建知识库，**When** 上传一篇 docs 下的 Markdown 文档，**Then** 文档被成功解析并出现在知识库文档列表中。
2. **Given** 已上传若干文档，**When** 查看文档详情，**Then** 能看到分块与向量化结果（文档被切成可检索的段落）。

---

### User Story 3 - 通过语义检索问出正确口径（Priority: P1）

作为维护者，我要针对「口径类」知识（如市场温度「分数越高越恐慌」的反直觉结论）提问，确认 WeKnora 能召回正确文档、答对关键口径，从而判断这条路是否值得继续投入 P1-P3。

**Why this priority**: 这是 P0 的最终判据 —— 语义检索能不能命中我们文档里的关键结论，直接决定要不要继续。

**Independent Test**: 独立可测 —— 只依赖已上传的文档，提问后核对返回的出处与答案即可。

**Acceptance Scenarios**:

1. **Given** 已上传包含市场温度口径的文档，**When** 提问「为什么温度分数越高代表越恐慌越该加仓」，**Then** 返回的答案能命中该口径，且能给出对应出处。
2. **Given** 已上传包含评分因子说明的文档，**When** 提问「评分系统由哪几个因子构成」，**Then** 返回的答案正确列出 6 因子，且能溯源到文档。

---

### Edge Cases

- 上传的 Markdown 文档含代码块、表格、引用块时，解析结果是否保持结构、不丢关键内容？
- 提问涉及多个文档（如跨「温度」与「评分」两篇）时，能否召回多条相关结果而非单篇？
- 中文提问与文档里中英混杂的术语（如 `total_score`、`market_temp_split`）能否被正确匹配？
- 文档里出现反直觉口径（分数越高越恐慌）时，检索是否仍能按语义命中而非被「高分=强势」的先验带偏？

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: 系统 MUST 能在本机（Windows + Git Bash）完成 WeKnora 的本地部署，并输出可复现的部署步骤记录。
- **FR-002**: 系统 MUST 支持创建至少一个知识库，用于承载 TraderAnalysis 的文档。
- **FR-003**: 系统 MUST 支持手动上传 Markdown 文档，并对上传的文档执行解析、分块、向量化。
- **FR-004**: 系统 MUST 支持对已入库文档进行语义检索，并返回答案及出处。
- **FR-005**: 部署与验证的过程 MUST 沉淀为文档（部署步骤、验证结论、踩坑记录），供后续 P1-P3 复用。
- **FR-006**: 本阶段 MUST NOT 编写任何业务代码（锚定脚本、入库脚本、CI 同步等一律不在 P0 范围内）。

### Key Entities

- **知识库（Knowledge Base）**: 承载 TraderAnalysis 静态知识的容器，本次至少建一个，如「交易系统知识」。
- **文档（Document）**: 上传的 Markdown 文件，解析后被切成多个分块。
- **分块（Chunk）**: 文档被切分后的最小检索单元，是语义检索命中的对象。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: WeKnora 能在本机成功启动并稳定运行，Web 界面可正常访问。
- **SC-002**: 至少 3 篇 docs 文档成功入库，且能被解析、分块、向量化。
- **SC-003**: 针对「温度分数越高越恐慌」与「评分 6 因子」两类提问，检索结果能命中正确文档并给出可核对的出处（命中率 100%，至少验证 2 个口径问题）。
- **SC-004**: 产出可复现的 P0 部署与验证文档，他人照做能独立跑通。

## Assumptions

- **部署形态**: 采用 WeKnora 官方推荐的本地部署方式（Docker 或源码），以「本机能跑起来」为第一目标，具体方式在实现时按环境择优选。
- **数据范围**: 仅上传 `docs/` 下挑选的 3–5 篇代表性文档（优先含「市场温度口径」「评分因子」的文档），不上传全部文档、不涉及前端仓库、不涉及动态数据。
- **敏感信息**: 上传的文档不含账户信息、持仓明细、acc_id、token 等红线内容；`docs/guides/reports-index.md`（正文含账户信息）明确排除在本次上传范围外。
- **范围边界**: P0 只做环境验证，不写业务代码、不做证据锚定、不做增量同步、不做对外 MCP 端点；这些留待 P1-P3 另立 spec。
- **依赖**: 依赖本机具备 Docker 或 WeKnora 所要求的运行时；若本机无 Docker，需在实现阶段先确认替代部署方式并记录。
