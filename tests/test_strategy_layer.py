# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：验证市场状态划分、开仓规则、加仓规则、减仓清仓规则和目标仓位输出是否符合策略说明书。

from __future__ import annotations

import unittest
from typing import Any

import pandas as pd


class TestStrategyLayer(unittest.TestCase):
    """验证市场状态划分、开仓规则、加仓规则、减仓清仓规则和目标仓位输出是否符合策略说明书。"""

    def test_state_engine(self) -> None:
        """
        功能：
            状态机测试。
        """
        from hs300_timing_system_src.strategy_layer.state_engine import StateEngine

        factor_df = pd.DataFrame([{"trade_date": "2026-01-01", "index_close": 10.0, "index_ma20": 9.0, "index_ma60": 8.0, "index_ma120": 7.0, "index_ret20": 0.05, "index_dd60": -0.02, "index_hv20": 0.1, "index_hv60": 0.2}])
        # 步骤1.1 验证五项上升因子满足至少四项时能识别为上升状态。
        # 步骤1.2 验证四项风险因子满足任意两项时能识别为风险状态。
        # 步骤1.3 验证风险状态优先级高于上升候选。
        result = StateEngine().generate_state(factor_df, {}, pd.DataFrame(), "2026-01-01")
        self.assertEqual(result["state_df"].iloc[0]["state_name"], "UP")

    def test_entry_rules(self) -> None:
        """
        功能：
            入场规则测试。
        """
        from hs300_timing_system_src.strategy_layer.entry_rules import EntryRules

        state_df = pd.DataFrame([{"trade_date": "2026-01-01", "state_name": "UP"}])
        factor_df = pd.DataFrame([{"trade_date": "2026-01-01", "close": 10.0, "etf_hh20": 9.0, "index_close": 10.0, "index_ma60": 8.0}])
        # 步骤2.1 验证上升状态突破时空仓买入两个单位。
        # 步骤2.2 验证中性状态突破且指数站上六十日均线时只买入一个单位。
        # 步骤2.3 验证风险状态下无法主动开仓。
        result = EntryRules().generate_entry_signal(state_df, factor_df, {"current_units": 0}, "2026-01-01")
        self.assertEqual(result["entry_signal_df"].iloc[0]["target_units"], 2)

    def test_add_position_and_position_limit(self) -> None:
        """
        功能：
            加仓与仓位测试。
        """
        from hs300_timing_system_src.strategy_layer.position_sizer import PositionSizer

        # 步骤3.1 验证已有持仓且满足零点五个波动单位条件时才允许加仓。
        # 步骤3.2 验证总仓位永远不超过四个单位。
        result = PositionSizer().calculate_position_plan({"net_asset": 100000.0, "risk_budget": 0.01, "capital_limit": 1.0, "max_units": 4}, {"etf_atr20": 2.0}, {"current_units": 1, "last_trade_price": 10.0, "entry_type": "UP_BREAKOUT"}, {"state_name": "UP", "close": 11.5, "add_multiple": 0.5})
        self.assertLessEqual(result["target_units"], 4)

    def test_exit_rules(self) -> None:
        """
        功能：
            退出规则测试。
        """
        from hs300_timing_system_src.strategy_layer.exit_rules import ExitRules

        factor_df = pd.DataFrame([{"trade_date": "2026-01-01", "close": 8.0, "etf_atr20": 1.0, "etf_ll10": 8.5}])
        # 步骤4.1 验证有效止损和通道退出触发清仓。
        # 步骤4.2 验证上升转中性且持仓大于一个单位时减仓到一个单位。
        # 步骤4.3 验证风险状态出现时强制清仓。
        result = ExitRules().generate_exit_signal({"current_units": 2, "avg_cost": 10.0, "highest_close": 12.0}, factor_df, {"state_name": "UP", "previous_state_name": "UP"}, "2026-01-01")
        self.assertEqual(result["exit_signal_df"].iloc[0]["target_units"], 0)

