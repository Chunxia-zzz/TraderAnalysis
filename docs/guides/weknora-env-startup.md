# WeKnora + TraderAnalysis 环境启动/恢复指南

> 记录本机 WSL Docker 环境的启动与恢复方式，供关机重启后快速拉起。
> 最后更新：2026-12-08

---

## 一、架构总览

所有服务都在 **WSL Ubuntu-24.04**（已迁移到 `F:\WSL\Ubuntu-24.04`）里的 Docker 中运行。

| 容器 | 作用 | 端口 | 重启策略 |
|---|---|---|---|
| `ollama` | 本地大模型服务 | 11434 | `unless-stopped` |
| `WeKnora-app` | WeKnora 后端 | 8090→8080 | `unless-stopped`（compose） |
| `WeKnora-frontend` | WeKnora 前端 | 8081→80 | `unless-stopped`（compose） |
| `WeKnora-postgres` | 数据库（ParadeDB） | 5432 | compose |
| `WeKnora-redis` | 缓存/限流 | 6379 | compose |
| `WeKnora-docreader` | 文档解析 | 50051 | compose |
| `trader-backend` | TraderAnalysis 后端 | 8000 | compose（项目 `docker`） |
| `trader-frontend` | TraderAnalysis 前端 | 8080→80 | compose（项目 `docker`） |

## 二、开机后恢复（两条路径）

### 路径 A：自动恢复（通常够用）

1. 打开 **PowerShell**（或任意终端）
2. 启动 WSL（这步会唤醒 Docker daemon，容器因 `restart` 策略自动拉起）：

   ```powershell
   wsl -d Ubuntu-24.04
   ```

3. 等几秒，检查容器是否都 up：

   ```powershell
   wsl -d Ubuntu-24.04 -- docker ps
   ```

   期望看到 8 个容器，其中 `WeKnora-app`、`WeKnora-postgres`、`WeKnora-docreader`、`trader-backend`、`trader-frontend` 都是 `(healthy)`。

> 说明：因为 `docker` 服务是 `enabled`、`wsl.conf` 里 `systemd=true`、各容器配了 `restart: unless-stopped`，所以**只要 WSL 被唤醒，整套会自动恢复**，一般无需手动干预。

### 路径 B：手动兜底（自动恢复没生效时）

如果 `docker ps` 看到容器是 `Exited` 或缺失，手动拉起：

```powershell
# 1. 启动 WSL
wsl -d Ubuntu-24.04

# 2. 确认 docker 在跑（没跑则启动）
wsl -d Ubuntu-24.04 -- sudo service docker start

# 3. 拉 WeKnora（在 WSL 原生目录 ~/weknora）
wsl -d Ubuntu-24.04 -- bash -c "cd ~/weknora && docker compose up -d"

# 4. 拉 Ollama（如果 ollama 容器没自动起）
wsl -d Ubuntu-24.04 -- docker start ollama

# 5. 拉 trader（前端在独立仓库的 compose 项目名是 docker）
wsl -d Ubuntu-24.04 -- bash -c "docker start trader-backend trader-frontend"
```

## 三、验证清单

启动后逐项确认：

```powershell
# 容器状态（应 8 个 up，healthy 的那几个要 healthy）
wsl -d Ubuntu-24.04 -- docker ps

# WeKnora 健康检查
wsl -d Ubuntu-24.04 -- curl -s http://localhost:8090/health
# 期望：{"status":"ok"}

# Ollama 模型（应有 3 个）
wsl -d Ubuntu-24.04 -- docker exec ollama ollama list
```

## 四、访问地址

| 服务 | 地址 |
|---|---|
| WeKnora 前端 | http://localhost:8081 |
| WeKnora API | http://localhost:8090 |
| Ollama | http://localhost:11434 |
| TraderAnalysis 前端 | http://localhost:8080 |

**WeKnora 登录账号**：P0 阶段用 API 注册的临时账号（用户名 `admin`），密码为当时设定的临时值、不入库；后续正式化时替换为正式账号。

## 五、关键路径备忘

| 项 | 位置 |
|---|---|
| WSL 发行版数据 | `F:\WSL\Ubuntu-24.04`（ext4.vhdx） |
| WeKnora 仓库（WSL 内） | `~/weknora`（**必须 WSL 原生目录，非 /mnt/c**） |
| WeKnora `.env` | `~/weknora/.env`（端口 8090/8081 已改） |
| Ollama 模型卷 | Docker volume `ollama` |
| 编译环境说明 | `WeKnora/BUILD_ENV.md` |

## 六、docs 增量同步（P2）

把 `docs/` 目录的 markdown 变更同步到 WeKnora 知识库。脚本 `scripts/weknora_sync_docs.py`。

```bash
# 在 WSL 内执行（能访问 localhost:8090 和 /mnt/f/TraderAnalysis/docs）
cd /mnt/f/TraderAnalysis
export WEKNORA_PASSWORD="<密码>"          # 不从命令行明文传，用环境变量
export WEKNORA_KB_ID="32bfb452-c949-4c50-b954-b6a4ba5bb70e"
python3 scripts/weknora_sync_docs.py --docs-dir docs
```

- **检测逻辑**：对比 `data/weknora_sync_baseline.json`（hash 指纹，不入库）识别新增/修改/删除
- **动作**：新增/修改 → 删旧传新；删除 → 移除；无变更 → 直接跳过（幂等）
- **红线**：`docs/guides/reports-index.md` 硬编码排除
- **已知限制**：`README.md` 这类同名文件（根/archive/guides 各一个）在 WeKnora 里 title 撞名，因平台 fileName 参数不生效；如需精确删除需手动处理

## 七、踩坑提醒（复用）

1. **WSL 必须被「唤醒」**：Windows 开机不会自动启动 WSL，需手动 `wsl -d Ubuntu-24.04` 一次（或设开机任务）。
2. **容器内连 Ollama 用 `host.docker.internal:11434`**，不是 localhost。
3. **端口约定**：WeKnora app=8090（避开 trader-frontend 的 8080）。
4. **不要删 `~/weknora` 和 Docker volumes**，否则知识库和模型数据会丢。
5. **WeKnora 删除文档是异步的**：删旧传新中间要 `sleep 1` + 409 重试，否则同名上传撞 409。
6. **WeKnora 删除 API 路径是 `/api/v1/knowledge/{id}`**（不是 `/knowledge-bases/{kb}/knowledge/{id}`，后者 404）。
