"""持久化存储层。

所有 SQL 集中在此文件，其他模块不直接写 SQL。
使用 SQLite 存储 K 线 + 指标数据和评分结果，通过文件解耦后端（写入）与 API（读取）。
"""

from __future__ import annotations

import json
import os
import sqlite3

import pandas as pd

from trader_analysis.futu_strategy import config

_CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS kline_indicators (
    code         TEXT NOT NULL,
    ktype        TEXT NOT NULL,
    date         TEXT NOT NULL,
    open         REAL,
    high         REAL,
    low          REAL,
    close        REAL,
    volume       REAL,
    turnover     REAL,
    ma5          REAL,
    ma10         REAL,
    ma20         REAL,
    ma60         REAL,
    ma120        REAL,
    ma200        REAL,
    ma250        REAL,
    rsi6         REAL,
    rsi12        REAL,
    rsi24        REAL,
    dif          REAL,
    dea          REAL,
    macd         REAL,
    boll_upper   REAL,
    boll_mid     REAL,
    boll_lower   REAL,
    vol_ma20     REAL,
    ema5         REAL,
    ema10        REAL,
    ema15        REAL,
    ema20        REAL,
    ema25        REAL,
    ema30        REAL,
    atr14        REAL,
    updated_at   TEXT,
    PRIMARY KEY (code, ktype, date)
);

CREATE INDEX IF NOT EXISTS idx_code_ktype_date
    ON kline_indicators(code, ktype, date);

CREATE TABLE IF NOT EXISTS score_results (
    code         TEXT NOT NULL,
    date         TEXT NOT NULL,
    total_score  INTEGER,
    signal       TEXT,
    breakdown    TEXT,
    updated_at   TEXT,
    PRIMARY KEY (code, date)
);

CREATE TABLE IF NOT EXISTS market_score (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    date                TEXT NOT NULL UNIQUE,
    composite_score     REAL NOT NULL,
    target_position_pct REAL NOT NULL,
    extreme_triggered   INTEGER DEFAULT 0,
    leverage_tool       TEXT DEFAULT 'none',
    daily_tech_score    REAL,
    weekly_tech_score   REAL,
    vol_score           REAL,
    price_score         REAL,
    volume_score        REAL,
    safe_haven_score    REAL,
    spy_price           REAL,
    qqq_price           REAL,
    gld_price           REAL,
    vix_value           REAL,
    spy_daily_rsi       REAL,
    qqq_daily_rsi       REAL,
    spy_weekly_rsi      REAL,
    qqq_weekly_rsi      REAL,
    spy_ma200_dev       REAL,
    qqq_ma200_dev       REAL,
    spy_vol_ratio       REAL,
    qqq_vol_ratio       REAL,
    created_at          TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS market_score_detail (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT NOT NULL UNIQUE,
    detail_json TEXT NOT NULL,
    created_at  TEXT DEFAULT (datetime('now'))
);

-- 2026-11-10 起：市场温度按指数拆分。market_score / market_score_detail 已冻结，
-- 只保留 2022-09-30 ~ 2026-11-09 的合并历史，不再写入（见 specs/003-split-market-temperature）。
CREATE TABLE IF NOT EXISTS market_temp_split (
    date                TEXT NOT NULL,
    code                TEXT NOT NULL,
    composite_score     REAL NOT NULL,
    target_position_pct REAL,
    extreme_triggered   INTEGER DEFAULT 0,
    extreme_level       TEXT DEFAULT 'none',
    leverage_tool       TEXT DEFAULT 'none',
    market_status       TEXT,
    action_suggestion   TEXT,
    daily_tech_score    REAL,
    weekly_tech_score   REAL,
    price_score         REAL,
    price               REAL,
    daily_rsi           REAL,
    weekly_rsi          REAL,
    ma200_dev           REAL,
    ath_drawdown        REAL,
    pos_52w             REAL,
    detail_json         TEXT,
    created_at          TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (date, code)
);

CREATE INDEX IF NOT EXISTS idx_market_temp_split_code_date
    ON market_temp_split (code, date);

CREATE TABLE IF NOT EXISTS fundamental_data (
    code               TEXT NOT NULL,
    date               TEXT NOT NULL,
    current_price      REAL,
    trailing_pe        REAL,
    forward_pe         REAL,
    trailing_eps       REAL,
    forward_eps        REAL,
    peg_ratio          REAL,
    price_to_book      REAL,
    ev_to_ebitda       REAL,
    revenue_growth     REAL,
    earnings_growth    REAL,
    revenue_per_share  REAL,
    target_mean        REAL,
    target_median      REAL,
    target_high        REAL,
    target_low         REAL,
    analyst_count      INTEGER,
    recommendation     TEXT,
    current_ratio      REAL,
    debt_to_equity     REAL,
    free_cashflow      REAL,
    operating_cashflow REAL,
    profit_margin      REAL,
    gross_margin       REAL,
    roe                REAL,
    market_cap         REAL,
    dividend_yield     REAL,
    beta               REAL,
    short_ratio        REAL,
    fundamental_score  REAL,
    valuation_signal   TEXT,
    breakdown          TEXT,
    updated_at         TEXT,
    PRIMARY KEY (code, date)
);

CREATE INDEX IF NOT EXISTS idx_fundamental_code_date
    ON fundamental_data(code, date);

CREATE TABLE IF NOT EXISTS position_state (
    code             TEXT PRIMARY KEY,
    stage            TEXT NOT NULL DEFAULT 'HOLD',
    total_qty        INTEGER NOT NULL DEFAULT 0,
    remaining_qty    INTEGER NOT NULL DEFAULT 0,
    avg_cost         REAL DEFAULT 0,
    entry_date       TEXT,
    last_signal      TEXT,
    last_signal_date TEXT,
    updated_at       TEXT
);

CREATE TABLE IF NOT EXISTS top_signal_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL,
    date        TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    strength    REAL,
    detail_json TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_top_signal_code_date
    ON top_signal_log(code, date);

CREATE TABLE IF NOT EXISTS bottom_signal_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL,
    date        TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    strength    REAL,
    detail_json TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_bottom_signal_code_date
    ON bottom_signal_log(code, date);

-- 利弗莫尔关键点信号（独立体系，不并入评分，也不与 top/bottom_signal_log 混用）
-- ⚠️ 与 top/bottom_signal_log 不同，此表建了 UNIQUE 索引：
--    重跑 scan-signals 时用 INSERT OR REPLACE，天然幂等，不会像那两张表一样翻倍。
CREATE TABLE IF NOT EXISTS livermore_signal_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL,
    date        TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    strength    REAL,
    pivotal     REAL,
    close       REAL,
    dist_pct    REAL,
    vol_ratio   REAL,
    tide        TEXT,
    wave        TEXT,
    context     TEXT,
    rs_60       REAL,
    is_leader   INTEGER,
    stop        REAL,
    detail_json TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_livermore_code_date_type
    ON livermore_signal_log(code, date, signal_type);

CREATE INDEX IF NOT EXISTS idx_livermore_date
    ON livermore_signal_log(date);
"""

# K 线 + 指标列（写入顺序）
_KLINE_COLS = [
    "date", "open", "high", "low", "close", "volume", "turnover",
    "ma5", "ma10", "ma20", "ma60", "ma120", "ma200", "ma250",
    "rsi6", "rsi12", "rsi24", "dif", "dea", "macd",
    "boll_upper", "boll_mid", "boll_lower", "vol_ma20",
    "ema5", "ema10", "ema15", "ema20", "ema25", "ema30",
    "atr14",
]


def _get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """建表（幂等），首次运行或数据库文件不存在时调用。"""
    conn = _get_conn()
    conn.executescript(_CREATE_TABLES_SQL)

    # 2026-11-14（spec 006）：market_temp_split 增加 kind 列，区分宽基指数与行业板块。
    # SQLite 不支持 `ADD COLUMN IF NOT EXISTS`，必须先查 PRAGMA 再决定是否 ALTER。
    # 已有行会按 DEFAULT 自动填 'index'，无需回填。
    existing = {row[1] for row in conn.execute("PRAGMA table_info(market_temp_split)")}
    if "kind" not in existing:
        conn.execute("ALTER TABLE market_temp_split ADD COLUMN kind TEXT DEFAULT 'index'")
    conn.commit()
    conn.close()


def batch_upsert(code: str, ktype: str, df: pd.DataFrame) -> int:
    """批量写入/更新 K 线 + 指标行，返回写入行数。"""
    conn = _get_conn()
    now = pd.Timestamp.now().isoformat()
    count = 0
    placeholders = ",".join(["?"] * (len(_KLINE_COLS) + 3))  # code, ktype, cols..., updated_at
    col_names = ",".join(["code", "ktype"] + _KLINE_COLS + ["updated_at"])
    sql = f"INSERT OR REPLACE INTO kline_indicators ({col_names}) VALUES ({placeholders})"

    # DataFrame 列名 → DB 列名映射
    # 支持两种输入：列名为 "date"（daily_update 已 rename）或 "timestamp"（原始 provider 输出）
    col_map = {}
    if "timestamp" in df.columns and "date" not in df.columns:
        col_map = {"date": "timestamp"}

    for _, row in df.iterrows():
        values = [code, ktype]
        for c in _KLINE_COLS:
            src = col_map.get(c, c)
            v = row.get(src)
            if pd.isna(v):
                values.append(None)
            elif isinstance(v, pd.Timestamp):
                values.append(v.strftime("%Y-%m-%d"))
            else:
                values.append(v)
        values.append(now)
        conn.execute(sql, values)
        count += 1

    conn.commit()
    conn.close()
    return count


def query_recent(code: str, ktype: str, limit: int = 250) -> pd.DataFrame:
    """读最近 N 根 K 线 + 指标，返回 DataFrame（日期升序）。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM kline_indicators WHERE code = ? AND ktype = ? "
        "ORDER BY date DESC LIMIT ?",
        (code, ktype, limit),
    ).fetchall()
    conn.close()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([dict(r) for r in reversed(rows)])


def get_latest_date(code: str, ktype: str) -> str | None:
    """查本地最新日期，无数据时返回 None。"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT MAX(date) AS max_date FROM kline_indicators WHERE code = ? AND ktype = ?",
        (code, ktype),
    ).fetchone()
    conn.close()
    return row["max_date"] if row else None


def query_range(code: str, ktype: str, days: int = 60) -> list[dict]:
    """按天数查询最近 N 根，返回 list[dict]（日期升序），供 API 层使用。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT date, open, high, low, close, volume, "
        "ma5, ma10, ma20, ma60, ma120, ma200, ma250, "
        "rsi6, rsi12, rsi24, dif, dea, macd, "
        "boll_upper, boll_mid, boll_lower, vol_ma20, "
        "ema5, ema10, ema15, ema20, ema25, ema30, atr14 "
        "FROM kline_indicators WHERE code = ? AND ktype = ? "
        "ORDER BY date DESC LIMIT ?",
        (code, ktype, days),
    ).fetchall()
    conn.close()
    return [dict(r) for r in reversed(rows)]


def query_latest(code: str, ktype: str) -> dict:
    """查最新一根 K 线 + 指标。"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM kline_indicators WHERE code = ? AND ktype = ? "
        "ORDER BY date DESC LIMIT 1",
        (code, ktype),
    ).fetchone()
    conn.close()
    return dict(row) if row else {}


def list_codes() -> list[str]:
    """列出所有已入库标的。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT DISTINCT code FROM kline_indicators ORDER BY code"
    ).fetchall()
    conn.close()
    return [r["code"] for r in rows]


def upsert_score(code: str, date: str, result: dict) -> None:
    """写入/更新评分结果。"""
    conn = _get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO score_results "
        "(code, date, total_score, signal, breakdown, updated_at) "
        "VALUES (?, ?, ?, ?, ?, datetime('now'))",
        (
            code,
            date,
            result["total_score"],
            result["signal"],
            json.dumps(result.get("breakdown", {}), ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()


def query_latest_score(code: str) -> dict:
    """查最新评分结果。"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM score_results WHERE code = ? ORDER BY date DESC LIMIT 1",
        (code,),
    ).fetchone()
    conn.close()
    if row:
        d = dict(row)
        d["breakdown"] = json.loads(d["breakdown"]) if d.get("breakdown") else {}
        return d
    return {}


def query_score_by_date(code: str, date: str) -> dict:
    """查指定日期的评分结果。"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM score_results WHERE code = ? AND date = ?",
        (code, date),
    ).fetchone()
    conn.close()
    if row:
        d = dict(row)
        d["breakdown"] = json.loads(d["breakdown"]) if d.get("breakdown") else {}
        return d
    return {}


def query_scores_overview(date: str | None = None) -> list[dict]:
    """查所有标的在指定日期的评分概览（不含 breakdown 明细）。

    如果 date 为 None，取每个标的最新评分日期的数据。
    返回按 total_score 降序排列。
    """
    conn = _get_conn()
    if date:
        rows = conn.execute(
            "SELECT code, date, total_score, signal FROM score_results "
            "WHERE date = ? ORDER BY total_score DESC",
            (date,),
        ).fetchall()
    else:
        # 每个标的取最新一条
        rows = conn.execute(
            "SELECT s.code, s.date, s.total_score, s.signal FROM score_results s "
            "INNER JOIN (SELECT code, MAX(date) as max_date FROM score_results GROUP BY code) m "
            "ON s.code = m.code AND s.date = m.max_date "
            "ORDER BY s.total_score DESC"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── 市场温度（Market Temperature）──────────────────────────────────────────────


def _upsert_market_temp_split_row(
    date: str,
    code: str,
    composite_score: float | None,
    target_position_pct: float | None,
    extreme_triggered: int = 0,
    extreme_level: str = "none",
    leverage_tool: str = "none",
    market_status: str | None = None,
    action_suggestion: str | None = None,
    daily_tech_score: float | None = None,
    weekly_tech_score: float | None = None,
    price_score: float | None = None,
    indicators: dict | None = None,
    detail_json: str | None = None,
    kind: str = "index",
) -> None:
    """单指数/单板块温度落库。同一 (date, code) 覆盖写，重复执行不产生新行（spec 003 FR-008）。"""
    ind = indicators or {}
    conn = _get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO market_temp_split "
        "(date, code, composite_score, target_position_pct, extreme_triggered, extreme_level, "
        "leverage_tool, market_status, action_suggestion, daily_tech_score, weekly_tech_score, "
        "price_score, price, daily_rsi, weekly_rsi, ma200_dev, ath_drawdown, pos_52w, detail_json, "
        "kind) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            date,
            code,
            composite_score,
            target_position_pct,
            extreme_triggered,
            extreme_level,
            leverage_tool,
            market_status,
            action_suggestion,
            daily_tech_score,
            weekly_tech_score,
            price_score,
            ind.get("price"),
            ind.get("daily_rsi"),
            ind.get("weekly_rsi"),
            ind.get("ma200_dev"),
            ind.get("ath_drawdown"),
            ind.get("pos_52w"),
            detail_json,
            kind,
        ),
    )
    conn.commit()
    conn.close()


def upsert_market_temp_split(date: str, code: str, result: dict, kind: str = "index") -> None:
    """写入一条完整的单指数/单板块温度记录（来自 compute_index_temperature / sector_scorer）。"""
    dims = {d["key"]: d["score"] for d in result.get("dimensions", [])}
    _upsert_market_temp_split_row(
        date=date,
        code=code,
        composite_score=result.get("composite_score"),
        target_position_pct=result.get("target_position_pct"),
        extreme_triggered=int(result.get("extreme_triggered", False)),
        extreme_level=result.get("extreme_level", "none"),
        leverage_tool=result.get("leverage_tool", "none"),
        market_status=result.get("market_status"),
        action_suggestion=result.get("action_suggestion"),
        daily_tech_score=dims.get("daily_tech"),
        weekly_tech_score=dims.get("weekly_tech"),
        price_score=dims.get("price_position"),
        indicators=result.get("indicators", {}),
        detail_json=json.dumps(result.get("detail", {}), ensure_ascii=False),
        kind=kind,
    )


def upsert_market_temp_split_point(
    index_key: str,
    point: dict,
    kind: str = "index",
    indicators: dict | None = None,
) -> None:
    """写入一条历史温度点（回算用）。

    `indicators` 可选：板块广度历史需要 `ma200_dev`，指数回算可留空。
    """
    if kind == "sector":
        from trader_analysis.futu_strategy.sector_scorer import SECTOR_CONFIGS

        cfg = SECTOR_CONFIGS.get(index_key, {})
    else:
        from trader_analysis.futu_strategy.market_scorer import _INDEX_CONFIGS

        cfg = _INDEX_CONFIGS.get(index_key, {})

    _upsert_market_temp_split_row(
        date=point["date"],
        code=cfg.get("code_daily", index_key),
        composite_score=point.get("composite_score"),
        target_position_pct=point.get("target_position_pct"),
        indicators=indicators,
        kind=kind,
    )


def query_latest_market_temp_split(kind: str = "index") -> list[dict]:
    """返回最新数据日的温度记录（每标的一条），按 code 升序。

    `kind='index'` 只返宽基指数（默认值，保持既有调用方行为不变）；
    `kind='sector'` 只返 11 个行业板块（spec 006）。

    ⚠️ MAX(date) 子查询也必须带 `kind` 过滤：否则某一类回算到更晚的日期时，
    另一类会查出空结果。
    """
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM market_temp_split "
        "WHERE kind = ? AND date = (SELECT MAX(date) FROM market_temp_split WHERE kind = ?) "
        "ORDER BY code",
        (kind, kind),
    ).fetchall()
    conn.close()
    result = []
    for row in rows:
        item = dict(row)
        item["extreme_triggered"] = bool(item.get("extreme_triggered"))
        if item.get("detail_json"):
            item["detail"] = json.loads(item["detail_json"])
        else:
            item["detail"] = {}
        item.pop("detail_json", None)
        item.pop("id", None)
        result.append(item)
    return result


def query_market_temp_split_history(
    start_date: str | None = None,
    code: str | None = None,
    end_date: str | None = None,
    kind: str | None = "index",
) -> list[dict]:
    """查拆分温度历史（日期升序）。

    `kind` 默认 `'index'`（既有调用方行为不变）；传 `'sector'` 查板块；传 `None` 查全部。
    """
    sql = (
        "SELECT date, code, composite_score, target_position_pct, extreme_level, market_status "
        "FROM market_temp_split WHERE 1=1"
    )
    params: list = []
    if kind is not None:
        sql += " AND kind = ?"
        params.append(kind)
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND date <= ?"
        params.append(end_date)
    if code:
        sql += " AND code = ?"
        params.append(code)
    sql += " ORDER BY date ASC, code ASC"

    conn = _get_conn()
    rows = conn.execute(sql, tuple(params)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def query_sector_breadth_history(start_date: str | None = None) -> list[dict]:
    """板块广度历史：每日「MA200 偏离为正」的板块个数（0~11）。

    只统计 `kind='sector'` 且 `ma200_dev IS NOT NULL` 的行。
    回算时若没写 `ma200_dev`，该日不会出现在结果里（不伪造 0）。
    """
    sql = (
        "SELECT date, "
        "SUM(CASE WHEN ma200_dev > 0 THEN 1 ELSE 0 END) AS above, "
        "COUNT(*) AS total "
        "FROM market_temp_split "
        "WHERE kind = 'sector' AND ma200_dev IS NOT NULL"
    )
    params: list = []
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    sql += " GROUP BY date ORDER BY date ASC"

    conn = _get_conn()
    rows = conn.execute(sql, tuple(params)).fetchall()
    conn.close()
    return [{"date": r[0], "above": int(r[1]), "total": int(r[2])} for r in rows]


def query_panic_composite_map() -> dict[str, float]:
    """个股评分「恐慌加成」的唯一取数入口（按日期）。

    优先取拆分表中 **SPY 与 QQQ 两指数**的算术平均（与拆分前合并值等价，spec 003 FR-016），
    拆分表没有的日期（2025-01-01 以前）回落到冻结的 market_score。

    ⚠️ **必须限定 `code IN ('US.SPY','US.QQQ')`**：2026-11-14 指数扩到 6 个后，
    不加限定的 `AVG(composite_score)` 会把 DIA/IWM/SOXX/RSP 一起算进去，
    均值从 59.3 掉到 54.3，全池 `total_score` 会被静默拉低（spec 004 SC-007 就是抓这个）。
    """
    conn = _get_conn()
    split_rows = conn.execute(
        "SELECT date, AVG(composite_score) FROM market_temp_split "
        "WHERE code IN ('US.SPY', 'US.QQQ') GROUP BY date"
    ).fetchall()
    legacy_rows = conn.execute(
        "SELECT date, composite_score FROM market_score"
    ).fetchall()
    conn.close()

    merged: dict[str, float] = {d: float(v) for d, v in legacy_rows if v is not None}
    merged.update({d: float(v) for d, v in split_rows if v is not None})
    return merged


def query_latest_panic_composite() -> float | None:
    """最新一天的恐慌加成输入值（拆分平均优先，回落旧合并值）。"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT AVG(composite_score) FROM market_temp_split "
        "WHERE code IN ('US.SPY', 'US.QQQ') AND kind = 'index' "
        "AND date = (SELECT MAX(date) FROM market_temp_split WHERE kind = 'index')"
    ).fetchone()
    if not row or row[0] is None:
        row = conn.execute(
            "SELECT composite_score FROM market_score ORDER BY date DESC LIMIT 1"
        ).fetchone()
    conn.close()
    return float(row[0]) if row and row[0] is not None else None


# ── 基本面数据 (Fundamental) ──────────────────────────────────────────────────


def upsert_fundamental(code: str, date: str, data: dict) -> None:
    """写入/更新基本面数据记录。"""
    conn = _get_conn()
    breakdown_json = json.dumps(data.get("breakdown", {}), ensure_ascii=False)
    conn.execute(
        "INSERT OR REPLACE INTO fundamental_data "
        "(code, date, current_price, trailing_pe, forward_pe, trailing_eps, forward_eps, "
        "peg_ratio, price_to_book, ev_to_ebitda, "
        "revenue_growth, earnings_growth, revenue_per_share, "
        "target_mean, target_median, target_high, target_low, analyst_count, recommendation, "
        "current_ratio, debt_to_equity, free_cashflow, operating_cashflow, "
        "profit_margin, gross_margin, roe, "
        "market_cap, dividend_yield, beta, short_ratio, "
        "fundamental_score, valuation_signal, breakdown, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,"
        "?,datetime('now'))",
        (
            code, date,
            data.get("current_price"),
            data.get("trailing_pe"), data.get("forward_pe"),
            data.get("trailing_eps"), data.get("forward_eps"),
            data.get("peg_ratio"), data.get("price_to_book"), data.get("ev_to_ebitda"),
            data.get("revenue_growth"), data.get("earnings_growth"), data.get("revenue_per_share"),
            data.get("target_mean"), data.get("target_median"),
            data.get("target_high"), data.get("target_low"),
            data.get("analyst_count"), data.get("recommendation"),
            data.get("current_ratio"), data.get("debt_to_equity"),
            data.get("free_cashflow"), data.get("operating_cashflow"),
            data.get("profit_margin"), data.get("gross_margin"), data.get("roe"),
            data.get("market_cap"), data.get("dividend_yield"),
            data.get("beta"), data.get("short_ratio"),
            data.get("fundamental_score"), data.get("valuation_signal"),
            breakdown_json,
        ),
    )
    conn.commit()
    conn.close()


def query_latest_fundamental(code: str) -> dict | None:
    """查某标的最新基本面数据。"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM fundamental_data WHERE code = ? ORDER BY date DESC LIMIT 1",
        (code,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["breakdown"] = json.loads(d["breakdown"]) if d.get("breakdown") else {}
    return d


def query_fundamentals_overview() -> list[dict]:
    """查所有标的最新基本面评分概览，按分数降序。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT f.code, f.date, f.fundamental_score, f.valuation_signal, "
        "f.forward_pe, f.target_mean, f.current_price, f.recommendation "
        "FROM fundamental_data f "
        "INNER JOIN (SELECT code, MAX(date) as max_date FROM fundamental_data GROUP BY code) m "
        "ON f.code = m.code AND f.date = m.max_date "
        "ORDER BY f.fundamental_score DESC"
    ).fetchall()
    conn.close()
    results = []
    for r in rows:
        d = dict(r)
        # 计算 target_upside
        if d.get("target_mean") and d.get("current_price") and d["current_price"] > 0:
            d["target_upside"] = round(
                (d["target_mean"] - d["current_price"]) / d["current_price"], 4
            )
        else:
            d["target_upside"] = None
        results.append(d)
    return results


# ── 回测引擎查询 ─────────────────────────────────────────────────────────────


def query_all_scores(
    code: str, start_date: str | None = None, end_date: str | None = None
) -> list[dict]:
    """查询某股票在日期范围内的所有评分记录，按日期升序。"""
    conn = _get_conn()
    sql = "SELECT code, date, total_score, signal FROM score_results WHERE code = ?"
    params: list = [code]
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND date <= ?"
        params.append(end_date)
    sql += " ORDER BY date ASC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def query_close_prices(
    code: str, start_date: str | None = None, end_date: str | None = None
) -> dict[str, float]:
    """查询某股票日线收盘价，返回 {date: close} 字典。"""
    conn = _get_conn()
    sql = "SELECT date, close FROM kline_indicators WHERE code = ? AND ktype = '1d'"
    params: list = [code]
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND date <= ?"
        params.append(end_date)
    sql += " ORDER BY date ASC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return {r["date"]: float(r["close"]) for r in rows}


def query_price_and_ma(
    code: str,
    ma_col: str = "ma5",
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, dict]:
    """查询日线 close + 指定 MA，返回 {date: {"close": float, "ma": float}}。"""
    conn = _get_conn()
    sql = f"SELECT date, close, {ma_col} FROM kline_indicators WHERE code = ? AND ktype = '1d'"
    params: list = [code]
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND date <= ?"
        params.append(end_date)
    sql += " ORDER BY date ASC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return {
        r["date"]: {
            "close": float(r["close"]),
            "ma": float(r[ma_col]) if r[ma_col] else None,
        }
        for r in rows
    }


def query_ema_ribbon_data(
    code: str, start_date: str | None = None, end_date: str | None = None
) -> list[dict]:
    """查询日线 ema5, ema30, close，用于 EMA 飘带回测，返回按日期升序的列表。"""
    conn = _get_conn()
    sql = (
        "SELECT date, close, ema5, ema30 FROM kline_indicators WHERE code = ? "
        "AND ktype = '1d' AND ema5 IS NOT NULL AND ema30 IS NOT NULL"
    )
    params: list = [code]
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND date <= ?"
        params.append(end_date)
    sql += " ORDER BY date ASC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [
        {
            "date": r["date"],
            "close": float(r["close"]),
            "ema5": float(r["ema5"]),
            "ema30": float(r["ema30"]),
        }
        for r in rows
    ]


def query_trading_dates(
    code: str, start_date: str | None = None, end_date: str | None = None
) -> list[str]:
    """查询交易日历（从 kline 数据推导），返回日期列表升序。"""
    conn = _get_conn()
    sql = "SELECT DISTINCT date FROM kline_indicators WHERE code = ? AND ktype = '1d'"
    params: list = [code]
    if start_date:
        sql += " AND date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND date <= ?"
        params.append(end_date)
    sql += " ORDER BY date ASC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [r["date"] for r in rows]


# ── 顶背离信号日志 ────────────────────────────────────────────────────────────


def insert_top_signal(
    code: str, date: str, signal_type: str, strength: float, detail: dict
) -> None:
    """写入一条顶部信号记录。"""
    conn = _get_conn()
    conn.execute(
        "INSERT INTO top_signal_log (code, date, signal_type, strength, detail_json) "
        "VALUES (?, ?, ?, ?, ?)",
        (code, date, signal_type, strength, json.dumps(detail, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()


def query_top_signals(code: str, days: int = 30) -> list[dict]:
    """查询某标的最近 N 天的顶部信号历史，日期降序。

    已下线的 4H 交叉信号（`signal_type` 含 `4H`）不再返回——
    行仍在库里，只是读层过滤，见 `specs/002-remove-4h-cycle`。
    """
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, code, date, signal_type, strength, detail_json, created_at "
        "FROM top_signal_log WHERE code = ? AND signal_type NOT LIKE '%4H%' "
        "ORDER BY date DESC, id DESC LIMIT ?",
        (code, days * 5),  # 每天最多 5 个信号，多取一些
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["detail"] = json.loads(d["detail_json"]) if d.get("detail_json") else {}
        d.pop("detail_json", None)
        result.append(d)
    return result


def query_top_signals_all(days: int = 7) -> list[dict]:
    """查询所有标的最近 N 天内触发过的顶部信号，按日期降序（不含已下线的 4H 信号）。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, code, date, signal_type, strength, detail_json, created_at "
        "FROM top_signal_log WHERE date >= date('now', ?) AND signal_type NOT LIKE '%4H%' "
        "ORDER BY date DESC, strength DESC",
        (f"-{days} days",),
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["detail"] = json.loads(d["detail_json"]) if d.get("detail_json") else {}
        d.pop("detail_json", None)
        result.append(d)
    return result


# ── 底部信号日志 ────────────────────────────────────────────────────────────────


def insert_bottom_signal(
    code: str, date: str, signal_type: str, strength: float, detail: dict
) -> None:
    """写入一条底部信号记录。"""
    conn = _get_conn()
    conn.execute(
        "INSERT INTO bottom_signal_log (code, date, signal_type, strength, detail_json) "
        "VALUES (?, ?, ?, ?, ?)",
        (code, date, signal_type, strength, json.dumps(detail, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()


def query_bottom_signals(code: str, days: int = 30) -> list[dict]:
    """查询某标的最近 N 天的底部信号历史，日期降序（不含已下线的 4H 信号）。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, code, date, signal_type, strength, detail_json, created_at "
        "FROM bottom_signal_log WHERE code = ? AND signal_type NOT LIKE '%4H%' "
        "ORDER BY date DESC, id DESC LIMIT ?",
        (code, days * 7),  # 每天最多 7 个信号，多取一些
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["detail"] = json.loads(d["detail_json"]) if d.get("detail_json") else {}
        d.pop("detail_json", None)
        result.append(d)
    return result


def query_bottom_signals_all(days: int = 7) -> list[dict]:
    """查询所有标的最近 N 天内触发过的底部信号，按日期降序（不含已下线的 4H 信号）。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT id, code, date, signal_type, strength, detail_json, created_at "
        "FROM bottom_signal_log WHERE date >= date('now', ?) AND signal_type NOT LIKE '%4H%' "
        "ORDER BY date DESC, strength DESC",
        (f"-{days} days",),
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["detail"] = json.loads(d["detail_json"]) if d.get("detail_json") else {}
        d.pop("detail_json", None)
        result.append(d)
    return result


# ── 利弗莫尔关键点信号日志 ──────────────────────────────────────────────────────


def insert_livermore_signal(
    code: str,
    date: str,
    signal_type: str,
    strength: float,
    detail: dict,
) -> None:
    """写入一条利弗莫尔关键点信号。

    与 ``insert_top_signal`` / ``insert_bottom_signal`` 的区别：本表带
    ``UNIQUE(code, date, signal_type)`` + ``INSERT OR REPLACE``，**重跑幂等**，
    不会出现那两张表「重跑 scan-signals 信号翻倍」的问题。

    结构化列（pivotal/close/dist_pct/... ）自 ``detail`` 中提取，方便直接 SQL 排序筛选。
    """
    d = detail or {}
    conn = _get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO livermore_signal_log "
        "(code, date, signal_type, strength, pivotal, close, dist_pct, vol_ratio, "
        " tide, wave, context, rs_60, is_leader, stop, detail_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            code, date, signal_type, strength,
            d.get("pivotal"), d.get("close"), d.get("dist_pct"), d.get("vol_ratio"),
            d.get("tide"), d.get("wave"), d.get("context"), d.get("rs_60"),
            None if d.get("is_leader") is None else int(bool(d["is_leader"])),
            d.get("stop"),
            json.dumps(d, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()


def delete_livermore_signals(code: str | None = None, date: str | None = None) -> int:
    """按 code / date 删除利弗莫尔信号，返回删除行数（用于重算前清理）。"""
    sql = "DELETE FROM livermore_signal_log"
    conds, params = [], []
    if code:
        conds.append("code = ?")
        params.append(code)
    if date:
        conds.append("date = ?")
        params.append(date)
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    conn = _get_conn()
    cur = conn.execute(sql, params)
    n = cur.rowcount
    conn.commit()
    conn.close()
    return n


def query_livermore_signals(
    date: str | None = None,
    *,
    code: str | None = None,
    signal_type: str | None = None,
    limit: int = 2000,
) -> list[dict]:
    """查询利弗莫尔信号历史。

    date 为 None 时取库里最新一个有信号的日期；跨日期时按日期倒序。
    """
    conn = _get_conn()
    try:
        if date is None and code is None:
            row = conn.execute("SELECT MAX(date) AS d FROM livermore_signal_log").fetchone()
            date = row["d"] if row else None
            if not date:
                return []

        sql = (
            "SELECT id, code, date, signal_type, strength, pivotal, close, dist_pct, "
            "vol_ratio, tide, wave, context, rs_60, is_leader, stop, detail_json, created_at "
            "FROM livermore_signal_log"
        )
        conds, params = [], []
        if date:
            conds.append("date = ?")
            params.append(date)
        if code:
            conds.append("code = ?")
            params.append(code)
        if signal_type:
            conds.append("signal_type = ?")
            params.append(signal_type)
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        sql += " ORDER BY date DESC, strength DESC LIMIT ?"
        params.append(limit)

        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    out = []
    for r in rows:
        d = dict(r)
        d["detail"] = json.loads(d["detail_json"]) if d.get("detail_json") else {}
        d.pop("detail_json", None)
        out.append(d)
    return out


def query_livermore_dates(limit: int = 30) -> list[dict]:
    """列出有信号的日期及条数，日期降序。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT date, COUNT(*) AS n FROM livermore_signal_log "
        "GROUP BY date ORDER BY date DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── 持仓状态管理 ──────────────────────────────────────────────────────────────


def get_position_state(code: str) -> dict:
    """查询单只标的的持仓状态。无记录时返回默认 HOLD 状态。"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM position_state WHERE code = ?", (code,)
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return {
        "code": code,
        "stage": "HOLD",
        "total_qty": 0,
        "remaining_qty": 0,
        "avg_cost": 0.0,
        "entry_date": None,
        "last_signal": None,
        "last_signal_date": None,
        "updated_at": None,
    }


def upsert_position_state(
    code: str,
    stage: str,
    remaining_qty: int,
    total_qty: int | None = None,
    avg_cost: float | None = None,
    entry_date: str | None = None,
    last_signal: str | None = None,
    last_signal_date: str | None = None,
) -> None:
    """写入/更新持仓阶段。total_qty/avg_cost/entry_date 若为 None 则保留原值。"""
    conn = _get_conn()
    existing = conn.execute(
        "SELECT * FROM position_state WHERE code = ?", (code,)
    ).fetchone()

    now = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")

    if existing:
        ex = dict(existing)
        conn.execute(
            "UPDATE position_state SET stage=?, remaining_qty=?, total_qty=?, avg_cost=?, "
            "entry_date=?, last_signal=?, last_signal_date=?, updated_at=? WHERE code=?",
            (
                stage,
                remaining_qty,
                total_qty if total_qty is not None else ex["total_qty"],
                avg_cost if avg_cost is not None else ex["avg_cost"],
                entry_date if entry_date is not None else ex["entry_date"],
                last_signal if last_signal is not None else ex["last_signal"],
                last_signal_date if last_signal_date is not None else ex["last_signal_date"],
                now,
                code,
            ),
        )
    else:
        conn.execute(
            "INSERT INTO position_state "
            "(code, stage, total_qty, remaining_qty, avg_cost, entry_date, "
            "last_signal, last_signal_date, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, stage,
                total_qty or 0,
                remaining_qty,
                avg_cost or 0.0,
                entry_date, last_signal, last_signal_date, now,
            ),
        )
    conn.commit()
    conn.close()


def list_active_positions() -> list[dict]:
    """列出所有非 EMPTY 的持仓。"""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM position_state WHERE stage != 'EMPTY' ORDER BY code"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def reset_position_state(code: str) -> None:
    """清除持仓状态（手动重置用），设为 EMPTY。"""
    conn = _get_conn()
    now = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "UPDATE position_state SET stage='EMPTY', remaining_qty=0, updated_at=? WHERE code=?",
        (now, code),
    )
    conn.commit()
    conn.close()
