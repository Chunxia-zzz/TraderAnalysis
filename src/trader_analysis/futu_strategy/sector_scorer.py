"""板块温度与轮动定位（spec 006）。

与指数温度**同算法、同阈值、同表**，但独立成模块，理由：

- 指数温度已被 5 个接口、3 个测试文件依赖，在 `market_scorer.py` 里加板块分支
  会让「指数 vs 板块」的差异散落在同一文件，回归风险高
- 板块不参与恐慌加成、不进温度页、不参与温差（温差已于 spec 005 下线）

口径要点：

- 温度三维 50/35/15、阈值 ATH 15% / MA200 ±15%，与宽基指数**完全共用**（FR-004）。
  代价是波动大的板块（XLK/XLE）系统性偏高、波动小的（XLP/XLU）偏低；
  换来的是板块温度可与指数温度直接比大小。
- 相对强度 `RS = 板块收盘 / SPY 收盘`，输出 20 日变化率（FR-008/009）。
- RS **不参与温度评分**（FR-010），只在展示层与温度组合成四象限。
- 四象限阈值（温度 60、RS20 的 0 轴）只在本模块定义一次（FR-013）。
"""

import logging

import pandas as pd

from trader_analysis.futu_strategy import market_clock, storage
from trader_analysis.futu_strategy.market_scorer import (
    _INDEX_WEIGHTS,
    NEUTRAL_SCORE,
    _map_position,
    _map_status,
    _safe_score,
    _score_asset_daily,
    _score_asset_price_position,
    _score_asset_weekly,
)

logger = logging.getLogger(__name__)

# ── 11 个 GICS 一级行业的 SPDR ETF ────────────────────────────────────────────
# 顺序即接口返回顺序。富途不提供行业指数本身行情，全部用 ETF 代理，
# 与 6 个宽基指数（INDEX_KEYS）同一处理方式。

SECTOR_CONFIGS: dict[str, dict] = {
    "XLK": {
        "label": "科技",
        "code_daily": "US.XLK",
        "code_weekly": "US.XLK",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLF": {
        "label": "金融",
        "code_daily": "US.XLF",
        "code_weekly": "US.XLF",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLV": {
        "label": "医疗",
        "code_daily": "US.XLV",
        "code_weekly": "US.XLV",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLY": {
        "label": "可选消费",
        "code_daily": "US.XLY",
        "code_weekly": "US.XLY",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLP": {
        "label": "日常消费",
        "code_daily": "US.XLP",
        "code_weekly": "US.XLP",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLE": {
        "label": "能源",
        "code_daily": "US.XLE",
        "code_weekly": "US.XLE",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": "能源属高波动周期行业，与宽基共用阈值，绝对水平不可直接比较",
    },
    "XLI": {
        "label": "工业",
        "code_daily": "US.XLI",
        "code_weekly": "US.XLI",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLB": {
        "label": "原材料",
        "code_daily": "US.XLB",
        "code_weekly": "US.XLB",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": "原材料属周期行业，与宽基共用阈值，绝对水平不可直接比较",
    },
    "XLU": {
        "label": "公用事业",
        "code_daily": "US.XLU",
        "code_weekly": "US.XLU",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLRE": {
        "label": "房地产",
        "code_daily": "US.XLRE",
        "code_weekly": "US.XLRE",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
    "XLC": {
        "label": "通信服务",
        "code_daily": "US.XLC",
        "code_weekly": "US.XLC",
        "ath_drawdown_zero": 0.15,
        "ma200_range": 0.15,
        "note": None,
    },
}

SECTOR_KEYS: tuple[str, ...] = (
    "XLK",
    "XLF",
    "XLV",
    "XLY",
    "XLP",
    "XLE",
    "XLI",
    "XLB",
    "XLU",
    "XLRE",
    "XLC",
)

SECTOR_CODES: frozenset[str] = frozenset(cfg["code_daily"] for cfg in SECTOR_CONFIGS.values())

# 板块温度历史起点，与指数温度一致（FR-007）
SECTOR_HISTORY_START = "2025-01-01"

# 四象限判定阈值 —— 只在这里定义一次（FR-013）
QUADRANT_TEMP_THRESHOLD = 60.0
QUADRANT_RS_WINDOW = 20

# RS 计算需要的 SPY 日线根数（够算 20 日变化即可，无需长历史）
_SPY_READ_LIMIT = 400


# ── 位置与相对强度 ────────────────────────────────────────────────────────────


def _compute_position_fields(daily_df: pd.DataFrame) -> dict:
    """MA50 / MA200 相关的位置字段（用户主要观测项，spec FR-011）。

    ATH 回撤与 52 周位置不在这里重算 —— 直接复用 `_score_asset_price_position`
    的 breakdown，避免同一指标两套实现。
    """
    closes = daily_df["close"].dropna()
    if closes.empty:
        return {
            "vs_ma50_pct": None,
            "vs_ma200_pct": None,
            "ma50_above_ma200": None,
        }

    current = float(closes.iloc[-1])
    ma50 = float(closes.tail(50).mean()) if len(closes) >= 50 else None
    ma200 = float(closes.tail(200).mean()) if len(closes) >= 200 else None

    return {
        "vs_ma50_pct": round((current / ma50 - 1) * 100, 2) if ma50 else None,
        "vs_ma200_pct": round((current / ma200 - 1) * 100, 2) if ma200 else None,
        "ma50_above_ma200": (bool(ma50 > ma200) if (ma50 and ma200) else None),
    }


def _compute_rs_series(daily_df: pd.DataFrame, spy_df: pd.DataFrame) -> pd.Series:
    """`RS = 板块收盘 / SPY 收盘`，按日期取交集。

    比值本身是绝对水平（取决于归一化基准），因此只用于算**变化率**。
    """
    if daily_df.empty or spy_df.empty:
        return pd.Series(dtype="float64")

    sector = daily_df.set_index("date")["close"]
    spy = spy_df.set_index("date")["close"]
    common = sector.index.intersection(spy.index)
    if len(common) == 0:
        return pd.Series(dtype="float64")
    return (sector.loc[common] / spy.loc[common]).dropna()


def _rs_change_20d(rs: pd.Series, window: int = QUADRANT_RS_WINDOW) -> float | None:
    """RS 的最近 `window` 日变化率（%）。点数不足返回 None（FR-023），不得用 0 代替。"""
    if rs is None or len(rs) < window + 1:
        return None
    base = float(rs.iloc[-(window + 1)])
    if base == 0:
        return None
    return round((float(rs.iloc[-1]) / base - 1) * 100, 2)


def _classify_quadrant(temperature: float | None, rs_change: float | None) -> dict:
    """四象限判定。阈值只在这里定义（FR-012 / FR-013）。"""
    if temperature is None or rs_change is None:
        return {"key": "unknown", "label": "数据不足"}

    if temperature >= QUADRANT_TEMP_THRESHOLD:
        if rs_change > 0:
            return {"key": "oversold_improving", "label": "超卖转强"}
        return {"key": "oversold_weakening", "label": "超卖走弱"}

    if rs_change > 0:
        return {"key": "strong_improving", "label": "强势跑赢"}
    return {"key": "strong_weakening", "label": "强势转弱"}


# ── 单板块温度 ────────────────────────────────────────────────────────────────


def _sector_insufficient(key: str, score_date: str, reason: str) -> dict:
    """数据不足时的降级结果：不伪造中性分（FR-022）。"""
    cfg = SECTOR_CONFIGS[key]
    return {
        "key": key,
        "code": cfg["code_daily"],
        "label": cfg["label"],
        "date": score_date,
        "note": cfg.get("note"),
        "data_insufficient": True,
        "reason": reason,
        "composite_score": None,
        "target_position_pct": None,
        "market_status": "数据不足",
        "action_suggestion": "—",
        "extreme_triggered": False,
        "extreme_level": "none",
        "leverage_tool": "none",
        "vs_ma50_pct": None,
        "vs_ma200_pct": None,
        "ma50_above_ma200": None,
        "ath_drawdown_pct": None,
        "pos_52w": None,
        "rs_change_20d": None,
        "quadrant": {"key": "unknown", "label": "数据不足"},
        "dimensions": [],
        "indicators": {},
        "detail": {"error": reason},
    }


def compute_sector_temperature(key: str, spy_df: pd.DataFrame | None = None) -> dict | None:
    """计算单个板块的温度 + 位置 + RS + 象限。

    Parameters
    ----------
    key     : SECTOR_KEYS 之一
    spy_df  : SPY 日线；批量调用时由外层传一次，避免 11 次重复查询

    Returns
    -------
    完整快照；未知 key 返回 None；数据不足返回 `data_insufficient=True` 的记录。
    """
    cfg = SECTOR_CONFIGS.get(key)
    if not cfg:
        logger.warning(f"未知板块 key: {key}")
        return None

    daily_df = storage.query_recent(cfg["code_daily"], "1d", limit=300)
    weekly_df = storage.query_recent(cfg["code_weekly"], "1w", limit=60)

    if daily_df.empty:
        return _sector_insufficient(key, "", f"{cfg['code_daily']} 日线数据为空")

    score_date = str(daily_df.iloc[-1].get("date", ""))

    # 少于 200 根 MA200 无法计算 → 温度会失真，直接降级（FR-022）
    if len(daily_df) < 200:
        return _sector_insufficient(
            key, score_date, f"{cfg['code_daily']} 仅 {len(daily_df)} 根日线，不足 200 根"
        )

    daily_tech = _safe_score(
        _score_asset_daily, daily_df, cfg, dimension_name=f"{key} 日线技术面"
    )
    if weekly_df.empty:
        weekly_tech = {"score": NEUTRAL_SCORE, "breakdown": {}}
        logger.warning(f"{key} 周线数据为空，周线维度按中性 50 计")
    else:
        weekly_tech = _safe_score(
            _score_asset_weekly, weekly_df, cfg, dimension_name=f"{key} 周线技术面"
        )
    price_pos = _safe_score(
        _score_asset_price_position, daily_df, cfg, dimension_name=f"{key} 价格位置"
    )

    composite = (
        daily_tech["score"] * _INDEX_WEIGHTS["daily_tech"]
        + weekly_tech["score"] * _INDEX_WEIGHTS["weekly_tech"]
        + price_pos["score"] * _INDEX_WEIGHTS["price_pos"]
    )

    last = daily_df.iloc[-1]
    daily_rsi = float(last.get("rsi6", 50))
    weekly_rsi = weekly_tech["breakdown"].get("weekly_rsi")

    heavy_extreme = (
        composite >= 85
        and daily_rsi < 30
        and weekly_rsi is not None
        and weekly_rsi < 30
    )
    light_extreme = composite >= 75 and not heavy_extreme
    extreme_level = "heavy" if heavy_extreme else ("light" if light_extreme else "none")

    target_position = _map_position(composite, heavy_extreme, light_extreme)
    leverage_tool = "none"
    if target_position > 100:
        leverage_tool = "margin + OTM_call"
    elif target_position > 90:
        leverage_tool = "margin"

    market_status, action_suggestion = _map_status(composite)

    position = _compute_position_fields(daily_df)

    if spy_df is None:
        spy_df = storage.query_recent("US.SPY", "1d", limit=_SPY_READ_LIMIT)
    rs = _compute_rs_series(daily_df, spy_df)
    rs_change = _rs_change_20d(rs)

    detail: dict = {}
    for dim in (daily_tech, weekly_tech, price_pos):
        detail.update(dim.get("breakdown", {}))

    return {
        "key": key,
        "code": cfg["code_daily"],
        "label": cfg["label"],
        "date": score_date,
        "note": cfg.get("note"),
        "data_insufficient": False,
        "composite_score": round(composite, 1),
        "target_position_pct": round(target_position, 1),
        "market_status": market_status,
        "action_suggestion": action_suggestion,
        "extreme_triggered": bool(heavy_extreme or light_extreme),
        "extreme_level": extreme_level,
        "leverage_tool": leverage_tool,
        **position,
        "ath_drawdown_pct": round(price_pos["breakdown"].get("ath_drawdown", 0) * 100, 2),
        "pos_52w": price_pos["breakdown"].get("pos_52w"),
        "rs_change_20d": rs_change,
        "quadrant": _classify_quadrant(round(composite, 1), rs_change),
        "dimensions": [
            {
                "key": "daily_tech",
                "label": "日线技术面",
                "score": round(daily_tech["score"], 1),
                "weight": _INDEX_WEIGHTS["daily_tech"],
            },
            {
                "key": "weekly_tech",
                "label": "周线技术面",
                "score": round(weekly_tech["score"], 1),
                "weight": _INDEX_WEIGHTS["weekly_tech"],
            },
            {
                "key": "price_position",
                "label": "价格位置",
                "score": round(price_pos["score"], 1),
                "weight": _INDEX_WEIGHTS["price_pos"],
            },
        ],
        "indicators": {
            "price": round(float(last["close"]), 2),
            "daily_rsi": round(daily_rsi, 1),
            "weekly_rsi": round(float(weekly_rsi), 1) if weekly_rsi is not None else None,
            "ma200_dev": price_pos["breakdown"].get("ma200_dev"),
            "ath_drawdown": price_pos["breakdown"].get("ath_drawdown"),
            "pos_52w": price_pos["breakdown"].get("pos_52w"),
        },
        "detail": detail,
    }


# ── 聚合 ──────────────────────────────────────────────────────────────────────


_SECTOR_NOTES = {
    "temperature": "温度越高 = 越恐慌 = 均值回归空间越大；与宽基指数同算法、同阈值",
    "rs": "RS = 板块 / SPY，20 日变化为正表示资金在流入、跑赢大盘",
    "quadrant": (
        f"阈值：温度 {QUADRANT_TEMP_THRESHOLD:.0f} / RS{QUADRANT_RS_WINDOW} 的 0 轴；"
        "象限判定在后端统一完成，前端不重算"
    ),
    "threshold_shared": (
        "板块与宽基共用同一套阈值（ATH 15% / MA200 ±15%），"
        "波动大的板块（能源/原材料/科技）会系统性偏高、防御类偏低"
    ),
}


def compute_sector_rotation() -> dict:
    """11 个板块的最新快照 + 广度 + 口径说明。

    温度实时计算（不依赖表里是否已回算），保证与 K 线同步。
    """
    spy_df = storage.query_recent("US.SPY", "1d", limit=_SPY_READ_LIMIT)

    sectors: list[dict] = []
    for key in SECTOR_KEYS:
        item = compute_sector_temperature(key, spy_df=spy_df)
        if item:
            sectors.append(item)

    valid = [s for s in sectors if not s.get("data_insufficient")]
    above = sum(1 for s in valid if (s.get("vs_ma200_pct") or 0) > 0)

    dates = [s["date"] for s in valid if s.get("date")]
    return {
        "date": max(dates) if dates else "",
        "sectors": sectors,
        "breadth": {"ma200_above": above, "total": len(valid)},
        "notes": _SECTOR_NOTES,
        # 排序：温度降序，作为表格与散点的默认顺序
        "ranking": [
            {"key": s["key"], "label": s["label"], "composite_score": s["composite_score"]}
            for s in sorted(
                valid, key=lambda x: x["composite_score"], reverse=True
            )
        ],
    }


def calculate_sector_temperatures() -> dict:
    """计算 11 个板块**最新一天**的温度并落库（幂等），返回快照。

    与 `compute_sector_rotation` 的区别：后者只算不写，供 API 实时读取；
    本函数是日更流程的入口，把最新行写入 `market_temp_split`（`kind='sector'`）。
    """
    storage.init_db()
    rotation = compute_sector_rotation()
    for item in rotation["sectors"]:
        if item.get("data_insufficient"):
            continue
        storage.upsert_market_temp_split(
            item["date"], item["code"], item, kind="sector"
        )
    return rotation


def compute_breadth_history(start_date: str | None = None) -> dict:
    """广度历史（0~11）+ SPY 收盘序列，供前端双 Y 轴叠加。

    广度取自 `market_temp_split`（回算时写入 `ma200_dev`），SPY 取 K 线表。
    """
    floor = start_date or SECTOR_HISTORY_START
    breadth_rows = storage.query_sector_breadth_history(start_date=floor)

    spy_df = storage.query_recent("US.SPY", "1d", limit=1500)
    spy_points = [
        {"date": str(row["date"]), "close": round(float(row["close"]), 2)}
        for _, row in spy_df.iterrows()
        if str(row["date"]) >= floor
    ]

    return {
        "start": floor,
        "breadth": breadth_rows,
        "spy": spy_points,
        "total": len(SECTOR_KEYS),
    }


# ── 历史回算 ──────────────────────────────────────────────────────────────────


def _sector_history_points(
    key: str,
    daily_all: pd.DataFrame,
    weekly_all: pd.DataFrame,
    start_idx: int,
) -> list[dict]:
    """单板块的滑窗历史点（含位置字段，供广度历史使用）。"""
    cfg = SECTOR_CONFIGS[key]
    dates = [str(d) for d in daily_all["date"]]
    points: list[dict] = []

    for i in range(start_idx, len(dates)):
        daily_df = daily_all.iloc[: i + 1]
        current_date = dates[i]
        weekly_df = market_clock.filter_week_closed(weekly_all, current_date)

        try:
            dt = _safe_score(_score_asset_daily, daily_df, cfg, dimension_name="")
            wt = (
                _safe_score(_score_asset_weekly, weekly_df, cfg, dimension_name="")
                if not weekly_df.empty
                else {"score": NEUTRAL_SCORE, "breakdown": {}}
            )
            pp = _safe_score(_score_asset_price_position, daily_df, cfg, dimension_name="")

            composite = (
                dt["score"] * _INDEX_WEIGHTS["daily_tech"]
                + wt["score"] * _INDEX_WEIGHTS["weekly_tech"]
                + pp["score"] * _INDEX_WEIGHTS["price_pos"]
            )

            daily_rsi = float(daily_df.iloc[-1].get("rsi6", 50))
            weekly_rsi = wt["breakdown"].get("weekly_rsi")
            heavy = (
                composite >= 85
                and daily_rsi < 30
                and weekly_rsi is not None
                and weekly_rsi < 30
            )
            light = composite >= 75 and not heavy

            points.append(
                {
                    "date": current_date,
                    "composite_score": round(composite, 1),
                    "target_position_pct": round(_map_position(composite, heavy, light), 1),
                    "ma200_dev": pp["breakdown"].get("ma200_dev"),
                    "ath_drawdown": pp["breakdown"].get("ath_drawdown"),
                    "pos_52w": pp["breakdown"].get("pos_52w"),
                }
            )
        except Exception as exc:  # noqa: BLE001 - 单日失败不该中断整条序列
            logger.debug(f"sector history {key} {current_date}: {exc}")

    return points


def backfill_sector_temperatures(
    start_date: str | None = None,
    days: int | None = None,
) -> int:
    """回算 11 个板块的历史温度并落库（`kind='sector'`），返回写入行数。

    写 `ma200_dev` / `ath_drawdown` / `pos_52w` 三个字段，广度历史依赖它们。
    幂等：同一 (date, code) 覆盖写。
    """
    storage.init_db()

    written = 0
    for key in SECTOR_KEYS:
        cfg = SECTOR_CONFIGS[key]
        daily_all = storage.query_recent(cfg["code_daily"], "1d", limit=1200)
        weekly_all = storage.query_recent(cfg["code_weekly"], "1w", limit=400)
        if daily_all.empty:
            logger.warning(f"{key} 日线为空，跳过回算")
            continue

        dates = [str(d) for d in daily_all["date"]]
        if days is not None:
            start_idx = max(0, len(dates) - int(days))
        else:
            floor = start_date or SECTOR_HISTORY_START
            start_idx = next((i for i, d in enumerate(dates) if d >= floor), None)
            if start_idx is None:
                continue

        points = _sector_history_points(key, daily_all, weekly_all, start_idx)
        for point in points:
            storage.upsert_market_temp_split_point(
                key,
                point,
                kind="sector",
                indicators={
                    "ma200_dev": point.get("ma200_dev"),
                    "ath_drawdown": point.get("ath_drawdown"),
                    "pos_52w": point.get("pos_52w"),
                },
            )
            written += 1

    logger.info(f"板块温度回算完成，写入 {written} 行")
    return written
