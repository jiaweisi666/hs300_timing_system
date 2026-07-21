# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：根据价格止损、跟踪止盈、通道跌破和状态切换规则生成减仓或清仓信号。

from __future__ import annotations

from typing import Any

import pandas as pd


class ExitRules:
    """根据价格止损、跟踪止盈、通道跌破和状态切换规则生成减仓或清仓信号。"""

    def generate_exit_signal(
        self,
        position_context: dict[str, Any],
        trade_factor_df: pd.DataFrame,
        state_context: dict[str, Any],
        trade_date: str,
        exit_config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        功能：
            根据价格止损、跟踪止盈、通道跌破和状态切换规则生成减仓或清仓信号。

        参数：
            exit_config: 退出配置，包含 hard_stop_multiple（初始止损，默认 1.2）、trail_stop_multiple（跟踪止盈，默认 3.0）
        """
        if exit_config is None:
            exit_config = {}
        hard_stop_multiple = float(exit_config.get("hard_stop_multiple", 1.2))
        trail_stop_multiple = float(exit_config.get("trail_stop_multiple", 3.0))

        row_df = trade_factor_df[trade_factor_df["trade_date"] == trade_date]
        if row_df.empty:
            raise ValueError(f"缺少指定日期因子：{trade_date}")
        current_units = int(position_context.get("current_units", 0))
        if current_units == 0:
            return {"exit_signal_df": pd.DataFrame(), "price_exit": {}, "state_exit": {}}
        row = row_df.iloc[0]

        # 步骤1.1 计算初始保护止损 = 平均成本 - hard_stop_multiple * ATR
        # 步骤1.2 计算跟踪止盈线 = 建仓以来最高收盘价 - trail_stop_multiple * ATR
        # 步骤1.3 取两者中的较高值作为有效止损线
        atr_value = float(row["etf_atr20"])
        hard_stop = float(position_context.get("avg_cost", 0.0)) - atr_value * hard_stop_multiple
        trail_stop = float(position_context.get("highest_close", row["close"])) - atr_value * trail_stop_multiple
        effective_stop = max(hard_stop, trail_stop)

        # 步骤2.1 动态计算前20日最低价（LL20，不含当天）
        low_idx = trade_factor_df.set_index("trade_date")["low"].astype(float)
        date_pos = low_idx.index.get_loc(trade_date)
        ll_window = int(exit_config.get("ll_window", 20))
        if isinstance(date_pos, int) and date_pos >= ll_window:
            prev_lows = low_idx.iloc[date_pos - ll_window:date_pos]
            etf_ll20 = float(prev_lows.min())
        elif isinstance(date_pos, int) and date_pos > 0:
            prev_lows = low_idx.iloc[0:date_pos]
            etf_ll20 = float(prev_lows.min()) if len(prev_lows) > 0 else float(row["low"])
        else:
            etf_ll20 = float(row["low"])

        # 步骤2.2 检查ETF收盘价是否小于等于有效止损线。
        # 步骤2.3 检查ETF收盘价是否跌破前20日最低价。
        # 步骤2.4 若任一条件满足，则生成下一交易日开盘全部清仓信号。
        if row["close"] <= effective_stop or row["close"] < etf_ll20:
            signal_df = pd.DataFrame([{"trade_date": trade_date, "signal_type": "exit", "action_type": "sell_all", "target_units": 0, "reason_code": "PRICE_EXIT"}])
            return {"exit_signal_df": signal_df, "price_exit": {"hard_stop": hard_stop, "trail_stop": trail_stop, "effective_stop": effective_stop}, "state_exit": {}}

        # 步骤3.1 若当日市场状态为风险状态，则生成下一交易日开盘全部清仓信号。
        if state_context.get("state_name") == "RISK_OFF":
            signal_df = pd.DataFrame([{"trade_date": trade_date, "signal_type": "exit", "action_type": "sell_all", "target_units": 0, "reason_code": "STATE_RISK_OFF"}])
            return {"exit_signal_df": signal_df, "price_exit": {"effective_stop": effective_stop}, "state_exit": {"state_name": "RISK_OFF"}}

        # 步骤4.1 UP -> NEUTRAL：若持仓 >1U，减仓到 1U
        # 步骤4.2 若仅持有一个单位，继续持有
        if state_context.get("previous_state_name") == "UP" and state_context.get("state_name") == "NEUTRAL" and current_units > 1:
            signal_df = pd.DataFrame([{"trade_date": trade_date, "signal_type": "exit", "action_type": "reduce", "target_units": 1, "reason_code": "STATE_DOWNGRADE"}])
            return {"exit_signal_df": signal_df, "price_exit": {"effective_stop": effective_stop}, "state_exit": {"state_name": "NEUTRAL"}}

        return {"exit_signal_df": pd.DataFrame(), "price_exit": {"effective_stop": effective_stop}, "state_exit": {}}
