#!/usr/bin/env python3
"""WeKnora docs 增量同步脚本。

把 TraderAnalysis 的 docs/ 目录 markdown 文档增量同步到 WeKnora 知识库：
- 对比「同步基线」(JSON: {相对路径: md5 hash}) 识别新增/修改/删除
- 新增/修改：先按 title 删除旧文档，再上传新文件
- 删除：调 /api/v1/knowledge/{id} 移除
- 红线文档（reports-index.md 等）硬编码排除
- 幂等：无变更直接退出
- 失败的文件不写入基线（下次重试）

用法：
    python weknora_sync_docs.py [--docs-dir DOCS_DIR] [--baseline BASELINE_JSON]

环境变量：
    WEKNORA_BASE_URL    WeKnora API 地址，默认 http://localhost:8090
    WEKNORA_EMAIL       登录邮箱，默认 admin@example.com
    WEKNORA_PASSWORD    登录密码（必须提供）
    WEKNORA_KB_ID       知识库 ID（必须提供）
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import requests

# 红线：硬编码排除的文档路径（相对 docs/ 根）
# 仅此一篇：日报索引正文含真实账户 ID、总资产、现金金额
EXCLUDE_FILES = {
    "guides/reports-index.md",
}


class WeKnoraClient:
    """封装 WeKnora HTTP API 的最小客户端。"""

    def __init__(self, base_url: str, email: str, password: str, kb_id: str):
        self.base_url = base_url.rstrip("/")
        self.email = email
        self.password = password
        self.kb_id = kb_id
        self.token = None

    def login(self) -> None:
        resp = requests.post(
            f"{self.base_url}/api/v1/auth/login",
            json={"email": self.email, "password": self.password},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        self.token = data["token"]

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def list_documents(self) -> dict[str, list[str]]:
        """返回 {title: [doc_id, ...]} 映射（title 可能重复，故用列表）。"""
        resp = requests.get(
            f"{self.base_url}/api/v1/knowledge-bases/{self.kb_id}/knowledge",
            params={"page": 1, "page_size": 100},
            headers=self.headers,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        result: dict[str, list[str]] = {}
        for k in data.get("data", []):
            title = k.get("title") or k.get("file_name") or ""
            if title:
                result.setdefault(title, []).append(k.get("id"))
        return result

    def delete_document(self, doc_id: str) -> None:
        resp = requests.delete(
            f"{self.base_url}/api/v1/knowledge/{doc_id}",
            headers=self.headers,
            timeout=30,
        )
        # 404 视为已删除
        if resp.status_code not in (200, 404):
            resp.raise_for_status()

    def upload_document(self, file_path: Path, rel_path: str) -> str:
        """上传单个文件，用相对路径作为 fileName（保证 title 唯一），返回新文档 id。

        rel_path 例：modules/market-temperature.md
        """
        with open(file_path, "rb") as f:
            resp = requests.post(
                f"{self.base_url}/api/v1/knowledge-bases/{self.kb_id}/knowledge/file",
                headers=self.headers,
                files={"file": (file_path.name, f, "text/markdown")},
                data={"fileName": rel_path},
                timeout=120,
            )
        resp.raise_for_status()
        return resp.json()["data"]["id"]


def md5_of_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_sensitive(rel: str) -> bool:
    """判断是否红线文档（仅按显式排除列表）。"""
    return rel in EXCLUDE_FILES


def scan_docs(docs_dir: Path) -> dict[str, str]:
    """扫描 docs/ 下所有 .md，返回 {相对路径: md5}，跳过红线文档。"""
    result: dict[str, str] = {}
    for p in sorted(docs_dir.rglob("*.md")):
        rel = p.relative_to(docs_dir).as_posix()
        if is_sensitive(rel):
            print(f"[跳过红线] {rel}")
            continue
        result[rel] = md5_of_file(p)
    return result


def load_baseline(baseline_path: Path) -> dict[str, str]:
    if baseline_path.exists():
        return json.loads(baseline_path.read_text(encoding="utf-8"))
    return {}


def save_baseline(baseline_path: Path, baseline: dict[str, str]) -> None:
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text(
        json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="WeKnora docs 增量同步")
    parser.add_argument("--docs-dir", default="docs", help="docs 目录（相对或绝对）")
    parser.add_argument(
        "--baseline", default="data/weknora_sync_baseline.json", help="基线文件路径"
    )
    parser.add_argument("--dry-run", action="store_true", help="只检测不执行")
    args = parser.parse_args()

    base_url = os.environ.get("WEKNORA_BASE_URL", "http://localhost:8090")
    email = os.environ.get("WEKNORA_EMAIL", "admin@example.com")
    password = os.environ.get("WEKNORA_PASSWORD", "")
    kb_id = os.environ.get("WEKNORA_KB_ID", "")

    docs_dir = Path(args.docs_dir).resolve()
    baseline_path = Path(args.baseline).resolve()

    if not docs_dir.is_dir():
        print(f"错误：docs 目录不存在 {docs_dir}", file=sys.stderr)
        return 1

    # 1. 扫描当前 docs
    current = scan_docs(docs_dir)

    # 2. 读基线
    baseline = load_baseline(baseline_path)

    # 3. 计算差异
    added = {k: v for k, v in current.items() if k not in baseline}
    modified = {k: v for k, v in current.items() if k in baseline and baseline[k] != v}
    removed = [k for k in baseline if k not in current]

    print(f"=== 变更检测 ===")
    print(f"新增: {len(added)} 篇, 修改: {len(modified)} 篇, 删除: {len(removed)} 篇")
    for k in sorted(added):
        print(f"  + {k}")
    for k in sorted(modified):
        print(f"  ~ {k}")
    for k in sorted(removed):
        print(f"  - {k}")

    if not added and not modified and not removed:
        print("无变更，跳过同步。")
        return 0

    if args.dry_run:
        print("--dry-run，不执行实际同步。")
        return 0

    # 4. 同步前校验凭证
    if not password:
        print("错误：缺少 WEKNORA_PASSWORD 环境变量", file=sys.stderr)
        return 1
    if not kb_id:
        print("错误：缺少 WEKNORA_KB_ID 环境变量", file=sys.stderr)
        return 1

    client = WeKnoraClient(base_url, email, password, kb_id)
    client.login()
    print(f"\n=== 登录成功，开始同步到知识库 {kb_id} ===")

    # 现有文档 title→[ids] 映射
    existing = client.list_documents()
    print(f"知识库现有文档 {sum(len(v) for v in existing.values())} 篇（{len(existing)} 个 title）")

    def delete_by_rel(rel: str) -> None:
        """按相对路径或纯文件名删除知识库中匹配的所有旧文档。"""
        candidates = [rel, Path(rel).name]
        deleted_any = False
        for key in candidates:
            for doc_id in existing.get(key, []):
                client.delete_document(doc_id)
                print(f"[删旧] {rel} (id={doc_id}, title={key})")
                deleted_any = True
        if deleted_any:
            time.sleep(1)  # 等异步删除生效，避免后续上传撞 409

    def upload_with_retry(file_path: Path, rel: str, retries: int = 3) -> str:
        """上传，遇 409（文件重复）等待后重试。"""
        for attempt in range(retries):
            try:
                return client.upload_document(file_path, rel)
            except requests.HTTPError as e:
                if e.response is not None and e.response.status_code == 409 and attempt < retries - 1:
                    print(f"[409冲突] {rel}，等待 {2 ** attempt}s 后重试...")
                    time.sleep(2 ** attempt)
                    continue
                raise
        raise RuntimeError(f"上传 {rel} 重试耗尽")

    new_baseline = dict(baseline)

    # 处理删除
    for rel in removed:
        try:
            delete_by_rel(rel)
            del new_baseline[rel]
            print(f"[删除] {rel}")
        except Exception as e:
            print(f"[删除失败] {rel}: {e}", file=sys.stderr)

    # 处理新增 + 修改（都走「删旧传新」）
    for rel, h in {**added, **modified}.items():
        file_path = docs_dir / rel
        try:
            delete_by_rel(rel)
            new_id = upload_with_retry(file_path, rel)
            print(f"[上传] {rel} → id={new_id}")
            new_baseline[rel] = h
        except Exception as e:
            print(f"[同步失败] {rel}: {e}", file=sys.stderr)

    # 5. 保存基线
    save_baseline(baseline_path, new_baseline)
    print(f"\n=== 同步完成，基线已更新到 {baseline_path} ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
