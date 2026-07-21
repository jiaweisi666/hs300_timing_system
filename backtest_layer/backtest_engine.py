# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：连接策略信号、交易仿真与资金更新流程，生成每日净值、持仓明细和资金曲线。

from __future__ import annotations

from typing import Any

import pandas as pd


class BacktestEngine:
    """连接策略信号、交易仿真与资金更新流程，生成每日净值、持仓明细和资金曲线。"""

    def run_backtest(self, action_df: pd.DataFrame, etf_df: pd.DataFrame, trade_result_df: pd.DataFrame, backtest_config: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            连接策略信号、交易仿真与资金更新流程，生成每日净值、持仓明细和资金曲线。
        """
        from hs300_timing_system_src.backtest_layer.broker_simulator import BrokerSimulator
        from hs300_timing_system_src.backtest_layer.trade_book import TradeBook

        # 步骤1.1 按交易日期顺序遍历整个样本区间。
        # 步骤1.2 在每个执行日先处理上一日生成的目标动作。
        broker_result = {"trade_result_df": trade_result_df}
        if trade_result_df.empty:
            broker_result = BrokerSimulator().simulate_broker(action_df, etf_df, backtest_config.get("cost_config", {}), {"cash_balance": backtest_config.get("capital_config", {}).get("initial_capital", 0.0)})
        trade_df = broker_result["trade_result_df"]
        etf_sorted_df = etf_df.sort_values("trade_date").reset_index(drop=True)
        cash_balance = float(backtest_config.get("capital_config", {}).get("initial_capital", 0.0))
        position_context: dict[str, Any] = {"position_shares": 0, "position_units": 0, "avg_cost": 0.0, "highest_close": 0.0}
        account_context: dict[str, Any] = {"cash_balance": cash_balance, "realized_pnl": 0.0}
        trade_rows: list[pd.DataFrame] = []
        position_rows: list[dict[str, Any]] = []
        nav_rows: list[dict[str, Any]] = []
        for _, market_row in etf_sorted_df.iterrows():
            execution_trades = trade_df[trade_df["execution_date"] == market_row["trade_date"]]
            # 步骤2.1 调用交易仿真器得到实际成交结果。
            # 步骤2.2 调用交易记录簿更新持仓、成本和现金。
            for _, trade_row in execution_trades.iterrows():
                book_result = TradeBook().update_trade_book(trade_row.to_dict(), position_context, account_context, {"target_units": trade_row.get("target_units", position_context.get("position_units", 0))})
                position_context, account_context = book_result["position_context"], book_result["account_context"]
                trade_rows.append(book_result["trade_df"])
            # 步骤3.1 使用当日收盘价估算持仓市值。
            # 步骤3.2 计算总资产、当日收益、累计收益和仓位占比。
            market_value = position_context.get("position_shares", 0) * float(market_row["close"])
            total_asset = float(account_context["cash_balance"]) + market_value
            nav = total_asset / float(backtest_config.get("capital_config", {}).get("initial_capital", 1.0))
            position_rows.append({"trade_date": market_row["trade_date"], "position_shares": position_context.get("position_shares", 0), "position_units": position_context.get("position_units", 0), "avg_cost": position_context.get("avg_cost", 0.0), "market_value": market_value, "cash_balance": account_context["cash_balance"]})
            nav_rows.append({"trade_date": market_row["trade_date"], "nav": nav, "total_asset": total_asset, "daily_return": 0.0, "cumulative_return": nav - 1.0})
        nav_df = pd.DataFrame(nav_rows)
        # 计算真实日收益率（基于nav变化）
        if not nav_df.empty:
            nav_df["daily_return"] = nav_df["nav"].pct_change().fillna(0.0)
        nav_df["drawdown"] = nav_df["nav"] / nav_df["nav"].cummax() - 1.0 if not nav_df.empty else pd.Series(dtype=float)
        # 步骤4.1 将每日估值结果写入净值表。
        # 步骤4.2 同步生成回撤所需的历史高点基线。
        # 步骤5.1 输出每日净值表和每日持仓明细。
        # 步骤5.2 输出回测执行摘要供绩效和风险模块使用。
        return {"nav_df": nav_df, "position_df": pd.DataFrame(position_rows), "trade_df": pd.concat(trade_rows, ignore_index=True) if trade_rows else trade_df, "summary": {"nav_rows": len(nav_df)}}

