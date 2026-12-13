# WeKnora 只读 MCP 接入说明

> 记录 TraderAnalysis 提供的只读 MCP 服务（**本地使用**，端点跑在本地 WSL 的 `localhost:8090`，未对外发布）。
> **注意：token 不入库**——本文件只记录 endpoint_id、path、工具清单和接入方式，不记录 token 值。
> token 丢失后通过 WeKnora 管理后台「重建端点」获取新 token。
> 最后更新：2026-12-13
>
> ⚠️ **决策记录（2026-12-13）**：原计划「对外提供 MCP 知识库」，但线上服务器（47.106.175.84）仅 1.8GB 内存，无法承载 Ollama（qwen2.5:3b 需 ~2GB）+ WeKnora 5 容器。经用户拍板**放弃对外**，MCP 仅保留本地使用。若未来服务器扩容，可按本文件步骤重新评估对外部署。

---

## 一、端点信息

| 项 | 值 |
|---|---|
| 端点名 | `TraderAnalysis只读检索` |
| endpoint_id | `6eb5f4c3-371b-49b4-850b-fb8ae17905b2` |
| MCP 路径 | `/mcp/6eb5f4c3-371b-49b4-850b-fb8ae17905b2` |
| 协议 | MCP over HTTP（JSON-RPC 2.0，protocolVersion 2024-11-05） |
| 认证 | Bearer token（一次性返回，见 §四） |
| 限流 | 60 次/分钟 |

## 二、授权范围（库隔离）

端点只授权以下 2 个知识库，检索不到其他库：

| 库 | id |
|---|---|
| 主库 `TraderAnalysis知识库` | `32bfb452-c949-4c50-b954-b6a4ba5bb70e` |
| 认可问答库 | `40e6fc78-a128-4aa3-acf2-875090ac32eb` |

## 三、工具清单（只读，9 个）

端点**不暴露任何写工具**（`add_document` / `update_document` / `delete_document` 已关闭），只能读：

| 工具 | 分组 | 用途 |
|---|---|---|
| `list_knowledge_bases` | retrieve | 列出授权范围内的知识库 |
| `search_knowledge` | retrieve | 语义检索（返回带出处的 chunk） |
| `grep_chunks` | retrieve | 关键词精确匹配 chunk |
| `list_documents` | retrieve | 列出文档 |
| `read_document` | retrieve | 读整篇文档 |
| `ask` | chat | 生成带引用的综合答案 |
| `wiki_search` | wiki | 搜 wiki 页 |
| `wiki_read_page` | wiki | 读 wiki 页 |
| `wiki_index` | wiki | wiki 索引 |

## 四、如何接入

### 1. 获取 token

token 只在**创建端点时返回一次**。若丢失，需在 WeKnora 管理后台（前端 `localhost:8081`）的 MCP 端点管理里**重建端点**获取新 token，或通过 API 重新创建端点。

### 2. MCP 客户端连接

标准 MCP over HTTP，客户端配置（以常见 MCP 客户端为例）：

```json
{
  "mcpServers": {
    "trader-analysis": {
      "url": "http://<host>:8090/mcp/6eb5f4c3-371b-49b4-850b-fb8ae17905b2",
      "headers": {
        "Authorization": "Bearer <token>"
      }
    }
  }
}
```

### 3. 验证连通

初始化握手：

```bash
curl -X POST "http://<host>:8090/mcp/6eb5f4c3-371b-49b4-850b-fb8ae17905b2" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}'
```

应返回 `serverInfo: {"name":"weknora","version":"1.0.0"}`。

## 五、安全说明（红线）

1. **只读**：端点 9 个工具全为读操作，无写工具，第三方无法增删改文档。
2. **库隔离**：只授权 2 个 trader 库，检索不到其他库。
3. **限流**：60 次/分钟，防滥用。
4. **敏感信息**：入库前已过滤 `acc_id`、账户资产、持仓明细、token、私钥（`docs/guides/reports-index.md` 明确排除在同步范围外）。
5. **token 不入库**：本文件及仓库任何地方都不存 token 值。

## 六、端点管理 API（运维参考）

- 创建：`POST /api/v1/mcp-endpoints`
- 列表：`GET /api/v1/mcp-endpoints`
- 详情：`GET /api/v1/mcp-endpoints/{id}`
- 更新：`PUT /api/v1/mcp-endpoints/{id}`
- 工具目录：`GET /api/v1/mcp-endpoints/tools`
