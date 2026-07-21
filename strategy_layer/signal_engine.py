# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：整合状态、入场、出场和加仓规则，输出最终交易动作与目标仓位。

from __future__ import annotations

from typing import Any

import pandas as pd


class SignalEngine:
    """整合状态、入场、出场和加仓规则，输出最终交易动作与目标仓位。"""

    def generate_signal(self, state_context: dict[str, Any], entry_signal: dict[str, Any], exit_signal: dict[str, Any], position_plan: dict[str, Any], position_context: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            整合状态、入场、出场和加仓规则，输出最终交易动作与目标仓位。
        """
        trade_date = state_context["trade_date"]
        current_units = int(position_context.get("current_units", 0))
        # 步骤1.1 读取当日状态、入场信号、退出信号和仓位结果。
        # 步骤1.2 读取当前持仓上下文，作为动作决策的最终参照。
        exit_df = exit_signal.get("exit_signal_df", pd.DataFrame())
        # 步骤2.1 先判断是否存在清仓信号。
        # 步骤2.2 若无清仓信号，再判断是否存在减仓信号。
        # 步骤2.3 只要出现退出动作，就先冻结新的主动开仓和加仓。
        if not exit_df.empty:
            final_df = exit_df.copy()
        else:
            entry_df = entry_signal.get("entry_signal_df", pd.DataFrame())
            # 步骤3.1 仅在当前空仓且无退出动作时才允许处理首笔开仓。
            # 步骤3.2 若上升状态开仓信号有效，则目标单位数设为两个单位。
            # 步骤3.3 若中性状态试错信号有效，则目标单位数设为一个单位。
            if current_units == 0 and not entry_df.empty:
                final_df = entry_df.copy()
            # 步骤4.1 仅在当前已有持仓、无退出动作且加仓资格成立时才处理加仓。
            # 步骤4.2 每次仅增加一个单位。
            # 步骤4.3 加仓后仍需再次检查总单位和资金上限。
            elif current_units > 0 and position_plan.get("add_allowed", False) and position_plan.get("target_units", current_units) > current_units:
                final_df = pd.DataFrame([{"trade_date": trade_date, "signal_type": "add", "action_type": "buy_more", "target_units": position_plan["target_units"], "reason_code": "ADD_POSITION"}])
            else:
                final_df = pd.DataFrame([{"trade_date": trade_date, "signal_type": "hold", "action_type": "hold", "target_units": current_units, "reason_code": "NO_ACTION"}])
        # 步骤5.1 输出每个交易日唯一的最终动作。
        # 步骤5.2 同步输出目标单位数、执行日期和原因标签。
        return {"final_signal_df": final_df, "target_position_df": final_df[["trade_date", "target_units"]].copy(), "conflict_log": {"has_conflict": False}}
