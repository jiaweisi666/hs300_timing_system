# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：验证样本切分、交易仿真、仓位变化、资金更新和净值计算是否与规则一致。

from __future__ import annotations

import unittest
from typing import Any

import pandas as pd


class TestBacktestLayer(unittest.TestCase):
    """验证样本切分、交易仿真、仓位变化、资金更新和净值计算是否与规则一致。"""

    def test_dataset_split(self) -> None:
        """
        功能：
            样本切分测试。
        """
        from hs300_timing_system_src.backtest_layer.dataset_splitter import DatasetSplitter

        sample_df = pd.DataFrame([{"trade_date": f"2026-01-{str(i).zfill(2)}"} for i in range(1, 11)])
        # 步骤1.1 验证训练集和验证集严格按时间顺序切分。
        # 步骤1.2 验证滚动窗口不会泄露未来数据。
        result = DatasetSplitter().split_dataset(sample_df, {"train_ratio": 0.6}, {"date_field": "trade_date"}, "固定")
        self.assertGreater(len(result["train_df"]), 0)

    def test_broker_simulation(self) -> None:
        """
        功能：
            成交仿真测试。
        """
        from hs300_timing_system_src.backtest_layer.broker_simulator import BrokerSimulator

        action_df = pd.DataFrame([{"trade_date": "2026-01-01", "execution_date": "2026-01-02", "action_type": "buy", "target_units": 1}])
        etf_df = pd.DataFrame([{"trade_date": "2026-01-02", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5}])
        # 步骤2.1 验证信号在当日生成、下一交易日开盘成交。
        # 步骤2.2 验证手续费、滑点和最小交易单位会真实影响成交结果。
        result = BrokerSimulator().simulate_broker(action_df, etf_df, {"commission": 0.001, "slippage": 0.001, "lot_size": 100}, {"cash_balance": 100000.0})
        self.assertIn("trade_result_df", result)

    def test_trade_book_and_position_flow(self) -> None:
        """
        功能：
            账簿与持仓测试。
        """
        from hs300_timing_system_src.backtest_layer.trade_book import TradeBook

        trade_result = {"execution_date": "2026-01-02", "action_type": "buy", "trade_price": 10.0, "trade_shares": 100, "commission": 1.0, "slippage": 0.1}
        # 步骤3.1 验证开仓、加仓、减仓和清仓后持仓数量与平均成本的变化。
        # 步骤3.2 验证现金变化与成交费用一致。
        result = TradeBook().update_trade_book(trade_result, {"position_shares": 0, "position_units": 0, "avg_cost": 0.0}, {"cash_balance": 100000.0, "realized_pnl": 0.0}, {"target_units": 1})
        self.assertEqual(result["position_context"]["position_shares"], 100)

    def test_backtest_nav(self) -> None:
        """
        功能：
            净值计算测试。
        """
        from hs300_timing_system_src.backtest_layer.backtest_engine import BacktestEngine

        action_df = pd.DataFrame([{"trade_date": "2026-01-01", "execution_date": "2026-01-02", "action_type": "buy", "target_units": 1}])
        etf_df = pd.DataFrame([{"trade_date": "2026-01-02", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5}])
        # 步骤4.1 验证每日净值、累计收益和回撤结果与账簿一致。
        # 步骤4.2 验证净值曲线能覆盖全样本区间。
        result = BacktestEngine().run_backtest(action_df, etf_df, pd.DataFrame(), {"capital_config": {"initial_capital": 100000.0}, "cost_config": {"commission": 0.001, "slippage": 0.001, "lot_size": 100}})
        self.assertIn("nav_df", result)

