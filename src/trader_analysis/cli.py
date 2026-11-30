"""CLI 入口。

提供 serve / init / update / run 四个命令，统一管理策略系统的各项操作。
"""

from __future__ import annotations

import typer
import uvicorn

app = typer.Typer(
    add_completion=False,
    help="Futu 量化评分与模拟盘交易系统。",
)


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="监听地址"),
    port: int = typer.Option(8000, help="监听端口"),
) -> None:
    """启动 FastAPI 服务，供前端消费指标和评分数据。"""
    uvicorn.run("trader_analysis.futu_strategy.api_server:app", host=host, port=port, reload=True)


@app.command()
def init(
    codes: list[str] | None = typer.Option(None, help="标的代码列表（默认全部 watchlist）"),
    force: bool = typer.Option(False, help="强制重新拉取，忽略已有数据"),
    start: str | None = typer.Option(
        None, help="起始日期 YYYY-MM-DD，拉取更长历史（如 2022-06-01）"
    ),
) -> None:
    """拉取历史 K 线并计算指标，写入数据库。支持断点续传。"""
    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.init_history import run_init

    code_list = codes if codes else config.WATCHLIST
    run_init(code_list, force=force, start=start)


@app.command()
def update(
    codes: list[str] | None = typer.Option(None, help="标的代码列表（默认全部 watchlist）"),
    allow_partial: bool = typer.Option(
        False,
        "--allow-partial",
        help="也写入当天尚未收盘的 K 线（默认不写，盘中运行只落上一个完整交易日）",
    ),
) -> None:
    """增量更新 K 线和指标（每日收盘后运行）。

    默认**只落已收盘的 K 线**：盘中跑也安全，会自动停在「上一个完整交易日」，
    不会把当天进行中的那根写进库（半截 K 线一旦落库永不覆盖，会污染评分）。
    """
    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.daily_update import run_update

    if allow_partial:
        config.ALLOW_PARTIAL_BAR = True
        typer.echo("⚠️  --allow-partial：将写入当天未收盘的 K 线（仅用于调试/补偿）")

    code_list = codes if codes else config.WATCHLIST
    run_update(code_list)


@app.command()
def run(
    codes: list[str] | None = typer.Option(None, help="标的代码列表（默认全部 watchlist）"),
) -> None:
    """运行完整策略流程：增量更新 → 评分 → 交易。"""
    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.runner import run_strategy

    code_list = codes if codes else config.WATCHLIST
    run_strategy(code_list)


@app.command()
def score(
    codes: list[str] | None = typer.Option(None, help="标的代码列表（默认全部 watchlist）"),
    backfill: int = typer.Option(0, help="回溯天数（从已有K线数据回溯计算历史评分，0=仅计算最新）"),
) -> None:
    """纯本地评分：从 DB 读取指标，计算个股评分并写入 score_results。不依赖 OpenD。"""

    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.market_clock import filter_week_closed
    from trader_analysis.futu_strategy.scorer import calculate_score
    from trader_analysis.futu_strategy.storage import (
        init_db,
        query_latest_score,
        query_panic_composite_map,
        query_recent,
        upsert_score,
    )

    init_db()
    code_list = codes if codes else config.WATCHLIST

    # 读取恐慌加成输入（拆分温度的两指数平均优先，2025-01-01 前回落冻结的合并值）
    market_temps = query_panic_composite_map()

    if backfill > 0:
        typer.echo(f"回溯 {backfill} 天，{len(code_list)} 个标的...")
        total_written = 0
        for code in code_list:
            daily_all = query_recent(code, "1d", limit=backfill + 300)
            weekly_all = query_recent(code, "1w", limit=500)
            if daily_all.empty or weekly_all.empty or len(daily_all) < 60:
                continue
            total_rows = len(daily_all)
            fill_count = min(backfill, total_rows - 60)
            for i in range(fill_count, 0, -1):
                end_idx = total_rows - i + 1
                daily_slice = daily_all.iloc[:end_idx]
                score_date = str(daily_slice.iloc[-1].get("date", ""))
                weekly_slice = filter_week_closed(weekly_all, score_date)
                if weekly_slice.empty:
                    continue
                try:
                    mc = market_temps.get(score_date)
                    result = calculate_score(code, daily_slice, weekly_slice, market_composite=mc)
                    upsert_score(code, score_date, result)
                    total_written += 1
                except Exception:
                    pass
        typer.echo(f"回溯完成，写入 {total_written} 条评分")
    else:
        # 自动增量补算：补算「上次评分之后」缺失的交易日评分，而非只算最新一天
        # 场景：上次 update 是 8/12，今天 8/20 才跑，则补算 8/13~8/19 所有交易日的评分
        scored, skipped = 0, 0
        for code in code_list:
            daily_all = query_recent(code, "1d", limit=300)
            weekly_all = query_recent(code, "1w", limit=60)
            if daily_all.empty or weekly_all.empty:
                skipped += 1
                continue

            kline_latest = str(daily_all.iloc[-1].get("date", ""))
            latest = query_latest_score(code)
            latest_score_date = latest.get("date") if latest else None

            if latest_score_date is None:
                # 从未评分过，只算最新一天
                pending_dates = [kline_latest]
            elif kline_latest > latest_score_date:
                # 有缺口：补算 (latest_score_date, kline_latest] 之间所有交易日
                pending_dates = [str(d) for d in daily_all["date"] if str(d) > latest_score_date]
            else:
                # 已是最新，重算最新一天（幂等）
                pending_dates = [kline_latest]

            for score_date in pending_dates:
                daily_slice = daily_all[daily_all["date"] <= score_date]
                weekly_slice = filter_week_closed(weekly_all, score_date)
                if weekly_slice.empty:
                    continue
                try:
                    mc = market_temps.get(score_date)
                    result = calculate_score(code, daily_slice, weekly_slice, market_composite=mc)
                    upsert_score(code, score_date, result)
                    scored += 1
                    if result["signal"] != "NO_ACTION":
                        typer.echo(
                            f"  {code}: {result['total_score']}分 → {result['signal']} "
                            f"({score_date})"
                        )
                except Exception:
                    pass
        typer.echo(f"评分完成：写入 {scored} 条评分，跳过 {skipped} 个标的（无数据）")


@app.command()
def refresh_snapshot(
    codes: list[str] | None = typer.Option(None, help="指定代码，不传则全部刷新"),
) -> None:
    """刷新标的池静态快照字段（trailing_pe, market_cap 等）。需要 OpenD。"""
    from trader_analysis.futu_strategy.stock_info_fetcher import fetch_snapshot_batch
    from trader_analysis.futu_strategy.watchlist_storage import (
        get_all_codes,
        init_watchlist_table,
    )
    from trader_analysis.futu_strategy.watchlist_storage import (
        refresh_snapshot as _refresh,
    )

    init_watchlist_table()
    code_list = codes if codes else get_all_codes()
    typer.echo(f"刷新 {len(code_list)} 只标的的快照数据...")

    snapshots = fetch_snapshot_batch(code_list)
    updated = 0
    for c in code_list:
        if c in snapshots:
            _refresh(c, snapshots[c])
            updated += 1

    typer.echo(f"刷新完成：成功 {updated}，失败 {len(code_list) - updated}")


@app.command()
def fundamental(
    codes: list[str] | None = typer.Option(None, help="标的代码列表（默认全部 watchlist）"),
) -> None:
    """拉取基本面数据并评分（数据源：yfinance，不依赖 OpenD）。

    注意：yfinance 数据源在中国大陆可能无法访问，导致 forward_pe 等字段大量缺失。
    估值折价建议改用晨星公允价值 + 分析师目标价（通过 scripts/fetch_fundamental_targets.py 更新，
    已写入 watchlist 表的 morningstar_fair_value / analyst_target_mean 字段）。
    """
    from datetime import date

    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.fundamental_fetcher import fetch_all
    from trader_analysis.futu_strategy.fundamental_scorer import calculate_fundamental_score
    from trader_analysis.futu_strategy.storage import init_db, upsert_fundamental
    from trader_analysis.futu_strategy.watchlist_storage import init_watchlist_table, update_stock

    init_db()
    init_watchlist_table()

    code_list = codes if codes else config.get_watchlist()
    typer.echo(f"拉取基本面数据中... ({len(code_list)} 只标的)")

    results = fetch_all(code_list)
    typer.echo(f"完成：{len(results)} 只成功，{len(code_list) - len(results)} 只跳过（ETF/无数据）")

    today = date.today().isoformat()
    undervalued = []
    overvalued = []

    for item in results:
        code = item["code"]
        data = item["data"]

        # 评分
        score_result = calculate_fundamental_score(code, data)
        # 合并数据 + 评分结果
        full_record = {**data, **score_result}
        upsert_fundamental(code, today, full_record)

        # 同步关键字段到 watchlist 表
        sync_fields = {}
        for src, dst in [
            ("forward_pe", "forward_pe"), ("forward_eps", "forward_eps"),
            ("peg_ratio", "peg_ratio"), ("revenue_growth", "revenue_growth"),
            ("earnings_growth", "earnings_growth"), ("profit_margin", "profit_margin"),
            ("roe", "roe"), ("debt_to_equity", "debt_to_equity"),
        ]:
            if data.get(src) is not None:
                sync_fields[dst] = data[src]
        if sync_fields:
            update_stock(code, sync_fields)

        # 同步快照字段
        from trader_analysis.futu_strategy.watchlist_storage import refresh_snapshot
        snapshot = {}
        for f in ["trailing_pe", "market_cap", "current_price", "dividend_yield", "beta"]:
            if data.get(f) is not None:
                snapshot[f] = data[f]
        if snapshot:
            refresh_snapshot(code, snapshot)

        # 收集输出
        signal = score_result["valuation_signal"]
        if signal == "UNDERVALUED":
            undervalued.append((
                code,
                score_result["fundamental_score"],
                data.get("forward_pe"),
                data.get("recommendation"),
            ))
        elif signal == "OVERVALUED":
            overvalued.append((
                code,
                score_result["fundamental_score"],
                data.get("forward_pe"),
                data.get("recommendation"),
            ))

    # 打印摘要
    typer.echo("")
    typer.echo("── 基本面评分 ──")
    if undervalued:
        typer.echo(f"  UNDERVALUED ({len(undervalued)}只):")
        for code, score, fpe, rec in sorted(undervalued, key=lambda x: -x[1]):
            fpe_str = f"FPE={fpe:.1f}x" if fpe else "FPE=N/A"
            typer.echo(f"    {code:12s} {score:.1f}分  {fpe_str}  {rec or ''}")
    if overvalued:
        typer.echo(f"  OVERVALUED ({len(overvalued)}只):")
        for code, score, fpe, rec in sorted(overvalued, key=lambda x: -x[1]):
            fpe_str = f"FPE={fpe:.1f}x" if fpe else "FPE=N/A"
            typer.echo(f"    {code:12s} {score:.1f}分  {fpe_str}  {rec or ''}")


@app.command()
def temperature(
    backfill: int = typer.Option(0, help="回溯天数（从已有K线数据计算历史评分，0=仅计算最新）"),
    since: str = typer.Option(
        "", help="回溯起始日期 YYYY-MM-DD（与 --backfill 互斥；阈值前的历史已被冻结）"
    ),
    scope: str = typer.Option(
        "index", help="计算范围：index（6 个宽基指数）/ sector（11 个行业板块）/ all"
    ),
) -> None:
    """计算温度评分（三维 50/35/15，各给各的仓位建议）。

    - `--scope index`（默认）：6 个宽基指数，行为与之前完全一致
    - `--scope sector`：11 个行业板块（与指数同算法、同阈值，可跨类比大小）
    - `--scope all`：两者都算
    """
    from trader_analysis.futu_strategy.market_scorer import (
        backfill_index_temperatures,
        calculate_index_temperatures,
    )
    from trader_analysis.futu_strategy.sector_scorer import (
        backfill_sector_temperatures,
        calculate_sector_temperatures,
    )
    from trader_analysis.futu_strategy.storage import init_db

    if backfill > 0 and since:
        typer.echo("--backfill 与 --since 不能同时使用", err=True)
        raise typer.Exit(code=1)

    if scope not in ("index", "sector", "all"):
        typer.echo(f"无效的 --scope: {scope}（可选 index / sector / all）", err=True)
        raise typer.Exit(code=1)

    do_index = scope in ("index", "all")
    do_sector = scope in ("sector", "all")

    init_db()

    if backfill > 0:
        if do_index:
            typer.echo(f"回溯计算最近 {backfill} 个交易日的指数温度...")
            count = backfill_index_temperatures(days=backfill)
            typer.echo(f"  指数回溯完成，写入 {count} 行（每指数一行）")
        if do_sector:
            typer.echo(f"回溯计算最近 {backfill} 个交易日的板块温度...")
            count = backfill_sector_temperatures(days=backfill)
            typer.echo(f"  板块回溯完成，写入 {count} 行（每板块一行）")
        typer.echo("")
    elif since:
        if do_index:
            typer.echo(f"回溯计算 {since} 起的指数温度...")
            count = backfill_index_temperatures(start_date=since)
            typer.echo(f"  指数回溯完成，写入 {count} 行（每指数一行）")
        if do_sector:
            typer.echo(f"回溯计算 {since} 起的板块温度...")
            count = backfill_sector_temperatures(start_date=since)
            typer.echo(f"  板块回溯完成，写入 {count} 行（每板块一行）")
        typer.echo("")

    if do_index:
        result = calculate_index_temperatures()

        typer.echo(f"日期: {result['date']}")
        for item in result["indexes"]:
            if item.get("data_insufficient"):
                typer.echo(f"{item['key']:4s} 数据不足：{item.get('reason')}")
                continue
            typer.echo(
                f"{item['key']:4s} {item['composite_score']:5.1f} "
                f"{item['market_status']}/{item['action_suggestion']} "
                f"仓位 {item['target_position_pct']:.1f}%"
            )
            typer.echo("     ── 维度拆解 ──")
            for dim in item["dimensions"]:
                typer.echo(f"       {dim['label']:6s} [{dim['weight']:.0%}]  {dim['score']:.1f}")
            if item["extreme_triggered"]:
                # 逐行打印，避免单行超过 100 字符（ruff E501）
                typer.echo(
                    f"       [极端层已触发:{item['extreme_level']}] "
                    f"杠杆工具: {item['leverage_tool']}"
                )

    if do_sector:
        rotation = calculate_sector_temperatures()

        typer.echo("")
        typer.echo(f"日期: {rotation['date']}  （11 个行业板块）")
        for item in rotation["sectors"]:
            if item.get("data_insufficient"):
                typer.echo(f"{item['key']:5s} 数据不足：{item.get('reason')}")
                continue
            rs = item["rs_change_20d"]
            rs_txt = f"{rs:+.1f}%" if rs is not None else "—"
            typer.echo(
                f"{item['key']:5s} {item['composite_score']:5.1f} "
                f"{item['market_status']}/{item['action_suggestion']} "
                f"仓位 {item['target_position_pct']:.1f}%"
            )
            typer.echo(
                f"      vsMA50 {item['vs_ma50_pct']:+.1f}%  "
                f"vsMA200 {item['vs_ma200_pct']:+.1f}%  "
                f"距ATH {item['ath_drawdown_pct']:.1f}%  "
                f"RS20 {rs_txt}  [{item['quadrant']['label']}]"
            )
        breadth = rotation["breadth"]
        typer.echo(
            f"广度: {breadth['ma200_above']}/{breadth['total']} 个板块在 MA200 上方"
        )



@app.command()
def backtest(
    code: str = typer.Argument(..., help="股票代码 (Futu 格式, 如 US.SNDK)"),
    mode: str = typer.Option(
        "hold",
        help=(
            "策略模式: hold(买入持有) / swing(波段操作) / trend(趋势跟踪) / "
            "ribbon_long(EMA 飘带做多) / ribbon_short(EMA 飘带做空)"
        ),
    ),
    threshold: int = typer.Option(40, help="买入评分阈值 (1-100)"),
    holding_days: int = typer.Option(10, "--holding-days", help="[hold] 持有交易日数"),
    exit_threshold: int = typer.Option(30, "--exit-threshold", help="[swing] 评分回落卖出阈值"),
    max_holding_days: int = typer.Option(
        120, "--max-holding-days", help="[swing/trend] 最大持有天数"
    ),
    trail_ma: str = typer.Option("ma5", "--trail-ma", help="[trend] 跟踪止盈均线: ma5/ma10/ma20"),
    entry_confirm: str = typer.Option(
        "none", "--entry-confirm", help="买入确认: none(立即) / above_ma5(站上MA5再买)"
    ),
    cooldown: str = typer.Option("holding", help="去重策略: none/holding/custom"),
    cooldown_days: int = typer.Option(None, "--cooldown-days", help="custom 模式冷却天数"),
    start_date: str | None = typer.Option(None, "--start-date", help="起始日期 YYYY-MM-DD"),
    end_date: str | None = typer.Option(None, "--end-date", help="截止日期 YYYY-MM-DD"),
) -> None:
    """信号回测：验证评分信号的历史收益表现。

    支持 hold / swing / trend / ribbon_long / ribbon_short 五种模式。
    """
    from trader_analysis.futu_strategy.backtest import BacktestParams, run_backtest
    from trader_analysis.futu_strategy.storage import init_db

    init_db()

    params = BacktestParams(
        code=code,
        mode=mode,
        threshold=threshold,
        holding_days=holding_days,
        exit_threshold=exit_threshold,
        max_holding_days=max_holding_days,
        trail_ma=trail_ma,
        entry_confirm=entry_confirm,
        cooldown=cooldown,
        cooldown_days=cooldown_days,
        start_date=start_date,
        end_date=end_date,
    )

    result = run_backtest(params)

    # 无数据
    if "data" in result and result["data"] is None:
        typer.echo(result["message"])
        raise typer.Exit(code=1)

    # 输出参数
    p = result["params"]
    typer.echo(f"\nSignal Backtest: {result['code']} [{p['mode']}]")
    typer.echo("━" * 56)
    if p["mode"] == "swing":
        typer.echo(
            f"Parameters: buy≥{p['threshold']}, sell≤{p['exit_threshold']}, "
            f"max_hold={p['max_holding_days']}d, cooldown={p['cooldown']}"
        )
    elif p["mode"] == "trend":
        typer.echo(
            f"Parameters: buy≥{p['threshold']}, trail={p['trail_ma']}, "
            f"max_hold={p['max_holding_days']}d, cooldown={p['cooldown']}"
        )
    else:
        typer.echo(
            f"Parameters: threshold={p['threshold']}, holding={p['holding_days']}d, "
            f"cooldown={p['cooldown']}"
        )
    typer.echo(f"Date Range: {p['start_date']} → {p['end_date']}")

    # 输出汇总
    s = result["summary"]
    typer.echo("\nSummary:")
    typer.echo(f"  Signals triggered:   {s['total_signals']}")
    typer.echo(f"  Completed trades:    {s['completed_trades']}")
    typer.echo(
        f"  Win rate:            {s['win_rate']:.1f}%  ({s['win_count']}W / {s['loss_count']}L)"
    )
    typer.echo(f"  Avg return:          {s['avg_return_pct']:+.2f}%")
    typer.echo(f"  Median return:       {s['median_return_pct']:+.2f}%")
    typer.echo(f"  Best / Worst:        {s['max_return_pct']:+.2f}% / {s['min_return_pct']:+.2f}%")
    typer.echo(f"  Total return:        {s['total_return_pct']:+.2f}%")
    typer.echo(f"  Profit factor:       {s['profit_factor']:.2f}")
    typer.echo(f"  Sharpe-like:         {s['sharpe_like']:.2f}")

    # 输出平均持有天数（swing 模式有意义）
    if result.get("mode") == "swing" and s.get("avg_holding_days"):
        typer.echo(f"  Avg holding days:    {s['avg_holding_days']:.1f}")

    # 输出最近交易
    trades = result["trades"]
    completed = [t for t in trades if t["status"] == "complete"]
    recent = completed[-10:] if len(completed) > 10 else completed
    if recent:
        typer.echo(f"\nRecent Trades (last {len(recent)}):")
        typer.echo(
            f"  {'Date':>10}  {'Entry':>8}  {'Exit Date':>10}  "
            f"{'Exit':>8}  {'Return':>8}  {'Days':>4}  {'Reason':>10}"
        )
        typer.echo(f"  {'-'*10}  {'-'*8}  {'-'*10}  {'-'*8}  {'-'*8}  {'-'*4}  {'-'*10}")
        for t in recent:
            days_str = f"{t['holding_days']:>4}" if t.get("holding_days") else "   -"
            reason = t.get("exit_reason", "")[:10] if t.get("exit_reason") else ""
            typer.echo(
                f"  {t['signal_date']:>10}  {t['entry_price']:>8.2f}  "
                f"{t['exit_date']:>10}  {t['exit_price']:>8.2f}  "
                f"{t['return_pct']:>+7.2f}%  {days_str}  {reason:>10}"
            )


# ── 网格交易命令 ──────────────────────────────────────────────────────────────


@app.command("grid-create")
def grid_create(
    code: str = typer.Option(..., help="标的代码 (US.GLD)"),
    upper: float = typer.Option(..., help="网格上界"),
    lower: float = typer.Option(..., help="网格下界"),
    grid_count: int = typer.Option(10, help="网格数量"),
    order_qty: int = typer.Option(10, "--order-qty", help="每格下单股数"),
    max_position: int = typer.Option(100, "--max-position", help="最大持仓股数"),
    env: str = typer.Option("simulate", help="环境: simulate/live"),
    name: str = typer.Option("", help="配置名称"),
    daily_loss_limit: float = typer.Option(-500.0, "--daily-loss-limit", help="单日最大亏损(美元)"),
) -> None:
    """创建网格交易配置。"""
    from trader_analysis.futu_strategy.grid_trader.state_manager import (
        create_config,
        init_grid_tables,
    )

    if upper <= lower:
        typer.echo("Error: upper must be greater than lower", err=True)
        raise typer.Exit(code=1)

    init_grid_tables()
    config_id = create_config(
        code=code,
        price_upper=upper,
        price_lower=lower,
        grid_count=grid_count,
        order_qty=order_qty,
        max_position=max_position,
        env=env,
        name=name,
        daily_loss_limit=daily_loss_limit,
    )
    spacing = (upper - lower) / grid_count
    typer.echo(f"Grid config #{config_id} created.")
    typer.echo(f"  Code: {code} | Env: {env}")
    typer.echo(
        f"  Range: ${lower:.2f} - ${upper:.2f} | Grids: {grid_count} | Spacing: ${spacing:.2f}"
    )
    typer.echo(f"  Order qty: {order_qty} | Max position: {max_position}")
    typer.echo(f"\nStart with: trader-analysis grid-start {config_id}")


@app.command("grid-start")
def grid_start(
    config_id: int = typer.Argument(..., help="网格配置 ID"),
) -> None:
    """启动网格交易引擎（长驻进程，Ctrl+C 停止）。"""
    import logging

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    from trader_analysis.futu_strategy.grid_trader.engine import GridEngine
    from trader_analysis.futu_strategy.grid_trader.state_manager import get_config, init_grid_tables

    init_grid_tables()
    cfg = get_config(config_id)
    if not cfg:
        typer.echo(f"Error: Grid config #{config_id} not found", err=True)
        raise typer.Exit(code=1)

    if cfg.env == "live":
        confirm = typer.confirm("LIVE TRADING MODE - Real money at risk. Continue?")
        if not confirm:
            raise typer.Exit()

    engine = GridEngine(config_id)
    engine.start()


@app.command("grid-stop")
def grid_stop(
    config_id: int = typer.Argument(..., help="网格配置 ID"),
) -> None:
    """停止网格交易引擎（发送停止信号）。"""
    from trader_analysis.futu_strategy.grid_trader.state_manager import (
        get_config,
        init_grid_tables,
        update_config_status,
    )

    init_grid_tables()
    cfg = get_config(config_id)
    if not cfg:
        typer.echo(f"Error: Grid config #{config_id} not found", err=True)
        raise typer.Exit(code=1)

    update_config_status(config_id, "stopped")
    typer.echo(f"Grid #{config_id} stop signal sent. Engine will exit on next cycle.")


@app.command("scan-top")
def scan_top(
    codes: list[str] | None = typer.Option(None, help="标的代码列表（默认全部 watchlist）"),
    min_strength: float = typer.Option(0.3, "--min-strength", help="信号强度过滤阈值 0~1"),
) -> None:
    """扫描顶背离预警信号：对所有标的执行顶部信号检测，打印摘要并写入 DB。不依赖 OpenD。"""
    from datetime import date

    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.storage import init_db, insert_top_signal, query_recent
    from trader_analysis.futu_strategy.top_detector import detect_all

    init_db()
    code_list = codes if codes else config.WATCHLIST
    today = date.today().isoformat()

    typer.echo(f"扫描顶背离信号中... ({len(code_list)} 只标的，日期={today})")
    typer.echo("")

    triggered: list[tuple[str, list]] = []

    for code in code_list:
        daily_df = query_recent(code, "1d", limit=300)
        if daily_df.empty or len(daily_df) < 30:
            continue

        signals = detect_all(daily_df)
        if not signals:
            continue

        strong_signals = [s for s in signals if s.strength >= min_strength]
        if not strong_signals:
            continue

        triggered.append((code, strong_signals))

        # 写入 DB
        for sig in strong_signals:
            try:
                insert_top_signal(code, today, sig.signal_type, sig.strength, sig.detail)
            except Exception:
                pass

    if not triggered:
        typer.echo("无顶背离信号触发。")
        return

    typer.echo(f"── 顶背离预警 ({len(triggered)} 只标的) ──")
    for code, signals in triggered:
        sig_summary = ", ".join(f"{s.signal_type}({s.strength:.2f})" for s in signals)
        typer.echo(f"  {code:14s}  {sig_summary}")

    typer.echo("")
    typer.echo("信号已写入 DB（top_signal_log 表），可通过 /api/top-signals 查询。")


@app.command("livermore")
def livermore(
    date: str | None = typer.Option(None, help="按指定日期回算 YYYY-MM-DD（默认最新）"),
    all_tide: bool = typer.Option(
        False, "--all", help="不做周线潮汐过滤（默认只报潮汐向上的做多信号）"
    ),
    persist: bool = typer.Option(False, help="写入 livermore_signal_log 表"),
    backfill: int = typer.Option(0, help="回填最近 N 个交易日（隐含 --persist）"),
    top: int = typer.Option(15, help="每个分组最多打印多少条"),
) -> None:
    """利弗莫尔关键点扫描（独立信号体系，不并入 total_score）。

    关键点 = 整理平台（窄幅箱体）上沿；突破上沿且放量 = 买点。
    分「反转关键点」（平台建立时中期趋势尚未转多）与「连续关键点」（趋势已向上，属加仓点）。
    同时输出逼近关键点的预备名单、已在关键点上方的持仓参考、以及假突破/止损/放量滞涨预警。
    只读本地 DB，不依赖 OpenD。
    """
    import sqlite3

    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.livermore_detector import scan_livermore
    from trader_analysis.futu_strategy.storage import init_db, insert_livermore_signal

    init_db()
    require_tide_up = not all_tide and getattr(config, "LIV_REQUIRE_TIDE_UP", True)
    daily_bars = getattr(config, "LIV_DAILY_BARS", 300)

    def _persist(d: str | None) -> int:
        r = scan_livermore(date=d, require_tide_up=require_tide_up, daily_bars=daily_bars)
        n = 0
        for s in r["signals"]:
            try:
                insert_livermore_signal(
                    s["code"], s["date"], s["signal_type"], s["strength"], s["detail"]
                )
                n += 1
            except Exception:
                pass
        return n

    # ── 回填模式：按最近 N 个交易日逐日重算 ──
    if backfill > 0:
        conn = sqlite3.connect(config.DB_PATH)
        rows = conn.execute(
            "SELECT DISTINCT date FROM kline_indicators WHERE ktype = '1d' "
            "ORDER BY date DESC LIMIT ?",
            (backfill,),
        ).fetchall()
        conn.close()
        dates = sorted(str(r[0]) for r in rows)
        total = 0
        for d in dates:
            n = _persist(d)
            total += n
            typer.echo(f"  {d}  写入 {n} 条")
        typer.echo(f"回填完成，共写入 {total} 条利弗莫尔信号（日期 {dates[0]} ~ {dates[-1]}）。")
        return

    result = scan_livermore(date=date, require_tide_up=require_tide_up, daily_bars=daily_bars)
    stats = result["stats"]
    typer.echo("")
    typer.echo(f"── 利弗莫尔关键点扫描（数据日期 {result['date']}）──")
    typer.echo(
        f"  扫描 {result['scanned']}/{result['universe']} 只"
        f"（无有效整理平台 {stats['no_platform']} 只）"
        f" | 潮汐向上 {stats['tide_up']} / 向下 {stats['tide_down']} / 不明 {stats['tide_unknown']}"
        f" | 龙头 {stats['leaders']}"
    )
    if require_tide_up:
        typer.echo(
            f"  已按周线潮汐过滤：另有 {stats['filtered_by_tide']} 条做多信号"
            f"因潮汐不向上被挡（加 --all 可看全量）"
        )
    typer.echo(
        f"  基准 SPY：20 日 {result['bench'].get('ret_20')}% "
        f"/ 60 日 {result['bench'].get('ret_60')}%"
    )

    def _dump(title: str, rows: list[dict]) -> None:
        typer.echo("")
        typer.echo(f"── {title}（{len(rows)} 只）──")
        if not rows:
            typer.echo("  （无）")
            return
        for x in rows[:top]:
            flag = "★龙头" if x.get("is_leader") else "      "
            typer.echo(
                f"  {x['code']:11s} {flag} 关键点 {x['pivotal']:>9.2f}"
                f"  现价 {x['close']:>9.2f}  距 {x['dist_pct']:>+6.2f}%"
                f"  箱体 {x['platform_bars']:>3d}根/{x['platform_range_pct']:>5.2f}%"
                f"  量比 {x['vol_ratio'] if x['vol_ratio'] is not None else '-'}"
                f"  潮汐 {x['tide']:>7s}  {x.get('signal_label', '')}"
            )

    _dump("关键点突破（买点）", result["breakouts"])
    _dump("逼近关键点（预备名单）", result["near_pivots"])
    _dump("已在关键点上方（持仓参考）", result["above_pivot"])
    _dump("危险信号（假突破/止损/滞涨）", result["dangers"])

    if persist:
        n = _persist(date)
        typer.echo("")
        typer.echo(f"已写入 livermore_signal_log {n} 条。")
    else:
        typer.echo("")
        typer.echo("（未写库；加 --persist 落库，或加 --backfill N 回填历史）")


@app.command("scan-signals")
def scan_signals(
    codes: list[str] | None = typer.Option(None, help="标的代码列表（默认全部 watchlist）"),
    backfill: int = typer.Option(0, help="回溯天数（从已有K线数据回溯计算历史信号，0=仅计算最新）"),
) -> None:
    """扫描交易信号（顶部+底部），写入 DB。支持 --backfill 回溯历史。不依赖 OpenD。"""

    from trader_analysis.futu_strategy import config
    from trader_analysis.futu_strategy.bottom_detector import detect_all as detect_all_bottom
    from trader_analysis.futu_strategy.storage import (
        init_db,
        insert_bottom_signal,
        insert_top_signal,
        query_recent,
    )
    from trader_analysis.futu_strategy.top_detector import detect_all as detect_all_top

    init_db()
    code_list = codes if codes else config.WATCHLIST

    if backfill > 0:
        from trader_analysis.futu_strategy.ema_cross_detector import detect_ema_cross

        typer.echo(f"回溯 {backfill} 天，{len(code_list)} 个标的...")
        total_top = 0
        total_bottom = 0
        total_ema = 0

        for code in code_list:
            daily_all = query_recent(code, "1d", limit=backfill + 300)
            if daily_all.empty or len(daily_all) < 60:
                continue

            total_rows = len(daily_all)
            fill_count = min(backfill, total_rows - 30)

            for i in range(fill_count, 0, -1):
                end_idx = total_rows - i + 1
                daily_slice = daily_all.iloc[:end_idx]
                signal_date = str(daily_slice.iloc[-1].get("date", ""))

                top_sigs = detect_all_top(daily_slice)
                for sig in top_sigs:
                    try:
                        insert_top_signal(
                            code, signal_date, sig.signal_type, sig.strength, sig.detail
                        )
                        total_top += 1
                    except Exception:
                        pass

                bottom_sigs = detect_all_bottom(daily_slice)
                for sig in bottom_sigs:
                    try:
                        insert_bottom_signal(
                            code, signal_date, sig.signal_type, sig.strength, sig.detail
                        )
                        total_bottom += 1
                    except Exception:
                        pass

                # EMA 交叉 — 日线
                ema_sigs_1d = detect_ema_cross(daily_slice)
                for sig in ema_sigs_1d:
                    try:
                        if "BULL" in sig.signal_type:
                            insert_bottom_signal(
                                code, signal_date, sig.signal_type, sig.strength, sig.detail
                            )
                        else:
                            insert_top_signal(
                                code, signal_date, sig.signal_type, sig.strength, sig.detail
                            )
                        total_ema += 1
                    except Exception:
                        pass

        typer.echo(
            f"回溯完成，写入 {total_top} 条顶部信号，{total_bottom} 条底部信号，"
            f"{total_ema} 条EMA交叉信号。"
        )

        # ── 利弗莫尔关键点回溯（逐日按当时数据重算，周线与基准同步截断，无前视偏差）──
        try:
            import sqlite3 as _sq

            from trader_analysis.futu_strategy.livermore_detector import scan_livermore
            from trader_analysis.futu_strategy.storage import insert_livermore_signal

            conn_d = _sq.connect(config.DB_PATH)
            rows_d = conn_d.execute(
                "SELECT DISTINCT date FROM kline_indicators WHERE ktype = '1d' "
                "ORDER BY date DESC LIMIT ?",
                (backfill,),
            ).fetchall()
            conn_d.close()
            liv_total = 0
            for d in sorted(str(r[0]) for r in rows_d):
                liv = scan_livermore(date=d, require_tide_up=False,
                                     daily_bars=getattr(config, "LIV_DAILY_BARS", 300))
                for s in liv["signals"]:
                    try:
                        insert_livermore_signal(
                            s["code"], s["date"], s["signal_type"], s["strength"], s["detail"]
                        )
                        liv_total += 1
                    except Exception:
                        pass
            typer.echo(f"利弗莫尔关键点回溯：写入 {liv_total} 条。")
        except Exception as exc:
            typer.echo(f"利弗莫尔关键点回溯失败（不影响其他信号）：{exc}", err=True)
        return

    # 自动增量补算：补算「上次信号扫描之后」缺失的交易日信号
    typer.echo(f"扫描交易信号中... ({len(code_list)} 只标的)")

    import sqlite3 as _sqlite3

    from trader_analysis.futu_strategy.ema_cross_detector import detect_ema_cross

    top_count = 0
    bottom_count = 0
    ema_count = 0
    for code in code_list:
        daily_all = query_recent(code, "1d", limit=300)
        if daily_all.empty or len(daily_all) < 30:
            continue

        kline_latest = str(daily_all.iloc[-1].get("date", ""))

        # 查该标的信号表最新日期（顶部 + 底部取更晚者）
        _conn = _sqlite3.connect(config.DB_PATH)
        _r1 = _conn.execute(
            "SELECT MAX(date) FROM top_signal_log WHERE code = ?", (code,)
        ).fetchone()
        _r2 = _conn.execute(
            "SELECT MAX(date) FROM bottom_signal_log WHERE code = ?", (code,)
        ).fetchone()
        _conn.close()
        _latest_dates = [d for d in (_r1[0], _r2[0]) if d]
        latest_signal_date = max(_latest_dates) if _latest_dates else None

        if latest_signal_date is None:
            pending_dates = [kline_latest]
        elif kline_latest > latest_signal_date:
            pending_dates = [str(d) for d in daily_all["date"] if str(d) > latest_signal_date]
        else:
            pending_dates = [kline_latest]

        for signal_date in pending_dates:
            daily_slice = daily_all[daily_all["date"] <= signal_date]
            if len(daily_slice) < 30:
                continue

            top_sigs = detect_all_top(daily_slice)
            for sig in top_sigs:
                try:
                    insert_top_signal(
                        code, signal_date, sig.signal_type, sig.strength, sig.detail
                    )
                    top_count += 1
                except Exception:
                    pass

            bottom_sigs = detect_all_bottom(daily_slice)
            for sig in bottom_sigs:
                try:
                    insert_bottom_signal(
                        code, signal_date, sig.signal_type, sig.strength, sig.detail
                    )
                    bottom_count += 1
                except Exception:
                    pass

            # EMA 交叉信号 — 日线维度
            ema_sigs_1d = detect_ema_cross(daily_slice)
            for sig in ema_sigs_1d:
                try:
                    if "BULL" in sig.signal_type:
                        insert_bottom_signal(
                            code, signal_date, sig.signal_type, sig.strength, sig.detail
                        )
                    else:
                        insert_top_signal(
                            code, signal_date, sig.signal_type, sig.strength, sig.detail
                        )
                    ema_count += 1
                except Exception:
                    pass

    typer.echo(
        f"完成，写入 {top_count} 条顶部信号，{bottom_count} 条底部信号，"
        f"{ema_count} 条EMA交叉信号。"
    )

    # ── 利弗莫尔关键点信号（独立体系，写入 livermore_signal_log）──
    # 注意：这里落库的是**未按潮汐过滤**的全量信号，便于日后回测验证潮汐过滤本身是否有效；
    # 前端展示时才按 config.LIV_REQUIRE_TIDE_UP 过滤。
    try:
        from trader_analysis.futu_strategy.livermore_detector import scan_livermore
        from trader_analysis.futu_strategy.storage import insert_livermore_signal

        liv = scan_livermore(date=None, require_tide_up=False,
                             daily_bars=getattr(config, "LIV_DAILY_BARS", 300))
        liv_n = 0
        for s in liv["signals"]:
            try:
                insert_livermore_signal(
                    s["code"], s["date"], s["signal_type"], s["strength"], s["detail"]
                )
                liv_n += 1
            except Exception:
                pass
        typer.echo(f"利弗莫尔关键点：写入 {liv_n} 条（livermore_signal_log）。")
    except Exception as exc:
        typer.echo(f"利弗莫尔关键点扫描失败（不影响其他信号）：{exc}", err=True)


@app.command("grid-status")
def grid_status(
    config_id: int | None = typer.Argument(None, help="配置 ID（不传则显示全部）"),
) -> None:
    """查看网格交易运行状态。"""
    from trader_analysis.futu_strategy.grid_trader.state_manager import (
        get_config,
        get_state,
        init_grid_tables,
        list_configs,
    )
    from trader_analysis.futu_strategy.grid_trader.strategy import calculate_grid_lines

    init_grid_tables()

    if config_id is None:
        configs = list_configs()
        if not configs:
            typer.echo("No grid configs found. Create one with: trader-analysis grid-create")
            return
        for c in configs:
            typer.echo(f"  #{c['id']}: {c['code']} [{c['status'].upper()}] {c['env']} "
                       f"${c['price_lower']:.0f}-${c['price_upper']:.0f} x{c['grid_count']}")
        return

    cfg = get_config(config_id)
    if not cfg:
        typer.echo(f"Error: Grid config #{config_id} not found", err=True)
        raise typer.Exit(code=1)

    state = get_state(config_id)
    grid_lines = calculate_grid_lines(cfg)

    typer.echo(f"\nGrid #{cfg.id}: {cfg.code} [{cfg.status.upper()}] {cfg.env}")
    typer.echo(
        f"  Range: ${cfg.price_lower:.2f} - ${cfg.price_upper:.2f} | "
        f"Spacing: ${cfg.grid_spacing:.2f}"
    )
    if state.last_price:
        typer.echo(
            f"  Price: ${state.last_price:.2f} | Position: {state.current_position} shares "
            f"| Cost: ${state.cost_basis:.2f}"
        )
    else:
        typer.echo(f"  Price: N/A | Position: {state.current_position} shares")
    typer.echo(f"  Today: {state.daily_trades} trades | PnL: ${state.daily_pnl:+.2f}")

    # 网格可视化
    grid_vis = []
    for i in range(len(grid_lines)):
        s = state.grid_status.get(str(i), "empty")
        grid_vis.append("[B]" if s == "bought" else "[ ]")
    typer.echo(f"  Grid: {''.join(grid_vis)}")
