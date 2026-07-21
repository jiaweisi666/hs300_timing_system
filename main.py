"""
main.py — 沪深300择时系统 完整端到端流程
===========================================
流程:
  1. 构建配置 + 数据入库（若无数据则自动下载）
  2. DuckDB 读取特征表 + ETF 行情
  3. 因子合成 + 因子质量检验
  4. 数据集切分：6年训练 / 2年样本外
  5. 滚动参数搜索（Walk-Forward 稳健性验证）
  6. 最优参数策略运行（样本外验证集）
  7. 回测引擎 + 买入持有基准对比
  8. 生成图表（资金曲线、回撤、状态分布、交易信号）
  9. 结构化 Markdown 报告 + 表格导出
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pandas as pd

from hs300_timing_system_src.config.default_config import build_default_config
from hs300_timing_system_src.data_layer.duckdb_store import DuckDBStore


# ═══════════════════════════════════════════════════════════════════════════════
# 辅助函数
# ═══════════════════════════════════════════════════════════════════════════════

def _read_db(db_path: str, table: str, start: str, end: str) -> pd.DataFrame:
    """从 DuckDB 读取指定日期范围的表。"""
    return DuckDBStore().read_data(db_path, table, {
        "start_date": start,
        "end_date": end,
    })


def _db_has_data(db_path: str) -> bool:
    """检查 DuckDB 中是否已有特征数据。"""
    try:
        df = DuckDBStore().read_data(db_path, "features_daily", {
            "start_date": "2018-01-01",
            "end_date": "2018-01-10",
        })
        return not df.empty
    except Exception:
        return False


def _make_output_dirs(cfg: dict[str, Any]) -> Path:
    """创建 outputs 子目录并返回根路径。"""
    paths = cfg["path_config"]["paths"]
    for key in ("output_dir", "log_dir", "chart_dir", "trade_dir", "report_dir", "table_dir"):
        Path(paths[key]).mkdir(parents=True, exist_ok=True)
    return Path(paths["output_dir"])


def _print_step(step: str, title: str) -> None:
    print(f"\n{'─' * 55}")
    print(f"  [{step}] {title}")
    print(f"{'─' * 55}")


def _calc_metrics(nav_df: pd.DataFrame, trade_df_out: pd.DataFrame) -> dict[str, Any]:
    """从回测结果提取核心指标。"""
    if nav_df.empty:
        return {
            "cum_ret": 0.0, "max_dd": 0.0, "annual_ret": 0.0,
            "trade_cnt": 0, "buy_cnt": 0, "sell_cnt": 0,
            "success_rate": 0.0, "avg_return": 0.0,
            "annual_vol": 0.0, "sharpe": 0.0, "calmar": 0.0,
        }
    cum_ret = float(nav_df["cumulative_return"].iloc[-1])
    max_dd = float(nav_df["drawdown"].min()) if "drawdown" in nav_df.columns else 0.0
    days = len(nav_df)
    annual_ret = (1.0 + cum_ret) ** (252.0 / days) - 1.0 if days > 0 else 0.0
    daily_ret = nav_df["nav"].pct_change()
    annual_vol = float(daily_ret.std() * (252 ** 0.5)) if not daily_ret.empty else 0.0
    sharpe = (annual_ret - 0.02) / annual_vol if annual_vol > 0 else 0.0
    calmar = annual_ret / abs(max_dd) if abs(max_dd) > 0 else 0.0

    real = trade_df_out[trade_df_out["trade_shares"].astype(float) > 0] if not trade_df_out.empty else trade_df_out
    buys = real[real["side_name"] == "buy"] if not real.empty else real
    sells = real[real["side_name"] == "sell"] if not real.empty else real
    trade_cnt = len(real)
    buy_cnt = len(buys)
    sell_cnt = len(sells)

    # 成功率：每笔卖出交易平仓后净收益 > 0 的比例
    # 平均收益率：每笔卖出交易的平均净收益率
    if not sells.empty and "cost_price" in sells.columns and "trade_price" in sells.columns:
        sp = sells["trade_price"].astype(float)
        cp = sells["cost_price"].astype(float)
        valid = cp > 0
        if valid.sum() > 0:
            returns = (sp[valid] - cp[valid]) / cp[valid]
            success_rate = float((returns > 0).sum() / len(returns))
            avg_return = float(returns.mean())
        else:
            success_rate = 0.0
            avg_return = 0.0
    else:
        success_rate = 0.0
        avg_return = 0.0

    return {
        "cum_ret": cum_ret, "max_dd": max_dd, "annual_ret": annual_ret,
        "trade_cnt": trade_cnt, "buy_cnt": buy_cnt, "sell_cnt": sell_cnt,
        "success_rate": success_rate, "avg_return": avg_return,
        "annual_vol": annual_vol, "sharpe": sharpe, "calmar": calmar,
    }


def _calc_benchmark(nav_df: pd.DataFrame, index_daily_df: pd.DataFrame) -> dict[str, float]:
    """计算买入持有基准指标。"""
    bm = nav_df[["trade_date"]].merge(
        index_daily_df[["trade_date", "close"]], on="trade_date", how="left"
    )
    bm["close"] = pd.to_numeric(bm["close"], errors="coerce").ffill().bfill()
    bm_base = float(bm["close"].iloc[0]) if not bm.empty and bm["close"].notna().iloc[0] and bm["close"].iloc[0] > 0 else 1.0
    bm_nav = bm["close"] / bm_base
    bm_cum = float(bm_nav.iloc[-1] - 1.0) if not bm_nav.empty else 0.0
    bm_dd = float((bm_nav / bm_nav.cummax() - 1.0).min()) if not bm_nav.empty else 0.0
    days = len(bm_nav)
    bm_annual = (1.0 + bm_cum) ** (252.0 / days) - 1.0 if days > 0 else 0.0
    bm_daily = bm_nav.pct_change()
    bm_vol = float(bm_daily.std() * (252 ** 0.5)) if not bm_daily.empty else 0.0
    return {"cum_ret": bm_cum, "max_dd": bm_dd, "annual_ret": bm_annual, "annual_vol": bm_vol}


# ═══════════════════════════════════════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    t_total = time.time()

    print("=" * 60)
    print("  沪深300择时系统 — 端到端流程")
    print("=" * 60)

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 1. 构建配置                                                           ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    cfg = build_default_config()
    INITIAL_CAPITAL = 100_000.0

    # 覆盖初始资金
    cfg["backtest_config"]["capital_config"]["initial_capital"] = INITIAL_CAPITAL
    cfg["account_context"]["cash_balance"] = INITIAL_CAPITAL
    cfg["account_context"]["net_asset"] = INITIAL_CAPITAL
    cfg["account_context"]["initial_capital"] = INITIAL_CAPITAL
    # 注入仓位管理参数
    pos_cfg = cfg["strategy_config"]["position_config"]
    cfg["account_context"]["risk_budget"] = pos_cfg.get("risk_budget", 0.01)
    cfg["account_context"]["max_units"] = pos_cfg.get("max_units", 4)
    cfg["account_context"]["capital_limit"] = pos_cfg.get("capital_limit", 1.0)

    db_path = cfg["path_config"]["paths"]["database_path"]
    output_dir = _make_output_dirs(cfg)

    _print_step("1/9", "配置加载完成")
    print(f"  初始资金 : {INITIAL_CAPITAL:,.0f} 元")
    print(f"  数据库   : {db_path}")
    print(f"  输出目录 : {output_dir}")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 2. 数据获取（若数据库为空则自动下载）                                    ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    from hs300_timing_system_src.data_layer.data_pipeline import DataPipeline

    if _db_has_data(db_path):
        _print_step("2/9", "数据已存在，跳过下载")
    else:
        _print_step("2/9", "数据库为空，开始下载数据…")
        cfg["data_config"]["time_range"]["index_source_type"] = "baostock"
        cfg["data_config"]["time_range"]["etf_source_type"] = "sina"
        cfg["data_config"]["time_range"]["start_date"] = "2018-01-01"
        cfg["data_config"]["time_range"]["end_date"] = "2023-12-31"

        pipe_result = DataPipeline().run_data_pipeline(
            data_config=cfg["data_config"],
            path_config=cfg["path_config"],
            logging_config=cfg["logging_config"],
            run_mode="全量",
        )
        print(f"  数据下载 → 校验 → 清洗 → 特征工程 完成")
        print(f"  特征表行数    : {len(pipe_result['feature_df'])}")
        print(f"  可交易日期数  : {int(pipe_result['feature_df']['is_trade_ready'].sum())}")
        print(f"  校验警告数    : {pipe_result['stage_summary']['issue_count']}")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 3. 读取数据 + 因子合成 + 因子质检                                       ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    from hs300_timing_system_src.strategy_layer.factor_library import FactorLibrary
    from hs300_timing_system_src.backtest_layer.factor_checker import FactorChecker

    feature_df = _read_db(db_path, "features_daily", "2018-01-01", "2023-12-31")
    etf_clean_df = _read_db(db_path, "etf_daily_clean", "2018-01-01", "2023-12-31")
    trade_ready_df = feature_df[feature_df["is_trade_ready"]].copy()

    # 因子合成
    factor_result = FactorLibrary().build_factor_table(
        trade_ready_df, cfg["strategy_config"], {}, {},
    )
    factor_df = factor_result["factor_df"]

    # 因子质检
    checker = FactorChecker()
    check_result = checker.check_factor_quality(
        factor_df, {"target_column": "index_close"}, {"coverage_limit": 0.8},
    )
    quality_df = check_result["quality_df"]
    suggestion_df = check_result["suggestion_df"]
    retained = suggestion_df[suggestion_df["suggestion"].str.startswith("保留")]["factor_name"].tolist()

    _print_step("3/9", "因子合成 + 质检完成")
    print(f"  因子表   : {len(factor_df)} 行 × {len(factor_df.columns)} 列")
    print(f"  质检结果 : {len(retained)}/{len(quality_df)} 个因子建议保留")
    # 分年 IC 统计（如有）
    if "ic_mean" in quality_df.columns:
        ic_info = quality_df[quality_df["ic_mean"].notna()][["factor_name", "ic_mean", "ic_std"]]
        if not ic_info.empty:
            print(f"  分年IC   : {len(ic_info)} 个因子通过时间序列检验")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 4. 数据集切分：前3年训练 / 后3年样本外                                              ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    split_date = "2021-01-01"
    train_df = trade_ready_df[trade_ready_df["trade_date"] < split_date].copy()
    test_df = trade_ready_df[trade_ready_df["trade_date"] >= split_date].copy()

    train_start = str(train_df["trade_date"].iloc[0])
    train_end = str(train_df["trade_date"].iloc[-1])
    test_start = str(test_df["trade_date"].iloc[0])
    test_end = str(test_df["trade_date"].iloc[-1])

    _print_step("4/9", "数据集切分完成")
    print(f"  训练集（样本内）: {len(train_df)} 行  [{train_start} ~ {train_end}]")
    print(f"  验证集（样本外）: {len(test_df)} 行  [{test_start} ~ {test_end}]")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 5. 滚动参数搜索（Walk-Forward 稳健性验证）                                ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    from hs300_timing_system_src.backtest_layer.param_searcher import ParamSearcher
    from hs300_timing_system_src.backtest_layer.walk_forward import WalkForward

    etf_ohlc = etf_clean_df[["trade_date", "open", "high", "low", "close"]].copy()

    # 5a. 全量训练集参数搜索
    print(f"\n   >>> 全量参数搜索: {len(cfg['backtest_config']['search_config'])} 个维度，共 3 组参数组合")
    print(f"   >>> 每组需运行完整策略+回测（训练集 {len(train_df)} 行），预计 2-5 分钟...")
    t_search = time.time()
    searcher = ParamSearcher()
    search_result = searcher.search_parameters(
        train_df,
        cfg["backtest_config"]["search_config"],
        {"score_field": "cumulative_return", "min_trades": 10},
        cfg["backtest_config"]["cost_config"],
        etf_df=etf_ohlc,
        strategy_config=cfg["strategy_config"],
        account_context=cfg["account_context"],
    )
    best_param = search_result["best_param"]
    t_search = time.time() - t_search

    # 5b. Walk-Forward 滚动验证（仅用训练集，检验参数在不同时段是否稳定）
    print(f"\n   >>> 滚动验证: 在训练集上滑动窗口，验证参数时间稳定性...")
    total_train = len(train_df)
    wf_train_size = int(total_train * 0.67)
    wf_valid_size = int(total_train * 0.2)
    wf_step = int(total_train * 0.15)
    t_wf = time.time()
    walker = WalkForward()
    wf_result = walker.run_walk_forward(
        train_df,  # 仅使用训练集，绝不碰样本外数据
        {
            "train_size": wf_train_size,
            "valid_size": wf_valid_size,
            "step_size": wf_step,
        },
        cfg["backtest_config"]["search_config"],
        {"score_field": "cumulative_return"},
        etf_df=etf_ohlc,
        strategy_config=cfg["strategy_config"],
        account_context=cfg["account_context"],
    )
    wf_df = wf_result["walk_forward_df"]
    wf_summary = wf_result["summary"]
    t_wf = time.time() - t_wf

    _print_step("5/9", "参数搜索 + 滚动验证完成")
    print(f"  参数搜索耗时 : {t_search:.1f}s")
    print(f"  候选参数组数 : {search_result['search_log']['combo_count']}")
    print(f"  最优参数     : {best_param}")
    if not wf_df.empty and "valid_score" in wf_df.columns:
        pos_wins = wf_summary.get("positive_windows", 0)
        avg_score = wf_summary.get("avg_score", 0)
        print(f"  滚动窗口数   : {wf_summary.get('window_count', 0)}")
        print(f"  正收益窗口   : {pos_wins} 个")
        print(f"  窗口均收益   : {avg_score:+.2%}")
    if not search_result["result_df"].empty:
        top3 = search_result["result_df"].head(3)
        print(f"\n  Top 3 参数组合:")
        for _, r in top3.iterrows():
            params = {k: v for k, v in r.items() if k in best_param}
            print(f"    {params}  →  收益={r['cumulative_return']:+.2%}  回撤={r['max_drawdown']:.2%}")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 6. 策略运行（样本外验证集 + 最优参数）                                     ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    from hs300_timing_system_src.strategy_layer.strategy_runner import StrategyRunner

    # 若参数搜索找到了最优参数，应用到策略配置
    if best_param:
        trial_cfg = ParamSearcher._build_trial_config(cfg["strategy_config"], best_param)
    else:
        trial_cfg = cfg["strategy_config"]

    runner = StrategyRunner()
    strategy_result = runner.run_strategy(
        test_df, trial_cfg, cfg["account_context"],
        {"field_mapping": {}, "availability_rules": {}},
        etf_df=etf_ohlc,
    )
    strategy_df = strategy_result["strategy_df"]
    state_df = strategy_result["state_df"]

    _print_step("6/9", "策略运行完成")
    print(f"  信号交易日 : {len(strategy_df)} 日")
    if not state_df.empty:
        dist = state_df["state_name"].value_counts()
        parts = [f"{n}={c}天({c/len(state_df):.1%})" for n, c in dist.items()]
        print(f"  状态分布   : {', '.join(parts)}")
    sig_dist = strategy_df["action_type"].value_counts() if "action_type" in strategy_df.columns else pd.Series()
    if not sig_dist.empty:
        sig_parts = [f"{n}={c}次" for n, c in sig_dist.items()]
        print(f"  信号分布   : {', '.join(sig_parts)}")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 7. 回测引擎 + 基准计算                                                   ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    from hs300_timing_system_src.backtest_layer.backtest_engine import BacktestEngine

    index_daily_full = _read_db(db_path, "index_daily_clean", "2018-01-01", "2026-12-31")
    index_daily_df = index_daily_full[
        (index_daily_full["trade_date"] >= test_start) &
        (index_daily_full["trade_date"] <= test_end)
    ].copy()

    engine = BacktestEngine()
    backtest_result = engine.run_backtest(
        strategy_df, etf_ohlc, pd.DataFrame(), cfg["backtest_config"],
    )
    nav_df = backtest_result["nav_df"]
    trade_df_out = backtest_result["trade_df"]

    # 策略指标
    m = _calc_metrics(nav_df, trade_df_out)
    # 基准指标
    bm = _calc_benchmark(nav_df, index_daily_df)

    _print_step("7/9", "回测完成")
    print(f"  {'指标':<12} {'策略':>10} {'买入持有':>10} {'差异':>10}")
    sep = "─" * 12 + " " + "─" * 10 + " " + "─" * 10 + " " + "─" * 10
    print(f"  {sep}")
    print(f"  {'累计收益':<12} {m['cum_ret']:>10.2%} {bm['cum_ret']:>10.2%} {m['cum_ret']-bm['cum_ret']:>+10.2%}")
    print(f"  {'年化收益':<12} {m['annual_ret']:>10.2%} {bm['annual_ret']:>10.2%} {m['annual_ret']-bm['annual_ret']:>+10.2%}")
    print(f"  {'最大回撤':<12} {m['max_dd']:>10.2%} {bm['max_dd']:>10.2%} {abs(m['max_dd'])-abs(bm['max_dd']):>+10.2%}")
    print(f"  {'夏普比率':<12} {m['sharpe']:>10.2f} {'--':>10} {'--':>10}")
    print(f"  {'卡玛比率':<12} {m['calmar']:>10.2f} {'--':>10} {'--':>10}")
    print(f"  {'交易次数':<12} {m['trade_cnt']:>10} {'--':>10} {'--':>10}")
    print(f"  买入 {m['buy_cnt']} 笔 / 卖出 {m['sell_cnt']} 笔")
    print(f"  成功率={m['success_rate']:.1%}  平均收益率={m['avg_return']:+.2%}")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 8. 生成图表（资金曲线、回撤、状态分布、交易信号）                             ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    from hs300_timing_system_src.ascribe_layer.chart_builder import ChartBuilder

    state_dist = state_df["state_name"].value_counts().to_dict() if not state_df.empty else {}

    chart_builder = ChartBuilder()
    chart_result = chart_builder.build_charts(
        nav_df, state_df, trade_df_out,
        {
            "output_dir": str(output_dir / "charts"),
            "benchmark_df": index_daily_df,
            "initial_capital": INITIAL_CAPITAL,
        },
    )
    chart_files = chart_result.get("chart_paths", [])
    _print_step("8/9", f"图表生成完成（{len(chart_files)} 张）")
    for f in chart_files:
        print(f"    {Path(f).name}")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 9. 结构化报告 + 表格导出                                                 ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    from hs300_timing_system_src.ascribe_layer.export_results import ExportResults
    from hs300_timing_system_src.ascribe_layer.report_builder import ReportBuilder

    report_builder = ReportBuilder()
    report_result = report_builder.build_report(
        {
            "performance": {
                "cumulative_return": m["cum_ret"],
                "annual_return": m["annual_ret"],
                "trade_count": m["trade_cnt"],
                "success_rate": m["success_rate"],
                "avg_return": m["avg_return"],
            },
            "benchmark": {
                "cumulative_return": bm["cum_ret"],
                "annual_return": bm["annual_ret"],
                "max_drawdown": bm["max_dd"],
                "annual_vol": bm.get("annual_vol", 0.0),
            },
            "risk": {
                "max_drawdown": m["max_dd"],
                "annual_volatility": m["annual_vol"],
                "sharpe": m["sharpe"],
                "calmar": m["calmar"],
            },
        },
        chart_result,
        {
            "state_distribution": state_dist,
            "attribution": {"state_distribution": state_dist},
        },
        {
            "title": "沪深300择时策略研究报告",
            "description": f"基于状态机的沪深300 ETF（510300）长仓择时策略 | 初始资金 {INITIAL_CAPITAL:,.0f} 元",
            "data_period": f"{train_start} ~ {test_end}",
            "split_desc": f"训练集 {train_start}~{train_end}（{len(train_df)}日）/ 验证集 {test_start}~{test_end}（{len(test_df)}日）",
            "initial_capital": f"{INITIAL_CAPITAL:,.0f}",
            "risk_budget": cfg["account_context"].get("risk_budget", 0.01),
            "max_units": cfg["account_context"].get("max_units", 4),
            "param_search": best_param,
            "walk_forward": wf_summary,
        },
    )

    exporter = ExportResults()
    export_result = exporter.export_results(
        {
            "performance_metrics": pd.DataFrame([
                {"指标": "累计收益", "策略": f"{m['cum_ret']:.4%}", "买入持有": f"{bm['cum_ret']:.4%}"},
                {"指标": "年化收益", "策略": f"{m['annual_ret']:.4%}", "买入持有": f"{bm['annual_ret']:.4%}"},
                {"指标": "最大回撤", "策略": f"{m['max_dd']:.4%}", "买入持有": f"{bm['max_dd']:.4%}"},
                {"指标": "夏普比率", "策略": f"{m['sharpe']:.2f}", "买入持有": "--"},
                {"指标": "卡玛比率", "策略": f"{m['calmar']:.2f}", "买入持有": "--"},
                {"指标": "交易次数", "策略": str(m['trade_cnt']), "买入持有": "--"},
                {"指标": "成功率", "策略": f"{m['success_rate']:.1%}", "买入持有": "--"},
                {"指标": "平均收益率", "策略": f"{m['avg_return']:+.2%}", "买入持有": "--"},
            ]),
            "risk_metrics": pd.DataFrame([
                {"指标": "最大回撤", "策略": f"{m['max_dd']:.4%}", "买入持有": f"{bm['max_dd']:.4%}"},
            ]),
            "state_distribution": pd.DataFrame(
                [{"状态": k, "天数": v} for k, v in state_dist.items()]
            ),
            "param_search_result": search_result.get("result_df", pd.DataFrame()),
            "walk_forward_result": wf_df,
        },
        chart_result,
        report_result,
        {"output_dir": str(output_dir), "trade_context": {"逐笔交易明细": trade_df_out}},
    )
    exported = export_result.get("exported_files", [])

    _print_step("9/9", f"报告导出完成（{len(exported)} 个文件）")
    for f in sorted(exported):
        print(f"    {f}")

    # ╔════════════════════════════════════════════════════════════════════════╗
    # ║ 执行摘要                                                               ║
    # ╚════════════════════════════════════════════════════════════════════════╝
    t_total = time.time() - t_total
    print("\n" + "=" * 60)
    print("  执行摘要")
    print("=" * 60)
    print(f"  初始资金      : {INITIAL_CAPITAL:,.0f} 元")
    print(f"  训练集（样本内）: {train_start} ~ {train_end}  ({len(train_df)} 日)")
    print(f"  验证集（样本外）: {test_start} ~ {test_end}  ({len(test_df)} 日)")
    if best_param:
        print(f"  最优参数      : {best_param}")
    print(f"")
    print(f"  {'指标':<12} {'策略':>10} {'买入持有':>10} {'差异':>10}")
    print(f"  {'─'*12} {'─'*10} {'─'*10} {'─'*10}")
    print(f"  {'累计收益':<12} {m['cum_ret']:>10.2%} {bm['cum_ret']:>10.2%} {m['cum_ret']-bm['cum_ret']:>+10.2%}")
    print(f"  {'年化收益':<12} {m['annual_ret']:>10.2%} {bm['annual_ret']:>10.2%} {m['annual_ret']-bm['annual_ret']:>+10.2%}")
    print(f"  {'最大回撤':<12} {m['max_dd']:>10.2%} {bm['max_dd']:>10.2%} {abs(m['max_dd'])-abs(bm['max_dd']):>+10.2%}")
    print(f"")
    print(f"  买入 {m['buy_cnt']} 笔 / 卖出 {m['sell_cnt']} 笔 / 成功率 {m['success_rate']:.1%} / 均收益 {m['avg_return']:+.2%}")
    print(f"  夏普: {m['sharpe']:.2f} | 卡玛: {m['calmar']:.2f}")

    if state_dist:
        total = sum(state_dist.values())
        parts = [f"{k}: {v}天 ({v/total:.1%})" for k, v in state_dist.items()]
        print(f"  状态分布: {' | '.join(parts)}")

    if not wf_df.empty and "valid_score" in wf_df.columns:
        print(f"  滚动验证: {wf_summary.get('window_count', 0)} 窗口, "
              f"正收益 {wf_summary.get('positive_windows', 0)} 个, "
              f"均收益 {wf_summary.get('avg_score', 0):+.2%}")

    print(f"\n  总耗时       : {t_total:.1f}s")
    print(f"  输出文件数   : {len(exported)}")
    print(f"\n  详细报告     : {output_dir / 'reports' / '策略研究报告.md'}")
    print(f"  图表目录     : {output_dir / 'charts'}")
    print("\n" + "=" * 60)
    print("  流程结束")
    print("=" * 60)


if __name__ == "__main__":
    main()
