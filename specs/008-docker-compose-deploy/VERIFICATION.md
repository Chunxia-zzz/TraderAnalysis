# 验证文档：Dockerfile / Compose / 产物有效性

> **用途**：在本地 WSL 里逐条照抄下面的命令，验证本次 Docker 容器化产出的三样东西都有效。
> 每条命令都附**预期输出**，只要输出对得上，就说明该项通过。
>
> **前置**：WSL 已装好 Docker（本机 2026-12-06 已装：Docker 29.10.1 + Compose v5.8.1）。
> 若换了新机器，先照 `docs/guides/ops/docker-compose.md` §4.5 配 registry mirror。
>
> **约定**：命令都在 WSL 内执行。所有验证命令**不依赖我之前的容器还在跑**——文档从零开始，
> 你可以在任意干净状态照做。

---

## 0. 进入 WSL 并定位仓库

```bash
wsl -d Ubuntu-24.04
cd /mnt/f/TraderAnalysis
```

> 若 `docker` 提示权限不足，用 `sudo -E docker ...` 或 `sudo -i` 提权后再跑。

---

## 一、验证 Dockerfile 有效

Dockerfile 有效的判定 = 能构建出镜像、且镜像里能启动服务。

### 1.1 后端 Dockerfile 能构建

```bash
docker build -f deploy/docker/backend.Dockerfile -t trader-backend-verify .
```

**预期**：末尾出现 `naming to docker.io/library/trader-backend-verify:latest` 之类的成功字样，
无 `ERROR`。

### 1.2 前端 Dockerfile 能构建（在前端仓库）

```bash
cd /mnt/f/TraderAnalysisFrontend
docker build -f deploy/docker/frontend.Dockerfile -t trader-frontend-verify .
```

**预期**：同上，构建成功无报错。

### 1.3 后端镜像里服务能起

```bash
docker run --rm -d --name verify-backend -v /mnt/f/TraderAnalysis/data:/app/data trader-backend-verify
sleep 3
docker exec verify-backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read().decode())"
```

**预期**：输出 `{"status":"ok"}`。
验证完清理：`docker rm -f verify-backend`。

### 1.4 后端镜像里 CLI 可用（证明依赖装全了）

```bash
docker run --rm trader-backend-verify trader-analysis --help
```

**预期**：输出 `Usage: trader-analysis [OPTIONS] COMMAND [ARGS]...` 及子命令列表。

---

## 二、验证 docker-compose 有效

compose 有效的判定 = `config` 校验通过 + `up` 能拉起整套服务。

### 2.1 compose 语法/引用校验

```bash
cd /mnt/f/TraderAnalysis
docker compose -f deploy/docker/docker-compose.yml config --quiet && echo "COMPOSE_VALID=yes"
```

**预期**：输出 `COMPOSE_VALID=yes`（`--quiet` 只在校验失败时打印错误）。

### 2.2 compose 能拉起整套服务

```bash
docker compose -f deploy/docker/docker-compose.yml up -d --build
```

**预期**：两个服务启动，无 `ERROR`。

### 2.3 两个容器都进入 healthy

```bash
docker compose -f deploy/docker/docker-compose.yml ps
```

**预期**：`trader-backend` 和 `trader-frontend` 两行 STATUS 都含 `(healthy)`。

---

## 三、验证产物有效（端到端）

产物有效的判定 = 浏览器能访问前端、前端能反代到后端、后端能读到真实数据。

### 3.1 前端静态页可访问

```bash
docker exec trader-frontend wget -q -O /dev/null http://127.0.0.1/ && echo "FRONTEND_OK"
```

**预期**：输出 `FRONTEND_OK`。

### 3.2 反代 /health 通（nginx → backend）

```bash
curl -s http://127.0.0.1:8080/health
```

**预期**：输出 `{"status":"ok"}`。

### 3.3 反代 /api 能读到真实数据（nginx → backend → SQLite）

```bash
curl -s http://127.0.0.1:8080/api/market-temperature | head -c 200
```

**预期**：输出以 `{"date":"YYYY-MM-DD"...` 开头，日期是库里最新交易日
（2026-12-07 验证时应为 `2026-12-04`）。

### 3.4 Windows 侧（浏览器）也能访问

在 **Windows** 的浏览器或 PowerShell 打开：

```
http://localhost:8080
```

**预期**：能看到 TraderAnalysis 前端页面；页面里的温度/信号数据能正常加载。

> 若 Windows 侧访问不了但 WSL 内能访问，是 WSL2 端口转发问题，不是 compose 的问题，
> 参考 `docs/guides/ops/docker-compose.md` 常见问题表。

---

## 四、一键复现脚本（可选）

把上面关键步骤合成一条命令，跑完看结尾 `ALL_GOOD`：

```bash
cd /mnt/f/TraderAnalysis
docker compose -f deploy/docker/docker-compose.yml config --quiet \
  && docker compose -f deploy/docker/docker-compose.yml up -d --build \
  && sleep 8 \
  && docker exec trader-backend python -c "import urllib.request; print('BACKEND_HEALTH:', urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read().decode())" \
  && echo "FRONTEND_PROXY: $(curl -s http://127.0.0.1:8080/health)" \
  && echo "DATA_DATE: $(curl -s http://127.0.0.1:8080/api/market-temperature | head -c 30)" \
  && echo "ALL_GOOD"
```

**预期**：结尾输出 `ALL_GOOD`，且 `BACKEND_HEALTH` 为 ok、`FRONTEND_PROXY` 为 ok、
`DATA_DATE` 是真实日期。

---

## 附：验证记录（本机 2026-12-07 实测基准）

以下是我实际跑通的输出，供你对照：

| 验证项 | 实测结果 |
|---|---|
| 1.1 后端构建 | ✅ 成功（1m6s，国内源生效） |
| 1.2 前端构建 | ✅ 成功（51s） |
| 1.3 后端 /health | ✅ `{"status":"ok"}` |
| 1.4 CLI 可用 | ✅ `Usage: trader-analysis ...` |
| 2.1 compose config | ✅ `COMPOSE_VALID=yes` |
| 2.2 up -d --build | ✅ 两容器启动 |
| 2.3 healthy | ✅ 两容器均 `(healthy)` |
| 3.1 前端静态页 | ✅ `FRONTEND_OK` |
| 3.2 反代 /health | ✅ `{"status":"ok"}` |
| 3.3 反代 /api | ✅ `{"date":"2026-12-04"...}` |
| 3.4 Windows 8080 | ✅ HTTP 200 |

> 容器清理（验证完不用了）：`docker compose -f deploy/docker/docker-compose.yml down`
