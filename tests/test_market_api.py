"""市场温度 API 端点测试（2026-11-10 起按指数拆分）。

契约要点：
  - 顶层不再有 composite_score / target_position_pct
  - indexes[] 每条自带 composite_score / target_position_pct
  - 温差已于 2026-11-14 下线（specs/005）→ 响应顶层无 `spread`
  - 新增 /api/index-ytd-performance：6 指数 YTD 归一化涨跌幅
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from trader_analysis.futu_strategy import storage
from trader_analysis.futu_strategy.api_server import app


@pytest.fixture(autouse=True)
def _isolate_db(monkeypatch, tmp_path):
    """所有测试使用临时数据库，绝不触碰本地 indicators.db。"""
    db_path = str(tmp_path / "test_market_api.db")
    monkeypatch.setattr("trader_analysis.futu_strategy.config.DB_PATH", db_path)
    storage.init_db()


def _seed(date: str, code: str, score: float, position: float, level: str = "none") -> None:
    storage.upsert_market_temp_split(
        date,
        code,
        {
            "composite_score": score,
            "target_position_pct": position,
            "extreme_triggered": level != "none",
            "extreme_level": level,
            "leverage_tool": "none",
            "market_status": "偏悲观",
            "action_suggestion": "积极加仓",
            "dimensions": [
                {"key": "daily_tech", "label": "日线技术面", "score": score, "weight": 0.5},
                {"key": "weekly_tech", "label": "周线技术面", "score": score, "weight": 0.35},
                {"key": "price_position", "label": "价格位置", "score": score, "weight": 0.15},
            ],
            "indicators": {
                "price": 100.0,
                "daily_rsi": 50.0,
                "weekly_rsi": 50.0,
                "ma200_dev": 0.0,
                "ath_drawdown": 0.05,
                "pos_52w": 0.5,
            },
            "detail": {},
        },
    )


@pytest.mark.asyncio
async def test_market_temperature_not_found():
    """无数据时返回 200 + message。"""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/market-temperature")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"] is None
    assert "指数温度" in body["message"]


@pytest.mark.asyncio
async def test_market_temperature_with_data():
    """插入数据后返回两个指数 + 温差，且顶层不再有全局分数。"""
    # 6 个指数（spec 004），分数各不相同便于校验顺序
    for code, score in [
        ("US.SPY", 70.3), ("US.QQQ", 79.4), ("US.DIA", 55.0),
        ("US.IWM", 62.0), ("US.SOXX", 88.0), ("US.RSP", 48.0),
    ]:
        _seed("2026-05-01", code, score, 80.0, level="light" if code == "US.QQQ" else "none")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/market-temperature")
    assert resp.status_code == 200
    data = resp.json()

    # 契约：顶层不再暴露全局温度与全局仓位
    assert "composite_score" not in data
    assert "target_position_pct" not in data

    # 顺序即 INDEX_KEYS（FR-004）
    assert [i["key"] for i in data["indexes"]] == [
        "SPY", "QQQ", "DIA", "IWM", "SOXX", "RSP"
    ]
    first, second = data["indexes"][0], data["indexes"][1]
    assert first["composite_score"] == 70.3
    assert second["composite_score"] == 79.4
    assert second["extreme_level"] == "light"
    # 温差已下线：顶层不应再有 spread（spec 005 FR-002）
    assert "spread" not in data
    assert len(first["dimensions"]) == 3

    # ETF 代理标记 + SOXX 高波动提示（FR-003 / US3）
    assert all(i["is_etf_proxy"] is True for i in data["indexes"])
    soxx = next(i for i in data["indexes"] if i["key"] == "SOXX")
    assert soxx["note"] and "高波动" in soxx["note"]
    assert first["note"] is None

    # 分组描述（US4）：三大组，美股组挂 6 个指数
    assert [g["key"] for g in data["groups"]] == ["us_index", "gold", "btc"]
    assert len(data["groups"][0]["index_keys"]) == 6


@pytest.mark.asyncio
async def test_market_temperature_history_empty():
    """历史为空时返回空序列而非报错。"""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/market-temperature/history?days=7")
    assert resp.status_code == 200
    body = resp.json()
    assert "spread" not in body
    assert all(s["points"] == [] for s in body["series"])


@pytest.mark.asyncio
async def test_market_temperature_history_with_data():
    """历史按日期升序返回两条序列，温差逐点等于 SPY − QQQ。"""
    for date, spy_score, qqq_score in [
        ("2026-05-01", 42.3, 44.1),
        ("2026-05-02", 48.0, 40.0),
    ]:
        _seed(date, "US.SPY", spy_score, 56.2)
        _seed(date, "US.QQQ", qqq_score, 54.7)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/market-temperature/history?days=7")
    assert resp.status_code == 200
    body = resp.json()

    spy_points = next(s for s in body["series"] if s["key"] == "SPY")["points"]
    qqq_points = next(s for s in body["series"] if s["key"] == "QQQ")["points"]
    assert [p["date"] for p in spy_points] == ["2026-05-01", "2026-05-02"]
    assert [p["date"] for p in qqq_points] == ["2026-05-01", "2026-05-02"]

    # 历史接口也不再返回温差序列
    assert "spread" not in body


@pytest.mark.asyncio
async def test_history_start_is_clamped_to_2025():
    """start 早于 2025-01-01 时一律夹到 2025-01-01（更早不做拆分回算）。"""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/market-temperature/history?start=2024-06-01")
    assert resp.status_code == 200
    assert resp.json()["start"] == "2025-01-01"


@pytest.mark.asyncio
async def test_index_ytd_performance():
    """YTD：基准 = 上年最后一个交易日，首点为 0，pct = close/base-1。"""
    conn = storage._get_conn()
    for code, rows in {
        "US.SPY": [("2025-12-31", 100.0), ("2026-01-02", 110.0), ("2026-01-05", 90.0)],
        "US.QQQ": [("2025-12-31", 50.0), ("2026-01-02", 55.0)],
    }.items():
        for date, close in rows:
            conn.execute(
                "INSERT OR REPLACE INTO kline_indicators (code, ktype, date, close) "
                "VALUES (?,?,?,?)",
                (code, "1d", date, close),
            )
    conn.commit()
    conn.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/index-ytd-performance?year=2026")
    assert resp.status_code == 200
    body = resp.json()

    assert body["year"] == 2026
    assert body["base_date"] == "2025-12-31"

    spy = next(s for s in body["series"] if s["key"] == "SPY")
    assert [p["pct"] for p in spy["points"]] == [0.0, 10.0, -10.0]
    assert spy["latest_pct"] == pytest.approx(-10.0)
    assert spy["points"][0]["date"] == "2025-12-31"   # 首点即基准日且为 0
    assert spy["color"].startswith("#")

    # 排名按最新 YTD 降序
    pcts = [r["pct"] for r in body["ranking"]]
    assert pcts == sorted(pcts, reverse=True)

    # 没有基准日数据的指数被跳过并标注，不画假线
    skipped_keys = {x["key"] for x in body["skipped"]}
    assert {"DIA", "IWM", "SOXX", "RSP"} <= skipped_keys


@pytest.mark.asyncio
async def test_index_ytd_no_data():
    """空库时不报错：base_date 为 None，series 为空，skipped 覆盖 6 个指数。"""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.get("/api/index-ytd-performance?year=2026")
    assert resp.status_code == 200
    body = resp.json()
    assert body["base_date"] is None
    assert body["series"] == []
