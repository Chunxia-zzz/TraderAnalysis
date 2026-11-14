"""板块温度与轮动（specs/006-sector-rotation）的专项测试。

覆盖 spec 的成功标准：
  SC-001  11 个板块温度可算出并落库（kind='sector'）
  SC-002  象限归类与（温度, RS20）一致
  SC-003  广度 = MA200 偏离为正的板块数
  SC-004  板块行不污染指数查询与恐慌加成
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trader_analysis.futu_strategy import sector_scorer as S
from trader_analysis.futu_strategy import storage


@pytest.fixture(autouse=True)
def _isolate_db(monkeypatch, tmp_path):
    db_path = str(tmp_path / "test_sector.db")
    monkeypatch.setattr("trader_analysis.futu_strategy.config.DB_PATH", db_path)
    storage.init_db()


def _make_df(
    n: int = 260,
    base: float = 100.0,
    seed: int = 1,
    *,
    start: str = "2025-01-01",
    trend: float = 0.0,
) -> pd.DataFrame:
    """造带指标列的日线/周线，供评分函数直接消费。"""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=n, freq="B")
    closes = base + np.cumsum(rng.normal(trend, 0.4, n))
    closes = np.maximum(closes, 10.0)

    return pd.DataFrame(
        {
            "date": [d.strftime("%Y-%m-%d") for d in dates],
            "open": closes,
            "high": closes * 1.01,
            "low": closes * 0.99,
            "close": closes,
            "volume": rng.uniform(1e6, 3e6, n),
            "rsi6": 50.0,
            "rsi12": 50.0,
            "rsi24": 50.0,
            "macd": rng.normal(0, 0.5, n),
            "dif": rng.normal(0, 0.3, n),
            "dea": rng.normal(0, 0.2, n),
            "boll_upper": closes * 1.02,
            "boll_lower": closes * 0.98,
        }
    )


# ── 配置层（FR-001 / FR-002 / FR-004）───────────────────────────────────────


class TestSectorConfig:
    def test_eleven_sectors_in_fixed_order(self):
        assert len(S.SECTOR_KEYS) == 11
        assert S.SECTOR_KEYS == (
            "XLK", "XLF", "XLV", "XLY", "XLP",
            "XLE", "XLI", "XLB", "XLU", "XLRE", "XLC",
        )
        assert set(S.SECTOR_CONFIGS) == set(S.SECTOR_KEYS)

    def test_all_share_same_thresholds(self):
        """与宽基共用阈值（FR-004）：11 个必须字面一致，且都是 0.15/0.15。"""
        thresholds = {
            (cfg["ath_drawdown_zero"], cfg["ma200_range"])
            for cfg in S.SECTOR_CONFIGS.values()
        }
        assert thresholds == {(0.15, 0.15)}

    def test_sectors_separate_from_index_keys(self):
        """板块清单必须与宽基分离（FR-002），否则会被温度页/温差误用。"""
        from trader_analysis.futu_strategy.market_scorer import INDEX_KEYS

        assert set(S.SECTOR_KEYS) & set(INDEX_KEYS) == set()

    def test_high_volatility_sectors_have_note(self):
        """高波动周期行业必须带提示，否则「长期偏恐慌」会被误读成买点。"""
        assert S.SECTOR_CONFIGS["XLE"].get("note")
        assert S.SECTOR_CONFIGS["XLB"].get("note")


# ── 四象限（FR-012 / FR-013 / SC-002）───────────────────────────────────────


class TestQuadrant:
    @pytest.mark.parametrize(
        "temp,rs,expected_key",
        [
            (70.0, 3.0, "oversold_improving"),
            (70.0, -3.0, "oversold_weakening"),
            (70.0, 0.0, "oversold_weakening"),   # 0 轴归入「未改善」
            (40.0, 3.0, "strong_improving"),
            (40.0, -3.0, "strong_weakening"),
            (60.0, 1.0, "oversold_improving"),   # 阈值含等于
            (59.9, 1.0, "strong_improving"),
        ],
    )
    def test_classify(self, temp, rs, expected_key):
        result = S._classify_quadrant(temp, rs)
        assert result["key"] == expected_key
        assert result["label"]

    def test_missing_rs_returns_unknown(self):
        """RS 缺失时不得猜象限（FR-023）。"""
        assert S._classify_quadrant(70.0, None)["key"] == "unknown"
        assert S._classify_quadrant(None, 3.0)["key"] == "unknown"


# ── 相对强度（FR-008 / FR-009 / FR-023）─────────────────────────────────────


class TestRelativeStrength:
    def test_rs_series_uses_close_ratio(self):
        sector = pd.DataFrame({"date": ["2026-01-01", "2026-01-02"], "close": [20.0, 22.0]})
        spy = pd.DataFrame({"date": ["2026-01-01", "2026-01-02"], "close": [400.0, 400.0]})
        rs = S._compute_rs_series(sector, spy)
        assert list(rs.round(4)) == [0.05, 0.055]

    def test_rs_change_20d(self):
        # 21 个点：首个为基准 1.0，最后一个 1.10 → +10%
        rs = pd.Series([1.0] * 20 + [1.10])
        assert S._rs_change_20d(rs) == pytest.approx(10.0)

    def test_rs_change_requires_enough_points(self):
        """点数不足返回 None，不用 0 代替（FR-023）。"""
        assert S._rs_change_20d(pd.Series([1.0] * 20)) is None
        assert S._rs_change_20d(pd.Series(dtype="float64")) is None

    def test_empty_spy_returns_empty_series(self):
        sector = pd.DataFrame({"date": ["2026-01-01"], "close": [20.0]})
        rs = S._compute_rs_series(sector, pd.DataFrame())
        assert rs.empty


# ── 位置字段（FR-011）───────────────────────────────────────────────────────


class TestPositionFields:
    def test_ma50_and_ma200(self):
        closes = [100.0] * 199 + [110.0]
        df = pd.DataFrame({"close": closes})
        out = S._compute_position_fields(df)
        # MA200 = (199*100 + 110)/200 = 100.05 → +9.95%
        assert out["vs_ma200_pct"] == pytest.approx(9.95, abs=0.02)
        assert out["ma50_above_ma200"] is True
        # MA50 = (49*100 + 110)/50 = 100.2 → 110/100.2-1 = +9.78%
        assert out["vs_ma50_pct"] == pytest.approx(9.78, abs=0.05)

    def test_short_series_returns_none(self):
        out = S._compute_position_fields(pd.DataFrame({"close": [100.0] * 30}))
        assert out["vs_ma200_pct"] is None
        assert out["ma50_above_ma200"] is None
        assert out["vs_ma50_pct"] is None


# ── 数据不足降级（FR-022）───────────────────────────────────────────────────


class TestDegrade:
    def test_short_history_degrades(self, monkeypatch):
        """不足 200 根日线 → 不伪造中性分，返回 data_insufficient。"""
        daily = _make_df(120)
        monkeypatch.setattr(
            storage, "query_recent", lambda code, ktype, limit=250: daily
        )
        result = S.compute_sector_temperature("XLK")
        assert result["data_insufficient"] is True
        assert result["composite_score"] is None
        assert result["quadrant"]["key"] == "unknown"
        assert "200" in result["reason"]

    def test_empty_daily_degrades(self, monkeypatch):
        monkeypatch.setattr(
            storage, "query_recent", lambda code, ktype, limit=250: pd.DataFrame()
        )
        result = S.compute_sector_temperature("XLF")
        assert result["data_insufficient"] is True
        assert result["composite_score"] is None

    def test_unknown_key_returns_none(self):
        assert S.compute_sector_temperature("NOT_A_SECTOR") is None


# ── 聚合（FR-014 / FR-016）──────────────────────────────────────────────────


class TestComputeRotation:
    @pytest.fixture
    def fake_quotes(self, monkeypatch):
        daily = _make_df(260, base=100.0, seed=7)
        weekly = _make_df(60, base=100.0, seed=8)
        spy = _make_df(260, base=500.0, seed=9)

        def fake_recent(code, ktype, limit=250):
            if code == "US.SPY":
                return spy
            return daily if ktype == "1d" else weekly

        monkeypatch.setattr(storage, "query_recent", fake_recent)
        return daily, spy

    def test_returns_all_sectors_and_breadth(self, fake_quotes):
        result = S.compute_sector_rotation()
        assert len(result["sectors"]) == 11
        assert {s["key"] for s in result["sectors"]} == set(S.SECTOR_KEYS)
        assert result["breadth"]["total"] == 11
        assert 0 <= result["breadth"]["ma200_above"] <= 11
        assert result["date"]

    def test_sector_has_all_position_fields(self, fake_quotes):
        item = S.compute_sector_rotation()["sectors"][0]
        for field in (
            "composite_score", "vs_ma50_pct", "vs_ma200_pct",
            "ma50_above_ma200", "ath_drawdown_pct", "pos_52w",
            "rs_change_20d", "quadrant",
        ):
            assert field in item, field
        assert item["data_insufficient"] is False

    def test_ranking_sorted_desc(self, fake_quotes):
        ranking = S.compute_sector_rotation()["ranking"]
        scores = [r["composite_score"] for r in ranking]
        assert scores == sorted(scores, reverse=True)

    def test_notes_present(self, fake_quotes):
        """口径说明必须由后端给（FR-018）。"""
        notes = S.compute_sector_rotation()["notes"]
        assert set(notes) == {"temperature", "rs", "quadrant", "threshold_shared"}
        assert all(isinstance(v, str) and v for v in notes.values())


# ── 存储层隔离（SC-004）──────────────────────────────────────────────────────


class TestStorageKind:
    def _insert(self, date, code, score, kind="index", ma200_dev=None):
        conn = storage._get_conn()
        conn.execute(
            "INSERT OR REPLACE INTO market_temp_split "
            "(date, code, composite_score, target_position_pct, kind, ma200_dev) "
            "VALUES (?,?,?,?,?,?)",
            (date, code, score, 60.0, kind, ma200_dev),
        )
        conn.commit()
        conn.close()

    def test_index_query_excludes_sectors(self):
        self._insert("2026-05-01", "US.SPY", 50.0, "index")
        self._insert("2026-05-01", "US.QQQ", 70.0, "index")
        self._insert("2026-05-01", "US.XLK", 90.0, "sector")

        rows = storage.query_latest_market_temp_split()          # 默认 index
        assert {r["code"] for r in rows} == {"US.SPY", "US.QQQ"}

        sectors = storage.query_latest_market_temp_split("sector")
        assert {r["code"] for r in sectors} == {"US.XLK"}

    def test_panic_composite_ignores_sectors(self):
        """板块行存在时，恐慌加成仍是 SPY/QQQ 平均（SC-004 的核心）。"""
        self._insert("2026-05-01", "US.SPY", 50.0)
        self._insert("2026-05-01", "US.QQQ", 70.0)
        self._insert("2026-05-01", "US.XLK", 95.0, "sector")
        self._insert("2026-05-01", "US.XLP", 10.0, "sector")
        assert storage.query_panic_composite_map()["2026-05-01"] == pytest.approx(60.0)

    def test_breadth_history(self):
        self._insert("2026-05-01", "US.XLK", 70.0, "sector", ma200_dev=-0.05)
        self._insert("2026-05-01", "US.XLF", 20.0, "sector", ma200_dev=0.03)
        self._insert("2026-05-01", "US.XLE", 20.0, "sector", ma200_dev=0.01)
        self._insert("2026-05-01", "US.SPY", 50.0, "index", ma200_dev=0.02)

        rows = storage.query_sector_breadth_history()
        assert len(rows) == 1
        assert rows[0]["date"] == "2026-05-01"
        assert rows[0]["above"] == 2       # 只有 XLF / XLE 为正，SPY 不计
        assert rows[0]["total"] == 3

    def test_breadth_skips_null_ma200(self):
        """回算没写 ma200_dev 的日期不应出现（不伪造 0）。"""
        self._insert("2026-05-01", "US.XLK", 70.0, "sector", ma200_dev=None)
        assert storage.query_sector_breadth_history() == []


# ── 历史回算（SC-001 / NFR-003）──────────────────────────────────────────────


class TestBackfill:
    def test_backfill_is_idempotent(self, monkeypatch):
        daily = _make_df(260, base=100.0, seed=11, start="2025-01-01")
        weekly = _make_df(60, base=100.0, seed=12)

        monkeypatch.setattr(
            storage,
            "query_recent",
            lambda code, ktype, limit=1200: daily if ktype == "1d" else weekly,
        )

        first = S.backfill_sector_temperatures(start_date="2025-09-01")
        assert first > 0

        conn = storage._get_conn()
        rows_after_first = conn.execute(
            "SELECT COUNT(*) FROM market_temp_split WHERE kind='sector'"
        ).fetchone()[0]
        conn.close()

        S.backfill_sector_temperatures(start_date="2025-09-01")

        conn = storage._get_conn()
        rows_after_second = conn.execute(
            "SELECT COUNT(*) FROM market_temp_split WHERE kind='sector'"
        ).fetchone()[0]
        conn.close()

        assert rows_after_first == rows_after_second, "回算必须幂等"
